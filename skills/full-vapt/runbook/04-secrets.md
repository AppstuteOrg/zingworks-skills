# 04 Secrets and credential exposure

Purpose: find and verify exposed credentials, tokens, and sensitive configuration.

Goal: identify where secrets are exposed and whether any discovered secret is actually usable.

## Focus areas

- Source code and configuration files.
- Git history for accidental commits.
- Client-side storage and transmitted tokens, where relevant.
- Deployment artifacts and environment files that may be committed or exposed.

## How to do it deterministically

- Use regex and entropy-based scanning for likely secret patterns.
- Where possible, verify whether a discovered secret is live before treating it as meaningful.
- Only verify secrets against systems you own or are authorized to test.

## Two tools, two jobs — use both

- **Gitleaks** — fast, local, pattern/entropy-based. Good for a quick pass over the working tree and full git history (`gitleaks detect -s <repo>`). Reports *candidates*, not verified-live secrets.
- **TruffleHog** — slower but can **verify** a detected credential is actually live by testing it against the issuing provider's own API (e.g. confirming an AWS key authenticates, a Slack token is active). Run it with verification restricted to results: `trufflehog git <repo-or-url> --results=verified` (older versions: `--only-verified`) so the output is "these are live, not just pattern matches." TruffleHog also covers object storage, container images, and chat/wiki platforms when those are in scope.
- Run Gitleaks first for full-history coverage and candidate triage, then run TruffleHog (at least in verified-only mode) on the same scope to separate "pattern matched" from "confirmed live." A candidate that TruffleHog confirms live is the one that needs the fastest rotation; one that's clearly a dead/rotated key from years-old history still gets flagged, just with a lower urgency.
- **Never** use a TruffleHog/Gitleaks verification step to actually authenticate against a *third-party* production service unless that verification is itself in authorized scope — the verification step is contacting the credential's issuer, which may be outside the engagement's scope even when the repo isn't. When in doubt, report the candidate as unverified and ask.

## Output

- Location of each exposure.
- Type of secret or token, if identifiable.
- Verification status.
- Recommended containment action when live exposure is confirmed.

Do not attempt credential abuse outside authorized scope.
