"""The role dashboards — admin."""

from django.contrib import admin
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.approvals import services as approvals
from apps.support import services as support
from common.permissions import require_admin

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.


@require_GET
def admin_dashboard_view(request):
    """Links to the approval queue and Django admin (§6.2.13.1). Admins only; else 404."""
    require_admin(request)
    context = {
        # Django admin's header, nav and styles, so the dashboard looks like the rest of it.
        **admin.site.each_context(request),
        "title": "Admin dashboard",
        "pending_count": approvals.pending_count(),
        "ticket_count": support.count_unanswered_tickets(),
    }
    return render(request, "dashboards/admin.html", context)
