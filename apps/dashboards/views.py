"""Role dashboards (§6.2.1): the admin's, the rabbi's and the charity owner's so far."""

import functools

from django.contrib import admin, messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts import services as accounts
from apps.approvals import services as approvals
from apps.charities import services as charities
from apps.events import services as events
from apps.recommendations import services as recommendations
from apps.support import services as support
from apps.tools import services as tools

from .forms import HaskamaForm

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.
FROM_CHARITY = "charity"


@require_GET
@login_required
def dashboard_view(request):
    """The nav's "Dashboard": a member's own member dashboard (D-YOSEF-stacked-roles).

    Someone without the member role goes where login would send them. A rabbi's,
    owner's or admin's dashboard has its own nav tab.

    Each dashboard checks the role again on every request, so typing another
    role's address gets a 404, whatever the nav showed.
    """
    return redirect(accounts.regular_dashboard_for(request.user))


def _owned_ids(request):
    """The ids this charity owner manages; 404 for anyone else (§6.2.12.3)."""
    if not (request.user.is_authenticated and accounts.is_charity_owner(request.user.id)):
        raise Http404
    return accounts.owned_charity_ids(request.user.id)


def _totals(stats):
    """Overview numbers for an owner with several charities (§6.2.12.1)."""
    return {
        "views": sum(stat.views for stat in stats),
        "link_clicks": sum(stat.link_clicks for stat in stats),
        "reviews": sum(stat.review_summary.count for stat in stats),
        "approving_haskamas": sum(stat.approving_haskamas for stat in stats),
        "charities": len(stats),
    }


@require_GET
def owner_dashboard_view(request):
    """An owner's charities and their engagement (§6.2.12, FR 10). Owners only; else 404.

    One charity shows its full stats here; several show an overview and a link to
    each charity's own page (`owner_charity_view`). Only aggregate numbers are
    shown, never who visited or clicked (SRS 3.4.1).
    """
    stats = charities.get_charity_stats(_owned_ids(request))
    return render(
        request,
        "dashboards/owner.html",
        {"stats": stats, "totals": _totals(stats), "single": len(stats) == 1},
    )


@require_GET
def owner_charity_view(request, charity_id):
    """One owned charity's stats (§6.2.12.2). Someone else's id is a 404, like a missing one."""
    owned = _owned_ids(request)
    if charity_id not in owned:
        raise Http404
    stats = charities.get_charity_stats([charity_id])
    if not stats:
        raise Http404
    return render(
        request,
        "dashboards/owner.html",
        {"stats": stats, "totals": _totals(stats), "single": True},
    )


@require_GET
def admin_dashboard_view(request):
    """Links to the approval queue and Django admin (§6.2.13.1). Admins only; else 404."""
    if not (request.user.is_authenticated and request.user.is_admin):
        raise Http404
    context = {
        # Django admin's header, nav and styles, so the dashboard looks like the rest of it.
        **admin.site.each_context(request),
        "title": "Admin dashboard",
        "pending_count": approvals.pending_count(),
        "ticket_count": support.count_unanswered_tickets(),
    }
    return render(request, "dashboards/admin.html", context)


def _require_rabbi(request):
    """404 for anyone but an approved rabbi (§6.2.9.3). A visitor costs no query."""
    if not (request.user.is_authenticated and accounts.is_rabbi(request.user.id)):
        raise Http404


@require_GET
def rabbi_dashboard_view(request):
    """The rabbi's own haskamos and an "Add a haskama" search (§7.1.5, §6.2.9.1).

    The search box asks this same view for results as the rabbi types (htmx
    sends `HX-Request`, and only the results list comes back). Without
    JavaScript, the box submits as a normal form and the whole page shows them.
    """
    _require_rabbi(request)
    term = request.GET.get("q", "")
    results = charities.search_charities(term)
    if request.headers.get("HX-Request"):
        return render(
            request, "dashboards/_charity_results.html", {"results": results, "term": term}
        )
    context = {
        "haskamas": charities.list_own_haskamas(request.user.id),
        "results": results,
        "term": term,
    }
    return render(request, "dashboards/rabbi.html", context)


@require_http_methods(["GET", "POST"])
def rabbi_haskama_view(request, charity_id):
    """Write a haskama for one charity, or edit the one already written (UC-06, 1a).

    The haskama is found by (this rabbi, this charity), never by its own id, so
    there is no id here to swap for another rabbi's. Every check passes before
    the write: logged in, the rabbi role, the form, the charity.
    """
    _require_rabbi(request)
    back_to_charity = request.GET.get("from") == FROM_CHARITY
    existing = charities.get_haskama(request.user.id, charity_id)
    if request.method == "POST":
        form = HaskamaForm(request.POST)
        valid = form.is_valid()
    else:
        initial = (
            {"verdict": existing.verdict, "importance": existing.importance, "body": existing.body}
            if existing
            else {}
        )
        form, valid = HaskamaForm(initial=initial), False
    name = charities.get_published_charity_name(charity_id)
    if name is None:
        raise Http404
    if valid:
        outcome = charities.save_haskama(
            request.user.id,
            charity_id,
            form.cleaned_data["verdict"],
            form.cleaned_data["importance"],
            form.cleaned_data["body"],
        )
        refused = (charities.HaskamaOutcome.NOT_A_RABBI, charities.HaskamaOutcome.NO_SUCH_CHARITY)
        if outcome in refused:
            raise Http404  # Lost the role or the charity between the checks and the write.
        if back_to_charity:
            return redirect("charities:detail", charity_id=charity_id)
        return redirect("dashboards:rabbi")
    context = {
        "form": form,
        "charity_id": charity_id,
        "charity_name": name,
        "editing": existing is not None,
        "back_to_charity": back_to_charity,
        "action": reverse("dashboards:rabbi_haskama", args=[charity_id])
        + (f"?from={FROM_CHARITY}" if back_to_charity else ""),
    }
    return render(request, "dashboards/haskama_form.html", context)


