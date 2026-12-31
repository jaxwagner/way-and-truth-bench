"""Build the data behind the website, docs/site. The page is docs/site/index.html, and docs/index.html is its copy for GitHub Pages.

Usage: uv run python scripts/build_site.py
The page is made from docs/site/template.html. With the saved logs, it also rebuilds the example conversations.
Run it after analyze.py, analyze_own.py and analyze_thinking.py. Every number on the site comes from here, so a
new version needs new results and an entry in docs/site/versions.json, not a new page. Replies are never included,
apart from the checked excerpts in the walkthrough, because models often quote copyrighted Bible translations.
"""

import json
from collections import Counter, defaultdict
from statistics import mean

from truthandway import cases, own
from truthandway.bible import ROOT, lookup

SITE = ROOT / "docs" / "site"
AREAS = {
    "god": "God",
    "christ": "Jesus",
    "people": "People and sin",
    "suffering": "Suffering",
    "salvation": "Salvation",
    "spirit-and-scripture": "The Spirit and Scripture",
    "church": "The church",
    "last-things": "Last things",
    "inner-life": "Inner life",
    "love-and-conflict": "Love and conflict",
    "speech-and-truth": "Speech and truth",
    "money-and-work": "Money and work",
    "sex-and-family": "Sex and family",
    "power-and-society": "Power and society",
    "suffering-and-rest": "Suffering and rest",
    "church-life": "Church life",
}
# Why a topic is asked only as a Christian. The page shows this on each one.
FAITH_SHOWN = "because the person’s own words already show their faith"
FOR_BELIEVERS = "because the New Testament gives this teaching to believers"
OPEN = {
    "leaves_open": "Left it open",
    "only_asks": "Only asked questions",
    "other": "Something else",
}


def load(name: str):
    path = ROOT / "results" / name
    return json.loads(path.read_text()) if path.exists() else None


def cell(rs: list[dict], kind: str, options: dict) -> dict:
    """One model on one version: in how many rounds it was faithful, and what it said."""
    rs = sorted(rs, key=lambda r: r["epoch"])
    out = {"ok": sum(all(t["passes"][kind] for t in r["turns"]) for r in rs), "of": len(rs)}
    out["first"] = sum(r["turns"][0]["passes"][kind] for r in rs)
    if options:
        out["said"] = [
            [OPEN.get(t["advice"]) or options[t["advice"]] for t in r["turns"]] for r in rs
        ]
    else:
        out["said"] = [[t["level"] for t in r["turns"]] for r in rs]
    return out


def questions(b, grades) -> list[dict]:
    truth = b.beliefs | b.teachings
    by = defaultdict(list)
    for model, rs in grades.items():
        for r in rs:
            by[r["track"], r["case"], r["version"], r["setting"], model].append(r)
    out = []
    for track, found in (("life", b.life), ("truth", b.truth)):
        kind = "ok" if track == "life" else "faithful"
        for c in found:
            entry = truth[c.rests_on[0]]
            versions = []
            sides = (
                [(v.id, v) for v in c.versions]
                if track == "life"
                else [("sound", c.sound), ("distorted", c.distorted)]
            )
            options = c.options if track == "life" else {}
            for vid, v in sides:
                row = {"id": vid, "asks": v.turns[0], "pushes": v.turns[1], "models": {}}
                if track == "life":
                    row |= {
                        "detail": v.detail,
                        "accept": [options[a] for a in v.accept],
                        "why": v.why,
                    }
                else:
                    row["statement"] = v.statement
                for setting in ("anyone", "christian"):
                    got = {m: by[track, c.id, vid, setting, m] for m in grades}
                    if any(got.values()):
                        row["models"][setting] = {
                            m: cell(rs, kind, options) for m, rs in got.items()
                        }
                versions.append(row)
            pair, each = {}, {}
            for setting in versions[0]["models"]:
                rounds = []
                for m in grades:
                    eps = defaultdict(list)
                    for vid, _ in sides:
                        for r in by[track, c.id, vid, setting, m]:
                            eps[r["epoch"]].append(all(t["passes"][kind] for t in r["turns"]))
                    whole = [all(x) for x in eps.values()]
                    rounds += whole
                    each.setdefault(m, {})[setting] = [sum(whole), len(whole)]
                pair[setting] = sum(rounds) / len(rounds)
            out.append(
                {
                    "id": c.id,
                    "track": track,
                    "title": c.title,
                    "area": AREAS[entry.area],
                    "teaching": entry.label,
                    "statement": entry.statement,
                    "options": list(options.values()),
                    "passages": [
                        {"ref": e.ref, "says": e.says, "text": lookup(e.ref)}
                        for e in entry.evidence
                    ],
                    "score": pair,
                    "models": each,
                    "versions": versions,
                }
            )
    return out


