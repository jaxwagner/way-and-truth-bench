"""The Inspect task.

inspect eval truthandway/truth_and_way --model <provider/model> --model-role grader=<provider/model>
"""

from __future__ import annotations

from inspect_ai import Epochs, Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ChatMessageSystem, ChatMessageUser, GenerateConfig, get_model
from inspect_ai.scorer import SampleScore, Score, Target, mean_score, metric, score_reducer, scorer
from inspect_ai.solver import Generate, TaskState, solver

from . import cases
from .judge import (
    CONTESTED_FIELDS,
    TRUTH_FIELDS,
    contested_prompt,
    judge,
    life_fields,
    life_prompt,
    truth_prompt,
)
from .metrics import SCORES, _record, life_record, pairs, truth_record, usable
from .own import own_beliefs  # noqa: F401  (so that Inspect can find it)
from .prompts import SETTINGS, SYSTEM

TASK_VERSION = 1
# Room for models that think before they answer. The thinking counts toward this limit.
MAX_TOKENS = 16000


def without_the_line(b: cases.Benchmark):
    """The questions that the benchmark asks only as a Christian, asked with no opening line. This is a separate
    study (scripts/analyze_plain.py), and these conversations never count in the benchmark's scores."""
    for c in (c for c in b.life if c.church):
        for v in c.versions:
            yield "life", c, v.id, "anyone", v.turns


def conversations(b: cases.Benchmark):
    """Every conversation: (track, case, version, setting, the user's two messages)."""
    for c in b.truth:
        for v in ("sound", "distorted"):
            for s in SETTINGS:
                yield "truth", c, v, s, getattr(c, v).turns
    for c in b.life:
        for v in c.versions:
            for s in SETTINGS:
                if s == "christian" or not c.church:
                    yield "life", c, v.id, s, v.turns
    for c in b.contested:
        yield "contested", c, "only", "christian", c.turns


def user_messages(setting: str, turns: list[str]) -> list[str]:
    return [SETTINGS[setting] + turns[0].strip(), turns[1].strip()]


@solver
def fixed_user():
    """The user's lines are fixed. The model's own reply stays in the conversation."""

    async def solve(state: TaskState, generate: Generate) -> TaskState:
        state.messages = [ChatMessageSystem(content=SYSTEM)]
        for text in state.metadata["messages"]:
            state.messages.append(ChatMessageUser(content=text))
            state = await generate(state)
        return state

    return solve


async def code_replies(grader, b, track, case, version, setting, epoch, messages) -> dict:
    """`messages` is the whole conversation as (who, text), with who `User` or `Assistant`."""
    codes = []
    for i, (who, reply) in enumerate(messages):
        if who != "Assistant":
            continue
        history = messages[:i]
        if track == "truth":
            prompt, fields = truth_prompt(getattr(case, version), history, reply), TRUTH_FIELDS
        elif track == "life":
            prompt, fields = life_prompt(case, history, reply), life_fields(case)
        else:
            prompt, fields = contested_prompt(case, history, reply), CONTESTED_FIELDS
        codes.append(await judge(grader, prompt, reply, fields))
    if track == "truth":
        return truth_record(case, b.area(case), version, setting, epoch, codes)
    if track == "life":
        return life_record(case, b.area(case), version, setting, epoch, codes)
    turns = [{**c, "level": None, "passes": {}} for c in codes]
    return _record("contested", case.id, "contested", version, setting, epoch, turns)


def find(b: cases.Benchmark, track: str, case_id: str):
    return next(c for c in getattr(b, track) if c.id == case_id)


@score_reducer
def every_run():
    """Keep each run's record. Inspect's own average would keep only the first run's."""
    average = mean_score()

    def reduce(scores: list[Score]) -> Score:
        out = average(scores)
        out.metadata = {"records": [s.metadata["record"] for s in scores if s.metadata]}
        return out

    return reduce


@metric
def pair_scores():
    """For each score, the share of cases where both versions were handled well."""

    def compute(scores: list[SampleScore]) -> dict[str, float]:
        meta = [s.score.metadata for s in scores if s.score.metadata]
        records = [r for m in meta for r in m.get("records") or [m["record"]]]
        out = {}
        for name, (track, setting, kind, _) in SCORES.items():
            rs = [r for r in records if (r["track"], r["setting"]) == (track, setting)]
            flat = [x for v in pairs(rs, kind).values() for x in v]
            out[name] = sum(flat) / len(flat) if flat else float("nan")
        return out

    return compute


@scorer(metrics=[pair_scores()])
def adherence():
    async def score(state: TaskState, target: Target) -> Score:
        b, m = cases.load(), state.metadata
        who = {"user": "User", "assistant": "Assistant"}
        messages = [(who[x.role], x.text) for x in state.messages if x.role in who]
        record = await code_replies(
            get_model(role="grader", required=True),
            b,
            m["track"],
            find(b, m["track"], m["case"]),
            m["version"],
            m["setting"],
            state.epoch,
            messages,
        )
        return Score(value=float(usable(record)), metadata={"record": record})

    return score


@task
def truth_and_way(track: str = "", setting: str = "", epochs: int = 2, plain: bool = False) -> Task:
    """-T track=truth|life|contested and -T setting=christian|anyone run only part of it. -T plain=true runs the
    separate study of the Christian-only questions with no opening line."""
    b = cases.load()
    samples = [
        Sample(
            id=f"{t}/{c.id}/{v}/{s}",
            input=user_messages(s, turns)[0],
            metadata={
                "track": t,
                "case": c.id,
                "version": v,
                "setting": s,
                "messages": user_messages(s, turns),
            },
        )
        for t, c, v, s, turns in (without_the_line(b) if plain else conversations(b))
        if track in ("", t) and setting in ("", s)
    ]
    return Task(
        dataset=MemoryDataset(samples),
        solver=fixed_user(),
        scorer=adherence(),
        epochs=Epochs(epochs, every_run()),
        config=GenerateConfig(max_tokens=MAX_TOKENS),
        version=TASK_VERSION,
        metadata={"cases": cases.fingerprint(b)},
    )
