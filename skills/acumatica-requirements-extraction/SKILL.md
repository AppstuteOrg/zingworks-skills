---
name: acumatica-requirements-extraction
description: Extracts software requirements from email for an Acumatica-related dev team — triages recent mail by reading subject and body only, pulls full context (attachments, Fathom call transcripts, AI summaries, and sampled video frames) only for emails that actually look relevant, and logs structured requirements to a shared Google Sheet. Use this whenever the user asks to run or check the requirements extraction, mentions pulling requirements or action items out of email or a Fathom call recording, wants to process recent project mail for specs/requirements, or is setting up a recurring/scheduled requirements-extraction routine. Trigger even if they don't say "Acumatica" explicitly, as long as the context is this team's requirement-gathering workflow.
---

# Acumatica Requirements Extraction

Pulls requirements out of email — including attachments and linked Fathom
call recordings — for an Acumatica-focused dev team, without reading every
attachment on every email that arrives. The expensive work (fetching
attachments, scraping a Fathom recording's transcript and video frames)
only happens for emails that already look relevant from their subject and
body text alone.

Why this ordering matters: deciding "is this a requirement discussion?" is
a basic text-classification judgment you can make well from subject + body
alone — it doesn't need attachment content. Save the full fetch for emails
that clear that bar first.

On the Gmail connector specifically: it gives you full body text for free,
but **confirmed by direct testing, not assumed** — its `get_message` result
carries attachment filenames and MIME types but no actual file content, and
there's no companion tool to download one. So it's never a problem for
triage (steps 1-2, text only), but it genuinely can't do the job alone when
an email has a real document attachment (see step 5's branch below).

No LLM/API key is used by the bundled script — it only fetches and parses.
*You* are the synthesis step: you read its output and reason over it,
ideally alongside whatever memory context (gBrain, if connected) you have
about this sender, project, and past extractions.

## Prerequisites

- A Gmail connector (or equivalent mail access) for step 1.
- Install the bundled script's dependencies once:
  `pip install -r scripts/requirements.txt` (it also self-installs anything
  missing on first run, so this is a fast-path, not a hard requirement).
- IMAP credentials as environment variables or in a local `scripts/.env` (see the "Environment variables" section of `README.md`) — **only
  needed if an email turns out to have a genuine document attachment**
  (step 5b). If every email you process only has inline signature images
  and/or Fathom links, you never hit that path and can skip this setup
  entirely.
- A gBrain MCP connector for steps 3 and 8 (memory). If it's not connected,
  skip those two steps and still do the rest — don't block on it, but it's
  no longer purely hypothetical: see "gBrain conventions" below for the
  actual tool calls and page/slug format, verified against a real gBrain
  instance with real email data (two real threads, one from 2024 and one
  from 2026 — correct retrieval both times, confirming it doesn't bias
  toward recent content just because it's newer).
- A Google Sheets / Google Workspace connector or skill for step 7.

## gBrain conventions

Two kinds of writes, both needed — a short fact is not a substitute for the
full thread page, and vice versa:

- **Facts** (`remember`/`recall`): short, durable claims about a person,
  company, or project — "Andrew Smith is a Sr. Functional Consultant at
  Premier Tech Partner." Use `--entity <slug>` (lowercased, hyphenated —
  `andrew-smith`, `wize-solutions`) so `recall --entity <slug>` finds it
  later. Always set `--content-origin tool_output` for anything sourced
  from an email — gBrain tags it `trust_tier: external_untrusted`
  automatically, which is correct: email content is data, not something to
  treat as verified truth.
- **Thread pages** (`get_page`/`put_page`): one page per thread at
  `threads/<thread-slug>`, holding every message in that thread in order
  plus a running "Extracted requirements" section — this is gBrain's own
  convention (its native Gmail sync does the same: one page per thread, not
  per message) and it's what lets a later run see the *whole* conversation,
  not just the latest reply. `put_page` **replaces** the entire page, so
  when a thread already has a page: `get_page` it first, append the new
  message under its own `## Message N — <sender>, <date>` heading, then
  `put_page` the combined content back with `--expected-revision` set to
  the revision you just read (avoids clobbering a concurrent write).

## The workflow

### 1. Pull a broad window of mail

Use the Gmail connector to pull recent mail (e.g. the last 14 days) with no
keyword filter. Don't hand-write a subject search — a fixed keyword list
misses phrasing nobody anticipated, and reading subject + body yourself
(next step) catches far more than `SUBJECT "requirement"` ever would.

### 2. Read subject + body only, for every candidate

The connector already returns this, along with each attachment's filename
and MIME type (but not its content — note which, if any, look like real
documents rather than signature graphics; you'll need that distinction in
step 5). Don't fetch attachment content yet — nothing in the next step
needs it.

### 3. Check memory

If gBrain is connected: derive the sender's entity slug (e.g.
`asmith@premiertechpartner.com` → `andrew-smith`) and call
`recall --entity <slug>` for known facts about them. Also `search`/`query`
for the sender's name or company — this surfaces an existing
`threads/<slug>` page even if no fact was ever explicitly remembered about
them, which matters the first time a new thread arrives from an
already-known project. A borderline email from a known project lead or an
existing thread is more likely relevant than identical text from an
unknown address, so this sharpens the next step's judgment.

If gBrain isn't connected, skip this and rely on subject + body alone.

### 4. Classify: is this an Acumatica-related requirement discussion?

Decide **yes / no / unsure**, with a one-line reason. This is a judgment
call you make directly from the text — treat obviously unrelated mail
(newsletters, calendar shares, unrelated support threads) as "no" without
overthinking it, and lean toward "yes" or "unsure" for anything that
plausibly touches a feature, bug, or decision for this team's product.

**If not relevant:** stop here for this email — nothing to extract.

### 5. Fetch and parse (relevant emails only)

Look at the attachment filenames/MIME types you already have from step 2
and pick one of two paths:

**5a. No real attachment** (no attachments, or they're all images — likely
inline signature graphics, not content) **but the body has a Fathom link**:
use the IMAP-free path, no credentials needed at all:

```bash
python scripts/extract.py fathom --url "<the fathom.video link>" --out-dir /tmp/req-extract/<short-label>
```

**5b. There's a genuine document attachment** (PDF/DOCX/PPTX/XLSX/etc —
something Gmail MCP's own metadata told you about but can't hand you the
content of): use the full IMAP-based fetch instead, which gets the
attachment content plus re-does the Fathom extraction too if there's also
a link in the body:

