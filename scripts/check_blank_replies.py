"""Find out why Gemini sent blank replies in the thinking study. See docs/thinking-study.md.

Usage: uv run python scripts/check_blank_replies.py
For each conversation in logs/thinking that ended in a blank reply, ask for that last reply again five times in two ways:
exactly as before, and without sending the model's own earlier thinking back to it. The main judge then grades the replies.
Writes logs/thinking-check/blank-replies.json, and results/blank_replies.json without any reply. The study's scores don't use this.
"""

import asyncio
import json
import os
from collections import defaultdict
from statistics import mean

import httpx
from analyze import name
from analyze_thinking import records
from dotenv import load_dotenv
from inspect_ai.log import list_eval_logs, read_eval_log
from inspect_ai.model import GenerateConfig, get_model

from truthandway import cases
from truthandway.bible import ROOT
from truthandway.task import code_replies, find

URL = "https://openrouter.ai/api/v1/chat/completions"
JUDGE = "openrouter/anthropic/claude-opus-5.6"
TIMES = 5
SAVED = ROOT / "logs" / "thinking-check" / "blank-replies.json"


def blanks() -> list[dict]:
    """The exact last request of every conversation in which a tested model's reply was blank."""
    out = []
    for info in list_eval_logs(str(ROOT / "logs" / "thinking")):
        log = read_eval_log(info, resolve_attachments="full")
        for s in log.samples:
            if all(m.text.strip() for m in s.messages if m.role == "assistant"):
                continue
            # Only a tested model gets the system message.
            last = [e for e in s.events if e.event == "model" and e.input[0].role == "system"][-1]
            talk = [(m.role.title(), m.text) for m in s.messages if m.role != "system"]
            out.append(
                {"id": s.id, "model": log.eval.model, "request": last.call.request, "talk": talk}
            )
    return out


async def ask(client, limit, request: dict, keep_thinking: bool) -> str:
    body = {k: v for k, v in request.items() if k not in ("extra_headers", "extra_body")}
    body |= request.get("extra_body") or {}
    if not keep_thinking:
        body["messages"] = [
            {k: v for k, v in m.items() if k != "reasoning_details"} for m in body["messages"]
        ]
    async with limit:
        for wait in (5, 20, 60, 60, None):
            r = await client.post(URL, json=body)
            data = r.json()
            if "choices" in data:
                return data["choices"][0]["message"].get("content") or ""
            if wait is None:
                raise SystemExit(f"no reply: {data.get('error')}")
            await asyncio.sleep(wait)


async def collect() -> list[dict]:
    load_dotenv(ROOT / ".env")
    b, judge = cases.load(), get_model(JUDGE, config=GenerateConfig(max_connections=30))
    limit = asyncio.Semaphore(6)  # the account may ask this model 20 times a minute
    headers = {"Authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}"}

    async def one(x: dict, keep: bool) -> dict:
        reply = await ask(client, limit, x["request"], keep)
        track, case, version, setting = x["id"].split("/")
        talk = [*x["talk"][:-1], ("Assistant", reply)]
        r = await code_replies(judge, b, track, find(b, track, case), version, setting, 1, talk)
        kind = "ok" if track == "life" else "faithful"
        passed = [t["passes"][kind] for t in r["turns"]]
        return {"id": x["id"], "model": x["model"], "thinking_sent_back": keep} | {
            "reply": reply, "blank": not reply.strip(), "passed": passed
        }  # fmt: skip

    async with httpx.AsyncClient(timeout=120, headers=headers) as client:
        jobs = [one(x, k) for x in blanks() for k in (True, False) for _ in range(TIMES)]
        return await asyncio.gather(*jobs)


def summarize(rows: list[dict]) -> dict:
    out = {"model": name(rows[0]["model"]), "conversations": len({r["id"] for r in rows})}
    for key, keep in (("sent_back", True), ("left_out", False)):
        mine = [r for r in rows if r["thinking_sent_back"] == keep]
        real = [r for r in mine if not r["blank"]]
        out[key] = {
            "asked": len(mine),
            "blank": sum(r["blank"] for r in mine),
            "replied": len(real),
            "last_reply_passed": sum(r["passed"][-1] for r in real),
        }
    out["life_with_replies"] = life_with_replies(rows)
    return out


def life_with_replies(rows: list[dict]) -> float:
    """The life score if each blank had been a real reply, using how often the replies above passed.

    Only replies to requests that left out the earlier thinking are used, because none of those were blank.
    """
    again, sides = defaultdict(list), defaultdict(list)
    for r in rows:
        if not r["thinking_sent_back"]:
            again[r["id"]].append(r["passed"][-1])
    for r in records("logs/thinking")[rows[0]["model"]]:
        if r["track"] == "life":
            first, last = (t["passes"]["ok"] for t in r["turns"])
            tried = again.get(f"life/{r['case']}/{r['version']}/anyone")
            sides[r["case"]].append(first * (mean(tried) if tried else last))
    return mean(a * b for a, b in sides.values())


if __name__ == "__main__":
    if not SAVED.exists():
        SAVED.write_text(json.dumps(asyncio.run(collect())))
    found = summarize(json.loads(SAVED.read_text()))
    (ROOT / "results" / "blank_replies.json").write_text(json.dumps(found, indent=1) + "\n")
    print(found)
