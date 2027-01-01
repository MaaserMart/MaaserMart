"""The role dashboards — member."""

import functools

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from apps.accounts import services as accounts
from apps.charities import services as charities
from apps.events import services as events
from apps.recommendations import services as recommendations
from apps.tools import services as tools

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.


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
