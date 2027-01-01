"""Data access for the maaser ledger (§5.2.18, SRS FR 20-22).

`TransactionRepository` is the interface the tools services depend on.
`DjangoTransactionRepository` is the one implementation that talks to Postgres;
a test can hand in a fake, and a different store later would be another class
rather than a change to the rules in `services.py`.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from django.db.models import Sum

from .models import Transaction

# The ledger has two kinds of line. Kept here because both the services and the
# repository name them in a filter.
INCOME = "income"
DONATION = "donation"


@dataclass(frozen=True)
class TransactionRecord:
    """One ledger row as the repository returns it, without model behaviour."""

    id: int
    user_id: int
    type: str
    amount: Decimal
    date: datetime.date
    note: str
    charity_id: int | None


class TransactionRepository(Protocol):
    """Every read and write the ledger services need."""

    def add(self, *, user_id: int, type: str, amount, date, note, charity_id) -> int:
        """Insert one line and return its id."""
        ...

    def list(self, user_id: int, type: str) -> tuple[TransactionRecord, ...]:
        """One member's lines of one kind, newest first."""
        ...

    def get(self, user_id: int, transaction_id: int) -> TransactionRecord | None:
        """One of the member's own lines, or None."""
        ...

    def update(self, transaction_id: int, **values) -> None:
        """Write the validated values to one line."""
        ...

    def delete(self, user_id: int, transaction_id: int) -> bool:
        """Delete one of the member's own lines; False when there was none."""
        ...

    def totals(self, user_id: int) -> dict[str, Decimal]:
        """Sum of each kind of line the member has."""
        ...


class DjangoTransactionRepository:
    """The ledger, read and written from the project database."""

    def add(self, *, user_id, type, amount, date, note, charity_id) -> int:
        return Transaction.objects.create(
            user_id=user_id,
            type=type,
            amount=amount,
            date=date,
            note=note or None,
            charity_id=charity_id,
        ).id

    def list(self, user_id: int, type: str) -> tuple[TransactionRecord, ...]:
        rows = Transaction.objects.filter(user_id=user_id, type=type).order_by("-date", "-id")
        return tuple(_record(row) for row in rows)

    def get(self, user_id: int, transaction_id: int) -> TransactionRecord | None:
        row = Transaction.objects.filter(user_id=user_id, pk=transaction_id).first()
        return _record(row) if row else None

    def update(self, transaction_id: int, **values) -> None:
        Transaction.objects.filter(pk=transaction_id).update(**values)

    def delete(self, user_id: int, transaction_id: int) -> bool:
        deleted, _ = Transaction.objects.filter(user_id=user_id, pk=transaction_id).delete()
        return bool(deleted)

    def totals(self, user_id: int) -> dict[str, Decimal]:
        rows = (
            Transaction.objects.filter(user_id=user_id)
            .values("type")
            .annotate(total=Sum("amount"))
            .order_by()
        )
        return {row["type"]: row["total"] for row in rows}


def _record(row: Transaction) -> TransactionRecord:
    return TransactionRecord(
        id=row.id,
        user_id=row.user_id,
        type=row.type,
        amount=row.amount,
        date=row.date,
        note=row.note or "",
        charity_id=row.charity_id,
    )
