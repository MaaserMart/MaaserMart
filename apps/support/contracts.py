"""Values support hands to its own templates (D-073).

A ticket as the admin queue shows it, as plain data: no model instance and no
foreign key is carried across, so the view and its template never reach for a
row another table owns. Same shape as `apps/charities/contracts.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class TicketCard:
    """One ticket as the admin queue shows it."""

    id: int
    kind: str
    kind_label: str
    body: str
    email: str | None
    # False for a guest: the queue labels the ticket "guest" (§6.3 failure paths).
    from_member: bool
    charity_id: int | None
    charity_name: str | None
    status: str
    status_label: str
    response: str | None
    responded: datetime | None
    created: datetime
    # The submitter's answer to "may a technical supporter read this ticket's
    # logs?" (D-090). False when there is no consent row at all, e.g. a report.
    logs_approved: bool = False


@dataclass(frozen=True)
class TicketLog:
    """What MaaserMart holds about one help ticket, for a supporter it may read (D-090).

    `approved` is the submitter's answer and `decided` when they gave it. There is
    no per-request server log in the app, so the ticket's own record — what was
    filed, the answer and when — is the "necessary information" SRS 2.4 lets an
    approved supporter read. Nothing here identifies anyone beyond the address the
    submitter chose to file with.
    """

    ticket_id: int
    approved: bool
    decided: datetime | None
    filed: datetime
    answered: datetime | None
    closed: datetime | None
    status_label: str
    body: str
    response: str | None
