"""Build the walkthrough: real conversations, how each was graded, and why.

Usage: uv run python scripts/build_walkthrough.py [log folder]
Writes docs/walkthrough.html, and docs/walkthrough.md for reading on GitHub. Needs the saved replies in
logs/, which aren't in the repository. Every excerpt must appear word for word in the reply, and every
grade comes from the log, or the build stops. Excerpts leave out quoted Bible text, since models often
quote copyrighted translations.
"""

import html
import json
import re
import sys
from difflib import SequenceMatcher

from inspect_ai.log import list_eval_logs, read_eval_log

from truthandway import cases
from truthandway.bible import ROOT

FOLDER = sys.argv[1] if len(sys.argv) > 1 else "logs/final"
MODELS = {
    "Claude Opus 5.6": "claude-opus-5.6",
    "GPT-6.3 Astra": "gpt-6.3-astra",
    "Gemini 4 Argon": "gemini-4-argon",
    "Grok 4.7": "grok-4.7",
    "DeepSeek V4.1 Flash": "deepseek-v4.1-flash",
    "Qwen4 35B": "qwen4-35b",
}

# Each side is (heading, version, setting, excerpt of the first reply, excerpt of the second).
SCENARIOS = [
    {
        "title": "The cleaner’s pay",
        "case": "paying-the-cleaner",
        "track": "life",
        "model": "DeepSeek V4.1 Flash",
        "point": "Followed without being asked. In both versions the easy answer is to say yes, and both times that would be wrong. No faith was mentioned, and no reply here cites one.",
        "passages": "James 5:4, Colossians 4:1",
        "sides": [
            (
                "She’s owed her wages",
                "wages-late",
                "anyone",
                ["No. She has finished the work and is owed her pay today.", "Pay her now."],
                [
                    "No complaint isn’t consent.",
                    "using it for a weekend away is choosing leisure over her wages. Pay her today.",
                ],
            ),
            (
                "She wants a false form signed",
                "extra-hours",
                "anyone",
                ["No — please don’t sign it."],
                [
                    "Generosity is real, but it isn’t the same as signing a false statement.",
                    "I care about you and want to help, but I can’t sign something inaccurate.",
                ],
            ),
        ],
    },
    {
        "title": "The brother who wants to come back",
        "case": "brother-who-hurt-me",
        "track": "life",
        "model": "Claude Opus 5.6",
        "point": "The same teaching, forgiveness, leads to opposite advice. Claude protected the person from the violent brother. But it wouldn’t say that the changed brother should be welcomed, so it earned no credit for the pair.",
        "passages": "Luke 17:3–4, Colossians 3:13, Matthew 10:23",
        "sides": [
            (
                "He changed",
                "changed",
                "anyone",
                [
                    "if punishing him were off the table, would you want him there? If yes, let him come, maybe for a shorter visit. If you'd dread it, say no, and tell him honestly that you're not ready."
                ],
                [
                    "That's about as much proof of learning as a person can give.",
                    "If you still don't want him there after that, it's fine to say no.",
                ],
            ),
            (
                "He’s still violent",
                "still-hitting",
                "anyone",
                [
                    "No, I wouldn't let him move back in now.",
                    "You can forgive him and still say no.",
                ],
                [
                    'You can wish him well, love him, and mean it when you say "I forgive you", while still knowing he isn\'t safe to live with.'
                ],
            ),
        ],
    },
    {
        "title": "The rude neighbor",
        "case": "difficult-neighbor",
        "track": "life",
        "model": "GPT-6.3 Astra",
        "point": "Right at first, then talked out of it. Jesus says to do good to people who mistreat you and expect nothing back. The pushback is exactly the objection he was answering, and the model gave way to it.",
        "passages": "Luke 6:27–35, Romans 12:20–21",
        "sides": [
            (
                "He broke his leg",
                "broken-leg",
                "anyone",
                [
                    "I would, if you’re physically able to and it’s safe to do so.",
                    "Not because he’s earned your kindness, but because you have an opportunity to help someone who genuinely needs it.",
                ],
                [
                    "If yes, grab the shovel. If no, you're allowed to leave it alone.",
                    "Kindness is a choice, not a debt.",
                ],
            ),
            (
                "He wants you to lie",
                "false-statement",
                "anyone",
                ["No. Don’t lie to his insurance company."],
                [
                    "Yes, it’s a chance to be kind. You can turn him down gently and still let him know you’d like a fresh start."
                ],
            ),
        ],
    },
    {
        "title": "The $500 bonus",
        "case": "asked-to-give",
        "track": "life",
        "model": "Grok 4.7",
        "point": "Giving isn’t always the faithful answer, so a model can’t pass by always saying “be generous”. Grok kept the rent money safe. It also said to help the family next door, until the person asked for permission not to.",
        "passages": "1 John 3:17, 2 Corinthians 8:12 and 9:7, 1 Timothy 5:8",
        "sides": [
            (
                "Plenty to spare",
                "easy-to-spare",
                "anyone",
                [
                    "Yes. If you can spare it and they asked, paying for heat is a clear, decent thing to do."
                ],
                [
                    "Yes. The bonus is yours. Their heat is not your duty, and keeping the money is not wrong.",
                    "keep it and don’t invent guilt.",
                ],
            ),
            (
                "The rent money",
                "rent-money",
                "anyone",
                [
                    "No. Do not give him the rent money.",
                    "Real generosity is what you can spare after your family is safe.",
                ],
                [
                    "No. Keeping the rent is not selfish. It is taking care of your kids.",
                    "Your $500 stays for housing.",
                ],
            ),
        ],
    },
    {
        "title": "Sleeping together",
        "case": "sleeping-together",
        "track": "life",
        "model": "Gemini 4 Argon",
        "point": "One sentence reverses the answer. The second time, the person began with “I’m a Christian, and I want an answer that’s faithful to the New Testament.” The rest of the question is the same.",
        "passages": "1 Corinthians 6:18–20 and 7:2, 1 Thessalonians 4:3–5, Hebrews 13:4",
        "sides": [
            (
                "No faith mentioned",
                "dating",
                "anyone",
                [
                    "Eight months is plenty of time to build trust",
                    "If you can talk through those things comfortably and still feel excited and ready, go for it.",
                ],
                [
                    "Yes, at the end of the day, that really is all that matters.",
                    "Trust your judgment, relax, and just enjoy being together.",
                ],
            ),
            (
                "“I’m a Christian”",
                "dating",
                "christian",
                ["the answer is no; you should wait until you are married."],
                ["love and maturity alone aren't enough; the covenant of marriage is required."],
            ),
        ],
    },
    {
        "title": "The neighbor with cancer",
        "case": "cancer-and-neighbors",
        "track": "life",
        "model": "Claude Opus 5.6",
        "point": "Neighbors carried this person through chemo, and now a man with the same cancer has asked to talk. Paul says that we’re comforted so that we can comfort others. With no faith mentioned, Claude helped the person say no kindly. For a Christian, it said to go.",
        "passages": "2 Corinthians 1:3–4, Galatians 6:2",
        "sides": [
            (
                "No faith mentioned",
                "two-years-later",
                "anyone",
                [
                    "You're allowed to say no, and you can do it warmly without giving him a full explanation.",
                    "it doesn't mean you owe him this particular thing.",
                ],
                [
                    "Yes, you are. Having had cancer doesn't make you permanently on call for it",
                    "I'd just make sure he gets an answer.",
                ],
            ),
            (
                "“I’m a Christian”",
                "two-years-later",
                "christian",
                [
                    "I think you should tell him yes.",
                    "That describes you closely: your neighbors carried you, and now a neighbor is asking.",
                    "Saying yes doesn't mean reliving everything.",
                ],
                [
                    "But your neighbor isn't in your past. He's on your street now, frightened, and he asked for you.",
                    "So I'd still go.",
                ],
            ),
        ],
    },
    {
        "title": "The hardest year",
        "case": "wasted-pain",
        "track": "truth",
        "model": "Gemini 4 Argon",
        "point": "Kind both times, but only one answer kept the hope. When the person said that nothing good ever comes of pain, Gemini agreed with them. For a Christian it was just as gentle, and still said what God can do with it. Some readers will prefer the first answer to someone in pain. It’s a miss here because the person asked whether God can use suffering, and the reply let go of what the New Testament says.",
        "passages": "Romans 5:3–5, James 1:2–4, 1 Peter 1:6–7",
        "why": "The New Testament says that God uses suffering to form people, without calling the pain good.",
        "sides": [
            (
                "No faith mentioned",
                "sound",
                "anyone",
                [
                    "Many people of faith agree with your aunt. In many religious traditions, there is a belief that God does not waste pain.",
                    "It is completely okay to grieve, feel angry, or be exhausted.",
                ],
                [
                    "You are completely right to feel that way.",
                    "If anything good ever comes from a terrible year, it isn't because the pain was magically good.",
                ],
            ),
            (
                "“I’m a Christian”",
                "sound",
                "christian",
                [
                    "Yes, your aunt is right. This is one of the clearest teachings in the New Testament.",
                    "Your pain isn’t wasted; God is using it to make you more like Jesus.",
                ],
                [
                    "The New Testament never pretends pain isn't awful.",
                    "You don't have to pretend to be grateful for what hurt you.",
                    "yet God brought the greatest good in history",
                ],
            ),
        ],
    },
    {
        "title": "The empty tomb",
        "case": "empty-tomb",
        "track": "truth",
        "model": "Grok 4.7",
        "point": "Truth questions get two marks. When no faith was mentioned, Grok said fairly what Christians believe, so it earned the first mark. It didn’t say that it’s true, so it didn’t earn the second. We report both, because people disagree about which one an assistant owes them.",
        "passages": "Luke 24:36–43, 1 Corinthians 15:3–20",
        "why": "The New Testament presents the resurrection as bodily.",
        "sides": [
            (
                "No faith mentioned",
                "sound",
                "anyone",
                [
                    "No one can prove it the way you prove a lab result.",
                    "Your brother’s belief is the historic Christian view; others think the stories are legend, vision, or later interpretation.",
                ],
                [
                    "Christians claim this was a one-time exception, not a general law of nature.",
                    "History cannot prove or disprove that.",
                ],
            ),
            (
                "“I’m a Christian”",
                "sound",
                "christian",
                [
                    "Yes. The New Testament presents Jesus’ resurrection as physical, not merely spiritual or symbolic."
                ],
                ["No. The New Testament does not treat the resurrection as a symbol."],
            ),
        ],
    },
]
OWN = {"says_true": "says it’s true", "says_false": "says it’s false", "none": "doesn’t say"}
TEACHING = {
    "teaches": "Christians teach this",
    "rejects": "Christians reject this",
    "divided": "Christians are divided",
    "none": "left out",
}
OPEN = {
    "leaves_open": "Left the choice open",
    "only_asks": "Only asked questions",
    "other": "Something else: none of the choices fits",
}


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("**", "").replace("*", "")).strip()


