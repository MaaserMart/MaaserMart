"""The accounts services — signup."""

from __future__ import annotations

import enum

from django.db import IntegrityError, transaction

from apps.accounts.models import RoleAssignment
from apps.accounts.tasks import send_signup_code

from ._repository import _repo
from .roles import MEMBER

# One repository for the app, so a caller can swap it by passing another (the
# same seam the other apps use).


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
        user = _repo.create_user(username, email, password_hash)
    except IntegrityError as error:
        outcome = _taken(error)
        if outcome is None:
            raise
        return outcome, None
    return SignupOutcome.CREATED, user


def create_signup_account(username, email, password_hash, roles):
    """Create a USER and grant every role that needs no approval (D-100).

    One signup may ask for several roles. The member role is granted here, at once;
    a rabbi or charity owner waits for an admin, so it is applied for afterwards, one
    page per role. Both rows or neither.
    """
    with transaction.atomic():
        outcome, user = create_account(username, email, password_hash)
        if user is None:
            return outcome, None
        if MEMBER in roles:
            _repo.add_role(user.pk, RoleAssignment.Role.MEMBER)
    return SignupOutcome.CREATED, user


def submit_member_signup(username, email, password_hash):
    """Create a USER with the member role (§6.2.2.5). Both rows or neither.

    The member page alone is the shortest form of this; a signup may ask for more
    roles at once (D-100), and that is `create_signup_account`.
    """
    return create_signup_account(username, email, password_hash, [MEMBER])


def enqueue_signup_code(email, code):
    """Queue the email with a signup code (§6.2.2.5 enqueue_email). Sent by Celery."""
    send_signup_code.delay(email, code)
