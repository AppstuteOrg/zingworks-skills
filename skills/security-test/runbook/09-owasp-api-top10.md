# 09 OWASP API Security Top 10 (2023) — explicit coverage checklist

Purpose: make sure a run deliberately exercises every item in the OWASP API Security Top 10, instead of only the categories `skill-config.yaml` happens to name. Many regulatory frameworks for financial/regulated apps (e.g. an API-governance advisory from a banking regulator) require a VAPT scope that lists these test cases explicitly — treat this runbook as that explicit list.

Use this alongside `02-sast-sca.md`, `03-dast.md`, and `05-cloud-ip-deployment.md`; it doesn't replace them, it makes sure nothing is skipped.

## Before starting

Produce (or reuse) an endpoint inventory: every route, its HTTP method, and its request/body schema. If the target exposes an OpenAPI/Swagger document, parse it — it is usually the fastest way to get a full endpoint + schema list. Group endpoints by naming pattern (`Get`, `GetById`, `Insert`, `Update`, `Delete`, `ActivateDeactive`, …) since several checks below are per-group.

## API1 — Broken Object Level Authorization (BOLA / IDOR)

- With **one authenticated low-privilege account**, call every `GetById`/`GetByXId`-style read with an id that belongs to *another* record (another customer, another branch, another tenant) — one that the account should not own.
- A single successful read of someone else's record is enough to confirm the finding; do not enumerate a range or bulk-read records. Report what field distinguishes ownership (customer id, branch id, tenant id) and whether the server checks it at all.
- Repeat on at least one write/update endpoint if level ≥ 4 is approved: update another record's field and confirm, then revert if possible.

## API2 — Broken Authentication

- Token/session: validate signature enforcement (tamper a byte, flip `alg` to `none`, strip the token — all three should be rejected), expiry, and whether a refresh flow re-validates a stored refresh token or only the old access token's signature.
- Credential flows: login error-message/timing differences that reveal whether a username exists (enumeration), password-reset/forgot-password flows that are `AllowAnonymous` and weak (predictable reset codes, short OTPs), and any shared "master" credential/OTP pattern.
- Only a small, approved probe (a handful of attempts on a throwaway identity) — never a real brute-force run.

## API3 — Broken Object Property Level Authorization (excessive data exposure / mass assignment)

- **Excessive data exposure:** read one record as a low-privilege account and list the *field names* returned (not values). Flag any endpoint that returns a full back-end entity — nested PII, documents, credit/financial data — when the calling screen only needs a few fields.
- **Mass assignment:** on an `Insert`/`Update` endpoint, resend the request with one extra field appended that the UI never sends (`role`, `isAdmin`, `isActive`, `approved`, a price/limit field) and see if the server binds it. A single successful bind is the proof; don't chain it into a privilege-escalation unless level ≥ 4 is approved and you revert the change immediately.

## API4 — Unrestricted Resource Consumption

- Login, OTP-send, search, export and any SMS/email-triggering endpoint: send a small, approved burst (e.g. 6–10 requests) and look for throttling, lockout, or a `429`. No throttling + no lockout is the finding; do not keep sending past the approved count, and never actually trigger real SMS/email sends without separate approval (see guardrails).
- Payload-size and pagination: one oversized payload / one deep-pagination request is enough to show whether limits exist. Don't repeat to cause a real outage.

## API5 — Broken Function Level Authorization (BFLA)

- With the same low-privilege account from API1, call endpoints that look admin-only or cross-module by name (`UserMaster/Get`, `*SettingMaster/Get`, `*Master/Insert`, config/secret-reading endpoints) even though the UI never shows them to this role.
- A single successful call each to one sensitive **read** endpoint and (if level ≥ 4 approved) one **write** endpoint is enough to confirm broken function-level authorization; clean up any write immediately and record the cleanup.
- This is usually the single highest-value test in the whole engagement — a server-side role check that's missing here tends to be missing everywhere.

## API6 — Unrestricted Access to Sensitive Business Flows

- Identify flows with real-world cost if automated: account creation, loan/application submission, bulk payment/transfer, bulk messaging, coupon/discount redemption.
- Confirm whether the flow has anti-automation controls (CAPTCHA, device/velocity checks, per-identity rate limits) rather than actually automating it. This category needs level ≥ 4+ with disposable data and explicit approval before any real repetition — most runs should stop at "controls present / absent", not an actual abuse run.

## API7 — Server-Side Request Forgery (SSRF)

- Find every place server code fetches a URL that originates from client input, directly or indirectly: webhook/callback URLs, "download from this link" fields, image/file URL fields, redirect targets, URL fields in forms that get stored and later fetched (e.g. a profile picture URL fetched during PDF/report generation).
- For each sink, check (by code review first, live test only if explicitly approved and safe): is there a host/scheme allow-list? Is a redirect followed? Can it reach link-local/metadata ranges (`169.254.169.254` on AWS/Azure/GCP, `127.0.0.1`, RFC1918 ranges)? A live SSRF test against a cloud metadata endpoint should only be attempted with explicit user approval, since it can expose real credentials — prefer confirming the sink is unsafe by code review and documenting it as a lead if live testing isn't approved.

## API8 — Security Misconfiguration

- Headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options), TLS versions/ciphers, CORS allow-list, verbose error messages/stack traces, directory listing, default credentials, and whether a Swagger/OpenAPI doc or admin panel is reachable in a non-development environment.
- Cloud-side misconfiguration (storage account public access, DB firewall exceptions, overly broad CI/CD token permissions) is covered in depth by `05-cloud-ip-deployment.md` and `10-cloud-storage-and-backups.md` — cross-reference rather than duplicate.

## API9 — Improper Inventory Management

- Compare the documented/Swagger endpoint list against what's actually probed live: look for undocumented versions (`/v1/` next to `/v2/`), deprecated-but-still-live endpoints, and staging/debug paths (`/health`, `/debug`, `/actuator`, `/metrics`, `/internal`) reachable from the public host.
- A negative result (nothing found) is still worth reporting — it's a real, useful data point, not a gap in testing.

## API10 — Unsafe Consumption of APIs

- For every third-party/upstream integration the app calls (KYC/identity verification, payment gateways, credit-bureau, SMS/email providers, cloud AI services): check TLS certificate validation is not bypassed, timeouts and retry/circuit-breaker logic exist, and upstream responses are validated/sanitized before being trusted or rendered (not blindly deserialized or templated into HTML/SQL).
- Also check the reverse direction: any inbound webhook *from* that third party (see API7) for signature/HMAC verification — an unsigned webhook is both an API10 and an API2/API7-adjacent finding.

## Reporting

Use the **proof + why-it-matters** format from `07-reporting.md` for every item here: a short reproduction (the exact request/response, config, or code line — values redacted) and one plain-language sentence on the impact. Map each finding back to its API# in the report so coverage against this checklist is visible at a glance, e.g. a small table:

| OWASP API | Result | Evidence |
|---|---|---|
| API1 BOLA | Confirmed | … |
| API6 Business flows | Not tested (needs L4+) | — |

Items not tested because they need a higher destructive level or additional approval should say so explicitly (`Not tested — needs level ≥4 + disposable data`), not be silently omitted.
