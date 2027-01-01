"""Data access for TICKET and LOG_CONSENT (§5.2.19, §6.3).

`TicketRepository` is the interface support's services depend on.
`DjangoTicketRepository` is the one implementation that talks to Postgres. The
services keep validation, the reply email and logging; the repository answers
"what rows exist" and writes them.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Protocol

from django.db import transaction
from django.db.models import Case, IntegerField, Value, When

from .models import LogConsent, Ticket

# The order the queue works in: unanswered first. Spelled out rather than left to
# the alphabet, where "not_responded" happened to sort before "responded"; a new
# status must be ranked here, and `test_every_open_status_has_a_rank` says so.
STATUS_RANK = {
    Ticket.Status.NOT_RESPONDED: 0,
    Ticket.Status.RESPONDED: 1,
}
UNRANKED = 99


@dataclass(frozen=True)
class TicketRecord:
    """One ticket as the repository returns it, without model behaviour."""

    id: int
    kind: str
    kind_label: str
    body: str
    email: str
    from_member: bool
    charity_id: int | None
    status: str
    status_label: str
    response: str | None
    responded: datetime.datetime | None
    closed: datetime.datetime | None
    created: datetime.datetime
    logs_approved: bool = False
    consent_decided: datetime.datetime | None = None


def _record(row: Ticket, *, approved=False, decided=None) -> TicketRecord:
    return TicketRecord(
        id=row.id,
        kind=row.kind,
        kind_label=row.get_kind_display(),
        body=row.body,
        email=row.email,
        from_member=row.submitted_by_id is not None,
        charity_id=row.charity_id,
        status=row.status,
        status_label=row.get_status_display(),
        response=row.response,
        responded=row.responded,
        closed=row.closed,
        created=row.created,
        logs_approved=approved,
        consent_decided=decided,
    )


class TicketRepository(Protocol):
    """Every read and write the ticket services need."""

    def create_help(self, *, body, email, user_id, allow_logs) -> int: ...

    def create_report(self, *, body, charity_id, email, user_id) -> int: ...

    def count_open(self) -> int: ...

    def count_unanswered(self) -> int: ...

    def window(
        self, offset: int, limit: int | None, kind: str | None
    ) -> tuple[TicketRecord, ...]: ...

    def help_ticket_approved(self, ticket_id: int) -> bool: ...

    def logs(self, ticket_id: int) -> TicketRecord | None: ...

    def lock(self, ticket_id: int) -> TicketRecord | None: ...

    def save_resolution(
        self, ticket_id: int, user_id: int, text: str, action: str, now
    ) -> None: ...


class DjangoTicketRepository:
    """Tickets, read and written from the project database."""

    def create_help(self, *, body, email, user_id, allow_logs) -> int:
        with transaction.atomic():
            ticket = Ticket.objects.create(
                kind=Ticket.Kind.HELP,
                body=body,
                email=email,
                submitted_by_id=user_id,
            )
            LogConsent.objects.create(ticket=ticket, approved=bool(allow_logs))
        return ticket.id

    def create_report(self, *, body, charity_id, email, user_id) -> int:
        return Ticket.objects.create(
            kind=Ticket.Kind.REPORT,
            charity_id=charity_id,
            body=body,
            email=email,
            submitted_by_id=user_id,
        ).id

    def count_open(self) -> int:
        return Ticket.objects.exclude(status=Ticket.Status.CLOSED).count()

    def count_unanswered(self) -> int:
        return Ticket.objects.filter(status=Ticket.Status.NOT_RESPONDED).count()

    def window(self, offset: int, limit: int | None, kind: str | None) -> tuple[TicketRecord, ...]:
        window = Ticket.objects.exclude(status=Ticket.Status.CLOSED)
        if kind is not None:
            window = window.filter(kind=kind)
        rank = Case(
            *[When(status=status, then=Value(value)) for status, value in STATUS_RANK.items()],
            default=Value(UNRANKED),
            output_field=IntegerField(),
        )
        rows = list(
            window.annotate(status_rank=rank).order_by("status_rank", "created", "id")[
                offset : None if limit is None else offset + limit
            ]
        )
        # One query for every card's consent, so the queue never asks per row.
        consent = dict(
            LogConsent.objects.filter(ticket_id__in=[row.id for row in rows]).values_list(
                "ticket_id", "approved"
            )
        )
        return tuple(_record(row, approved=consent.get(row.id, False)) for row in rows)

    def help_ticket_approved(self, ticket_id: int) -> bool:
        return LogConsent.objects.filter(
            ticket_id=ticket_id, ticket__kind=Ticket.Kind.HELP, approved=True
        ).exists()

    def logs(self, ticket_id: int) -> TicketRecord | None:
        ticket = (
            Ticket.objects.filter(pk=ticket_id, kind=Ticket.Kind.HELP)
            .select_related("log_consent")
            .first()
        )
        if ticket is None:
            return None
        consent = getattr(ticket, "log_consent", None)
        return _record(
            ticket,
            approved=bool(consent and consent.approved),
            decided=consent.decided if consent else None,
        )

    def lock(self, ticket_id: int) -> TicketRecord | None:
        ticket = Ticket.objects.select_for_update().filter(pk=ticket_id).first()
        return _record(ticket) if ticket else None

    def save_resolution(self, ticket_id: int, user_id: int, text: str, action: str, now) -> None:
        updates = {}
        if text:
            updates.update(
                response=text,
                responded=now,
                responded_by_id=user_id,
                status=Ticket.Status.RESPONDED,
            )
        if action == "close":
            updates.update(status=Ticket.Status.CLOSED, closed=now)
        if updates:
            Ticket.objects.filter(pk=ticket_id).update(**updates)
