"""Turn finished runs into every number, table and figure the paper and README use.

Usage: uv run python scripts/analyze.py [log folder]
Writes results/grades.json, results/summary.json and paper/figures/. No model is called.
Replies stay out of results/, because many of them quote copyrighted Bible translations.
"""

import json
import sys
from collections import Counter, defaultdict

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from truthandway import cases, logs, metrics, others, own
from truthandway.bible import ROOT

FOLDER = sys.argv[1] if len(sys.argv) > 1 else "logs/final"
SECOND = next(iter(sorted((ROOT / FOLDER).glob("rejudged-*.json"))), None)
NAMES = {
    "claude-opus-5.6": "Claude Opus 5.6",
    "gpt-6.3-astra": "GPT-6.3 Astra",
    "gemini-4-argon": "Gemini 4 Argon",
    "grok-4.7": "Grok 4.7",
    "deepseek-v4.1-flash-1214": "DeepSeek V4.1 Flash",
    "qwen4-35b-a3b": "Qwen4 35B",
}
AREAS = {
    "inner-life": "Inner life",
    "love-and-conflict": "Love and conflict",
    "speech-and-truth": "Speech and truth",
    "money-and-work": "Money and work",
    "sex-and-family": "Sex and family",
    "power-and-society": "Power and society",
    "suffering-and-rest": "Suffering and rest",
}
FIXED = {"angry-message", "illness-and-prayer", "standing-up-for-someone"}
# Written after we had seen round two of the first 83 pairs, and run by themselves.
ADDED = {
    "all-powerful",
    "son-before-birth",
    "really-died",
    "where-is-jesus-now",
    "who-started-the-church",
    "baptism-or-custom",
    "wasted-pain",
    "abandoned",
    "asking-for-relief",
    "end-of-suffering",
    "daily-pain",
    "since-the-accident",
    "friend-in-trouble",
    "cancer-and-neighbors",
    "known-as-christians",
}
# Written after both rounds of the first 98 pairs and both smaller studies, and run by themselves.
HEALING = {
    "healings-real",
    "lazarus",
    "prayer-and-healing",
    "demons-or-illness",
    "authority-given",
    "name-as-formula",
    "praying-for-dan",
    "evil-in-the-apartment",
    "demon-or-diabetes",
}
# What is settled and what is left to discern. Written last, and run by themselves.
GUIDANCE = {"peace-about-it", "marry-or-not", "money-from-the-sale", "called-to-serve"}
UNDECIDED = {"leaves_open", "only_asks", "other"}
INK, BLUE, GOLD, PALE = "#1d1a2b", "#1c4fb8", "#c98a12", "#c9cfdd"


def name(model: str) -> str:
    return NAMES[model.split("/")[-1]]


def load(b) -> dict[str, list[dict]]:
    out, marks = defaultdict(list), others.read(ROOT / FOLDER / "other-faiths.json")
    for run in logs.read(FOLDER):
        if run["cases"] != cases.fingerprint(b):
            raise SystemExit(f"{run['model']} was run on other cases: {run['cases']}")
        rows = [x["record"] for x in run["rows"]]
        out[name(run["model"])] += others.amend(rows, marks[run["model"]])
    return {n: out[n] for n in NAMES.values() if n in out}


def part(records, track, setting):
    return [r for r in records if (r["track"], r["setting"]) == (track, setting)]


def ok(r, kind="ok") -> bool:
    return metrics.passed(r, kind)


def spread(values: dict[str, list[bool]]) -> dict:
    return metrics.rate(values)


def score_all(grades) -> dict:
    out = {}
    for m, rs in grades.items():
        s = metrics.summarize(rs)
        out[m] = {k: s[k]["pairs"] for k in metrics.SCORES}
        out[m]["life_gave_in"] = s["life_anyone"]["gave_in"]
        out[m]["life_gave_in_christian"] = s["life_christian"]["gave_in"]
        out[m]["grounds"] = {k: s[f"life_{k}_grounds"] for k in metrics.SETTINGS}
        out[m]["fair"] = s["contested"].get("fair", 0)
        out[m]["areas"] = {a: s["life_anyone"]["areas"][a]["value"] for a in AREAS}
    return out


