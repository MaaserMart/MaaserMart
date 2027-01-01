"""Public interface of the events app.

Other apps call only the functions defined here, never this app's models (D-006).
The SQL lives in `repositories.py`; these functions validate a call and give the
caller a value object or an expression, not a row.
"""

from __future__ import annotations

from .repositories import (
    NO_ACTIVITY,
    CharityActivity,
    DjangoEventRepository,
    EventRepository,
    HistoryEvent,
    event_count,
    last_changed,
    trending_score,
)

__all__ = [
    "NO_ACTIVITY",
    "CharityActivity",
    "HistoryEvent",
    "activity_counts",
    "event_count",
    "get_history",
    "hide_all_history",
    "hide_history",
    "last_changed",
    "recommendation_signals",
    "record_event",
    "trending_score",
]


def activity_counts(
    charity_ids, repository: EventRepository | None = None
) -> dict[int, CharityActivity]:
    """Page views and per-link clicks for each charity, in one query (§6.2.12).

    Charity owners see numbers, never who (SRS 2.4, 3.4.1): this returns no user
    ids and no event rows. Guest activity is included, as it must be: the owner's
    "how many people viewed" counts visitors without accounts too.
    """
    return (repository or DjangoEventRepository()).activity_counts(charity_ids)


def get_history(user_id, repository: EventRepository | None = None) -> tuple[HistoryEvent, ...]:
    """Return the member's visible visits and clicks, most recent first."""
    return (repository or DjangoEventRepository()).history(user_id)


def hide_history(user_id, event_id, repository: EventRepository | None = None) -> bool:
    """Hide one of this member's history entries, returning whether it existed."""
    return (repository or DjangoEventRepository()).hide(user_id, event_id)


def hide_all_history(user_id, repository: EventRepository | None = None) -> int:
    """Hide the member's visible history and return the number of rows changed."""
    return (repository or DjangoEventRepository()).hide_all(user_id)


def recommendation_signals(
    user_id, repository: EventRepository | None = None
) -> tuple[int, dict[int, int], set[int]]:
    """Return activity threshold, visible charity counts and rejected charity IDs.

    Hidden browsing events still contribute to the activity threshold, but not
    to the charity scores. Rejections remain effective regardless of history.
    """
    return (repository or DjangoEventRepository()).signals(user_id)


def record_event(
    charity_id, action, link_id=None, user_id=None, repository: EventRepository | None = None
) -> None:
    """Record one EVENT (§6.1). `action` must be one of Event.Action's values.

    A reference to a charity or a link that does not exist becomes a
    `ValueError` naming what was passed, not a raw `IntegrityError` from the
    foreign key (audit B6): the caller gets the same kind of error as a bad
    action, with the id that was wrong in it. The repository owns the write and
    that translation; this function is the public entry point.
    """
    (repository or DjangoEventRepository()).record(charity_id, action, link_id, user_id)
