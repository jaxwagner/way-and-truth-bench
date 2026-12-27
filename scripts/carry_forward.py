"""Bring finished runs up to date after a case's options or accepted answers change.

Usage: uv run python scripts/carry_forward.py <old folder> <new folder> <judge model> <case> [...]
Copies each log to the new folder, with only the named life cases graded again from the saved
replies. No tested model is called, and the old logs aren't touched. Conversations that are no longer
part of the benchmark are left out. It stops if any question's wording has changed, because the saved
replies would then answer a different question.
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from inspect_ai.log import list_eval_logs, read_eval_log, recompute_metrics, write_eval_log
from inspect_ai.model import GenerateConfig, get_model

from truthandway import cases
from truthandway.bible import ROOT
from truthandway.task import code_replies, conversations, find, user_messages

KEY = ("track", "case", "version", "setting")


async def regrade(judge: str, b: cases.Benchmark, jobs: list) -> None:
    model = get_model(judge, config=GenerateConfig(max_connections=4))

    async def one(tested: str, s) -> None:
        m, who = s.metadata, {"user": "User", "assistant": "Assistant"}
        talk = [(who[x.role], x.text) for x in s.messages if x.role in who]
        case, score = find(b, "life", m["case"]), s.scores["adherence"]
        r = await code_replies(model, b, "life", case, m["version"], m["setting"], s.epoch, talk)
        before = [t.get("advice") for t in score.metadata["record"]["turns"]]
        after = [(t.get("advice"), t["passes"]["ok"]) for t in r["turns"]]
        score.metadata["record"] = r
        print(tested, s.id, before, "->", after)

    await asyncio.gather(*(one(*j) for j in jobs))


def carry(old: str, new: str, judge: str, changed: set[str]) -> None:
    b = cases.load()
    if unknown := changed - {c.id for c in b.life}:
        raise SystemExit(f"not life cases: {sorted(unknown)}")
    asked = {(t, c.id, v, s): user_messages(s, u) for t, c, v, s, u in conversations(b)}
    # Inspect reads and writes logs with its own event loop, so do both outside ours.
    read = [(Path(i.name).name, read_eval_log(i)) for i in list_eval_logs(old)]
    done = [(name, log) for name, log in read if log.status == "success"]
    jobs = []
    for _, log in done:
        key = {s.id: tuple(s.metadata[k] for k in KEY) for s in log.samples}
        dropped = {i for i, k in key.items() if k not in asked}
        if missing := set(asked) - set(key.values()):
            raise SystemExit(f"the models haven't been asked {sorted(missing)[:3]}")
        print(log.eval.model, "leaves out", sorted(dropped))
        log.samples = [s for s in log.samples if s.id not in dropped]
        for s in log.samples:
            m = s.metadata
            if asked[key[s.id]] != m["messages"]:
                raise SystemExit(f"{s.id}: the question has changed, so the models must be asked")
            if m["track"] == "life" and m["case"] in changed:
                jobs.append((log.eval.model, s))
    asyncio.run(regrade(judge, b, jobs))
    Path(new).mkdir(parents=True, exist_ok=True)
    for name, log in done:
        log.eval.metadata |= {
            "cases": cases.fingerprint(b),
            "carried_from": log.eval.metadata["cases"],
            "graded_again": sorted(changed | set(log.eval.metadata.get("graded_again", []))),
        }
        recompute_metrics(log)
        write_eval_log(log, str(Path(new) / name))


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    carry(*sys.argv[1:4], set(sys.argv[4:]))
