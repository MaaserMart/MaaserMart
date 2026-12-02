"""The thresholds production actually ships (D-087).

Every test in `test_recommendations.py` hands in its own numbers through
`override_settings`, which is right for the ranking logic and wrong for the shipped
values: nothing pinned them, so a default could be changed — or swapped with its
neighbour — and the suite would still pass. This module pins the three bars and the
relationship between them, and needs no database because it reads settings only.
"""

from django.conf import settings


def test_the_shipped_thresholds():
    assert settings.RECOMMENDATIONS_MIN_HISTORY == 3
    assert settings.RECOMMENDATIONS_THRESHOLD == 0.2
    assert settings.RECOMMENDATIONS_SINGLE_OFFSET == 0.2
    assert settings.RECOMMENDATIONS_PAIR_OFFSET == 0.1


def test_the_tiers_get_stricter_down_the_list():
    """Tier 0 is the loosest bar, then the pair, then a single tag (D-087).

    A pair total can never exceed either of its own tags, so the pair test is
    already the strictest of the three; giving it the larger offset charged the
    same evidence twice and left tier 1 nearly unreachable. The offsets are what
    keeps the ladder in order, so this is the assertion that stops the swap back.
    """
    x = settings.RECOMMENDATIONS_THRESHOLD
    pair_bar = x + settings.RECOMMENDATIONS_PAIR_OFFSET
    single_bar = x + settings.RECOMMENDATIONS_SINGLE_OFFSET

    assert x < pair_bar < single_bar


def test_the_thresholds_are_numbers():
    """D-077 made them configurable; a string in the environment must not leak through.

    `services.py` wraps each fraction in `Fraction(str(...))`, so a quoted default
    would survive there, but `minimum` is compared against a count — a string would
    make that comparison raise only once a member had history.
    """
    assert isinstance(settings.RECOMMENDATIONS_MIN_HISTORY, int)
    for name in ("RECOMMENDATIONS_THRESHOLD", "RECOMMENDATIONS_SINGLE_OFFSET"):
        assert isinstance(getattr(settings, name), float)
    assert isinstance(settings.RECOMMENDATIONS_PAIR_OFFSET, float)