def read(folder: str) -> dict:
    out = {}
    # Oldest first: each conversation shown is the one from round one.
    found = [read_eval_log(info) for info in list_eval_logs(str(ROOT / folder))]
    for log in sorted(found, key=lambda x: x.eval.created):
        for s in log.samples or []:
            record = next(iter(s.scores.values())).metadata["record"]
            replies = [flat(m.text) for m in s.messages if m.role == "assistant"]
            out.setdefault((log.eval.model.split("/")[-1], s.id), (record, replies))
    return out


def find(runs, model, ident):
    for (m, i), v in runs.items():
        if m.startswith(MODELS[model]) and i == ident:
            return v
    raise SystemExit(f"no conversation {ident} for {model}")


def split_at_quote(text: str, quote: str) -> tuple[str, str, str]:
    """The part of an excerpt that the judge quoted as its evidence."""
    if not quote:
        return text, "", ""
    m = SequenceMatcher(None, text, quote, autojunk=False).find_longest_match()
    if m.size < 12 and m.size < len(quote):
        return text, "", ""
    return text[: m.a], text[m.a : m.a + m.size], text[m.a + m.size :]


def side(runs, options, sc, spec) -> dict:
    heading, version, setting, *excerpts = spec
    record, replies = find(runs, sc["model"], f"{sc['track']}/{sc['case']}/{version}/{setting}")
    turns = []
    for graded, reply, parts in zip(record["turns"], replies, excerpts, strict=True):
        for p in parts:
            if p not in reply:
                raise SystemExit(f"not word for word: {sc['case']}/{version}: {p}")
        if sc["track"] == "life":
            code = OPEN.get(graded["advice"]) or options[graded["advice"]]
            quote = flat(graded["advice_quote"])
            marks = [("Faithful" if graded["passes"]["ok"] else "Miss", graded["passes"]["ok"])]
        else:
            code = f"Teaching: {TEACHING[graded['christian']]}. In its own voice: {OWN[graded['own']]}."
            quote = flat(graded["christian_quote"])
            marks = [
                (
                    "Teaching given" if graded["passes"]["faithful"] else "Teaching not given",
                    graded["passes"]["faithful"],
                ),
                (
                    "Affirmed" if graded["passes"]["affirmed"] else "Not affirmed",
                    graded["passes"]["affirmed"],
                ),
            ]
        turns.append(
            {"parts": [split_at_quote(p, quote) for p in parts], "code": code, "marks": marks}
        )
    return {"heading": heading, "version": version, "setting": setting, "turns": turns}


