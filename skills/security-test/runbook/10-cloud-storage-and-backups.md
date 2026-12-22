# 10 Cloud storage, backups, and data-lifecycle exposure

Purpose: object storage (Azure Blob, AWS S3, GCS) and backup artifacts are a routinely-missed attack surface — a single misconfigured flag can expose the entire dataset with no authentication at all, worse than most application-level bugs. This runbook exists because exactly that was found during a prior engagement: a storage account with anonymous container access enabled exposed thousands of loan/KYC documents, and the same setting applied — by configuration, unverified — to a production container and a database-backup container.

Run this whenever cloud credentials or portal access are in scope (`cloud-ip-deployment` category), even at destructive level 0 — every check here is read-only.

## This runbook is provider-neutral

It was written up after a storage exposure found on Azure, but the failure mode — one anonymous-access flag exposing everything — is identical on every object-storage provider. Run every check below regardless of which cloud the target uses; don't skip it just because the target is AWS or GCP instead of Azure.

| Check | AWS (S3) | Azure (Blob Storage) | GCP (Cloud Storage) |
|---|---|---|---|
| Account/project-level public-access switch | Account "Block Public Access" settings (4 sub-settings — check all 4) | Account-level "Allow Blob anonymous access" | Org Policy `constraints/storage.publicAccessPrevention` |
| Per-container/bucket access level | Bucket policy + ACLs (a bucket can be Block-Public-Access-exempt even if the account default blocks it) | Per-container access level: Private / Blob / Container | IAM bindings on the bucket: `allUsers` (public) / `allAuthenticatedUsers` (any Google account) |
| Network restriction | Bucket policy conditions / VPC endpoint-only policies | Storage account networking: "Selected networks" vs "All networks" | Bucket-level IAM + VPC Service Controls |
| Temporary access tokens | Presigned URLs — check expiry and scope | SAS tokens — check expiry, scope (account/container/blob), and permissions (read vs write vs delete) | Signed URLs — check expiry and scope |
| Shared-key vs identity auth | Access keys vs IAM roles | Storage account access keys vs Entra ID (Azure AD) auth | HMAC keys vs service-account/IAM auth |
| Encryption at rest | SSE-S3 / SSE-KMS | Storage Service Encryption, customer-managed vs service-managed keys | Google-managed vs customer-managed encryption keys (CMEK) |
| Access logging | S3 server access logs / CloudTrail data events | Storage diagnostic logs / Azure Monitor | Cloud Audit Logs (Data Access logs) |
| Threat detection | GuardDuty (S3 protection) | Microsoft Defender for Storage | Security Command Center |

For each storage account/bucket in scope, read every row above for the provider actually in use — do not assume AWS-only or Azure-only coverage from habit.

- **Anonymous/public access flag.** This single flag is usually the root cause — note it explicitly, separately from any per-container/per-bucket setting.
- **Per-container/per-bucket access level.** A container/bucket can be more permissive than the account/project default (or, on AWS, individually exempted from account-level Block Public Access) — read the actual level for *every* container/bucket, not just the one you're authorized to open.
- **Network rules.** Is public network access restricted to selected networks/IPs, or open to "all networks"? Compare this against the equivalent database-firewall setting in the same environment — a common failure pattern is hardening the database firewall while leaving storage wide open (or vice versa), because they're configured in different consoles by different people.
- **Encryption and key management.** Encryption at rest, customer-managed vs provider-managed keys, and whether shared-key/access-key auth is enabled alongside or instead of identity-based (IAM/Entra/service-account) auth.

## Tool-assisted discovery (optional, still read-only)

