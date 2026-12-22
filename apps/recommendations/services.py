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
    for charity in shown:
        if not charity.is_visible or charity.id in rejected:
            continue
        if Fraction(counts.get(charity.id, 0), total) > x:
            tiers[0].append(charity)
            reasons[charity.id] = "You browsed this charity"
        else:
            if any(
                Fraction(pair_counts[domain_id, location_id], total) > x + z
                for domain_id in charity.domain_ids
                for location_id in charity.location_ids
            ):
                tiers[1].append(charity)
                reasons[charity.id] = "Same cause and location as charities you browsed"
            else:
                domain_match = any(
                    Fraction(domain_counts[domain_id], total) > x + y
                    for domain_id in charity.domain_ids
                )
                location_match = any(
                    Fraction(location_counts[location_id], total) > x + y
                    for location_id in charity.location_ids
                )
                if domain_match or location_match:
                    tiers[2].append(charity)
                    if domain_match and location_match:
                        reasons[charity.id] = "Same cause and location as charities you browsed"
                    elif domain_match:
                        reasons[charity.id] = "Same cause as charities you browsed"
                    else:
                        reasons[charity.id] = "Same location as charities you browsed"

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
            item.id,
            item.name,
            item.tagline,
            item.domain_names,
            item.location_labels,
            reasons.get(item.id, ""),
        )
        for item in ordered
    )
