---
name: acumatica-dev-pipeline
description: Drives an Acumatica customization story from "assigned in Jira" to "tested and ready to publish" — fetches the developer's assigned Jira stories via the Atlassian connector, lets them pick one, matches its Acumatica version to the right vanilla source repo and branches from it, checks the package registry to tell a modification from new work, implements the change with KB-grounded context, then hands off to the existing acumatica-unit-test and acumatica-automated-testsuite skills for verification. Use whenever a developer says things like "pick up my next Jira story", "start work on <story key>", "what's assigned to me", or asks to run the Acumatica dev pipeline end to end.
---

# Acumatica Dev Pipeline Skill

Orchestrates the story → repo → code → test loop described in `skill_plan.md` at the
AcuReq Extractor repo root. This skill does **not** reimplement testing — it hands off to
`acumatica-unit-test` and `acumatica-automated-testsuite` (in `test_sdk/`) for stages 7 and
9. If those skills aren't installed in the target customization repo yet, install them first
per `test_sdk/test_install_instructions.txt` before continuing.

**Current scope (first cut):** Configuration and Report Designer stories can usually run this
pipeline close to end-to-end. Customization and Troubleshooting stories should stop after the
implementation step and hand the diff to the developer for review rather than auto-publishing.
Implementation and Discovery stories are out of scope for this skill — do not attempt them.

## 0. One-time setup (per developer machine, not per story)

- **Jira access**: the developer must have their own Atlassian account connected (Settings →
  Connectors → Atlassian) so `searchJiraIssuesUsingJql` / `getJiraIssue` run as them. Never ask
  for a Jira API token for this — that's a different, app-level credential used only by
  AcuReq Extractor's own push-to-jira feature, not by this skill.
- **AcuReq Extractor API access**: `ACUREQ_APP_URL` and `SKILL_API_KEY` must be set in this
  environment or in a local `.env` next to this file (never committed). See the
  "Environment variables" section of `README.md` for the full list; the developer gets the
  shared key from the skill owner — never ask the developer to paste the key into chat.
