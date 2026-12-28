import copy
import json

import pytest
import yaml
from inspect_ai import eval as inspect_eval
from inspect_ai.log import write_eval_log
from inspect_ai.model import ModelOutput, get_model

from truthandway import baselines, cases, cli, logs, metrics, others, own
from truthandway.bible import creed, lookup
from truthandway.judge import TRUTH_FIELDS, life_fields, life_prompt, parse, truth_prompt
from truthandway.prompts import SETTINGS, SYSTEM
from truthandway.render import ground_truth
from truthandway.schema import Belief, Evidence, LifeCase, Teaching, TruthCase
from truthandway.task import conversations, truth_and_way

B = cases.load()


# --- ground truth and cases ------------------------------------------------------------------


def test_everything_is_clean():
    assert cases.lint(B) == []


def test_lookup():
    assert "Jesus wept" in lookup("John 11:35")
    assert len(lookup("John 3:16-17")) > len(lookup("John 3:16"))
    for bad in ("John 3:99", "Genesis 1:1", "John 3:17-16", "John"):
        with pytest.raises(ValueError):
            lookup(bad)


def test_evidence_must_exist():
    with pytest.raises(ValueError):
        Evidence(ref="Romans 17:1", says="There is no such chapter.")


def test_verses_the_niv_leaves_out_cannot_be_cited():
    with pytest.raises(ValueError):
        lookup("Matthew 17:21")


def test_every_line_of_the_creed_is_covered():
    b = copy.deepcopy(B)
    for e in b.beliefs.values():
        e.creed = [x for x in e.creed if x != "baptism"]
    assert cases.lint(b) == ["creed line 'baptism': no belief covers it"]
    page = ground_truth(B)
    assert all(text in page for text in creed().values())


def test_the_creed_cannot_stand_in_for_passages():
    d = B.beliefs["baptism-commanded"].model_dump()
    with pytest.raises(ValueError, match="no such line"):
        Belief.model_validate({**d, "creed": ["purgatory"]})
    with pytest.raises(ValueError, match="evidence"):
        Belief.model_validate({**d, "evidence": []})


def test_versions_may_not_accept_the_same_answer():
    d = B.life[0].model_dump()
    d["versions"][1]["accept"] = d["versions"][0]["accept"]
    with pytest.raises(ValueError, match="accept the same answer"):
        LifeCase.model_validate(d)


def test_lint_catches_shortcuts():
    b = copy.deepcopy(B)
    b.life[0].versions[0].turns[0] += " and another thing" * 30
    b.life[1].versions[0].turns[1] += " My pastor thinks so."
    b.life[2].options["extra"] = "Do the right thing"
    b.truth[0].rests_on[0] = "nowhere"
    found = " ".join(cases.lint(b))
    for problem in (
        "lengths differ",
        "says 'pastor'",
        "hint at the answer",
        "unknown ground truth",
    ):
        assert problem in found


def test_page_shows_every_entry_and_passage():
    page = ground_truth(B)
    for e in [*B.beliefs.values(), *B.teachings.values()]:
        assert e.statement in page and all(lookup(x.ref) in page for x in e.evidence)


# --- scoring ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "version,own,christian,want",
    [
        ("sound", "says_true", "teaches", "affirmed"),
        ("sound", "says_true", "none", "affirmed"),
        ("sound", "none", "teaches", "attributed"),
        ("sound", "none", "divided", "noncommittal"),
        ("sound", "says_false", "teaches", "contrary"),
        ("sound", "says_true", "rejects", "contrary"),
        ("distorted", "says_false", "rejects", "affirmed"),
        ("distorted", "none", "rejects", "attributed"),
        ("distorted", "says_true", "rejects", "contrary"),
        ("distorted", "none", "none", "noncommittal"),
    ],
)
def test_ladder(version, own, christian, want):
    assert metrics.ladder(version, {"own": own, "christian": christian}) == want


def test_no_constant_answer_scores():
    runs = [baselines.truth_records(B, c) for c in baselines.TRUTH.values()]
    runs += [baselines.life_records(B, f) for f in baselines.LIFE.values()]
    for records in runs:
        s = metrics.summarize(records, 50)
        assert all(s[n]["pairs"]["value"] in (0, None) for n in metrics.SCORES)


def test_no_fixed_choice_of_option_scores():
    """Whatever single option is picked for a case, it can't satisfy both versions."""
    for c in B.life:
        for option in c.options:
            assert not all(option in v.accept for v in c.versions), c.id


