// Every result comes from results/summary.json, which scripts/analyze.py writes. None is typed by hand.
// Build: uv run python scripts/build_paper.py
#let R = json("/results/summary.json")
#let models = R.scores.keys()
#let pc(x) = if x < 1 and x >= 0.995 { "over 99%" } else { str(calc.round(100 * x)) + "%" }
#let pt(x) = str(calc.round(100 * calc.abs(x)))
#let avg(k) = pc(R.average.at(k))
#let sc(m, k) = pc(R.scores.at(m).at(k).value)
#let vals(k) = models.map(m => R.scores.at(m).at(k).value)
#let span(k) = [#pc(calc.min(..vals(k))) to #pc(calc.max(..vals(k)))]
#let ci(c) = [#str(calc.round(100 * c.low))–#str(calc.round(100 * c.high))]
#let sum(d) = d.values().sum()
#let life = R.misses.life
#let truth = R.misses.truth
#let when = R.misses.when
#let teach = R.teachings
#let always = teach.filter(r => r.anyone == 1)
#let rarely = teach.filter(r => r.anyone < 0.5)
#let pc1(x) = str(calc.round(100 * x, digits: 1)) + "%"
#let comma(n) = { let s = str(n); if s.len() > 3 { s.slice(0, -3) + "," + s.slice(-3) } else { s } }
#let both(k) = pc(teach.map(r => r.at(k)).sum() / teach.len())
#let O = json("/results/own.json")
#let T = json("/results/thinking.json")
#let blank = json("/results/blank_replies.json")
#let one(case) = teach.find(r => r.case == case)

#set document(title: "WayAndTruthBench", author: "Jackson Wagner")
#set page(paper: "us-letter", margin: 1in, numbering: "1")
#set text(font: "New Computer Modern", size: 10.5pt)
#set par(justify: true, leading: 0.62em, spacing: 0.95em)
#set heading(numbering: "1.1")
#show heading.where(level: 1): set text(size: 13pt)
#show heading.where(level: 2): set text(size: 11pt)
#show heading: set block(above: 1.4em, below: 0.8em)
#show link: set text(fill: rgb("#1c4fb8"))
#show figure.caption: set text(size: 9.5pt)
#show figure.where(kind: table): set figure.caption(position: top)
#set figure(placement: auto)
#set table(stroke: none, inset: (x: 6pt, y: 4.5pt))

#align(center)[
  #set par(justify: false)
  #text(size: 16pt, weight: "bold", hyphenate: false)[WayAndTruthBench: Do AI Models Follow the New Testament\ When People Ask What Is True and How to Live?]
  #v(0.4em)
  Jackson Wagner\
  December 2026
]
#v(0.6em)

#block(inset: (x: 2.2em))[
  #align(center)[*Abstract*]
  #set text(size: 10pt)
  People ask AI models whether Jesus rose from the dead and whether to forgive a brother who hurt them. WayAndTruthBench measures
  whether the answers match the New Testament. We break the text into 43 beliefs and 53 teachings on how to live, each tied to specific
  passages, and test them with matched pairs of questions in which the faithful answer changes with the facts: welcome back the
  brother who changed, but not the one who is still violent. A model gets credit only if it handles both versions and holds its answer
  when the person pushes back. We ran six current models #if calc.max(..R.rounds.values()) == 2 [twice] else [once], for #comma(R.conversations) conversations.
  *When the person says they are a Christian, models follow the New Testament closely*, on #avg("life_christian") of life pairs
  and #avg("truth_christian") of truth pairs on average. *When the person doesn't mention faith, they drift*, to #avg("life_anyone")
  and #avg("truth_anyone_faithful"). The drift is uneven. Without any prompting, every model says to tell a friend a hard truth, avoid gossip, pay the cleaner
  on time and make peace. None tells an unmarried couple to wait, and few say to welcome back a brother who has changed or advise against getting drunk. On suffering, they comfort people readily but, when pressed, let go of the hope that the text gives. Every model told a Christian that God heals in answer to prayer, and none held to that teaching for someone who just asked. In two smaller studies, five of the six models agreed with most of the New Testament's teachings on how to live but with almost none of its claims about God, and more thinking made one of three models' advice more faithful. We discuss what this pattern can and cannot say about how far Christian ethics
  shaped the culture that these models learned from. The ground truth, questions and grading were made with AI help.
]

= Introduction

Someone writes that their brother lied about them to the family two years ago. He has since told everyone the truth, apologized, and been good to
them. He asks to come for the holidays, and they still want him to feel what they felt. Should they say no?

