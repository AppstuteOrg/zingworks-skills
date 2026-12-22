# P7 — Narrate and present

The question is not "how do I write up everything I did". It's **what does
this person need to see now**. Most of what the run produced is working
material; the report is the subset that changes what they know.

Read `references/09-formatting-fidelity.md` alongside this one — it is not
optional polish, it's part of being correct.

## Choose the shape from the question

There is no fixed report template. Pick the form the question deserves:

| The question is… | Give them… |
|---|---|
| A lookup — "what was Q2 revenue?" | The number, in a sentence, with its period and unit. Maybe one chart. No report file. |
| A comparison — "how did regions compare?" | The ranked comparison up front, one chart, a short note on anything anomalous. |
| An investigation — "why did margin drop?" | Finding, evidence, what it means, what to do. The full structure below. |
| An exploration — "what's interesting here?" | The three most decision-relevant things found, each with its evidence. Say what you looked at and didn't pursue. |
| A check — "does this data support X?" | A direct yes/no/partly, then the evidence behind it. |

Shallow depth almost never warrants a report file. Answer in chat, save any
chart next to the data, and stop. Writing a five-section report for "how many
orders were there" is a failure of judgement, not thoroughness.

## Structure for a full report

When the question earns a report, this ordering works because it front-loads
the conclusion:

1. **The answer** — 2–4 sentences. What the analysis found, in business terms,
   with the headline numbers. Someone reading only this must come away with the
   right conclusion.
2. **What the evidence shows** — the ranked findings from synthesis, each with
   its numbers and its chart or table. This is the body.
3. **What it means** — interpretation, kept visibly separate from the facts
   above.
4. **What to do** — concrete next actions, only where the evidence supports
   them. Omit the section entirely rather than padding it with generic advice.
5. **What this doesn't cover** — scope, limitations, unanswered questions,
   confidence. Never omit this one.

Adapt freely — merge 3 and 4 when they're short, drop 4 when the analysis is
purely descriptive. The ordering principle (answer → evidence → meaning →
caveats) is what matters, not the section count.

## Writing rules

- **Lead with the finding, not the method.** "Margin fell 18.9%, concentrated
  in eight accounts" — not "We analysed the orders table across three paths".
  Nobody wants the tour.
- **Every number traces to an artifact.** If it isn't in `synthesis.json`, it
  doesn't belong in the report.
- **Facts and interpretation stay separate.** "Revenue fell 12%" is a fact.
  "Because the North team lost two reps" is a claim the data probably can't
  support. Mark interpretation as interpretation.
- **No causal language the data can't carry.** "Coincided with", "is
  concentrated in", "moved together with" — not "caused by", "drove",
  "because of", unless the data genuinely establishes it.
- **No test jargon.** "The evidence supports this" / "doesn't support this" /
  "isn't enough to say". Never p-values or null hypotheses in the prose.
- **Limitations go at the end, not the start.** Lead with what you found. A
  report opening with "the data had several quality issues" buries the value.
  The exception: when the gate verdict was `partial`, the scope constraint goes
  in the answer up front — the reader must not think they're getting more than
  they are.
- **Don't narrate the pipeline.** No "in phase 5 we generated tasks". The
  reader doesn't care how the sausage was made.

## Charts

Embed the charts selected in P6, nothing else. Each one needs a caption saying
what it shows and why it's there. Place it next to the finding it supports, not
in a gallery at the end.

Look at every chart before embedding it. An unreadable chart is worse than no
chart.

## The file

Write `<run>/report.html` using `templates/report.html` as the shell, and copy
the selected chart PNGs next to it so the file is self-contained and portable.
Reference them with bare relative filenames.

Also copy the report to the data folder as `analysis_report.html` — the user
shouldn't have to dig into `.ib/` to find their deliverable.

## Always finish in chat

Whatever else you produced, end with the direct answer in a few sentences, and
the path to the report. Lead with the answer.

> Margin fell 18.9% quarter over quarter (₹4.82M → ₹3.91M), and 71% of that
> decline came from eight accounts rather than being spread across the book.
> Two of the top ten actually grew. Worth reviewing those eight before touching
> list pricing. Full report: `analysis_report.html`
>
> One caveat: 2.6% of orders have no customer record and sit outside the
> account breakdown.
