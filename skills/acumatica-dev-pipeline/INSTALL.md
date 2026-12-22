# acumatica-dev-pipeline — team install checklist

A Claude Code skill that takes you from "story assigned to me in Jira" to "branched,
planned, and ready to implement" — fetches your assigned stories, lets you pick one,
matches it to the right Acumatica vanilla repo, checks whether it's new work or a
modification, writes up a Dev Plan for your approval, then hands off to the existing
`acumatica-unit-test` / `acumatica-automated-testsuite` skills for verification.

**Status: internal rollout, tested through story-fetch → plan → repo clone/branch.**
Implementation, unit-test handoff, local publish, and E2E handoff haven't been run live
yet — expect rough edges past the branch-creation step and report back what you hit.

## One-time setup (per person, before first use)

1. **Connect your own Atlassian account** in Claude Code: Settings → Connectors →
   Atlassian → sign in. This is how the skill fetches *your* assigned stories — nothing
   shared, nothing to type in. If you already have this connected for other Jira work,
   you're done.
2. **Confirm your GitHub access to the `AppstuteOrg` org** works normally (whatever you
   already use — SSH key, PAT, credential helper). The skill clones
   `acumatica-erp-vanilla-<build>` repos using your existing git auth; it never asks for
   or stores a GitHub credential itself.
3. **Set up `ACUMATICA_REFS`** if you haven't already (same one-time step the
   `acumatica-unit-test` skill needs): unzip `acumatica-builds-reference.zip` somewhere,
   then `setx ACUMATICA_REFS "C:\acumatica-refs"` and restart your terminal/IDE. Skip this
   if you already did it for the test skills.

## Install the skill

Install from this repo (`/plugin install acumatica@zingworks-skills`), or copy the
`skills/acumatica-dev-pipeline/` folder into `~/.claude/skills/acumatica-dev-pipeline/`
(Windows: `C:\Users\<you>\.claude\skills\acumatica-dev-pipeline\`).

1. Set the environment variables listed in this skill's `README.md` ("Environment
   variables"). The repo ships no `.env` files: get the shared `SKILL_API_KEY` and
   `ACUREQ_APP_URL` from the skill owner, then either set them in your user environment
   or put them in a local `.env` next to `SKILL.md`. Never commit that file.
2. Open a **new** Claude Code session anywhere (no restart needed otherwise) and confirm
   it's loaded — ask it "what skills do you have?" or just use it directly (next section).

If a newer version of the skill ships later (e.g. once 2026 R2's build-reference gap is
fixed, or after more of the pipeline is tested), pull the latest from this repo (or `/plugin update`).

## Try it

In any Claude Code session:

> Use the acumatica-dev-pipeline skill. What's assigned to me?

It should list your open Jira stories, ask you to pick one, then walk through context
fetch → Dev Plan → repo match → clone/branch, pausing for your approval before touching
any code. If you want to stop after seeing the plan, just say so — nothing past branch
creation happens without you continuing it.

## Known gaps right now

- **2026 R2 has no entry yet in `acumatica-builds-reference.zip`.** The vanilla repo for
  that version is confirmed and clones fine, but `acumatica-unit-test` can't compile/test
  against it until that reference package is updated. Being looked at separately —
  implementation/review work on 2026 R2 stories still works, just not the unit-test step.
- **Past branch creation is untested in practice.** Implementation, the unit-test
  handoff, local publish, and the E2E handoff follow the documented steps but haven't
  been run end-to-end on a real story yet. Treat anything past "branch created" as a
  first real-world test, and flag what breaks.
- **Best-supported case types right now: Configuration and Report Designer** (little to
  no code, strong KB coverage). Customization/Troubleshooting stories work but stop at a
  draft diff for your own review rather than auto-publishing. Implementation and
  Discovery stories are explicitly out of scope — don't expect this skill to run those.

## If something's broken

Check, in order: is your Atlassian connector still connected; does
`$ACUREQ_APP_URL/main` load in a browser (confirms the shared app is up);
does your normal `git clone` against an `AppstuteOrg` repo work outside the skill. If all
three are fine and it's still failing, that's a real bug — report it with what story key
you were on and what step it failed at.