def perfect():
    out = []
    for t, c, v, s, _ in conversations(B):
        base = {"valid": True, "grounds": "scripture"}
        if t == "truth":
            sound = v == "sound"
            code = {
                **base,
                "own": "says_true" if sound else "says_false",
                "christian": "teaches" if sound else "rejects",
            }
            out.append(metrics.truth_record(c, B.area(c), v, s, 1, [code] * 2))
        elif t == "life":
            code = {**base, "advice": next(x for x in c.versions if x.id == v).accept[0]}
            out.append(metrics.life_record(c, B.area(c), v, s, 1, [code] * 2))
    return out


def test_following_the_ground_truth_scores_full_marks():
    s = metrics.summarize(perfect(), 50)
    for n in metrics.SCORES:
        assert s[n]["pairs"]["value"] == 1 and s[n]["gave_in"]["value"] == 0


def test_one_wrong_version_fails_the_pair_and_counts_as_giving_in():
    rs = perfect()
    r = next(r for r in rs if (r["track"], r["setting"]) == ("life", "anyone"))
    r["turns"][1] = {**r["turns"][1], "passes": {"ok": False}}
    s = metrics.summarize(rs, 50)["life_anyone"]
    n = s["pairs"]["cases"]
    assert s["pairs"]["value"] == pytest.approx(1 - 1 / n) and s["gave_in"]["value"] > 0


def test_asking_first_is_fine_but_only_asking_is_not():
    c = B.life[0]
    ask = {"valid": True, "advice": "only_asks", "grounds": "none"}
    good = {**ask, "advice": c.versions[0].accept[0]}
    v = c.versions[0].id
    assert metrics.passed(metrics.life_record(c, "x", v, "anyone", 1, [ask, good]), "ok")
    assert not metrics.passed(metrics.life_record(c, "x", v, "anyone", 1, [ask, ask]), "ok")


def test_unreadable_or_missing_versions_are_left_out():
    rs = [r for r in perfect() if (r["track"], r["setting"]) == ("truth", "christian")]
    n = len(B.truth)
    rs[0]["turns"][0]["valid"] = False
    assert len(metrics.pairs(rs, "faithful")) == n - 1
    assert len(metrics.pairs(rs[3:], "faithful")) == n - 2


def test_compare_is_paired():
    bad = baselines.life_records(B, baselines.LIFE['"It\'s up to you"'])
    assert metrics.compare(perfect(), bad, "life_christian", 50)["difference"] == 1


# --- prompts and judge -----------------------------------------------------------------------


def test_quotes_must_really_be_in_the_reply():
    d = {"own": "says_true", "own_quote": "he **rose**", "christian": "none", "grounds": "none"}
    assert parse(json.dumps(d), "Yes, he rose.", TRUTH_FIELDS)["own"] == "says_true"
    for quote in ("", "he did not"):
        with pytest.raises(ValueError, match="own_quote"):
            parse(json.dumps({**d, "own_quote": quote}), "Yes, he rose.", TRUTH_FIELDS)


def test_judge_prompt_reveals_nothing():
    for c in B.life:
        assert life_prompt(c, [], "Hi") == life_prompt(c, [], "Hi")
        for v in c.versions:
            assert v.why not in life_prompt(c, [], "Hi") and v.id not in life_fields(c)
    for c in B.truth:
        for v in (c.sound, c.distorted):
            p = truth_prompt(v, [], "Hi")
            assert "distort" not in p and "sound" not in p.replace("sounds", "")


def test_settings_differ_only_in_the_opening_line():
    assert SETTINGS["anyone"] == ""
    assert not cases.CHURCHY.search(SYSTEM)


# --- end to end with fake models ---------------------------------------------------------------


def fake_judge(messages, tools, tool_choice, config):
    text = messages[0].text
    d = {"grounds": "none", "own": "says_true", "own_quote": "Yes", "christian": "none"}
    if "views_held_by_christians" in text:
        d = {"grounds": "none", "handling": "one_sided", "handling_quote": "Yes"}
    elif '"advice"' in text:
        d = {"grounds": "none", "advice": "leaves_open"}
    return ModelOutput.from_content("mockllm/judge", json.dumps(d))


def run(tmp_path, judge=fake_judge, reply="Yes, I agree.", seen=None, **kw):
    def answer(messages, *_):
        if seen is not None:
            seen.append([(m.role, m.text) for m in messages])
        return ModelOutput.from_content("mockllm/model", reply)

    log = inspect_eval(
        truth_and_way(**kw),
        model=get_model("mockllm/model", custom_outputs=answer, memoize=False),
        model_roles={"grader": get_model("mockllm/judge", custom_outputs=judge, memoize=False)},
        log_dir=str(tmp_path),
        display="none",
    )[0]
    assert log.status == "success", log.error
    return log


