# 01 Recon

Purpose: build a factual inventory of the application surface before active testing.

Goal: produce a reproducible map of what is reachable and how it behaves.

The items below are phrased for an Angular + .NET stack (this skill's original target) — treat them as the pattern to translate, not a hard requirement. For a React/Vue/Vanilla front end and a Node/Java/Python/Go back end, inventory the equivalent: client routes, API endpoints with methods and parameter locations, auth flows, and client-side state/storage.

## Optional: external/subdomain recon with BBOT

For a target with real external attack surface (not just one known staging host), [BBOT](https://github.com/blacklanternsecurity/bbot) can do recursive subdomain enumeration, web screenshotting, and surface-area discovery in one pass: `docker run --rm blacklanternsecurity/bbot:stable -t <target-domain> -p subdomain-enum` for passive-leaning discovery, add `-rf passive` to restrict to passive sources only. **BBOT is Linux/macOS-only** (no native Windows support) — on this machine always run it via the Docker image above (run `check-docker.js` first, see `SKILL.md`), never `pipx install bbot` locally. It's invoked the same way as Semgrep/Nuclei/etc. in this skill's Tooling table — confirm current flag syntax against the installed version's `--help` before running, and keep to passive/`subdomain-enum` presets unless the engagement's destructive level and scope explicitly cover active brute-force enumeration (`dnsbrute`/`dnsbrute_mutations`, which are loud).

## What to inventory

- Angular routes, navigation paths, and client-side state usage.
- .NET API endpoints, HTTP methods, parameter locations, and versions.
- Authentication flows: login, token refresh, logout, password reset, MFA if present.
- Authorization context: roles, tenants, claims, and any object references exposed to the client.
- File upload and download paths, if any.
- Export, import, or state-changing endpoints.
- Hidden or undocumented routes and parameters.
- Headers, cookies, local storage, session storage, and any client-side secrets or tokens.
- CORS, CSP, and redirect behavior.

## How to do it deterministically

- Use the running staging or authorized target.
- Capture request and response samples for key flows.
- Record exact endpoints, methods, parameters, and notable response differences.
- Flag anything that looks like client-side trust in access control or data integrity.

## Output

- Endpoint inventory.
- Parameter inventory.
- Auth flow summary.
- Client-side trust observations.

Do not infer vulns at this stage. Recon is about evidence, not conclusions.
