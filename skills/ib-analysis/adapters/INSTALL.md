# Installing

The skill is plain markdown plus three standalone Python scripts. There's no
package to install and no build step — every host reads the same `SKILL.md`,
so there's exactly one copy of the methodology to maintain.

## Prerequisites

```
pip install pandas numpy openpyxl matplotlib scipy
```

Verify:

```
python ib-skill/scripts/profile_data.py --check
```

## Claude Code / Claude Desktop

`SKILL.md` already carries the YAML frontmatter Claude expects, so the folder
works as a skill as-is.

**Project-scoped** (available in one repo):

```
mkdir -p .claude/skills
cp -r ib-skill .claude/skills/ib-analysis
```

**User-scoped** (available everywhere):

```
cp -r ib-skill ~/.claude/skills/ib-analysis
```

Claude picks it up from the `description` in the frontmatter — ask something
like "analyse the CSVs in this folder" and it triggers. No config file to edit.

## Cursor

Copy the rule into the project's rules directory and keep the skill body where
Cursor can read it:

```
mkdir -p .cursor/rules
cp ib-skill/adapters/cursor/ib-analysis.mdc .cursor/rules/
```

Leave the `ib-skill/` folder in the workspace. The rule's `globs` mean it
activates when spreadsheet files are in play; it points Cursor at
`ib-skill/SKILL.md` for the actual procedure.

If you put `ib-skill/` somewhere other than the workspace root, edit the paths
inside the `.mdc` file to match.

## Any other agent

Two things are needed:

1. The agent must read `SKILL.md` when the user asks for data analysis. If your
   agent reads `AGENTS.md` from the working directory, the included `AGENTS.md`
   already does this. Otherwise, add a line to whatever your agent uses for
   standing instructions:

   > For CSV/Excel analysis requests, read and follow `ib-skill/SKILL.md`.

2. The agent needs to run shell commands and write files — it has to be able to
   execute `python scripts/profile_data.py` and `python scripts/run_task.py`,
   and write into the data folder.

Nothing else is assumed. Specifically, the skill does **not** require:

- subagents or parallel execution (paths run in sequence if the host can't fork)
- any particular tool-calling format
- network access — the sandbox blocks it deliberately
- a specific model

## Checking it works

Point the agent at a folder with a CSV and ask a question about it. It should
run the profiler first, then write `domain_dictionary.json` beside the data.
If it starts answering without running the profiler, the skill isn't being
read — check the install path.
