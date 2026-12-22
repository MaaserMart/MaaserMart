"""Rank recommendations from a member's activity (§6.2.11)."""

import logging
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from django.conf import settings

from apps.charities import services as charities
from apps.events import services as events

logger = logging.getLogger("maasermart.recommendations.audit")


@dataclass(frozen=True)
class Recommendation:
    """Fields the dashboard needs, without exposing a charity model."""

    id: int
    name: str
    tagline: str | None
    domains: tuple[str, ...] = ()
    locations: tuple[str, ...] = ()
    reason: str = ""
    tier: int = 2
    matched: tuple[str, ...] = ()


def thresholds() -> tuple[int, Fraction, Fraction, Fraction]:
    """The four numbers, read from settings and nowhere else (D-087).

    These were `getattr(settings, name, <fallback>)`, so this file carried a second
    copy of every default beside the one in `config/settings/base.py`. D-087 changed
    the two offsets there and left these reading 0.1 and 0.2, so the file stated the
    opposite of the settings it was reading. The copies were dead — `getattr` returns
    the setting whenever it exists, and `base.py` defines all four — but a fallback
    is a claim about the default, and this one was wrong. The day a settings module
    omits a key is the day it starts being right about the wrong number.

    Settings are the single source of truth, so nothing here needs remembering.
    """
    return (
        settings.RECOMMENDATIONS_MIN_HISTORY,
        Fraction(str(settings.RECOMMENDATIONS_THRESHOLD)),
        Fraction(str(settings.RECOMMENDATIONS_SINGLE_OFFSET)),
        Fraction(str(settings.RECOMMENDATIONS_PAIR_OFFSET)),
    )


def has_enough_history(user_id) -> bool:
    """Whether the member has enough activity for the algorithm to run (§6.2.11).

    The dashboard uses this to say "not enough history yet" rather than the
    vaguer "no recommendations", which the design lists as the failure path.
    """
    total, _, _ = events.recommendation_signals(user_id)
    minimum, *_ = thresholds()
    return total > 0 and total >= minimum


def recommend_for(user_id) -> tuple[Recommendation, ...]:
    """Return published charities in tier order, excluding every prior rejection.

    Thresholds are proportions, and are strict as in the design. Hidden events
    remain in the denominator but not the numerator.
    """
    total, counts, rejected = events.recommendation_signals(user_id)
    minimum, x, y, z = thresholds()
    if total < minimum or total == 0:
        logger.info("recommendation user_id=%s total=%s tiers=[]", user_id, total)
        return ()

    shown = charities.recommendation_charities(counts.keys())
    by_id = {charity.id: charity for charity in shown}
    domain_counts = defaultdict(int)
    location_counts = defaultdict(int)
    pair_counts = defaultdict(int)
    for charity_id, count in counts.items():
        charity = by_id.get(charity_id)
        if charity is None:
            continue
        for domain_id in charity.domain_ids:
            domain_counts[domain_id] += count
            for location_id in charity.location_ids:
                pair_counts[domain_id, location_id] += count
        for location_id in charity.location_ids:
            location_counts[location_id] += count

    tiers = [[], [], []]
    reasons: dict[int, str] = {}
    tiers_by_id: dict[int, int] = {}
    matched_by_id: dict[int, tuple[str, ...]] = {}
    for charity in shown:
        if not charity.is_visible or charity.id in rejected:
            continue
        domain_names = dict(charity.domain_labels)
        location_names = dict(charity.location_labels_by_id)
        if Fraction(counts.get(charity.id, 0), total) > x:
            tier = 0
            matched: tuple[str, ...] = ()
            reason = "You browsed this charity"
        else:
            pair_matches = [
                (domain_id, location_id)
                for domain_id in charity.domain_ids
                for location_id in charity.location_ids
                if Fraction(pair_counts[domain_id, location_id], total) > x + z
            ]
            if pair_matches:
                tier = 1
                matched_domains = sorted({domain_id for domain_id, _ in pair_matches})
                matched_locations = sorted({location_id for _, location_id in pair_matches})
                matched = tuple(
                    [f"cause: {domain_names[d]}" for d in matched_domains if d in domain_names]
                    + [
                        f"location: {location_names[loc_id]}"
                        for loc_id in matched_locations
                        if loc_id in location_names
                    ]
                )
                reason = "Same cause and location as charities you browsed"
                if matched:
                    reason += ": " + "; ".join(matched)
            else:
                domain_matches = sorted(
                    domain_id
                    for domain_id in charity.domain_ids
                    if Fraction(domain_counts[domain_id], total) > x + y
                )
                location_matches = sorted(
                    location_id
                    for location_id in charity.location_ids
                    if Fraction(location_counts[location_id], total) > x + y
                )
                if not (domain_matches or location_matches):
                    continue
                tier = 2
                matched = tuple(
                    [f"cause: {domain_names[d]}" for d in domain_matches if d in domain_names]
                    + [
                        f"location: {location_names[loc_id]}"
                        for loc_id in location_matches
                        if loc_id in location_names
                    ]
                )
                if domain_matches and location_matches:
                    reason = "Same cause and location as charities you browsed"
                elif domain_matches:
                    reason = "Same cause as charities you browsed"
                else:
                    reason = "Same location as charities you browsed"
                if matched:
                    reason += ": " + "; ".join(matched)
        tiers[tier].append(charity)
        tiers_by_id[charity.id] = tier
        reasons[charity.id] = reason
        matched_by_id[charity.id] = matched

    for tier in tiers:
        tier.sort(key=lambda item: (item.name.casefold(), item.id))
    ordered = [charity for tier in tiers for charity in tier]
    # Technical logs are server-side only. Do not include event IDs, text or names.
    logger.info(
        "recommendation user_id=%s total=%s domain_shares=%s location_shares=%s tiers=%s",
        user_id,
        total,
        {key: value / total for key, value in domain_counts.items()},
        {key: value / total for key, value in location_counts.items()},
        [[charity.id for charity in tier] for tier in tiers],
    )
    return tuple(
        Recommendation(
            id=item.id,
            name=item.name,
            tagline=item.tagline,
            domains=item.domain_names,
            locations=item.location_labels,
            reason=reasons.get(item.id, ""),
            tier=tiers_by_id.get(item.id, 2),
            matched=matched_by_id.get(item.id, ()),
        )
        for item in ordered
    )
