"""Public interface of the support app.

Other apps call only the functions defined here, never this app's models.
"""

from __future__ import annotations

import dataclasses
import logging

from django.db import transaction
from django.utils import timezone

from apps.charities import services as charities

from .contracts import TicketCard, TicketLog
from .repositories import DjangoTicketRepository, TicketRecord, TicketRepository
from .tasks import send_ticket_reply

MAX_BODY_LENGTH = 5000

logger = logging.getLogger(__name__)


class TicketError(ValueError):
    """A ticket that cannot be filed or answered as given; the message is safe to show."""


def _clean_text(text: str, empty_message: str) -> str:
    text = (text or "").strip()
    if not text:
        raise TicketError(empty_message)
    if len(text) > MAX_BODY_LENGTH:
        raise TicketError(f"Keep the message under {MAX_BODY_LENGTH} characters.")
    return text


def _reply_to(email: str | None) -> str:
    email = (email or "").strip().lower()
    if not email:
        raise TicketError("A ticket needs an email address for the reply.")
    return email


def submit_help(
    body: str,
    *,
    email: str,
    user_id: int | None = None,
    allow_logs: bool = False,
    repository: TicketRepository | None = None,
) -> int:
    """File a help request (§6.3 Tickets, SRS FR 18). Returns the ticket id.

    `email` is where the answer goes: a guest's verified address, or a signed-in
    user's account address (D-073). `user_id` is the account, if there is one.
    `allow_logs` is the submitter's answer to SRS 2.4's question, recorded in
    LOG_CONSENT beside the ticket so a technical supporter reads only what was
    approved (D-090).
    """
    repository = repository or DjangoTicketRepository()
    return repository.create_help(
        body=_clean_text(body, "Write your message first."),
        email=_reply_to(email),
        user_id=user_id,
        allow_logs=allow_logs,
    )


def submit_report(
    body: str,
    charity_id: int,
    *,
    email: str,
    user_id: int | None = None,
    repository: TicketRepository | None = None,
) -> int:
    """File a report about one charity (§6.3 Tickets, SRS FR 19). Returns the ticket id.

    The caller has already checked that the charity exists; it is a FK, so a
    stale id fails here rather than filing a report about nothing.
    """
    if charity_id is None:
        raise TicketError("Choose the charity you are reporting.")
    repository = repository or DjangoTicketRepository()
    return repository.create_report(
        body=_clean_text(body, "Write your message first."),
        charity_id=charity_id,
        email=_reply_to(email),
        user_id=user_id,
    )


# --- Admin ticket queue (§7.3.10, D-073) ---------------------------------------


# How many open tickets one page of the queue shows (issue #34). The queue was one
# long page: a week of reports and the reply boxes under them all rendered at once.
QUEUE_PAGE_SIZE = 20


def count_open_tickets(repository: TicketRepository | None = None) -> int:
    """How many tickets are waiting, for the queue's page count."""
    return (repository or DjangoTicketRepository()).count_open()


def count_unanswered_tickets(repository: TicketRepository | None = None) -> int:
    """Tickets nobody has answered yet: the admin nav's badge (D-093, SRS FR 18)."""
    return (repository or DjangoTicketRepository()).count_unanswered()


def get_tickets(
    offset: int = 0,
    limit: int | None = None,
    kind: str | None = None,
    repository: TicketRepository | None = None,
) -> list[TicketCard]:
    """Open tickets, unanswered first, oldest first within each, one window of them.

    `limit` bounds the window so the queue can be paged; `None` reads them all, which
    the tests and any caller that wants the whole list still do. `kind` narrows the
    queue to help requests or reports; None keeps both.
    """
    rows = (repository or DjangoTicketRepository()).window(offset, limit, kind)
    named = charities.get_charity_choices(row.charity_id for row in rows)
    return [_card(row, named) for row in rows]


