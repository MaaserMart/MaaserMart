"""Log the default charity listing order, for the audit trail (SRS 3.4.2).

§3.4.2 asks that "the order of the default list of charities at specified
times" be logged. This command runs after each seed and each deploy (D-108) and
can also be run by an operator: it reads the listing exactly as a visitor would
with no filters, search or sort, and writes the ordered charity ids to the audit
log in one line, with the time it ran.

Run it as ``manage.py log_listing_order``. Ids, not names, keep the line
bounded; the names live in the same database and can be looked up for the ids.
"""

import logging

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.charities import services as charities
from apps.charities.repositories import DjangoCharityRepository
from apps.charities.state import MAX_PAGE_SIZE, PageState

logger = logging.getLogger("maasermart.audit.listing")


class Command(BaseCommand):
    help = "Log the order of the default (unfiltered, alphabetical) charity listing."

    def handle(self, *args, **options):
        page = charities.list_charities(
            DjangoCharityRepository(), PageState(page_size=MAX_PAGE_SIZE)
        )
        ids = [charity.id for charity in page.items]
        while page.number < page.page_count:
            page = charities.list_charities(
                DjangoCharityRepository(), page.state.with_page(page.number + 1)
            )
            ids.extend(charity.id for charity in page.items)
        logger.info(
            "default charity listing order at %s: %s charities, ids %s",
            timezone.now().isoformat(),
            len(ids),
            ids,
        )
        self.stdout.write(f"Logged the default order of {len(ids)} charities.")
