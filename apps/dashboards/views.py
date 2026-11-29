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
from apps.charities.services import charity_names, history_links
from apps.events.services import get_history, hide_all_history, hide_history, record_event
from apps.recommendations.services import recommend_for
from apps.tools.services import maaser_summary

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


@require_GET
def owner_dashboard_view(request):
    """The charities this owner manages (§7.1.4). Approved charity owners only; else 404."""
    if not (request.user.is_authenticated and accounts.is_charity_owner(request.user.id)):
        raise Http404
    owned = []
    for charity_id in accounts.owned_charity_ids(request.user.id):
        name = charities.get_charity_name(charity_id)
        if name is not None:
            owned.append({"id": charity_id, "name": name})
    return render(request, "dashboards/owner.html", {"charities": owned})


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
    name = existing.charity_name if existing else charities.get_published_charity_name(charity_id)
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
    history = get_history(request.user.id)
    names = charity_names(item.charity_id for item in history)
    links = history_links(item.link_id for item in history if item.link_id is not None)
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
            "recommendations": recommend_for(request.user.id),
            "summary": maaser_summary(request.user.id),
        },
    )


@member_required
@require_POST
def hide(request: HttpRequest, event_id: int) -> HttpResponse:
    if not hide_history(request.user.id, event_id):
        raise Http404
    messages.success(request, "Activity hidden from your history.")
    return redirect("dashboards:member")


@member_required
@require_POST
def clear_history(request: HttpRequest) -> HttpResponse:
    hide_all_history(request.user.id)
    messages.success(request, "Your history was cleared.")
    return redirect("dashboards:member")


@member_required
@require_POST
def reject(request: HttpRequest, charity_id: int) -> HttpResponse:
    # Only a recommendation currently offered to this member may be rejected.
    if charity_id not in {item.id for item in recommend_for(request.user.id)}:
        raise Http404
    record_event(charity_id, "reject", user_id=request.user.id)
    messages.success(request, "Recommendation removed.")
    return redirect("dashboards:member")
