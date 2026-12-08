"""Clearing the shared caches, and only on a development database (D-104)."""

from unittest import mock

import pytest
from django.core.cache import caches
from django.core.management import CommandError, call_command

pytestmark = pytest.mark.django_db


def test_it_empties_every_cache():
    """The buckets and locks outlive a restart, so a dev start has to empty them."""
    caches["ratelimit"].set("ratelimit:someone", (3, 0), timeout=600)
    caches["login"].set("login:lock:someone", 1, timeout=600)

    call_command("reset_caches", verbosity=0)

    assert caches["ratelimit"].get("ratelimit:someone") is None
    assert caches["login"].get("login:lock:someone") is None


def test_it_refuses_a_database_that_is_not_local(settings):
    """On a real server these counters are a security control (D-102's rule, D-104)."""
    caches["login"].set("login:lock:someone", 1, timeout=600)

    with mock.patch.dict(
        settings.DATABASES["default"],
        {"HOST": "maasermart-db.abc.us-east-2.rds.amazonaws.com"},
    ):
        with pytest.raises(CommandError, match="only runs on a local database"):
            call_command("reset_caches", verbosity=0)

    assert caches["login"].get("login:lock:someone") == 1
