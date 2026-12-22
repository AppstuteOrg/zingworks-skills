# 12 Unauthenticated URL-only scan (no login)

Purpose: given **only a URL** and no credentials, test what an anonymous attacker can reach, and make the skill's own passive-scan output as complete as a full OWASP ZAP / Burp passive scan — not thinner than it.

Use this runbook when the request is "VAPT this URL without login", "hit the URL only", or any unauthenticated/anonymous pass. It layers on top of `01-recon.md` and `03-dast.md`; read those too.

> **Why this runbook exists.** A quick manual recon pass tends to check only the site root and report 4–6 findings, while an automated passive scan (ZAP/Burp) crawls *every* reachable URL and runs ~50 passive rules, so it surfaces far more (e.g. 15–20 distinct alert types). Most of the difference is **header/cookie/disclosure checks applied per-endpoint**, not just at `/`. The checklist below exists so the manual pass reaches the same breadth, and so an automated scanner is always run (natively if Docker is unavailable).

## Inputs

- `target_url` (required): the QA/staging URL, named by the user in chat and looking like a test environment. If it looks like production, stop and ask.
- No credentials. If the app also exposes an API host, treat both hosts as in scope.
- `destructive_level`: 0–1 = passive parity checklist only; 2–3 = add an active scan (spider + active). Active scanning needs the user's confirmation (per `permissions-and-guardrails.md`).

## Workflow

1. **Recon the surface** (`01-recon.md`): resolve the host(s), fetch `/`, enumerate static bundles, find the API host, locate API docs (`/swagger/v1/swagger.json`, `/swagger/v1/swagger.yaml`, `/swagger/index.html`, `/openapi.json`).
2. **Run the passive-scan parity checklist** (below) across a *set* of URLs — at minimum: web root, one deep SPA route, the API root, each API-docs URL, and one authenticated-only API endpoint (to confirm it denies anonymous). Never check only `/`.
3. **Run an automated scanner** (ZAP or Burp — see *Engines* below) to catch anything the manual checklist missed, then **deduplicate** its output.
4. **Verify** each candidate (`11-verification.md`) — especially the SPA/soft-404 and by-design false positives called out below.
5. **Report** per `07-reporting.md`, deduplicated, with the per-URL instance counts collapsed.

## Passive-scan parity checklist (per URL, map to ZAP/Burp rule families)

Apply every item to each URL in the set. The right-hand column is the ZAP/Burp passive rule it corresponds to, so coverage is auditable.

| # | Check | How | Maps to |
|---|---|---|---|
| C-1 | **Security headers present** on *this* response: HSTS, `X-Frame-Options`/anti-clickjacking, `X-Content-Type-Options: nosniff`, CSP | read response headers per URL — do **not** assume uniform headers; docs/Swagger pages often lack what the app root sets | HSTS Not Set, Missing Anti-clickjacking, X-Content-Type-Options Missing, CSP Header Not Set |
| C-2 | **CSP quality**: flag `unsafe-inline`, `unsafe-eval`; flag any directive with **no fallback** (missing `default-src`, `frame-ancestors`, `form-action`, `base-uri`, `object-src`) | parse the CSP string; a missing directive with no fallback = "allow anything" | CSP: script-src unsafe-inline / unsafe-eval, style-src unsafe-inline, **Failure to Define Directive with No Fallback** |
| C-3 | **Cookie flag matrix** for every `Set-Cookie`: `HttpOnly`, `Secure`, `SameSite` (Lax/Strict/None/missing) | one row per cookie; note platform cookies (e.g. Azure `ARRAffinity`) separately | Cookie No HttpOnly, Cookie with SameSite None, Cookie without SameSite |
| C-4 | **Private IP / internal host disclosure** in response bodies, JS bundles, and the CSP itself (RFC1918 `10./172.16-31./192.168.`, `localhost:port`, internal hostnames, other-environment hosts) | grep bodies and `main.*.js`; check the CSP `connect-src`/`img-src` | Private IP Disclosure |
| C-5 | **Timestamp disclosure**: Unix epochs / build dates leaked in JS or responses | grep JS for 10-digit epochs | Timestamp Disclosure - Unix |
| C-6 | **Cache-control** on sensitive responses: ensure `no-store`/`no-cache` where content is sensitive | read `Cache-Control` per URL | Re-examine Cache-control Directives |
| C-7 | **Public API documentation**: Swagger/OpenAPI JSON **and** YAML **and** UI reachable with no auth | GET each; record size/op count | (not a default ZAP rule — a key manual finding) |
| C-8 | **Sensitive files / source**: `appsettings*.json`, `.env`, `.git/config`, `.git/HEAD`, `web.config`, backups. **SPA caveat:** a `200` that returns the SPA `index.html` shell is *not* an exposure — inspect the first bytes before reporting | GET each; compare body to the SPA shell | info disclosure |
| C-9 | **Directory listing / platform endpoints**: `/assets/`, cloud deployment consoles (e.g. Azure Kudu/SCM `*.scm.azurewebsites.net`), `robots.txt`, `sitemap.xml` | GET; expect 403/401/404 | info disclosure |
| C-10 | **CORS reflection**: does an `Origin: https://evil.example` get reflected in `Access-Control-Allow-Origin`? | preflight + simple request | misconfigured CORS |
| C-11 | **Anonymous access-control baseline** (positive control): confirm API/data endpoints return `401`/`403` with no token; record `WWW-Authenticate` and any CSRF gate | GET/POST a few `/api/*` | broken auth (absence = good) |
| C-12 | **Verbose errors / version banners**: stack traces, framework versions, `Server`/`X-Powered-By` | trigger a 404/500; read headers | info leakage |

