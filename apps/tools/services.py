"""Public interface of the tools app (§6.1: income and donation CRUD, maaser calculation).

Other apps call only the functions defined here, never this app's models. Every
function takes the member's user id and touches only that member's rows, so a
caller cannot read or delete someone else's ledger by passing a row id.
"""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.utils import timezone

from apps.charities import services as charities

from .repositories import DjangoTransactionRepository, TransactionRepository

INCOME = "income"
DONATION = "donation"

# The column is Decimal(12, 2): anything at or above this cannot be stored.
MAX_AMOUNT = Decimal("9999999999.99")
MAX_NOTE_LENGTH = 500
MAASER_RATE = Decimal("0.10")
CENT = Decimal("0.01")


class TransactionError(ValueError):
    """An entry that cannot be saved as given; the message is safe to show."""


@dataclass(frozen=True)
class Entry:
    """One ledger line as the tools pages show it."""

    id: int
    type: str
    amount: Decimal
    date: datetime.date
    note: str
    # A donation may name the charity it went to (SRS FR 20, D-091); income never does.
    charity_id: int | None = None
    charity_name: str | None = None


@dataclass(frozen=True)
class MaaserSummary:
    """The calculator's answer (§6.4 Maaser Calculator) and the totals behind it."""

    income: Decimal
    donations: Decimal
    # One tenth of income, to the cent.
    due: Decimal
    # due − donations, clamped at zero: maaser cannot be given before the fact (§6.3).
    owed: Decimal
    # What donations exceed `due` by. Shown, never subtracted from future income.
    given_beyond: Decimal


def _clean_amount(raw) -> Decimal:
    try:
        amount = Decimal(str(raw).strip().replace(",", ""))
    except (InvalidOperation, AttributeError):
        raise TransactionError("Enter the amount as a number, like 1250.00.") from None
    if not amount.is_finite():
        raise TransactionError("Enter the amount as a number, like 1250.00.")
    if amount != amount.quantize(CENT):
        raise TransactionError("Amounts go to the cent at most.")
    if amount <= 0:
        # The table refuses it too (D-055); this is the readable version.
        raise TransactionError("The amount must be more than zero.")
    if amount > MAX_AMOUNT:
        raise TransactionError("That amount is too large.")
    return amount


def _clean_date(raw) -> datetime.date:
    if raw in (None, ""):
        return timezone.localdate()
    if isinstance(raw, datetime.date):
        date = raw
    else:
        try:
            date = datetime.date.fromisoformat(str(raw).strip())
        except ValueError:
            raise TransactionError("Enter the date as YYYY-MM-DD.") from None
    if date > timezone.localdate():
        raise TransactionError("The date cannot be in the future.")
    return date


def _clean_charity(type: str, charity_id) -> int | None:
    """The charity a donation names, checked through charities' own service (D-091).

    None means "no charity" and is the only answer income accepts: a charity on an
    income line would be a statement about money the member received. An id that is
    not a published charity is refused here rather than stored, exactly like a
    picker choice that went stale.
    """
    if charity_id in (None, ""):
        return None
    if type != DONATION:
        raise TransactionError("An income line cannot name a charity.")
    choice = charities.get_charity_choice(charity_id)
    if choice is None:
        raise TransactionError("Choose a charity from the list.")
    return choice.id


def _entries(rows) -> list[Entry]:
    """Repository records with their charity's name, in one lookup rather than one each."""
    rows = list(rows)
    names = charities.get_charity_choices(row.charity_id for row in rows)
    return [
        Entry(
            id=row.id,
            type=row.type,
            amount=row.amount,
            date=row.date,
            note=row.note,
            charity_id=row.charity_id,
            charity_name=names[row.charity_id].name if row.charity_id in names else None,
        )
        for row in rows
    ]


def add_transaction(
    user_id: int,
    type: str,
    amount,
    date=None,
    note: str = "",
    charity_id=None,
    repository: TransactionRepository | None = None,
) -> int:
    """Record one income or donation for a member. Returns the new row's id.

    `date` defaults to today (D-055). Future dates are refused: the ledger is
    what already happened, and a future donation would lower maaser owed today.
    A donation may name a charity (SRS FR 20, D-091); an income line may not.
    """
    if type not in (INCOME, DONATION):
        raise TransactionError("Choose income or donation.")
    note = (note or "").strip()
    if len(note) > MAX_NOTE_LENGTH:
        raise TransactionError(f"Keep the note under {MAX_NOTE_LENGTH} characters.")
    repository = repository or DjangoTransactionRepository()
    return repository.add(
        user_id=user_id,
        type=type,
        amount=_clean_amount(amount),
        date=_clean_date(date),
        note=note,
        charity_id=_clean_charity(type, charity_id),
    )


def list_transactions(
    user_id: int, type: str, repository: TransactionRepository | None = None
) -> list[Entry]:
    """A member's income or donations, newest first, with a donation's charity named."""
    repository = repository or DjangoTransactionRepository()
    return _entries(repository.list(user_id, type))


def get_transaction(
    user_id: int, transaction_id: int, repository: TransactionRepository | None = None
) -> Entry | None:
    """One of the member's own entries, or None. Someone else's id reads as missing."""
    repository = repository or DjangoTransactionRepository()
    record = repository.get(user_id, transaction_id)
    entries = _entries([record]) if record else []
    return entries[0] if entries else None


def update_transaction(
    user_id: int,
    transaction_id: int,
    amount,
    date=None,
    note: str = "",
    charity_id=None,
    repository: TransactionRepository | None = None,
) -> bool:
    """Change one of the member's own entries (SRS FR 20/21).

    The values pass the same checks as a new entry: a ledger is edited, not
    exempted from its rules. A donation's charity can be set, changed or cleared
    here, which SRS FR 20 names explicitly; an income line still accepts none.
    False when the id is not this member's row, which the page answers with a
    404 exactly like a missing id.
    """
    repository = repository or DjangoTransactionRepository()
    row = repository.get(user_id, transaction_id)
    if row is None:
        return False
    note = (note or "").strip()
    if len(note) > MAX_NOTE_LENGTH:
        raise TransactionError(f"Keep the note under {MAX_NOTE_LENGTH} characters.")
    repository.update(
        transaction_id,
        amount=_clean_amount(amount),
        date=_clean_date(date),
        note=note or None,
        charity_id=_clean_charity(row.type, charity_id),
    )
    return True


def delete_transaction(
    user_id: int, transaction_id: int, repository: TransactionRepository | None = None
) -> bool:
    """Remove one of the member's own entries. False when there was none to remove."""
    repository = repository or DjangoTransactionRepository()
    return repository.delete(user_id, transaction_id)


def maaser_summary(user_id: int, repository: TransactionRepository | None = None) -> MaaserSummary:
    """income / 10 − donations for one member, never below zero (§6.4, §6.3).

    All of a member's amounts are taken to be in one currency (§6.3.1).
    """
    repository = repository or DjangoTransactionRepository()
    totals = repository.totals(user_id)
    income = totals.get(INCOME) or Decimal("0.00")
    donations = totals.get(DONATION) or Decimal("0.00")
    due = (income * MAASER_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    balance = due - donations
    zero = Decimal("0.00")
    return MaaserSummary(
        income=income,
        donations=donations,
        due=due,
        owed=max(balance, zero),
        given_beyond=max(-balance, zero),
    )


def maaser_owed(user_id: int, repository: TransactionRepository | None = None) -> Decimal:
    """Just the amount still owed, for callers such as the member dashboard."""
    return maaser_summary(user_id, repository).owed
