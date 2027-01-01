"""The accounts services — landing."""

from __future__ import annotations

from apps.accounts import routing

from .roles import find_role

# One repository for the app, so a caller can swap it by passing another (the
# same seam the other apps use).


def dashboard_for(user):
    """Where login lands: a rabbi's, owner's or admin's dashboard first (D-YOSEF-stacked-roles).

    `accounts.routing` holds the table and imports nothing from this app, so this is a
    plain call instead of the function-level import the cycle used to force (#84).
    """
    return routing.dashboard_for_roles(find_role(user))


def regular_dashboard_for(user):
    """Where the nav's "Dashboard" goes: a member's member dashboard (D-YOSEF-stacked-roles)."""
    return routing.regular_dashboard_for_roles(find_role(user))