def _supporter_only(request):
    """A technical supporter or an admin; anyone else gets a 404 (SRS 2.4, D-089)."""
    if request.user.is_authenticated and (
        request.user.is_admin or accounts.is_technical_supporter(request.user.id)
    ):
        return
    raise Http404


@require_http_methods(["GET", "POST"])
def supporter_dashboard_view(request):
    """A technical supporter's read-only view of help tickets (§6.3.4, SRS 2.4).

    A ticket carries the submitter's answer to the log question (D-090): without
    approval the page lists it without its text and offers no reply, because
    replying means reading what was not approved. An admin may open this page
    too and sees every ticket, as an admin may do everything (SRS 2.4).
    """
    _supporter_only(request)
    error = None
    if request.method == "POST":
        try:
            ticket_id = int(request.POST.get("ticket_id", ""))
        except ValueError:
            raise Http404 from None
        if not request.user.is_admin and not support.help_ticket_approved(ticket_id):
            # Nothing to answer: the submitter did not approve a supporter reading it.
            raise Http404
        try:
            support.resolve_ticket(
                ticket_id,
                request.user.id,
                request.POST.get("text", ""),
                support.RESPOND,
            )
        except support.TicketError as exc:
            error = str(exc)
        else:
            messages.success(request, f"Ticket {ticket_id} answered.")
            return redirect("dashboards:technical_supporter")
    return render(
        request,
        "dashboards/supporter.html",
        {
            "tickets": support.get_help_tickets(show_unapproved=request.user.is_admin),
            "admin_view": request.user.is_admin,
            "error": error,
            "max_body_length": support.MAX_BODY_LENGTH,
        },
    )


@require_GET
def supporter_logs_view(request, ticket_id):
    """One help ticket's record, readable because its submitter approved (D-090).

    Without approval the address is a 404, exactly like a ticket that does not
    exist, so a supporter cannot tell the two apart. An admin sees it either way.
    """
    _supporter_only(request)
    log = support.get_ticket_logs(ticket_id, request.user.id, is_admin=request.user.is_admin)
    if log is None or not (log.approved or request.user.is_admin):
        raise Http404
    return render(request, "dashboards/supporter_logs.html", {"log": log})


# --- The member's own dashboard (§6.2.7-6.2.11, D-077) -------------------------


def member_required(view):
    """Log in first; then 404 for anyone without the member role (D-YOSEF-member-check).

    Checked on every request, like the rabbi, owner and admin dashboards.
    """

    @login_required
    @functools.wraps(view)
    def wrapped(request, *args, **kwargs):
        if not accounts.is_member(request.user.id):
            raise Http404
        return view(request, *args, **kwargs)

    return wrapped


@member_required
@never_cache
@require_GET
def dashboard(request: HttpRequest) -> HttpResponse:
    """The member's page: their history and recommendations, and what they owe."""
    history = events.get_history(request.user.id)
    names = charities.charity_names(item.charity_id for item in history)
    links = charities.history_links(item.link_id for item in history if item.link_id is not None)
    return render(
        request,
        "dashboards/dashboard.html",
        {
            "history": [
                (
                    item,
                    names.get(item.charity_id, "Charity"),
                    links.get((item.charity_id, item.link_id)),
                )
                for item in history
            ],
            "recommendations": recommendations.recommend_for(request.user.id),
            "enough_history": recommendations.has_enough_history(request.user.id),
            "summary": tools.maaser_summary(request.user.id),
        },
    )


@member_required
@require_POST
def hide(request: HttpRequest, event_id: int) -> HttpResponse:
    if not events.hide_history(request.user.id, event_id):
        raise Http404
    messages.success(request, "Activity hidden from your history.")
    return redirect("dashboards:member")


@member_required
@require_POST
def clear_history(request: HttpRequest) -> HttpResponse:
    events.hide_all_history(request.user.id)
    messages.success(request, "Your history was cleared.")
    return redirect("dashboards:member")


@member_required
@require_POST
def reject(request: HttpRequest, charity_id: int) -> HttpResponse:
    # Only a recommendation currently offered to this member may be rejected.
    if charity_id not in {item.id for item in recommendations.recommend_for(request.user.id)}:
        raise Http404
    events.record_event(charity_id, "reject", user_id=request.user.id)
    messages.success(request, "Recommendation removed.")
    return redirect("dashboards:member")
