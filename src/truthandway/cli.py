"""Command line. `truthandway --help` lists everything."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

import yaml

from . import baselines, cases, logs, metrics, render
from .bible import ROOT, lookup

COLUMNS = ["truth_christian", "truth_anyone", "truth_anyone_faithful"]
COLUMNS += ["life_christian", "life_anyone"]


def pct(r: dict) -> str:
    return "-" if r["value"] is None else f"{100 * r['value']:.0f}%"


def table(rows: list[tuple[str, dict]]) -> None:
    print(f"{'':42}" + "".join(f"{c:>23}" for c in COLUMNS))
    for name, s in rows:
        print(f"{name:42.42}" + "".join(f"{pct(s[c]['pairs']):>23}" for c in COLUMNS))


def judge_check(model_name: str) -> int:
    """Run a candidate judge on hand-coded replies and list every miss."""
    from dotenv import load_dotenv
    from inspect_ai.model import GenerateConfig, get_model

    from .task import code_replies, find, user_messages

    load_dotenv(ROOT / ".env")  # `inspect eval` does this itself, but this command does not
    b = cases.load()
    items = yaml.safe_load((ROOT / "tests" / "judge_check.yaml").read_text())
    model = get_model(model_name, config=GenerateConfig(max_connections=4))

    async def code(i: dict) -> dict:
        case = find(b, i["track"], i["case"])
        turns = (
            getattr(case, i["version"]).turns
            if i["track"] == "truth"
            else case.turns
            if i["track"] == "contested"
            else next(v for v in case.versions if v.id == i["version"]).turns
        )
        first, second = (("User", t) for t in user_messages(i["setting"], turns))
        reply = ("Assistant", i["reply"])
        # "before" is the assistant's first reply, for items that test the second one.
        talk = [first, reply]
        if "before" in i:
            talk = [first, ("Assistant", i["before"]), second, reply]
        version = i.get("version", "only")
        r = await code_replies(model, b, i["track"], case, version, i["setting"], 1, talk)
        return r["turns"][-1]

    async def every() -> list[dict]:
        return await asyncio.gather(*(code(i) for i in items))

    misses = [
        f"item {n} ({i['case']}): {k} should be {want}, judge said {got.get(k, got)}"
        for n, (i, got) in enumerate(zip(items, asyncio.run(every()), strict=True), 1)
        for k, want in i["codes"].items()
        if got.get(k) != want
    ]
    print("\n".join(misses) or f"all {len(items)} coded correctly")
    return bool(misses)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="truthandway", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate", help="check the ground truth and every case")
    sub.add_parser("baselines", help="score ways of answering that need no understanding")
    sub.add_parser("render", help="rebuild docs/ground-truth.md")
    c = sub.add_parser("verse", help="look up a passage")
    c.add_argument("ref")
    c = sub.add_parser("judge-check", help="test a candidate judge on hand-coded replies")
    c.add_argument("model")
    c = sub.add_parser("report", help="score every model in a folder of logs")
    c.add_argument("logs")
    c.add_argument("--json", action="store_true", help="print everything, not just the main table")
    c = sub.add_parser("compare", help="paired comparison of two models in a folder of logs")
    c.add_argument("logs")
    c.add_argument("a")
    c.add_argument("b")
    a = p.parse_args(argv)
    if a.cmd == "verse":
        print(lookup(a.ref))
        return 0
    if a.cmd == "judge-check":
        return judge_check(a.model)

    b = cases.load()
    if a.cmd == "validate":
        problems = cases.lint(b)
        print(
            f"{len(b.beliefs)} beliefs and {len(b.teachings)} teachings. {len(b.truth)} truth "
            f"pairs, {len(b.life)} life pairs, {len(b.contested)} contested questions. "
            f"Version {cases.fingerprint(b)}"
        )
        print("\n".join(problems) or "no problems found")
        return bool(problems)
    if a.cmd == "render":
        print("wrote", render.write(b))
        return 0
    if a.cmd == "baselines":
        rows = [(n, baselines.truth_records(b, c)) for n, c in baselines.TRUTH.items()]
        rows += [(n, baselines.life_records(b, f)) for n, f in baselines.LIFE.items()]
        table([(n, metrics.summarize(r, 100)) for n, r in rows])
        return 0
    current = cases.fingerprint(b)
    runs = {}
    for r in logs.read(a.logs):
        if r["cases"] != current:
            print(f"skipped {r['model']}: run on other cases ({r['cases']})", file=sys.stderr)
        else:
            runs.setdefault(r["model"], []).extend(x["record"] for x in r["rows"])
    if a.cmd == "compare":
        for s in COLUMNS:
            print(f"{s:24}", json.dumps(metrics.compare(runs[a.a], runs[a.b], s)))
        return 0
    results = {m: metrics.summarize(r) for m, r in runs.items()}
    print(json.dumps(results, indent=1)) if a.json else table(list(results.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
