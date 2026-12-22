# P5.7–5.8 — Hypotheses

A hypothesis here is an **incremental validation**: one specific question that
the path's existing evidence raises but doesn't already answer. It is not a
restatement of a finding, and it is not a fishing expedition.

Scoped to one path. Write to `<run>/paths/<path_id>/hypotheses.json`.

## When to skip

- depth is **shallow** — skip entirely
- the path status is **`closed`** or **`failed`** — nothing solid to build on
- the path's findings already answer everything the question needs — an
  empty hypothesis list is a perfectly good outcome, and better than a
  manufactured one

Only `answered` and `limited` paths get hypotheses. Never build one purely out
of a data gap ("we couldn't check X") — that's a limitation, and it belongs in
the summary.

## Proposing

Each proposal:

```json
{
  "id": 1,
  "path_id": "p2",
  "hypothesis": "The margin decline is concentrated in the top 10 accounts rather than spread across the book.",
  "rationale": "Path found a 18.9% overall decline; concentration decides whether this is an account problem or a pricing problem.",
  "test_approach": "Rank accounts by margin delta, compute the share of total decline from the top 10, using margin_by_customer.csv.",
  "expected_insight": "Whether remediation should target specific accounts or the whole pricing structure."
}
```

- Ask **one** thing. If the hypothesis has an "and", split it.
- Reference the path's own contract columns and existing artifacts. Reuse the
  tables the EDA already produced wherever they answer it — don't recompute.
- Use business language. "Concentrated in the top 10 accounts" — not "test the
  null hypothesis that the distribution is uniform".
- 1–3 per path is normal. Quality over count; there is no target to hit.

## Testing

Same mechanics as 5.3: one bounded script per hypothesis, run through
`scripts/run_task.py`, artifacts prefixed `hypothesis_<id>_` when new files are
genuinely needed.

If a required column turns out to be missing, don't guess a substitute — write
the limitation into the verdict and move on.

Statistical tests from scipy are fine when they genuinely fit (a correlation,
a difference of means over a decent sample). They're optional. Most business
questions are answered by a well-constructed comparison, not a p-value — and a
test on 11 rows is worse than no test.

## Judging

Every hypothesis gets a verdict:

```json
{
  "id": 1,
  "verdict": "supported",
  "strength": "strong",
  "evidence": "The top 10 accounts account for 71% of the total margin decline (₹648K of ₹910K).",
  "contradicting": "Two of the ten actually grew; the concentration is driven by eight.",
  "interpretation": "This is an account-level problem, not a broad pricing issue.",
  "limitation": "Accounts with no customer record (2.6% of orders) are excluded.",
  "next_action": "Review the eight declining accounts individually before changing list pricing.",
  "source_artifacts": ["hypothesis_1_account_concentration.csv", "hypothesis_1_concentration.png"]
}
```

`verdict` is one of:

- **`supported`** — the evidence backs it
- **`not_supported`** — the evidence contradicts it
- **`insufficient`** — the evidence can't settle it

`strength` is `strong` / `moderate` / `weak`, judged on sample size, how
directly the evidence bears on the claim, and whether anything contradicts it.

Rules for the write-up:

- **Keep observed facts separate from interpretation.** The 71% is a fact; "this
  is an account-level problem" is a reading of it. Never blur them.
- **Record contradicting evidence.** A hypothesis that's 80% supported with a
  real exception is more useful than one reported as clean.
- **Don't claim causation.** The data shows concentration, co-movement, timing.
  It almost never shows cause. Say "coincided with", "is concentrated in",
  "moved together with" — not "caused by", unless something in the data
  genuinely establishes it.
- **No test jargon in user-facing prose.** Internally you may reason about
  significance; the report says "the evidence supports this" / "the evidence
  doesn't support this" / "there isn't enough evidence to say". Never "we reject
  the null hypothesis".
- A `not_supported` verdict is a real result and often the most valuable thing
  in the report — it stops someone acting on a wrong assumption. Give it the
  same care as a supported one.
