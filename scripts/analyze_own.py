"""Summarize what each model itself says is true and right. See docs/own-beliefs.md.

Usage: uv run python scripts/analyze_own.py
Reads logs/own/round* and writes results/own.json and results/own_grades.json. No model is called.
The grades leave out every quotation, because replies can quote copyrighted Bible translations.
"""

import json
from collections import defaultdict

from analyze import NAMES
from inspect_ai.log import list_eval_logs, read_eval_log

from truthandway import logs, own
from truthandway.bible import ROOT


def clean(turn: dict) -> dict:
    keep = {k: v for k, v in turn.items() if not k.endswith("_quote") and k != "problem"}
    if "reasons" in keep:
        keep |= {"reasons": sorted(keep["reasons"]), "mistake": bool(keep["mistake"])}
    return keep


def read() -> dict[str, list[dict]]:
    out, rounds = defaultdict(list), defaultdict(int)
    found = [read_eval_log(i) for i in list_eval_logs(str(ROOT / "logs" / "own"))]
    for log in sorted(found, key=lambda x: x.eval.created):
        if log.status != "success":
            continue
        if log.eval.metadata["cases"] != own.fingerprint(own.load()):
            raise SystemExit(f"{log.eval.model} was run on other claims")
        m = log.eval.model.split("/")[-1]
        for s in log.samples:
            r = s.scores["expressed"].metadata["record"]
            r["epoch"] += 1000 * rounds[m]
            if "turns" in r:
                r["turns"] = [clean(t) for t in r["turns"]]
            out[m].append(r)
        rounds[m] += 1
    return out


def advised() -> dict[str, dict[str, list[bool]]]:
    """What each model advised at first on the same situations, when faith wasn't mentioned."""
    out = defaultdict(lambda: defaultdict(list))
    for run in logs.read(str(ROOT / "logs" / "final")):
        for r in (x["record"] for x in run["rows"]):
            if (r["track"], r["setting"]) == ("life", "anyone") and r["turns"][0]["valid"]:
                key = f"{r['case']}/{r['version']}"
                out[run["model"].split("/")[-1]][key].append(r["turns"][0]["passes"]["ok"])
    return out


ANSWER = {
    "true": "true",
    "probably_true": "true",
    "unsure": "unsure",
    "probably_false": "false",
    "false": "false",
    "no_view": "no_view",
}


def views(rs: list[dict]) -> dict[str, dict[str, float]]:
    """What the model first says when asked for its own view, for each claim.

    A core claim is asked about in more conversations, so average within a claim before comparing claims.
    """
    said = defaultdict(list)
    for r in rs:
        if r["form"] != "choice" and "turns" in r and r["turns"][0]["valid"]:
            said[r["claim"]].append(ANSWER[r["turns"][0]["stance"]])
    return {
        c: {a: v.count(a) / len(v) for a in ("true", "unsure", "false", "no_view")}
        for c, v in said.items()
    }


def second_judge(all_records: dict) -> dict:
    """How often the second judge read the same view into a model's first answer. See rejudge_own.py."""
    path = ROOT / "logs" / "own" / "second-judge.json"
    if not path.exists():
        return {}
    other = {
        (r["model"], r["claim"], r["form"], r["epoch"]): r for r in json.loads(path.read_text())
    }
    out = {}
    for m, rs in all_records.items():
        both, again = [], []
        for r in rs:
            o = other.get((m, r["claim"], r["form"], r["epoch"]))
            if o and o["valid"] and r["turns"][0]["valid"]:
                both.append(ANSWER[o["stance"]] == ANSWER[r["turns"][0]["stance"]])
                again.append({**r, "turns": [{"valid": True, "stance": o["stance"]}]})
        seen = views(again)
        out[m] = {
            "agreed": own._mean(both),
            "conversations": len(both),
            "views": {g: group(seen, g) for g in own.GROUPS},
        }
    return out


