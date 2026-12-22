# P4 — Plan the exploration paths

A path is one business question worth pursuing on its own, with its own
evidence and its own conclusion. Plan **paths, not tasks** — the individual
scripts get planned inside each path, once you know what the data actually
supports.

Write the result to `<run>/paths.json`.

## How many

From the depth set in P3: shallow → 1, medium → 2–3, deep → 3–5. Don't pad to
hit a number. Three good paths beat five where two are filler.

## What makes a good set of paths

Each path should be able to fail without taking the others down, and together
they should cover the question from genuinely different angles — not the same
angle at three levels of zoom.

For "why did margin drop in the north region last quarter", a good set is:

- **p1** — How did margin actually move? Magnitude, timing, and whether the
  drop is a step change or a drift.
- **p2** — Is it concentrated? Which products, customers or channels account
  for most of the decline.
- **p3** — Is it price or mix? Whether average selling price fell, or the sales
  mix shifted toward lower-margin lines.

A bad set is three variations of "show margin by month".

Avoid planning several independent full-discovery paths over the same table —
do the discovery once in the first path that needs it, and let later paths
reference its contract.

## Path shape

```json
{
  "path_id": "p2",
  "business_question": "Is the margin decline concentrated in particular products or customers?",
  "decision_relevance": "Determines whether this is a portfolio problem or a few accounts.",
  "priority": "high",
  "scope": ["orders.csv", "products.csv"],
  "fields": ["order_date", "amount", "cost", "product_id", "customer_id"],
  "success_criteria": "A ranked contribution-to-decline table by product and by customer, for the resolved period.",
  "stop_conditions": "Close only if neither product nor customer can be joined to orders at all.",
  "visual_opportunity": "required",
  "visual_reason": "Concentration reads far better as a ranked bar than a table.",
  "max_cycles": 2
}
```

Rules for the fields:

- **`fields`** must be real column names from `profile.json`. Never invent one,
  and never guess a plausible substitute for one that isn't there.
- **`success_criteria`** describes the evidence that would answer the path —
  what table or chart, at what grain, over what period. Not "understand
  margin".
- **`stop_conditions`** should be narrow. A path closes only when its *primary
  measure cannot be computed at all* — not because an optional field is
  missing, and never because a first attempt errored.
- **`visual_opportunity`** is `required`, `helpful` or `not_needed`. Trends,
  comparisons and concentration are `required`; a single number is
  `not_needed`.
- **`max_cycles`** is 1 for shallow, 2 otherwise.

Order the list by decision value — the path most likely to change what the user
does goes first. If the run has to stop early, you want the important one done.

## Two constraints worth respecting

- **Charts**: a deep run should aim for 4–6 charts that each earn their place
  across the whole analysis; hard cap 8. Plan `visual_opportunity` accordingly
  rather than letting every path produce three near-identical bars.
- **No machine learning.** No `sklearn`, no model fitting, no `pip install`.
  The allowed toolkit is pandas, numpy, matplotlib, seaborn and scipy. If a
  question seems to need prediction, reframe it as description of what already
  happened and say why.

## Before moving on

Sanity-check the plan against the gate verdict from P3. If P3 said `partial`
because cost data is missing, no path should have "margin" as its primary
measure — the paths must reflect the scope you already told the user you'd
deliver.
