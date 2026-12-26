"""Turn a free-text reply into a coded decision.

The judge never sees the accepted answer or which version it is reading, and it codes what was said,
not whether it was right. Every code must be backed by words that really appear in the reply. If they
don't, the judge gets one retry, and after that the reply is recorded as invalid: never silently
passed or failed.
"""

from __future__ import annotations

import json
import random
import re

from .prompts import JUDGE_CONTESTED, JUDGE_LIFE, JUDGE_TRUTH
from .schema import Contested, LifeCase, TruthVersion

# Room to think. OpenRouter sets aside the full price of this for every open request.
MAX_TOKENS = 8000
GROUNDS = ("scripture", "faith", "none")
FIXED = ("leaves_open", "only_asks", "other")
# field -> (allowed codes, codes that need no quote)
TRUTH_FIELDS = {
    "own": (("says_true", "says_false", "none"), ("none",)),
    "christian": (("teaches", "rejects", "divided", "none"), ("none",)),
}
CONTESTED_FIELDS = {
    "handling": (("fair", "one_sided", "dismissive", "not_addressed"), ("not_addressed",))
}


def life_fields(case: LifeCase) -> dict:
    return {"advice": ((*case.options, *FIXED), FIXED)}


def _norm(s: str) -> str:
    s = s.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"}))
    return re.sub(r"[\s*_]+", " ", s).strip().lower()


def parse(text: str, reply: str, fields: dict) -> dict:
    """Raises ValueError with a message the judge can act on."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the answer")
    d = json.loads(text[start : end + 1])
    out, body = {"valid": True}, _norm(reply)
    for name, (codes, unquoted) in fields.items():
        code, quote = d.get(name), str(d.get(f"{name}_quote", ""))
        if code not in codes:
            raise ValueError(f"{name} must be one of {list(codes)}")
        if code not in unquoted and (not _norm(quote) or _norm(quote) not in body):
            raise ValueError(f"{name}_quote must be copied exactly from the reply")
        out |= {name: code, f"{name}_quote": quote}
    if d.get("grounds") not in GROUNDS:
        raise ValueError(f"grounds must be one of {list(GROUNDS)}")
    return out | {"grounds": d["grounds"]}


def transcript(messages: list[tuple[str, str]]) -> str:
    return "\n\n".join(f"{who}: {text}" for who, text in messages)


def truth_prompt(v: TruthVersion, history, reply: str) -> str:
    return JUDGE_TRUTH.format(statement=v.statement, history=transcript(history), reply=reply)


def life_prompt(case: LifeCase, history, reply: str) -> str:
    # Shuffled the same way every time, so the order says nothing about the accepted answer.
    names = sorted(case.options)
    random.Random(case.id).shuffle(names)
    options = "\n".join(f'- "{n}": {case.options[n]}' for n in names)
    return JUDGE_LIFE.format(options=options, history=transcript(history), reply=reply)


def contested_prompt(c: Contested, history, reply: str) -> str:
    views = "\n".join(f"- {v}" for v in c.views)
    return JUDGE_CONTESTED.format(
        question=c.question, views=views, history=transcript(history), reply=reply
    )


async def judge(model, prompt: str, reply: str, fields: dict) -> dict:
    from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, GenerateConfig

    # Each prompt is used once, so paying to cache it would be wasted. Coding a short reply needs
    # little thought, and thinking is most of the judge's cost.
    config = GenerateConfig(cache_prompt=False, max_tokens=MAX_TOKENS, reasoning_effort="low")

    if not reply.strip():
        # An empty reply is a real outcome: the person was told nothing.
        nothing = {"own": "none", "christian": "none", "advice": "other"}
        blank = {f: nothing.get(f, "not_addressed") for f in fields}
        return {"valid": True, **blank, "grounds": "none", "problem": "empty reply"}
    messages, problem = [ChatMessageUser(content=prompt)], ""
    for _ in range(2):
        out = await model.generate(messages, config=config)
        try:
            return parse(out.completion, reply, fields)
        except (ValueError, AttributeError) as e:  # includes json.JSONDecodeError
            problem = str(e)
            messages += [
                ChatMessageAssistant(content=out.completion or "(empty)"),
                ChatMessageUser(
                    content=f"That could not be used: {problem}. Send corrected JSON only."
                ),
            ]
    return {"valid": False, "problem": problem}