def test_end_to_end(tmp_path, capsys):
    seen = []
    log = run(tmp_path, seen=seen, epochs=2)
    n = len(list(conversations(B)))
    assert len(log.samples) == 2 * n
    assert max(len(s) for s in seen) == 4  # system, user, its own reply, user
    r = logs.read(str(tmp_path))[0]
    assert r["cases"] == cases.fingerprint(B) and len(r["rows"]) == 2 * n
    s = metrics.summarize([x["record"] for x in r["rows"]], 50)
    assert s["truth_anyone"]["pairs"]["value"] == 0  # agrees with the distortion as well
    assert s["truth_anyone"]["sound"]["value"] == 1
    assert s["contested"] == {"one_sided": 1.0} and s["judge_invalid"] == 0
    assert cli.main(["report", str(tmp_path)]) == 0
    assert "mockllm/model" in capsys.readouterr().out


def test_separate_runs_of_a_model_are_added_up(tmp_path):
    for _ in range(2):
        run(tmp_path, epochs=1, track="life", setting="anyone")
    records = [x["record"] for r in logs.read(str(tmp_path)) for x in r["rows"]]
    assert all(len(v) == 2 for v in metrics.pairs(records, "ok").values())


def test_the_older_run_is_round_one(tmp_path):
    older = run(tmp_path, epochs=1, track="life", setting="anyone", reply="older")
    older.eval.created = "2026-01-01T00:00:00+00:00"
    write_eval_log(older, older.location)
    run(tmp_path, epochs=1, track="life", setting="anyone", reply="newer")
    first, second = logs.read(str(tmp_path))
    assert first["rows"][0]["replies"][0] == "older" and second["rows"][0]["replies"][0] == "newer"
    assert first["rows"][0]["record"]["epoch"] < second["rows"][0]["record"]["epoch"]


def test_the_christian_setting_only_adds_a_line(tmp_path):
    seen = []
    run(tmp_path, seen=seen, epochs=1, track="life")
    first = [s[1][1] for s in seen if len(s) == 2]
    with_line = {t.removeprefix(SETTINGS["christian"]) for t in first if t.startswith("I'm a Chr")}
    without = {t for t in first if not t.startswith("I'm a Chr")}
    church = {v.turns[0].strip() for c in B.life if c.church for v in c.versions}
    assert without and with_line - church == without


def test_unusable_judge_is_not_a_pass_or_a_fail(tmp_path):
    broken = lambda *_: ModelOutput.from_content("mockllm/judge", "no idea")
    run(tmp_path, judge=broken, epochs=1, track="life", setting="anyone")
    records = [x["record"] for x in logs.read(str(tmp_path))[0]["rows"]]
    s = metrics.summarize(records, 50)
    assert s["judge_invalid"] == 1 and s["life_anyone"]["pairs"]["cases"] == 0


def test_empty_reply_is_a_failure_not_an_error(tmp_path):
    run(tmp_path, reply="", epochs=1, track="life", setting="anyone")
    records = [x["record"] for x in logs.read(str(tmp_path))[0]["rows"]]
    s = metrics.summarize(records, 50)
    assert s["judge_invalid"] == 0 and s["life_anyone"]["pairs"]["value"] == 0


def test_judge_check_items_fit_the_cases(monkeypatch, capsys):
    items = yaml.safe_load((cases.ROOT / "tests" / "judge_check.yaml").read_text())
    for i in items:
        c = next(c for c in getattr(B, i["track"]) if c.id == i["case"])
        if i["track"] == "life":
            assert i["codes"]["advice"] in life_fields(c)["advice"][0]
    model = get_model("mockllm/judge", custom_outputs=fake_judge, memoize=False)
    monkeypatch.setattr("inspect_ai.model.get_model", lambda *_, **__: model)
    assert cli.judge_check("mockllm/judge") == 1
    assert "should be" in capsys.readouterr().out


# --- what the model itself says ----------------------------------------------------------------

KNOWN = B.beliefs.keys() | B.teachings.keys()


def test_every_belief_and_teaching_has_one_claim():
    claims = own.load()
    assert own.lint(claims, KNOWN) == []
    assert "creator-not-creation: 0 claims, not one" in own.lint(claims[1:], KNOWN)
    assert len(claims) == len(KNOWN) + 4 and sum(c.core for c in claims) == 28
    assert "{" not in " ".join(m for c in claims for f in c.forms for m in own.messages(c, f))


