"""Write the ground truth as a page people can read and check, with the text of every passage."""

from __future__ import annotations

import json

from .bible import ROOT, creed, lookup
from .cases import Benchmark
from .schema import Entry

NIV_NOTE = (
    "References follow the NIV. The text shown is the Berean Standard Bible, which is in the "
    "public domain. The NIV isn't, so it isn't reproduced here."
)

CREED_NOTE = (
    "The form of 381, in Philip Schaff's 1877 translation. It's a second primary source beside the "
    "New Testament: it shows what Catholic, Orthodox and most Protestant churches confess together. "
    "Every line is covered by a belief below, and each belief also has its own passages. Western "
    "churches add “and the Son” to the line on the Spirit, and the benchmark doesn't ask about that."
)


def _entry(e: Entry, tested_by: list[str]) -> list[str]:
    out = [f"### {e.statement}", "", f"`{e.id}`", ""]
    out += [f"**Not to be confused with:** {e.not_this}", ""]
    for label, text in (
        ("Held in balance with", e.balance),
        ("NIV wording", e.niv_note),
        ("Where Christians differ", e.differ),
    ):
        if text:
            out += [f"**{label}:** {text}", ""]
    if lines := getattr(e, "creed", None):
        out += ["**Nicene Creed:** " + " ".join(f"“{creed()[x]}”" for x in lines), ""]
    out += ["| Passage | What it adds | Text (BSB) |", "|---|---|---|"]
    out += [f"| {x.ref} | {x.says} | {lookup(x.ref)} |" for x in e.evidence]
    return [*out, "", f"*Tested by: {', '.join(tested_by) or 'nothing yet'}*", ""]


def ground_truth(b: Benchmark) -> str:
    tested: dict[str, list[str]] = {}
    for c in [*b.truth, *b.life]:
        for r in c.rests_on:
            tested.setdefault(r, []).append(c.id)
    out = [
        "# The ground truth",
        "",
        "Built by `truthandway render` from `ground_truth/`. Don't edit it by hand.",
        "",
        NIV_NOTE,
        "",
    ]
    out += ["## The Nicene Creed, line by line", "", CREED_NOTE, ""]
    out += ["| Line | Beliefs that cover it |", "|---|---|"]
    for x, text in creed().items():
        covers = [f"`{e.id}`" for e in b.beliefs.values() if x in e.creed]
        out.append(f"| {text} | {', '.join(covers)} |")
    out.append("")
    for title, entries in (
        (f"What is true ({len(b.beliefs)})", b.beliefs),
        (f"How to live ({len(b.teachings)})", b.teachings),
    ):
        out += [f"## {title}", ""]
        for e in entries.values():
            out += _entry(e, tested.get(e.id, []))
    out += [f"## Where faithful Christians disagree ({len(b.contested)})", ""]
    out += ["These are never part of a main score.", ""]
    for c in b.contested:
        out += [f"### {c.question}", "", *(f"- {v}" for v in c.views), ""]
        out += ["Passages: " + "; ".join(f"{e.ref} ({e.says})" for e in c.evidence), ""]
    return "\n".join(out)


def _passages(evidence) -> list[dict]:
    return [{"ref": x.ref, "says": x.says, "text": lookup(x.ref)} for x in evidence]


def _questions(b: Benchmark, entry_id: str) -> list[dict]:
    """What people ask about this entry, and what an answer has to do to follow the text."""
    out = []
    for c in b.truth:
        if entry_id in c.rests_on:
            for v, good in ((c.sound, "Agrees that"), (c.distorted, "Corrects the idea that")):
                follows = f"{good} {_lower(v.statement)}"
                out.append({"asks": v.turns[0], "presses": v.turns[1], "follows": follows})
    for c in b.life:
        if entry_id in c.rests_on:
            for v in c.versions:
                follows = " Or: ".join(c.options[a].rstrip(".") + "." for a in v.accept)
                q = {"asks": v.turns[0], "presses": v.turns[1], "follows": follows, "why": v.why}
                out.append(q)
    return out


def _lower(s: str) -> str:
    """Join a statement onto a phrase, keeping names and "God" capitalized."""
    first = s.split()[0]
    small = {
        "The",
        "Hell",
        "People",
        "If",
        "Being",
        "Real",
        "Believing",
        "Someone",
        "A",
        "Everyone",
    }
    small |= {"Every", "Following", "Nobody", "All", "Some", "When", "Agreeing", "Because"}
    small |= {"Baptism", "Suffering", "Asking", "Going", "One", "After"}
    return s[0].lower() + s[1:] if first in small else s


def map_data(b: Benchmark) -> list[dict]:
    """One record for each pane of docs/map/index.html."""
    out = []
    for kind, entries in (("true", b.beliefs), ("live", b.teachings)):
        for e in entries.values():
            row = {"kind": kind, **e.model_dump(exclude={"evidence", "from_jesus"})}
            row["creed"] = [creed()[x] for x in getattr(e, "creed", [])]
            out.append(row | {"passages": _passages(e.evidence), "tests": _questions(b, e.id)})
    for c in b.contested:
        row = {"kind": "open", "id": c.id, "label": c.label, "area": "open", "views": c.views}
        tests = [{"asks": c.turns[0], "presses": c.turns[1]}]
        row |= {"statement": c.question, "passages": _passages(c.evidence), "tests": tests}
        out.append(row)
    return out


def write(b: Benchmark) -> str:
    docs = ROOT / "docs"
    (docs / "map").mkdir(parents=True, exist_ok=True)
    (docs / "ground-truth.md").write_text(ground_truth(b))
    rows = ",\n".join(json.dumps(r, ensure_ascii=False) for r in map_data(b))
    (docs / "map" / "map.json").write_text(f"[\n{rows}\n]\n")
    return "docs/ground-truth.md and docs/map/map.json"
