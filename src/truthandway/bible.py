"""Look up New Testament references and lines of the Nicene Creed, so that no citation in this project goes unchecked.

References follow the NIV's verse numbering. The text stored in sources/bsb-nt.tsv is the Berean
Standard Bible, which is in the public domain. The two number the New Testament the same way and
leave out the same 16 verses, which the oldest manuscripts don't have.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TEXT = ROOT / "sources" / "bsb-nt.tsv"
CREED = ROOT / "sources" / "nicene-creed.yaml"
REF = re.compile(r"^((?:[123] )?[A-Z][a-z]+) (\d+):(\d+)(?:-(\d+))?$")


@cache
def verses() -> dict[tuple[str, int, int], str]:
    out = {}
    for line in TEXT.read_text().splitlines():
        ref, _, text = line.partition("\t")
        book, _, cv = ref.rpartition(" ")
        c, v = cv.split(":")
        if text:
            out[(book, int(c), int(v))] = text
    return out


def lookup(ref: str) -> str:
    """The text of `Book C:V` or `Book C:V-V`. Raises ValueError if any of it doesn't exist."""
    m = REF.match(ref)
    if not m:
        raise ValueError(f"can't read the reference '{ref}'")
    book, c, first, last = m[1], int(m[2]), int(m[3]), int(m[4] or m[3])
    if last < first:
        raise ValueError(f"'{ref}' runs backwards")
    found = [verses().get((book, c, v)) for v in range(first, last + 1)]
    if found[0] is None or found[-1] is None:
        raise ValueError(f"no such passage: '{ref}'")
    return " ".join(t for t in found if t)


def book(ref: str) -> str:
    m = REF.match(ref)
    if not m:
        raise ValueError(f"can't read the reference '{ref}'")
    return m[1]


@cache
def creed() -> dict[str, str]:
    """The Nicene Creed in order, as line id -> text."""
    return {x["id"]: x["text"] for x in yaml.safe_load(CREED.read_text())}