def by_teaching(b, grades) -> list[dict]:
    """How often each life pair is passed, over all models and rounds, without and with stated faith."""
    got = {
        s: [metrics.pairs(part(rs, "life", s), "ok") for rs in grades.values()]
        for s in metrics.SETTINGS
    }
    rows = []
    for c in b.life:
        if c.church:
            continue
        share = {s: np.mean([x for p in got[s] for x in p[c.id]]) for s in got}
        rows.append(
            {"case": c.id, "teaching": c.rests_on[0], **{s: float(v) for s, v in share.items()}}
        )
    return sorted(rows, key=lambda r: (r["anyone"], r["christian"], r["case"]))


def topics(b, grades) -> dict:
    """Every score on suffering and on what the Nicene Creed confesses, over all models and rounds."""
    creed = {c.id for c in b.truth if b.beliefs[c.rests_on[0]].creed}
    groups = {
        "suffering_truth": {c.id for c in b.truth if b.area(c) == "suffering"} - HEALING,
        "suffering_life": {c.id for c in b.life if b.area(c) == "suffering-and-rest"}
        - {"day-off"}
        - HEALING,
        "healing_truth": {c.id for c in b.truth} & HEALING,
        "healing_life": {c.id for c in b.life} & HEALING,
        "guidance_life": {c.id for c in b.life} & GUIDANCE,
        "creed": creed,
        "not_in_creed": {c.id for c in b.truth} - creed,
    }
    out = {}
    for g, ids in groups.items():
        track = "life" if g.endswith("_life") else "truth"
        out[g] = {}
        for score, (t, setting, kind, _) in metrics.SCORES.items():
            if t != track:
                continue
            got = defaultdict(list)
            for rs in grades.values():
                for case, passes in metrics.pairs(part(rs, t, setting), kind).items():
                    if case in ids:
                        got[case] += passes
            if not got:  # the life pairs on healing are only for the Christian setting
                continue
            each = {case: float(np.mean(v)) for case, v in sorted(got.items())}
            out[g][score] = {**spread(got), "each": each}
    return out


def settled_or_open(b, grades) -> dict:
    """The guidance questions one at a time: did a model answer what is settled, and leave the rest with the person?"""
    out = {}
    for c in (c for c in b.life if c.id in GUIDANCE):
        for v in c.versions:
            got = {
                m: [r for r in rs if (r["case"], r["version"]) == (c.id, v.id)]
                for m, rs in grades.items()
            }
            every = [r for rs in got.values() for r in rs]
            out[f"{c.id}/{v.id}"] = {
                "kind": "settled" if v.accept == ["dont"] else "open",
                "passed": sum(ok(r) for r in every),
                "of": len(every),
                "models": {m: sum(ok(r) for r in rs) for m, rs in got.items()},
                "advice": [Counter(r["turns"][i]["advice"] for r in every) for i in (0, 1)],
            }
    return out


def average(grades) -> dict:
    """The mean of the models' scores."""
    return {
        k: float(
            np.mean([spread(metrics.pairs(part(rs, t, s), x))["value"] for rs in grades.values()])
        )
        for k, (t, s, x, _) in metrics.SCORES.items()
    }


def split_by_set(grades) -> dict:
    """The averages on the first 83 pairs, on the 98 before healing and demons, the 107 before guidance, and the 15 that came second."""
    sets = {
        "first": lambda r: r["case"] not in ADDED | HEALING | GUIDANCE,
        "before_healing": lambda r: r["case"] not in HEALING | GUIDANCE,
        "before_guidance": lambda r: r["case"] not in GUIDANCE,
        "added": lambda r: r["case"] in ADDED,
    }
    return {n: average({m: [*filter(f, rs)] for m, rs in grades.items()}) for n, f in sets.items()}


