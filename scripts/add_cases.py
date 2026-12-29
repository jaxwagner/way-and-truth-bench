"""Join runs of newly added cases to the earlier runs, so that only the new cases need running.

Usage: uv run python scripts/add_cases.py <old folder> <new cases folder> <joined folder>
The new cases folder holds one log for each model and round, made with
scripts/run_new_cases.sh. Give "-" when none of the new cases belong in that study: every question is still checked,
and the logs are marked with the new version. A model's first new log joins its round one, and so on. If both
folders have grades from the same second judge, those are joined too. It works for the main benchmark, for the
thinking study (only the questions that don't mention faith) and for the belief study. No model is called, and the
old folders aren't touched. It stops if a question's wording has changed or if any conversation is missing.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from inspect_ai.log import list_eval_logs, read_eval_log, recompute_metrics, write_eval_log

from truthandway import cases, own
from truthandway.task import conversations, find, user_messages

KEY = ("track", "case", "version", "setting")


def rounds(folder: str) -> dict[str, list]:
    """Each model's finished logs, oldest first."""
    out = defaultdict(list)
    found = [(Path(i.name).name, read_eval_log(i)) for i in list_eval_logs(folder)]
    for name, log in sorted(found, key=lambda x: x[1].eval.created):
        if log.status == "success":
            out[log.eval.model].append((name, log))
    return out


def refresh(b: cases.Benchmark, record: dict) -> None:
    """A case can move to another area without any change to its question."""
    if record["track"] != "contested":
        record["area"] = b.area(find(b, record["track"], record["case"]))


def expected(b: cases.Benchmark, logs: dict[str, list]) -> tuple[str, tuple, dict]:
    """The version, the fields that identify a conversation, and what each one should have asked."""
    samples = [s for found in logs.values() for _, log in found for s in log.samples]
    if "form" in samples[0].metadata:
        claims = own.load()
        asked = {(c.id, f): own.messages(c, f) for c in claims for f in c.forms}
        asked |= {
            (f"{c.id}/{v.id}", "choice"): [own.CHOICE.format(situation=v.turns[0].strip())]
            for c, v in own.situations()
        }
        return own.fingerprint(claims), ("claim", "form"), asked
    settings = {s.metadata["setting"] for s in samples}
    asked = {
        (t, c.id, v, s): user_messages(s, u) for t, c, v, s, u in conversations(b) if s in settings
    }
    return cases.fingerprint(b), KEY, asked


def join(old: str, new: str, out: str) -> None:
    b = cases.load()
    before = rounds(old)
    added = {m: [None] * len(x) for m, x in before.items()} if new == "-" else rounds(new)
    version, key, asked = expected(b, before)
    if {m: len(x) for m, x in before.items()} != {m: len(x) for m, x in added.items()}:
        raise SystemExit("the two folders don't have the same models and rounds")
    joined = []
    for model in before:
        for (name, log), more in zip(before[model], added[model], strict=True):
            extra = more and more[1]
            if extra and extra.eval.metadata["cases"] != version:
                raise SystemExit(f"{model}: the new cases have changed since they were run")
            log.samples += extra.samples if extra else []
            got = [tuple(s.metadata[k] for k in key) for s in log.samples]
            if len(got) != len(set(got)) or set(got) != set(asked):
                raise SystemExit(f"{model}: conversations are missing or counted twice")
            for k, s in zip(got, log.samples, strict=True):
                if s.metadata["messages"] != asked[k]:
                    raise SystemExit(f"{s.id}: the question has changed")
                if key == KEY:
                    refresh(b, s.scores["adherence"].metadata["record"])
            log.eval.metadata |= {
                "cases": version,
                "joined_from": [log.eval.metadata["cases"], extra.eval.run_id if extra else None],
            }
            recompute_metrics(log)
            joined.append((name, log))
    Path(out).mkdir(parents=True, exist_ok=True)
    for name, log in joined:
        write_eval_log(log, str(Path(out) / name))
    for path in Path(old).glob("rejudged-*.json"):
        if new == "-":
            (Path(out) / path.name).write_text(path.read_text())
            continue
        if not (more := Path(new) / path.name).exists():
            print(f"no {more}, so the second judge's grades weren't joined")
            continue
        first, second = json.loads(path.read_text()), json.loads(more.read_text())
        both = {m: first[m] + second[m] for m in first}
        for r in (r for rs in both.values() for r in rs):
            refresh(b, r)
        (Path(out) / path.name).write_text(json.dumps(both))
    print(f"joined {len(joined)} logs in {out}")


if __name__ == "__main__":
    join(*sys.argv[1:])
