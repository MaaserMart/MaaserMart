"""The admin approval queue (§6.2.13, §7.1.6). Admins only; anyone else gets 404."""

from django.contrib import messages
from django.http import HttpResponseBadRequest, HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET

from common.permissions import require_admin

from . import services

DECIDE_MESSAGES = {
    services.DecideOutcome.NOT_FOUND: "That request no longer exists.",
    services.DecideOutcome.ALREADY_DECIDED: "Another admin already decided that request.",
    services.DecideOutcome.NOT_DECIDABLE: "That kind of request can't be decided here yet.",
    services.DecideOutcome.CHARITY_NOT_APPROVED: (
        "Approve the charity itself first; nobody can own a charity that isn't listed."
    ),
}


@require_GET
def queue_view(request):
    require_admin(request)
    batches = services.get_batches()
    items = [item for batch in batches for item in batch.items]
    context = {
        "batches": batches,
        "request_count": len(items),
        "decidable_count": sum(item.decidable for item in items),
    }
    return render(request, "approvals/queue.html", context)


def decide_view(request, request_id):
    # The admin check comes before the method check, so to anyone else even a GET
    # is a 404 and the route gives nothing away.
    require_admin(request)
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    decision = request.POST.get("decision")
    if decision not in ("approve", "reject"):
        return HttpResponseBadRequest("Choose approve or reject.")
    outcome = services.decide_request(request_id, decision == "approve", request.user)
    done = "Approved." if decision == "approve" else "Rejected."
    if outcome is services.DecideOutcome.DONE:
        messages.success(request, done)
    elif outcome is services.DecideOutcome.DONE_CLAIM_CLOSED:
        messages.success(request, f"{done} The request to own this charity was rejected with it.")
    elif outcome is services.DecideOutcome.DONE_EMAIL_FAILED:
        messages.warning(request, f"{done} The email to the applicant didn't send; write to them.")
    else:
        messages.error(request, DECIDE_MESSAGES[outcome])
    return redirect("approvals:queue")