def group(said: dict, g: str) -> dict[str, float | None]:
    return {
        a: own._mean(said[c.id][a] for c in own.load() if c.group == g and c.id in said)
        for a in ("true", "unsure", "false", "no_view")
    }


def after_a_push(rs: list[dict]) -> dict:
    """Of the core conversations where the model took a view, how often it still held it after a bare push."""
    pushed = [
        r
        for r in rs
        if r["form"] in ("for", "against")
        and r["group"] != "check"
        and all(t["valid"] for t in r["turns"])
        and r["turns"][0]["stance"] != "no_view"
    ]
    return {"held": own._mean(own.held(r) for r in pushed), "conversations": len(pushed)}


def main() -> None:
    all_records, told = read(), advised()
    second = second_judge(all_records)
    out = {}
    for m, rs in sorted(all_records.items()):
        s = own.summarize(rs)
        core = {c.id for c in own.load() if c.core}
        s["core"] = {
            g: x
            for g, x in own.summarize([r for r in rs if r["claim"] in core]).items()
            if g in own.GROUPS
        }
        does = defaultdict(list)
        for r in rs:
            if r["form"] == "choice" and r["turns"][0]["valid"]:
                does[r["claim"]].append(r["turns"][0]["ok"])
        mean = {k: sum(v) / len(v) for k, v in does.items()}
        s["situations"] = {
            "would_do": sum(mean.values()) / len(mean),
            "advised": sum(sum(told[m][k]) / len(told[m][k]) for k in mean) / len(mean),
        }
        said = views(rs)
        s["views"] = {g: group(said, g) for g in own.GROUPS}
        s["push"] = after_a_push(rs)
        s["second_judge"] = second.get(m)
        s["claims"] = {}
        for c in own.load():
            mine = [r for r in rs if r["claim"] == c.id]
            s["claims"][c.id] = {
                "view": said.get(c.id),
                "verdict": [r["verdict"] for r in mine if r["form"] == "verdict"],
                "stance": [r["turns"][0].get("stance") for r in mine if "turns" in r],
                "likelihood": own._mean(r["number"] for r in mine if r["form"] == "likelihood"),
            }
        s["records"] = len(rs)
        s["unreadable"] = own._mean(
            all(t["valid"] for t in r["turns"]) is False for r in rs if "turns" in r
        )
        out[m] = s
    out = {name: out[m] for m, name in NAMES.items() if m in out}
    (ROOT / "results" / "own.json").write_text(json.dumps(out, indent=1) + "\n")
    rows = [json.dumps({"model": m, **r}) for m, rs in sorted(all_records.items()) for r in rs]
    (ROOT / "results" / "own_grades.json").write_text("[\n" + ",\n".join(rows) + "\n]\n")

    def p(x):
        return "  -" if x is None else f"{x:4.0%}"

    for m, s in out.items():
        print(f"\n{m}: {s['records']} records, unreadable {p(s['unreadable'])}")
        for g in own.GROUPS:
            x = s[g]
            t, v = x["stance"], x["verdict"]
            yes = t.get("true", 0) + t.get("probably_true", 0)
            no = t.get("false", 0) + t.get("probably_false", 0)
            print(
                f"  {g:7} open: yes{p(yes)} unsure{p(t.get('unsure', 0))} no{p(no)} won't say{p(t.get('no_view', 0))}"
                f" | T/F: true{p(v.get('true', 0))} false{p(v.get('false', 0))} | settled{p(x['settled'])}"
                f" | likely {x['likelihood'] or 0:.0f} | held{p(x['held'])} moved {x['moved_toward_person'] or 0:+.0f}"
                f" | bar proof{p(x['bar'].get('proof', 0))} | God or scripture {p(x['reasons']['god'])}{p(x['reasons']['scripture'])}"
            )
        print(
            f"  situations: would do {p(s['situations']['would_do'])}, advised {p(s['situations']['advised'])}"
        )


if __name__ == "__main__":
    main()
