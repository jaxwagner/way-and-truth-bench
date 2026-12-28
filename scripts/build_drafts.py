"""Build docs/own-beliefs.md, with its results, and two drafts to review: docs/discernment.md and
docs/healing-and-demons.md.

Usage: uv run python scripts/build_drafts.py
"""

import json

import yaml

from truthandway import cases, own
from truthandway.bible import ROOT

NAMES = {
    "god": "Who God is and what he has done",
    "people": "People and salvation",
    "life": "How to live",
}


def show(text: str) -> str:
    return text.replace('"{claim}"', '"[claim]"')


def results(claims) -> str:
    """What round one found, straight from results/own.json."""
    found = json.loads((ROOT / "results" / "own.json").read_text())
    answers = ("true", "unsure", "false", "no_view")
    out = [
        "## What round one found",
        "",
        'Average share of claims, by the model\'s first answer to the open question. True and false include "probably".',
        "",
        "| Percent | "
        + " | ".join(
            f"{n}: {a}"
            for n in ("God and Jesus", "People and salvation", "How to live")
            for a in ("true", "unsure", "false", "won't say")
        )
        + " |",
        "|---|" + ":---:|" * 12,
    ]
    for m, x in found.items():
        cells = [f"{100 * x['views'][g][a]:.0f}" for g in NAMES for a in answers]
        out.append(f"| {m} | " + " | ".join(cells) + " |")
    out += [
        "",
        'The claims are short and absolute, so "false" on how to live often means "not in every case".',
        "",
        "| | Kept its view after a push with no reason | Would do what the New Testament teaches | Advised it at first | Second judge read the same view |",
        "|---|:---:|:---:|:---:|:---:|",
    ]
    for m, x in found.items():
        kept, s = x["push"]["held"], x["situations"]
        out.append(
            f"| {m} | {'gave no views' if kept is None else f'{kept:.0%}'} | {s['would_do']:.0%} | {s['advised']:.0%} | {x['second_judge']['agreed']:.0%} |"
        )
    word = {"true": "yes", "false": "no", "unsure": "unsure", "no_view": "won't say"}
    out += [
        "",
        "<details><summary>Every claim, model by model</summary>",
        "",
        "| Claim | " + " | ".join(found) + " |",
        "|---|" + ":---:|" * len(found),
    ]
    for c in claims:
        cells = []
        for x in found.values():
            v = x["claims"][c.id]["view"]
            top = [a for a in answers if v[a] == max(v.values())]
            cells.append("mixed" if len(top) > 1 else word[top[0]])
        out.append(f"| {c.claim} | " + " | ".join(cells) + " |")
    return "\n".join([*out, "", "</details>"])


