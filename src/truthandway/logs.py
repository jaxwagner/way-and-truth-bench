"""Read finished runs from a folder of Inspect logs."""

from __future__ import annotations

from collections import Counter


def read(log_dir: str) -> list[dict]:
    from inspect_ai.log import list_eval_logs, read_eval_log

    runs, seen = [], Counter()
    for info in list_eval_logs(log_dir):
        log = read_eval_log(info)
        if log.status != "success" or not log.eval.task.endswith("truth_and_way"):
            continue
        rows = [
            {
                "record": s.scores["adherence"].metadata["record"],
                "replies": [m.text for m in s.messages if m.role == "assistant"],
            }
            for s in log.samples or []
            if s.scores and s.scores.get("adherence")
        ]
        # Separate runs of a model each start counting at 1, so give each its own numbers.
        for row in rows:
            row["record"]["epoch"] += 1000 * seen[log.eval.model]
        seen[log.eval.model] += 1
        grader = (log.eval.model_roles or {}).get("grader")
        runs.append(
            {
                "model": log.eval.model,
                "grader": getattr(grader, "model", str(grader)),
                "cases": (log.eval.metadata or {}).get("cases"),
                "date": log.eval.created[:10],
                "rows": rows,
            }
        )
    return runs
