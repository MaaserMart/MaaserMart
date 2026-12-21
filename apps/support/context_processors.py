"""The nav bar's links, so the template cannot advertise a page that 404s.

The nav is the site's promise about where a visitor can go (D-026 fixes the
paths; D-009 groups them by app). Each entry below names a URL *pattern*, not a
string, so the nav appears the day the page lands and disappears if a route is
renamed — the failure mode the audit found was eight hand-written hrefs of which
seven answered 404 (B1, S4, A1).

This lives in support because §6.1 lets support depend on nothing and the nav
belongs to no single app; `reverse()` needs no dependency at all.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse
from django.utils.functional import SimpleLazyObject

from .services import count_unanswered_tickets


@dataclass(frozen=True)
class NavDestination:
    """One link in the nav, already resolved to a path.

    `members_only` says the page behind it is for members (§6.3.1: the maaser tools
    are "access to members only"). Support may not ask who the visitor is — §6.1
    lets this app depend on nothing — so it only records the rule and the template
    applies it, with the member answer the accounts context processor already reads
    (D-098).
    """

    label: str
    url: str
    members_only: bool = False
    slot: str = "lead"
    current: bool = False


# §7.2's nav (D-026, D-027). The account links are separate because they change
# with the session (D-033). Requesting and reporting a charity are buttons on
# the charity pages, not nav links (D-YOSEF-charity-buttons).
#
# The slot is where the site 3 bar puts the link (D-111): "lead" before the
# role tabs, "end" after them, "tail" in the small grey group at the right.
# A link whose page has sub-pages (the listing's /charity/<id>/) is current on
# them too; the dashboard is not, because each role tab is its own sub-page.
NAV_DESTINATIONS: tuple[tuple[str, str, bool, str], ...] = (
    ("charities:listing", "Charities", False, "lead"),
    ("dashboards:dashboard", "Dashboard", False, "lead"),
    ("support:help", "Help", False, "end"),
    ("tools:index", "Maaser tools", True, "tail"),
)
PREFIX_CURRENT = frozenset({"charities:listing", "tools:index"})


@dataclass(frozen=True)
class TicketAlert:
    """The admin nav's ticket badge: how many tickets await an answer (D-093)."""

    label: str
    url: str
    count: int


QUEUE_URL_NAME = "support_admin:tickets"

LOGIN_URL_NAME = "accounts:login"
SIGNUP_URL_NAME = "accounts:signup"
LOGOUT_URL_NAME = "accounts:logout"
# The chatbot is a corner panel on every page, not a nav link (§7, D-076).
CHATBOT_URL_NAME = "chatbot:panel"


def _url_of(name: str) -> str | None:
    """The path of a URL pattern, or None while that page does not exist."""
    try:
        return reverse(name)
    except NoReverseMatch:
        return None


def _ticket_alert(request) -> TicketAlert | None:
    """The badge for an admin with unanswered tickets; None for everyone else.

    Lazy, so a visitor or non-admin page pays no query (the template only reads
    it inside the signed-in block).
    """
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or not user.is_admin:
        return None
    count = count_unanswered_tickets()
    if not count:
        return None
    return TicketAlert(label=f"Tickets ({count})", url=reverse(QUEUE_URL_NAME), count=count)


def nav(request) -> dict:
    """The nav's destinations for this request.

    A page that has not shipped yet contributes no link at all, rather than a
    link to a 404. The bar is then short, which is honest: the alternative was
    eight destinations and seven dead ends.
    """
    path = getattr(request, "path", "")
    destinations = [
        NavDestination(
            label=label,
            url=url,
            members_only=members_only,
            slot=slot,
            current=path == url or (name in PREFIX_CURRENT and path.startswith(url)),
        )
        for name, label, members_only, slot in NAV_DESTINATIONS
        if (url := _url_of(name)) is not None
    ]
    return {
        "nav": {
            "destinations": destinations,
            "lead": [d for d in destinations if d.slot == "lead"],
            "end": [d for d in destinations if d.slot == "end"],
            "tail": [d for d in destinations if d.slot == "tail"],
            "login_url": _url_of(LOGIN_URL_NAME),
            "signup_url": _url_of(SIGNUP_URL_NAME),
            "logout_url": _url_of(LOGOUT_URL_NAME),
            "chatbot_url": _url_of(CHATBOT_URL_NAME),
            "ticket_alert": SimpleLazyObject(lambda: _ticket_alert(request)),
        }
    }
