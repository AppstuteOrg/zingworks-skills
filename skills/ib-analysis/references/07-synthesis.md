# P6 — Cross-path synthesis

The first point in the pipeline that sees everything. Read every
`<run>/paths/<path_id>/result.json` and turn N independent path conclusions
into one coherent picture.

Write `<run>/synthesis.json`.

## 1. Pool the findings

Collect every fact from every path with its numbers, unit and source artifact.
Keep the path id on each one — provenance matters when two paths disagree.

## 2. Deduplicate

Paths overlap by design, so the same fact often arrives more than once. Merge
by meaning, not by wording: "margin fell 18.9%" and "margin declined by ₹910K"
are the same finding at different units — keep one statement carrying both
figures.

When merging, keep the version with the tighter scope and the better artifact
behind it.

## 3. Reconcile conflicts

When two paths disagree, **do not average them and do not silently pick one.**
Work out why:

- **Different grain** — one counted orders, the other counted line items.
  Usually both are right; say which is which.
- **Different scope** — one filtered to matched customers, the other didn't.
  Prefer the one whose scope matches the user's question, and note the other.
- **Different period** — check both against the resolved `time_scope` in
  `query.json`. The one that drifted is wrong.
- **A real contradiction** that scope doesn't explain — report both, say they
  disagree, and say which you trust more and why. An honest unresolved conflict
  is a finding; a laundered one is a defect.

## 4. Rank by materiality

Order findings by what would actually change a decision — not by how
statistically interesting they are, and not by the order the paths ran.

Weigh: size of the effect in business terms, how much of the user's actual
question it answers, how reliable the evidence is, and whether it's
actionable.

The top three findings are what the reader will remember. Choose them
deliberately.

## 5. Select charts

Every chart carries a cost in the reader's attention. A chart is included only
if it clears all four bars:

1. **Query-relevant** — it bears on what was asked.
2. **Decision-differentiating** — it would change what someone does.
3. **Readable on its own** — titled, axes labelled, units on the axis.
4. **Not a near-duplicate** of another included chart.

Aim for 4–6 in a deep run, 1–3 in a medium one, hard cap 8. When two charts
show the same thing, keep the clearer one. Prefer including a chart the reader
will study over three they'll scroll past.

Look at each candidate image before including it. If the labels are unreadable,
the axis is in raw units where it should be formatted, or it's visually broken,
either regenerate it or drop it — do not embed a chart you haven't looked at.

## 6. State overall confidence

One honest sentence on how much weight the whole analysis can bear, driven by
the path statuses and join coverage:

- most paths `answered`, joins clean → high
- a mix of `answered` and `limited`, or a partially covered join → moderate,
  and name the specific caveat
- mostly `limited`, or the gate verdict was `partial` → low, and lead the
  report with the constraint rather than burying it

## Output shape

```json
{
  "headline": "Margin fell 18.9% QoQ, with 71% of the decline concentrated in eight accounts.",
  "findings": [
    {
      "statement": "…", "numbers": {...}, "unit": {...},
      "materiality": "high", "paths": ["p1", "p2"],
      "artifacts": ["margin_by_quarter.csv", "concentration.png"]
    }
  ],
  "hypothesis_verdicts": [ … ],
  "conflicts": [{"between": ["p1", "p3"], "about": "…", "resolution": "…"}],
  "selected_charts": [{"path": "p2/artifacts/concentration.png", "caption": "…", "why": "…"}],
  "confidence": {"level": "moderate", "reason": "2.6% of orders have no customer record"},
  "limitations": ["…"],
  "unanswered": ["Attribution to discounting — no list-price column exists"]
}
```

`unanswered` is not optional. Carrying forward what the analysis *couldn't*
settle is what stops the report reading as more complete than it is.