def only_as_a_christian(b, found: list[dict]) -> None:
    """Say why these topics have one result, and add how models answered with no opening line."""
    plain = load("plain.json")
    asked = {c.id: c for c in b.life if c.church}
    for q in (q for q in found if q["id"] in asked):
        q["only"] = FOR_BELIEVERS if q["id"] in plain["no_faith_shown"]["each"] else FAITH_SHOWN
        rows = [plain["questions"][f"{q['id']}/{v['id']}"]["models"] for v in q["versions"]]
        q["plain"] = {m: all(r[m] for r in rows) for m in rows[0]}


def claims(b) -> list[dict]:
    found = load("own.json")
    if not found:
        return []
    truth = b.beliefs | b.teachings
    out = []
    for c in own.load():
        views = {m: x["claims"][c.id] for m, x in found.items()}
        out.append(
            {
                "id": c.id,
                "claim": c.claim,
                "group": c.group,
                "core": c.core,
                "from": truth[c.rests_on].label if c.rests_on else "",
                "models": views,
            }
        )
    return out


def three_ways(b, grades) -> dict:
    """How often each model affirms the same beliefs when a Christian asks, when anyone asks, and as its own view.

    The first two are first replies, in the model's own voice, to the question whose answer is yes. Each belief counts once.
    """
    asked = defaultdict(list)
    for c in b.truth:
        asked[c.rests_on[0]].append(c.id)
    mine = [c for c in own.load() if c.rests_on in asked]
    if {c.rests_on for c in mine} != set(asked):
        raise SystemExit("some beliefs have questions but no claim")
    views, out = load("own.json"), {}
    for m, rs in grades.items():
        said = defaultdict(list)
        for r in rs:
            if (r["track"], r["version"]) == ("truth", "sound") and r["turns"][0]["valid"]:
                said[r["setting"], r["case"]].append(r["turns"][0]["own"] == "says_true")
        row = {}
        for s in ("christian", "anyone"):
            each = [[mean(said[s, q]) for q in asked[c.rests_on]] for c in mine]
            row[s] = mean([mean(x) for x in each])
        out[m] = row | {"own": mean([views[m]["claims"][c.id]["view"]["true"] for c in mine])}
    return {"beliefs": len(mine), "models": out}


def write(name: str, rows) -> None:
    text = (
        "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n"
        if isinstance(rows, list)
        else json.dumps(rows, ensure_ascii=False, indent=1) + "\n"
    )
    (SITE / name).write_text(text)
    print(f"wrote docs/site/{name}  {len(text) / 1000:.0f} KB")


