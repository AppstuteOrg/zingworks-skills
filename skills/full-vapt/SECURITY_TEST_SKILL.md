# Security Test Skill

Single reusable skill for deterministic security auditing and VAPT-style testing of a .NET + Angular application, with optional cloud, public IP, and deployment security tests.

This skill is option-driven. When an agent loads it and is asked to perform a security test, it should:

1. Present the available test categories and their destructive levels.
2. Ask what the user wants to cover, or infer a sensible bundle from the app profile.
3. Confirm scope, environment, and destructive level before running anything active.
4. Run the selected modules in a deterministic order and produce a structured report.

## Source guidance

This skill incorporates the deterministic auditing approach from `Security_Audits_and_Tools_Guide.pdf`:

- Prefer deterministic verification over guessing: inspect code, dependencies, live HTTP responses, cloud metadata, and deployment config, and record exact evidence.
- Use open-source tools where possible: Semgrep, Trivy, OWASP Dependency-Check, Nuclei, OWASP ZAP, TruffleHog, Gitleaks, Prowler, ScoutSuite, Checkov, Kubescape, Naabu.
- Run active scanners only against infrastructure you own or have explicit written authorization to test.

## Skill inputs

The invoking agent or user must provide, at minimum:

- `app_profile`: what the app is (for example, Angular SPA front end, separate .NET API, auth method, roles/tenants, file upload or export features).
- `target_environment`: the exact environment to test, including URLs and any authentication context.
- `auth_context`: how the tester authenticates, if needed.
- `scope`: in-scope URLs, endpoints, cloud accounts, and deployment artifacts.
- `out_of_scope`: what is explicitly excluded.
- `destructive_level`: an integer from 0 to 10.
- `data_disposal_confirmed`: whether test data is disposable or resettable for higher destructive levels.
- `cloud_credentials_mode`: read-only cloud access model, if cloud tests are selected.
- `report_format`: markdown, JSON, or both.

If any required input is missing for an active test, the skill must stop and ask rather than guess.

## Core principle

This is a security-testing skill, not an exploit or damage tool. It should:

- Verify, not guess.
- Capture evidence.
- Escalate destructive behavior only with explicit permission and a safe target.
- Treat logic bugs, authz abuse, and exploitability as human-review items, not autonomous verdicts.

## Deterministic auditing philosophy

Use a facts-first approach:

- SAST for source code patterns and exact file/line locations.
- SCA for dependency and container image CVE matching.
- DAST and template scanning for runtime HTTP behavior and confirmed misconfigurations.
- Secret detection for verified credential exposure, including historical Git history.
- Cloud posture and network surface checks for public IP exposure, open firewall rules, exposed storage, and reachable ports.
- IaC and deployment checks for pre-live misconfigurations such as wildcard IP whitelists, root containers, missing network policies, and unencrypted volumes.

## Skill structure

- `skill-config.yaml` defines test categories, destructive levels, and default bundles.
- The runbook folder covers how each category should be performed.
- `permissions-and-guardrails.md` defines hard limits.
- `report-template.md` defines the expected output.
- The options and bundle pickers help the agent present and combine tests by case.

## How an agent should present options

When the user asks for a security test, the agent should describe the available categories and ask which to include. Good categories to offer:

- Code and dependency review: SAST + SCA + secret detection (candidate via Gitleaks, verified-live via TruffleHog).
- Runtime application testing: DAST and template scanning against staging.
- Auth and access control testing: IDOR, role/claim variation, session and flow abuse on test data.
- Input and adversarial testing: fuzzing and mutation of parameters, headers, uploads, and state transitions.
- OWASP API Security Top 10 explicit pass: all ten categories (BOLA, broken auth, excessive data exposure/mass assignment, resource consumption, BFLA, business-flow abuse, SSRF, misconfiguration, inventory, unsafe upstream consumption), reported against the checklist even where an item wasn't testable at the current level.
- Cloud, public IP, and deployment testing: CSPM, public IP/whitelisting, IaC, and external surface checks.
- Cloud storage, backups, and data-lifecycle exposure: anonymous-access/public-bucket checks, scoped proof, and escalated handling of backup-named containers.
- Destructive escalation: controlled mutation and higher-impact adversarial testing, gated by destructive level.

The agent should then suggest a reasonable bundle based on the app profile, for example:

- For a first pass on a .NET + Angular app with staging available:
  - SAST + SCA + secret detection, then DAST/template scanning on staging, then targeted access control and input variation tests on authenticated test data.

- For a deeper audit with cloud involvement:
  - add cloud posture, public IP/whitelisting, IaC, and external surface checks.

- For a high-assurance adversarial pass:
  - add higher destructive-level mutation and flow-abuse tests, only after confirming disposable or resettable test data and explicit approval.

## Default bundle behavior

If the user does not specify a bundle, the skill should not silently run everything. It should present a sensible default and require confirmation before active testing. A reasonable conservative default is:

- Read-only discovery and static/dependency checks first.
- Then runtime scanning on staging.
- Then targeted authz and input tests.
- Then destructive escalation only if requested and gated.

## Relationship to destructive levels

Destructive level controls how much state change, pressure, and abuse the run is allowed to attempt. See `runbook/06-destructive-ladder.md`. The skill should treat destructive level as an explicit input, not as something it upgrades on its own.

## Report output

Every run should produce a structured report using `report-template.md`. The report must distinguish:

- what was tested
- what was found
- what is a lead versus a confirmed finding — see `runbook/11-verification.md` for how that verdict is decided before it's written down
- what could not be tested safely
- any state changes and cleanup notes
- any required human review items

Every finding carries a **Proof** (the exact reproducible evidence, redacted) and a one-sentence **Why it matters** in plain language — see `runbook/07-reporting.md`. A finding without both is not report-ready.

## Guardrails

See `permissions-and-guardrails.md`. In brief:

- No testing without owned or authorized scope.
- No credential fabrication.
- No automatic destructive escalation.
- No mutating tests without a cleanup or reset path for destructive level 5+.
- Stop or dampen if the environment shows instability.
