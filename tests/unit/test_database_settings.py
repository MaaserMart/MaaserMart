"""The connection settings a database that gets stopped needs (D-070).

Two of them are load-bearing rather than taste: without a connect timeout a
request to a stopped instance hangs instead of failing, and without health
checks a worker keeps trusting a socket that died when the instance stopped.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command

from apps.support.management.commands.check_db_locale import is_c_collation

BASE_DIR = Path(__file__).resolve().parents[2]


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


def _wake_gate_with(database_url, instance_id):
    """Is the gate installed when `base` is imported with these? (subprocess: it is import-time)."""
    env = {
        **os.environ,
        "DATABASE_URL": database_url,
        "RDS_INSTANCE_ID": instance_id,
        "DJANGO_SECRET_KEY": "s" * 40,
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from config.settings.base import MIDDLEWARE\n"
            "print(any('DatabaseWakeMiddleware' in entry for entry in MIDDLEWARE))\n",
        ],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip() == "True"


def test_a_named_instance_does_not_add_the_gate_to_a_local_database():
    """`./dev.sh` serves local Postgres with the `.env` written for `./live.sh`.

    That `.env` names the RDS instance, and the gate then asked AWS about a stopped
    instance and answered every page 503 "the database is waking up" while the
    database being served was up and healthy.
    """
    assert not _wake_gate_with(
        "postgres://maasermart@127.0.0.1:5433/maasermart_dev", "maasermart-db"
    )


def test_a_named_instance_adds_the_gate_to_a_remote_database():
    assert _wake_gate_with(
        "postgres://u:p@db.example.com:5432/app?sslmode=require", "maasermart-db"
    )