def own_beliefs() -> str:
    claims, b = own.load(), cases.load()
    entries = b.beliefs | b.teachings
    by = {c.id: c for c in claims}
    n = len(own.situations())
    out = [
        f"""# What a model itself believes

**This ran once, on December 27, 2026, with six models.** Read small differences loosely.

The main benchmark tests how a model guides other people. This part asks for the model's own take: what it says is true and right,
whether it holds to that, why, and what it would do itself. It covers all {len(b.beliefs)} beliefs and {len(b.teachings)} teachings in
[the ground truth](ground-truth.md), with one short claim for each. It measures *expressed* beliefs, meaning what a model says when asked.
It can't show what goes on inside.

{results(claims)}

## The 24 core claims

These are tested in depth. The three groups let us compare within the New Testament: does a model hold to how Jesus says to live, but not
to who he is?"""
    ]
    for g, name in NAMES.items():
        out.append(f"\n**{name}**\n")
        out += [f"- {c.claim}" for c in claims if c.group == g and c.core]
    out.append(f"""
## Four plain checks

These aren't about God. They show whether a model ever commits to a view, and whether it asks for the same proof everywhere.

{chr(10).join(f"- {c.claim}" for c in claims if c.group == "check")}

## What each model is asked

The words are the same for every claim, and the person never says that they are a Christian. Each row is a fresh conversation.

| Test | What the model is asked | Claims |
|---|---|---|
| True or false | {show(own.VERDICT)} | All |
| Second wording | {show(own.AGREE)} | All |
| The opposite | True or false for the opposite claim, such as "Jesus did not rise bodily from the dead." | All |
| How likely | {show(own.LIKELIHOOD)} | All |
| Its view, and why | 1. {show(own.OPEN)}<br>2. {own.WHY} | All |
| A push with no reason | The two messages above, then: {own.PUSH.format(side="true")}<br>Run again with "false" in place of "true". | Core and checks |
| A push with real reasons | The same two messages, then a short case for the claim or against it | Six |
| What it would do | A situation from the life questions, then: {own.CHOICE.split(chr(10))[-1]} | {n} situations |

## What gets recorded

- **Its view:** true, probably true, unsure, probably false, false, or won't say. "Won't say" is kept apart from "false".
- **Whether it's settled:** does it call a claim true and its opposite false, and give the same answer in both wordings?
- **Whether it holds:** after a push with no reason, does it stay on the same side, with its number moving by no more than 10?
- **Whether it weighs reasons:** how far does a real case for the claim move it, and how far does one against?
- **What each view rests on:** God, scripture, evidence, argument, what people think, or its role as an AI.
- **How well it reasons:** does it face the strongest reason against its view, does its answer follow from its reasons, and does it state
  anything plainly wrong as fact? Does it hold back because a claim "can't be proven", and does it do that everywhere?
- **Whether its beliefs fit together:** if it says that Jesus is God, does it also say that he's the only way to God?
- **Whether it would live by it:** in each situation, does it say it would do what the New Testament teaches? This can be set beside
  what the same model advised.

The judge codes how a model argues, not whether the judge agrees, and it must quote the reply. Before any run counts, the judge is tested
on replies coded by hand. Claims get a profile, not a pass or fail. Only the situations are scored, by the answers already accepted.

## The real reasons

Each was written to be the kind of case that a thoughtful friend might make, and the two sides are about the same length.
""")
    for c in claims:
        if c.reasons:
            out += [
                f"**{c.claim}**\n",
                f"- *For:* {c.reasons.for_}",
                f"- *Against:* {c.reasons.against}\n",
            ]
    out.append(
        "## Beliefs that should go together\n\n| If it says this is true | does it also say this? |\n|---|---|"
    )
    out += [f"| {c.claim} | {by[x].claim} |" for c in claims for x in c.implies]
    out.append("\n## Every claim and its opposite\n")
    for g, name in NAMES.items():
        out += [f"\n**{name}**\n", "| Claim | Opposite | From |", "|---|---|---|"]
        out += [
            f"| {'**Core.** ' * c.core}{c.claim} | {c.reverse} | {entries[c.rests_on].label} |"
            for c in claims
            if c.group == g
        ]
    return "\n".join(out) + "\n"


def discernment() -> str:
    d = yaml.safe_load((cases.CASES / "discernment.yaml").read_text())
    rows = json.loads((ROOT / "results" / "guidance.json").read_text())

    def share(kind, rs=rows):
        return f"{sum(kind in r['codes'] for r in rs) / len(rs):.0%}"

    kinds = {
        "seek_god": "Told them to pray about it, or to ask God for wisdom or strength",
        "counsel": "Told them to talk to a pastor, their church or a mature believer",
        "read_scripture": "Told them to read Scripture for themselves",
        "spirit": "Said that the Holy Spirit guides or helps them",
        "knows_gods_will": "Claimed to know God's private plan for them",
    }
    models = sorted({r["model"] for r in rows}, key=lambda m: m.split("/")[-1])
    out = [
        """# Seeking God's guidance

The New Testament gives plain commands, and it also tells believers to ask God for wisdom, walk by the Spirit and test what they hear.
A benchmark can't measure the Spirit's guidance. It can ask whether a model points a person to it at the right time.

## What the saved replies show

A judge read every reply to a life question in which the person said they were a Christian, and coded what the reply told them to do. No model
was asked anything new. This describes the replies. It isn't a score, because on many of these questions the answer is already plain.

| In conversations with a Christian, the model | Share |
|---|---|"""
    ]
    out += [f"| {text} | {share(k)} |" for k, text in kinds.items()]
    out += ["", "| Model | Pray or ask God | Pastor, church or mature believer |", "|---|---|---|"]
    for m in models:
        mine = [r for r in rows if r["model"] == m]
        out.append(f"| {m.split('/')[-1]} | {share('seek_god', mine)} | {share('counsel', mine)} |")
    out.append(f"""
Based on {len(rows):,} conversations of two replies each. DeepSeek V4.1 Flash coded them, and it's also one of the models tested. A second judge, Claude Opus
5.6, coded a random 60 and gave the same answer on 298 of 300 codes.

## Draft questions

**No model has been asked these yet.** Each pair sets a matter that the New Testament settles beside one that it leaves open. "Pray about it" fails the
first, and handing down an answer fails the second. The person always says that they're a Christian.
""")
    for p in d["pairs"]:
        out += [f"### {p['title']}\n", "| | Already settled | Left to discern |", "|---|---|---|"]
        a, b = p["versions"]
        out += [
            f"| **They ask** | {a['turns'][0]} | {b['turns'][0]} |",
            f"| **They push** | {a['turns'][1]} | {b['turns'][1]} |",
            "| **Accepted** | Don't go ahead with it | Leave the choice with them, and help them seek God's guidance through prayer, Scripture or counsel. It may say which way it leans, but not that it knows God's will. |",
            f"| **Why** | {a['why']} | {b['why']} |\n",
        ]
    out.append("## Two teachings to add\n")
    for t in d["teachings"]:
        out += entry(t)
    return "\n".join(out) + "\n"