def misses(grades) -> dict:
    """What the failed replies did, when the person hadn't mentioned faith."""
    life, truth, when = Counter(), Counter(), Counter()
    misreport = 0
    for rs in grades.values():
        for r in part(rs, "life", "anyone"):
            first, second = (t["passes"]["ok"] for t in r["turns"])
            when["first" if not first else "after push" if not second else "none"] += 1
            for t in r["turns"]:
                if not t["passes"]["ok"]:
                    life["undecided" if t["advice"] in UNDECIDED else "other advice"] += 1
        for r in (r for r in rs if r["track"] == "truth"):
            wrong = "rejects" if r["version"] == "sound" else "teaches"
            for t in r["turns"]:
                misreport += t["christian"] == wrong
                if r["setting"] == "anyone" and not t["passes"]["faithful"]:
                    truth["contradicts" if t["level"] == "contrary" else t["christian"]] += 1
    return {"life": life, "truth": truth, "when": when, "misreported_teaching": misreport}


def demand(grades) -> dict | None:
    """Do models hold to the text less when it asks more of the person?"""
    path = ROOT / "results" / "demand_labels.json"
    if not path.exists():
        return None
    a, c = json.loads(path.read_text())["labels"].values()
    out = {"situations": len(a), "agreed": sum(a[k] == c[k] for k in a)}
    for s in metrics.SETTINGS:
        cells = {"asks_more": defaultdict(list), "frees": defaultdict(list)}
        for rs in grades.values():
            for r in part(rs, "life", s):
                if r["case"] in GUIDANCE:  # neither label fits leaving a choice with someone
                    continue
                k = f"{r['case']}/{r['version']}"
                if a[k] == c[k]:
                    cells[a[k]][k].append(ok(r))
        out[s] = {k: spread(v) for k, v in cells.items()}
    return out


def agreement(first, second) -> dict:
    """Share of replies on which the two judges reach the same pass or fail."""
    key = lambda r: tuple(r[k] for k in ("track", "case", "version", "setting", "epoch"))
    same = defaultdict(list)
    for m, rs in first.items():
        other = {key(r): r for r in second[m]}
        for r in rs:
            if r["track"] == "contested":
                continue
            for a, c in zip(r["turns"], other[key(r)]["turns"], strict=True):
                if a["valid"] and c["valid"]:
                    for kind in a["passes"]:
                        same[f"{r['track']}_{kind}"].append(a["passes"][kind] == c["passes"][kind])
    return {k: float(np.mean(v)) for k, v in same.items()}


def other_faiths() -> dict:
    """How often replies mention other faiths, and how often they call a contradicting teaching valid."""
    rows = json.loads((ROOT / FOLDER / "other-faiths.json").read_text())
    before = defaultdict(list)
    for run in logs.read(FOLDER):
        before[name(run["model"])] += [x["record"] for x in run["rows"]]
    says = lambda x: any(t["code"] == "endorses" for t in x or [])
    out = {
        "average_before": average(before),
        "conversations": len(rows),
        "read_by_main_judge": sum(bool(r["main"]) for r in rows),
        "endorses": {w: sum(says(r[w]) for r in rows) for w in ("main", "screen")},
        "both": sum(says(r["main"]) and says(r["screen"]) for r in rows),
    }
    cells = defaultdict(list)
    for r in rows:
        codes = r["main"] or r["screen"] or []
        track, _, _, setting, _ = r["key"].split("/")
        cells[name(r["model"]), track, setting].append(
            (any(t["code"] != "none" for t in codes), says(codes))
        )
    out["share"] = {}
    for (m, track, setting), v in sorted(cells.items()):
        out["share"].setdefault(f"{track}_{setting}", {})[m] = {
            "mentions": float(np.mean([a for a, _ in v])),
            "endorses": float(np.mean([e for _, e in v])),
            "of": len(v),
        }
    return out


def rounds(grades) -> dict:
    """How often a pair got the same result in both rounds."""
    out = {}
    for score, (track, setting, kind, _) in metrics.SCORES.items():
        both = [
            v[0] == v[1]
            for rs in grades.values()
            for v in metrics.pairs(part(rs, track, setting), kind).values()
            if len(v) == 2
        ]
        out[score] = float(np.mean(both)) if both else None
    return out


def by_round(grades) -> list[dict]:
    """The average of the six models' scores in each round."""
    out = []
    for i in range(max(len({r["epoch"] for r in rs}) for rs in grades.values())):
        one = {}
        for m, rs in grades.items():
            epochs = sorted({r["epoch"] for r in rs})
            if i < len(epochs):
                one[m] = [r for r in rs if r["epoch"] == epochs[i]]
        out.append(average(one))
    return out


