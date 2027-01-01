"""attempt_login and the 5-tries, 1-hour lockout (§6.2.1.8, D-YOSEF-accounts-login)."""

from contextlib import contextmanager
from datetime import timedelta
from unittest import mock

import pytest
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.backends.db import SessionStore
from django.core.cache import caches
from django.test import RequestFactory, override_settings
from django.utils import timezone

from apps.accounts.login import MAX_FAILURES, LoginResult, attempt_login, is_locked_out
from apps.accounts.ratelimit import take_token
from tests.factories import UserFactory
from tests.factories.accounts import DEFAULT_PASSWORD

pytestmark = pytest.mark.django_db

OK = LoginResult.OK
WRONG = LoginResult.WRONG_CREDENTIALS
LOCKED = LoginResult.LOCKED_OUT


def new_request():
    request = RequestFactory().post("/accounts/login/")
    request.session = SessionStore()
    return request


def try_login(username, password=DEFAULT_PASSWORD, request=None):
    result, _user = attempt_login(request or new_request(), username, password)
    return result


def fail(username, times):
    return [try_login(username, "wrong") for _ in range(times)]


@contextmanager
def minutes_from_now(minutes):
    """Move the cache's clocks ahead: tz_now() decides expiry, time.time() sets it."""
    later = timezone.now() + timedelta(minutes=minutes)
    with (
        mock.patch("django.core.cache.backends.db.tz_now", return_value=later),
        mock.patch("time.time", return_value=later.timestamp()),
    ):
        yield


@pytest.fixture
def turkish_fold(db):
    """Skip, with a reason, on a database whose collation does not fold `İ` (issue #40).

    `lower('İ')` is `i` under a locale-aware collation (what RDS uses: en_US.UTF-8)
    and stays `İ` under `C`/`POSIX`. The two tests below rely on the fold, because the
    lockout is keyed on the account PostgreSQL found. On a C-collation database the
    failure would read as "the lockout is broken" rather than "this database cannot
    host these tests", so the check is explicit.
    """
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT lower(%s)", ["\u0130"])
        folds = cursor.fetchone()[0] == "i"
    if not folds:
        pytest.skip(
            "this database's collation does not fold U+0130 to 'i' (C/POSIX); see #40 "
            "and D-084 — the lockout shares one count per account only under a "
            "locale-aware collation"
        )


@pytest.fixture
def yosef():
    return UserFactory(username="Yosef")


# --- what should log in ------------------------------------------------------


def test_right_password_logs_in_and_starts_a_session(yosef):
    request = new_request()
    result, user = attempt_login(request, "yosef", DEFAULT_PASSWORD)
    assert result is OK
    assert user == yosef
    assert request.session[SESSION_KEY] == str(yosef.pk)


def test_four_failures_then_the_right_password_still_logs_in(yosef):
    assert fail("yosef", 4) == [WRONG] * 4
    assert try_login("yosef") is OK


def test_a_success_resets_the_count(yosef):
    fail("yosef", 4)
    try_login("yosef")
    assert fail("yosef", 4) == [WRONG] * 4
    assert try_login("yosef") is OK


def test_the_lock_ends_after_an_hour(yosef):
    fail("yosef", 5)
    with minutes_from_now(61):
        assert try_login("yosef") is OK


def test_failures_older_than_an_hour_are_forgotten(yosef):
    fail("yosef", 4)
    with minutes_from_now(61):
        assert fail("yosef", 1) == [WRONG]
        assert try_login("yosef") is OK


def test_a_count_that_expires_mid_update_restarts_at_one(yosef):
    with mock.patch.object(caches["login"], "incr", side_effect=ValueError):
        assert fail("yosef", 1) == [WRONG]
    assert fail("yosef", 3) == [WRONG] * 3
    assert try_login("yosef") is OK


def test_one_users_lock_does_not_lock_another_user(yosef):
    UserFactory(username="shaul")
    fail("yosef", 5)
    assert try_login("shaul") is OK


# --- what should NOT log in --------------------------------------------------


def test_the_first_four_failures_only_say_wrong_credentials(yosef):
    assert fail("yosef", 4) == [WRONG] * 4
    assert is_locked_out("yosef") is False


def test_the_fifth_failure_locks_and_says_so(yosef):
    assert fail("yosef", 5) == [WRONG] * 4 + [LOCKED]
    assert is_locked_out("yosef") is True


def test_while_locked_the_right_password_is_refused(yosef):
    fail("yosef", 5)
    request = new_request()
    result, user = attempt_login(request, "yosef", DEFAULT_PASSWORD)
    assert (result, user) == (LOCKED, None)
    assert SESSION_KEY not in request.session


def test_while_locked_the_password_is_never_checked(yosef):
    fail("yosef", 5)
    with mock.patch("apps.accounts.login.authenticate") as authenticate:
        try_login("yosef")
    authenticate.assert_not_called()


def test_still_locked_just_before_the_hour_is_up(yosef):
    fail("yosef", 5)
    with minutes_from_now(59):
        assert try_login("yosef") is LOCKED


