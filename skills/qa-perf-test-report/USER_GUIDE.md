# User guide: QA Performance Test Report

For QA engineers. No coding needed.

## 1. What you need

- A JMeter results file (`.jtl`, CSV or XML). Nothing else is required.
- Optional: the test name, your SLA targets, your company logo and colour, and your time zone.

How to save a file from JMeter: add a **Simple Data Writer** or **Summary Report** listener, or run in command line mode with `-l results.jtl`. If the file already exists, JMeter appends to it. That is fine: the report uses the latest run.

## 2. Create a report

1. Type `/qa-perf-test-report` and attach the `.jtl` file.
2. Tell Claude, in one line, anything optional:
   `Test name Checkout API. SLA p95 under 2 seconds, errors under 1%. Time zone Europe/London.`
3. Claude analyzes the file and tells you which run it used, for example "latest run, 10 Dec 19:26 to 19:32, 104 samples".
4. If that run looks wrong, say so. You can ask for a different run number, or for the runs to be split differently.
5. Claude writes the verdict and next steps, builds the PDF, looks at every page, and sends it.

## 3. Reading the report

- **Page 1** is the 30-second page. The verdict says what happened. The tiles show requests, failures, throughput (or median for one user), p95, p99 and the slowest call. The bar chart shows which endpoints use most of the response time.
- **SLA badge** (page 1, top right) appears only if you gave targets. MET means every target was met and no endpoint is over the p95 target.
- **Page 2** lists only endpoints that need attention. Flags:
  - **HEAVY**: 10% or more of the total response time
  - **SLOW**: at least one call over 10 seconds
  - **ERRORS**: at least one failed call
  - **OVER SLA**: p95 above your target
- **Page 3** has every endpoint, the test setup and the definitions.

## 4. Terms in plain words

| Term | Meaning |
|---|---|
| Response time | Time from sending a request to receiving the full response |
| Median | Half of the calls were faster than this |
| p95 / p99 | 95% / 99% of calls were faster than this |
| Throughput | Requests handled per second |
| Share of time | How much of all response time one endpoint used |
| Virtual users | The simulated users in the test |

Percentiles show "n/a" for endpoints with fewer than 20 calls, because they would be misleading.

## 5. Add your company name, logo and colours (optional)

Without this the report has a neutral blue and grey look and no logo. Save this as `qa-settings.json` and attach it with your `.jtl`:

```json
{
  "branding": {
    "company": "Acme Corp",
    "logo": "/path/to/logo.png",
    "primary_color": "0F766E",
    "accent_color": "0F766E"
  },
  "kind": "API",
  "time_zone": "Europe/London",
  "sla": { "p95_ms": 2000, "max_error_pct": 1 }
}
```

- `logo`: PNG or JPG, any background. The header is light, so dark or colour logos both work.
- Colours are six-digit hex codes without `#`.
- `kind` is the word in the title ("API Performance Report"). Use `Web` or `Service` if that fits better.
- You can also say it in the chat: "use our logo and colour 0F766E" and attach the logo.

## 6. Common situations

| Situation | What to do |
|---|---|
| The file has several tests in it | The report uses the latest. Ask for another by run number |
| Two tests were merged, or one was split | Ask Claude to change the idle gap used to separate runs |
| Parent and child rows (transaction controllers) | Tell Claude which labels to keep. Parent rows double count the time |
| A few lines are unreadable | They are skipped and counted in the appendix. Check the file if the number is large |
| One virtual user | The report is a timing test, not a concurrency test, and says so |
| You want two runs compared | Not built in. Ask Claude to run both and describe the difference in the verdict |

## 7. Troubleshooting

| What you see | What to do |
|---|---|
| "No readable samples" | The file may be empty or not a `.jtl`. Check how it was saved |
| Times look off by hours | Tell Claude your time zone |
| Logo missing | Use PNG or JPG and give the full path or attach it. The company name shows instead |
| Text cut off | Ask Claude to shorten the narrative. It checks for this |

## 8. What the report will not do

- Invent numbers or explain a cause as fact. It points to where to look.
- Mark pass or fail without SLA targets.
- Include ramp-up or think time, which live in the JMeter test plan.
