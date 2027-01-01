"""The maaser tool pages — pages."""

from __future__ import annotations

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.charities import services as charities
from apps.tools.services import (
    DONATION,
    INCOME,
    MAX_NOTE_LENGTH,
    TransactionError,
    add_transaction,
    list_transactions,
    maaser_summary,
)

from .guard import member_required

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


@member_required
def index(request: HttpRequest) -> HttpResponse:
    """The tools front page: what is owed now, and the way to each page."""
    return render(request, "tools/index.html", {"summary": maaser_summary(request.user.id)})


@member_required
def maaser(request: HttpRequest) -> HttpResponse:
    """The maaser calculator (FR 20): income / 10 − donations, never below zero."""
    context = {
        "summary": maaser_summary(request.user.id),
        # The entries the sums come from, so the page shows its working (site 3).
        "income_entries": list_transactions(request.user.id, INCOME),
        "donation_entries": list_transactions(request.user.id, DONATION),
    }
    return render(request, "tools/maaser.html", context)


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
