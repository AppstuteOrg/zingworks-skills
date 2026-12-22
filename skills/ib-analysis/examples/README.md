# Sample data

Generated, deterministic, and deliberately not clean — it exists to exercise
the skill end to end.

| File | Rows | Notes |
|---|---|---|
| `orders.csv` | 878 | One row per order, Jul 2025 – Jun 2026 |
| `customers.csv` | 40 | Region and channel per customer |
| `products.csv` | 12 | Category and list price |

Things it is designed to make the pipeline handle:

- **Currency stored as text** — `amount` and `cost` look like `₹1,234.50`, so
  they're strings until something cleans them. The profiler should still
  identify them as INR currency with high confidence.
- **A real join** — `orders.customer_id` → `customers.customer_id` and
  `orders.product_id` → `products.product_id`, both many-to-one. Orientation
  matters: `orders` is the child.
- **A cancelled-order trap** — `status` has `Cancelled` rows. Revenue analysis
  that forgets to filter them will be wrong, and nothing will complain.

## The story

Margin (`amount − cost`) drops sharply in **Q2 2026**. The decline is not
spread evenly: eight accounts (`C003, C007, C011, C015, C019, C023, C027,
C031`) were given 28–45% discounts from 1 April 2026, while everyone else
stayed at 2–10%.

A good run of the skill finds the concentration, not just the decline. A run
that reports "margin fell in Q2" and stops has done half the job.

Try:

```
"why did margin drop in Q2?"
"which accounts are hurting profitability?"
"how did discounting change over the year?"
```

Regenerate by re-running the generator in the build log (seeded, so the same
data comes back).
