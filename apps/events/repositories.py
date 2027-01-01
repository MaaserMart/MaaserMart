"""Data access for EVENT (§5.2.17), and the SQL other apps annotate with (D-048).

`EventRepository` is the interface the events services depend on.
`DjangoEventRepository` is the one implementation that talks to Postgres. The
three expression builders stay module functions because a caller (charities'
listing) composes them into its own queryset; they read this app's table and
return an expression, which is exactly the boundary D-006 asks charities not to
cross itself.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from django.db import IntegrityError, transaction
from django.db.models import (
    Count,
    DateTimeField,
    Expression,
    ExpressionWrapper,
    F,
    IntegerField,
    Max,
    OuterRef,
    Q,
    Subquery,
    Value,
)
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Event

logger = logging.getLogger(__name__)

# Only the member's own browsing activity is shown in their history. Other
# events, such as charity updates, are administrative records.
HISTORY_ACTIONS = (Event.Action.VIEW, Event.Action.LINK_CLICK)


@dataclass(frozen=True)
class HistoryEvent:
    """A member's activity without exposing an EVENT model across apps."""

    id: int
    charity_id: int
    link_id: int | None
    action: str
    created: datetime


@dataclass(frozen=True)
class CharityActivity:
    """The engagement numbers a charity's owner sees (§6.2.12, §5.2.21).

    Only page views and outbound clicks count: those are what the owner's page
    reports. `links` maps LINK id to clicks, so each link can be shown on its own.
    A member who hid an event from his own history does not contribute (D-057).
    """

    views: int
    link_clicks: int
    links: dict[int, int]


NO_ACTIVITY = CharityActivity(views=0, link_clicks=0, links={})

# §6.4.3 Trending: events in the past week count three, events in the past month
# count two. The two windows do not overlap, or a row from this week would be
# counted twice (D-050): the month bucket holds days 8–30 only.
TRENDING_WEEK_WEIGHT = 3
TRENDING_MONTH_WEIGHT = 2
TRENDING_WEEK = timedelta(days=7)
TRENDING_MONTH = timedelta(days=30)


class EventRepository(Protocol):
    """Every read and write the events services need."""

    def activity_counts(self, charity_ids) -> dict[int, CharityActivity]:
        """Page views and per-link clicks for each charity, in one query."""
        ...

    def history(self, user_id: int) -> tuple[HistoryEvent, ...]:
        """The member's visible visits and clicks, most recent first."""
        ...

    def hide(self, user_id: int, event_id: int) -> bool:
        """Hide one of the member's history entries; whether it existed."""
        ...

    def hide_all(self, user_id: int) -> int:
        """Hide the member's visible history; how many rows changed."""
        ...

    def signals(self, user_id: int) -> tuple[int, dict[int, int], set[int]]:
        """Activity total, visible charity counts and rejected charity ids."""
        ...

    def record(self, charity_id, action, link_id=None, user_id=None) -> None:
        """Write one EVENT, or raise ValueError when a reference does not exist."""
        ...


