"""Logging in, with the 5-tries lockout (§6.2.1.8, D-YOSEF-accounts-login).

Failure counts and locks live in their own shared cache, "login"
(D-YOSEF-shared-cache). They are kept per account: whichever user PostgreSQL
matches, so "Yosef", "YOSEF" and any other spelling that logs in to the same
account share one count. A username that doesn't exist is counted too, by its
lowercased text, so the response never reveals which usernames exist.
"""

import enum
import hashlib

from django.contrib.auth import authenticate, login
from django.core.cache import caches
from django.db import connection, transaction
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

from . import routing
from .backends import find_user
from .ratelimit import client_network, take_token
from .services import find_role

# Per client IP: a burst of 20 tries, then one every 3 seconds (20 a minute).
RATE_CAPACITY = 20
RATE_REFILL_SECONDS = 3

MAX_FAILURES = 5
LOCKOUT_SECONDS = 60 * 60
# Failures older than this are forgotten, so 4 typos a day never add up to a lockout.
FAILURE_WINDOW_SECONDS = 60 * 60


class LoginResult(enum.Enum):
    OK = "ok"
    RATE_LIMITED = "rate_limited"
    MISSING_CREDENTIALS = "missing_credentials"
    WRONG_CREDENTIALS = "wrong_credentials"
    LOCKED_OUT = "locked_out"


def _store():
    return caches["login"]


def _account(username):
    """What a lock applies to: the account this username logs in to, else the text."""
    user = find_user(username)
    return f"user:{user.pk}" if user else f"name:{username.lower()}"


def _key(kind, account):
    # Hashed so any username, even a 10,000-character one, makes a short fixed-size key.
    return f"login:{kind}:{hashlib.sha256(account.encode()).hexdigest()}"


def _locked(account):
    return _store().get(_key("locked", account)) is not None


def is_locked_out(username):
    return _locked(_account(username))


def _reserve_try(account):
    """Count one try against `account` before the password is checked (issue #67).

    The count is taken here, not after the password fails, so a burst of guesses
    cannot all read the same old number and all get their password checked. The
    PostgreSQL advisory lock makes simultaneous tries take turns, so the sixth
    request is refused without hashing anything (D-079's pattern, `spend_try`).

    Returns the count this try brings the account to, including itself.
    """
    cache = _store()
    key = _key("failures", account)
    lock_id = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big", signed=True)
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [lock_id])
        cache.add(key, 0, timeout=FAILURE_WINDOW_SECONDS)
        try:
            tries = cache.incr(key)
        except ValueError:  # The count expired between add() and incr(): this is the first.
            cache.set(key, 1, timeout=FAILURE_WINDOW_SECONDS)
            tries = 1
    return tries


def _lock_account(account):
    """Refuse this account for an hour and forget the attempts that got it there."""
    _store().set(_key("locked", account), True, timeout=LOCKOUT_SECONDS)
    _store().delete(_key("failures", account))


def _clear_failures(account):
    _store().delete(_key("failures", account))


def attempt_login(request, username, password):
    """Check the credentials and, if they're right, log the user in.

    Returns (LoginResult, user or None). Checks run cheapest first, and the
    expensive password hash runs only after all the others pass: blank input,
    then the per-IP rate limit, then the lockout. While a username is locked,
    even the right password is refused without being checked.
    """
    if not username or not password:
        return LoginResult.MISSING_CREDENTIALS, None
    if not take_token(f"login:{client_network(request)}", RATE_CAPACITY, RATE_REFILL_SECONDS):
        return LoginResult.RATE_LIMITED, None
    account = _account(username)
    if _locked(account):
        return LoginResult.LOCKED_OUT, None
    # Counted before the password is hashed, so parallel guesses cannot each be
    # the first and get their password checked past the limit (issue #67).
    tries = _reserve_try(account)
    if tries > MAX_FAILURES:
        _lock_account(account)
        return LoginResult.LOCKED_OUT, None
    user = authenticate(request, username=username, password=password)
    if user is None:
        if tries >= MAX_FAILURES:
            _lock_account(account)
            return LoginResult.LOCKED_OUT, None
        return LoginResult.WRONG_CREDENTIALS, None
    _clear_failures(account)
    login(request, user)
    return LoginResult.OK, user


# The role → dashboard table lives in `routing`, which imports nothing from this app
# and so cannot take part in an import cycle (#84). Re-exported here because login is
# where "where do I go after logging in" is read from.
DASHBOARD_URL_NAMES = routing.DASHBOARD_URL_NAMES
CHOOSER_URL_NAME = routing.CHOOSER_URL_NAME
dashboard_url = routing.dashboard_url


def safe_next_url(request):
    """The ?next= address, if it stays on this site; otherwise None."""
    next_url = request.POST.get("next") or request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return None


def redirect_after_login(request, user):
    """Where to send a user who just logged in or signed up (§6.2.1.6).

    A safe ?next= first; otherwise their own dashboard (see dashboard_for).
    """
    next_url = safe_next_url(request)
    if next_url:
        return next_url
    return dashboard_for(user)


def dashboard_for(user):
    """Where login lands (D-YOSEF-stacked-roles, D-099).

    Read from the database on every call, so a role granted or removed counts at
    once. An account with no role is an applicant — a rabbi or owner who signed up
    and is waiting for an admin — and lands on the state of that application, which
    itself sends an account that never applied to the page that adds a role.
    """
    roles = find_role(user)
    if not roles:
        # An applicant with an application on file lands on its state; an account
        # that never applied lands where it can add a role.
        from apps.approvals import services as approvals

        if approvals.latest_application(user) is not None:
            return reverse("accounts:pending")
        return reverse("accounts:apply")
    return routing.dashboard_for_roles(roles)


def regular_dashboard_for(user):
    """The nav's "Dashboard": the member dashboard for any member, else where login lands."""
    return routing.regular_dashboard_for_roles(find_role(user))
