# zingworks-skills

Shared [Claude skills](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview) for the Zingworks team.

## Skills

| Plugin | Skill | What it does |
|---|---|---|
| `security` | [security-test](skills/security-test) | VAPT-style security audit of a .NET + Angular (or similar) web app on an authorized QA/staging environment |
| `security` | [full-vapt](skills/full-vapt) | Enhanced VAPT variant: adds an unauthenticated URL-only pass with ZAP/Burp passive-scan parity (per-endpoint header/cookie/disclosure checks + `runbook/12`), native headless ZAP, and verified-secret/cloud-storage coverage |
| `acumatica` | [acumatica-requirements-extraction](skills/acumatica-requirements-extraction) | Triage project email (attachments, Fathom calls, video) and log structured requirements to a Google Sheet |
| `acumatica` | [acumatica-dev-pipeline](skills/acumatica-dev-pipeline) | Drive an Acumatica customization story from "assigned in Jira" to "tested and ready to publish" |
| `data-analysis` | [ib-analysis](skills/ib-analysis) | Analyse a folder of CSV/Excel files and answer a business question with a narrated report |
| `data-analysis` | [domain-dictionary](skills/domain-dictionary) | Author an InsightBot domain dictionary, including cross-file relationships |
| `requirements` | [frd-to-stories](skills/frd-to-stories) | Turn a BRD/FRD/demo into personas, epics and frontend/backend user stories *(draft)* |

## Install

### Claude Code (recommended)

```
/plugin marketplace add AppstuteOrg/zingworks-skills
/plugin install acumatica@zingworks-skills
```

Swap `acumatica` for `security`, `data-analysis` or `requirements`.

### Manual

Copy a skill folder into your personal skills directory:

```bash
cp -r skills/<skill-name> ~/.claude/skills/
```

Some skills need extra setup (API keys, Python deps). Check the skill's own `INSTALL.md` / `README.md`.

## Adding a skill

See [CONTRIBUTING.md](CONTRIBUTING.md).
