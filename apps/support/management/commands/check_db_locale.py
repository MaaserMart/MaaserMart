"""Refuse a database whose text collation is C (D-084, audit S2/M2).

A C (or POSIX) collation compares text by bytes, not by language: "Zebra" sorts
before "apple", and a database that folds case for one comparison may not for
another. D-084 requires every database MaaserMart uses to be locale-aware, and
says the deploy checks it. `deploy/predeploy.sh` runs this command before
migrations, so a misconfigured instance fails the deploy instead of shipping a
database whose sort order differs from every test run.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

# C and POSIX are the same rules under two names; C.UTF-8 is C's order with
# UTF-8 storage, and is not a language-aware collation either.
_C_COLLATIONS = {"C", "POSIX", "C.UTF8", "C.UTF-8", "POSIX.UTF-8"}


def is_c_collation(value) -> bool:
    """Whether this `datcollate`/`datctype` value is the byte-order collation."""
    return (value or "").strip().upper() in _C_COLLATIONS


class Command(BaseCommand):
    help = "Fail if the current database's text collation is C or POSIX (D-084)."

    def handle(self, *args, **options):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT datname, datcollate, datctype FROM pg_database "
                "WHERE datname = current_database()"
            )
            database, collate, ctype = cursor.fetchone()
        if is_c_collation(collate) or is_c_collation(ctype):
            raise CommandError(
                f"Database {database!r} uses the C collation "
                f"(datcollate={collate}, datctype={ctype}). D-084 requires a "
                "locale-aware database; recreate it from template0 with a locale "
                "such as en_US.UTF-8."
            )
        self.stdout.write(f"Database {database!r} is locale-aware ({collate}).")
