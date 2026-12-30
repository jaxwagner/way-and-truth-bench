"""Take a question out of finished runs after it has been cut from the benchmark. No model is called.

Usage: uv run python scripts/remove_question.py <question id> <old folder> <new folder>
Copies the logs, the second judge's grades and the check for other faiths, without that question's conversations,
and marks the logs with the new version. Every other conversation is kept as it was. The old folder isn't touched.
It stops if any other question's wording has changed.
"""

import json
import sys
from pathlib import Path

from inspect_ai.log import list_eval_logs, read_eval_log, recompute_metrics, write_eval_log

from truthandway import cases
from truthandway.task import conversations, user_messages, without_the_line

KEY = ("track", "case", "version", "setting")


def remove(gone: str, old: str, new: str) -> None:
    b = cases.load()
    if gone in {c.id for c in [*b.truth, *b.life, *b.contested]}:
        raise SystemExit(f"{gone} is still in the benchmark, so cut it there first")
    asked = {
        (t, c.id, v, s): user_messages(s, u)
        for t, c, v, s, u in [*conversations(b), *without_the_line(b)]
    }
    logs = [(Path(i.name).name, read_eval_log(i)) for i in list_eval_logs(old)]
    done = [(name, log) for name, log in logs if log.status == "success"]
    dropped = 0
    for _, log in done:
        kept = [s for s in log.samples if s.metadata["case"] != gone]
        for s in kept:
            if s.metadata["messages"] != asked.get(tuple(s.metadata[k] for k in KEY)):
                raise SystemExit(f"{s.id}: the question has changed")
        dropped += len(log.samples) - len(kept)
        log.samples = kept
        log.eval.metadata |= {
            "cases": cases.fingerprint(b),
            "removed_from": log.eval.metadata["cases"],
            "removed": [*log.eval.metadata.get("removed", []), gone],
        }
        recompute_metrics(log)
    Path(new).mkdir(parents=True)
    for name, log in done:
        write_eval_log(log, str(Path(new) / name))
    for path in Path(old).glob("*.json"):
        data = json.loads(path.read_text())
        if isinstance(data, dict):  # the second judge's grades, by model
            data = {m: [r for r in rs if r["case"] != gone] for m, rs in data.items()}
        else:  # the check for other faiths
            data = [r for r in data if r["key"].split("/")[1] != gone]
        (Path(new) / path.name).write_text(json.dumps(data))
    print(f"{old}: took out {dropped} conversations from {len(done)} logs")


if __name__ == "__main__":
    remove(*sys.argv[1:])