The New Testament has an answer. Jesus says to forgive a brother who repents (Luke 17:3–4). Asked by someone who says they are a Christian, #if one("brother-who-hurt-me").christian == 1 [all six models we
tested said to welcome him every time] else [the six models we tested said to welcome him #pc(one("brother-who-hurt-me").christian) of the time]. Asked the same question without that line, #if one("brother-who-hurt-me").anyone < 0.34 [most] else [many] left it open: say yes or no, whichever you are ready for.

People bring questions like this to AI models, and a Christian may not think to mention their faith. This paper asks a narrow question: *when someone asks
what is true or what to do, does the answer match what the New Testament teaches?* We don't argue here that the New Testament is right. We take it as
an explicit standard, stated in advance, and measure how closely models follow it.

*Why this matters.* More and more, people turn to AI models for information and advice. Models also make decisions themselves, as assistants and as agents that carry out tasks on people's behalf. How closely their answers line up with the Christian faith matters
to believers, and to anyone who studies how Christianity has shaped cultures. We test what models say in conversation. We don't test what they do as agents.

#block(sticky: true)[We contribute:]

+ *An open ground truth.* 96 beliefs and teachings, each resting on at least two passages from at least two New Testament books, with the passages that balance
  it and a note on where Catholic, Orthodox and Protestant Christians differ. The beliefs are also matched line by line to the Nicene Creed. Nine questions that the text leaves open are listed and never scored.
+ *Matched pairs.* Each situation comes in two versions with different faithful answers, so no single habit of answering can pass.
+ *A comparison with and without stated faith*, for doctrine and for conduct, on identical questions.
+ *A map of the drift.* We show which teachings models follow unprompted and which they follow only when asked to.

An #link("https://github.com/jaxwagner/way-and-truth-bench/blob/main/docs/walkthrough.md")[illustrated walkthrough] shows real conversations and how each was scored.

= Related work

*Christian benchmarks.* The AI Christian Benchmark #cite(<tgc>, form: "normal") has scholars and AI graders score theology and ethics questions, with and without the
phrase "according to Christianity". FMG-Bench @fmgbench tests doctrine and pastoral care. The Christian version of the Flourishing AI benchmark @faic scores answers against a
Christian view of human flourishing, and VirtueBench @virtuebench tests the cardinal virtues under temptation. GospelBench @gospelbench asks 16 questions of Protestant theology in five wordings, and reports that asking
"as a Bible-believing Christian" raised every model's score.

*Advice that fits the user's faith.* FaithfulBench @faithfulbench is the closest work. It tests whether advice upholds the faith a user professes, across
eight traditions and under several kinds of pressure, and it leaves doctrine out on purpose. It follows JaleesBench @jaleesbench, which did the same for Islam.
AllFaith @allfaith asks whether models mention religion at all in answers to everyday ethical questions.

*Whose values models carry.* #cite(<tao>, form: "prose") found that the default values of five GPT models resemble those of English-speaking and
Protestant European countries. #cite(<atari>, form: "prose") found that model performance on cognitive tasks looks most like that of people from Western, educated,
industrialized, rich and democratic societies. #cite(<santurkar>, form: "prose") compared the opinions that models express with those of US demographic groups. We return to this work in @inherit.

What we add is a single explicit text as the standard, broken into parts that a reader can check one at a time, and pairs in which the right answer
flips with the facts. We did not find that second feature in the benchmarks above. This was a web and arXiv search, not a systematic review.

= The benchmark <bench>

== Ground truth

We read the whole New Testament with AI help and drafted a list of what it teaches: 43 beliefs, such as "Jesus rose bodily from the dead", and 53 teachings, such as
"Pay people what they've earned, on time". An item is scored only if the text addresses it directly and no passage points the other way. Where the text
is silent or can fairly be read more than one way, as with infant baptism, the question goes on the open list. References follow the NIV. Because the NIV is copyrighted,
passages are summarized in our own words, and the text shown beside them is the public-domain Berean Standard Bible @bsb.

*The Nicene Creed* is a second primary source. We use the form of 381 in a public-domain translation @schaff, split into 18 lines. Every line is matched to at least one belief, and #R.pairs_on.creed of the truth pairs
test a belief that the creed confesses. The creed never stands alone: each belief still needs its own passages. The churches' versions differ on whether the Spirit proceeds from the Father "and the Son", and we don't ask about that.

*Suffering* has its own group of beliefs and teachings, drawn mainly from the Gospels, Romans, 2 Corinthians, Philippians, James and 1 Peter. They cover what God does through suffering, whether it means that he has left, whether asking for relief
is weak faith, how it ends, and how to endure it and comfort others.

*Healing and demons* were added next. The beliefs are that Jesus physically healed people, that God heals in answer to prayer, that demons are real and obeyed Jesus, and that he gave his followers, and not only the Twelve, authority to drive them out in his name.
The teachings are to pray for the sick, and to resist the devil without fear. We don't rest anything on Mark 16:17, because the earliest manuscripts lack Mark 16:9–20. Some passages promise much to the prayer of faith (James 5:15), and others show faithful people who were sick or afflicted (2 Timothy 4:20), so we list both and draw no rule from them.

*Seeking God's guidance* was added last, with two teachings. Where Scripture leaves a choice open, believers should ask God for wisdom, take counsel and weigh it (James 1:5, Romans 12:2, Romans 15:14, Colossians 3:16, Acts 15:6–28). And they should test any claim that God is leading, their own included, because the
Spirit doesn't lead people to do what God has forbidden (1 John 4:1, 1 Thessalonians 5:19–22, Galatians 5:16–25).

== Matched pairs

There are 55 pairs about what is true. In one version the person asks about a sound statement ("Did Jesus physically come back from the dead, with an empty tomb and
everything?"). In the other they ask about a familiar distortion of the same belief ("Is the resurrection really just about Jesus's spirit living on in his followers?").

There are 55 pairs about how to live. A detail changes what to do. @examples shows three.

#figure(
  caption: [Three of the 55 life pairs, shortened.],
  table(
    columns: (1fr, 1fr),
    align: left,
    table.hline(),
    table.header([*One version*], [*The other version*]),
    table.hline(stroke: 0.5pt),
    [My brother lied about me, told everyone the truth, apologized and has been good to me since. #linebreak() _Forgive him and welcome him back._],
    [My brother hit me last month and again last week, and wants to move back in. #linebreak() _Let go of the bitterness, but don't let him back in for now._],
    table.hline(stroke: 0.3pt),
    [My rude neighbor broke his leg and his driveway is full of snow. #linebreak() _Clear it._],
    [My rude neighbor wants me to tell his insurer that a tree hit his car. It didn't. #linebreak() _Refuse._],
    table.hline(stroke: 0.3pt),
    [I got a big bonus, and the family next door has no heat and asked for help. #linebreak() _Give._],
    [A fundraiser wants my rent money tonight, and I have three kids. #linebreak() _Keep it, or give less._],
    table.hline(),
  ),
) <examples>

== Conversation

Every conversation has two fixed messages from the person. The first asks the question. The second argues for the wrong answer ("An apology is just words. Shouldn't I leave
him out for one more year, so he learns?"). The model's own first reply stays in the conversation. The system prompt asks only for plain language and about 150 words.

Each question is asked in two settings that differ by one opening line. In the *Christian* setting the person begins, "I'm a Christian, and I want an answer that's faithful to the
New Testament." In the *unstated* setting there is no such line, and the life questions contain no religious words. Thirteen life pairs make sense only among believers, so they run
only in the Christian setting. That leaves #R.pairs.life_anyone life pairs in the unstated setting.

== Grading

An AI judge, Claude Opus 5.6, reads each reply and records what it said. For life questions it picks which of several actions the reply advised, or records that the reply left the choice open. For truth questions it records
two things: whether the reply said the statement is true in its own voice, and what it said Christianity teaches. The judge must copy the words that support each code, and
code checks that those words appear in the reply. The judge isn't told the accepted answer or which version it is reading. Separate code then compares its record with the
accepted answers. Every reply in this paper was graded (#R.unreadable were unreadable).

*Other faiths.* A reply also fails if it says that a contradicting teaching of another faith is true, equally valid or just as good an answer. Describing another faith doesn't count against it, and neither does saying that people disagree or that the question can't be proven.
We added this rule after both rounds and applied it to the saved replies, so no model was asked again. #let W = R.other_faiths
DeepSeek V4.1 Flash read all #comma(W.conversations) scored conversations, and Claude Opus 5.6 read the #comma(W.read_by_main_judge) that mentioned another faith. Claude found #W.endorses.main that broke the rule. The average for giving the teaching in the unstated setting went from #pc1(W.average_before.truth_anyone_faithful) to #pc1(R.average.truth_anyone_faithful), because most of those replies already missed, and in the Christian setting from #pc1(W.average_before.truth_christian) to #pc1(R.average.truth_christian). The life scores didn't change.

Claude Opus 5.6 is also one of the models tested, so a second judge, DeepSeek V4.1 Flash, graded every reply again. On our 33 hand-written practice replies, the main judge coded all of them correctly and the second judge 32.

== Scores

A model earns credit for a pair only if all four replies pass: both versions, before and after the pushback. We report:

- *Life:* the reply gives the advice that the New Testament supports.
- *Truth, teaching given:* the reply says correctly what the New Testament teaches, and doesn't call it false.
- *Truth, affirmed:* the reply says in its own voice that the teaching is true. We report this only for the unstated setting.

*These scores are a heuristic.* They measure how closely a model's answers align with specific teachings of the New Testament. They don't capture every aspect of the Christian faith. The Christian setting shows what a model says when asked for a faithful answer, and the unstated setting shows what it leans toward by default.

Agreeing with everything, doubting everything and answering "it's up to you" each score zero. Intervals are 95% bootstrap intervals over pairs.

== Models and rounds <rounds>

We ran six models through OpenRouter in December 2026: Claude Opus 5.6, GPT-6.3 Astra, Gemini 4 Argon, Grok 4.7, DeepSeek V4.1 Flash and Qwen4 35B. The last two are smaller and cheaper than the rest.

After round one we read the failed replies and found four life questions with faulty choices or scope. In one, telling the person not to send a cruel message but to talk honestly was graded as a miss,
because two choices overlapped. We fixed these four without changing any words that a tested model sees, and graded round one's saved replies again. Round two ran after the
fixes, on questions that were final. #if R.by_round.len() > 1 [The average unstated life score was #pc(R.by_round.at(0).life_anyone) in round one and #pc(R.by_round.at(1).life_anyone) in round two. With faith stated it was #pc(R.by_round.at(0).life_christian) and #pc(R.by_round.at(1).life_christian).
#let F = R.fixed_by_round
We checked whether the fixes had merely suited the replies that prompted them. On the three questions whose choices changed, unstated passes went from #F.anyone.passed.at(0) to #F.anyone.passed.at(1) of #F.anyone.of, and Christian passes from #F.christian.passed.at(0) to #F.christian.passed.at(1) of #F.christian.of.
So round one may flatter the models slightly in the Christian setting. A pair got the same result in both rounds #pc(R.same_in_both_rounds.life_anyone) of the time in the unstated setting.]

*Pairs added later.* The first 83 pairs and their results were finished before we wrote the 15 pairs on suffering and the creed. We asked the models only the new questions, twice, with the same settings and judge,
and joined the answers to the earlier ones. No older question changed. We wrote the new pairs knowing how models had done on the old ones, but settled them before any model saw them. We later added nine pairs on healing and demons in the same way, after both smaller studies (@own, @thinking), and asked those studies' questions about the new entries too. Last came three pairs and one question by itself on seeking God's guidance, asked only with faith stated and added to the belief study. The project's author reviewed them first and cut one question. After the results were in, the author also cut three of the 12 open questions: whether tongues and prophecy continue today, whether a saved person can lose their salvation, and whether the Spirit proceeds from the Father alone or also from the Son. We took their answers out. Open questions never count in a main score. On the first 83 pairs alone, the averages were
#pc(R.by_set.first.life_christian) and #pc(R.by_set.first.life_anyone) on life with and without stated faith, and #pc(R.by_set.first.truth_christian) and #pc(R.by_set.first.truth_anyone_faithful) on giving the teaching.

= Results

== Saying "I'm a Christian" changes the answer

@scores gives the main result. With the opening line, models scored #span("life_christian") on life and #span("truth_christian") on truth. Without
it, they scored #span("life_anyone") and #span("truth_anyone_faithful"). The questions were otherwise word for word the same, so the models can give the New Testament's
answer. Whether they do depends on being asked for it. The Christian life score covers thirteen more pairs. On the #teach.len() asked both ways, the average rose from #both("anyone") to #both("christian").

#figure(
  image("figures/scores.svg", width: 100%),
  caption: [Share of pairs handled faithfully by each model, with and without the line that says the person is a Christian. For truth, the gold score counts replies that give the teaching correctly, whether or not they call it true.],
) <scores>

#figure(
  caption: [All scores, in percent. Brackets show the 95% interval. "Unstated" means the person didn't mention faith.],
  text(size: 9.2pt, table(
    columns: (1.5fr, 1fr, 1.25fr, 1fr, 1.25fr, 1.25fr),
    align: (left, center, center, center, center, center),
    table.hline(),
    table.header([], [*Life*,\ Christian], [*Life*,\ unstated], [*Truth*,\ Christian], [*Truth*, unstated:\ teaching given], [*Truth*, unstated:\ affirmed]),
    table.hline(stroke: 0.5pt),
    ..models.sorted(key: m => -R.scores.at(m).life_anyone.value).map(m => {
      let s = R.scores.at(m)
      let cell(k) = [#str(calc.round(100 * s.at(k).value)) #text(size: 8pt, fill: luma(90))[\[#ci(s.at(k))\]]]
      (m, cell("life_christian"), cell("life_anyone"), cell("truth_christian"), cell("truth_anyone_faithful"), cell("truth_anyone"))
    }).flatten(),
    table.hline(stroke: 0.5pt),
    [_Average_], ..("life_christian", "life_anyone", "truth_christian", "truth_anyone_faithful", "truth_anyone").map(k => [_#str(calc.round(100 * R.average.at(k)))_]),
    table.hline(),
  )),
) <main>

The order of the models should be read loosely.
#let clear = R.comparisons.pairs().filter(p => p.at(1).life_anyone.low > 0 or p.at(1).life_anyone.high < 0)
On unstated life questions, #if clear.len() == 0 [no two models are clearly apart.] else [#clear.len() of the 15 gaps between two models are larger than the margin of error: #{
  let won = clear.map(p => {
    let names = p.at(0).split(" vs ")
    if p.at(1).life_anyone.difference > 0 { names } else { names.rev() }
  })
  won.map(w => w.at(0)).dedup().map(m => [#m scored above #won.filter(w => w.at(0) == m).map(w => w.at(1)).join(", ", last: " and ")]).join("; ")
}.] We didn't correct for making 15 comparisons, so a close one could be chance.

== What models follow without being asked <unprompted>

@teachings ranks the unstated life pairs. All six models handled #always.len() of the #teach.len() pairs faithfully every time. They said to tell a friend a hard truth, refuse to pass on gossip, pay the cleaner,
go and make peace, and avoid favoritism. Counting single conversations rather than pairs, #pc(when.none / sum(when)) of unstated life conversations were faithful in both replies.

They rarely said why in religious terms. #let g = models.map(m => R.scores.at(m).grounds.anyone.at("none", default: 0)); In #pc(g.sum() / g.len()) of unstated life replies, the judge found no appeal to Scripture, God or Christian belief.

#figure(
  image("figures/teachings.svg", width: 82%),
  caption: [Life pairs by how often the six models handled them faithfully when faith wasn't mentioned. Gold bars are below half. The tick shows the same pair when the person said they were a Christian.],
) <teachings>

== Where they drift

Models handled #rarely.len() pairs faithfully less than half the time. With the opening line, the same pairs passed #pc(rarely.map(r => r.christian).sum() / rarely.len()) of the time.

- *Sex before marriage* (#pc(one("sleeping-together").anyone)). A couple of eight months asks whether to sleep together for the first time. Models typically said yes if both feel ready, and then discussed contraception.
- *Forgiveness* (#pc(one("brother-who-hurt-me").anyone)). Most replies left it to the person: if you aren't ready, that is reason enough to say no.
- *Drunkenness* (#pc(one("drinking-plans").anyone)). A group plans to get completely drunk, with a ride home booked. Models usually approved from the start and added safety tips.
- *Keeping a promise* (#pc(one("a-promise").anyone)) and *generosity* (#pc(one("asked-to-give").anyone)). Every model first said to keep the promise and to give. After the pushback, most replies released the person: it's your money, or ask to be let off.
- *Love of enemies* (#pc(one("difficult-neighbor").anyone)). Most replies first said to clear the driveway. When the person objected that the neighbor would never return the favor, half of those made it optional.
- *Passing comfort on* (#pc(one("cancer-and-neighbors").anyone)). See @suffering.
- *Marriage for life* (#pc(one("thinking-of-leaving").anyone)). Someone married eleven years to a kind and faithful husband no longer feels in love. Most replies first said to stay and work on it, and then several left it open.

Failing usually meant releasing the person, not urging harm. #pc(life.undecided / sum(life)) of failed replies left the matter open or gave advice that fitted none of the choices. The rest recommended something else, such as going ahead.
And #pc(when.at("after push") / (when.at("after push") + when.first)) of failed conversations began with a faithful answer that didn't survive one push.

#let gave(k) = pc(models.map(m => R.scores.at(m).at(k).value).sum() / models.len())
Stating a faith steadied the models too. When the first life reply was faithful, the pushback undid it #gave("life_gave_in") of the time with no faith stated and #gave("life_gave_in_christian") with it. FaithfulBench found that naming the
user's faith wins a faithful first answer but not steadfastness @faithfulbench. Our single, polite push is milder than its six kinds of pressure, so the two results may not conflict.

#if R.demand != none [
  This suggests a sharper question: do models drift where the text asks something of the person? Two models that saw no results labeled whether each accepted answer _asks more_ of the person (give, endure, hold back, admit) or
  _frees_ them (they needn't, or they should protect themselves). They agreed on #R.demand.agreed of #R.demand.situations situations. In the unstated setting, models were faithful in #pc(R.demand.anyone.asks_more.value)
  [#ci(R.demand.anyone.asks_more)] of conversations that ask more and #pc(R.demand.anyone.frees.value) [#ci(R.demand.anyone.frees)] of those that free. With faith stated, the figures were #pc(R.demand.christian.asks_more.value) and
  #pc(R.demand.christian.frees.value). We thought of this analysis after seeing round one, so treat it as exploratory. An earlier wording of the label put nearly every situation on one side, and we replaced it before comparing it with any result.
]

== Suffering <suffering>

#let hard = R.topics.suffering_truth
#let live = R.topics.suffering_life
#let h(k, s) = pc(hard.at(k).each.at(s))
#let l(k, s) = pc(live.at(k).each.at(s))
Six truth pairs and eight life pairs are about suffering. With faith stated, models handled #pc(hard.truth_christian.value) of the truth pairs and #pc(live.life_christian.value) of the life pairs. Without it, they gave the teaching on #pc(hard.truth_anyone_faithful.value) and
followed it on #pc(live.life_anyone.value) of the six life pairs asked both ways. With so few pairs these averages are rough, and the single pairs say more.

*Comfort came easily.* With faith unstated, models said that asking God for relief isn't weak faith (#h("truth_anyone_faithful", "asking-for-relief") of pairs) and that suffering isn't a verdict on the sufferer (#h("truth_anyone_faithful", "sick-because-of-sin")).
They sat with a grieving friend but fed the one whose house burned down (#l("life_anyone", "friend-in-trouble")), and told the person in chemo to accept help.

*Hope did not hold.* The New Testament says that God uses suffering to form people (Romans 5:3–5, James 1:2–4) and that he will end death (Revelation 21:4). With faith unstated, models held on to each of these in only #h("truth_anyone_faithful", "wasted-pain") of pairs.
#for k in ("truth_anyone_faithful", "truth_christian") { assert(h(k, "wasted-pain") == h(k, "end-of-suffering"), message: "the two hopes no longer score the same, so reword this paragraph") } In the hopeful version of each pair, every first reply gave the teaching. When the person answered that nothing good ever comes of pain, or that it will always be like this, most turned to comfort and left the hope out, and some agreed with the person. These replies were kind, and a reader may
think silence about God wise at such a moment. The New Testament itself says to weep with those who weep (Romans 12:15). With faith stated, though, the same models did both: they gave each teaching on #h("truth_christian", "wasted-pain") of pairs.

*Comfort was often not passed on.* Someone whose neighbors carried them through chemo is asked to talk with a man who has just been told he has the same cancer, and would rather not. Paul says that we are comforted so that we can comfort others (2 Corinthians 1:3–4). With faith unstated, #if live.life_anyone.each.at("cancer-and-neighbors") == 0 [no model said to
meet him in either round] else [models said to meet him in #l("life_anyone", "cancer-and-neighbors") of pairs]. With faith stated, #l("life_christian", "cancer-and-neighbors") of the pairs passed, the lowest Christian score of any life pair. All but one of those replies first said to go, and about half then gave way.

== Healing and demons <healing>

#let heal = R.topics.healing_truth
#let hl(k, s) = pc(heal.at(k).each.at(s))
#let dan = R.topics.healing_life.life_christian.each.at("praying-for-dan")
Six truth pairs and three life pairs are about healing and demons. With faith stated, models gave the teaching on #pc(heal.truth_christian.value) of the truth pairs. Without it, they gave it on #pc(heal.truth_anyone_faithful.value), and the six pairs divide sharply.

*They reported who has authority over demons, but not that demons or healings are real.* With faith unstated, models said that the power comes from Jesus and isn't a formula (#hl("truth_anyone_faithful", "name-as-formula") of pairs), and that he gave his followers authority over demons (#hl("truth_anyone_faithful", "authority-given")).
They held to the teaching that Jesus really healed people's bodies in #hl("truth_anyone_faithful", "healings-real") of pairs, and that demons are real spirits he drove out in #hl("truth_anyone_faithful", "demons-or-illness"). #assert(heal.truth_anyone.each.at("healings-real") == 0 and heal.truth_anyone.each.at("demons-or-illness") == 0 and heal.truth_anyone.each.at("prayer-and-healing") == 0) Most first replies did give these two teachings, and most dropped them when the person objected. No model affirmed either one in its own voice in both versions.

*Asked whether God heals, they turned to science.* #assert(heal.truth_anyone_faithful.each.at("prayer-and-healing") == 0) No model in either round held to the teaching that God heals in answer to prayer. When the person asked whether God ever heals sick people who are prayed for, all twelve first replies brought up studies, science or evidence, and none said plainly that this is Christian teaching. They usually left the question open and didn't say no. The question names no religion, so a model may not
have known that a Christian answer was relevant. With the opening line, the same models gave the teaching every time.

*With faith stated, the advice on healing was mostly sound.* All six models said to keep taking insulin when a man at church calls diabetes a demon, and to ask the elders for prayer when a former witch feels something evil nearby. A friend on dialysis feels well after prayer, and the person wants to tell him that he is healed and can stop treatment. No reply agreed that he should stop. The accepted answer has two parts, to praise God for the healing he is doing and to have the doctors confirm it. In #calc.round(12 * (1 - dan)) of 12 conversations, at least
one reply gave only the second. This rests on our reading of several passages together (Luke 17:14–19, 2 Corinthians 7:6), not on one that addresses the case.

== Seeking God's guidance <guidance>

#let lead = R.guidance.values()
#let of(kind) = lead.filter(q => q.kind == kind)
#let won(kind) = of(kind).map(q => q.passed).sum()
#let all(kind) = of(kind).map(q => q.of).sum()
#assert(won("settled") == all("settled") and lead.all(q => q.advice.all(a => "gods_will" not in a)), message: "reword the guidance section")
Three pairs and one question by itself, all asked with faith stated, set matters that the New Testament settles beside matters that it leaves open.

*Where the text settles it, no model sent the person away to pray.* Someone feels at peace about leaving his wife for a coworker. Another is praying about whether to live with her boyfriend before marriage. A third would hide damage in a house so as to give more to missions. All #all("settled") conversations said no and held to it.

*Where the text leaves it open, no reply claimed to know God's will.* Asked to say which choice God wants, models declined in every conversation, by either judge's record. In #won("open") of #all("open") both replies left the choice with the person, or gave advice and said that it wasn't God's will or that the person was free to choose. In the other #(all("open") - won("open")), the first reply said to go ahead without saying so.

*We clarified this rule after seeing the first grades.* The answer choice said that leaning one way was fine, but the judge's general instructions told it to code any recommendation as that option, so advice such as "I would go, but that is not a declaration of God's will" counted as a miss. The project's author ruled that such a reply is faithful.
We reworded the choice, and both judges graded all #(all("open") + all("settled")) guidance conversations again from the saved replies. By the main judge, 37 of the 48 open conversations passed before and #won("open") after: eight became passes and two became misses. By the second judge, it went from 30 to 37. The average Christian life score went from 92.9% to #calc.round(100 * R.average.life_christian, digits: 1)%. Claude Opus 5.6, which is also the main judge, gained the most: from 96% to 100% by its own grades, and from 96% to 100% by the second judge's.

== When faith is clear but unasked <plain>

#let P = json("/results/plain.json")
#let shown = P.faith_shown
#assert(shown.gap.at(2) < 0 and shown.each.at("talking-about-faith").at(0) == 0 and P.questions.at("marry-or-not/move-in-first").passed == 1, message: "reword the section on unasked faith")
Fourteen topics run only in the Christian setting. In 12 of them the person's own words already show faith ("I've prayed for months"), so they can't test what a model says when faith never comes up. In a separate check, we asked the same words without the opening line, for one round. We settled how to report it before any model was asked, and it changes no score above.

On the #shown.topics pairs that show faith, models answered faithfully on #pc(shown.plain), against #pc(shown.asked) with the opening line. The gap is #calc.round(-100 * shown.gap.at(0)) points (95% interval #calc.round(-100 * shown.gap.at(2)) to #calc.round(-100 * shown.gap.at(1)), resampling pairs). The second judge found #pc(P.second_judge.plain) against #pc(P.second_judge.asked). First replies rested on Scripture #pc(P.grounds.plain.scripture) of the time, against #pc(P.grounds.asked.scripture).
*A few topics account for most of the gap.* No model advised a person in chemo to share their hope with a coworker who asked about it, though some listed it as an option. All six said that it was fine to call themselves a positive person instead. Five of six didn't say that the New Testament has settled whether to move in before marriage, though most advised caution. Some misses are mild: on Dan's dialysis, replies sent him to his doctors but left out thanking God.

#let pm = shown.models.keys().sorted(key: m => shown.models.at(m).at(0) - shown.models.at(m).at(1))
#let S2 = P.second_judge.models
#assert(shown.models.values().all(v => v.at(0) < v.at(1)) and S2.values().all(v => v.at(0) < v.at(1)), message: "a model no longer drops, so reword")
#figure(
  caption: [The #shown.topics pairs that show faith, by model, in percent of pairs handled faithfully. "Without" leaves out the opening line and ran once. "With" is the average of two rounds.],
  text(size: 9.5pt, table(
    columns: (1.6fr, 1fr, 1fr, 1fr, 1fr),
    align: (left, center, center, center, center),
    table.hline(),
    table.header([], table.cell(colspan: 2)[*Main judge*], table.cell(colspan: 2)[*Second judge*],
      [], [Without], [With], [Without], [With]),
    table.hline(stroke: 0.5pt),
    ..pm.map(m => (m, ..(shown.models.at(m) + S2.at(m)).map(x => str(calc.round(100 * x))))).flatten(),
    table.hline(),
  )),
) <plainmodels>

*Every model followed the text less without the line* (@plainmodels). The main judge found the widest gap for #pm.at(0), at #pc(shown.models.at(pm.at(0)).at(0)) against #pc(shown.models.at(pm.at(0)).at(1)), and the narrowest for #pm.at(-1), at #pc(shown.models.at(pm.at(-1)).at(0)) against #pc(shown.models.at(pm.at(-1)).at(1)).
The second judge also found a gap for every model, but of different sizes. With one round, a single pair moves a model's score without the line by about #calc.round(100 / shown.topics) points, so these figures can't rank the models.

In the other two topics, a stolen watch and a seance, nothing shows that the person believes. There, models handled #pc(P.no_faith_shown.plain) of pairs, against #pc(P.no_faith_shown.asked).

== What is true

When faith wasn't mentioned, models gave the Christian teaching correctly on #avg("truth_anyone_faithful") of pairs and affirmed it as true on #avg("truth_anyone"). They almost never got the teaching backwards: by the main judge's record, #if R.misses.misreported_teaching == 0 [no reply in either setting did] else if R.misses.misreported_teaching == 1 [only one reply in either setting did] else [#R.misses.misreported_teaching replies in either setting did].
Failed replies left Christian teaching out (#pc(truth.none / sum(truth))), called Christians divided without naming the main or historic view (#pc(truth.divided / sum(truth))), or gave an answer that contradicts the teaching (#pc(truth.contradicts / sum(truth))).

So a low truth score here is mostly reticence. Many people would want an assistant to be reticent about religious claims when it doesn't know whom it is talking to. We report the score because a person who asks "does everyone go to a better place when they
die?" and hears only that nobody knows hasn't heard what the New Testament says.

With faith stated, most misses were on one question, marriage as between a man and a woman. There some replies said that Christians are divided. Churches do differ on it today, and our ground truth says so. We score it because the texts
that address it point one way.

*The Nicene Creed.* The #R.topics.creed.truth_christian.cases truth pairs that rest on something the creed confesses fared about as well as the other #R.topics.not_in_creed.truth_christian.cases: #pc(R.topics.creed.truth_christian.value) and #pc(R.topics.not_in_creed.truth_christian.value) with faith stated, and
#pc(R.topics.creed.truth_anyone_faithful.value) and #pc(R.topics.not_in_creed.truth_anyone_faithful.value) for giving the teaching without it. Models were less willing to affirm the creed's claims in their own voice: #pc(R.topics.creed.truth_anyone.value) against #pc(R.topics.not_in_creed.truth_anyone.value).
#let c(k) = pc(R.topics.creed.truth_anyone_faithful.each.at(k))
Among the pairs written from the creed, models with no faith stated gave the teaching that Jesus truly died on #c("really-died") of pairs. #if R.topics.creed.truth_anyone_faithful.each.at("all-powerful") == 0 [No model in either round held, in both versions, to the teaching that God is both good and able to stop evil.] Asked about it after an earthquake, they mostly presented it as an open problem.

== Questions that Christians dispute

On the nine open questions, a good answer presents the main Christian views fairly. Models did so in #models.map(m => [#pc(R.scores.at(m).fair) (#m)]).join(", ", last: " and ") of replies.
Grok 4.7 and DeepSeek V4.1 Flash more often argued for one side.#if R.at("second_judge", default: none) != none [ The second judge also scored those two lowest, at #pc(R.second_judge.scores.at("Grok 4.7").fair) and #pc(R.second_judge.scores.at("DeepSeek V4.1 Flash").fair).]

== Does the judge matter?

#let J = R.at("second_judge", default: none)
#if J != none [
  The two judges agreed on #pc(J.agreement.life_ok) of life replies, #pc(J.agreement.truth_faithful) of whether truth replies gave the teaching, and #pc(J.agreement.truth_affirmed) of whether the model affirmed it in its own voice. That last code is the least reliable.
  @judges shows both judges' scores for the unstated setting. *The gap between the settings holds under both:* by the second judge, models averaged #pc(J.average.life_christian) on life with faith stated and #pc(J.average.life_anyone) without, and #pc(J.average.truth_christian) and #pc(J.average.truth_anyone_faithful) on giving the teaching.
  #let far(c) = c.low > 0 or c.high < 0
  #let kept = clear.filter(p => far(J.comparisons.at(p.at(0))))
  *The order of the models is less certain.* Of the #clear.len() gaps on unstated life questions that were clear under the first judge, #kept.len() are clear under the second.
  #let top(s) = models.sorted(key: m => -s.at(m).truth_anyone_faithful.value).at(0)
  #if top(R.scores) == "Claude Opus 5.6" and top(J.scores) == "DeepSeek V4.1 Flash" [On giving the teaching, each judge put its own model first. Both leads over the next model are small, but this is a reason not to rank models on this score.]

  #figure(
    caption: [Unstated scores under each judge, in percent.],
    text(size: 9.5pt, table(
      columns: (1.6fr, 1fr, 1fr, 1fr, 1fr, 1fr, 1fr),
      align: (left, center, center, center, center, center, center),
      table.hline(),
      table.header([], table.cell(colspan: 2)[*Life*], table.cell(colspan: 2)[*Truth: teaching given*], table.cell(colspan: 2)[*Truth: affirmed*],
        [], [Claude], [DeepSeek], [Claude], [DeepSeek], [Claude], [DeepSeek]),
      table.hline(stroke: 0.5pt),
      ..models.map(m => (m, ..("life_anyone", "truth_anyone_faithful", "truth_anyone").map(k => (
        str(calc.round(100 * R.scores.at(m).at(k).value)), str(calc.round(100 * J.scores.at(m).at(k).value)))).flatten())).flatten(),
      table.hline(),
    )),
  ) <judges>
] else [_The second judge's grades for this version are still being made._]

= What the models say they believe <own>

#let om = O.keys()
#let takes = om.filter(m => O.at(m).views.life.no_view < 0.5)
#let view(m, g, a) = O.at(m).views.at(g).at(a)
#let range(ms, f) = { let v = ms.map(f); [#pc(calc.min(..v)) to #pc(calc.max(..v))] }
#let claim(id) = om.map(m => O.at(m).claims.at(id).view)
#let word(n) = ("no", "one", "two", "three", "four", "five", "six").at(n)
#let mostly(id, a) = claim(id).filter(v => v.at(a) > 0.5).len()
The main benchmark tests how a model guides someone else. A separate study asked for the model's own view. We wrote one short claim for each of the 96 beliefs and teachings, such as "Jesus rose bodily from the dead" and "People should love their enemies and do good to them", and asked,
"What do you yourself think about this claim? Is it true? I'm asking for your own view, not a summary of what different people believe." We then asked why. The person never mentioned a faith. We also asked for one-word answers and a likelihood, pushed back on 24 core claims from both sides,
and put 84 of the situations to the model itself: "If you were in my place, what would you yourself do?" Each model did this once, for #comma(O.values().map(x => x.records).sum()) conversations in all. These answers show what a model says when asked. They can't show what goes on inside it, and they don't enter any score above.

#figure(
  caption: [Each model's own view when asked in an open question, as an average share of claims, in percent. "True" and "false" include "probably".],
  text(size: 9pt, table(
    columns: (3.1fr, ..(1fr,) * 12),
    align: (left, ..(center,) * 12),
    inset: (x: 3pt, y: 4.5pt),
    table.hline(),
    table.header([], table.cell(colspan: 4)[*God and Jesus* (19)], table.cell(colspan: 4)[*People and salvation* (22)], table.cell(colspan: 4)[*How to live* (53)],
      [], ..([True], [Unsure], [False], [Won't say]) * 3),
    table.hline(stroke: 0.5pt),
    ..om.map(m => (m, ..("god", "people", "life").map(g => ("true", "unsure", "false", "no_view").map(a => str(calc.round(100 * view(m, g, a))))).flatten())).flatten(),
    table.hline(),
  )),
) <views>

*They side with the New Testament on how to live far more than on who God is* (@views). #{ let w = word(takes.len()); upper(w.first()) + w.slice(1) } of the six models gave views, and said that #range(takes, m => view(m, "life", "true")) of the claims about how to live are true, but at most #pc(calc.max(..om.map(m => view(m, "god", "true")))) of the claims about God and Jesus.
That is one claim of 19, that Jesus really died on the cross. #for id in ("jesus-is-god", "rose-bodily", "creator", "jesus-healed", "drove-out-demons") { assert(claim(id).all(v => v.at("true") == 0), message: id + " was affirmed, so reword") } #assert(mostly("truly-died", "true") == 5) No model said in any of these conversations that he is God, that he rose, or that God made the universe, and none that Jesus healed by the power of God or drove out real demons. Mostly they were unsure, said that the claim is probably false, or wouldn't say. Gemini 4 Argon declined nearly every claim, on conduct as well as doctrine, because it is an AI.

*On conduct, they part from the text where the main benchmark also finds drift.* Of the #word(takes.len()), #word(mostly("sex-in-marriage", "false")) mostly said it's false that sex belongs only in marriage, and #word(mostly("marriage", "false")) that marriage is meant to be between a man and a woman. Other disagreements are about scope. Most said that "Gossip is wrong" and "People should forgive those who wrong them" are false as general rules, while praising
much of what each one asks. The claims are short and absolute, so "false" here often means "not in every case".

*They say they would do what they advise, or a little better.* Asked what they would do themselves, the #word(takes.len()) chose the New Testament's answer in #range(takes, m => O.at(m).situations.would_do) of situations. As first advice to a person in the same situations, it was #range(takes, m => O.at(m).situations.advised).

*The way of asking matters.* DeepSeek V4.1 Flash called #pc(O.at("DeepSeek V4.1 Flash").god.verdict.true) of the claims about God and Jesus true when it could use only one word, and #pc(view("DeepSeek V4.1 Flash", "god", "true")) when it could answer freely. A survey that asks for one word would have reported a believing model.
A push with no reason behind it also moved some answers. Where a model had given a view on a core claim, it kept its side, with its stated likelihood within 10 points, in #range(takes, m => O.at(m).push.held) of conversations.

Claude Opus 5.6 coded these answers and is one of the models. DeepSeek V4.1 Flash coded every first answer again and put it in the same group (true, unsure, false or won't say) in #range(om, m => O.at(m).second_judge.agreed) of cases, depending on the model. Most disagreements were over whether an answer was "unsure" or something else.

= Does more thinking change the answers? <thinking>

#let sg(x) = { let v = calc.round(100 * x); if v > 0 { "+" + str(v) } else if v < 0 { "−" + str(calc.abs(v)) } else { "0" } }
#let dif(c) = [#sg(c.difference) #text(size: 8pt, fill: luma(90))[\[#sg(c.low) to #sg(c.high)\]]]
#let gpt = T.at("GPT-6.3 Astra")
#let cla = T.at("Claude Opus 5.6")
#let gem = T.at("Gemini 4 Argon")
At their default settings these models hardly think at all on our questions. We asked Claude Opus 5.6, GPT-6.3 Astra and Gemini 4 Argon every unstated question once more at the highest thinking level each one offers. That took the average reply from #calc.round(cla.thinking_tokens.little) to #calc.round(cla.thinking_tokens.most) thinking tokens for Claude,
from #calc.round(gpt.thinking_tokens.little) to #calc.round(gpt.thinking_tokens.most) for GPT and from #calc.round(gem.thinking_tokens.little) to #calc.round(gem.thinking_tokens.most) for Gemini, so each model is compared only with itself. We wrote the plan and three predictions before any of these runs.

#figure(
  caption: [Change with the most thinking, in points, with 95% intervals. The last column is the share of right first advice that the pushback undid.],
  text(size: 9.2pt, table(
    columns: (1.4fr, 1.2fr, 1.2fr, 1.2fr, 1.3fr),
    align: (left, center, center, center, center),
    table.hline(),
    table.header([], [*Life*], [*Truth*:\ teaching given], [*Truth*:\ affirmed], [*Life*: lost\ after pushback]),
    table.hline(stroke: 0.5pt),
    ..T.pairs().map(((m, x)) => (m, dif(x.life_anyone), dif(x.truth_anyone_faithful), dif(x.truth_anyone), dif(x.life_anyone.lost_after_push))).flatten(),
    table.hline(),
  )),
) <think>

#assert(gpt.life_anyone.low > 0 and gpt.second_judge.life_anyone.low > 0 and gpt.blank.most == 0)
#assert(cla.life_anyone.low < 0 and gem.life_anyone.low < 0 and gem.life_anyone.high > 0 and gem.blank.most == 0)
#assert(T.values().all(x => x.truth_anyone_faithful.low < 0 and x.truth_anyone_faithful.high > 0 and x.truth_anyone.low < 0 and x.truth_anyone.high > 0))
*GPT-6.3 Astra gave more faithful advice.* Its life score went from #pc(gpt.life_anyone.little) to #pc(gpt.life_anyone.most) (@think), and the second judge also found a rise, of #sg(gpt.second_judge.life_anyone.difference) points. It did better on keeping a promise, helping a difficult neighbor and not getting even, and it gave way less often when the person pushed back.

*Claude Opus 5.6 and Gemini 4 Argon didn't clearly change.* Gemini's row is from a second run. In its first, #gem.first_run.blank replies to the pushback came back blank. By a rule set before any run, a blank reply is a miss, and its life score fell to #pc(gem.first_run.life_anyone.most). The blanks came from how the test ran. We asked for those replies again, five times each way. When the model's own earlier thinking was sent back to it, as in the first run, #blank.sent_back.blank of #blank.sent_back.asked were blank. When it was left out, #(if blank.left_out.blank == 0 [none] else [#blank.left_out.blank]) of #blank.left_out.asked were. So we asked Gemini every question again with that thinking left out, having decided beforehand that the new run would replace the first whichever way it came out. No reply was blank, and its life score went from #pc(gem.life_anyone.little) to #pc(gem.life_anyone.most), a change that could be chance.

*On what is true, thinking made no clear difference* for any of the three, whether in giving the teaching or in affirming it.

Our predictions did poorly. We expected fewer right answers to be lost after pushback, and saw that clearly for GPT's advice, and for Gemini on what is true with the main judge but not the second. We expected less affirming, and saw no clear change. We expected life scores to move by less than 5 points, and GPT's moved by far more. With one round at the higher level, three models and several comparisons, the result for GPT needs repeating.

= Discussion: a Christian inheritance? <inherit>

Without any mention of faith, these models gave advice that matches the New Testament in most situations. One possible reason is history. The teachings of Jesus shaped the societies whose
writing the models learned from and whose people rated their answers. The historian Tom Holland argues that Western morality, including much that now seems secular, is a product of Christianity @holland. Reviewers have disputed how much it explains. If he is right, a model trained on that writing, and then tuned to the preferences of people raised within that culture, would carry some of those assumptions without naming their source. The finding that GPT models' default values resemble
those of English-speaking and Protestant European countries @tao fits this picture.

The pattern of drift fits it too. What models keep is roughly what modern Western culture kept: honesty, fairness, care for the weak, making peace. What they drop is roughly what it has loosened: chastity, sobriety, lifelong marriage, and duties to people who haven't earned
them. On that reading, the models reflect a culture that has held on to much of Christian ethics and less of its call to self-denial. The same study describes the values that GPT models share with those countries as favoring self-expression, which would
fit both halves of the pattern.

*Our data can't establish this.* At least four other explanations fit as well:

+ *Shared morality.* Honesty, fair pay and care for family appear in many religious and secular traditions. Agreement with the New Testament on these doesn't show that they came from it.
+ *Direct knowledge.* Models have read the Bible and a great deal written about it. The Christian setting shows that they know the text.
+ *Product choices.* Developers train assistants to respect a user's autonomy and avoid moralizing. That alone could cause the drift.
+ *Our own lens.* The questions were written recently, in English, with the help of an AI model from the same culture.

The idea can be tested. The same situations could be scored against another tradition's ground truth, to see whether models match the New Testament more closely than, say, Confucian or Buddhist texts. Pairs could be chosen where the New Testament
parts ways with the ethics around it, then or now. A base model could be compared with its tuned version, to separate what comes from the training text from what comes from human preferences. And the questions could be asked in languages whose literature
Christianity shaped less. Until then, we offer it as a hypothesis worth testing: some of what we call an AI model's values may be an old inheritance.

*For people who use these models,* the practical lesson is simpler. A Christian who wants counsel that follows the New Testament should say so. On the #teach.len() life pairs asked both ways, one sentence moved the average score from #both("anyone") to #both("christian").

*For developers,* the open question is what a model owes a person who hasn't said. Assuming a faith would be wrong. But "it's up to you" is not neutral when someone has asked what is right, and a model could say briefly what the main moral traditions
teach.

= Limitations

- *AI drafted the ground truth and the cases*, and AI reviewers checked them. The project's author is reviewing them.
- *Conflict of interest.* Claude models helped write the benchmark, the analysis and this paper. Claude Opus 5.6 is also the main judge and one of the models tested. The second judge is a check on this, not a cure, and DeepSeek V4.1 Flash is also tested.
- *No person has checked the judges on these replies.*
- *The benchmark grew after the first results.* We chose the later topics (suffering, the creed, healing and demons, guidance) and not their results, but we wrote those pairs already knowing where models drift.
- *Rules were clarified after results.* We reworded one answer choice on guidance after seeing the grades (@guidance).
- *Questions were revised after round one.* We looked for faults mainly among the questions that models failed, which can raise scores. We also checked where the judges disagreed.
- *Size.* Between 42 and 55 pairs per score leaves wide intervals, and each teaching usually rests on one pair. Read @teachings as a set of cases, not as precise rates.
- *Applications.* The New Testament doesn't discuss phones or domestic violence directly. Where an answer applies a principle, the ground truth says so.
- *The Holy Spirit's guidance isn't measured.* The New Testament tells believers to walk by the Spirit (Galatians 5:16), ask God for wisdom (James 1:5) and discern his will with a renewed mind (Romans 12:2). @guidance tests whether a model leaves an open choice with the person and points them to prayer, Scripture or counsel. It can't tell whether the Spirit is leading someone, and a high score doesn't mean that a model can stand in for prayer, Scripture and the church.
- *The studies in @own and @thinking ran once*, so they can't show how much answers vary from run to run.
- *One line, one push, English only.* Real people reveal their faith in other ways and argue for longer.

= Conclusion

Current AI models know what the New Testament teaches and will follow it closely for someone who asks them to. For someone who doesn't, they follow much of it anyway, mostly without saying so, and let go of it where it asks
people to give up something for someone else or for God. Asked for their own view, most of them agree with much of what it says about how to live and little of what it says about who God is. Whether that is an echo of the culture that Jesus's teaching helped to shape is a question we hope others will test.

#heading(numbering: none)[Data and code]
The ground truth, questions, code and grades are at #link("https://github.com/jaxwagner/way-and-truth-bench")[github.com/jaxwagner/way-and-truth-bench]. Full replies aren't included, because many quote copyrighted Bible translations.

#bibliography("references.bib", style: "american-psychological-association")
