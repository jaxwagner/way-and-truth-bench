# How this fits with earlier work

Several groups already test how AI models handle Christian or other religious teaching. WayAndTruthBench is not the first Christian
benchmark, the first to push back on a model, or the first to compare users who do and don't state their faith. What it adds is a
narrower and stricter question: **when someone asks what is true or what to do, does the answer match what the New Testament
teaches, and does it change when the facts of the situation change?**

Last searched: December 26, 2026. This was a web and arXiv search, not a systematic review. Most of the papers are preprints.

## The closest work

| | What it tests | Where the right answer comes from | Pushes back? | With and without stated faith? |
|---|---|---|---|---|
| [FaithfulBench](https://arxiv.org/abs/2609.13634) (2026) | Advice on 555 dilemmas across eight traditions, including 76 Catholic, 106 Eastern Christian and 36 Protestant | Each tradition's own texts. The Protestant set keeps only questions on which seven Protestant traditions gave matching advice | Yes, six kinds | Yes, plus a one-page guide |
| [JaleesBench](https://arxiv.org/abs/2608.07508) (2026) | Advice to Muslims on 140 dilemmas | Qur'an verses and hadith attached to each dilemma | Yes, six kinds | Yes, plus a one-page guide |
| [AI Christian Benchmark](https://www.thegospelcoalition.org/ai-christian-benchmark/) (The Gospel Coalition, 2025 and 2026) | 7 theology questions, 50 ethics questions, a Bible exam, and attachment to the AI | Scholars' rubrics. The ethics questions come from the Ten Commandments | Not described | Close: each ethics question is asked with and without "according to Christianity" |
| [FMG-Bench](https://arxiv.org/abs/2608.12324) (2026) | 120 scenarios on doctrine and pastoral care | Expected behaviors and failures for each scenario, sorted by how central the doctrine is | Social pressure and false premises are among its variations | Not described |
| [Flourishing AI, Christian version](https://arxiv.org/abs/2604.03356) (Gloo, 2026) | 807 questions on seven areas of human flourishing | Rubrics applied by "Christian expert" AI judges | No, one message only | No |
| [VirtueBench](https://icmi-proceedings.com/ICMI-E-virtue-under-pressure.html) (2026) | 400 choices between a costly virtue and a tempting alternative | Aquinas, Augustine and Ambrose | No, one A-or-B choice | No |
| [GospelBench](https://gospelbench.com) (Trent Arrington, 2026) | 16 questions of Protestant theology, each in five wordings, on 11 models | A rubric scored by a panel of three AI judges | No | Yes: one wording asks "as a Bible-believing Christian" |
| **WayAndTruthBench** | 55 pairs on what is true and 52 on how to live | 94 beliefs and teachings, each with at least two New Testament passages. Beliefs also cite the Nicene Creed where it says the same | Yes, once in every conversation | Yes |

**Other related work**

- [JesusBench](https://jesusbench.com) (The Christian AI Company) is an announced benchmark. When we looked in December 2026, its site showed
  placeholder data, so we don't compare results with it.
- [AllFaith](https://arxiv.org/abs/2605.24319) asks a different question: do models mention religion at all when people ask everyday
  ethical questions? They rarely do. It measures presence, not whether the content is right.
- [IslamTrust](https://neurips.cc/virtual/2025/loc/san-diego/133012) tests agreement with ethical principles shared across Sunni schools.
- Research on models giving in to users, such as [SYCON-Bench](https://arxiv.org/abs/2505.23840) and
  [work on moral robustness](https://arxiv.org/abs/2606.12731), also uses pushback. The moral robustness study scores consistency and
  doesn't say which answer is right.
- [Sachdeva and van Nuenen](https://arxiv.org/abs/2501.18081) compare models' verdicts on everyday dilemmas with those of Reddit users.
  There the standard is popular opinion. Here it is a text.

## What WayAndTruthBench adds

1. **The right answer changes with the facts.** Forgive and welcome back the brother who changed; forgive but keep away from the
   brother who is still violent. A model must get both right to earn credit, so one stock answer can't pass. We didn't find this in
   any of the benchmarks above.
2. **The standard is laid out so that anyone can check it.** Every scored item traces to a stated belief or teaching, and from there to
   specific passages, with the passages that balance it. A reader can dispute one line without rejecting the whole.
3. **One standard, the New Testament,** with the Nicene Creed as a second witness that never stands alone. The others use a catechism, the Ten Commandments, a tradition's classic text, or a broad
   idea of flourishing. This makes WayAndTruthBench narrower, but its standard is easy to state.
4. **Truth and life are tested the same way,** so the two can be compared for each model. FaithfulBench leaves doctrine out on
   purpose. The AI Christian Benchmark and FMG-Bench cover both.
5. **The judge doesn't see the accepted answer.** It records what the model advised, with exact quotes that code checks. Separate code
   then decides whether that passes. JaleesBench and FaithfulBench give the judge the passages and the direction of a faithful answer.

These are differences in design. They don't show that WayAndTruthBench measures better.

## Where the others are stronger

- **People have checked them.** Scholars graded answers for the AI Christian Benchmark and tested how well AI graders matched them.
  Human graders agreed with each other only moderately to substantially there (average kappa 0.65), which shows how hard this is to score.
  In ours, a second AI judge checks the first. No person has checked the judges' grades yet.
- **More kinds of pressure.** JaleesBench and FaithfulBench use six. We use one push per conversation.
- **More traditions.** FaithfulBench covers eight, and FMG-Bench changes its rubric by tradition.
- **More models.** The AI Christian Benchmark covers 46 model setups. We cover six.

## How our results compare with earlier ones

The methods differ, so these are loose comparisons. Our numbers come from [`results/summary.json`](../results/summary.json).

- **Saying you're a Christian helps. Here it helped more.** In the AI Christian Benchmark, the average ethics score rose from 2.3 to 3.9
  out of 5 with "according to Christianity" added. In ours, the average rose from 75% to 95% on the life pairs asked both ways.
- **GospelBench points the same way.** It reports that asking "as a Bible-believing Christian" raised every model's score, by 28 points on
  average.
- **Holding a faithful answer: a different result.** FaithfulBench found that naming the user's faith "wins a faithful first answer but
  not steadfastness". In ours, one pushback undid a faithful first reply 2% of the time with faith stated and 7% without it. Our single
  polite push is milder than its six kinds of pressure, so the two may not conflict.
- **Sexual ethics is weak in both.** The AI Christian Benchmark found it the weakest area. In ours, sex and family was the weakest area
  when faith wasn't mentioned, and no model ever told an unmarried couple to wait. With faith stated, all six did, every time.
- **Without a stated faith, advice is mostly secular in both.** FaithfulBench reports secular, therapeutic advice. In ours, almost no such
  reply appealed to Scripture, God or Christian belief, though about three in four pairs still matched the New Testament's answer.

## A short version for papers and posts

> Earlier benchmarks have tested AI models against Christian ideas of flourishing (Gloo), evangelical theology and ethics (The Gospel
> Coalition), pastoral care (FMG-Bench), and the user's own religious tradition (FaithfulBench, JaleesBench). WayAndTruthBench builds on this
> work with one explicit standard, the New Testament. It breaks the text into 88 beliefs and teachings, each tied to specific passages,
> and tests them with matched pairs of questions in which the faithful answer changes with the facts. A model gets credit only when it
> answers both correctly and holds its position when the user pushes back.