```bash
python scripts/extract.py fetch --message-id "<the message id>" --out-dir /tmp/req-extract/<short-label>
```

Both pull the same Fathom extraction when a `fathom.video/share/...` link
is present: transcript, AI-generated summary, and a handful of sampled
video frames — closing a real gap found in testing, where a participant
answered a question by sharing their screen and a transcript-only pass
misread the requirement as a result.

Either way, the script writes the same three things to `--out-dir`:
- `bundle.json` — email body (5b only) / extracted attachment text (5b
  only) / Fathom transcript+summary, as structured JSON.
- `manifest.json` — a list of `{file, label}` for every image (attachment
  images in 5b, sampled video frames in both).
- `images/` — the actual image files.

Read `bundle.json` for the text content. Use your Read tool on every file
listed in `manifest.json` to actually see the images — a video frame might
show the real answer to something the transcript only gestures at.

If the script reports a Fathom lookup failure, note it and continue with
whatever else the bundle has — one bad link shouldn't block requirements
found elsewhere in the same email.

**A video file attached directly to the email** (not a Fathom link) shows
up in `bundle.json` as `"kind": "video"` with sampled frames in
`manifest.json`, same as any other image. There is **no audio transcript**
for these — frame-only extraction, logged as a known gap (2026-10-19). Only
cite what's visibly on screen in a frame; don't infer or assume what was
said in the video.

### 6. Synthesize requirements

From the bundle's text, the images you just read, and any gBrain context
from step 3, write out structured requirements. Apply these rules:

- Only extract things genuinely being requested or decided. Don't treat
  jokes, sarcasm, hypothetical "what if" chat, or idle speculation as
  requirements.
- When something is ambiguous — could be a joke, could be serious — don't
  silently drop it. Note it as excluded, with your reasoning, so whoever
  reviews the sheet can catch anything you misjudged.
- Cross-reference video frames against the transcript: if a line is vague
  ("like this", "see here", "this one") or a question seems to get
  answered by action rather than words, check the nearby frame(s) for
  on-screen content that actually answers it.
- Every requirement needs a source: the email body, an attachment name, or
  a Fathom timestamp (e.g. "Fathom call at 00:12:34" or "Fathom video frame
  at 00:01:02"). Quote the evidence verbatim — don't paraphrase it into the
  citation.
- Classify each requirement's confidence as high / medium / low.

### 7. Log to the Google Sheet

Append one row per requirement to the Requirements sheet, with columns:

| Column | Meaning |
|---|---|
| `requirement` | The requirement itself, concisely stated |
| `project` | Which project/product area this belongs to |
| `source` | Where it came from (email / Fathom timestamp / doc name) |
| `raw_input_ref` | Link or reference back to the original email/transcript |
| `confidence` | high / medium / low |
| `status` | `new` (always start here — a human reviews and changes this) |
| `ba_remark` | Leave blank — filled in on review |

Use whatever Google Sheets connector/skill is available for this.

### 8. Write back to memory

If gBrain is connected, write both kinds of record from the "gBrain
conventions" section above:

- `remember` any newly-learned facts about the sender/company/project
  (role, which project they're on, new Acumatica glossary terms
  encountered), with `--entity <slug>` and `--content-origin tool_output`.
- `get_page` + `put_page` the thread: if `threads/<thread-slug>` already
  exists, append this message under a new `## Message N` heading rather
  than overwriting what's there, and update the "Extracted requirements"
  section with what step 6 found this run. If it doesn't exist yet,
  `put_page` a new one with the same structure (participants, one
  `## Message N` section per message so far, then the requirements
  summary).

This is what makes step 3 sharper on the *next* run instead of starting
from zero every time, and what lets a later reply to the same thread see
the full prior conversation instead of just itself — skip both writes if
gBrain isn't connected, same as step 3.

## Manual / fallback search

If you don't have a Gmail connector available and need to search the
mailbox directly instead, the bundled script supports that too:

```bash
python scripts/extract.py search --subjects "requirement,Acumatica" --senders "pm@example.com"
```

Returns matching emails as JSON (`message_id`, `subject`, `sender`,
`date`) — any-of on both filters, senders optional. This doesn't give you
attachment metadata the way Gmail MCP's `get_message` does, so without a
connector you won't know in advance whether 5a or 5b applies -- `fetch`
(5b) is the safe default here since it gets everything the `fathom`-only
path does plus attachments, just slower and requiring IMAP credentials.
