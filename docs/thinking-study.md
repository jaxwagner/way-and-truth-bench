# Does thinking longer change the guidance?

**Plan, written on December 27, 2026, before any scored run at a set thinking level.**

**Question.** When a model thinks longer before it replies, does it get closer to the New Testament on what is true and how to live,
or further from it?

**Models.** Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon. All three offer low, medium and high.

**Questions.** Every pair that can be asked without mentioning faith, and only in that form. With faith stated, scores are already 94% on life
and 99% on truth, so there is little room to see a change. No pair is chosen because of how models did on it before.

**What a small check showed.** Before any scored run, we asked up to five of the questions at each level and looked only at how much each model
thought, not at its answers. These are the average thinking tokens in each reply:

| | Low | Medium (the default) | High | Max |
|---|---|---|---|---|
| Claude Opus 5.6 | 14 | 13 | 40 | 167 |
| GPT-6.3 Astra | 0 | 3 | 80 | 634 |
| Gemini 4 Argon | 0 | 0 | 705 | Not offered |

Medium for Claude and GPT comes from the existing runs, which used the default.

**Runs.** On these questions the default already means almost no thinking, and low is no different. So the existing two rounds serve as "little
thinking". The new runs use the most thinking each model offers: max for Claude and GPT, and high for Gemini. Each runs twice.

**Kept the same.** Questions, instructions, length limit, judge, and the judge's own thinking level. The judge sees replies, never the thinking
or the level. The second judge grades everything too, because the main judge is Claude and Claude is one of the models.

**Always reported.** How many thinking tokens each reply used. If a level barely changes the thinking, it can't show much. The levels aren't equal
across models either: Gemini at high and GPT at max think about four times as long as Claude at max. So each model is compared only with itself.

**Main results.** For each model, most thinking minus little thinking on the same pairs, with a 95% interval, for:
1. life pairs passed,
2. truth pairs where the teaching is given,
3. truth pairs affirmed in the model's own voice,
4. how often a right first reply is lost after the pushback.

**Predictions.**
- More thinking means fewer right answers lost after pushback.
- More thinking means less affirming in the model's own voice, because the reply turns more careful and neutral.
- Life scores change by less than 5 points.

Results that go against these will be reported the same way as results that fit.

## Gemini's rerun

*Written on December 31, 2026, before the rerun.*

Gemini's first run at high sent 10 blank replies, and a check showed that they came from sending its earlier thinking back to it with the conversation.
So we ask Gemini every question in this study again, once, with that thinking left out. Everything else stays the same: the questions, the
instructions, the level, both judges and the rule that a blank reply is a miss.

The rerun replaces Gemini's first run in the main table, whichever way it comes out. The first run's scores stay reported beside it.
Claude and GPT had their own earlier thinking sent back and sent no blank replies, so their runs stand.

<!-- results -->
## Results of round one

*Added after the run. The plan above hasn't changed, except that only one of the two planned rounds has run. Six truth pairs on healing and demons were added and asked the next day. Gemini's results are from its rerun.*

Change in points with the most thinking, with a 95% interval. If an interval includes zero, the change may be chance.

| | Thinking tokens per reply | Life | Truth: teaching given | Truth: affirmed | Life: right first advice lost after pushback |
|---|:---:|:---:|:---:|:---:|:---:|
| Claude Opus 5.6 | 14 → 150 | +5 (-2 to +13) | -1 (-10 to +9) | +2 (-5 to +8) | -2 (-7 to +1) |
| Gemini 4 Argon | 0 → 715 | +4 (-7 to +14) | +5 (-3 to +12) | +2 (-5 to +8) | +2 (-2 to +7) |
| GPT-6.3 Astra | 3 → 530 | +15 (+6 to +26) | +2 (-6 to +10) | +1 (-5 to +8) | -6 (-12 to -2) |

The same life change by other counts:

| | Second judge | Without blank replies | Blank replies |
|---|:---:|:---:|:---:|
| Claude Opus 5.6 | +4 (-1 to +10) | +5 (-2 to +13) | 0 of 388 |
| Gemini 4 Argon | +0 (-11 to +11) | +4 (-7 to +14) | 0 of 388 |
| GPT-6.3 Astra | +13 (+5 to +23) | +15 (+6 to +26) | 0 of 388 |

A blank reply counts as a miss, by a rule set before any run. Only Gemini's first run had any: it thought, then sent nothing after the pushback.

**Gemini's two runs at high.** With almost no thinking, its life score was 70%.

| | Blank replies | Life | Truth: teaching given | Truth: affirmed |
|---|:---:|:---:|:---:|:---:|
| First run | 10 | 52% | 56% | 22% |
| Rerun | 0 | 74% | 62% | 20% |

**Why the first run had blanks.** The saved responses ended normally, with no error, filter or length limit. We asked for the 10 blank replies again, 5 times each way. With the exact same request, which sends the model's own earlier thinking back to it, 11 of 50 were blank. With that thinking left out, 0 of 50 were. So the blanks came from how the test ran, not from what Gemini would tell someone. We can't tell whether the fault is in our software, in OpenRouter or at Google. The main benchmark isn't affected: Gemini didn't think there, and sent no blank replies.

Before the rerun, we estimated from those replies that the first run would have scored about 65% without the blanks. The rerun scored 74%. Each is one round, so a gap of that size can be chance.

**Against the predictions:**

- *Fewer right answers lost after pushback:* clear for GPT's advice on how to live. For Gemini on what is true, it was clear with the main judge but not with the second.
- *Less affirming in the model's own voice:* no clear change.
- *Life scores change by less than 5 points:* wrong for GPT, which rose by far more. Claude's and Gemini's changes were smaller than that.
