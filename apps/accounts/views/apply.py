"""The accounts pages — apply."""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.accounts import signup
from apps.accounts.forms import RabbiApplicationForm
from apps.accounts.routing import dashboard_url
from apps.accounts.services import (
    CHARITY_OWNER,
    RABBI,
    applicable_roles,
    dashboard_for,
    find_role,
)
from apps.approvals import services as approvals
from apps.charities import services as charities

from .signup_pages import (
    APPLICATION_URL_NAMES,
    APPLIED_ROLES,
    _next_application_url,
)


def _cannot_apply(request, role=None):
    """None if this user may apply; else where to send them (D-YOSEF-roles-separate).

    Any signed-in account may apply as a rabbi or charity owner, one application at
    a time: while one waits for an admin it is shown instead. A rejection is not a
    waiting application, so the account may ask again (D-099). A role already held,
    however it was given, can't be applied for (`role`; None means any role). An
    account with no role yet (a rabbi or owner who signed up but has not completed
    the application) may apply.
    """
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    waiting = approvals.pending_application_roles(request.user)
    applicable = applicable_roles(request.user, pending_applications=waiting)
    if role is not None and role not in applicable:
        # Held already, or asked for and still waiting: both are answered by the page
        # that says where that stands.
        return redirect(dashboard_url(role) if role not in waiting else "accounts:pending")
    if not applicable:
        return redirect(dashboard_for(request.user))
    return None


def _after_submit(request, outcome, role):
    """The application is in: step to the next one, or say where it stands."""
    if outcome is approvals.SubmitOutcome.ALREADY_GRANTED:
        return redirect(dashboard_url(role))
    signup.finish_application(request)
    return redirect(_next_application_url(request))


def _add_charity_url():
    """Where "Request a charity" goes, with `owner=1` ticking "I run this charity"."""
    return reverse("charities:add") + "?owner=1"


CLAIM_ERRORS = {
    approvals.SubmitOutcome.NO_SUCH_CHARITY: "That charity isn't in MaaserMart. Search again.",
}


@login_required
@require_http_methods(["GET", "POST"])
def rabbi_application_view(request):
    """The rabbi's details for the admin. The user is the one logged in, never from the URL."""
    elsewhere = _cannot_apply(request, RABBI)
    if elsewhere:
        return elsewhere
    form = RabbiApplicationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        outcome = approvals.submit_rabbi_request(
            request.user,
            form.cleaned_data["display_name"],
            form.cleaned_data["title"],
            batch_id=signup.signup_batch(request),
        )
        return _after_submit(request, outcome, RABBI)
    return render(request, "accounts/rabbi_application.html", {"form": form})


@login_required
@require_http_methods(["GET", "POST"])
def owner_application_view(request):
    """Find your charity and claim it (§6.2.2.1). The claimant is the one logged in.

    The search box asks this same view for results as the applicant types (htmx
    sends `HX-Request`, and only the results come back). Without JavaScript it
    submits as a normal form and the whole page shows them.
    """
    elsewhere = _cannot_apply(request, CHARITY_OWNER)
    if elsewhere:
        return elsewhere
    error = None
    status = 200
    if request.method == "POST":
        try:
            charity_id = int(request.POST.get("charity_id", ""))
        except ValueError:
            charity_id = None
        if charity_id is not None:
            outcome = approvals.submit_owner_claim(
                request.user, charity_id, batch_id=signup.signup_batch(request)
            )
            if outcome is not approvals.SubmitOutcome.NO_SUCH_CHARITY:
                return _after_submit(request, outcome, CHARITY_OWNER)
        error = CLAIM_ERRORS[approvals.SubmitOutcome.NO_SUCH_CHARITY]
        status = 400
    term = request.GET.get("q", "")
    results = charities.search_charities(term)
    context = {"results": results, "term": term}
    if request.headers.get("HX-Request"):
        return render(request, "accounts/_owner_charity_results.html", context)
    context.update(error=error, add_charity_url=_add_charity_url())
    return render(request, "accounts/owner_application.html", context, status=status)


@login_required
def apply_view(request):
    """Add a role: every one this account does not hold yet (D-098).

    Member is added at once from here; the other two are applications an admin
    decides. §6.2.2 and UC-02 make this the page a signed-in account uses to take
    a second role, so it must offer the member role as well (it did not).

    One application at a time (D-YOSEF-roles-separate) still holds: an account with
    one waiting for an admin is offered the member role only, which is not an
    application and is the one thing that makes the waiting account useful. A
    rejection frees the page for another try (D-099).
    """
    waiting = approvals.pending_application_roles(request.user)
    application = approvals.latest_application(request.user)
    applicable = applicable_roles(request.user, pending_applications=waiting)
    # A signup may ask for more than one role (D-100), so this page also says which
    # application is still to fill in — the half-finished step a closed tab leaves.
    unfinished = signup.next_application(request)
    if not applicable:
        if waiting:
            return redirect("accounts:pending")
        return redirect(dashboard_for(request.user))
    context = {"applicable": applicable, "application": application}
    if unfinished is not None:
        context["unfinished"] = {
            "role": unfinished,
            "url": reverse(APPLICATION_URL_NAMES[unfinished]),
        }
    return render(request, "accounts/choose_application.html", context)


@login_required
def pending_view(request):
    """The nav's "My application": the state of the applications this account sent.

    One job, per D-101: what was decided, or what is still waiting. What is left to
    *do* — an application a signup still owes — is the apply page's business, and it
    is one click away on every account that has one.
    """
    application = approvals.latest_application(request.user)
    if application is None:
        return redirect("accounts:apply")
    role, status = application
    context = {"role": role, "status": status}
    if status == approvals.Status.REJECTED:
        context["message"] = approvals.rejected_message(role)
    elif status == approvals.Status.APPROVED:
        # A request of another kind (a new charity) grants no role, so none can be missing.
        if role not in APPLIED_ROLES or APPLIED_ROLES[role] in find_role(request.user):
            context["message"] = (
                f"Your {role} application was approved. "
                f"Your {role} dashboard is in the menu at the top."
            )
        else:
            context["message"] = (
                f"Your {role} application was approved, but your account no longer has "
                f"that role. If you think this is a mistake, please email {settings.SUPPORT_EMAIL}."
            )
    return render(request, "accounts/pending.html", context)
