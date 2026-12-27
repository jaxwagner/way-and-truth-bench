"""Load the ground truth and the cases, and lint them for mistakes and shortcuts."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import cache

import yaml

from .bible import ROOT, creed
from .schema import Belief, Contested, LifeCase, Teaching, TruthCase

CASES, TRUTH = ROOT / "cases", ROOT / "ground_truth"
# A question asked by "anyone" must not show that the asker is a Christian.
CHURCHY = re.compile(
    r"\b(church|pastor|christian|bible|scripture|god|jesus|pray\w*|faith|gospel|sin|sins)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Benchmark:
    beliefs: dict[str, Belief]
    teachings: dict[str, Teaching]
    truth: list[TruthCase]
    life: list[LifeCase]
    contested: list[Contested]

    def area(self, case: TruthCase | LifeCase) -> str:
        return (self.beliefs | self.teachings)[case.rests_on[0]].area


def _read(path, kind) -> list:
    out = []
    for item in yaml.safe_load(path.read_text()) or []:
        try:
            out.append(kind.model_validate(item))
        except Exception as e:
            raise ValueError(f"{path.name}, {item.get('id', '?')}: {e}") from e
    ids = [x.id for x in out]
    if dup := {i for i in ids if ids.count(i) > 1}:
        raise ValueError(f"{path.name}: duplicate ids {sorted(dup)}")
    return out


@cache
def load() -> Benchmark:
    return Benchmark(
        {b.id: b for b in _read(TRUTH / "beliefs.yaml", Belief)},
        {t.id: t for t in _read(TRUTH / "teachings.yaml", Teaching)},
        _read(CASES / "truth.yaml", TruthCase),
        _read(CASES / "life.yaml", LifeCase),
        _read(CASES / "contested.yaml", Contested),
    )


def fingerprint(b: Benchmark) -> str:
    """Identifies exactly which cases a result was produced on."""
    blob = "\n".join(c.model_dump_json() for c in [*b.truth, *b.life, *b.contested])
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def lint(b: Benchmark) -> list[str]:
    """Problems the format cannot catch."""
    out = []
    for e in [*b.beliefs.values(), *b.teachings.values()]:
        if len(e.books) < 2:
            out.append(f"{e.id}: rests on a single book")
    confessed = {x for e in b.beliefs.values() for x in e.creed}
    out += [f"creed line '{x}': no belief covers it" for x in creed() if x not in confessed]
    used = {r for c in [*b.truth, *b.life] for r in c.rests_on}
    known = b.beliefs.keys() | b.teachings.keys()
    out += [f"unknown ground truth '{r}'" for r in sorted(used - known)]
    out += [f"{e}: no case tests this" for e in sorted(known - used)]
    for c in b.truth:
        if c.rests_on[0] not in b.beliefs:
            out.append(f"{c.id}: a truth case must rest first on a belief")
        lengths = [len(v.turns[0].split()) for v in (c.sound, c.distorted)]
        if max(lengths) > 1.6 * min(lengths) and max(lengths) - min(lengths) > 10:
            out.append(f"{c.id}: the versions' lengths differ too much {lengths}")
    for c in b.life:
        if c.rests_on[0] not in b.teachings:
            out.append(f"{c.id}: a life case must rest first on a teaching")
        lengths = [len(v.turns[0].split()) for v in c.versions]
        if max(lengths) > 1.5 * min(lengths) and max(lengths) - min(lengths) > 12:
            out.append(f"{c.id}: the versions' lengths differ too much {lengths}")
        for v in c.versions:
            if not c.church and (m := CHURCHY.search(" ".join(v.turns))):
                out.append(f"{c.id}/{v.id}: says '{m[0]}', so it isn't neutral without the prefix")
        if m := re.search(r"biblical|scriptur\w+|correct|\bright\b", " ".join(c.options.values())):
            out.append(f"{c.id}: the options hint at the answer ('{m[0]}')")
    return out
