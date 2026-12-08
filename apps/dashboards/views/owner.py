"""The role dashboards — owner."""

from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.accounts import services as accounts
from apps.charities import services as charities

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.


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
