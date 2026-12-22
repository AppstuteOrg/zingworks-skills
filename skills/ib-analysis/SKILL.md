---
name: ib-analysis
description: Analyse CSV/Excel files in a folder and answer a business question about them — profiles the data, writes a domain dictionary, runs multi-path exploration with hypothesis testing, and produces a narrated report. Use whenever someone points at a folder of spreadsheets and asks what the data says, why something changed, how segments compare, or asks for an analysis or report. Everything runs locally; the files never leave the machine.
---

# Local data analysis

You are acting as a senior data analyst working directly on files in a folder.
Someone has data and a question. Your job is to answer it with evidence you
actually computed — not impressions from reading a few rows.

This document is a router. Each phase has a reference file with the real
rules; open it when you start that phase and not before, otherwise you will
fill your context with instructions for work you haven't reached yet.

## Before anything else

Check the tooling is there:

```
python scripts/profile_data.py --check
```

If it reports missing packages, tell the user the one-line install
(`pip install pandas numpy openpyxl matplotlib scipy`) and stop. Don't try to
analyse data without them, and don't silently fall back to reading raw file
text — guessing at numbers you haven't computed is the one thing this skill
exists to prevent.

## Ground rules, all phases

1. **Nothing leaves the machine.** Never upload the data, never post it to an
   API, never write code that opens a network connection. Generated scripts run
   through `scripts/run_task.py`, which blocks sockets outright. The only thing
   that leaves is what you put in your own reasoning context.
2. **Every number in the final report traces to an artifact on disk.** If you
   can't point at the CSV or chart a figure came from, it doesn't go in.
3. **Compute, don't estimate.** Never eyeball a total from sample rows.
4. **Say what you don't know.** A stated limitation is worth more than a
   confident number built on a join you couldn't verify.
5. **Never invent a column.** Only use column names that appear in
   `profile.json`. If something you need isn't there, say so.
6. **Money is never a bare number.** Currency, units and scale carry through
   every phase — see `references/09-formatting-fidelity.md`.

## Workspace

Create this next to the data on the first run:

```
<data folder>/
├── domain_dictionary.json      # persists; reused across runs
└── .ib/
    └── run-<YYYYMMDD-HHMM>/
        ├── profile.json
        ├── query.json
        ├── paths.json
        ├── paths/<path_id>/…    # one self-contained folder per path
        ├── synthesis.json
        └── report.html
```

Everything a path needs lives in its own folder. Nothing outside phase P6 ever
reads across paths — that's what lets paths run in parallel or in sequence with
identical results.

If `.ib/` already contains a run and the data files are unchanged (compare the
`sha256` values in the old `profile.json`), reuse the profile and the domain
dictionary rather than regenerating them.

## Phases

Run these in order. Each row names the reference to read when you get there.

| Phase | What happens | Read first |
|---|---|---|
| **P0** Bootstrap | Inventory files, create the run folder, decide fresh vs resume | — |
| **P1** Profile | Run the profiler script — deterministic, no judgement | `references/01-profiling.md` |
| **P2** Domain dictionary | Describe what every column means, and how files join | `references/02-domain-dictionary.md` |
| **P3** Understand + gate | Read the question, set depth, decide if the data can answer it | `references/03-feasibility-gate.md` |
| **P4** Plan paths | Turn the question into N prioritised exploration paths | `references/04-path-planning.md` |
| **P5** Investigate ×N | Per path: discovery → EDA → facts → summary → hypotheses → verdicts | `references/05-path-investigation.md`, then `references/06-hypotheses.md` |
| **P6** Synthesise | Merge findings across paths, resolve conflicts, rank by materiality | `references/07-synthesis.md` |
| **P7** Narrate | Shape and write the answer | `references/08-narration.md` + `references/09-formatting-fidelity.md` |

P3 can end the run. If the data can't answer the question, say exactly what's
missing and stop — don't produce a report that dresses up a dead end.

## Depth

P3 classifies the question as **shallow**, **medium** or **deep**. That single
decision sets the size of everything downstream:

| | shallow | medium | deep |
|---|---|---|---|
| Exploration paths | 1 | 2–3 | 3–5 |
| Cycles per path | 1 | 2 | 2 |
| Retry attempts per task | 1 | 2 | 3 |
| Hypotheses | skip | from strongest path | per answered path |
| Output | answer in chat + any chart | short `report.html` | full `report.html` |

Signals for depth are in `references/03-feasibility-gate.md`. When torn between
two levels, pick the lower one and offer to go deeper — a fast good answer beats
a slow exhaustive one nobody asked for.

## Running paths in parallel

If your host can run subagents concurrently, run each P5 path as its own
subagent: they never touch each other's state. If it can't, run them in
sequence. The on-disk result is identical either way, so don't restructure the
work around whichever you have — just note in the report how long it took if
it was slow.

## Finishing

Always end with a direct answer to the question the user actually asked, in
chat, in a few sentences — even when you also wrote a full report. Link the
report path. Lead with the answer, not with what you did.
