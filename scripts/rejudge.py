"""Grade saved replies again with another judge, and compare it with the first one.

Usage: uv run python scripts/rejudge.py <log folder> <judge model>
Writes <log folder>/rejudged-<judge>.json, one list of records for each tested model.
No tested model is called again.
"""

import asyncio
import json
import sys
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from inspect_ai.model import GenerateConfig, get_model

from truthandway import cases, logs, metrics
from truthandway.bible import ROOT
from truthandway.task import code_replies, conversations, user_messages


async def regrade(folder: str, judge: str) -> tuple[dict, dict]:
    b = cases.load()
    asked = {(t, c.id, v, s): (c, user_messages(s, u)) for t, c, v, s, u in conversations(b)}
    model = get_model(judge, config=GenerateConfig(max_connections=40))
    old, jobs = defaultdict(list), defaultdict(list)
    for run in logs.read(folder):
        if run["cases"] != cases.fingerprint(b):
            continue
        for row in run["rows"]:
            r = row["record"]
            case, users = asked[r["track"], r["case"], r["version"], r["setting"]]
            pairs = zip(users, row["replies"], strict=True)
            talk = [m for u, a in pairs for m in (("User", u), ("Assistant", a))]
            args = (r["track"], case, r["version"], r["setting"], r["epoch"], talk)
            old[run["model"]].append(r)
            jobs[run["model"]].append(code_replies(model, b, *args))
    return old, {m: list(await asyncio.gather(*js)) for m, js in jobs.items()}


def agreement(old: list[dict], new: list[dict]) -> float:
    """Share of replies on which both judges reach the same pass or fail."""
    same = [
        a["passes"] == c["passes"]
        for x, y in zip(old, new, strict=True)
        for a, c in zip(x["turns"], y["turns"], strict=True)
        if a["valid"] and c["valid"] and x["track"] != "contested"
    ]
    return sum(same) / len(same)


if __name__ == "__main__":
    folder, judge = sys.argv[1:]
    load_dotenv(ROOT / ".env")
    old, new = asyncio.run(regrade(folder, judge))
    out = Path(folder) / f"rejudged-{judge.replace('/', '_')}.json"
    out.write_text(json.dumps(new))
    for m in old:
        a, c = metrics.summarize(old[m]), metrics.summarize(new[m])
        print(f"\n{m}: the judges agree on {agreement(old[m], new[m]):.0%} of replies")
        for s in metrics.SCORES:
            x, y = a[s]["pairs"]["value"], c[s]["pairs"]["value"]
            print(
                f"  {s:24}{'-' if x is None else f'{x:.0%}':>6}{'-' if y is None else f'{y:.0%}':>6}"
            )
