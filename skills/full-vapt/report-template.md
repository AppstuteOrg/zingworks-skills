# Security Test Report

## Run metadata

- App profile:
- Target environment:
- Scope:
- Out of scope:
- Authentication context:
- Destructive level:
- Test start:
- Test end:
- Run by:
- Approved by:
- Cloud credential mode:
- Report format:

## App profile summary

- Architecture:
- Front end:
- Back end:
- Auth model:
- Roles/tenants:
- Notable features in scope:
  - File upload:
  - Export/import:
  - State-changing flows:
  - Admin or privileged features:

## Coverage

### Included test categories

- [ ] Surface discovery and inventory
- [ ] Code and dependency audit
- [ ] Runtime application scanning
- [ ] Auth and access control testing
- [ ] Input and adversarial mutation testing
- [ ] Cloud, public IP, and deployment security
- [ ] Cloud storage, backups, and data-lifecycle exposure
- [ ] OWASP API Security Top 10 explicit pass
- [ ] Controlled destructive escalation

### OWASP API Security Top 10 coverage

(Fill in when `09-owasp-api-top10.md` was used. Mark untested items "Not tested — needs level ≥N" rather than omitting them.)

| OWASP API | Result | Evidence pointer |
|---|---|---|
| API1 Broken object-level authz | | |
| API2 Broken authentication | | |
| API3 Excessive data exposure / mass assignment | | |
| API4 Unrestricted resource consumption | | |
| API5 Broken function-level authz | | |
| API6 Unrestricted business flows | | |
| API7 SSRF | | |
| API8 Security misconfiguration | | |
| API9 Improper inventory | | |
| API10 Unsafe consumption of APIs | | |

### What was tested

- Endpoints and routes covered:
- Parameters covered:
- Auth flows covered:
- Cloud resources covered:
- Deployment artifacts covered:

### What was not tested

- Reasons for gaps:

## Findings

### Finding 1

- ID:
- Title:
- Location:
- Category (incl. OWASP API # if applicable):
- Observed behavior:
- Expected behavior:
- **Proof** (exact request/response, config, or source line — values/PII redacted):
- **Why it matters** (one plain-language sentence on real-world impact):
- Confidence (Confirmed / Likely / Needs validation / Inconclusive — see `11-verification.md`):
- Severity reasoning:
- Suggested next step:

### Finding 2

- ID:
- Title:
- Location:
- Category (incl. OWASP API # if applicable):
- Observed behavior:
- Expected behavior:
- **Proof**:
- **Why it matters**:
- Confidence:
- Severity reasoning:
- Suggested next step:

(Add rows as needed. Every finding needs a Proof and a Why it matters line — see `07-reporting.md`.)

## Leads needing human review

- Item:
- Why it needs review:
- What to validate:

## State changes and cleanup

- Mutations performed:
- Data affected:
- Cleanup performed:
- Cleanup status:

## Public IP and deployment results

- Public IPs identified:
- Open or overly permissive access rules:
- Exposed services or ports:
- Deployment configuration issues:

## Cloud storage and backup exposure

(Fill in when `10-cloud-storage-and-backups.md` was used.)

- Storage accounts/buckets reviewed:
- Anonymous/public-access flags found:
- Containers/buckets directly verified as publicly readable (proof attached above):
- Containers/buckets inferred exposed by shared configuration but **not** directly retrieved (name them, and say why not — out of scope, etc.):
- Backup-named containers/buckets and their access level:
- Access-logging status for breach assessment:

## Gaps and limitations

- What could not be tested safely:
- What requires manual verification:
- What was outside scope:

## Recommended actions

- Immediate:
- Short term:
- Longer term:

## Approvals and notes

- Authorization basis:
- Environment isolation notes:
- Destructive level approval:
- Reviewer notes:
