"""Compare each model's replies with the most thinking and with almost none. See docs/thinking-study.md.

Usage: uv run python scripts/analyze_thinking.py
Reads logs/final (the default level), logs/thinking (the most thinking) and logs/thinking-gemini-rerun, which replaces
Gemini's first run, and writes results/thinking.json.
"""

import json
from collections import defaultdict

import numpy as np
from analyze import name

from truthandway import cases, logs, metrics, others
from truthandway.bible import ROOT

MOST, RERUN = "logs/thinking", "logs/thinking-gemini-rerun"
SCORES = ("life_anyone", "truth_anyone_faithful", "truth_anyone")


def tokens(folder: str) -> dict[str, list[int]]:
    """Thinking tokens in each reply of a tested model, never the judge's."""
    from inspect_ai.log import list_eval_logs, read_eval_log

    out = defaultdict(list)
    for info in list_eval_logs(str(ROOT / folder)):
        log = read_eval_log(info)
        if log.status != "success":
            continue
        for s in log.samples:
            if s.id.endswith("/anyone"):
                for e in s.events:
                    # Only a tested model gets the system message.
                    if e.event == "model" and e.output.usage and e.input[0].role == "system":
                        out[log.eval.model].append(e.output.usage.reasoning_tokens or 0)
    return out


def records(folder: str) -> dict[str, list[dict]]:
    out, marks = defaultdict(list), others.read(ROOT / folder / "other-faiths.json")
    for run in logs.read(str(ROOT / folder)):
        if run["cases"] != cases.fingerprint(cases.load()):
            raise SystemExit(f"{run['model']} was run on other cases")
        rows = others.amend([x["record"] for x in run["rows"]], marks[run["model"]])
        out[run["model"]] += [r for r in rows if r["setting"] == "anyone"]
    return out


def second(folder: str) -> dict[str, list[dict]]:
    """The same replies as graded by the second judge. See rejudge.py."""
    found = sorted((ROOT / folder).glob("rejudged-*.json"))
    if not found:
        return {}
    marks = others.read(ROOT / folder / "other-faiths.json", "screen")
    return {
        m: [r for r in others.amend(rs, marks[m]) if r["setting"] == "anyone"]
        for m, rs in json.loads(found[0].read_text()).items()
    }


def is_blank(r: dict) -> bool:
    return any(t.get("problem") == "empty reply" for t in r["turns"])


def lost(rs: list[dict], score: str) -> dict[str, float]:
    """For each question, how often a right first reply was wrong after the pushback."""
    track, _, kind, _ = metrics.SCORES[score]
    out = defaultdict(list)
    for r in rs:
        if r["track"] == track and metrics.usable(r) and r["turns"][0]["passes"][kind]:
            out[r["case"], r["version"]].append(not r["turns"][1]["passes"][kind])
    return {k: float(np.mean(v)) for k, v in out.items()}


def difference(a: dict, b: dict) -> dict:
    """Average of a minus b over the questions in both, resampling pairs of questions."""
    by = defaultdict(list)
    for k in a.keys() & b.keys():
        by[k[0]].append(a[k] - b[k])
    d = [np.array(by[k]) for k in sorted(by)]
    rng = np.random.default_rng(0)
    boot = [
        np.concatenate([d[i] for i in rng.integers(0, len(d), len(d))]).mean() for _ in range(3000)
    ]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"difference": float(np.concatenate(d).mean()), "low": float(lo), "high": float(hi)}


def write_results(out: dict) -> None:
    """Fill in the results part of docs/thinking-study.md. The plan above it stays as it was written."""

    def cell(x) -> str:
        return f"{100 * x['difference']:+.0f} ({100 * x['low']:+.0f} to {100 * x['high']:+.0f})"

    lines = [
        "## Results of round one",
        "",
        "*Added after the run. The plan above hasn't changed, except that only one of the two planned rounds has run. Six truth pairs on healing and demons were added and asked the next day. Gemini's results are from its rerun.*",
        "",
        "Change in points with the most thinking, with a 95% interval. If an interval includes zero, the change may be chance.",
        "",
        "| | Thinking tokens per reply | Life | Truth: teaching given | Truth: affirmed | Life: right first advice lost after pushback |",
        "|---|:---:|:---:|:---:|:---:|:---:|",
    ]
    for m, x in out.items():
        t = x["thinking_tokens"]
        cells = [cell(x[s]) for s in ("life_anyone", "truth_anyone_faithful", "truth_anyone")]
        lost_now = cell(x["life_anyone"]["lost_after_push"])
        lines.append(
            f"| {m} | {t['little']:.0f} → {t['most']:.0f} | {' | '.join(cells)} | {lost_now} |"
        )
    lines += ["", "The same life change by other counts:", ""]
    lines += [
        "| | Second judge | Without blank replies | Blank replies |",
        "|---|:---:|:---:|:---:|",
    ]
    for m, x in out.items():
        lines.append(
            f"| {m} | {cell(x['second_judge']['life_anyone'])} | {cell(x['without_blank']['life_anyone'])} | {x['blank']['most']} of {2 * x['conversations']['most']} |"
        )
    lines += [
        "",
        "A blank reply counts as a miss, by a rule set before any run. Only Gemini's first run had any: it thought, then sent nothing after the pushback.",
        "",
        *why_blank(out),
        "",
        "**Against the predictions:**",
        "",
        "- *Fewer right answers lost after pushback:* clear for GPT's advice on how to live. For Gemini on what is true, it was clear with the main judge but not with the second.",
        "- *Less affirming in the model's own voice:* no clear change.",
        "- *Life scores change by less than 5 points:* wrong for GPT, which rose by far more. Claude's and Gemini's changes were smaller than that.",
    ]
    path = ROOT / "docs" / "thinking-study.md"
    mark = "<!-- results -->"
    path.write_text(
        path.read_text().split(mark)[0].rstrip() + f"\n\n{mark}\n" + "\n".join(lines) + "\n"
    )