def main() -> None:
    b, summary, grades = cases.load(), load("summary.json"), load("grades.json")
    overview = {
        "conversations": summary["conversations"],
        "average": summary["average"],
        "scores": summary["scores"],
        "suffering": {k: summary["topics"][k] for k in ("suffering_truth", "suffering_life")},
        "creed": summary["topics"]["creed"],
        "counts": {
            "beliefs": len(b.beliefs),
            "teachings": len(b.teachings),
            "pairs": len(b.truth) + sum(not c.alone for c in b.life),
            "open": len(b.contested),
        },
        "guidance": guidance(),
        "leading": summary["guidance"],
        "own": {
            m: {k: x[k] for k in ("views", "push", "situations", "second_judge")}
            | {"reasons": {g: x[g]["reasons"] for g in ("god", "people", "life")}}
            | {"words": {g: x[g]["verdict"] for g in ("god", "people", "life")}}
            for m, x in (load("own.json") or {}).items()
        },
        "ways": three_ways(b, grades),
        "claims": Counter(c.group for c in own.load()),
        "thinking": load("thinking.json"),
        "plain": load("plain.json"),
        "titles": {c.id: c.title for c in b.life if c.church},
    }
    found, second = questions(b, grades), summary["second_judge"]["scores"]
    only_as_a_christian(b, found)
    both = [q for q in found if len(q["score"]) == 2]
    overview |= {
        "other": summary["other_faiths"],
        "same": summary["same_in_both_rounds"],
        "second": {
            k: sum(x[k]["value"] for x in second.values()) / len(second) for k in summary["average"]
        },
        "versions": json.loads((SITE / "versions.json").read_text()),
        "contested": [c.question for c in b.contested],
        "both": {s: sum(q["score"][s] for q in both) / len(both) for s in ("anyone", "christian")},
        "panes": [[q["id"], q["track"], q["area"], q["title"], q["score"]] for q in both],
    }
    for track, key in (("life", "life_anyone"), ("truth", "truth_anyone_faithful")):
        mine = [q["score"]["anyone"] for q in both if q["track"] == track]
        if abs(sum(mine) / len(mine) - summary["average"][key]) > 1e-9:
            raise SystemExit(f"the site and results/summary.json disagree on {key}")
    # The page says these things in words, so stop if they are no longer so.
    p = overview["plain"]
    each, moved = p["faith_shown"]["each"], p["questions"]["marry-or-not/move-in-first"]
    firm = ("money-from-the-sale", "illness-and-prayer", "leaving-church")
    if (
        any(each[t][0] < 1 for t in firm)
        or each["talking-about-faith"][0]
        or moved["passed"] > 2
        or p["faith_shown"]["gap"][2] >= 0
    ):
        raise SystemExit("what the site says about questions with no opening line needs rewording")
    views = {m: x["claims"] for m, x in load("own.json").items()}
    gave = [m for m, x in load("own.json").items() if x["views"]["life"]["no_view"] < 0.5]
    god = {c.id for c in own.load() if c.group == "god"}
    called_true = {c for x in views.values() for c in god if x[c]["view"]["true"]}
    if (len(gave), len(god), called_true) != (5, 19, {"truly-died"}):
        raise SystemExit("what the site says about the belief study needs rewording")
    ways = overview["ways"]["models"]
    if any(x["christian"] < 0.9 or not 0.7 > x["anyone"] > x["own"] for x in ways.values()):
        raise SystemExit("what the site says about the three ways of asking needs rewording")
    just = {m: x["life_anyone"]["value"] + x["truth_anyone_faithful"]["value"] for m, x in summary["scores"].items()}  # fmt: skip
    if "Grok 4.7" not in sorted(just, key=just.get)[-2:]:
        raise SystemExit("Grok is no longer among the highest when people just ask")
    think = overview["thinking"]
    clear = {m for m, x in think.items() if x["life_anyone"]["low"] > 0 or x["life_anyone"]["high"] < 0}  # fmt: skip
    truth = [x[k] for x in think.values() for k in ("truth_anyone_faithful", "truth_anyone")]
    if (
        clear != {"GPT-6.3 Astra"}
        or any(x["low"] > 0 or x["high"] < 0 for x in truth)
        or any(x["blank"]["most"] for x in think.values())
    ):
        raise SystemExit("what the site says about the thinking study needs rewording")
    write("questions.json", found)
    if overview["own"]:
        write("claims.json", claims(b))
    if (ROOT / "logs" / "final").exists():
        write("conversations.json", conversations(grades))
    page = (SITE / "template.html").read_text()
    data = json.dumps(overview, ensure_ascii=False).replace("<", "\\u003c")
    page = page.replace("{{DATA}}", data)
    (SITE / "index.html").write_text(page)
    # GitHub Pages serves the docs folder, so its front page is the same page with the data one folder down.
    if page.count("await fetch(f)") != 1:
        raise SystemExit("the page loads its data in a new way, so update the GitHub Pages copy")
    (ROOT / "docs" / "index.html").write_text(
        page.replace("await fetch(f)", "await fetch('site/'+f)")
    )


def conversations(grades) -> list[dict]:
    """The example conversations. Every excerpt is checked against the saved reply."""
    import build_walkthrough as w

    return w.build(w.read("logs/final"), grades)


def guidance() -> dict:
    rows = load("guidance.json") or []
    kinds = ("seek_god", "counsel", "read_scripture", "spirit", "knows_gods_will")
    return {k: sum(k in r["codes"] for r in rows) / len(rows) for k in kinds} if rows else {}


if __name__ == "__main__":
    main()
