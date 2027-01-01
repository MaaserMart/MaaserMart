"""The accounts services — roles."""

from __future__ import annotations

from django.db import transaction

from apps.accounts.models import RoleAssignment

from ._repository import _repo

# One repository for the app, so a caller can swap it by passing another (the
# same seam the other apps use).


ADMIN = "admin"


MEMBER = RoleAssignment.Role.MEMBER.value


RABBI = RoleAssignment.Role.RABBI.value


CHARITY_OWNER = RoleAssignment.Role.CHARITY_OWNER.value


_ROLE_ORDER = [
    RoleAssignment.Role.MEMBER,
    RoleAssignment.Role.RABBI,
    RoleAssignment.Role.CHARITY_OWNER,
    RoleAssignment.Role.TECHNICAL_SUPPORTER,
    ADMIN,
]


def find_role(user):
    """Return the roles a user holds, e.g. ["member", "rabbi"] (§6.2.1.5).

    Only granted roles are returned. A pending rabbi or owner request is not
    a role yet: its ROLE_ASSIGNMENT row is created when an admin approves it.
    "admin" is included when user.is_admin. One query; none for a visitor who
    isn't logged in.
    """
    if not user.is_authenticated:
        return []
    roles = _repo.roles(user.pk)
    if user.is_admin:
        roles.add(ADMIN)
    return [str(role) for role in _ROLE_ORDER if role in roles]


def is_rabbi(user_id) -> bool:
    """Whether this user holds the rabbi role, i.e. an admin approved them (§6.2.9.3).

    By id, so a service can check the author of a write without a user object.
    None (a visitor) is never a rabbi and costs no query.
    """
    return _repo.has_role(user_id, RoleAssignment.Role.RABBI)


def is_member(user_id) -> bool:
    """Whether this user holds the member role, whatever other roles they hold too.

    None (a visitor) is never a member and costs no query.
    """
    return _repo.has_role(user_id, RoleAssignment.Role.MEMBER)


def is_technical_supporter(user_id) -> bool:
    """Whether this user holds the technical supporter role (§2.4).

    None (a visitor) is never a supporter and costs no query.
    """
    return _repo.has_role(user_id, RoleAssignment.Role.TECHNICAL_SUPPORTER)


def is_charity_owner(user_id) -> bool:
    """Whether this user holds the charity owner role, i.e. an admin approved a claim.

    None (a visitor) is never an owner and costs no query.
    """
    return _repo.has_role(user_id, CHARITY_OWNER)


def grant_role(user_id, role):
    """Give a user a role (§6.2.13.5). Granting a role they already hold changes nothing."""
    _repo.add_role(user_id, role)


def grant_member_role(user_id):
    """Make an existing account a member, for a signed-in user adding that role.

    A user may hold several roles (§2.4) but no role grants another automatically
    (D-YOSEF-roles-separate), so this is a deliberate action, never a side effect
    of approving a rabbi or charity owner.
    """
    grant_role(user_id, RoleAssignment.Role.MEMBER)


def add_charity_owner(user_id, charity_id):
    """Make a user an owner of a charity (§5.2.4) and give them the charity owner role.

    Called when an admin approves an owner claim. Adding an owner twice changes nothing.
    """
    with transaction.atomic():
        _repo.add_ownership(user_id, charity_id)
        grant_role(user_id, CHARITY_OWNER)


def sync_charity_owner_role(user_id):
    """Make the charity-owner role follow the ownership rows.

    A CHARITY_OWNER row added or removed in Django admin bypassed the approval
    queue, so the role and the rows disagreed: a new row gave no dashboard (a
    404) and a removed one left the dashboard open (C5). Any ownership grants
    the role; the last removal revokes it.
    """
    with transaction.atomic():
        role = RoleAssignment.Role.CHARITY_OWNER
        if _repo.owns_something(user_id):
            _repo.add_role(user_id, role)
        else:
            _repo.remove_role(user_id, role)


def owned_charity_ids(user_id) -> list[int]:
    """The charities this user owns (§5.2.4), oldest ownership first."""
    return _repo.owned_charity_ids(user_id)


ROLE_TAB_LABELS = {
    ADMIN: "Admin",
    RABBI: "Rabbi dashboard",
    CHARITY_OWNER: "Charity owner dashboard",
}


def role_tabs(user, roles=None):
    """Nav tabs beside the shared "Dashboard" link, as (label, role).

    A member's "Dashboard" is the member dashboard, so each role held on top of
    it gets a tab of its own. A rabbi or owner with no member role is sent to
    their own dashboard by "Dashboard" itself, so they get no second link to it.
    An admin is not a role assignment and always gets the admin tab. `roles` is
    the same shortcut `applicable_roles` takes (P4).
    """
    roles = find_role(user) if roles is None else roles
    tabs = []
    if MEMBER in roles:
        tabs += [(ROLE_TAB_LABELS[role], role) for role in (RABBI, CHARITY_OWNER) if role in roles]
    if ADMIN in roles:
        tabs.append((ROLE_TAB_LABELS[ADMIN], ADMIN))
    return tabs


CHATBOT_ROLES = frozenset(
    {
        RoleAssignment.Role.MEMBER,
        RoleAssignment.Role.CHARITY_OWNER,
        RoleAssignment.Role.RABBI,
    }
)


def can_use_chatbot(user, roles=None) -> bool:
    """Whether this user may use the chatbot (§6.3.2).

    Takes a user object because the panel and the nav both ask on every page; an
    anonymous user costs no query. `roles`, when a caller already has them, saves
    the query this would otherwise make (P4).
    """
    if user is None or not user.is_authenticated:
        return False
    if user.is_admin:
        return True
    if roles is not None:
        return any(role in CHATBOT_ROLES for role in roles)
    return bool(_repo.roles(user.pk) & CHATBOT_ROLES)


def applicable_roles(user, roles=None, pending_applications=()):
    """Every role this account does not hold and can still add (D-098).

    Member is on the list. §6.2.2's permission is about the role a user already
    holds — "a member cannot sign up for another member account, and a rabbi cannot
    sign up for another rabbi account" — which makes member a thing a rabbi or an
    owner signs up for, and UC-02 says so outright: "allows members of one role to
    sign up for other roles". A member is added at once, with no application and no
    email; a rabbi or charity owner is applied for and waits for an admin.

    `pending_applications` is the one-at-a-time-per-role rule (D-100): a role whose
    application is still waiting for an admin is not offered again. Member is never
    an application, so it is always on offer while the account does not hold it.

    `roles` lets a caller that has already asked `find_role` pass the answer, so
    one page does not read the same rows twice (P4).
    """
    held = find_role(user) if roles is None else roles
    return [
        role
        for role in (MEMBER, RABBI, CHARITY_OWNER)
        if role not in held and role not in pending_applications
    ]