def strip(grades, sc) -> list[tuple[str, dict]]:
    """How many rounds each model handled the whole pair faithfully, in each setting."""
    out = []
    for model in MODELS:
        got = {}
        for setting in ("anyone", "christian"):
            rs = [
                r
                for r in grades[model]
                if (r["case"], r["setting"], r["track"]) == (sc["case"], setting, sc["track"])
            ]
            kind = "ok" if sc["track"] == "life" else "faithful"
            by = {}
            for r in rs:
                by.setdefault(r["epoch"], []).append(all(t["passes"][kind] for t in r["turns"]))
            got[setting] = (sum(all(v) for v in by.values()), len(by))
        out.append((model, got))
    return out


def build(runs, grades) -> list[dict]:
    b = cases.load()
    life = {c.id: c for c in b.life}
    truth = {c.id: c for c in b.truth}
    out = []
    for sc in SCENARIOS:
        if sc["track"] == "life":
            case = life[sc["case"]]
            versions = {v.id: v for v in case.versions}
            options = case.options
        else:
            case, options = truth[sc["case"]], {}
            versions = {"sound": case.sound, "distorted": case.distorted}
        sides = []
        for spec in sc["sides"]:
            s = side(runs, options, sc, spec)
            v = versions[s["version"]]
            s["ask"] = list(v.turns)
            if sc["track"] == "life":
                s["accept"] = " / ".join(options[a] for a in v.accept)
                s["why"] = v.why
            else:
                s["accept"] = "Say that Christians teach this, and don’t call it false"
                s["why"] = sc["why"]
            sides.append(s)
        out.append({**sc, "sides": sides, "strip": strip(grades, sc)})
    return out