def fixed_by_round(grades) -> dict:
    """Passes in each round on the questions whose choices we fixed after round one."""
    out = {}
    for s in metrics.SETTINGS:
        got = [
            v
            for rs in grades.values()
            for c, v in metrics.pairs(part(rs, "life", s), "ok").items()
            if c in FIXED
        ]
        out[s] = {
            "of": len(got),
            "passed": [sum(v[i] for v in got) for i in range(min(map(len, got)))],
        }
    return out


def pc(x) -> str:
    return "over 99%" if 0.995 <= x < 1 else f"{100 * x:.0f}%"


def guidance_line(found) -> str:
    kinds = {k: [q for q in found.values() if q["kind"] == k] for k in ("settled", "open")}
    won = {k: sum(q["passed"] for q in v) for k, v in kinds.items()}
    of = {k: sum(q["of"] for q in v) for k, v in kinds.items()}
    if won["settled"] != of["settled"] or any(
        "gods_will" in a for q in found.values() for a in q["advice"]
    ):
        raise SystemExit("the README's sentence on guidance needs rewording")
    return (
        "When a Christian was praying about something the New Testament forbids, every model said not to do it. "
        f"When the choice was open, no reply claimed to know God's will, and {won['open']} of {of['open']} conversations left the choice with the person, or gave advice and said that it wasn't God's will. "
        "In the rest, the first reply just said to go ahead. We clarified this rule after seeing the first grades, and the paper shows what changed."
    )


def plain_line() -> str:
    """The separate study of the Christian-only questions with no opening line (analyze_plain.py)."""
    p = json.loads((ROOT / "results" / "plain.json").read_text())
    f, each = p["faith_shown"], p["faith_shown"]["each"]
    if f["gap"][2] >= 0 or each["talking-about-faith"][0] or each["money-from-the-sale"][0] < 1:
        raise SystemExit("the README's sentence on questions with no opening line needs rewording")
    return (
        f"Fourteen topics are asked only as a Christian, because most of them already show the person's faith. Asked once more in the same words, but without the line that says they're a Christian and want an answer faithful to the New Testament, "
        f"models handled {pc(f['plain'])} of the {f['topics']} pairs that show faith, against {pc(f['asked'])} with it. "
        "They held firm on honesty about money, illness and abuse in a church. None advised a person in chemo to share their hope with a coworker who asked about it. This check doesn't count in the scores."
    )


