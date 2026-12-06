"""Public interface of the support app.

Other apps call only the functions defined here, never this app's models.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from apps.charities import services as charities

from .contracts import TicketCard
from .models import Ticket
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


def submit_help(body: str, *, email: str, user_id: int | None = None) -> int:
    """File a help request (§6.3 Tickets, SRS FR 18). Returns the ticket id.

    `email` is where the answer goes: a guest's verified address, or a signed-in
    user's account address (D-073). `user_id` is the account, if there is one.
    """
    ticket = Ticket.objects.create(
        kind=Ticket.Kind.HELP,
        body=_clean_text(body, "Write your message first."),
        email=_reply_to(email),
        submitted_by_id=user_id,
    )
    return ticket.id


def submit_report(body: str, charity_id: int, *, email: str, user_id: int | None = None) -> int:
    """File a report about one charity (§6.3 Tickets, SRS FR 19). Returns the ticket id.

    The caller has already checked that the charity exists; it is a FK, so a
    stale id fails here rather than filing a report about nothing.
    """
    if charity_id is None:
        raise TicketError("Choose the charity you are reporting.")
    ticket = Ticket.objects.create(
        kind=Ticket.Kind.REPORT,
        charity_id=charity_id,
        body=_clean_text(body, "Write your message first."),
        email=_reply_to(email),
        submitted_by_id=user_id,
    )
    return ticket.id


# --- Admin ticket queue (§7.3.10, D-073) ---------------------------------------


# The order the queue works in: unanswered first. Spelled out rather than left to
# the alphabet, where "not_responded" happened to sort before "responded"; a new
# status must be ranked here, and `test_every_open_status_has_a_rank` says so.
STATUS_RANK = {
    Ticket.Status.NOT_RESPONDED: 0,
    Ticket.Status.RESPONDED: 1,
}
UNRANKED = 99


def _status_rank():
    """A sortable number per status, 99 for one nobody ranked."""
    return Case(
        *[When(status=status, then=Value(rank)) for status, rank in STATUS_RANK.items()],
        default=Value(UNRANKED),
        output_field=IntegerField(),
    )


# How many open tickets one page of the queue shows (issue #34). The queue was one
# long page: a week of reports and the reply boxes under them all rendered at once.
QUEUE_PAGE_SIZE = 20


def count_open_tickets() -> int:
    """How many tickets are waiting, for the queue's page count."""
    return Ticket.objects.exclude(status=Ticket.Status.CLOSED).count()


def get_tickets(
    offset: int = 0, limit: int | None = None, kind: str | None = None
) -> list[TicketCard]:
    """Open tickets, unanswered first, oldest first within each, one window of them.

    `limit` bounds the window so the queue can be paged; `None` reads them all, which
    the tests and any caller that wants the whole list still do. `kind` narrows the
    queue to help requests or reports; None keeps both.
    """
    # Ordered by rank rather than by the status word, so the order survives a new
    # status (§5.3's (status, created) index no longer serves it; the queue is small,
    # and being wrong quietly is worse than a sort).
    window = Ticket.objects.exclude(status=Ticket.Status.CLOSED)
    if kind is not None:
        window = window.filter(kind=kind)
    window = window.annotate(status_rank=_status_rank()).order_by("status_rank", "created", "id")
    rows = list(window[offset : None if limit is None else offset + limit])
    named = charities.get_charity_choices(row.charity_id for row in rows)
    cards = []
    for row in rows:
        charity = named.get(row.charity_id)
        cards.append(
            TicketCard(
                id=row.id,
                kind=row.kind,
                kind_label=row.get_kind_display(),
                body=row.body,
                email=row.email,
                from_member=row.submitted_by_id is not None,
                charity_id=row.charity_id,
                charity_name=charity.name if charity else None,
                status=row.status,
                status_label=row.get_status_display(),
                response=row.response,
                responded=row.responded,
                created=row.created,
            )
        )
    return cards


def get_help_tickets(limit: int | None = None) -> list[TicketCard]:
    """Help requests for the technical supporter's dashboard (§6.3.4).

    Reports are about a charity and are the admins' to judge, so they are not here.
    """
    return get_tickets(0, limit, kind=Ticket.Kind.HELP)


def ask_for_log_permission(ticket_id: int, user_id: int) -> bool:
    """Record that a technical supporter asked the submitter to see their logs (§6.3.4).

    Returns False when the ticket does not exist or is not a help request. There is
    no table for the submitter's answer in the design's data dictionary, so the
    request is logged rather than stored; the log line names the ticket and the
    supporter, never the ticket body or a user's private data.
    """
    exists = Ticket.objects.filter(pk=ticket_id, kind=Ticket.Kind.HELP).exists()
    if exists:
        logger.info("Technical supporter %s asked for log access on ticket %s", user_id, ticket_id)
    return exists


RESPOND = "respond"
CLOSE = "close"


def resolve_ticket(ticket_id: int, user_id: int, text: str, action: str) -> None:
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

    with transaction.atomic():
        ticket = Ticket.objects.select_for_update().filter(pk=ticket_id).first()
        if ticket is None:
            raise TicketError("That ticket no longer exists.")
        if ticket.status == Ticket.Status.CLOSED:
            raise TicketError("That ticket is already closed.")
        now = timezone.now()
        fields = []
        if text:
            ticket.response = text
            ticket.responded = now
            ticket.responded_by_id = user_id
            ticket.status = Ticket.Status.RESPONDED
            fields += ["response", "responded", "responded_by", "status"]
        if action == CLOSE:
            ticket.status = Ticket.Status.CLOSED
            ticket.closed = now
            fields += ["status", "closed"]
        ticket.save(update_fields=sorted(set(fields)))
        if text and ticket.email:
            transaction.on_commit(lambda: send_ticket_reply.delay(ticket.id))
