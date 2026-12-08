"""The role dashboards — router."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.decorators.http import require_GET

from apps.accounts import services as accounts

# `?from=charity` sends the rabbi back to the charity page after saving. A
# fixed word, never a URL, so it cannot be turned into an open redirect.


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