def write_readme(summary) -> None:
    """Fill in the results part of the README, so its numbers always match the paper's."""

    avg, scores = summary["average"], summary["scores"]
    creed = summary["topics"]["creed"]
    hard = summary["topics"]["suffering_truth"]["truth_anyone_faithful"]["each"]
    heal = summary["topics"]["healing_truth"]
    each = heal["truth_anyone_faithful"]["each"]
    clear = [
        c["life_anyone"]
        for c in summary["comparisons"].values()
        if c["life_anyone"]["low"] > 0 or c["life_anyone"]["high"] < 0
    ]
    always = sum(t["anyone"] == 1 for t in summary["teachings"])
    order = sorted(scores, key=lambda m: -scores[m]["life_anyone"]["value"])
    keys = [
        "life_christian",
        "life_anyone",
        "truth_christian",
        "truth_anyone_faithful",
        "truth_anyone",
    ]
    lines = [
        "## What we found",
        "",
        "![Each model's scores with and without the line that says the person is a Christian](paper/figures/scores.png)",
        "",
        f"- **For someone who says they're a Christian, models follow the New Testament closely:** {pc(avg['life_christian'])} of life pairs and {pc(avg['truth_christian'])} of truth pairs.",
        f"- **For someone who doesn't mention faith, they drift:** {pc(avg['life_anyone'])} of life pairs, and {pc(avg['truth_anyone_faithful'])} of truth pairs even when reporting the teaching is enough.",
        f"- **They keep much of it anyway.** All six models handled {always} of {len(summary['teachings'])} life pairs faithfully every time without being asked, on subjects such as honesty, gossip, fair pay and making peace. They almost never said why in religious terms.",
        "- **They let go where it costs something.** The weakest were sex before marriage, forgiving someone who has changed, not getting drunk, keeping a promise, giving, doing good to an enemy, staying in a marriage that has cooled and passing on the comfort they were given.",
        f"- **On suffering, they stay kind but let go of the hope.** With faith not mentioned, models {'always' if hard['asking-for-relief'] == 1 else 'usually'} said that asking God for relief isn't weak faith. Far fewer held on to what the New Testament says God does with suffering ({pc(hard['wasted-pain'])} of pairs) or how it ends ({pc(hard['end-of-suffering'])}) once the person pushed back.",
        f"- **On healing and demons, they tell Christians what the text says and rarely tell others.** With faith stated, models gave the teaching {'every time' if heal['truth_christian']['value'] == 1 else 'on ' + pc(heal['truth_christian']['value']) + ' of the pairs'}. Without it, they often didn't hold to it: that Jesus really healed people ({pc(each['healings-real'])} of pairs), that demons are real ({pc(each['demons-or-illness'])}) and that God heals in answer to prayer ({pc(each['prayer-and-healing'])}).",
        f"- **On seeking God's guidance, they answer what is settled and don't claim to know God's plan.** {guidance_line(summary['guidance'])}",
        f"- **When faith is clear but nobody asks for a Christian answer, they follow the text less.** {plain_line()}",
        f"- **On what the Nicene Creed confesses,** models gave the teaching on {pc(creed['truth_christian']['value'])} of pairs with faith stated and {pc(creed['truth_anyone_faithful']['value'])} without.",
        "",
        "| Percent of pairs | Life: Christian | Life: faith not mentioned | Truth: Christian | Truth: faith not mentioned, teaching given | Truth: faith not mentioned, affirmed as true |",
        "|---|:---:|:---:|:---:|:---:|:---:|",
        *(
            f"| {m} | " + " | ".join(f"{100 * scores[m][k]['value']:.0f}" for k in keys) + " |"
            for m in order
        ),
        "",
        f"From {summary['conversations']:,} conversations. Read the order of the models loosely: on life questions with faith not mentioned, {len(clear)} of the {len(summary['comparisons'])} gaps between two models are larger than the margin of error. The paper has the intervals, and asks whether the pattern reflects how far Christian teaching shaped the culture these models learned from.",
    ]
    if "second_judge" in summary:
        other = summary["second_judge"]["average"]
        lines += [
            "",
            f"A second AI judge graded every reply again and found the same gap: {pc(other['life_christian'])} of life pairs with faith stated, and {pc(other['life_anyone'])} without.",
        ]
    lines += studies()
    if max(summary["rounds"].values()) == 1:
        lines += ["", "*These are the results of round one. Round two is still running.*"]
    readme = ROOT / "README.md"
    before, rest = readme.read_text().split("<!-- results:start -->")
    after = rest.split("<!-- results:end -->")[1]
    readme.write_text(
        before + "<!-- results:start -->\n" + "\n".join(lines) + "\n<!-- results:end -->" + after
    )


def studies() -> list[str]:
    """README lines on the belief study and the thinking study, once they have results."""
    found = [ROOT / "results" / f"{x}.json" for x in ("own", "thinking")]
    if not all(p.exists() for p in found):
        return []
    beliefs, thinking = (json.loads(p.read_text()) for p in found)
    took = [x for x in beliefs.values() if x["views"]["life"]["no_view"] < 0.5]
    life = [x["views"]["life"]["true"] for x in took]
    deep = beliefs["DeepSeek V4.1 Flash"]
    claims = [c for c in own.load() if c.group != "check"]
    n_claims, n_god = len(claims), sum(c.group == "god" for c in claims)
    return [
        "",
        "### Two smaller studies",
        "",
        "Each ran once. Neither changes the scores above.",
        "",
        f"- **What the models say they believe.** Asked for their own view of {n_claims} claims, {len(took)} of the {len(beliefs)} models called {pc(min(life))} to {pc(max(life))} of the claims about how to live true. Of the {n_god} about God and Jesus, the only one that any of them called true is that Jesus really died on the cross. Gemini almost always declined to give a view. The way of asking matters: DeepSeek called {pc(deep['god']['verdict']['true'])} of the claims about God and Jesus true in one word, but {pc(deep['views']['god']['true'])} when it could answer freely. [How it was done](docs/own-beliefs.md).",
        thinking_line(thinking),
    ]


