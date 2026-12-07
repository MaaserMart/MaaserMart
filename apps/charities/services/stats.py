"""A charity's engagement and feedback for its owner's dashboard (§6.2.12, FR 10).

The counts are derived on read, never stored (§5.3). Views and clicks come from
events' services, reviews and haskamas from this app's own tables, and the page
value object they share is the one the public charity page uses, so an owner and
a visitor can never read different numbers for the same charity.
"""

from apps.events import services as events

from ..contracts import CharityStats, LinkStat
from ..repositories import DjangoCharityRepository

NO_STATS: tuple[CharityStats, ...] = ()


def get_charity_stats(charity_ids) -> tuple[CharityStats, ...]:
    """Stats for each charity in `charity_ids`, in the order given, missing ids skipped.

    A hidden charity is still read: an owner may see the numbers for a charity an
    admin hid after reports, which is exactly when she needs them. This is an
    owner-only read, and the caller checks ownership before asking.
    """
    ids = [int(i) for i in dict.fromkeys(charity_ids) if i is not None]
    if not ids:
        return NO_STATS
    activity = events.activity_counts(ids)
    repository = DjangoCharityRepository(published_only=False)
    # One read for all of them: an owner with five charities used to cost five
    # detail reads, each with its own reviews, links and haskamas (P1).
    pages = repository.details(ids)
    stats = []
    for charity_id in ids:
        page = pages.get(charity_id)
        if page is None:
            continue
        counts = activity.get(charity_id, events.NO_ACTIVITY)
        stats.append(
            CharityStats(
                id=page.id,
                name=page.name,
                is_visible=page.is_visible,
                views=counts.views,
                link_clicks=counts.link_clicks,
                links=tuple(
                    LinkStat(
                        id=link.id,
                        label=link.label,
                        url=link.url,
                        clicks=counts.links.get(link.id, 0),
                    )
                    for link in page.links
                ),
                review_summary=page.review_summary,
                reviews=page.reviews,
                approving_haskamas=page.approving_haskamas,
                disapproving_haskamas=page.disapproving_haskamas,
                haskamas=page.haskamas,
                last_changed=page.activity.last_changed,
            )
        )
    return tuple(stats)