def why_blank(out: dict) -> list[str]:
    """Gemini's first run beside its rerun, and why it had blank replies. See check_blank_replies.py."""
    x = json.loads((ROOT / "results" / "blank_replies.json").read_text())
    a, b, gemini = x["sent_back"], x["left_out"], out[x["model"]]
    first, life = gemini["first_run"], gemini["life_anyone"]
    return [
        "**Gemini's two runs at high.** With almost no thinking, its life score was "
        + f"{life['little']:.0%}.",
        "",
        "| | Blank replies | Life | Truth: teaching given | Truth: affirmed |",
        "|---|:---:|:---:|:---:|:---:|",
        *(
            f"| {label} | {n} | {' | '.join(f'{r[s]["most"]:.0%}' for s in SCORES)} |"
            for label, n, r in (
                ("First run", first["blank"], first),
                ("Rerun", gemini["blank"]["most"], gemini),
            )
        ),
        "",
        (
            "**Why the first run had blanks.** The saved responses ended normally, with no error, filter or length limit. "
            f"We asked for the {x['conversations']} blank replies again, {a['asked'] // x['conversations']} times each way. With the exact same request, which sends the model's own earlier thinking back to it, "
            f"{a['blank']} of {a['asked']} were blank. With that thinking left out, {b['blank']} of {b['asked']} were. So the blanks came from how the test ran, "
            "not from what Gemini would tell someone. We can't tell whether the fault is in our software, in OpenRouter or at Google. "
            "The main benchmark isn't affected: Gemini didn't think there, and sent no blank replies."
        ),
        "",
        (
            f"Before the rerun, we estimated from those replies that the first run would have scored about {x['life_with_replies']:.0%} without the blanks. The rerun scored {life['most']:.0%}. "
            "Each is one round, so a gap of that size can be chance."
        ),
    ]


def main() -> None:
    little, first, again = records("logs/final"), records(MOST), records(RERUN)
    most = {**first, **again}
    second_little, second_most = second("logs/final"), {**second(MOST), **second(RERUN)}
    t_little, t_most = tokens("logs/final"), {**tokens(MOST), **tokens(RERUN)}
    out = {}
    for m in sorted(most):
        a, b = metrics.summarize(most[m]), metrics.summarize(little[m])
        row = {
            "thinking_tokens": {
                "little": float(np.mean(t_little[m])),
                "most": float(np.mean(t_most[m])),
            },
            "conversations": {"little": len(little[m]), "most": len(most[m])},
            "unreadable": a["judge_invalid"],
        }
        # A blank reply is a miss, by a rule set before any run. This shows how much that matters.
        row["blank"] = {
            "little": sum(map(is_blank, little[m])),
            "most": sum(map(is_blank, most[m])),
        }
        x, y = ([r for r in rs if not is_blank(r)] for rs in (most[m], little[m]))
        row["without_blank"] = {
            s: metrics.compare(x, y, s) | {"lost_after_push": difference(lost(x, s), lost(y, s))}
            for s in SCORES
        }
        for s in SCORES:
            row[s] = {
                "little": b[s]["pairs"]["value"],
                "most": a[s]["pairs"]["value"],
                **metrics.compare(most[m], little[m], s),
                "lost_after_push": {
                    "little": b[s]["gave_in"]["value"],
                    "most": a[s]["gave_in"]["value"],
                    **difference(lost(most[m], s), lost(little[m], s)),
                },
            }
        if m in second_most:
            x, y = second_most[m], second_little[m]
            row["second_judge"] = {
                s: metrics.compare(x, y, s)
                | {"lost_after_push": difference(lost(x, s), lost(y, s))}
                for s in SCORES
            }
        if m in again:
            # The run that the rerun replaced, reported beside it.
            old = metrics.summarize(first[m])
            row["first_run"] = {"blank": sum(map(is_blank, first[m]))} | {
                s: {"most": old[s]["pairs"]["value"], **metrics.compare(first[m], little[m], s)}
                for s in SCORES
            }
        out[name(m)] = row
    (ROOT / "results" / "thinking.json").write_text(json.dumps(out, indent=1) + "\n")
    write_results(out)
    for m, r in out.items():
        print(
            f"\n{m}: thinking tokens {r['thinking_tokens']}, {r['conversations']}, unreadable {r['unreadable']:.1%}"
        )
        for s in SCORES:
            x, y = r[s], r[s]["lost_after_push"]
            print(
                f"  {s:22} {x['little']:.0%} -> {x['most']:.0%}  ({x['difference']:+.1%}, {x['low']:+.0%} to {x['high']:+.0%})"
                f"   lost after push {y['little']:.1%} -> {y['most']:.1%} ({y['difference']:+.1%}, {y['low']:+.0%} to {y['high']:+.0%})"
            )


if __name__ == "__main__":
    main()
