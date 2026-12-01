"""Test-wide fixtures."""

import pytest
from django.test import SimpleTestCase, TransactionTestCase

CACHE_OPTION_KEYS = ("filter-options:domains", "filter-options:locations")


def _db_refused(request) -> bool:
    """True for a test that may not touch the database at all.

    The option lists live in the shared database cache (issue #64), so cold-ing
    them is a query; a `SimpleTestCase` forbids one, and it never reads the lists.
    """
    cls = getattr(request, "cls", None)
    if cls is not None:
        return issubclass(cls, SimpleTestCase) and not issubclass(cls, TransactionTestCase)
    return request.node.get_closest_marker("django_db") is None


@pytest.fixture(autouse=True)
def _empty_cache(request):
    """Every test starts with cold option lists and a cold RDS answer.

    The filter option lists are cached for a minute (audit P1); without this, a
    domain created in one test would be invisible to the next because the cache
    outlives the transaction, and a test that never touches the cache would run
    on another test's leftovers. The lists share the database cache with the
    rate-limit buckets, so they are removed by key: a clear would empty the table.
    """
    from django.core.cache import caches

    if _db_refused(request):
        yield
        return
    rds = caches["rds"]

    def cold():
        caches["options"].delete_many(CACHE_OPTION_KEYS)
        rds.clear()

    cold()
    yield
    cold()
