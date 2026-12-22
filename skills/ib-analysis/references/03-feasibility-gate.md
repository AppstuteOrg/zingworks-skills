# P3 — Understand the question, then decide if the data can answer it

Cheapest high-value step in the pipeline. Everything after this is expensive;
this is where you find out whether it's worth spending.

Write the output to `<run>/query.json`.

## Step 1 — Read what was actually asked

Extract, from the user's words plus the domain dictionary:

```json
{
  "original_query": "why did margin drop in the north region last quarter?",
  "intent": "explain a decline in a specific measure, scoped to one segment and period",
  "measures": ["margin"],
  "entities": ["region = North"],
  "time_scope": {"stated": "last quarter", "resolved": "2026-04-01 to 2026-06-30", "basis": "max date in orders.csv is 2026-06-30"},
  "comparison": "quarter over quarter",
  "depth": "deep",
  "feasibility": { … }
}
```

Two things to get right:

**Resolve the time scope against the data, not the calendar.** "Last quarter"
means the last quarter *present in the data*. Take it from the relevant
`datetime` column's `max` in the profile and say so in `basis`. If the data
ends in June and the user asks about "this month", tell them — that mismatch
is usually the most useful thing you'll say all session.

**If the question is genuinely ambiguous, ask — once.** One round, batched
into a single message, only when the ambiguity would change the answer
materially (which of two margin columns; whether "top customers" means by
revenue or by volume). Don't interrogate; if you can pick a reasonable reading
and say which you picked, do that instead.

## Step 2 — Set the depth

Depth sizes the whole run. Score it:

- **+1 each**: the question is long or multi-clause; it names more than one
  measure; it names more than one segment dimension; it asks for a comparison
  across time or groups.
- **+1 each** for words that imply investigation rather than lookup: *why,
  root cause, driver, explain, cohort, segment, trend, forecast, correlation,
  impact, compare, breakdown*.
- **0** for pure lookups: *how many, what was the total, list the top 5*.

| Score | Depth | Shape of the run |
|---|---|---|
| 0–1 | **shallow** | 1 path, 1 cycle, no hypotheses, answer in chat |
| 2–3 | **medium** | 2–3 paths, 2 cycles, hypotheses on the strongest path, short report |
| 4+ | **deep** | 3–5 paths, 2 cycles, hypotheses per answered path, full report |

When torn, go lower and offer to go deeper. An unnecessary deep run wastes
minutes of the user's time; a shallow answer that turns out to be enough costs
nothing.

## Step 3 — The gate

For each measure and dimension the question needs, check the domain dictionary
and profile for a column that actually supplies it. Then return one verdict:

### `answerable`
Every measure and dimension the question needs exists. Proceed to P4.

### `partial`
Some of it exists. Proceed — but state the reduced scope up front, in the
answer, not buried at the end. Example: *"I can show the margin decline by
region and month. I can't attribute it to discounting — there's no discount or
list-price column, only final amounts."*

Be specific about what you're dropping and why. "Partial" is the most common
real-world verdict and is perfectly respectable; a vague "some data was
missing" is not.

### `not_answerable`
The central measure isn't in the data at all. **Stop here.** Don't run paths,
don't produce a report.

Say, in plain language:
1. What's missing — the specific concept, not a column name the user never
   chose.
2. What you checked — the tables and columns you looked at.
3. What *is* there, in case it's a useful second best: *"There's no cost
   column, so margin can't be computed. Revenue by region and month is
   available if that's useful."*
4. What would unblock it — which file or column they'd need to add.

Write `query.json` with the verdict either way, then stop.

## Things that look answerable but aren't

- **Margin/profit with no cost column.** Revenue alone can't produce margin.
- **"Why" questions where the data has no candidate causes.** You can show
  *what* changed and where it concentrated; you cannot show *why* from a single
  fact table with no driver columns. Say which you're doing — this is the most
  common way an analysis quietly overclaims.
- **Trends with no date column**, or a date column covering one period.
- **Per-customer analysis where the join is <50% covered** — the answer would
  describe only the matched half. Downgrade to `partial` and say so.
- **Comparisons against a target, budget or prior year that isn't in the
  files.** The data has actuals only.
- **Currency mixing.** If a table holds several currencies
  (`currency_codes_present` has more than one) and there's no conversion rate,
  totals across currencies are meaningless. Either split by currency or call
  it `partial`.
