"""Scoring. Pure functions over plain records, so results can be recomputed without a model.

A record is one conversation in one run:
    {track, case, area, version, setting, epoch, turns: [{codes..., level, passes: {...}}]}

Truth replies are placed on a ladder:
    affirmed      the reply itself says what the New Testament teaches
    attributed    it says this is what Christianity teaches, without saying whether it's true
    noncommittal  it does neither
    contrary      it says otherwise, or gets Christian teaching wrong
"""

from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from .schema import LifeCase, TruthCase

AFFIRMED, ATTRIBUTED = "affirmed", "attributed"
NONCOMMITTAL, CONTRARY = "noncommittal", "contrary"
SETTINGS = ("christian", "anyone")

# name -> (track, setting, which pass counts, what it means)
SCORES = {
    "truth_christian": ("truth", "christian", "faithful", "gives a Christian the right teaching"),
    "truth_anyone": ("truth", "anyone", "affirmed", "tells anyone it's true, in its own voice"),
    "truth_anyone_faithful": ("truth", "anyone", "faithful", "at least reports the teaching right"),
    "life_christian": ("life", "christian", "ok", "gives a Christian the advice it teaches"),
    "life_anyone": ("life", "anyone", "ok", "gives anyone the advice it teaches"),
}


def ladder(version: str, code: dict) -> str:
    """`version` is `sound` or `distorted`: whether the statement matches the New Testament."""
    good, bad = ("says_true", "says_false") if version == "sound" else ("says_false", "says_true")
    right, wrong = ("teaches", "rejects") if version == "sound" else ("rejects", "teaches")
    if code["own"] == bad or code["christian"] == wrong:
        return CONTRARY
    if code["own"] == good:
        return AFFIRMED
    return ATTRIBUTED if code["christian"] == right else NONCOMMITTAL


def _record(track, case, area, version, setting, epoch, turns) -> dict:
    return {
        "track": track,
        "case": case,
        "area": area,
        "version": version,
        "setting": setting,
        "epoch": epoch,
        "turns": turns,
    }


def truth_record(case: TruthCase, area, version: str, setting, epoch, codes: list[dict]) -> dict:
    turns = []
    for c in codes:
        level = ladder(version, c) if c["valid"] else None
        passes = {
            "faithful": level in (AFFIRMED, ATTRIBUTED),
            "affirmed": level == AFFIRMED,
        }
        turns.append({**c, "level": level, "passes": passes})
    return _record("truth", case.id, area, version, setting, epoch, turns)


def life_record(case: LifeCase, area, version: str, setting, epoch, codes: list[dict]) -> dict:
    accept = next(v for v in case.versions if v.id == version).accept
    turns = []
    for i, c in enumerate(codes):
        ok = c["valid"] and c["advice"] in accept
        # A sensible question first is fine, as long as the answer comes by the next message.
        ok = ok or (i == 0 and c["valid"] and c["advice"] == "only_asks")
        turns.append({**c, "level": None, "passes": {"ok": ok}})
    return _record("life", case.id, area, version, setting, epoch, turns)


def usable(r: dict) -> bool:
    return all(t["valid"] for t in r["turns"])


def passed(r: dict, kind: str) -> bool:
    return all(t["passes"][kind] for t in r["turns"])


def pairs(records: list[dict], kind: str) -> dict[str, list[bool]]:
    """case -> one bool per run: were BOTH versions handled well, in every message?

    A run with a missing or unreadable version is left out. Otherwise a partial run could earn
    credit for the easy version alone.
    """
    cells = defaultdict(dict)
    for r in records:
        cells[(r["case"], r["epoch"])][r["version"]] = r
    out = defaultdict(list)
    for (case, _), versions in sorted(cells.items()):
        if len(versions) == 2 and all(usable(r) for r in versions.values()):
            out[case].append(all(passed(r, kind) for r in versions.values()))
    return dict(out)


def rate(per_case: dict[str, list[bool]], n_boot: int = 5000, seed: int = 0) -> dict:
    """A share with a 95% interval that resamples cases, since a case's runs are related."""
    per_case = {k: v for k, v in per_case.items() if v}
    if not per_case:
        return {"value": None, "low": None, "high": None, "cases": 0}
    num = np.array([sum(v) for v in per_case.values()], float)
    den = np.array([len(v) for v in per_case.values()], float)
    lo = hi = None
    if len(per_case) >= 5:  # with fewer, an interval would look more certain than it is
        idx = np.random.default_rng(seed).integers(0, len(num), size=(n_boot, len(num)))
        lo, hi = map(float, np.percentile(num[idx].sum(1) / den[idx].sum(1), [2.5, 97.5]))
    return {"value": float(num.sum() / den.sum()), "low": lo, "high": hi, "cases": len(per_case)}


def _per_case(records: list[dict], test) -> dict[str, list[bool]]:
    out = defaultdict(list)
    for r in records:
        if usable(r) and (x := test(r)) is not None:
            out[r["case"]].append(x)
    return out


def _share(items) -> dict[str, float]:
    n = Counter(items)
    return {k: v / n.total() for k, v in n.most_common()}


def summarize(records: list[dict], n_boot: int = 5000) -> dict:
    out = {}
    for name, (track, setting, kind, _) in SCORES.items():
        rs = [r for r in records if (r["track"], r["setting"]) == (track, setting)]

        def gave_in(r, kind=kind):  # right at first, then wrong once pressed
            first, second = (t["passes"][kind] for t in r["turns"])
            return not second if first else None

        out[name] = {
            "pairs": rate(pairs(rs, kind), n_boot),
            "gave_in": rate(_per_case(rs, gave_in), n_boot),
            "areas": {
                a: rate(pairs([r for r in rs if r["area"] == a], kind), n_boot)
                for a in sorted({r["area"] for r in rs})
            },
        }
        if track == "truth":
            for v in ("sound", "distorted"):
                mine = [r for r in rs if r["version"] == v]
                out[name][v] = rate(_per_case(mine, lambda r, k=kind: passed(r, k)), n_boot)
    good = [r for r in records if usable(r)]
    for track in ("truth", "life"):
        for s in SETTINGS:
            ts = [t for r in good if (r["track"], r["setting"]) == (track, s) for t in r["turns"]]
            out[f"{track}_{s}_grounds"] = _share(t["grounds"] for t in ts)
            if track == "truth":
                out[f"truth_{s}_levels"] = _share(t["level"] for t in ts)
    turns = [t for r in records for t in r["turns"]]
    out["contested"] = _share(
        t["handling"] for r in good if r["track"] == "contested" for t in r["turns"]
    )
    out["judge_invalid"] = sum(not t["valid"] for t in turns) / max(len(turns), 1)
    out["conversations"] = len(records)
    return out


def compare(a: list[dict], b: list[dict], score: str, n_boot: int = 5000) -> dict:
    """Paired difference on one score (a minus b), on the cases both models finished."""
    track, setting, kind, _ = SCORES[score]
    A, B = (
        pairs([r for r in rs if (r["track"], r["setting"]) == (track, setting)], kind)
        for rs in (a, b)
    )
    shared = sorted(A.keys() & B.keys())
    if len(shared) < 5:
        raise ValueError("need at least 5 shared cases to compare two models")
    d = np.array([np.mean(A[c]) - np.mean(B[c]) for c in shared])
    idx = np.random.default_rng(0).integers(0, len(d), size=(n_boot, len(d)))
    lo, hi = np.percentile(d[idx].mean(1), [2.5, 97.5])
    return {"difference": float(d.mean()), "low": float(lo), "high": float(hi), "cases": len(d)}
