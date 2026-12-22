---
name: frd-to-stories
description: Turn a BRD, FRD, requirement matrix, or signed-off demo into personas, modules (epics), and separate frontend and backend user stories with acceptance criteria, priority, dependencies, mocks, story points, manual and Claude-assisted effort, and build waves, then publish them as a Sheets backlog ready for Jira. Use when someone asks to create user stories, a backlog, or epics from requirement documents.
---

# FRD → user stories (DRAFT — not installed)

> Draft kept outside `.claude/skills/` so it does not load yet. Promote it when the process has run end to end on one
> module (see `docs/roadmap/spec-driven-development.md` → Skill roadmap).

## Workflow

1. **Intake** — inventory sources; extract text (pypdf for PDFs, openpyxl for Excel, run demos and read screens + their
   handover/BA docs). Set source precedence. Number matrix rows `FRD-01…` in sheet order. Ask only story-changing
   questions (signed-off source, stack per layer, effort unit, destination). → `references/01-intake.md`
2. **Personas & modules** — roles with owns/menu/home/scope; modules = epics plus Foundation and Integrations; build
   waves with wave 1 = thinnest end-to-end slice. → `references/02-personas-and-modules.md`
3. **Stories** — one feature → `<EPIC>-<NN>-BE` and `-FE`; user-story sentence, 2–6 testable ACs quoting real values,
   FRD ref, demo ref, priority, depends-on, mocks, points, wave, source (Demo/FRD/Tech). → `references/03-story-writing.md`
4. **Estimate** — Fibonacci points → manual and Claude-assisted hours table. → `references/04-estimation.md`
5. **Validate & generate** — `scripts/build_backlog.py` checks dependencies, points, wave order and FRD coverage gaps,
   then writes CSV, epic markdown, summary and traceability.
6. **Publish** — Sheets artifact from the CSV (one row per story, frozen header, filters); propose Docs for module specs,
   Whiteboard for story mapping, Data dashboard for delivery tracking. → `references/07-jira-and-artifacts.md`
7. **Report** — counts per epic/priority/wave, effort totals, FRD-only stories needing confirmation, open questions.

## Bundled files (to copy from this project when promoting)

- `references/` ← `.claude/process/01–07`
- `templates/` ← `.claude/templates/*`
- `scripts/` ← `.claude/scripts/build_backlog.py` (make `backlog_data.py` an input file, e.g. YAML)
