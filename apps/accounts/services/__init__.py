"""The accounts services, split by what they answer (D-101)."""

from apps.accounts.repositories import RabbiIdentity

from .identities import (
    emails,
    rabbi_identities,
    save_rabbi_profile,
    search_rabbis,
    usernames,
)
from .landing import (
    dashboard_for,
    regular_dashboard_for,
)
from .notify import (
    notify_user,
)
from .roles import (
    _ROLE_ORDER,
    ADMIN,
    CHARITY_OWNER,
    CHATBOT_ROLES,
    MEMBER,
    RABBI,
    ROLE_TAB_LABELS,
    add_charity_owner,
    applicable_roles,
    can_use_chatbot,
    find_role,
    grant_member_role,
    grant_role,
    is_charity_owner,
    is_member,
    is_rabbi,
    is_technical_supporter,
    owned_charity_ids,
    role_tabs,
    sync_charity_owner_role,
)
from .signup import (
    SignupOutcome,
    create_account,
    create_signup_account,
    enqueue_signup_code,
    submit_member_signup,
)

__all__ = [
    "ADMIN",
    "CHARITY_OWNER",
    "CHATBOT_ROLES",
    "MEMBER",
    "RABBI",
    "ROLE_TAB_LABELS",
    "RabbiIdentity",
    "SignupOutcome",
    "_ROLE_ORDER",
    "add_charity_owner",
    "applicable_roles",
    "can_use_chatbot",
    "create_account",
    "create_signup_account",
    "dashboard_for",
    "emails",
    "enqueue_signup_code",
    "find_role",
    "grant_member_role",
    "grant_role",
    "is_charity_owner",
    "is_member",
    "is_rabbi",
    "is_technical_supporter",
    "notify_user",
    "owned_charity_ids",
    "rabbi_identities",
    "regular_dashboard_for",
    "role_tabs",
    "save_rabbi_profile",
    "search_rabbis",
    "submit_member_signup",
    "sync_charity_owner_role",
    "usernames",
]
