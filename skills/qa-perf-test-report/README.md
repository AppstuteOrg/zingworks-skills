# qa-perf-test-report

A Claude skill that turns a **JMeter results file (.jtl)** into a short, professional **3 page PDF performance report**. It is made for any company and any system under test.

## What you get

| Page | For | Content |
|---|---|---|
| 1. Summary | Leaders and the business | A plain-language verdict, six key numbers, where the time goes, and what to do next |
| 2. What needs attention | QA and engineers | Only the heavy, slow, failing or over-SLA endpoints, a trend chart, and the errors |
| 3. Appendix | Anyone who wants detail | Every endpoint with full metrics, test setup, SLA targets, and definitions |

It also writes a CSV with every endpoint.

## Key features

- Reads CSV and XML `.jtl` files, skips corrupted lines, and reports on the **latest run** in a file that holds many.
- Optional **SLA targets** (p95 response time, maximum error rate) with a MET or NOT MET badge. With no targets, nothing is marked pass or fail.
- Optional **branding**: company name, logo, colours. Neutral and professional by default.
- Plain-language narrative written from the real numbers. It never invents a number.
- Single-user runs are treated as timing tests, and the report says so.

## Quick start

1. Run the skill and attach your file: `/qa-perf-test-report results.jtl`.
2. Say the test name, and your SLA targets if you have them.
3. Claude confirms which run it used, writes the narrative, builds the PDF and checks every page.

## Folder layout

```
qa-perf-test-report/
  SKILL.md                      instructions Claude follows
  README.md                     this file
  docs/USER_GUIDE.md            step by step guide for QA people
  scripts/perf_report.py        analyzes the .jtl and builds the PDF
  references/example-narrative.md
  assets/qa-settings.example.json
```

## Requirements

Python 3.9 or later with `pandas`, `numpy`, `matplotlib` and `reportlab`:

```
pip install pandas matplotlib reportlab
```

## Command line (optional)

```
python scripts/perf_report.py analyze results.jtl --out metrics.json --name "Checkout API" --sla-p95-ms 2000 --max-error-pct 1
python scripts/perf_report.py build metrics.json narrative.json "Checkout API Performance Report.pdf" --company "Acme Corp" --logo logo.png --primary 0F766E
```

`narrative.json` holds the verdict, the actions and an optional chart caption. Claude writes it from the analysis. See `references/example-narrative.md`.

## Limits

- One run per report (the latest, or the one you pick).
- No baseline comparison between two runs. Ask Claude to describe the difference in the verdict instead.
- Percentiles are shown only for endpoints with 20 or more calls.
- If a transaction controller adds parent and child rows, time share is double counted. Remove the parent rows first.
