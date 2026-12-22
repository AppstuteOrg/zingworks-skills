# P5 — Investigating one path

Everything here is scoped to a **single path**. Its folder is
`<run>/paths/<path_id>/`, and nothing in this phase may read another path's
working state. That isolation is what lets paths run concurrently, and it's
also what keeps each path's conclusion honest — it stands on its own evidence.

```
<run>/paths/p2/
├── contract.json      # what the data actually supports (5.1)
├── tasks/             # the scripts you generated
├── artifacts/         # tables and charts the scripts produced
├── facts.json         # observed facts with numbers (5.4)
├── summary.md         # this path's EDA summary (5.6)
├── hypotheses.json    # proposals and verdicts (5.7–5.8)
└── result.json        # the bundle P6 reads (5.9)
```

## 5.1 — Discovery: find out what's really there

Never plan analysis against the domain dictionary alone. The dictionary says
what columns *mean*; discovery establishes what they *contain* right now.

Run small probes, **one bounded operation per script**:

1. read the path's tables, record physical columns, dtypes, row counts
2. parse the date field, record actual coverage including the maximum date
3. check the join key overlap the path depends on
4. write `contract.json`

Never bundle all four into one script. Never put outlier detection, multi-join
assessment or narrative commentary in a discovery probe — those are analysis.

```json
{
  "path_id": "p2",
  "tables": {"orders.csv": {"rows": 48211, "columns": ["order_id", "…"]}},
  "date_coverage": {"column": "order_date", "min": "2024-01-02", "max": "2026-06-30"},
  "joins": [{"child": "orders.customer_id", "parent": "customers.id", "overlap_pct": 97.4}],
  "viability": "viable",
  "notes": ["2.6% of orders have no matching customer; bucket them as Unclassified"]
}
```

`viability` is one of three values, and the thresholds matter:

- **`viable`** — the primary measure can be computed.
- **`limited`** — a key join covers 50–90%, or an optional field is missing.
  **A limited contract is still viable.** Analyse the matched rows, label the
  rest `Unclassified`, and carry the caveat forward. Do not skip the path.
- **`not_viable`** — the primary measure's field is absent entirely, or a
  required join covers under 10%. Only then does the path close.

## 5.2 — Plan this cycle's tasks

Discovery tasks first, then analysis tasks that consume the contract. Each task:

```json
{
  "task_id": 3,
  "type": "analysis",
  "description": "Contribution to margin decline by product, current vs prior quarter",
  "operation": "group by product, compute margin delta, rank descending, save top 20",
  "inputs": ["orders.csv", "products.csv"],
  "minimum_evidence": "order_date, amount, cost, product_id present and joinable",
  "fallback_scope": "if product join is partial, analyse matched orders and report the unmatched share",
  "expected_artifacts": ["margin_by_product.csv"],
  "visual_requirement": "required"
}
```

- **One bounded operation per task.** If the description needs "and" twice,
  split it.
- **Every analysis task needs `minimum_evidence` and `fallback_scope`.** The
  fallback is what stops a partial join from silently killing the path.
- Omit a task only when its specific measure genuinely cannot be computed
  without producing something misleading. Not because it's inconvenient.
- If the path's `visual_opportunity` is `required` or `helpful`, add chart
  tasks **after** the summary-table task, reading the table the earlier task
  wrote. 1–3 complementary charts per path — never near-duplicates.
- Preserve the resolved time scope from `query.json` exactly. Filter before
  aggregating, and state the date range in the output. Never quietly substitute
  the dataset's own min/max for the period the user asked about.

## 5.3 — Generate, run, retry

Write each script to `tasks/`, then run it:

```
python scripts/run_task.py --script <run>/paths/p2/tasks/task_03.py \
  --workdir <run>/paths/p2/artifacts --timeout 120
```

Scripts must:

- read data with paths relative to the data folder, write outputs into the
  working directory (the sandbox sets cwd to `artifacts/`)
- print the key numbers they computed — stdout is evidence, not decoration
- save tables as CSV and charts as PNG, with descriptive filenames
- use only pandas, numpy, matplotlib, seaborn, scipy

The sandbox blocks network access, so don't attempt to fetch anything. If a
script needs a package that isn't installed, that's a planning error — rework
the task with what's available.

**On failure**, read `error_tail` and fix the actual cause. The retry budget is
1 / 2 / 3 attempts by depth. Common causes, in order of frequency: a column
name that doesn't match the contract, a dtype that needed coercion (currency
strings are text until you clean them), an empty frame after filtering, a join
that produced zero rows. If two attempts fail the same way, the task is wrong —
replan it smaller rather than retrying a third time.

## 5.4 — Record the facts

After each task, extract what was actually observed into `facts.json`:

```json
{
  "fact": "Margin fell from ₹4.82M to ₹3.91M quarter over quarter, a 18.9% decline.",
  "numbers": {"prior": 4820000, "current": 3910000, "delta_pct": -18.9},
  "unit": {"kind": "currency", "currency_code": "INR"},
  "source_artifact": "margin_by_quarter.csv",
  "task_id": 2
}
```

Numbers, not adjectives. "Margin declined significantly" is not a fact;
"margin fell 18.9%" is. Every fact names the artifact it came from — P6 and P7
use that to avoid repeating a number nobody can trace. Carry the unit with the
number; that's how currency survives to the report.

## 5.5 — Review the path

After a cycle, judge the path and set its status:

| Status | Meaning |
|---|---|
| `answered` | Success criteria met with reliable evidence |
| `limited` | Partial answer, documented gaps — still valuable |
| `closed` | The primary measure is provably impossible (field absent) |
| `failed` | No usable evidence and no recovery left |
| `in_progress` | Needs another cycle |

Rules that matter:

- **Execution errors are not `failed`.** If every task errored on syntax or a
  wrong column name but the contract says the fields exist, the status is
  `in_progress` — replan smaller tasks for cycle 2.
- **Judge each task separately** as run / adapt / omit. Don't close a whole
  path because one optional field is missing.
- **Capture findings even when the criteria weren't fully met.** A path that
  answered half the question has real value.
- If the path needs another cycle and has budget (`max_cycles`), go back to
  5.2. Otherwise move on.

## 5.6 — Path summary

Write `summary.md` for **this path only**. Posture matters:

- **Lead with what the data does show.** Never open with "no conclusions can be
  drawn" or with data-readiness commentary.
- State the evidence — the tables, trends, counts, segment patterns, with their
  numbers and units.
- **Only after** the findings, note the gaps that stop it being complete.
- If the path closed or failed, say what *was* verified, not only what failed.
- If `visual_opportunity` was `required` but no chart was produced, say a chart
  would have helped and why there isn't one.

Keep it decision-focused and short. This summary, not the raw artifacts, is
what P6 mostly reads.

## 5.7–5.8 — Hypotheses

Open `references/06-hypotheses.md`. Skip entirely for shallow depth, and for
any path whose status is `closed` or `failed`.

## 5.9 — Result bundle

Write `result.json`: path id and question, final status, the facts, the summary
text, hypothesis verdicts, and the artifact paths with their kinds. This bundle
is the **only** thing P6 reads from the path — if something isn't in it, it
won't reach the report.
