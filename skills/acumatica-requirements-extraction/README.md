# acumatica-requirements-extraction (v2)

A Claude Skill that turns "check email for new Acumatica requirements" from
a manual chore into something Claude does end to end: triage recent mail by
subject + body alone, pull full content (including Fathom call transcripts,
AI summaries, and sampled video frames) only for emails that actually
warrant it, and hand back structured, source-cited requirements — without
reading every attachment on every email that arrives.

- **New here? Start with [INSTALL.md](INSTALL.md)** — prerequisites
  (a Gmail MCP connector), install steps for Claude Desktop/claude.ai,
  Claude Code CLI, and other agents, one-time setup, and how to verify it
  works.
- **[SKILL.md](SKILL.md)** is the actual instruction set Claude follows —
  read it to understand or modify the workflow itself.
- **`scripts/`** is the bundled extraction engine (a plain Python CLI, no
  Claude-specific dependencies) that `SKILL.md` tells Claude to run.

No LLM call happens anywhere in `scripts/` — it only fetches and parses.
Claude (or whichever agent runs it) does the actual requirement synthesis,
reading the script's output directly.

## Environment variables

Set them in your shell or user environment, or in a local `.env` file at the path noted below. **Never commit a `.env` file**: it is gitignored in this repo. Ask the skill owner for shared values; never paste keys into chat.

Local `.env` location: `acumatica-requirements-extraction/scripts/.env`.

Only needed for step 5b (emails with a real document attachment). Fathom-only emails need none of these.

| Variable | Required | Default | Description |
|---|---|---|---|
| `IMAP_HOST` | For 5b | — | IMAP server, e.g. `imap.gmail.com` |
| `IMAP_USER` | For 5b | — | Your mailbox address |
| `IMAP_APP_PASSWORD` | For 5b | — | IMAP app password (for Gmail with 2FA: an [App Password](https://myaccount.google.com/apppasswords), not your normal password) |
| `IMAP_MAILBOX` | No | `INBOX` | Mailbox/folder to read |
| `MAX_VIDEO_FRAMES` | No | `12` | Max frames sampled per video / Fathom call |
| `VIDEO_FRAME_MIN_INTERVAL_SECONDS` | No | `15` | Minimum spacing between sampled frames |

## Status at a glance

| Part | Status |
|---|---|
| Extraction engine (search/fetch/fathom, Gmail-MCP branching) | Verified — tested from a cold install, fresh venv, real mailbox |
| gBrain memory (steps 3/8) | Working, but **per-person/local, not shared across the team** — see INSTALL.md |
| Google Sheets write-through (step 7) | Specified, **not yet verified** against a real Sheets connector — see INSTALL.md |
| Claude Desktop/claude.ai skill upload | **Confirmed working** — a teammate uploaded the `.skill` zip via custom-skill upload and it appeared in their skills list |