Record each as Confirmed / Lead / Positive, with the exact request+response (redacted). Collapse per-URL duplicates (see triage).

## Engines: run an automated scanner too

Always run at least one automated scanner in addition to the checklist, so nothing is missed. Pick by what's installed.

### A. OWASP ZAP — native install, headless (preferred when Docker is absent)

Docker is often unavailable on Windows dev machines; the installed ZAP can run headless via its daemon + REST API. This is the authoritative procedure.

```bash
# 1. Launch the daemon (its own home dir, API key disabled, bound to loopback).
#    Run java -jar from the INSTALL DIR so the classpath resolves.
cd "/c/Program Files/ZAP/Zed Attack Proxy"
java -jar zap-2.17.0.jar -daemon -port 8090 -host 127.0.0.1 \
  -dir "<scratch>/zaphome" \
  -config api.disablekey=true \
  -config api.addrs.addr.name=.* -config api.addrs.addr.regex=true &
# 2. Wait until ready
curl -s "http://127.0.0.1:8090/JSON/core/view/version/"
# 3. Seed + import the OpenAPI (so the API surface is catalogued), spider, active scan
curl -s "http://127.0.0.1:8090/JSON/core/action/accessUrl/" --data-urlencode "url=<target>/"
curl -s "http://127.0.0.1:8090/JSON/openapi/action/importUrl/" --data-urlencode "url=<api>/swagger/v1/swagger.json"
curl -s "http://127.0.0.1:8090/JSON/spider/action/scan/" --data-urlencode "url=<target>/" --data-urlencode "maxChildren=15"
curl -s "http://127.0.0.1:8090/JSON/ascan/action/scan/" --data-urlencode "url=<target>/" --data-urlencode "recurse=true"
# 4. Poll /JSON/spider/view/status and /JSON/ascan/view/status to 100%
# 5. Export
curl -s "http://127.0.0.1:8090/OTHER/core/other/htmlreport/" -o evidence/zap-unauth.html
curl -s "http://127.0.0.1:8090/JSON/core/view/alerts/?start=0&count=99999" -o evidence/zap-alerts.json
curl -s "http://127.0.0.1:8090/JSON/core/action/shutdown/"
```

Caveats (learned, important):
- **Rate-limit / politeness:** keep spider `maxChildren` bounded; stop if the target degrades.
- **SPA front ends** crawl thin with the standard spider (few static files) — that's expected; the passive rules on the loaded pages are what matter.
- **API hosts that reject anonymous** return `401`/`403` on every endpoint, so an **active scan of the API yields nothing** and can send tens of thousands of futile requests. Watch `reqCount`; if active-scan progress sits at 0% while requests climb, **stop it** (`/JSON/ascan/action/stop/`) and rely on the passive scan across the imported endpoints.

### B. OWASP ZAP — Docker (when Docker is available)

`docker run --rm -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t <target>` (passive, level ≥0) or `zap-full-scan.py` (adds active, level ≥2). Pulling the image is a download — tell the user first.