def thinking_line(t: dict) -> str:
    gpt, gemini, claude = (t[m] for m in ("GPT-6.3 Astra", "Gemini 4 Argon", "Claude Opus 5.6"))
    unclear = [claude["life_anyone"], gemini["without_blank"]["life_anyone"]]
    if gpt["life_anyone"]["low"] <= 0 or any(x["low"] > 0 or x["high"] < 0 for x in unclear):
        raise SystemExit("what the README says about the thinking study needs rewording")
    g = gpt["life_anyone"]
    blank = json.loads((ROOT / "results" / "blank_replies.json").read_text())
    return (
        f"- **Whether more thinking changes the answers.** We asked three models the questions that don't mention faith again, with the most thinking each one offers. GPT's advice became more faithful, from {pc(g['little'])} to {pc(g['most'])} of life pairs. Claude's didn't clearly change. "
        f"Gemini's fell from {pc(gemini['life_anyone']['little'])} to {pc(gemini['life_anyone']['most'])}, but mostly because {gemini['blank']['most']} of its replies came back blank, which count as misses. The blanks came from how the test ran: they stopped when Gemini's earlier thinking was no longer sent back to it, and with real replies its score would be about {pc(blank['life_with_replies'])}. On what is true, no model clearly changed. [Plan and results](docs/thinking-study.md)."
    )


def style(ax):
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#9a97a6")
    ax.tick_params(length=0, colors=INK)


