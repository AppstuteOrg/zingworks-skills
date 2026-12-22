# Agent instructions

This folder is a portable data-analysis skill. If a user points you at a
folder of CSV/Excel files and asks a question about the data — what it says,
why something changed, how segments compare, or simply "analyse this" —
**read `SKILL.md` in this folder and follow it.**

`SKILL.md` is a router: it names the phases and tells you which file in
`references/` to open at each one. Don't read all the references up front;
open each when you reach its phase.

Everything runs locally. The data files never leave the machine — generated
analysis code runs through `scripts/run_task.py`, which blocks network access
outright.
