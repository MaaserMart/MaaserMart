"""Test-wide fixtures."""

import hashlib
import json
from pathlib import Path

import pytest
from django.db import connection
from django.test import SimpleTestCase, TransactionTestCase

BASE_DIR = Path(__file__).resolve().parents[1]
SCHEMA_FILE = BASE_DIR / ".test-db-schema"

CACHE_OPTION_KEYS = ("filter-options:domains", "filter-options:locations")


def _db_refused(request) -> bool:
    """True for a test that may not touch the database at all.

    The option lists live in the shared database cache (issue #64), so cold-ing them
    is a query; a `SimpleTestCase` forbids one, and it never reads the lists.
    """
    cls = getattr(request, "cls", None)
    if cls is not None:
        return issubclass(cls, SimpleTestCase) and not issubclass(cls, TransactionTestCase)
    return request.node.get_closest_marker("django_db") is None


@pytest.fixture(autouse=True)
def _inline_tasks(monkeypatch):
    """Run queued Celery tasks inline so a test can assert what they did.

    Nothing in the app is eager: production and local dev use a real worker.
    The test harness has no worker, so for each test `Task.delay` is pointed at
    `Task.apply`, which runs the task in this process (D-120).
    """
    from celery import Task

    def delay(task, *args, **kwargs):
        return task.apply(args=args, kwargs=kwargs)

    monkeypatch.setattr(Task, "delay", delay)


@pytest.fixture(autouse=True)
def _empty_cache(request):
    """Every test starts cold: no cached option lists, no cached RDS answer.

    The filter option lists are cached for a minute (audit P1); without this, a
    domain created in one test would be invisible to the next because the cache
    outlives the transaction, and a test that never touches the cache would run on
    another test's leftovers.

    Two rules, because the two caches are different things:
    - The RDS answer is per process (D-070), so clearing it is not a query and every
      test gets a cold one.
    - The option lists are rows in the shared cache table, so they are cleared by key
      (a clear would empty the rate-limit buckets too), only where the database is
      allowed, and only *before* the test: a test that breaks its own transaction
      would fail the teardown query.
    """
    from django.core.cache import caches

    rds = caches["rds"]
    rds.clear()
    if not _db_refused(request):
        caches["options"].delete_many(CACHE_OPTION_KEYS)
    yield
    rds.clear()


# --- the schema is reused, but only while it matches the migrations (D-103) ----
# `--reuse-db` saves the test database each xdist worker builds (~6 s each, and they
# contend), which is most of what a local run costs once the tests themselves are fast
# (comtai#50). Two things made it unsafe before, and both are handled here:
#   - a schema that no longer matches the migrations: the fingerprint below forces a
#     recreate the moment any migration file changes;
#   - the rate limiter's rows, which outlive a test transaction and poisoned the signup
#     tests on a reused database (D-096): the cache tables are emptied at session start.


def _schema_fingerprint() -> str:
    """A hash of every migration and model file: the schema the test database needs.

    Models are in it because a model edited without its migration would otherwise reuse
    a schema that no longer matches the code — the exact mistake this guard is for.
    """
    paths = sorted((BASE_DIR / "apps").glob("*/migrations/*.py")) + sorted(
        (BASE_DIR / "apps").glob("*/models.py")
    )
    digest = hashlib.sha256()
    for path in paths:
        digest.update(str(path.relative_to(BASE_DIR)).encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _stored_fingerprint(database_name: str) -> str | None:
    try:
        return json.loads(SCHEMA_FILE.read_text()).get(database_name)
    except (OSError, ValueError):
        return None


def pytest_configure(config):
    """Reuse the test database only when its migrations are the ones on disk."""
    if not getattr(config.option, "reuse_db", False):
        return
    name = connection.settings_dict["NAME"]
    if _stored_fingerprint(name) != _schema_fingerprint():
        # A migration changed (or this is the first run): build the schema again.
        # `reuse_db` stays on so `pytest_sessionfinish` records what it was built from.
        config.option.create_db = True


def pytest_sessionfinish(session, exitstatus):
    """Remember which migrations the database that just ran was built from."""
    if not getattr(session.config.option, "reuse_db", False):
        return
    name = connection.settings_dict["NAME"]
    stored = {}
    try:
        stored = json.loads(SCHEMA_FILE.read_text())
    except (OSError, ValueError):
        pass
    stored[name] = _schema_fingerprint()
    SCHEMA_FILE.write_text(json.dumps(stored, indent=2, sort_keys=True) + "\n")


@pytest.fixture(scope="session", autouse=True)
def _empty_shared_caches(django_db_setup, django_db_blocker):
    """The database cache starts empty, whatever a previous run left in it.

    Login counters and rate-limit buckets live in rows, not in a test transaction, so a
    reused database would hand one run's flood to the next (D-096, D-102). Emptying the
    two tables here is what makes `--reuse-db` safe.
    """
    with django_db_blocker.unblock():
        with connection.cursor() as cursor:
            for table in ("django_cache", "login_cache"):
                cursor.execute(f"TRUNCATE {table}")
    yield