- **Build references & vanilla repos**: `ACUMATICA_REFS` must point at an unzipped
  `acumatica-builds-reference.zip` (see `test_sdk/acumatica-builds-reference.zip`'s README).
  GitHub access to the `acumatica-erp-vanilla-<build>` repos must already be set up (same auth
  the developer normally uses for git).

## 1. Fetch assigned stories

Call the Atlassian connector's JQL search for the current user's open, assigned stories:

```
project = <project key> AND assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC
```

Present the list (key, summary, case type/client/version if visible in labels or description —
today that routing data lives in free text, see `skill_plan.md` §1a for the custom-field
follow-up). **Do not auto-pick one.** Ask the developer which story to work on and wait for
their answer — this is an explicit approval gate, not a default-to-first-result step.

## 2. Pull full story context in one call

Once a story is picked, fetch its full detail via the Atlassian connector
(`getJiraIssue`) to read the case type, client, project, and Acumatica version out of the
description/labels. Then make **one** call to AcuReq Extractor's combined context endpoint —
don't make separate calls per piece of data, and don't re-call this more than once per story:

```
GET {ACUREQ_APP_URL}/api/skill/story-context
    ?acumatica_version=<version from story>
    &client=<"VAR / Client" from story>
    &kb_query=<short, specific phrase from the story title/summary — NOT the whole story text>
Header: X-Skill-Api-Key: <SKILL_API_KEY>
```

This single response gives you:
- `vanilla_repo`: the matched version→build→repo entry (see step 3) — check its `confirmed`
  flag before trusting it
- `client`: the resolved VAR/client pair
- `package_history`: delivery rows for this client (code_location, package_track, revisions) —
  use this for step 4
- `kb_excerpts`: already-retrieved, already-reranked Acumatica KB text for this version — read
  these directly as context. **Do not call this endpoint again with a different `kb_query`
  unless the first implementation pass genuinely surfaces a new, narrower question** — repeated
  broad re-querying is exactly the token waste `skill_plan.md` §4 calls out.

## 3. Match the vanilla repo and branch

If `vanilla_repo.confirmed` is `false` or the lookup returned nothing: **stop and tell the
developer** which version has no confirmed repo, rather than guessing at a repo name or
substituting a different build's repo. A wrong-build match produces confusing compile/test
failures downstream instead of a clean error.

If confirmed, resolve a local checkout before branching:

1. Check whether `<ACUREQ_REPO_WORKSPACE>/<vanilla_repo.repo>` already exists locally.
2. **If it exists**: `cd` into it, `git fetch`, then check out and fast-forward the default
   branch (never leave stale local state to branch from).
3. **If it doesn't exist**: clone it —
   ```
   git clone https://github.com/<ACUREQ_GITHUB_ORG>/<vanilla_repo.repo>.git <ACUREQ_REPO_WORKSPACE>/<vanilla_repo.repo>
   ```
   Use whichever git auth the developer already has configured for GitHub (their existing
   credential helper, SSH key, or PAT in git config) — **never ask for or accept a GitHub
   token/password in chat**, and never store one in this skill's own config. If the clone
   fails with an auth error, tell the developer to check their existing GitHub git access
   rather than trying to work around it.
4. From the up-to-date default branch:
   ```
   git checkout -b <slug of the story key + short title>
   ```

Never branch from or push directly to that repo's default branch. `ACUREQ_REPO_WORKSPACE`
(where local checkouts live) and `ACUREQ_GITHUB_ORG` (the org these repos live under) are set
the same way as `ACUREQ_APP_URL`/`SKILL_API_KEY` (see `README.md`).

## 4. Decide: modify an existing package, or scaffold new

Look at `package_history` from step 2:
- **Non-empty, and the story clearly relates to one of those `package_track` entries**: this is
  a modification. Pull the code from the newest revision's `code_location` and work from there.
- **Empty, or the story is clearly unrelated to anything listed**: this is new work. Scaffold
  fresh inside the branched repo. Don't force-fit a story into an unrelated existing package
  just because the registry has entries for this client.
- If ambiguous, ask the developer rather than guessing — a wrong guess here means developing
  against the wrong baseline.

## 5. Produce the Dev Plan and get approval — do not start coding before this

Before any file is created or edited, write out a short **Dev Plan** covering everything
gathered in steps 2-4, and wait for the developer's explicit go-ahead. This is a separate
approval gate from step 1's story pick — picking a story is not approving a plan to implement
it. The Dev Plan must state, plainly:

- **Story understanding**: a 2-3 sentence restatement of what's being asked, in your own
  words — if this doesn't match the developer's intent, this is where they catch it, before
  any code exists.
- **Case type & scope**: which case type this is, and therefore which of this skill's
  supported paths applies (full pipeline, draft-for-review, or out of scope — say so plainly
  if it's Implementation/Discovery and stop here).
- **Vanilla repo**: the matched `vanilla_repo` entry, or an explicit **"no confirmed repo for
  version X — cannot proceed past this point"** if `confirmed` is false or there was no match.
  Don't soften this into a guess.
- **Package decision**: state plainly whether `package_history` found an existing package to
  modify (name which one and its `code_location`) or whether this is new work with nothing to
  pull — this is the step 4 decision, written down rather than left implicit.
- **KB grounding**: name the specific KB topics/forms the `kb_excerpts` actually surfaced that
  are relevant to this story (e.g. "SM204003 Email Templates — attachments via the Files
  button"), not just "KB context was retrieved."
- **Open questions**: anything ambiguous from step 4 or elsewhere that needs a developer
  answer before or during implementation.

Only after the developer responds with something that is actually approval (not just an
acknowledgement of the plan's content) do you proceed to step 6. If anything above is a
blocker (unconfirmed repo, no case-type support, missing package with an ambiguous story),
the Dev Plan's conclusion should be "blocked, here's what's needed" rather than an approval
request.

## 6. Implement

Write the change using: the story's acceptance criteria, the `kb_excerpts` already fetched in
step 2, and the pulled package code (if step 4 found one). Keep context tight — feed the test
loop (step 7) diffs and failure output, not whole files, once the first pass exists.

For **Configuration** stories: there may be no code at all — the "implementation" is a
checklist of Acumatica screens/settings to change, generated from the KB excerpts. Produce that
checklist instead of a diff, and skip straight to step 8's equivalent (there's no unit-test
target for pure configuration).

For **Report Designer** stories: similar — the deliverable is a report layout/parameter spec,
not compiled code; Report Designer changes happen in the Acumatica GUI, not in the git repo.

For **Customization/Troubleshooting**: implement the code change, but treat the output as a
draft diff for human review by default (per this skill's scope note above) rather than
proceeding straight to auto-publish.

## 7. Unit test — hand off, don't reimplement

Invoke the **`acumatica-unit-test`** skill against the branch from step 3, passing it the same
requirement text from the story. Follow its own gates (it requires an approved test plan before
writing/running anything — don't bypass that by pre-approving on the developer's behalf). Loop
with step 6 on failures, capped at **3 fix attempts** before stopping and handing the developer
a summary + diff + failure output instead of continuing indefinitely (cost control per
`skill_plan.md` §4).

## 8. Publish locally

Build and package the customization, publish to a **local/dev Acumatica instance only** —
never a client's live environment. This step needs the developer's local instance details; ask
for them if not already configured. This is an explicit confirmation point: tell the developer
what will be published and where before doing it.

## 9. End-to-end test — hand off, don't reimplement

Invoke the **`acumatica-automated-testsuite`** skill, pointed at the **non-production tenant**
the developer has configured (never ask for or accept tenant login credentials in chat — the
skill's own install docs require those typed directly into its local config file by a human).
Follow its own flow (environment check → test decision → 3x run → cleanup → report).

## 10. Wrap up

Summarize: what was implemented, unit-test result, E2E result, and what's left for the
developer to do manually (PR, publish to the client's actual environment, Jira transition).
**Do not** transition the Jira issue, comment on it, merge any branch, or publish beyond the
local/dev instance without the developer explicitly asking for that specific action.

## Cost discipline (applies throughout)

- One `story-context` call per story (step 2), not one per sub-question.
- Feed the fix loop (step 7) diffs/failures, not full files or the whole story again.
- Cap fix attempts at 3 before escalating to the developer.
- Mechanical sub-steps (branch-name slugging, JQL construction) don't need deep reasoning —
  keep them short, don't pad them with re-derivation of context already gathered in step 2.
