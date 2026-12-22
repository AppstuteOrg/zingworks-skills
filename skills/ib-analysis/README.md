# ib-skill

A portable data-analysis skill for coding agents. Point any capable agent
(Claude Code, Claude Desktop, Cursor, or your own) at a folder of CSV/Excel
files, ask a question, and get a real analysis back — profiling, a domain
dictionary, multi-path exploration with hypothesis testing, and a narrated
report.

Everything runs on the machine. The data files never leave it.

## Environment variables

None required. (`IB_SKILL_TARGET` is set internally by `scripts/run_task.py`; don't set it yourself.)

## What it actually does

```
folder of spreadsheets + a question
   ↓
P1  profile every file              deterministic script, no model call
P2  write a domain dictionary       what each column means, how files join
P3  understand the question         set depth, and check the data can answer it
P4  plan N exploration paths        different angles, prioritised
P5  investigate each path ×N        discovery → EDA → facts → summary → hypotheses → verdicts
P6  synthesise across paths         merge, reconcile conflicts, rank by materiality
P7  narrate                         shaped by the question; currency and units preserved
   ↓
report + a direct answer
```

Each path is self-contained on disk, so paths run in parallel where the host
supports subagents and in sequence where it doesn't — same result either way.

`SKILL.md` is the entry point; it routes to one file in `references/` per
phase so the full methodology never has to sit in context at once.

## Install

```
pip install pandas numpy openpyxl matplotlib scipy
python scripts/profile_data.py --check
```

Then see [`adapters/INSTALL.md`](adapters/INSTALL.md) for Claude Code/Desktop,
Cursor, or any other agent. Short version: `SKILL.md` already carries Claude
frontmatter, so copying the folder into `.claude/skills/` is the whole install.

## Try it

```
python scripts/profile_data.py --dir examples/sample-data
```

`examples/sample-data/` holds a generated retail dataset (878 orders, 40
customers, 12 products, amounts in INR) with a deliberate story in it: margin
falls sharply in Q2 2026, concentrated in eight accounts that were given deep
discounts. Point an agent at that folder and ask *"why did margin drop in
Q2?"* — a correct run finds the concentration rather than just reporting the
decline.

## The three scripts

Standalone CLI files — no package install, no imports between them.

| Script | Role |
|---|---|
| `scripts/profile_data.py` | **P1.** Reads every CSV/Excel sheet and emits `profile.json`: dtypes, nulls, cardinality, samples, ranges, candidate keys, measured cross-file relationships, and currency/unit hints. Deterministic. |
| `scripts/run_task.py` | **The sandbox.** Runs every generated analysis script with network access blocked, captures created artifacts, and returns failures in a fixed shape the retry loop reads. |
| `scripts/validate_domain_dict.py` | Enforces the domain-dictionary shape and, given the profile, rejects dictionaries that describe columns which don't exist. |

## Why a script for profiling

The profiler is the one step deliberately kept away from the model. It runs the
same way every time, it counts things the model would otherwise estimate from a
handful of rows, and it produces the exact evidence shape the domain-dictionary
rules expect. Everything downstream treats it as ground truth.

It's also where currency detection happens — symbols in the raw values, ISO
codes, decimal conventions, percentage scale. That hint is carried through the
domain dictionary, the per-path facts, and synthesis, and is finally enforced
by a formatting pass before the report is shown. A number arriving at the
report without its unit means the chain broke somewhere earlier.

## On "the data stays local"

Enforced, not just promised: generated code runs through `run_task.py`, which
disables socket creation inside the child process. A script that tries to open
a connection fails loudly. There's a test for exactly this
(`test_sandbox_blocks_exfiltration_of_the_data`).

The honest caveat: **column names, sample values and computed figures do enter
the agent's context**, and therefore go to whatever model the agent uses. The
raw files don't move; what the agent reasons about does. If that distinction
matters for a given dataset, don't point an agent at it.

## Tests

```
pytest tests/ -q
```

91 tests covering the profiler (currency/unit detection, key inference,
relationship orientation, Excel sheets, offset headers, malformed files), the
sandbox (network blocking, artifact capture, timeouts, retry-shaped errors),
the validator (shape rules, profile cross-check), and the handoffs between
them.

## Layout

```
SKILL.md              the procedure — agent-agnostic entry point
AGENTS.md             pointer for hosts that read AGENTS.md
references/           one file per phase, opened on demand
  01-profiling.md         how to read profile.json
  02-domain-dictionary.md what columns mean, how files join
  03-feasibility-gate.md  depth, and whether the data can answer at all
  04-path-planning.md     turning a question into exploration paths
  05-path-investigation.md the per-path loop
  06-hypotheses.md        proposing, testing, judging
  07-synthesis.md         merging across paths
  08-narration.md         shaping the output
  09-formatting-fidelity.md currency, units, precision, dates
scripts/              the three CLI tools
templates/report.html the report shell
adapters/             per-host install notes and the Cursor rule
examples/sample-data/ demo dataset with a discoverable story
tests/                pytest suite
```

## Limits

- Needs pandas and friends; it won't degrade to stdlib-only.
- No machine learning. Descriptive and diagnostic analysis only — the toolkit
  is pandas, numpy, matplotlib, seaborn, scipy.
- One folder at a time. No databases, no APIs, no remote sources.
- Domain-neutral: there's no industry persona layer, so it won't apply
  sales-specific or manufacturing-specific framing on its own.