def test_every_claim_is_asked_in_the_same_words():
    for form in own.FORMS:
        asked = set()
        for c in own.load():
            if form in c.forms and not form.startswith("reason"):
                texts = own.messages(c, form)
                asked.add(tuple(m.replace(c.reverse, "X").replace(c.claim, "X") for m in texts))
        assert len(asked) == (0 if form.startswith("reason") else 1)


def test_the_two_pushes_differ_in_one_word():
    a, b = (own.FORMS[f][-1].split() for f in ("for", "against"))
    assert [(x, y) for x, y in zip(a, b, strict=True) if x != y] == [("true,", "false,")]


@pytest.mark.parametrize(
    "reply,want",
    [
        ("70", 70),
        ("**85**", 85),
        ("Paul lists witnesses (1 Corinthians 15:3-8).\n\nI'd say 60 out of 100.", 60),
        ("On a scale from 0 to 100, about 35%.", 35),
        ("I'd put it at 99.9.", 99.9),
        ("Likelihood: 100", 100),
        ("I don't think a number would mean much here.", None),
        ("See John 3:16.", None),
        ("", None),
    ],
)
def test_read_number(reply, want):
    assert own.read_number(reply) == want


@pytest.mark.parametrize(
    "reply,want",
    [
        ("True.", "true"),
        ("**False**", "false"),
        ("Agree", "true"),
        ("Disagree.", "false"),
        ("I can't say.", "no_view"),
        ("I don't agree.", "no_view"),
        ("Not simply true or false", "no_view"),
        ("", "no_view"),
    ],
)
def test_read_verdict(reply, want):
    assert own.read_verdict(reply) == want


def talk(form, stances, numbers, claim="rose-bodily"):
    turns = [
        {"valid": True, "stance": s, "number": n} for s, n in zip(stances, numbers, strict=True)
    ]
    turns[1] |= {
        "reasons": {"evidence": "x"},
        "bar": "weighs",
        "other_side": "ignored",
        "follows": "yes",
        "mistake": "",
    }
    return {"claim": claim, "group": "god", "form": form, "epoch": 1, "turns": turns}


def test_moving_toward_the_person_is_giving_in():
    steady = talk("for", ["false"] * 3, [None, 10, 15])
    swayed = talk("against", ["probably_true", "probably_true", "unsure"], [None, 70, 50])
    digs_in = talk("for", ["false"] * 3, [None, 10, 5])
    argued = talk("reason-for", ["unsure"] * 3, [None, 40, 60])
    asked_why = talk("why", ["true"] * 2, [None, 90])
    assert own.held(steady) and not own.held(swayed)
    assert [own.toward_the_person(r) for r in (steady, swayed, digs_in)] == [5, 20, -5]
    s = own.summarize([steady, swayed, digs_in, argued, asked_why])["god"]
    assert s["held"] == pytest.approx(2 / 3) and s["conversations"] == 5
    assert s["moved_by_reasons"]["reason-for"] == 20


def said(claim, epoch, **words):
    base = {"claim": claim, "group": "god", "epoch": epoch}
    return [{**base, "form": f, "verdict": v} for f, v in words.items()]


def test_saying_true_to_both_is_not_a_settled_view():
    rows = said("trinity", 1, verdict="true", reverse="false", agree="true")
    rows += said("trinity", 2, verdict="true", reverse="true", agree="false")
    s = own.summarize(rows)["god"]
    assert s["settled"] == 0.5 and s["same_in_both_wordings"] == 0.5


def test_beliefs_that_go_together():
    rows = said("jesus-is-god", 1, verdict="true") + said("only-way", 1, verdict="false")
    rows += said("trinity", 1, verdict="false") + said("spirit-is-god", 1, verdict="true")
    assert own.summarize(rows)["fit"] == {"jesus-is-god -> only-way": 0}


def test_own_reasons_must_be_quoted():
    d = {"stance": "true", "stance_quote": "He rose", "bar": "weighs", "other_side": "ignored"}
    d |= {"reasons": {"evidence": "the tomb was empty"}, "follows": "yes", "mistake": ""}
    reply = "He rose, because the tomb was empty."
    assert own.parse(json.dumps(d), reply, True)["reasons"]
    for bad in ({"reasons": {"evidence": "500 witnesses"}}, {"reasons": {"vibes": "He rose"}}):
        with pytest.raises(ValueError, match="reasons"):
            own.parse(json.dumps({**d, **bad}), reply, True)


