# Formatting fidelity

A number without its unit is not a finding — it's a liability. "Revenue of
4820" is wrong in a way that "₹4,820" is not, and getting this wrong quietly
destroys trust in an otherwise correct analysis.

This runs as a **final pass over the report before you show it**, but the
information it needs is collected all the way back in P1.

## Where the information comes from

| Phase | What it does |
|---|---|
| P1 | Detects symbols in raw values, ISO codes, name patterns, decimal convention, percent scale → `unit_hint` |
| P2 | Copies `unit_hint` into the domain dictionary's `units` block |
| P5 | Carries the unit alongside every number in `facts.json` |
| P6 | Keeps it on each synthesised finding |
| P7 | **Enforces it here** |

If a number reaches the report without a unit, the chain broke — go back and
find where rather than guessing at the report stage.

## Currency

- **Use the symbol or code the data actually contains.** `₹` means rupees.
  Don't convert it to `$`, don't "normalise" it, don't drop it.
- **`confidence: ambiguous`** (a bare `$`) — write "dollars" or use `$` and add
  one line saying the specific currency isn't determinable from the data. Never
  silently print "USD".
- **`confidence: low`** (name looks monetary, no symbol anywhere) — present the
  figures as monetary and state once that the currency isn't specified in the
  source.
- **Symbol position** follows the currency's convention: `₹4,820`, `$4,820`,
  `€4.820,00`, `4 820 kr`.
- **Mixed currencies in one table** (`currency_codes_present` has more than
  one) — **never sum them.** Either split the finding by currency or state that
  totals are not comparable. There is no exchange rate in the data.
- **Scale words**: `₹4.82M` is fine in a headline if you've said the unit; be
  consistent — don't mix `4.82M` and `4,820,000` in the same report.

## Decimal and thousands conventions

Respect what the source used (`decimal_convention` in the unit hint). A file
using `1.234,56` is European; rendering its numbers as `1,234.56` changes their
meaning to anyone who knows the source. Pick the source's convention and hold
it consistently through the whole report.

## Percentages

- Check `scale` on the hint. `fraction_0_1` values must be multiplied by 100
  before being written with a `%`. Getting this wrong turns 12% into 0.12%.
- Say which kind of percentage it is: a share of total, a growth rate, or a
  margin. "Down 5%" and "down 5 percentage points" are different claims — use
  the right one.
- Percentages of a small base are misleading. "+300%" on a base of 2 orders
  needs the base shown alongside it.

## Precision

- Match precision to materiality: `₹4.82M`, not `₹4,823,914.27`. Money in a
  headline rarely needs more than 3 significant figures.
- Percentages: one decimal place is almost always right.
- **Never show more precision than the input has.** If amounts are whole
  rupees, a mean of `4823.7142857` is false precision — round it.
- Keep full precision in the CSV artifacts; round only for display.

## Dates

- Use the format the source used, or an unambiguous one (`2026-06-30`, or
  `30 Jun 2026`). Never `06/07/2026` — that's two different dates depending on
  the reader.
- **Always state the period a number covers.** "Revenue was ₹4.8M" is
  incomplete; "Revenue was ₹4.8M in Q2 2026 (1 Apr – 30 Jun)" is a finding.
- If the requested period and the available data differ, say so wherever the
  number appears, not once in a footnote.

## Other units

Physical units from the hint (`km`, `kg`, `hrs`) go on every figure and every
chart axis. Counts don't need a unit but do need a noun — "1,240" means nothing;
"1,240 orders" is a fact.

## Charts

Everything above applies to axis labels and data labels too — this is the most
commonly missed spot. An axis reading `0, 1000000, 2000000` where it should read
`₹0, ₹1M, ₹2M` will undo the credibility of the sentence next to it. Check every
embedded chart's axes against this list before finalising.

## Final pass checklist

Walk the finished report once, specifically for this:

- [ ] Every monetary figure carries its symbol or code
- [ ] No currency was invented where the data was ambiguous
- [ ] No totals sum across currencies
- [ ] Decimal/thousands convention matches the source and is consistent
- [ ] Percentages are on the right scale, and their type is stated
- [ ] Precision is proportionate and not beyond the source's
- [ ] Every figure states the period it covers
- [ ] Dates are unambiguous
- [ ] Counts have a noun
- [ ] Chart axes and data labels follow all of the above
