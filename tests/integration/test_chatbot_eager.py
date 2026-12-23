"""The eager-mode background thread, end to end (D-118).

The unit tests keep the database inside one transaction, so they patch the thread
seam. This test commits the job row and lets the real daemon thread read it and
write the answer, which is what a host with no Celery worker does.
"""

import time
from unittest import mock

import pytest
from django.urls import reverse

from apps.accounts.models import RoleAssignment
from apps.chatbot import services, tasks
from apps.chatbot.providers import FakeProvider, Reply
from tests.factories import RoleAssignmentFactory

pytestmark = pytest.mark.django_db(transaction=True)

ASK = reverse("chatbot:ask")


def test_ask_returns_at_once_and_a_real_thread_answers(client):
    user = RoleAssignmentFactory(role=RoleAssignment.Role.MEMBER).user
    client.force_login(user)
    provider = FakeProvider(script=[Reply(text="Answered off the request.")])

    with mock.patch.object(tasks, "get_provider", return_value=provider):
        response = client.post(ASK, {"question": "Is it waiting?"})
        body = response.content.decode()
        assert "Is it waiting?" in body
        assert "Thinking" in body
        assert "Answered off the request." not in body
        task_id = body.split("/chatbot/status/")[1].split("/")[0]

        deadline = time.time() + 5
        while time.time() < deadline:
            polled = client.get(reverse("chatbot:status", args=[task_id])).content.decode()
            if "Answered off the request." in polled:
                status = services.poll_status(user.pk, task_id)
                assert (status.state, status.answer) == (
                    "answered",
                    "Answered off the request.",
                )
                return
            time.sleep(0.05)
    pytest.fail("the background thread did not answer the job")
