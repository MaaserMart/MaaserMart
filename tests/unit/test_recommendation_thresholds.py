"""The thresholds production actually ships (D-087).

Every test in `test_recommendations.py` hands in its own numbers through
`override_settings`, which is right for the ranking logic and wrong for the shipped
values: nothing pinned them, so a default could be changed — or swapped with its
neighbour — and the suite would still pass. This module pins the three bars and the
relationship between them, and needs no database because it reads settings only.
"""

from fractions import Fraction

import pytest
from django.conf import settings

from apps.recommendations import services as recommendations
from apps.recommendations.services import thresholds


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


def test_the_ranking_reads_the_settings_and_keeps_no_copy_of_its_own(settings):
    """Values that no default in the code could match, so a copy would show up.

    `services.py` used to read `getattr(settings, name, 0.1)`, holding a second copy
    of every number beside the one in `base.py`. D-087 changed the offsets in
    `base.py` and left the copies reading 0.1 and 0.2, contradicting the settings
    the same file was reading. Values below (7, 0.5, 0.35, 0.05) are chosen so that
    a stale copy cannot pass this test.
    """
    settings.RECOMMENDATIONS_MIN_HISTORY = 7
    settings.RECOMMENDATIONS_THRESHOLD = 0.5
    settings.RECOMMENDATIONS_SINGLE_OFFSET = 0.35
    settings.RECOMMENDATIONS_PAIR_OFFSET = 0.05

    minimum, x, y, z = thresholds()

    assert (minimum, x, y, z) == (7, Fraction("0.5"), Fraction("0.35"), Fraction("0.05"))


def test_a_missing_threshold_is_an_error_not_a_guess(monkeypatch):
    """The property the old `getattr` fallbacks destroyed.

    A settings object without `RECOMMENDATIONS_MIN_HISTORY` must raise rather than
    quietly rank with a number that only this file believes. With the fallbacks back
    in place this returns 3 and the ranking runs on a guess, which is how a stale
    copy turns into a wrong page instead of a loud failure.
    """
    bare = type(
        "BareSettings",
        (),
        {
            "RECOMMENDATIONS_THRESHOLD": 0.2,
            "RECOMMENDATIONS_SINGLE_OFFSET": 0.2,
            "RECOMMENDATIONS_PAIR_OFFSET": 0.1,
        },
    )
    monkeypatch.setattr(recommendations, "settings", bare)

    with pytest.raises(AttributeError):
        thresholds()