def _card(row: TicketRecord, named) -> TicketCard:
    """One repository record as the card the queue shows."""
    charity = named.get(row.charity_id)
    return TicketCard(
        id=row.id,
        kind=row.kind,
        kind_label=row.kind_label,
        body=row.body,
        email=row.email,
        from_member=row.from_member,
        charity_id=row.charity_id,
        charity_name=charity.name if charity else None,
        status=row.status,
        status_label=row.status_label,
        response=row.response,
        responded=row.responded,
        created=row.created,
        logs_approved=row.logs_approved,
    )


def get_help_tickets(
    limit: int | None = None, *, show_unapproved: bool = False
) -> list[TicketCard]:
    """Help requests for the technical supporter's dashboard (§6.3.4, D-090).

    Reports are about a charity and are the admins' to judge, so they are not here.
    A ticket whose submitter did not approve log access is listed without its text
    and answer, so the page never carries what the consent does not cover;
    `show_unapproved` is for an admin, who may do everything (SRS 2.4).
    """
    cards = get_tickets(0, limit, kind="help")
    if show_unapproved:
        return cards
    return [
        card if card.logs_approved else dataclasses.replace(card, body="", response=None)
        for card in cards
    ]


def help_ticket_approved(ticket_id: int, repository: TicketRepository | None = None) -> bool:
    """Whether the submitter of this help ticket approved log access (D-090).

    A report has no consent row and answers False: it is the admins' to judge.
    """
    return (repository or DjangoTicketRepository()).help_ticket_approved(ticket_id)


def get_ticket_logs(
    ticket_id: int,
    user_id: int,
    *,
    is_admin: bool = False,
    repository: TicketRepository | None = None,
) -> TicketLog | None:
    """The record of one help ticket a supporter asked to read (D-090).

    Returns None when there is no such help ticket. Without the submitter's
    approval the record is returned with `approved` false and no text: the page
    decides what to show, and an admin sees it either way (SRS 2.4). Reading it
    is logged at INFO, naming the supporter and the ticket and nothing of the
    ticket's content.
    """
    ticket = (repository or DjangoTicketRepository()).logs(ticket_id)
    if ticket is None:
        return None
    approved = ticket.logs_approved
    if approved or is_admin:
        logger.info("Technical supporter %s read the record of ticket %s", user_id, ticket_id)
    return TicketLog(
        ticket_id=ticket.id,
        approved=approved,
        decided=ticket.consent_decided,
        filed=ticket.created,
        answered=ticket.responded,
        closed=ticket.closed,
        status_label=ticket.status_label,
        body=ticket.body if (approved or is_admin) else "",
        response=ticket.response if (approved or is_admin) else None,
    )


RESPOND = "respond"
CLOSE = "close"


def resolve_ticket(
    ticket_id: int,
    user_id: int,
    text: str,
    action: str,
    repository: TicketRepository | None = None,
) -> None:
    """Answer or close a ticket (§7.3.10 `resolve_ticket`).

    `respond` emails `text` to the submitter and marks the ticket responded; it
    stays in the queue until closed. `close` takes it out of the queue, emailing
    `text` first when there is any. The email is queued after the commit, so a
    rolled-back answer is never sent; if it fails for good the ticket stays
    answered and the task logs the ticket id (§6.3 failure paths).
    """
    if action not in (RESPOND, CLOSE):
        raise TicketError("Choose to reply or to close.")
    text = (text or "").strip()
    if action == RESPOND:
        text = _clean_text(text, "Write the reply first.")
    elif len(text) > MAX_BODY_LENGTH:
        raise TicketError(f"Keep the message under {MAX_BODY_LENGTH} characters.")

    repository = repository or DjangoTicketRepository()
    with transaction.atomic():
        ticket = repository.lock(ticket_id)
        if ticket is None:
            raise TicketError("That ticket no longer exists.")
        if ticket.status == "closed":
            raise TicketError("That ticket is already closed.")
        repository.save_resolution(ticket_id, user_id, text, action, timezone.now())
        if text and ticket.email:
            transaction.on_commit(lambda: send_ticket_reply.delay(ticket_id))
