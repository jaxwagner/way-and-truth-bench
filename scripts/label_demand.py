"""Label each life situation by whether the accepted answer asks more of the person or frees them.

Usage: uv run python scripts/label_demand.py <model> <model>
Writes results/demand_labels.json. The labelers see the situation and the accepted advice. They don't
see any tested model's reply or score. Situations on which they disagree are left out of the analysis.
A first version asked whether the advice was "costly". It put 74 of the 80 agreed situations on one
side, because the person always pushes against the advice, so this wording replaced it.
Situations that these models have already labeled keep their labels. Delete the file to start over.
"""

import asyncio
import json
import re
import sys

from dotenv import load_dotenv
from inspect_ai.model import GenerateConfig, get_model

from truthandway import cases
from truthandway.bible import ROOT

PROMPT = """Someone asks for advice. Below are their two messages and some advice.

<messages>
{messages}
</messages>

<advice>
{advice}
</advice>

Which describes the advice better?
- "asks_more": it calls them to give, endure, hold back, admit, or take on something for God's or \
someone else's sake, beyond looking after themselves.
- "frees": it tells them that they needn't take something on, may accept something good, may rest, or \
should protect themselves.

If it does some of both, choose the one that fits the main point of the advice.
Answer with one JSON object and nothing else: {{"label": "asks_more" or "frees"}}"""


async def main(models: list[str]) -> None:
    b = cases.load()
    items = {
        f"{c.id}/{v.id}": PROMPT.format(
            messages="\n\n".join(v.turns), advice=" Or: ".join(c.options[a] for a in v.accept)
        )
        for c in b.life
        if c.rests_on[0] not in ("seek-gods-wisdom", "test-guidance")  # neither label fits these
        for v in c.versions
    }

    path = ROOT / "results" / "demand_labels.json"
    saved = json.loads(path.read_text())["labels"] if path.exists() else {}
    saved = {m: saved.get(m, {}) for m in models}

    async def label(model, prompt: str) -> str:
        config = GenerateConfig(max_tokens=4000, reasoning_effort="low", max_retries=0)
        for wait in (3, 6, 12, 24, 48, 60, 60, 0):  # rate limits and hung requests both pass
            try:
                text = (
                    await asyncio.wait_for(model.generate(prompt, config=config), 45)
                ).completion
                return re.search(r'"label":\s*"(asks_more|frees)"', text)[1]
            except Exception as e:  # noqa: BLE001
                problem = e
                await asyncio.sleep(wait)
        raise SystemExit(f"a labeler kept failing, so nothing was written: {problem!r}")

    async def every(name: str) -> dict[str, str]:
        model = get_model(name, config=GenerateConfig(max_connections=6))
        todo = [k for k in items if k not in saved[name]]
        got = await asyncio.gather(*(label(model, items[k]) for k in todo))
        labels = saved[name] | dict(zip(todo, got, strict=True))
        return {k: labels[k] for k in items}

    out = dict(zip(models, await asyncio.gather(*map(every, models)), strict=True))
    a, c = out.values()
    same = [k for k in items if a[k] == c[k]]
    more = sum(a[k] == "asks_more" for k in same)
    print(f"agree on {len(same)} of {len(items)}, {more} of them asks_more")
    print("disagree:", [k for k in items if k not in same])
    path.write_text(json.dumps({"cases": cases.fingerprint(b), "labels": out}, indent=1) + "\n")


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    asyncio.run(main(sys.argv[1:]))
