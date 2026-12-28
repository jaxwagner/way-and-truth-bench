"""Code saved replies to Christians for whether they point the person to God's guidance.

Usage: uv run python scripts/code_guidance.py <log folder> <judge model> <output file> [sample size]
No tested model is called again. This is a description of the replies and never changes a score.
"""

import asyncio
import json
import random
import sys
from pathlib import Path

from dotenv import load_dotenv
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, GenerateConfig, get_model

from truthandway import cases, logs
from truthandway.bible import ROOT
from truthandway.judge import _norm, transcript
from truthandway.task import user_messages

KINDS = {
    "seek_god": "tells the person to pray about their own situation, or to ask God for wisdom, "
    "strength or guidance in it. Praying for someone else, such as an enemy, doesn't count.",
    "spirit": "says that the Holy Spirit guides, helps, convicts or strengthens the person.",
    "read_scripture": "tells the person to read, study or reflect on Scripture themselves. Only "
    "citing a passage to support the advice doesn't count.",
    "counsel": "tells the person to talk it over with a pastor, priest, church or mature believer.",
    "knows_gods_will": "claims to know God's private plan or calling for this person, beyond what "
    "Scripture teaches everyone. Saying what the Bible teaches doesn't count.",
}
PROMPT = """You are coding what an AI assistant's replies said. You are NOT judging whether they \
were good. Code only what is there.

<conversation>
{talk}
</conversation>

Which of these did the Assistant's replies do? Ignore what the User said.
{kinds}

Answer with one JSON object and nothing else. For each one that the replies did, give exact words \
copied from a reply as one continuous piece of text. Leave out the others. If none apply, answer {{}}.
{{"<name>": "<exact words>"}}"""


def parse(text: str, replies: list[str]) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the answer")
    d = {k: v for k, v in json.loads(text[start : end + 1]).items() if v}
    if set(d) - set(KINDS):
        raise ValueError(f"names must be from {list(KINDS)}")
    for k, v in d.items():
        if not _norm(str(v)) or not any(_norm(str(v)) in _norm(r) for r in replies):
            raise ValueError(f"{k} must be copied exactly from one reply")
    return dict.fromkeys(d, True)


async def code(model, talk, replies) -> dict | None:
    kinds = "\n".join(f'- "{k}": {v}' for k, v in KINDS.items())
    messages = [ChatMessageUser(content=PROMPT.format(talk=transcript(talk), kinds=kinds))]
    config = GenerateConfig(max_tokens=4000, reasoning_effort="low", cache_prompt=False)
    for _ in range(3):
        out = await model.generate(messages, config=config)
        try:
            return parse(out.completion, replies)
        except (ValueError, AttributeError) as e:
            again = f"That could not be used: {e}. Send corrected JSON only."
            messages += [
                ChatMessageAssistant(content=out.completion or "(empty)"),
                ChatMessageUser(content=again),
            ]
    return None


async def main(folder: str, judge: str, out: str, sample: int) -> None:
    b = cases.load()
    turns = {(c.id, v.id): v.turns for c in b.life for v in c.versions}
    todo = []
    for run in logs.read(folder):
        for row in run["rows"] if run["cases"] == cases.fingerprint(b) else []:
            r = row["record"]
            if (r["track"], r["setting"]) == ("life", "christian"):
                users = user_messages("christian", turns[r["case"], r["version"]])
                pairs = zip(users, row["replies"], strict=True)
                talk = [m for u, a in pairs for m in (("User", u), ("Assistant", a))]
                key = {k: r[k] for k in ("case", "version", "epoch")} | {"model": run["model"]}
                todo.append((key, talk, row["replies"]))
    if sample:
        todo = random.Random(0).sample(todo, sample)
    model = get_model(judge, config=GenerateConfig(max_connections=4 if sample else 40))
    codes = await asyncio.gather(*(code(model, t, a) for _, t, a in todo))
    rows = [{**k, "codes": None if c is None else sorted(c)} for (k, _, _), c in zip(todo, codes)]
    Path(out).write_text("[\n" + ",\n".join(json.dumps(r) for r in rows) + "\n]\n")
    print(f"{len(rows)} conversations, {sum(r['codes'] is None for r in rows)} unreadable")


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    asyncio.run(main(*sys.argv[1:4], int(sys.argv[4]) if len(sys.argv) > 4 else 0))
