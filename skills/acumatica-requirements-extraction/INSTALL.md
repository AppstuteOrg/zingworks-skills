# Installing acumatica-requirements-extraction

This is a **Claude Skill**: a `SKILL.md` instruction file plus a bundled,
self-contained Python CLI (`scripts/`). The CLI has no Claude-specific
dependencies at all — it's a plain script any agent can run via a shell
tool. `SKILL.md` is what teaches *Claude specifically* how and when to use
it; other agents (Cursor, etc.) can reuse the script but need their own
instructions file (see "Other agents" below).

## Prerequisite: a Gmail MCP connector

This skill does not fetch mail itself — it expects the calling agent to
already have Gmail access via MCP (Anthropic's built-in Gmail connector in
Claude Desktop/claude.ai, or another Gmail MCP server). Confirm this is
connected before installing.

**Known limitation, confirmed by direct testing (2026-10-16) against
Anthropic's built-in Gmail connector**: it returns full email body text
and attachment *metadata* (filename, MIME type) with no issue, but **not**
attachment *content* — there's no tool in that connector to download a
file's bytes. The skill routes around this (see "How it works" below), but
if your Gmail MCP is a different server that *does* expose attachment
downloads, some of that routing becomes unnecessary — not wrong, just more
cautious than it needs to be.

## Install

### Claude Desktop / claude.ai

Check Settings → Capabilities for a skill upload/import option and point it
at this folder (or a `.skill` package built from it — see "Packaging"
below).

### Claude Code (CLI)