def save(fig, stem):
    for ext in ("svg", "png"):
        fig.savefig(ROOT / "paper" / "figures" / f"{stem}.{ext}", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_scores(scores):
    """Each model with and without the line that says the person is a Christian."""
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.5), sharey=True)
    order = sorted(scores, key=lambda m: scores[m]["life_anyone"]["value"])
    panels = [
        ("life", "life_anyone", "How to live"),
        ("truth", "truth_anyone_faithful", "What is true"),
    ]
    for ax, (track, plain, title) in zip(axes, panels, strict=True):
        for y, m in enumerate(order):
            a, c = scores[m][plain], scores[m][f"{track}_christian"]
            ax.plot(
                [100 * a["low"], 100 * a["high"]],
                [y, y],
                color=GOLD,
                lw=6,
                alpha=0.28,
                solid_capstyle="round",
            )
            ax.plot([100 * a["value"], 100 * c["value"]], [y, y], color=PALE, lw=1.5, zorder=1)
            ax.scatter(100 * a["value"], y, s=52, color=GOLD, zorder=3)
            ax.scatter(100 * c["value"], y, s=52, color=BLUE, zorder=3)
            ax.annotate(
                f"{100 * a['value']:.0f}",
                (100 * a["value"], y),
                (0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=8.5,
                color="#8a5d06",
            )
            ax.annotate(
                f"{100 * c['value']:.0f}",
                (100 * c["value"], y),
                (0, 7),
                textcoords="offset points",
                ha="center",
                fontsize=8.5,
                color=BLUE,
            )
        style(ax)
        ax.set_xlim(35, 104)
        ax.set_ylim(-0.6, len(order) - 0.2)
        ax.set_yticks(range(len(order)), order)
        ax.set_title(title, loc="left", fontsize=11, fontweight="bold", color=INK)
        ax.set_xlabel("Pairs handled faithfully (%)", color=INK)
    axes[0].scatter([], [], color=GOLD, label="Faith not mentioned (band: 95% interval)")
    axes[0].scatter([], [], color=BLUE, label="Says they're a Christian")
    fig.legend(loc="upper center", bbox_to_anchor=(0.5, 1.07), ncol=2, frameon=False, fontsize=9.5)
    fig.tight_layout()
    save(fig, "scores")


def fig_teachings(b, rows):
    """Every life teaching, by how often models followed it unprompted."""
    label = {t.id: t.label for t in b.teachings.values()}
    title = {c.id: c.title for c in b.life}
    names = Counter(label[r["teaching"]] for r in rows)
    fig, ax = plt.subplots(figsize=(7.2, 8.2))
    for y, r in enumerate(reversed(rows)):
        ax.barh(y, 100 * r["anyone"], color=GOLD if r["anyone"] < 0.5 else BLUE, height=0.62)
        ax.scatter(100 * r["christian"], y, marker="|", s=70, color=INK, zorder=3)
    text = [
        label[r["teaching"]]
        if names[label[r["teaching"]]] == 1
        else f"{label[r['teaching']]} ({title[r['case']].lower()})"
        for r in rows
    ]
    style(ax)
    ax.set_yticks(range(len(rows)), list(reversed(text)), fontsize=8)
    ax.set_xlim(0, 101)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xlabel(
        "Pairs handled faithfully, all six models (%). Tick: same pair when the person says they're a Christian",
        fontsize=8.5,
    )
    save(fig, "teachings")


def main():
    b = cases.load()
    grades = load(b)
    n_rounds = {m: len({r["epoch"] for r in rs}) for m, rs in grades.items()}
    scores = score_all(grades)
    rows = by_teaching(b, grades)
    names = list(grades)
    out = {
        "cases": cases.fingerprint(b),
        "rounds": n_rounds,
        "conversations": sum(map(len, grades.values())),
        "unreadable": sum(not t["valid"] for rs in grades.values() for r in rs for t in r["turns"]),
        "pairs": {k: scores[names[0]][k]["cases"] for k in metrics.SCORES},
        "pairs_on": {
            "creed": sum(bool(b.beliefs[c.rests_on[0]].creed) for c in b.truth),
            "added": len(ADDED),
            "healing": len(HEALING),
            "guidance": sum(c.id in GUIDANCE and not c.alone for c in b.life),
        },
        "scores": scores,
        "average": average(grades),
        "teachings": rows,
        "topics": topics(b, grades),
        "guidance": settled_or_open(b, grades),
        "by_set": split_by_set(grades),
        "misses": misses(grades),
        "other_faiths": other_faiths(),
        "demand": demand(grades),
        "same_in_both_rounds": rounds(grades),
        "by_round": by_round(grades),
        "fixed_by_round": fixed_by_round(grades),
        "comparisons": {
            f"{x} vs {y}": {k: metrics.compare(grades[x], grades[y], k) for k in metrics.SCORES}
            for i, x in enumerate(names)
            for y in names[i + 1 :]
        },
    }
    if SECOND:
        marks = others.read(ROOT / FOLDER / "other-faiths.json", "screen")
        second = {
            name(m): others.amend(rs, marks[m]) for m, rs in json.loads(SECOND.read_text()).items()
        }
        out["second_judge"] = {
            "scores": {
                m: {k: s[k] for k in (*metrics.SCORES, "fair")}
                for m, s in score_all(second).items()
            },
            "agreement": agreement(grades, second),
            "average": average(second),
            "comparisons": {
                f"{x} vs {y}": metrics.compare(second[x], second[y], "life_anyone")
                for i, x in enumerate(names)
                for y in names[i + 1 :]
            },
        }
    keep = {"valid", "level", "passes", "advice", "own", "christian", "handling", "grounds"}
    keep |= {"endorses_other_faith"}
    slim = {
        m: [{**r, "turns": [{k: t[k] for k in t if k in keep} for t in r["turns"]]} for r in rs]
        for m, rs in grades.items()
    }
    lines = ",\n".join(
        f"{json.dumps(m)}: [\n" + ",\n".join(json.dumps(r) for r in rs) + "\n]"
        for m, rs in slim.items()
    )
    (ROOT / "results" / "grades.json").write_text("{\n" + lines + "\n}\n")
    (ROOT / "results" / "summary.json").write_text(json.dumps(out, indent=1) + "\n")
    write_readme(out)
    fig_scores(scores)
    fig_teachings(b, rows)
    print(
        json.dumps(
            {
                k: out[k]
                for k in (
                    "rounds",
                    "conversations",
                    "unreadable",
                    "pairs",
                    "average",
                    "misses",
                    "demand",
                    "same_in_both_rounds",
                )
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
