"""Where each role's dashboard lives, and which one a stack of roles lands on (#84).

This module answers only "which address", never "who is this user": it takes the
roles it is given. That is what keeps it out of the import cycle between `login`
(which reads roles to choose a destination) and `services` (which other apps call,
and which therefore may not import `login`).

Before this, the table lived in `login.py` and `services.dashboard_for` reached it
through a function-level import, with a comment explaining the cycle. Now both
read a module that imports neither.
"""

from __future__ import annotations

from django.urls import NoReverseMatch, reverse

# Where each role lands after login (§6.2.1.6). A role whose dashboard does not
# exist yet lands on the home page instead, so a half-built app still logs in.
DASHBOARD_URL_NAMES: dict[str, str] = {
    "member": "dashboards:member",
    "rabbi": "dashboards:rabbi",
    "charity_owner": "dashboards:charity_owner",
    "technical_supporter": "dashboards:technical_supporter",
    "admin": "dashboards:admin",
}

CHOOSER_URL_NAME = "accounts:choose_dashboard"
HOME_URL_NAME = "home"
MEMBER_ROLE = "member"


def url_or_home(name: str) -> str:
    """The address of `name`, or the home page while that URL does not exist."""
    try:
        return reverse(name)
    except NoReverseMatch:
        return reverse(HOME_URL_NAME)


def dashboard_url(role: str) -> str:
    """The dashboard one role lands on."""
    return url_or_home(DASHBOARD_URL_NAMES[role])


def dashboard_for_roles(roles: list[str]) -> str:
    """Where a user holding `roles` lands (§6.2.1.5, D-YOSEF-roles-separate).

    The design gives every role its own dashboard and a chooser to anyone who
    holds more than one. A single role lands on its own dashboard; an account
    with no role (staff, or an applicant waiting for approval) goes home, where
    Django admin is linked.
    """
    dashboards = [role for role in roles if role in DASHBOARD_URL_NAMES]
    if len(dashboards) > 1:
        return url_or_home(CHOOSER_URL_NAME)
    if dashboards:
        return dashboard_url(dashboards[0])
    return reverse(HOME_URL_NAME)


def regular_dashboard_for_roles(roles: list[str]) -> str:
    """The nav's "Dashboard": the member dashboard for a member, else where login lands.

    A member who also holds another role gets that role's tab beside this link; a
    rabbi or owner with no member role lands on their own dashboard from here.
    """
    if MEMBER_ROLE in roles:
        return dashboard_url(MEMBER_ROLE)
    return dashboard_for_roles(roles)
