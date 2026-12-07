"""The connection settings a database that gets stopped needs (D-070).

Two of them are load-bearing rather than taste: without a connect timeout a
request to a stopped instance hangs instead of failing, and without health
checks a worker keeps trusting a socket that died when the instance stopped.
"""

import pytest
from django.conf import settings
from django.core.management import call_command

from apps.support.management.commands.check_db_locale import is_c_collation


def test_the_connection_gives_up_after_five_seconds():
    assert settings.DATABASES["default"]["OPTIONS"]["connect_timeout"] == 5


def test_a_reused_connection_is_checked_before_it_is_trusted():
    assert settings.DATABASES["default"]["CONN_HEALTH_CHECKS"] is True


def test_c_and_posix_are_not_locale_aware():
    """D-084: a C database sorts text by bytes, so the deploy must refuse it."""
    for value in ("C", "POSIX", "C.UTF-8", "c.utf8"):
        assert is_c_collation(value), value
    for value in ("en_US.UTF-8", "he_IL.UTF-8", "en_US.utf8"):
        assert not is_c_collation(value), value


@pytest.mark.django_db
def test_the_deploy_check_passes_on_this_database():
    call_command("check_db_locale")


def test_the_wake_gate_follows_the_environment():
    """Installed exactly when there is an instance to name, in any environment."""
    installed = "apps.support.middleware.DatabaseWakeMiddleware" in settings.MIDDLEWARE
    assert installed == bool(settings.RDS_INSTANCE_ID)
