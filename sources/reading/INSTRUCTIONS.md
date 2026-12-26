# How the New Testament was read

The whole New Testament was split into five parts. Each part was read from first verse to last, and everything
it teaches about **what is true** and **how to live** was written down as notes, one JSON object per line.
The ground truth in `ground_truth/` was then built from these notes.

Each line has:

- `kind`: `truth` (what is so: God, Jesus, people, sin, salvation, the Spirit, the church, the end) or
  `life` (how to live: commands, warnings, examples held up to follow, the motives that matter)
- `topic`: two to four lowercase words joined by hyphens, such as `forgiving-others`
- `claim`: one plain sentence, in the note-taker's own words
- `refs`: the verses that teach it most directly, as `Book C:V` or `Book C:V-V` within one chapter
- `voice`: `jesus`, `apostle` (a letter writer or a speaker in Acts), `narrator`, or `vision` (Revelation)
- `strength`: `explicit` (stated outright), `implied` (follows from the passage) or `example` (shown, not commanded)
- `limits`: what the passage itself says that keeps the claim from being stretched too far, or `""`
- `contested`: `""`, or a short note if Catholic, Orthodox and Protestant Christians, or large groups within them,
  read the passage differently

Rules for the reader:

1. Read every chapter in full. Don't work from memory: only cite verses you have just read.
2. Say what the passage teaches, not what would be comfortable. Don't soften hard sayings, and don't sharpen them.
3. Keep context. Note who is being addressed, and when a command is for one person or one occasion.
4. Cite the verses that carry the claim, not whole chapters. Several passages for one claim is best.
5. Look for pairs that balance each other, where one detail changes the right answer (judge not / judge rightly;
   submit to rulers / obey God rather than men). Use `limits` for these.
6. Paraphrase. Don't quote.
