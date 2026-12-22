# P1 — Profiling

Run the profiler. Don't write your own; don't skim the files by hand first.

```
python scripts/profile_data.py --dir <data folder> --out <run folder>/profile.json
```

It reads every `.csv`, `.tsv`, `.xlsx` and `.xls` in the folder (each Excel
sheet becomes its own table, keyed `book.xlsx#SheetName`), and writes JSON.
It is deterministic — same files in, same evidence out — which is why every
later phase treats it as ground truth instead of re-deriving things.

## What you get back

Per table: `rows`, `columns`, `header_row`, `sha256`, and a `column_profiles`
list. Per column, the fields worth paying attention to:

| Field | Why it matters |
|---|---|
| `dtype` | `int` / `float` / `string` / `datetime` / `boolean` — the profiler's read, not pandas' raw dtype |
| `stored_as_text` | The column *is* numeric or a date but was stored as text (currency strings, `1,234.50`, `2026-01-05`) |
| `null_count`, `null_pct` | Real nullability, not a guess from ten rows |
| `unique_count`, `unique_pct` | Cardinality — what separates an identifier from a category |
| `is_unique` | Mechanical fact: every value distinct, no nulls |
| `is_candidate_key` | Interpretation: unique *and* plausibly a key (see below) |
| `sample_values` | Actual values, verbatim, as they appear in the file |
| `top_values` | For columns with ≤25 distinct values — the real categories and their counts |
| `numeric` | min / max / mean / median / zeros / negatives |
| `datetime` | min / max / `coverage_days` / inferred format |
| `unit_hint` | **What the number means** — currency, percentage, count, physical unit |

Per table there are also convenience rollups: `candidate_keys`, `date_columns`,
`measure_columns`, `monetary_columns`.

## `is_unique` vs `is_candidate_key`

In a 3-row table every column is distinct, so uniqueness alone proves nothing.
`is_unique` is the raw fact; `is_candidate_key` additionally requires an
identifier-shaped type and either an identifier-ish name or enough rows for
uniqueness to mean something. Trust `is_candidate_key` when planning joins.
Use `is_unique` only when you have another reason to believe it.

## `unit_hint` — read this before describing any number

This is what stops the final report saying "revenue of 4820" when the data
says ₹4,820.

```json
"unit_hint": {
  "kind": "currency",
  "symbol": "₹",
  "currency_code": "INR",
  "confidence": "high",
  "evidence": "currency symbol present in the raw values",
  "decimal_convention": "anglo"
}
```

`confidence` is the part to respect:

- **high** — the symbol or `%` is literally in the values. Treat as fact.
- **ambiguous** — a `$` was found but could be USD, CAD, AUD, SGD… Say
  "dollars" and note the currency isn't determinable from the data. Never
  silently print "USD".
- **medium** — inferred from the column name (`distance_km`, `order_count`).
- **low** — the name looks monetary (`total_revenue`) but no currency appears
  anywhere. Say the figures are monetary but the currency is unstated.

Also check `currency_codes_present` on any column named like `currency`/`ccy` —
that tells you which currency the money columns in that table are in, and
whether the table mixes several (which means you must never sum them without
converting or splitting).

Carry every `unit_hint` into the domain dictionary in P2. If it dies here, the
report will get the formatting wrong and there'll be nothing to catch it.

## Sanity checks before moving on

- `warnings` non-empty? A file may have failed to parse — say so rather than
  quietly analysing a subset.
- `sampled: true` on a table? It's bigger than the row cap; `rows` is the true
  count but the profile was built from the first N. Note it.
- `header_row` > 0? The file had title rows above the real header. Worth
  mentioning to the user — it often means the file is an export from a report
  tool and may have footer/total rows at the bottom too. Check for those.
- A column typed `string` that you expected to be numeric, with
  `stored_as_text` absent, means the values are genuinely messy (mixed units,
  free text, `N/A` variants). Plan a cleaning step in P5 rather than assuming.
- `candidate_relationships` is the deterministic join evidence — real measured
  value overlap between columns across tables, not name-matching. Use it in P2
  rather than guessing which columns join.
