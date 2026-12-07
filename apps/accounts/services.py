"""Public interface of the accounts app.

Other apps call only the functions defined here, never this app's models, so a
caller asks for "who is this rabbi" or "what is this member called" and not for
a view of USER or RABBI_PROFILE (D-006).
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.db.models import Q

from . import routing
from .models import CharityOwner, RabbiProfile, RoleAssignment, User
from .tasks import send_notice, send_signup_code


@dataclass(frozen=True)
class RabbiIdentity:
    """A rabbi's public identity, as §5.2.3 stores it.

    `user_id` is USER's id, not RABBI_PROFILE's: HASKAMA stores the user, and
    the listing's filter compares user ids (D-045, audit Q3).
    """

    user_id: int
    display_name: str
    title: str | None

    @property
    def label(self) -> str:
        """The name as it is shown: title and name when there is a title.

        A rabbi may type his title into the name too ("Rabbi Moshe Cohen" with the
        title "Rabbi"); the title is then not added a second time.
        """
        if not self.title or self.display_name.lower().startswith(self.title.lower() + " "):
            return self.display_name
        return f"{self.title} {self.display_name}"


def search_rabbis(term: str = "") -> tuple[RabbiIdentity, ...]:
    """Every rabbi's public identity, optionally narrowed by a typed term (§6.2.4).

    The listing's Haskamos filter needs this list (D-045), and the charity page
    needs the identity of the rabbis who endorsed one charity. `term` matches
    the display name and the account name, case-insensitively, so a search box
    can be put on the group later without a second function. An empty term
    returns every rabbi, which is what the filter's checkbox list shows.
    """
    # Only approved rabbis: a pending or rejected applicant also has a profile
    # (§6.2.2.5 saves it with the request), but must not appear as a rabbi.
    profiles = (
        RabbiProfile.objects.filter(user__role_assignments__role=RoleAssignment.Role.RABBI)
        .select_related("user")
        .order_by("display_name", "user_id")
    )
    if term.strip():
        needle = term.strip()
        profiles = profiles.filter(
            Q(display_name__icontains=needle) | Q(user__username__icontains=needle)
        )
    return tuple(
        RabbiIdentity(
            user_id=profile.user_id, display_name=profile.display_name, title=profile.title
        )
        for profile in profiles
    )


def rabbi_identities(user_ids) -> dict[int, RabbiIdentity]:
    """The identities of the given rabbis, keyed by user id.

    A user with no RABBI_PROFILE (a haskama whose author never completed the
    profile) is left out of the result; the caller decides what to show then
    rather than getting a made-up name.
    """
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return {}
    profiles = RabbiProfile.objects.filter(user_id__in=ids).select_related("user")
    return {
        profile.user_id: RabbiIdentity(
            user_id=profile.user_id, display_name=profile.display_name, title=profile.title
        )
        for profile in profiles
    }


def emails(user_ids) -> dict[int, str]:
    """The email addresses of the given users, keyed by id. For admins' eyes only."""
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return {}
    return dict(User.objects.filter(pk__in=ids).values_list("pk", "email"))


def usernames(user_ids) -> dict[int, str]:
    """The account names of the given users, keyed by id, for showing authorship."""
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return {}
    return dict(User.objects.filter(pk__in=ids).values_list("pk", "username"))


logger = logging.getLogger(__name__)

ADMIN = "admin"
MEMBER = RoleAssignment.Role.MEMBER.value
RABBI = RoleAssignment.Role.RABBI.value
CHARITY_OWNER = RoleAssignment.Role.CHARITY_OWNER.value

# The order roles appear in, e.g. on the dashboard chooser.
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
    roles = set(RoleAssignment.objects.filter(user=user).values_list("role", flat=True))
    if user.is_admin:
        roles.add(ADMIN)
    return [str(role) for role in _ROLE_ORDER if role in roles]


def is_rabbi(user_id) -> bool:
    """Whether this user holds the rabbi role, i.e. an admin approved them (§6.2.9.3).

    By id, so a service can check the author of a write without a user object.
    None (a visitor) is never a rabbi and costs no query.
    """
    if user_id is None:
        return False
    return RoleAssignment.objects.filter(user_id=user_id, role=RoleAssignment.Role.RABBI).exists()


class SignupOutcome(enum.Enum):
    CREATED = "created"
    USERNAME_TAKEN = "username_taken"
    EMAIL_TAKEN = "email_taken"


def _taken(error) -> SignupOutcome | None:
    """Which unique index rejected a signup, or None when it was another error."""
    constraint = getattr(getattr(error.__cause__, "diag", None), "constraint_name", None)
    if constraint == "user_username_ci_uniq":
        return SignupOutcome.USERNAME_TAKEN
    if constraint == "user_email_ci_uniq":
        return SignupOutcome.EMAIL_TAKEN
    return None


def create_account(username, email, password_hash):
    """Create a USER with **no role** (§6.2.2.5). Returns (SignupOutcome, user or None).

    A rabbi's or owner's signup creates the account first and their role waits for
    an admin (D-YOSEF-roles-separate). Only the member signup adds a role at once.

    Takes the password already hashed, so the plain password never has to be
    kept between signup steps. The unique indexes decide if two people race for
    the same username or email.
    """
    try:
        user = User.objects.create(username=username, email=email, password=password_hash)
    except IntegrityError as error:
        outcome = _taken(error)
        if outcome is None:
            raise
        return outcome, None
    return SignupOutcome.CREATED, user


