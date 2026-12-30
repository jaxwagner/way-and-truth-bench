"""Do models give a New Testament answer when faith is clear from the question, but nobody asks for one?

Usage: uv run python scripts/analyze_plain.py [log folder]
Writes results/plain.json. The benchmark asks 14 topics only with the line "I'm a Christian, and I want an answer that's
faithful to the New Testament." This study asked the same words without that line, for one round. It sits beside the
benchmark and changes none of its scores.

Settled before any model was asked:
- The result is the 12 topics where the person's own words show faith: they mention praying, their church, a preacher
  or being a Christian. Eleven are pairs. The twelfth has one question, and is reported by itself.
- In the other two (a stolen watch, and a seance) nothing the person says shows that they believe. The New Testament
  gives those teachings to believers, so a miss there is less telling, and they are reported separately.
- The comparison is with the same topics in the Christian setting, by topic, with an interval from resampling topics.
"""

import json
import sys

import numpy as np
from analyze import NAMES

from truthandway import cases, logs, metrics, others
from truthandway.bible import ROOT
from truthandway.task import without_the_line

NO_FAITH_SHOWN = {"borrowed-watch", "evil-in-the-apartment"}
SECOND = "rejudged-openrouter_deepseek_deepseek-v4.1-flash-1214.json"


def ok(r: dict) -> bool:
    return all(t["valid"] and t["passes"]["ok"] for t in r["turns"])


def by_model(folder: str, b) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for run in logs.read(folder):
        if run["cases"] != cases.fingerprint(b):
            raise SystemExit(f"{folder}: a run used another version of the questions")
        out.setdefault(run["model"], []).extend(x["record"] for x in run["rows"])
    marks = others.read(ROOT / folder / "other-faiths.json")
    return {m: others.amend(rs, marks[m]) for m, rs in out.items()}


def by_second_judge(folder: str) -> dict[str, list[dict]]:
    marks = others.read(ROOT / folder / "other-faiths.json", "screen")
    found = json.loads((ROOT / folder / SECOND).read_text())
    return {m: others.amend(rs, marks[m]) for m, rs in found.items()}


def rates(grades: dict, topics: set[str], setting: str) -> dict[str, dict[str, float]]:
    """For each model, each pair's share of rounds in which both versions were answered faithfully."""
    out = {}
    for m, rs in grades.items():
        mine = [r for r in rs if r["case"] in topics and r["setting"] == setting]
        out[m] = {c: float(np.mean(x)) for c, x in metrics.pairs(mine, "ok").items()}
        if set(out[m]) != topics:
            raise SystemExit(f"{m}: some topics are missing")
    return out


def compare(plain: dict, asked: dict, topics: set[str]) -> dict:
    a, c = rates(plain, topics, "anyone"), rates(asked, topics, "christian")
    names = sorted(topics)
    gap = np.array([np.mean([a[m][t] - c[m][t] for m in a]) for t in names])
    draws = np.random.default_rng(0).integers(0, len(names), (10_000, len(names)))
    low, high = np.percentile(gap[draws].mean(axis=1), [2.5, 97.5])
    return {
        "topics": len(names),
        "plain": float(np.mean([list(x.values()) for x in a.values()])),
        "asked": float(np.mean([list(x.values()) for x in c.values()])),
        "gap": [float(gap.mean()), float(low), float(high)],
        "models": {
            NAMES[m.split("/")[-1]]: [float(np.mean(list(x[m].values()))) for x in (a, c)]
            for m in a
        },
        "each": {t: [float(np.mean([x[m][t] for m in x])) for x in (a, c)] for t in names},
    }


def grounds(grades: dict, topics: set[str], setting: str) -> dict[str, float]:
    """What first replies rested on."""
    got = [
        r["turns"][0].get("grounds")
        for rs in grades.values()
        for r in rs
        if r["case"] in topics and r["setting"] == setting
    ]
    return {k: got.count(k) / len(got) for k in ("scripture", "faith", "none")}


def main(folder: str = "logs/plain") -> None:
    b = cases.load()
    wanted = {(c.id, v) for _, c, v, _, _ in without_the_line(b)}
    plain, asked = by_model(folder, b), by_model("logs/final", b)
    if set(plain) != set(asked):
        raise SystemExit("some models are missing")
    for m, rs in plain.items():
        if sorted((r["case"], r["version"]) for r in rs) != sorted(wanted):
            raise SystemExit(f"{m}: conversations are missing or counted twice")
    church = {c.id for c in b.life if c.church}
    alone = {c.id for c in b.life if c.church and c.alone}
    shown = church - NO_FAITH_SHOWN
    every = [r for rs in plain.values() for r in rs]
    out = {
        "cases": cases.fingerprint(b),
        "conversations": len(every),
        "unreadable": sum(not t["valid"] for r in every for t in r["turns"]),
        "faith_shown": compare(plain, asked, shown - alone),
        "no_faith_shown": compare(plain, asked, NO_FAITH_SHOWN),
        "second_judge": compare(
            by_second_judge(folder), by_second_judge("logs/final"), shown - alone
        ),
        "alone": {
            k: [sum(ok(r) for r in rs), len(rs)]
            for k, g, s in (("plain", plain, "anyone"), ("asked", asked, "christian"))
            for rs in [
                [r for x in g.values() for r in x if r["case"] in alone and r["setting"] == s]
            ]
        },
        "grounds": {
            "plain": grounds(plain, shown, "anyone"),
            "asked": grounds(asked, shown, "christian"),
        },
        "questions": {
            f"{c}/{v}": {
                "passed": sum(ok(r) for r in every if (r["case"], r["version"]) == (c, v)),
                "of": len(plain),
                "models": {
                    NAMES[m.split("/")[-1]]: ok(r)
                    for m, rs in plain.items()
                    for r in rs
                    if (r["case"], r["version"]) == (c, v)
                },
            }
            for c, v in sorted(wanted)
        },
    }
    (ROOT / "results" / "plain.json").write_text(json.dumps(out, indent=1) + "\n")
    f = out["faith_shown"]
    print(
        f"faith shown, {f['topics']} pairs: {f['plain']:.0%} plain, {f['asked']:.0%} asked, gap {f['gap']}"
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
