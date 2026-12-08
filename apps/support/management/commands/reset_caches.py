"""Empty the shared caches on a development database (D-104).

The rate limiter's buckets and the login locks are rows in two cache tables
(D-YOSEF-shared-cache), not process memory, so they outlive the server: a developer
who signs up six times to test the flow — or runs `scripts/walkthrough.py` twice —
gets 429 "Too many tries from your connection" and there is nothing in the interface
that says why or how to clear it. `./dev.sh` runs this on every start, so a dev run
begins clean the way a test session does (D-103).

It is a local-only command for the same reason `seed` is (D-102): on a real server
these counters are a security control, and clearing them is an attack, not a favour.
"""

from django.conf import settings
from django.core.cache import caches
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Empty every configured cache. Refuses a database that is not local (D-104)."

    def handle(self, *args, **options):
        host = settings.DATABASES["default"].get("HOST") or ""
        if host not in settings.LOCAL_DATABASE_HOSTS:
            raise CommandError(
                f"reset_caches only runs on a local database, and DATABASE_URL points at "
                f"{host}. The login locks and rate-limit buckets it would clear are a "
                "security control on a real server."
            )
        cleared = sorted(settings.CACHES)
        for alias in cleared:
            caches[alias].clear()
        self.stdout.write(self.style.SUCCESS(f"cleared the caches: {', '.join(cleared)}"))