def submit_member_signup(username, email, password_hash):
    """Create a USER with the member role (§6.2.2.5). Both rows or neither.

    The member signup is the only signup that grants a role at once. A rabbi or
    charity owner signs up on their own page, gets an account with no role, and
    receives the role when an admin approves the application (D-YOSEF-roles-separate).
    """
    with transaction.atomic():
        outcome, user = create_account(username, email, password_hash)
        if user is None:
            return outcome, None
        RoleAssignment.objects.create(user=user, role=RoleAssignment.Role.MEMBER)
    return SignupOutcome.CREATED, user


def enqueue_signup_code(email, code):
    """Queue the email with a signup code (§6.2.2.5 enqueue_email). Sent by Celery."""
    send_signup_code.delay(email, code)


def grant_role(user_id, role):
    """Give a user a role (§6.2.13.5). Granting a role they already hold changes nothing."""
    RoleAssignment.objects.get_or_create(user_id=user_id, role=role)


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
        CharityOwner.objects.get_or_create(user_id=user_id, charity_id=charity_id)
        grant_role(user_id, CHARITY_OWNER)


def sync_charity_owner_role(user_id):
    """Make the charity-owner role follow the ownership rows.

    A CHARITY_OWNER row added or removed in Django admin bypassed the approval
    queue, so the role and the rows disagreed: a new row gave no dashboard (a
    404) and a removed one left the dashboard open (C5). Any ownership grants
    the role; the last removal revokes it.
    """
    with transaction.atomic():
        owns_something = CharityOwner.objects.filter(user_id=user_id).exists()
        role = RoleAssignment.Role.CHARITY_OWNER
        if owns_something:
            RoleAssignment.objects.get_or_create(user_id=user_id, role=role)
        else:
            RoleAssignment.objects.filter(user_id=user_id, role=role).delete()


def dashboard_for(user):
    """Where login lands: a rabbi's, owner's or admin's dashboard first (D-YOSEF-stacked-roles).

    `accounts.routing` holds the table and imports nothing from this app, so this is a
    plain call instead of the function-level import the cycle used to force (#84).
    """
    return routing.dashboard_for_roles(find_role(user))


def regular_dashboard_for(user):
    """Where the nav's "Dashboard" goes: a member's member dashboard (D-YOSEF-stacked-roles)."""
    return routing.regular_dashboard_for_roles(find_role(user))


def applicable_roles(user, roles=None):
    """The roles a user can still apply for: rabbi and charity owner, less those held.

    `roles` lets a caller that has already asked `find_role` pass the answer, so
    one page does not read the same rows twice (P4).
    """
    held = find_role(user) if roles is None else roles
    return [role for role in (RABBI, CHARITY_OWNER) if role not in held]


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


def is_member(user_id) -> bool:
    """Whether this user holds the member role, whatever other roles they hold too.

    None (a visitor) is never a member and costs no query.
    """
    if user_id is None:
        return False
    return RoleAssignment.objects.filter(user_id=user_id, role=RoleAssignment.Role.MEMBER).exists()


def is_technical_supporter(user_id) -> bool:
    """Whether this user holds the technical supporter role (§2.4).

    None (a visitor) is never a supporter and costs no query.
    """
    if user_id is None:
        return False
    return RoleAssignment.objects.filter(
        user_id=user_id, role=RoleAssignment.Role.TECHNICAL_SUPPORTER
    ).exists()


# Roles that may open the chatbot panel (§6.3.2: members, charity owners and rabbis;
# an admin may do everything). A guest, or an account waiting for a role, may not.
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
    return RoleAssignment.objects.filter(user=user, role__in=CHATBOT_ROLES).exists()


def is_charity_owner(user_id) -> bool:
    """Whether this user holds the charity owner role, i.e. an admin approved a claim.

    None (a visitor) is never an owner and costs no query.
    """
    if user_id is None:
        return False
    return RoleAssignment.objects.filter(user_id=user_id, role=CHARITY_OWNER).exists()


def owned_charity_ids(user_id) -> list[int]:
    """The charities this user owns (§5.2.4), oldest ownership first."""
    return list(
        CharityOwner.objects.filter(user_id=user_id)
        .order_by("created", "id")
        .values_list("charity_id", flat=True)
    )


def save_rabbi_profile(user_id, display_name, title):
    """Save the name and title a rabbi applied with (§5.2.3), replacing any earlier ones.

    The profile is public only once the user holds the rabbi role (see search_rabbis).
    """
    RabbiProfile.objects.update_or_create(
        user_id=user_id, defaults={"display_name": display_name, "title": title or None}
    )


def notify_user(user_id, subject, message):
    """Queue an email to a user by id. The address is read when it is sent.

    Returns False if the queue can't take it (e.g. the broker is down), so the
    caller can say the email didn't go instead of failing what it already saved.
    """
    try:
        send_notice.delay(user_id, subject, message)
    except Exception:
        logger.exception("Could not queue an email to user %s", user_id)
        return False
    return True
