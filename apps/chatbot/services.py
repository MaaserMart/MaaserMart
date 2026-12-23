"""Public interface of the chatbot app.

Other apps call only the functions defined here, never this app's models.
§6.1: the chatbot exposes `enqueue_question(…)` and `poll_status(task_id)`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings

from . import jobs

logger = logging.getLogger(__name__)

MAX_QUESTION_CHARS = 1000


class ChatbotError(Exception):
    """A question that could not be put on the queue. The message is for the visitor."""


class LimitReached(ChatbotError):
    def __init__(self):
        super().__init__("You've reached the chatbot limit")


class SubmitFailed(ChatbotError):
    def __init__(self):
        super().__init__("Could not submit, try again")


@dataclass(frozen=True)
class Status:
    """Where a question stands: pending, answered (with `answer`) or failed."""

    state: str
    question: str
    answer: str = ""

    @property
    def done(self) -> bool:
        return self.state != jobs.PENDING


def clean_question(text: str) -> str:
    return " ".join((text or "").split())[:MAX_QUESTION_CHARS]


def _run_eager_task(job_id: str, user_id: int, turns: list[list[str]]) -> None:
    """Run the answer task in this thread, failing the job if it raises."""
    from .tasks import answer_question

    try:
        answer_question.apply(args=[job_id, user_id, turns])
    except Exception:
        logger.exception("Chatbot eager task failed for job %s", job_id)
        jobs.fail(job_id)


def _answer_eagerly(job_id: str, user_id: int, turns: list[list[str]]) -> None:
    """Run the task on a background thread when Celery is in eager mode.

    Eager `.delay()` would run the whole model conversation inside the ask
    request, so the visitor would see nothing until the answer was ready and
    then see question and answer together. A daemon thread lets the POST return
    the sent question at once; the panel's poll picks up the answer.
    """
    from django.db import connections

    try:
        _run_eager_task(job_id, user_id, turns)
    finally:
        # The thread has its own DB connection; close it so gunicorn does not
        # hold one per answered question.
        connections.close_all()


def _start_eager_thread(job_id: str, user_id: int, turns: list[list[str]]) -> None:
    threading.Thread(
        target=_answer_eagerly,
        args=(job_id, user_id, turns),
        daemon=True,
        name=f"chatbot-{job_id[:8]}",
    ).start()


def _start_task(job_id: str, user_id: int, turns: list[list[str]]) -> None:
    """Hand the job to the broker, or to a thread when tasks run eagerly."""
    if settings.CELERY_TASK_ALWAYS_EAGER:
        _start_eager_thread(job_id, user_id, turns)
        return
    from .tasks import answer_question  # the task module imports the providers

    answer_question.delay(job_id, user_id, turns)


def enqueue_question(user_id: int, question: str, history: Sequence[tuple[str, str]] = ()) -> str:
    """Put a question on the queue and return the task id to poll.

    `history` is the earlier (question, answer) pairs of this conversation, so
    the model can follow up. Raises LimitReached past the daily cap and
    SubmitFailed when the queue cannot take the job (§6.3).
    """
    if jobs.uses_today(user_id) >= settings.CHATBOT_DAILY_LIMIT:
        logger.info("Chatbot limit reached for user %s", user_id)
        raise LimitReached()
    turns: list[list[str]] = []
    for asked, answered in history:
        turns += [["user", asked], ["assistant", answered]]
    turns.append(["user", question])
    job_id = jobs.create(user_id, question)
    try:
        _start_task(job_id, user_id, turns)
    except Exception:
        logger.exception("Chatbot question could not be queued")
        jobs.delete(job_id)
        raise SubmitFailed() from None
    jobs.count_use(user_id)
    return job_id


def poll_status(user_id: int, task_id: str) -> Status | None:
    """The question's state, or None for an unknown task or another user's (§6.3: 404).

    A job still pending after CHATBOT_ANSWER_SECONDS is reported failed, so a
    stopped worker ends in "try again" instead of polling forever.
    """
    job = jobs.get(task_id)
    if job is None or job.user_id != user_id:
        logger.warning("Chatbot status asked for an unknown or foreign task by user %s", user_id)
        return None
    if job.state == jobs.PENDING and time.time() - job.created > settings.CHATBOT_ANSWER_SECONDS:
        logger.error("Chatbot job %s got no answer in time; is the worker running?", task_id)
        jobs.fail(task_id)
        job.state = jobs.FAILED
    return Status(state=job.state, question=job.question, answer=job.answer)