### C. Burp Suite — unauthenticated URL-only

Burp is the other industry-standard engine; use it when the user asks for Burp or has it installed. Pick by edition:

- **Burp Suite DAST / Enterprise (REST API)** — fully scriptable for a single URL, no login:
  ```
  POST /api/<ver>/scan   body: { "urls": ["<target>"],
                                  "scan_configurations": [{"type":"NamedConfiguration","name":"Crawl and Audit - Lightweight"}] }
  # poll:  GET /api/<ver>/scan/<id>   until "scan_status":"succeeded"
  # fetch: the scan's issues from the same resource, or export the HTML report
  ```
  For an anonymous pass, supply **no application login** in the scan config. Use a lightweight/passive config first; escalate to a full audit only at destructive level ≥2 with approval.
- **Burp Suite Professional (GUI, headless-ish)** — New scan → **Crawl and audit** → scope = the single URL, **no login credentials**, passive + active per the chosen audit config; then **Target → Issues** or **Report → export (HTML/XML)**. Pro has no fully-supported pure CLI; drive the REST API (DAST) for automation.
- **Burp Suite Community** — has **no automated scanner**. Use it only as an intercepting proxy for *manual* checks (Repeater for header/cookie/CORS observation, manual request replay). State this limitation in the report rather than implying an automated Burp scan ran.

Whichever engine runs, **export the raw report into `evidence/`** and cite it.

## Triage & dedup (do this before reporting)

- **Collapse per-URL duplicates.** A platform cookie or a session-management line repeats on every endpoint; ZAP may show `×750`. Report it once as a single systemic issue, note the instance count, don't inflate severity.
- **Known by-design false positives** (verify, then mark as such, don't drop silently):
  - `XSRF-TOKEN` cookie **without** `HttpOnly` on a login endpoint is **by design** for double-submit CSRF (JS must read it). Not a finding.
  - `Timestamp Disclosure` and `Modern Web Application` / `Authentication Request Identified` / `Session Management Response Identified` are usually informational noise.
- **SPA soft-404:** a static host that returns `index.html` (`<!DOCTYPE html>`) for unknown paths will make a naive scan flag `appsettings.json`, `.env`, `.git/config` as "exposed (200)". Confirm the body before reporting; it is almost always *not* exposed.

## ZAP alert → skill check mapping (coverage audit)

Use this to confirm the manual pass covers each automated alert family.

| ZAP/Burp alert | Severity | Skill check | Report as |
|---|---|---|---|
| CSP: script-src unsafe-inline / unsafe-eval; style-src unsafe-inline | Medium | C-2 | Weak CSP |
| CSP: Failure to Define Directive with No Fallback | Medium | C-2 | Weak CSP (directive completeness) |
| CSP Header Not Set (per URL) | Medium | C-1 | Missing headers on that URL (e.g. Swagger) |
| Missing Anti-clickjacking Header | Medium | C-1 | Clickjacking exposure on that URL |
| Strict-Transport-Security Not Set (per URL) | Low | C-1 | Missing HSTS on that URL |
| X-Content-Type-Options Missing (per URL) | Low | C-1 | Missing nosniff on that URL |
| Cookie No HttpOnly Flag | Low | C-3 | Cookie flags (check for by-design XSRF FP) |
| Cookie with SameSite None / without SameSite | Low | C-3 | Cookie SameSite (collapse per-URL) |
| Private IP Disclosure | Low | C-4 | Internal topology disclosure |
| Timestamp Disclosure - Unix | Low | C-5 | Info leak (usually noise) |
| Re-examine Cache-control | Info | C-6 | Cache-control on sensitive responses |
| Authentication Request Identified / Modern Web App / Session Mgmt Response | Info | — | Informational, no action |
| (Public Swagger JSON+YAML+UI) | Medium | C-7 | Public API documentation |
| (Sensitive files / SPA soft-404) | — | C-8 | Confirm not SPA shell before reporting |
| (CORS reflection) | varies | C-10 | CORS misconfiguration |
| (Anonymous 401/403 baseline) | Positive | C-11 | Controls blocking anonymous access |

## Output

A deduplicated unauthenticated report (`07-reporting.md`): confirmed findings, leads, positives (controls that correctly deny anonymous access), the raw scanner export in `evidence/`, and this mapping table filled in so coverage against the automated scanner is explicit.
