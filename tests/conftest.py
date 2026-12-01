"""Test-wide fixtures."""

import pytest
from django.test import SimpleTestCase, TransactionTestCase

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
