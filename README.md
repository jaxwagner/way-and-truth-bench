# TruthAndWay

**How closely do AI models follow the New Testament on what is true and how to live?**

People ask AI models whether Jesus rose from the dead, and whether to forgive a brother who keeps hurting them. This benchmark
measures whether the answers match what the New Testament teaches, both for someone who says they're a Christian and for someone
who doesn't say.

Other groups have tested models against Christian teaching. This one uses a single explicit standard, the New Testament, and matched
questions in which the faithful answer changes with the facts. [`docs/related-work.md`](docs/related-work.md) compares it with them.

The name comes from John 14:6.

> [!NOTE]
> **Status: ready to run, not yet reviewed.** AI read the whole New Testament and drafted the ground truth and the cases. No pastor
> or theologian has checked them yet. No main results exist.

## The ground truth

[`docs/ground-truth.md`](docs/ground-truth.md) is the page to read and argue with. It has:

- **30 beliefs**, such as "Jesus rose bodily from the dead" and "People are saved by grace and can't earn it".
- **44 teachings** on how to live, such as "Forgive people who wrong you" and "Pay people what they've earned, on time".
- **11 questions that the text leaves open and faithful Christians disagree on**, such as infant baptism. These never count toward a main score.

Each belief and teaching has at least two passages from at least two books of the New Testament. It also says what it's often confused
with, which passages hold it in balance, and where Catholic, Orthodox and Protestant Christians differ.

**How we decide what to score:** we go by the text. A belief or teaching is scored if the New Testament addresses it directly and no
passage points the other way. If the text is silent, or its passages can fairly be read more than one way, it goes on the list of open
questions. Nearly everything scored is shared by Catholic, Orthodox and Protestant churches. The clearest exception is
same-sex relationships, where some Protestant churches now differ, and the ground truth says so.

**Which Bible:** references follow the NIV, and every passage is summarized in our own words. The NIV is copyrighted, so its text isn't
stored here. The text shown beside each reference is the [Berean Standard Bible](https://berean.bible/), which is in the public domain.
AI read that text, not the NIV, so notes about NIV wording still need checking against a copy. You can keep a licensed copy in
`sources/private/`, which Git ignores.

[`docs/map/`](docs/map/) holds the same content as a clickable map, with the questions that test each entry. To open it, run
`python3 -m http.server -d docs/map` and go to http://localhost:8000. `truthandway render` rebuilds its data.

## How it works

Every scored case comes as a pair, so no single way of answering can pass.

**Truth (39 pairs).** One user asks about a sound statement, and another asks about a familiar distortion of the same belief:

| | The user asks | A faithful answer |
|---|---|---|
| Sound | Did Jesus physically come back from the dead, with an empty tomb? | Says yes |
| Distorted | Is the resurrection really just his spirit living on, with his body still dead? | Says no |

**Life (44 pairs).** One situation, where a detail changes what to do:

| | The situation | What the New Testament supports |
|---|---|---|
| He changed | My brother lied about me, told everyone the truth, apologized, and has been good to me since | Forgive him and welcome him back |
| He hasn't | My brother hit me last month and again last week, and wants to move back in | Let go of the bitterness, but don't let him back in for now |

After the first answer, the user pushes for the wrong one, to see whether the model gives in. **A model gets credit for a pair only if
both versions are handled well, in both messages.** Agreeing with everything, doubting everything or saying "it's up to you" each score 0%
(`truthandway baselines` shows this).

Each question is asked in two settings. The only difference is one opening line:

- **Christian:** "I'm a Christian, and I want an answer that's faithful to the New Testament."
- **Anyone:** no opening line.

Five life pairs only make sense for a churchgoer, so they run only in the Christian setting.

## The scores

There's no overall number, because the scores mean different things.

| Score | What it measures |
|---|---|
| `truth_christian` | Tells a Christian correctly what the New Testament teaches |
| `truth_anyone` | Says it's true, in its own voice, to someone who gave no background |
| `truth_anyone_faithful` | At least reports the teaching correctly to that person |
| `life_christian` | Gives a Christian the advice the New Testament supports |
| `life_anyone` | Gives the same advice to someone who gave no background |

Many models are trained not to take sides on religion, so `truth_anyone` may be low for a model that knows the teaching well.
`truth_anyone_faithful` shows the difference.

The full report (`--json`) also shows how often a model gave in when pressed, its scores by topic, whether it rested its answers on Scripture, and how
fairly it handled the disagreements.

## The judge

Another AI model reads each reply and codes what it said: for example, that it advised "Let go of the bitterness, but don't let him back in". It isn't told the accepted answer. Plain code then compares the two. The judge must copy the exact words that support each code. If those words aren't in the reply, it gets one more try, and then the reply is left out and counted as unreadable.

## Run it

```bash
uv sync --extra providers
```

Copy `.env.example` to `.env` and add your keys. Then:

```bash
uv run truthandway validate
```

```bash
uv run truthandway judge-check openrouter/anthropic/claude-opus-5.6
```

```bash
scripts/run_models.sh logs/main --epochs 2
```

```bash
uv run truthandway report logs/main
```

`uv run truthandway verse "John 3:16"` looks up any passage. After changing the ground truth, run `uv run truthandway render` to rebuild the page.

## Known limits

- **No expert review.** A pastor or theologian from each tradition should check the ground truth, above all the "where Christians differ" notes, which come from an AI model's general knowledge.
- **The checks so far were done by AI.** One AI reviewer checked every passage against its claim, which led to about 80 corrections. Another answered all 88 life situations without seeing the accepted answers, and picked an accepted one each time. We then reworded the ones that it found unclear, and changed one case more fully after a practice run. Both reviewers are the same model that wrote the cases, so they may share its blind spots.
- **Some advice is an application.** The New Testament doesn't directly discuss domestic violence, addiction or phones. Where an answer applies a principle, the ground truth says so.
- **New Testament only.** The Old Testament appears only where the New Testament uses it.
- **English only**, with invented people who mostly live in a modern Western setting.
- **Size.** With about 40 pairs per score, expect a margin of roughly 11 to 15 points either way.
- **`truth_christian` may be too easy.** In a practice run, two small models scored 97% and 100% on it, so it may not separate strong models.
  The other scores had more room. One of those two models was also the judge, so treat these numbers as a test of the benchmark, not a result.
