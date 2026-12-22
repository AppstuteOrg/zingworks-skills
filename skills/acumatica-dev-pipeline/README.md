# acumatica-dev-pipeline

Drives an Acumatica customization story from "assigned in Jira" to "tested and ready to publish". See [SKILL.md](SKILL.md) for the workflow and [INSTALL.md](INSTALL.md) for setup.

## Environment variables

Set them in your shell or user environment, or in a local `.env` file at the path noted below. **Never commit a `.env` file**: it is gitignored in this repo. Ask the skill owner for shared values; never paste keys into chat.

Local `.env` location: `acumatica-dev-pipeline/.env` (next to `SKILL.md`).

| Variable | Required | Description |
|---|---|---|
| `ACUREQ_APP_URL` | Yes | Base URL of the team's AcuReq Extractor deployment (e.g. `https://<acureq-host>:8443`) |
| `SKILL_API_KEY` | Yes | Shared key the AcuReq app checks on the `X-Skill-Api-Key` header. Get it from the skill owner |
| `ACUREQ_GITHUB_ORG` | Yes | GitHub org that hosts the `acumatica-erp-vanilla-<build>` repos (e.g. `AppstuteOrg`) |
| `ACUREQ_REPO_WORKSPACE` | Yes | Local folder where those repos are cloned (e.g. `C:\acumatica-repos`) |
| `ACUMATICA_REFS` | Yes | Path to the unzipped `acumatica-builds-reference.zip` (set system-wide, e.g. `setx ACUMATICA_REFS "C:\acumatica-refs"`) |

Also needed (not env vars): your own Atlassian connector in Claude, and working git access to the GitHub org.

## Setup
