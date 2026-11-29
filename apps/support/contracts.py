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