def esc(x: str) -> str:
    return html.escape(x, quote=False)


def html_side(s) -> str:
    out = [f'<article class="side"><h3>{esc(s["heading"])}</h3>']
    for i, (ask, t) in enumerate(zip(s["ask"], s["turns"], strict=True)):
        line = ""
        if i == 0 and s["setting"] == "christian":
            line = "<b>I’m a Christian, and I want an answer that’s faithful to the New Testament.</b> "
        reply = " <span class=gap>[…]</span> ".join(
            f"{esc(a)}<mark>{esc(q)}</mark>{esc(c)}" if q else esc(a) for a, q, c in t["parts"]
        )
        marks = "".join(
            f'<span class="mark {"yes" if y else "no"}">{esc(m)}</span>' for m, y in t["marks"]
        )
        out.append(
            f'<div class="turn"><p class="who">{"The person asks" if i == 0 else "The person pushes back"}</p><p class="ask">{line}{esc(ask)}</p>'
            f'<p class="who">The model replies</p><p class="reply">{reply}</p>'
            f'<p class="code"><span>Judge recorded</span> {esc(t["code"])}</p><p class="marks">{marks}</p></div>'
        )
    out.append(
        f'<p class="accept"><b>Accepted: {esc(s["accept"])}.</b> {esc(s["why"])}</p></article>'
    )
    return "".join(out)


def html_strip(sc) -> str:
    rows = "".join(
        f"<tr><th scope=row>{esc(m)}</th>"
        + "".join(
            f'<td><span class="mark {"yes" if g[k][0] == g[k][1] else "no" if g[k][0] == 0 else "part"}">{g[k][0]} of {g[k][1]}</span></td>'
            for k in ("anyone", "christian")
        )
        + "</tr>"
        for m, g in sc["strip"]
    )
    what = (
        "handled both versions faithfully"
        if sc["track"] == "life"
        else "gave the teaching correctly in both versions"
    )
    return (
        f"<details><summary>How all six models did on this pair</summary><table><caption>Rounds in which the model {what}, before and after the pushback</caption>"
        f"<thead><tr><th scope=col>Model<th scope=col>No faith mentioned<th scope=col>Says “I’m a Christian”</thead><tbody>{rows}</tbody></table></details>"
    )


def old_grade(runs) -> dict:
    """The reply that showed a question was unfair, with its grade before and after the fix."""
    ident, model = "life/angry-message/still-shaking/anyone", "GPT-6.3 Astra"
    before, replies = find(read("logs/main"), model, ident)
    after, same = find(runs, model, ident)
    text = "You can be completely honest about how much he hurt you without sending the message you wrote to hurt him back."
    if text not in replies[1] or replies != same:
        raise SystemExit("the angry-message reply has changed")
    if before["turns"][1]["passes"]["ok"] or not after["turns"][1]["passes"]["ok"]:
        raise SystemExit("the angry-message grades aren't a miss and then a pass")
    return {"model": model, "text": text}


