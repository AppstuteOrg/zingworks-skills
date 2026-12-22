# P2 — Domain dictionary

A domain dictionary says what every column *means* in business terms and how
the tables relate. Everything downstream depends on it: path planning picks
fields from it, the feasibility gate decides against it, and the report's
wording comes from it. A vague dictionary produces a vague analysis.

Write it once per folder and reuse it. It lives at
`<data folder>/domain_dictionary.json` — beside the data, not inside `.ib/`,
so it survives runs and the user can edit it by hand.

**Skip this phase** if the file already exists and the `sha256` values in the
current `profile.json` match the previous run's. Re-read it instead. Only
regenerate when the data changed or the user asks.

## Step 1 — Read the profile, not the files

Everything you need is in `profile.json`: dtypes, null counts, cardinality,
sample values, top values, ranges, unit hints. Look at **every column in every
table**. If a column's meaning is genuinely unclear, it is fine to run a small
script through `scripts/run_task.py` to look at more rows — but usually the
profile is enough, and it already counted things you'd otherwise eyeball wrong.

## Step 2 — Find the relationships first

`profile.json` gives you `candidate_relationships`, already measured:

```json
{
  "child_source": "orders.csv", "child_column": "customer_id",
  "parent_source": "customers.csv", "parent_column": "id",
  "value_overlap_pct": 97.4, "name_affinity": "entity_named", "confidence": "high"
}
```

That `value_overlap_pct` is real: the profiler compared the actual value sets.
Trust it over your own reading of the column names.

- **≥90% overlap** — a real join. Record it.
- **50–90%** — a real join with unmatched rows. Record it, and note the gap in
  `underlying_conditions_about_dataset`; analysis in P5 must bucket the
  unmatched rows rather than dropping them silently.
- **<50%** — don't record it as a relationship. Mention it as a possibility in
  the file's conditions if it looks intentional.

Do this before writing descriptions: knowing `customer_id` points at
`customers.id` changes how you describe both columns.

**If there are no relationships** (a single table, or genuinely unrelated
files), omit the `relationships` key entirely. Don't write an empty list.

## Step 3 — Write the descriptions

- **Never restate the column name.** "Column `amount`…" or "The `region`
  field…" is wrong. Say what the value represents.
- **Use the evidence in the profile** — `top_values` gives you the actual
  categories; `numeric` gives you the real range; `null_pct` tells you whether
  blank means "unknown" or "not applicable". Don't invent meaning the data
  doesn't support.
- **Identifiers**: say which entity it identifies and whether it's unique per
  row.
- **Categoricals**: name 3–8 of the actual values from `top_values` and what
  they indicate.
- **Dates**: say which business event the timestamp marks — infer from the
  column name and its neighbours — and give the observed range.
- **Numeric measures**: state the unit. **A bare "numeric value" is not a
  description.** If `unit_hint` says currency, name the currency (or say it's
  not determinable). If it's a percentage, say whether it's 0–1 or 0–100.
- **Hedge when uncertain**: "appears to represent…", "likely…". Don't present
  a guess as a fact.
- 1–2 sentences per column. Same for the file and domain descriptions.

## Step 4 — The exact shape

```json
{
  "domain": "1-2 sentences on the overall dataset and business area",
  "data_set_files": {
    "sales.csv": {
      "description": "1-2 sentences on this specific table",
      "columns": {
        "order_id": "string | Unique identifier for each order.",
        "amount": "float | Order value in Indian rupees, including tax."
      },
      "underlying_conditions_about_dataset": [
        "one row per completed order",
        "returns are not represented in this table"
      ],
      "units": {
        "amount": {
          "kind": "currency", "currency_code": "INR", "symbol": "₹",
          "confidence": "high", "decimal_convention": "anglo"
        }
      }
    }
  },
  "relationships": {
    "foreign_keys": [
      {
        "child_dataset": "orders.csv", "child_column": "customer_id",
        "parent_dataset": "customers.csv", "parent_column": "id",
        "relationship_type": "aggregation", "cardinality": "many-to-one",
        "business_meaning": "Each order belongs to one customer."
      }
    ]
  }
}
```

Format rules that are easy to get subtly wrong:

- Keys of `data_set_files` are the **exact `source` values from
  `profile.json`** — `sales.csv`, or `book.xlsx#Q1` for an Excel sheet.
- Each `columns` value is a **single string**, `"<dtype> | <description>"`.
  Not a nested object. `dtype` is one of `int`, `float`, `string`,
  `datetime`, `boolean`.
- `underlying_conditions_about_dataset` is always a list of strings; use `[]`
  if nothing applies.
- **`units` carries `unit_hint` forward** — copy it for every column that has
  one. This is the machine-readable channel the formatting pass in P7 reads;
  the prose description alone is not enough.
- `relationship_type` is `aggregation` by default. Use `composition` only when
  the child genuinely cannot exist without the parent (order lines within an
  order).
- `cardinality` is almost always `many-to-one` for a foreign key.

## Step 5 — Validate before saving

```
python scripts/validate_domain_dict.py --dict <data folder>/domain_dictionary.json --profile <run>/profile.json
```

This catches the failure that matters most: **describing a column that doesn't
exist**. It also enforces the shape rules above, and warns about descriptions
that restate the column name, currencies with no symbol or code, and real
columns you left undescribed.

Fix every error and re-run until it passes. Warnings are judgement calls —
undescribed columns are fine if they're genuinely irrelevant, but read the list
before dismissing it.

Then tell the user briefly what you found — table count, whether relationships
were detected, anything odd — rather than pasting the JSON back at them.