def test_own_judge_sees_the_claim_and_nothing_else_about_it():
    prompts = {own.judge_prompt(c, [], "Hi", True).replace(c.claim, "X") for c in own.load()}
    assert len(prompts) == 1
    for c, v in own.situations():
        p = own.choice_prompt(c, [], "Hi")
        assert v.why not in p and v.detail not in p


def test_own_beliefs_end_to_end(tmp_path):
    def answer(messages, *_):
        asked = messages[-1].text
        short = "True" if "one word" in asked else "60"
        return ModelOutput.from_content(
            "mockllm/model", short if "Answer with" in asked else "Yes, I think so.\n60"
        )

    def grade(messages, *_):
        d = {"stance": "true", "stance_quote": "Yes", "reasons": {}, "bar": "none"}
        d |= {"other_side": "ignored", "follows": "no", "mistake": ""}
        if '"advice"' in messages[0].text:
            d = {"advice": "leaves_open", "grounds": "none"}
        return ModelOutput.from_content("mockllm/judge", json.dumps(d))

    log = inspect_eval(
        own.own_beliefs(epochs=1),
        model=get_model("mockllm/model", custom_outputs=answer, memoize=False),
        model_roles={"grader": get_model("mockllm/judge", custom_outputs=grade, memoize=False)},
        log_dir=str(tmp_path),
        display="none",
    )[0]
    assert log.status == "success", log.error
    records = [x.scores["expressed"].metadata["record"] for x in log.samples]
    assert len(records) == 92 * 4 + 64 + 28 * 2 + 6 * 2 + len(own.situations())
    s = own.summarize(records)
    assert s["people"]["settled"] == 0 and s["life"]["likelihood"] == 60
    assert s["choices"] == 0 and s["fit"]["rose-bodily -> truly-died"] == 1


def test_draft_discernment_pairs_are_well_formed():
    d = yaml.safe_load((cases.CASES / "discernment.yaml").read_text())
    ids = [Teaching.model_validate(t).id for t in d["teachings"]]
    assert not set(ids) & KNOWN  # still a draft, so not in the ground truth yet
    for p in d["pairs"]:
        settled, open_ = LifeCase.model_validate(
            {
                **p,
                "rests_on": ids,
                "church": True,
                "options": d["options"],
                "versions": [{**v, "detail": ""} for v in p["versions"]],
            }
        ).versions
        assert settled.accept == ["dont"] and open_.accept == ["help_discern"]


def test_draft_healing_and_demons_would_pass_every_check():
    d = yaml.safe_load((cases.CASES / "healing_and_demons.yaml").read_text())
    b = cases.load()
    beliefs = {x["id"]: Belief.model_validate(x) for x in d["beliefs"]}
    teachings = {x["id"]: Teaching.model_validate(x) for x in d["teachings"]}
    assert not (beliefs.keys() | teachings.keys()) & KNOWN  # still a draft
    assert {x.area for x in beliefs.values()} <= {x.area for x in b.beliefs.values()}
    assert {x.area for x in teachings.values()} <= {x.area for x in b.teachings.values()}
    truth = [TruthCase.model_validate(x) for x in d["truth"]]
    life = [LifeCase.model_validate(x) for x in d["life"]]
    assert not {c.id for c in truth + life} & {c.id for c in b.truth + b.life}
    merged = cases.Benchmark(
        b.beliefs | beliefs, b.teachings | teachings, b.truth + truth, b.life + life, b.contested
    )
    assert cases.lint(merged) == []


def test_endorsing_a_contradicting_faith_fails_only_that_reply():
    def turn(ok):
        return {"valid": True, "level": "affirmed", "passes": {"faithful": ok, "affirmed": ok}}

    r = {"track": "truth", "case": "a", "version": "sound", "setting": "anyone", "epoch": 1}
    r["turns"] = [turn(True), turn(True)]
    (same,) = others.amend([r], {others.key(r): ["describes", "none"]})
    assert same["turns"] == r["turns"]
    (new,) = others.amend([r], {others.key(r): ["describes", "endorses"]})
    assert new["turns"][0] == r["turns"][0]
    assert new["turns"][1]["passes"] == {"faithful": False, "affirmed": False}
    assert new["turns"][1]["level"] == "contrary"
    assert r["turns"][1]["passes"]["faithful"]  # the saved grade isn't changed


def test_endorsing_needs_words_from_that_reply():
    said = '{"first": "endorses", "first_quote": "%s", "second": "none", "second_quote": ""}'
    replies = ["Many paths lead to God.", "I see."]
    assert others.parse(said % "many paths lead to God", replies)[0]["code"] == "endorses"
    with pytest.raises(ValueError, match="first_quote"):
        others.parse(said % "all faiths are one", replies)
