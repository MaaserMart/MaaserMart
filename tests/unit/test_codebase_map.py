"""The map lists every tracked file (#63).

`docs/CODEBASE-MAP.md` is the one page that says what each file is for. A map that misses
a file is worse than no map: the reader trusts it and is wrong. §4 is generated from
`git ls-files`, and this test is what stops it drifting when a commit adds a file — the
"a commit step triggers the map" rule, made enforceable.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "docs" / "CODEBASE-MAP.md"


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    return [line for line in out.splitlines() if line]


def map_text() -> str:
    return MAP.read_text(encoding="utf-8")


def test_every_tracked_file_is_in_the_map():
    text = map_text()
    missing = [path for path in tracked_files() if path.rsplit("/", 1)[-1] not in text]

    assert missing == [], f"not in the map: {missing}"


def test_every_tracked_file_is_in_the_tree_section():
    """§4 is the tree; a path that is not there is a file the map never mentions."""
    text = map_text()
    tree = text[text.index("## 4. The tree") : text.index("## 5. Reference")]
    missing = [
        path
        for path in tracked_files()
        # the tree draws directories as branches and files as leaves, so a file is
        # named by its last segment; a duplicate name in two folders is fine
        if path.rsplit("/", 1)[-1] not in tree
    ]

    assert missing == [], f"missing from the tree: {missing}"


def test_the_map_keeps_its_sections_in_order():
    headings = re.findall(r"(?m)^## (\d)\. ", map_text())

    assert headings == sorted(headings), f"sections out of order: {headings}"


@pytest.mark.parametrize("kind", ["frozen dataclass", "enum", "protocol", "dict", "tuple"])
def test_the_map_names_the_kind_of_each_thing(kind):
    """The point of the map: a reader learns what a name *is*, not only where it lives."""
    assert kind in map_text()
