"""The test settings refuse a remote database, so the suite stays fast.

Every `.env` that `./live.sh` set up points `DATABASE_URL` at RDS, and the suite
used to create `test_maasermart` on that instance without saying so: each query
crossed the network, one module of 12 tests went from 9.9 s to 132 s, and the
run wrote to a server nobody meant to touch. The check runs while the settings
module is imported, so it is exercised in a subprocess — importing it here would
either pass silently or take the whole run down with it.
"""

import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

RDS_URL = (
    "postgres://user:pass@maasermart-db.abc123.us-east-2.rds.amazonaws.com:5432/app?sslmode=require"
)
LOCAL_URL = "postgres://maasermart@127.0.0.1:5433/maasermart_dev"


def _import_test_settings(**overrides):
    """Import `config.settings.test` in a clean interpreter with these variables."""
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("DJANGO_", "RDS_", "DATABASE_", "ALLOW_", "TEST_DATABASE"))
    }
    # CI has no .env to read it from.
    env["DJANGO_SECRET_KEY"] = "test-only-not-secret"
    env.update(overrides)
    return subprocess.run(
        [sys.executable, "-c", "import config.settings.test"],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_a_remote_database_is_refused():
    result = _import_test_settings(DATABASE_URL=RDS_URL)

    assert result.returncode != 0
    assert "will not run against a remote database" in result.stderr
    assert "maasermart-db.abc123" in result.stderr
    assert "ALLOW_REMOTE_TEST_DB=1" in result.stderr


def test_the_escape_hatch_imports_anyway():
    result = _import_test_settings(DATABASE_URL=RDS_URL, ALLOW_REMOTE_TEST_DB="1")

    assert result.returncode == 0, result.stderr


def test_a_local_database_is_accepted():
    result = _import_test_settings(DATABASE_URL=LOCAL_URL)

    assert result.returncode == 0, result.stderr
