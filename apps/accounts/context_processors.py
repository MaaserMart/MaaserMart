"""Nav tabs that depend on the logged-in user's roles (D-YOSEF-stacked-roles).

The shared nav (apps.support.context_processors.nav) lists the same links for
everyone. These sit beside them: one tab per role on top of member, and
"My application" while an application is pending or was rejected.
"""

from dataclasses import dataclass

from django.urls import reverse

from apps.approvals import services as approvals

from .login import dashboard_url
from .services import applicable_roles, role_tabs


@dataclass(frozen=True)
class AccountTab:
    label: str
    url: str


def account_tabs(request) -> dict:
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"account_tabs": (), "can_apply": False}
    tabs = [AccountTab(label, dashboard_url(role)) for label, role in role_tabs(user)]
    application = approvals.latest_application(user)
    if application is not None and application[1] != approvals.Status.APPROVED:
        tabs.append(AccountTab("My application", reverse("accounts:pending")))
    # One application per account: the "Apply" link is only for those who haven't,
    # and who don't hold every role there is to apply for.
    can_apply = application is None and bool(applicable_roles(user))
    return {"account_tabs": tuple(tabs), "can_apply": can_apply}
