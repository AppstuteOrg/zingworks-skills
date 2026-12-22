# qa-test-result-doc

A Claude skill that turns a finished test into a professional **Test Result Word document** (.docx). It is made for any company and any work tracker.

## What it does

- Reads one card (story, bug or task) from your tracker, **read-only**.
- Asks you only for what is missing: acceptance criteria, a result for each one, evidence, tester, environment.
- Builds an A4 document: one summary page, then one page per acceptance criterion with its result and evidence.
- Refuses to build with gaps. It never invents a title, a criterion or a result.
- Flags tokens, passwords and email addresses in pasted payloads before they reach the document.

## Supported trackers

Jira, Azure DevOps, GitHub Issues, GitLab, Linear, and others (Asana, Trello, ClickUp, Monday, Notion, YouTrack, Shortcut) when a connector is available. With no connector, paste the card details and the document is built the same way.

## First use

1. Run the skill: `/qa-test-result-doc PROJ-123` (or paste a card link).
2. If your tracker is not connected, Claude asks which one you use and shows a connect card. **Sign in with your own account. Read-only access is enough.** The skill never edits, comments on or moves tickets.
3. Never paste a password or token into the chat.

## Folder layout

```
qa-test-result-doc/
  SKILL.md                      instructions Claude follows
  README.md                     this file
  docs/USER_GUIDE.md            step by step guide for QA people
  scripts/build_test_result.py  checks the data and builds the .docx
  scripts/parse_ac.py           splits acceptance criteria (HTML, Markdown, plain text)
  references/                   tracker field guide, JSON format, wording rules
  assets/base/                  Word template parts
  assets/qa-settings.example.json
```

## Requirements

Python 3.9 or later. Pillow is optional (it converts and shrinks screenshots). No other packages are needed to build the document.

## Branding

Neutral by default (deep blue and grey, Arial, no logo). To add your company, give a settings file or the `branding` block: company name, logo (PNG or JPG), primary colour, accent colour. See `docs/USER_GUIDE.md`.

## Install

Add the skill folder (or the packaged `.skill` file) in your Claude settings, or ask your admin to share it with your team.

## Limits

- One card per document.
- Word cannot play video, so videos appear as links.
- Result colours are fixed at build time. To change a result, edit the data and rebuild.