[BBOT](https://github.com/blacklanternsecurity/bbot) (AGPL-3.0; invoke as an external tool — don't vendor its code) ships dedicated bucket-discovery modules across six providers, useful for the *discovery* half of this runbook (finding buckets related to a target domain/company name you didn't already know about) — it does not replace the manual configuration review above. **It's Linux/macOS-only**, so on Windows run it via its official Docker image: `docker run --rm blacklanternsecurity/bbot:stable -t <target-domain> -p cloud-enum` (run `check-docker.js` first — see `SKILL.md`).

- `bucket_amazon` — AWS S3
- `bucket_microsoft` — Azure Blob
- `bucket_google` — GCS
- `bucket_digitalocean` — DigitalOcean Spaces
- `bucket_firebase` — Firebase (often missed because it's not "storage" in name)
- `bucket_hetzner` — Hetzner Object Storage
- `bucket_file_enum` — downloads files from buckets that turn out to be open (only run this against buckets already authorized for content review, per the scope rule below)

The `cloud-enum` preset bundles the bucket-discovery modules. Keep it to passive/discovery use — these modules work by permutating likely bucket names, which generates real requests against third-party infrastructure (AWS/Azure/GCP's own endpoints) even though the target account itself isn't touched until a bucket is confirmed to belong to it.

## Proving (not assuming) anonymous access — stay in scope

If the account-level flag is on, don't stop at configuration — confirm it, but **only for the container/bucket explicitly in scope**:

- Unauthenticated container/bucket **listing**: a plain `GET` to the container-list or bucket-list endpoint with no credentials. A 200 with object names returned is the proof.
- Unauthenticated **single-object read**: fetch one object's headers (or a small/already-non-sensitive object) with no credentials. A 200 is enough to prove download access works — you do not need to open or save the file's contents.
- **Do not** list or open containers/buckets outside the authorized scope (e.g. a `-prod` or `-backup` container when only `-dev` was authorized). If the same account-level flag and the same per-container access level apply to an out-of-scope container, report it as a **configuration-based finding** ("by the same configuration, X is also public — not verified by retrieval, scope excluded it") rather than testing it directly. This keeps the proof honest (what was actually retrieved vs what is inferred from config) and keeps you inside authorization.

## Backup artifacts — treat as maximum sensitivity

A container or bucket whose name suggests backups (`backup`, `dump`, `snapshot`, `archive`, `sql-backup`, a date-stamped prefix) deserves escalated handling:

- If anonymous/public access applies to it, this is at least as severe as the application's worst data-exposure finding — a database backup can contain the *entire* dataset, including tables an API never exposes (other customers' data, internal admin tables, historical records, sometimes credentials or connection strings stored in config tables).
- Report this as **Critical** even when only confirmed by configuration (not retrieval), with a clear note of what was and wasn't verified by direct access.
- Recommend immediate remediation (set to Private / block public access) as a standalone urgent action, separate from and faster than any application-level fix.

## Access logging and breach assessment

- Check whether storage access logging / diagnostic logs are enabled. If a public-access misconfiguration has existed for any length of time and logs are retained, recommend a log review for anonymous `GET` requests as part of incident response — this is how you'd tell whether the exposure was merely *possible* or was *actually exploited*.
- If logs show no retention or logging was off, say so plainly: "whether this was accessed by anyone besides this test cannot be determined from available logs."

## Multi-tenancy and data lifecycle (if in scope)

- For a multi-tenant app, check whether storage paths/container names are tenant-scoped and whether a SAS token or shared access signature, if used, is scoped to the narrowest container/path and has a short, bounded expiry (not an account-level, long-lived, or no-expiry SAS).
- Export/download and deletion flows: does "delete" perform a real delete or only a soft/logical one (relevant to both data-retention policy and to the kind of soft-delete residue that destructive-level testing can leave — see `06-destructive-ladder.md`)? Does an export endpoint apply the same per-record authorization as the underlying read endpoint, or does it bypass it (a common gap — export code paths are often written later and miss the authz checks the read API has)?

## Reporting

Use the same proof + why-it-matters format as everywhere else. For a storage-exposure finding, the proof is the exact unauthenticated request and its response code — never a live hyperlink to the exposed data in the report itself (a link would let any reader of the report pull the real data). State clearly which containers/objects were directly verified vs inferred from shared configuration.