Copy this entire folder into `~/.claude/skills/acumatica-requirements-extraction/`
(on Windows: `C:\Users\<you>\.claude\skills\acumatica-requirements-extraction\`).
Claude Code picks up skills from that directory automatically — no
restart-and-register step beyond that.

```bash
# macOS/Linux
cp -r acumatica-requirements-extraction-v2 ~/.claude/skills/acumatica-requirements-extraction

# Windows (PowerShell)
Copy-Item -Recurse acumatica-requirements-extraction-v2 "$env:USERPROFILE\.claude\skills\acumatica-requirements-extraction"
```

### Other agents (Cursor, etc.)

The bundled script (`scripts/`) works standalone in any environment that
can run Python and has a Gmail MCP connected — it has zero dependency on
Claude or the `SKILL.md` format. What you lose without Claude's Skill
system is the *orchestration instructions*: you'll need to translate
`SKILL.md`'s 8-step workflow into whatever instruction format your agent
uses (e.g. a `.cursor/rules` file). The step-by-step logic doesn't change,
only where it's written down.

## One-time setup (after installing, in any environment)

```bash
cd scripts
pip install -r requirements.txt    # optional -- the script also self-installs anything missing on first run
```

The variables are listed in this skill's `README.md` ("Environment variables"); create a local `scripts/.env` with them or set them in your environment. Leave them unset at first. **You only need to fill it in if you
hit step 5b** (an email with a genuine document attachment, not just
inline signature images) — most emails with a Fathom link but no real
attachment never need it at all, since `extract.py fathom` requires no
credentials whatsoever. If you do need it: IMAP host/user/app-password,
same as setting up any IMAP mail client (for Gmail: an
[App Password](https://myaccount.google.com/apppasswords), not your normal
password, if 2FA is on).

**Do not commit or share `.env`** — it's gitignored. Each person installing
this skill uses their own credentials; never bundle yours into a shared
copy or `.skill` package.

## Setting up gBrain (recommended, for steps 3 and 8)

gBrain is a separate open-source memory tool ([garrytan/gbrain on
GitHub](https://github.com/garrytan/gbrain)) that steps 3 and 8 use to
remember senders, projects, and past threads across runs. The skill works
without it (those two steps just get skipped), but memory is the whole
point of a recurring routine — set it up once per machine:

```bash
# Requires Bun 1.4.0+
bun upgrade                                    # if you already have an older Bun
bun install -g github:garrytan/gbrain
bun pm -g trust gbrain                         # runs its postinstall script

gbrain init --pglite --no-embedding --non-interactive
gbrain config set search.mode conservative     # keyword search only; cheapest option
claude mcp add gbrain -- gbrain serve --surface starter
```

Notes:
- `--pglite` is an embedded database, no separate server/Docker needed.
- `--no-embedding` skips semantic search (keeps it free/keyless). Retrieval
  is keyword-based as a result — tested and it still found the right
  thread for a fully paraphrased query with no literal word overlap, just
  with a thinner confidence margin than embeddings would give. Enable
  embeddings later (`gbrain embeddings enable`) if recall quality matters
  more than cost — needs a Voyage AI API key by default.
- `--surface starter` exposes the ~20 daily-driver operations (remember,
  recall, get_page, put_page, search, query, ...) instead of all 172 — the
  skill doesn't need the rest, and a smaller tool surface is less context
  overhead per session.
- **New MCP servers only connect at session start** — restart your Claude
  session after running `claude mcp add` before gBrain's tools appear.
- gBrain's own native Gmail sync (`gbrain integrations show email-to-brain`)
  is a *different* thing from this skill's Gmail MCP step 1 — it needs its
  own separate Google OAuth setup and doesn't know about Fathom calls or
  attachments. Don't set it up alongside this skill; let the skill be the
  only thing writing into gBrain (steps 3/8), so there's one ingestion
  path, not two competing ones.

### Known limitation: gBrain memory is per-person, not shared across the team

`gbrain init --pglite` creates a database local to that machine
(`~/.gbrain/brain.pglite`). If every teammate follows the steps above, each
person gets their own private, empty brain — nobody's agent sees what
another teammate's agent already learned about a sender or project. This is
a deliberate decision for the current rollout (zero shared infrastructure
to stand up or pay for), not an oversight.

If/when shared team memory becomes worth the setup, gBrain supports a
shared Postgres backend instead of PGLite (`gbrain init --supabase` or
`--url <connection-string>`) — every teammate's gBrain would point at the
same database. That needs someone to host it and own the credentials; not
set up as part of this release.

## Known limitation: step 7 (Google Sheets) is unverified

Every test run so far had no real Google Sheets/Workspace connector
available, so Claude correctly fell back to presenting the extracted
requirements in chat instead of writing sheet rows — which is the right
fallback behavior, but it means the actual write-through has never been
exercised end to end. The first team member with a live Sheets connector
should treat their first real run as a test of this step specifically, not
assume it's already proven.

## Verify it's working

From `scripts/`, with no `.env` needed for this first check:

```bash
python extract.py fathom --url "https://fathom.video/share/<any real fathom.video/share/ link>" --out-dir /tmp/test-extract
```

Should write `bundle.json`, `manifest.json`, and an `images/` folder with
sampled video frames. If it instead reports a missing-dependency error that
doesn't self-resolve, run `pip install -r requirements.txt` manually and
try again.

If/when you need the IMAP path (step 5b), verify that separately:

```bash
python extract.py search --subjects "test"
```

Should return `[]` or a real JSON list without raising a credentials error
— if it raises `RuntimeError: Missing required environment variable`, your
`.env` isn't filled in yet (expected until you actually need 5b).

## Packaging for distribution

To hand this to a teammate as a single file instead of a folder, use
Anthropic's `skill-creator` packaging script against this folder (it
excludes `__pycache__`/`.pyc` automatically, but **does not** exclude
`.env` — always check with `python -m zipfile -l <name>.skill` that no real
`.env` is bundled before sharing, especially if you've filled yours in
locally for testing):

```bash
python -m scripts.package_skill /path/to/acumatica-requirements-extraction-v2 /path/to/output/dir
```

(Run from wherever your `skill-creator` skill is installed — it ships this
script.)

## What's new in this version

- **Gmail-MCP-aware fetch branching**: step 5 now checks the attachment
  metadata Gmail MCP already provides (free, no IMAP) and only falls back
  to the full IMAP fetch when there's a genuine document attachment to
  parse. A new `extract.py fathom --url <link>` command handles the common
  case — a Fathom link with no real attachment — with **zero** email or
  IMAP involvement.
- **Broader mailbox search**: `extract.py search` now matches each keyword
  in subject *or* body (previously subject-only), after testing found a
  real requirement email that was invisible to a subject-only search.
- **Self-installing dependencies**: `extract.py` checks for and installs
  anything missing from `requirements.txt` automatically, since every
  tested run that skipped the manual `pip install` step hit this gap.
- Verified portable: tested from a completely fresh install location with
  its own fresh virtual environment, confirming no path assumptions tie it
  to where it was originally built.
