"""The maaser tool pages — entries."""

from __future__ import annotations

from django.contrib import messages
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.charities import services as charities
from apps.tools.services import (
    DONATION,
    MAX_NOTE_LENGTH,
    TransactionError,
    delete_transaction,
    get_transaction,
    update_transaction,
)

from .guard import member_required
from .pages import LEDGERS

# Each ledger page's type, URL name and wording.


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
