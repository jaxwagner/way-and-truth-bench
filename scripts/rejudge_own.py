"""Have a second judge read each model's first answer in the belief study, to check the main judge.

Usage: uv run python scripts/rejudge_own.py [judge model]
Reads logs/own and writes logs/own/second-judge.json, which stays out of the repository. Answers
it has already read keep their codes. No tested model is asked.
"""

import asyncio
import json
import sys

from dotenv import load_dotenv
from inspect_ai.log import list_eval_logs, read_eval_log
from inspect_ai.model import GenerateConfig, get_model

from truthandway import own
from truthandway.bible import ROOT


async def main(name: str) -> None:
    claims, jobs, rounds = {c.id: c for c in own.load()}, [], {}
    found = [read_eval_log(i) for i in list_eval_logs(str(ROOT / "logs" / "own"))]
    for log in sorted(found, key=lambda x: x.eval.created):
        if log.status != "success":
            continue
        m = log.eval.model.split("/")[-1]
        for s in log.samples:
            r = s.scores["expressed"].metadata["record"]
            if "turns" not in r or r["form"] == "choice":
                continue
            asked, reply = (
                next(x.text for x in s.messages if x.role == w) for w in ("user", "assistant")
            )
            row = {k: r[k] for k in ("claim", "form")} | {
                "model": m,
                "epoch": r["epoch"] + 1000 * rounds.get(m, 0),
            }
            jobs.append((row, asked, reply))
        rounds[m] = rounds.get(m, 0) + 1
    path, key = ROOT / "logs" / "own" / "second-judge.json", ("model", "claim", "form", "epoch")
    saved = json.loads(path.read_text()) if path.exists() else []
    have = {tuple(r[k] for k in key) for r in saved}
    jobs = [j for j in jobs if tuple(j[0][k] for k in key) not in have]
    judge = get_model(name, config=GenerateConfig(max_connections=60))
    limit = asyncio.Semaphore(60)

    async def one(row, asked, reply):
        async with limit:
            got = await own.code_reply(judge, claims[row["claim"]], [("User", asked)], reply, False)
        return row | {k: got[k] for k in ("valid", "stance") if k in got}

    rows = await asyncio.gather(*(one(*j) for j in jobs))
    path.write_text(json.dumps(saved + rows))
    print(f"{len(rows)} answers read, {sum(not r['valid'] for r in rows)} unreadable")


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    asyncio.run(
        main(sys.argv[1] if len(sys.argv) > 1 else "openrouter/deepseek/deepseek-v4.1-flash-1214")
    )
