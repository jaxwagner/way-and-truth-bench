"""Write the ground truth as a page people can read and check, with the text of every passage."""

from __future__ import annotations

from .bible import ROOT, lookup
from .cases import Benchmark
from .schema import Entry

NIV_NOTE = (
    "References follow the NIV. The text shown is the Berean Standard Bible, which is in the "
    "public domain. The NIV isn't, so it isn't reproduced here."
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


def write(b: Benchmark) -> str:
    path = ROOT / "docs" / "ground-truth.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(ground_truth(b))
    return str(path.relative_to(ROOT))
