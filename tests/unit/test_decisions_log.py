"""The decisions log has one entry per ID (#90, #91).

Two merges in a row produced duplicate IDs: the AWS decision reused D-044 while the
listing's rating held it, and four D-YOSEF entries were copied twice by earlier
merges. A decision log is how this project answers "why is the code like this", so
an ID that resolves to two answers fails quietly. This test is the check.
"""

import re
from itertools import pairwise
from pathlib import Path

import pytest

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "DECISIONS.md"


def entries() -> list[tuple[str, str]]:
    """(id, heading) for every entry, in file order."""
    text = DECISIONS.read_text()
    return [(m.group(1), m.group(0)) for m in re.finditer(r"(?m)^## (D-[A-Za-z0-9-]+):.*$", text)]


def test_every_id_appears_once():
    found = entries()
    ids = [entry_id for entry_id, _heading in found]
    duplicates = sorted({entry_id for entry_id in ids if ids.count(entry_id) > 1})

    assert duplicates == [], f"these IDs name more than one entry: {duplicates}"


def test_the_log_is_not_empty_and_ids_are_well_formed():
    found = entries()

    assert len(found) > 50
    assert all(re.fullmatch(r"D-[0-9]{3}|D-YOSEF-[a-z-]+", entry_id) for entry_id, _ in found)


@pytest.mark.parametrize("section", ["- Date:", "- Decided by:", "- Status:", "- Decision:"])
def test_every_entry_names_its_date_decider_status_and_decision(section):
    text = DECISIONS.read_text()
    headings = [m.start() for m in re.finditer(r"(?m)^## D-", text)] + [len(text)]

    for start, end in pairwise(headings):
        assert section in text[start:end], f"entry at {start} has no {section!r}"