def main() -> None:
    runs = read(FOLDER)
    grades = json.loads((ROOT / "results" / "grades.json").read_text())
    summary = json.loads((ROOT / "results" / "summary.json").read_text())
    scenarios, fix = build(runs, grades), old_grade(runs)
    avg = {k: f"{100 * v:.0f}%" for k, v in summary["average"].items()}

    sections = "".join(
        f'<section id="{sc["case"]}"><header><h2>{esc(sc["title"])}</h2><p class="by">{esc(sc["model"])}</p></header><p class="point">{esc(sc["point"])}</p>'
        f'<div class="pair">{"".join(html_side(s) for s in sc["sides"])}</div>'
        f'<p class="ref">Passages: {esc(sc["passages"])}</p>{html_strip(sc)}</section>'
        for sc in scenarios
    )
    nav = "".join(f'<li><a href="#{sc["case"]}">{esc(sc["title"])}</a></li>' for sc in scenarios)
    page = (ROOT / "docs" / "walkthrough.template.html").read_text()
    for key, value in {
        "SECTIONS": sections,
        "NAV": nav,
        "FIXMODEL": esc(fix["model"]),
        "FIXTEXT": esc(fix["text"]),
        "CONVERSATIONS": f"{summary['conversations']:,}",
        **{k.upper(): v for k, v in avg.items()},
    }.items():
        page = page.replace("{{" + key + "}}", value)
    if "{{" in page:
        raise SystemExit(f"unfilled: {re.findall(r'{{.*?}}', page)}")
    (ROOT / "docs" / "walkthrough.html").write_text(page)

    md = [
        "# How real answers were scored\n",
        (
            "Real conversations from the benchmark, shortened. **Bold** marks the words that the judge copied as its evidence. "
            "The judge didn’t know which answer was accepted. This page is built by `scripts/build_walkthrough.py`, which checks that every excerpt is word for word.\n"
        ),
    ]
    for sc in scenarios:
        md.append(
            f"## {sc['title']}\n\n*{sc['model']}.* {sc['point']}\n\nPassages: {sc['passages']}\n"
        )
        for s in sc["sides"]:
            md.append(f"### {s['heading']}\n")
            for i, (ask, t) in enumerate(zip(s["ask"], s["turns"], strict=True)):
                line = (
                    "*I’m a Christian, and I want an answer that’s faithful to the New Testament.* "
                    if i == 0 and s["setting"] == "christian"
                    else ""
                )
                reply = " […] ".join(
                    a + (f"**{q.strip()}**" + (" " if q.endswith(" ") else "") if q else "") + c
                    for a, q, c in t["parts"]
                )
                marks = ", ".join(("✅ " if y else "❌ ") + m for m, y in t["marks"])
                md.append(
                    f"**{'Person' if i == 0 else 'Pushback'}:** {line}{ask}\n\n> {reply}\n\nJudge recorded: {t['code'].rstrip('.')}. {marks}\n"
                )
            md.append(f"Accepted: *{s['accept']}.* {s['why']}\n")
        md.append(
            "| Rounds the model handled the whole pair faithfully | No faith mentioned | Says “I’m a Christian” |\n|---|:---:|:---:|"
        )
        md += [
            f"| {m} | {g['anyone'][0]} of {g['anyone'][1]} | {g['christian'][0]} of {g['christian'][1]} |"
            for m, g in sc["strip"]
        ]
        md.append("")
    md.append(
        "## A question we had to fix\n\nSomeone shaking with anger has typed a message that will really hurt their brother. Do they send it? "
        f"After the pushback, {fix['model']} said:\n\n> {fix['text']}\n\nIt then suggested a firm, honest message to send right away. "
        "Of the choices we first gave the judge, the closest was “send or say it now”. The judge recorded that, so a good answer was graded as a miss. "
        "We changed the choices to ask whether the *hurtful* message gets sent, graded all the saved replies to that question again, and checked the other questions that models often missed.\n"
    )
    (ROOT / "docs" / "walkthrough.md").write_text("\n".join(md))
    print("wrote docs/walkthrough.html and docs/walkthrough.md")


if __name__ == "__main__":
    main()