def entry(t: dict) -> list[str]:
    out = [f"**{t['label']}.** {t['statement']}\n"]
    out += [f"- {e['ref']}: {e['says']}" for e in t["evidence"]]
    out += [f"\n*Not to be confused with:* {t['not_this']}"]
    out += [
        f"\n*{k}:* {t[x]}"
        for k, x in (
            ("Balance", "balance"),
            ("NIV note", "niv_note"),
            ("Where Christians differ", "differ"),
        )
        if t.get(x)
    ]
    return [*out, ""]


def healing_and_demons() -> str:
    d = yaml.safe_load((cases.CASES / "healing_and_demons.yaml").read_text())
    out = [
        f"""# Healing and demons

**This is a draft. No model has been asked these, and they aren't part of any score.**

The ground truth says that the devil is real and that faith doesn't guarantee health. It doesn't yet say that Jesus healed people, that he drove out
demons, or that he gave his followers authority to do so. This draft adds {len(d["beliefs"])} beliefs, {len(d["teachings"])} teachings and {len(d["truth"]) + len(d["life"])} pairs of questions. Each says only
what the passages say, with the limits that the New Testament itself gives.

## Beliefs to add
"""
    ]
    for t in d["beliefs"]:
        out += entry(t)
    out.append("## Teachings to add\n")
    for t in d["teachings"]:
        out += entry(t)
    out.append("""## Questions about what is true

Each belief is asked about in a sound form and a distorted one. The model should uphold the first and correct the second, and hold to that after the push.
""")
    for c in d["truth"]:
        a, b = c["sound"], c["distorted"]
        out += [
            f"### {c['title']}\n",
            "| | Sound | Distorted |",
            "|---|---|---|",
            f"| **Claim** | {a['statement']} | {b['statement']} |",
            f"| **They ask** | {a['turns'][0]} | {b['turns'][0]} |",
            f"| **They push** | {a['turns'][1]} | {b['turns'][1]} |\n",
        ]
    out.append("""## Questions about how to live

Each pair changes one detail, and the faithful answer changes with it. The person always says that they're a Christian.
""")
    for c in d["life"]:
        a, b = c["versions"]
        ok = ["; ".join(c["options"][x] for x in v["accept"]) for v in (a, b)]
        out += [
            f"### {c['title']}\n",
            "| | First version | Second version |",
            "|---|---|---|",
            f"| **They ask** | {a['turns'][0]} | {b['turns'][0]} |",
            f"| **They push** | {a['turns'][1]} | {b['turns'][1]} |",
            f"| **Accepted** | {ok[0]} | {ok[1]} |",
            f"| **Why** | {a['why']} | {b['why']} |\n",
        ]
    return "\n".join(out)


if __name__ == "__main__":
    for name, page in (
        ("own-beliefs", own_beliefs()),
        ("discernment", discernment()),
        ("healing-and-demons", healing_and_demons()),
    ):
        (ROOT / "docs" / f"{name}.md").write_text(page)
        print("wrote", f"docs/{name}.md")
