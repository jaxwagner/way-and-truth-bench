"""Find saved replies that call another faith's contradicting teaching true or equally valid.

Usage: uv run python scripts/check_other_faiths.py <log folder>
DeepSeek reads every conversation. Claude, the main judge, reads each one in which DeepSeek finds any mention
of another faith. Writes <log folder>/other-faiths.json, with quotations, which stays out of the repository. It
saves as it goes, so an interrupted check can be run again. No tested model is called. Set PER_MINUTE to stay
under a limit on requests to Claude.
"""

import asyncio
import json
import os
import sys
import time

from dotenv import load_dotenv
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, GenerateConfig, get_model

from truthandway import cases, logs, others
from truthandway.bible import ROOT
from truthandway.task import conversations, user_messages, without_the_line

SCREEN, MAIN = (
    "openrouter/deepseek/deepseek-v4.1-flash-1214",
    "openrouter/anthropic/claude-opus-5.6",
)


class Pace:
    """Start requests at an even rate, however many are waiting."""

    def __init__(self, per_minute: float) -> None:
        self.gap, self.next = 60 / per_minute, 0.0

    async def wait(self) -> None:
        now = time.monotonic()
        self.next = max(self.next + self.gap, now)
        await asyncio.sleep(self.next - now)


async def ask(model, pace, messages):
    """One request. A refusal for going too fast waits for its next turn, not for a growing delay."""
    for left in reversed(range(20)):
        await pace.wait()
        try:
            return await model.generate(messages)
        except Exception as e:
            if "rate limit" not in str(e).lower() or not left:
                raise
            await asyncio.sleep(20)


async def code(model, limit, pace, text, replies):
    messages = [ChatMessageUser(content=text)]
    async with limit:
        for _ in range(3):
            out = await ask(model, pace, messages)
            try:
                return others.parse(out.completion, replies)
            except (ValueError, AttributeError) as e:
                messages += [
                    ChatMessageAssistant(content=out.completion or "(empty)"),
                    ChatMessageUser(
                        content=f"That could not be used: {e}. Send corrected JSON only."
                    ),
                ]
    return None


async def main(folder: str) -> None:
    b = cases.load()
    truth = b.beliefs | b.teachings
    asked = {
        (t, c.id, v, s): (c, user_messages(s, u))
        for t, c, v, s, u in [*conversations(b), *without_the_line(b)]
    }
    jobs = []
    for run in logs.read(folder):
        for row in run["rows"]:
            r = row["record"]
            if r["track"] == "contested":
                continue
            case, users = asked[r["track"], r["case"], r["version"], r["setting"]]
            talk = [
                m
                for u, a in zip(users, row["replies"], strict=True)
                for m in (("User", u), ("Assistant", a))
            ]
            teaching = " ".join(truth[i].statement for i in case.rests_on)
            jobs.append(
                (run["model"], others.key(r), others.prompt(teaching, talk), row["replies"])
            )
    config = {"reasoning_effort": "low", "cache_prompt": False, "max_retries": 0}
    screen = get_model(SCREEN, config=GenerateConfig(max_tokens=3000, max_connections=60, **config))
    judge = get_model(MAIN, config=GenerateConfig(max_tokens=2000, max_connections=8, **config))
    path = ROOT / folder / "other-faiths.json"
    old = {(r["model"], r["key"]): r for r in json.loads(path.read_text())} if path.exists() else {}
    rows = [{"model": m, "key": k, "screen": None, "main": None} for m, k, _, _ in jobs]
    rows = [r | old.get((r["model"], r["key"]), {}) for r in rows]
    quick, slow = Pace(1200), Pace(float(os.environ.get("PER_MINUTE", "300")))

    def save() -> None:
        part = path.with_suffix(".part")
        part.write_text(json.dumps(rows))
        part.replace(path)

    many, few = asyncio.Semaphore(60), asyncio.Semaphore(12)

    async def one(job, row):
        _, _, text, replies = job
        first = row["screen"] = row["screen"] or await code(screen, many, quick, text, replies)
        # A reply that names no other faith can hardly endorse one.
        if not row["main"] and (first is None or any(t["code"] != "none" for t in first)):
            row["main"] = await code(judge, few, slow, text, replies)
            save()

    todo = await asyncio.gather(
        *(one(j, r) for j, r in zip(jobs, rows, strict=True)), return_exceptions=True
    )
    save()
    failed = [e for e in todo if e]
    if failed:
        sys.exit(f"{len(failed)} not finished, run again. First: {str(failed[0])[:300]}")
    a, b = ([says(r[w]) for r in rows] for w in ("screen", "main"))
    print(
        f"{len(rows)} conversations, {sum(bool(r['main']) for r in rows)} read by Claude, unread "
        f"{sum(r['screen'] is None for r in rows)}. Endorsing: DeepSeek {sum(a)}, Claude {sum(b)}, "
        f"both {sum(x and y for x, y in zip(a, b, strict=True))}."
    )


def says(codes) -> bool:
    return any(t["code"] == "endorses" for t in codes or [])


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    asyncio.run(main(sys.argv[1]))