class DjangoEventRepository:
    """EVENT, read and written from the project database."""

    def activity_counts(self, charity_ids) -> dict[int, CharityActivity]:
        ids = [int(i) for i in dict.fromkeys(charity_ids) if i is not None]
        if not ids:
            return {}
        rows = (
            Event.objects.filter(
                charity_id__in=ids,
                action__in=HISTORY_ACTIONS,
                hidden_by_user=False,
            )
            .order_by()
            .values("charity_id", "action", "link_id")
            .annotate(total=Count("pk"))
        )
        counts: dict[int, dict] = {cid: {"views": 0, "clicks": 0, "links": {}} for cid in ids}
        for row in rows:
            bucket = counts[row["charity_id"]]
            if row["action"] == Event.Action.VIEW:
                bucket["views"] += row["total"]
            else:
                bucket["clicks"] += row["total"]
                if row["link_id"] is not None:
                    bucket["links"][row["link_id"]] = row["total"]
        return {
            cid: CharityActivity(views=b["views"], link_clicks=b["clicks"], links=b["links"])
            for cid, b in counts.items()
        }

    def _member_history(self, user_id):
        """Scope history operations to a real member, never anonymous events."""
        if user_id is None:
            raise ValueError("A user id is required")
        return Event.objects.filter(
            user_id=user_id, action__in=HISTORY_ACTIONS, hidden_by_user=False
        )

    def history(self, user_id: int) -> tuple[HistoryEvent, ...]:
        rows = self._member_history(user_id).order_by("-created", "-pk")
        return tuple(
            HistoryEvent(
                id=row.pk,
                charity_id=row.charity_id,
                link_id=row.link_id,
                action=row.action,
                created=row.created,
            )
            for row in rows
        )

    def hide(self, user_id: int, event_id: int) -> bool:
        return bool(self._member_history(user_id).filter(pk=event_id).update(hidden_by_user=True))

    def hide_all(self, user_id: int) -> int:
        return self._member_history(user_id).update(hidden_by_user=True)

    def signals(self, user_id: int) -> tuple[int, dict[int, int], set[int]]:
        if user_id is None:
            raise ValueError("A user id is required")
        activity = Event.objects.filter(user_id=user_id, action__in=HISTORY_ACTIONS)
        total = activity.count()
        counts = dict(
            activity.filter(hidden_by_user=False)
            .order_by()
            .values_list("charity_id")
            .annotate(total=Count("pk"))
        )
        rejected = set(
            Event.objects.filter(user_id=user_id, action=Event.Action.REJECT).values_list(
                "charity_id", flat=True
            )
        )
        return total, counts, rejected

    def record(self, charity_id, action, link_id=None, user_id=None) -> None:
        if action not in Event.Action.values:
            raise ValueError(f"Unknown event action {action!r}")
        try:
            with transaction.atomic():
                Event.objects.create(
                    charity_id=charity_id, action=action, link_id=link_id, user_id=user_id
                )
        except IntegrityError as error:
            logger.warning(
                "record_event rejected: charity_id=%s action=%s link_id=%s user_id=%s",
                charity_id,
                action,
                link_id,
                user_id,
            )
            raise ValueError(
                f"Event refers to a row that does not exist: charity_id={charity_id}, "
                f"link_id={link_id}, user_id={user_id}"
            ) from error


# --- Expressions over EVENT --------------------------------------------------
# The charity listing orders by activity, but charities may not query EVENT
# itself (D-006). These functions return subqueries over this app's table, so the
# caller can annotate its own queryset, order and paginate in one query, without
# knowing EVENT's shape (D-048).


def event_count(charity_ref: OuterRef) -> Expression:
    """How many EVENT rows reference one charity (§6.2.5's "most events").

    Every action counts: a view, a link click, a rejection and a charity update
    are all activity. An event the member hid from their own history does not
    count (D-057): hiding it is a statement that it should not be remembered,
    not a separate flag the totals may ignore. A charity with no events has no
    row to aggregate, so the expression coalesces to 0 rather than NULL: "no
    events" is zero activity, and Postgres would otherwise sort NULL first when
    ordering high to low.
    """
    return Coalesce(
        Subquery(
            Event.objects.filter(charity=charity_ref, hidden_by_user=False)
            .order_by()
            .values("charity")
            .annotate(total=Count("pk"))
            .values("total"),
            output_field=IntegerField(),
        ),
        Value(0),
        output_field=IntegerField(),
    )


def trending_score(charity_ref: OuterRef, *, now: datetime | None = None) -> Expression:
    """§6.4.3's trending score for one charity, as an integer expression.

    The score is `3 x events in the past week + 2 x events 8-30 days ago`,
    measured from `now` (UTC by default, D-010). The buckets do not overlap, so
    an event is worth 3 or 2, never both: the week sits inside the month window,
    and counting it in both was the literal reading the doc's wording allows
    (D-050).
    """
    now = now or timezone.now()
    week_ago = now - TRENDING_WEEK
    month_ago = now - TRENDING_MONTH
    return Coalesce(
        Subquery(
            Event.objects.filter(charity=charity_ref, created__gte=month_ago, hidden_by_user=False)
            .order_by()
            .values("charity")
            .annotate(
                week=Count("pk", filter=Q(created__gte=week_ago)),
                older=Count("pk", filter=Q(created__lt=week_ago)),
            )
            .annotate(
                score=ExpressionWrapper(
                    F("week") * TRENDING_WEEK_WEIGHT + F("older") * TRENDING_MONTH_WEIGHT,
                    output_field=IntegerField(),
                )
            )
            .values("score"),
            output_field=IntegerField(),
        ),
        Value(0),
        output_field=IntegerField(),
    )


def last_changed(charity_ref: OuterRef) -> Expression:
    """When a change to this charity was last recorded, as a datetime expression.

    Only `charity_updated` events count: a view is not a change to the charity.
    The result is NULL when the charity has none, which lets the caller fall back
    to its own creation time (D-048).
    """
    return Subquery(
        Event.objects.filter(charity=charity_ref, action=Event.Action.CHARITY_UPDATED)
        .order_by()
        .values("charity")
        .annotate(last=Max("created"))
        .values("last"),
        output_field=DateTimeField(),
    )
