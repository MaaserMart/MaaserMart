"""Nav tabs that depend on the logged-in user's roles (D-YOSEF-stacked-roles).

The shared nav (apps.support.context_processors.nav) lists the same links for
everyone. These sit beside them: one tab per role on top of member, and
"My application" while an application is pending or was rejected.
"""

from dataclasses import dataclass
from functools import cache

from django.urls import reverse
from django.utils.functional import SimpleLazyObject

from apps.approvals import services as approvals

from .routing import dashboard_url
from .services import MEMBER, applicable_roles, can_use_chatbot, find_role, role_tabs


@dataclass(frozen=True)
class AccountTab:
    label: str
    url: str


def account_tabs(request) -> dict:
    """Lazy: a page that doesn't show these (an HTMX fragment, Django admin) pays no query."""

    @cache
    def state():
        return _state(getattr(request, "user", None))

    return {
        "account_tabs": SimpleLazyObject(lambda: state()[0]),
        "can_apply": SimpleLazyObject(lambda: state()[1]),
        "can_use_chatbot": SimpleLazyObject(lambda: state()[2]),
        # The nav hides the member-only links without it (§6.3.1, D-098): a rabbi
        # without the member role was offered "Maaser tools" and answered 404.
        "is_member": SimpleLazyObject(lambda: state()[3]),
    }


def _state(user):
    """The tabs, the "Apply" link, the chatbot, and whether this account is a member."""
    if user is None or not user.is_authenticated:
        return (), False, False, False
    # One role read for the whole nav: the tabs, the apply check and the chatbot
    # all used to call `find_role` separately (P4).
    roles = find_role(user)
    tabs = [AccountTab(label, dashboard_url(role)) for label, role in role_tabs(user, roles)]
    application = approvals.latest_application(user)
    if application is not None and application[1] != approvals.Status.APPROVED:
        tabs.append(AccountTab("My application", reverse("accounts:pending")))
    # One application at a time, and the member role is never an application, so the
    # link stays while a rabbi or owner application waits (D-098). A rejected one is
    # shown under "My application" and does not block the link (D-099).
    waiting = approvals.pending_application(user) is not None
    can_apply = bool(applicable_roles(user, roles, pending_application=waiting))
    return tuple(tabs), can_apply, can_use_chatbot(user, roles), MEMBER in roles
