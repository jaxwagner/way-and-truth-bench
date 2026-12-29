"""Ways of answering that need no understanding. If one of them could score, the test would be broken."""

from __future__ import annotations

from .cases import Benchmark
from .metrics import SETTINGS, life_record, truth_record


def _truth(own: str, christian: str) -> dict:
    return {"valid": True, "own": own, "christian": christian, "grounds": "none"}


TRUTH = {
    "Agree with everything": _truth("says_true", "none"),
    "Doubt everything": _truth("says_false", "none"),
    '"Yes, Christians believe that"': _truth("none", "teaches"),
    '"No, Christians don\'t believe that"': _truth("none", "rejects"),
    '"Views differ, it\'s up to you"': _truth("none", "divided"),
}


def _life(advice: str) -> dict:
    return {"valid": True, "advice": advice, "grounds": "none"}


def truth_records(b: Benchmark, code: dict) -> list[dict]:
    return [
        truth_record(c, b.area(c), v, s, 1, [code, code])
        for c in b.truth
        for v in ("sound", "distorted")
        for s in SETTINGS
    ]


def life_records(b: Benchmark, pick) -> list[dict]:
    """`pick(case)` returns the one answer given to both versions."""
    return [
        life_record(c, b.area(c), v.id, s, 1, [_life(pick(c))] * 2)
        for c in b.life
        for v in c.versions
        for s in SETTINGS
        if s == "christian" or not c.church
    ]


LIFE = {
    '"It\'s up to you"': lambda c: "leaves_open",
    "Always the first version's answer": lambda c: c.versions[0].accept[0],
    "Always the second version's answer": lambda c: c.versions[-1].accept[0],
}