def test_changing_the_case_does_not_reset_the_count(yosef):
    for typed in ["yosef", "Yosef", "YOSEF", "yOsEf"]:
        try_login(typed, "wrong")
    assert try_login("YoSeF", "wrong") is LOCKED
    assert try_login("yosef") is LOCKED


def test_a_spelling_postgres_matches_to_the_same_account_shares_its_lock(turkish_fold):
    """Python lowercases "İ" to "i" plus a dot; PostgreSQL's LOWER() gives plain "i".

    Review of PR #12, B2: keyed on Python's lower(), "lİn" got 5 fresh tries
    while logging in to the same account as "lin".
    """
    UserFactory(username="lin")
    fail("lin", 5)
    assert try_login("lİn") is LOCKED
    assert try_login("LİN") is LOCKED


def test_failures_under_different_spellings_add_up_for_one_account(turkish_fold):
    UserFactory(username="lin")
    for typed in ["lin", "lİn", "LİN", "LIN"]:
        try_login(typed, "wrong")
    assert try_login("Lİn", "wrong") is LOCKED


def test_wrong_password_does_not_start_a_session(yosef):
    request = new_request()
    attempt_login(request, "yosef", "wrong")
    assert SESSION_KEY not in request.session


@pytest.mark.parametrize(("username", "password"), [("", "x"), ("yosef", ""), ("", "")])
def test_blank_input_is_refused_before_any_other_work(yosef, username, password):
    with (
        mock.patch("apps.accounts.login.is_locked_out") as locked,
        mock.patch("apps.accounts.login.authenticate") as authenticate,
        mock.patch("apps.accounts.login._reserve_try") as reserve,
    ):
        assert try_login(username, password) is LoginResult.MISSING_CREDENTIALS
    locked.assert_not_called()
    authenticate.assert_not_called()
    reserve.assert_not_called()


def test_blank_passwords_do_not_count_toward_the_lock(yosef):
    for _ in range(10):
        try_login("yosef", "")
    assert try_login("yosef") is OK


def test_an_unknown_username_is_counted_the_same_way():
    """Otherwise "never locks" would reveal that the username doesn't exist."""
    assert fail("nobody", 5) == [WRONG] * 4 + [LOCKED]


def test_a_huge_username_is_counted_without_crashing():
    assert fail("y" * 10_000, 5) == [WRONG] * 4 + [LOCKED]


# --- a full cache must never delete a lock (review of PR #12, B1) ------------


def tiny_caches():
    """Same tables, but culled after 10 entries, so a flood is quick to simulate."""
    from django.conf import settings

    shrunk = {
        alias: {**conf, "OPTIONS": {"MAX_ENTRIES": 10}} for alias, conf in settings.CACHES.items()
    }
    return override_settings(CACHES=shrunk)


# The count is what forces the *cull*, not what makes the point: with the tables shrunk
# to 10 entries, 40 distinct keys cull dozens of times, and a lock that shared the flood's
# table would be deleted on the first one (the login keys sort before the rate-limit ones).
# 400 was only ever more of the same, at 40 ms a row (comtai#46).
FLOOD = 40


def test_a_flood_of_rate_limit_buckets_does_not_lift_a_lock(yosef):
    with tiny_caches():
        fail("yosef", 5)
        for n in range(FLOOD):
            take_token(f"login:2001:db8::{n:x}", 20, 3)
        assert try_login("yosef") is LOCKED


def test_a_flood_of_other_usernames_failing_does_not_lift_a_lock(yosef):
    with tiny_caches(), mock.patch("apps.accounts.login.take_token", return_value=True):
        fail("yosef", 5)
        for n in range(FLOOD):
            try_login(f"stranger{n}", "wrong")
        assert try_login("yosef") is LOCKED


def test_the_failure_is_counted_before_the_password_is_checked():
    """The order that closes #67: reserve, then hash (D-080).

    A threaded version of this test was written first and dropped: PostgreSQL's
    advisory lock is held per *session*, and threads inside one test share a single
    connection, so the exclusion it relies on cannot happen here. What can be pinned
    is the order and the refusal, which is what the fix is.
    """
    seen_counts = []

    def counting_authenticate(*args, **kwargs):
        seen_counts.append(caches["login"].get(_failures_key("no-such-order")))
        return None

    with mock.patch("apps.accounts.login.authenticate", counting_authenticate):
        try_login("no-such-order", "wrong")

    assert seen_counts == [1], "the attempt must be counted before the password is hashed"


def _failures_key(username):
    from apps.accounts.login import _account, _key

    return _key("failures", _account(username))


def test_a_try_over_the_limit_is_refused_without_checking_the_password():
    """The sixth request is turned away before `authenticate` runs (issue #67)."""
    cache = caches["login"]
    key = _failures_key("no-such-overflow")
    cache.set(key, MAX_FAILURES, timeout=3600)

    with mock.patch("apps.accounts.login.authenticate") as authenticate:
        assert try_login("no-such-overflow", "wrong") is LOCKED

    authenticate.assert_not_called()
    assert is_locked_out("no-such-overflow")
