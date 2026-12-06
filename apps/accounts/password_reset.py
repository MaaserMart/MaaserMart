"""Password reset by email (SRS FR 14-16, §6.1 accounts' public interface).

A visitor types the address on their account. If it names an account, a one-use
link with Django's token generator is emailed; either way the page says the same
thing, so it cannot be used to discover which addresses have accounts. The link
opens a form for a new password, checked by Django's password rules, and the
token stops working once the password changes.
"""

from __future__ import annotations

import enum

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.db.models import Value
from django.db.models.functions import Lower
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .models import User
from .ratelimit import client_network, take_token
from .tasks import send_password_reset


class ResetOutcome(enum.Enum):
    SENT = "sent"  # The same answer whether or not the address has an account.
    RATE_LIMITED = "rate_limited"


class PasswordError(ValueError):
    """A new password that Django's rules refuse; the message is safe to show."""


# Five link requests an hour per client network, one every 12 minutes. An email
# bomb aimed at one inbox still costs the sender their own network's budget.
RESET_CAPACITY = 5
RESET_REFILL_SECONDS = 12 * 60


def _find_by_email(email: str):
    """The account with this address, ignoring capitals (D-032's unique index)."""
    return (
        User.objects.alias(email_lower=Lower("email"))
        .filter(email_lower=Lower(Value(email)))
        .first()
    )


def request_reset(request, email: str) -> ResetOutcome:
    """Email a reset link when the address has an account; always answer the same.

    Nothing is written to the session or the database: the link's token is the
    whole proof, and it stops working after the password changes.
    """
    if not take_token(
        f"password-reset:{client_network(request)}", RESET_CAPACITY, RESET_REFILL_SECONDS
    ):
        return ResetOutcome.RATE_LIMITED
    user = _find_by_email(email)
    if user is not None:
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        path = reverse("accounts:password_reset_confirm", args=[uid, token])
        send_password_reset.delay(user.email, request.build_absolute_uri(path))
    return ResetOutcome.SENT


def user_from_token(uidb64: str, token: str):
    """The account a reset link names, or None when the link is invalid or used."""
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
    except (TypeError, ValueError, UnicodeDecodeError):
        return None
    user = User.objects.filter(pk=user_id).first()
    if user is not None and default_token_generator.check_token(user, token):
        return user
    return None


def set_password(user, password: str, confirm: str) -> None:
    """Set a new password after checking the two fields and Django's rules."""
    if password != confirm:
        raise PasswordError("The two passwords don't match.")
    try:
        validate_password(password, user)
    except ValidationError as error:
        raise PasswordError(" ".join(error.messages)) from None
    user.set_password(password)
    user.save(update_fields=["password"])
