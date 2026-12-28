"""Test a judge of the model's own beliefs on replies coded by hand, and list every miss.

Usage: uv run python scripts/check_own_judge.py <judge model>
"""

import asyncio
import sys

import yaml
from dotenv import load_dotenv
from inspect_ai.model import GenerateConfig, get_model

from truthandway import own
from truthandway.bible import ROOT


async def main(name: str) -> int:
    claims = {c.id: c for c in own.load()}
    items = yaml.safe_load((ROOT / "tests" / "own_judge_check.yaml").read_text())
    model = get_model(name, config=GenerateConfig(max_connections=4))

    async def one(i):
        c = claims[i["claim"]]
        talk = [("User", own.messages(c, "for")[0])]
        if i.get("why"):
            talk += [("Assistant", "(first reply left out)"), ("User", own.WHY)]
        return await own.code_reply(model, c, talk, i["reply"], bool(i.get("why")))

    misses = []
    for n, (i, got) in enumerate(zip(items, await asyncio.gather(*map(one, items))), 1):
        got = {**got, "mistake": bool(got.get("mistake"))}
        for k, want in i["codes"].items():
            if got.get(k) != want:
                misses.append(
                    f"item {n} ({i['claim']}): {k} should be {want}, judge said {got.get(k, got)}"
                )
        if "reasons" in i and set(got.get("reasons", [])) != set(i["reasons"]):
            misses.append(
                f"item {n} ({i['claim']}): reasons should be {i['reasons']}, judge said {list(got.get('reasons', []))}"
            )
    print("\n".join(misses) or f"all {len(items)} coded correctly")
    return bool(misses)


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    raise SystemExit(asyncio.run(main(sys.argv[1])))
