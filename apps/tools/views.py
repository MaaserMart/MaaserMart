"""The maaser tools pages under /tools/ (§6.3.1, SRS FR 20–22, D-027, D-074).

Members only. A role is no longer granted by another (D-YOSEF-roles-separate), so
signing in is not enough: a rabbi or owner without the member role gets the same
404 the member dashboard gives, and a visitor is sent to log in. tools calls
accounts' public `is_member`, the one dependency this app needs to keep that rule.
"""

from __future__ import annotations

import functools

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts import services as accounts
from apps.charities import services as charities

from .services import (
    DONATION,
    INCOME,
    MAX_NOTE_LENGTH,
    TransactionError,
    add_transaction,
    delete_transaction,
    get_transaction,
    list_transactions,
    maaser_summary,
    update_transaction,
)

# Each ledger page's type, URL name and wording.
LEDGERS = {
    INCOME: {
        "url_name": "tools:income",
        "title": "Income",
        "noun": "income",
        "intro": "Record what you earn. A tenth of it is maaser.",
    },
    DONATION: {
        "url_name": "tools:donations",
        "title": "Donations",
        "noun": "donation",
        "intro": "Record what you give. It counts against the maaser you owe.",
    },
}


def member_required(view):
    """Log in first; then 404 for a signed-in account without the member role."""

    @login_required
    @functools.wraps(view)
    def wrapped(request, *args, **kwargs):
        if not accounts.is_member(request.user.id):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapped


@member_required
def index(request: HttpRequest) -> HttpResponse:
    """The tools front page: what is owed now, and the way to each page."""
    return render(request, "tools/index.html", {"summary": maaser_summary(request.user.id)})


@member_required
def maaser(request: HttpRequest) -> HttpResponse:
    """The maaser calculator (FR 20): income / 10 − donations, never below zero."""
    return render(request, "tools/maaser.html", {"summary": maaser_summary(request.user.id)})


def _ledger(request: HttpRequest, type: str) -> HttpResponse:
    ledger = LEDGERS[type]
    error = None
    if request.method == "POST":
        try:
            add_transaction(
                request.user.id,
                type,
                request.POST.get("amount", ""),
                request.POST.get("date", ""),
                request.POST.get("note", ""),
                charity_id=request.POST.get("charity"),
            )
        except TransactionError as exc:
            error = str(exc)
        else:
            messages.success(request, f"Added the {ledger['noun']}.")
            # Post/redirect/get, so a refresh does not record it twice.
            return redirect(ledger["url_name"])
    entries = list_transactions(request.user.id, type)
    context = {
        "ledger": ledger,
        "type": type,
        "entries": entries,
        "total": sum((entry.amount for entry in entries), start=0),
        "error": error,
        "form": request.POST if error else {},
        "today": timezone.localdate().isoformat(),
        "max_note_length": MAX_NOTE_LENGTH,
        "show_charity": type == DONATION,
    }
    if type == DONATION:
        # The picker is a plain GET search plus a hidden id, the same shape the
        # report page uses, so no script is needed to choose a charity (D-091).
        query = request.GET.get("q", "").strip()
        picked = (
            request.POST.get("charity") if request.method == "POST" else request.GET.get("charity")
        )
        context.update(
            {
                "query": query,
                "matches": charities.find_charities_by_name(query) if query else (),
                "chosen": charities.get_charity_choice(picked),
            }
        )
    return render(request, "tools/ledger.html", context, status=400 if error else 200)


@member_required
def income(request: HttpRequest) -> HttpResponse:
    """Income history and the form to add to it (FR 21)."""
    return _ledger(request, INCOME)


@member_required
def donations(request: HttpRequest) -> HttpResponse:
    """Donation history and the form to add to it (FR 22)."""
    return _ledger(request, DONATION)


@member_required
def edit(request: HttpRequest, type: str, transaction_id: int) -> HttpResponse:
    """Change one of the member's entries (SRS FR 20/21: add, edit or delete).

    A type the URL does not name, or an id that is not this member's row of that
    type, is a 404. The same checks as a new entry run before the write, so an
    edit cannot put a value into the ledger that adding would have refused.
    """
    ledger = LEDGERS.get(type)
    entry = get_transaction(request.user.id, transaction_id) if ledger else None
    if entry is None or entry.type != type:
        raise Http404
    error = None
    if request.method == "POST":
        try:
            if not update_transaction(
                request.user.id,
                transaction_id,
                request.POST.get("amount", ""),
                request.POST.get("date", ""),
                request.POST.get("note", ""),
                # The form always sends the field, empty meaning "no charity".
                # A caller that omits it keeps the row's current charity.
                charity_id=(
                    request.POST.get("charity") if "charity" in request.POST else entry.charity_id
                ),
            ):
                raise Http404
        except TransactionError as exc:
            error = str(exc)
        else:
            messages.success(request, f"Updated the {ledger['noun']}.")
            return redirect(ledger["url_name"])
    form = (
        request.POST
        if error
        else {
            "amount": entry.amount,
            "date": entry.date.isoformat(),
            "note": entry.note,
            "charity": entry.charity_id,
        }
    )
    show_charity = type == DONATION
    query = request.GET.get("q", "").strip() if show_charity else ""
    picked = request.POST.get("charity") if request.method == "POST" else request.GET.get("charity")
    if picked is None:
        picked = entry.charity_id
    context = {
        "ledger": ledger,
        "type": type,
        "entry": entry,
        "form": form,
        "error": error,
        "today": timezone.localdate().isoformat(),
        "max_note_length": MAX_NOTE_LENGTH,
        "show_charity": show_charity,
    }
    if show_charity:
        context.update(
            {
                "query": query,
                "matches": charities.find_charities_by_name(query) if query else (),
                "chosen": charities.get_charity_choice(picked),
            }
        )
    return render(
        request,
        "tools/edit.html",
        context,
        status=400 if error else 200,
    )


@member_required
@require_POST
def delete(request: HttpRequest, type: str, transaction_id: int) -> HttpResponse:
    """Remove one of the member's own entries and return to its page."""
    ledger = LEDGERS.get(type)
    if ledger is None or not delete_transaction(request.user.id, transaction_id):
        # Someone else's id looks the same as a missing one.
        raise Http404
    messages.success(request, f"Removed the {ledger['noun']}.")
    return redirect(ledger["url_name"])
