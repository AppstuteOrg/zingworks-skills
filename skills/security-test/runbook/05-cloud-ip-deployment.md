# 05 Cloud, public IP, and deployment security

Purpose: verify external exposure, public IP reachability, and deployment configuration before and after release.

This module includes the public IP and deployment tests you asked for.

## Provider-neutral by design

Nothing here should default to one cloud provider. A given engagement's target usually lives on one of AWS, Azure, or GCP (occasionally more than one, or a smaller provider — DigitalOcean, Hetzner, OVH), and the concepts below map across all of them even though the console names differ. When writing a finding, name the actual provider and its actual setting name; don't carry over Azure-specific terminology into an AWS or GCP engagement out of habit. The table below is the cross-reference to use when translating a check from one provider to another:

| Concept | AWS | Azure | GCP |
|---|---|---|---|
| Identity/access control | IAM, SCPs (Org level) | Entra ID (Azure AD), RBAC | Cloud IAM, Org Policy |
| Network ingress control | Security Groups, NACLs | Network Security Groups (NSG), Azure Firewall | VPC Firewall Rules |
| Public exposure review | AWS Config, IAM Access Analyzer, Trusted Advisor | Azure Policy, Microsoft Defender for Cloud | Security Command Center, Policy Analyzer |
| Database firewall | RDS security groups / VPC | SQL Server firewall rules, "Allow Azure services" exception | Cloud SQL authorized networks |
| Object storage | S3 bucket policy + "Block Public Access" | Storage account "Allow Blob anonymous access" + container access level | Cloud Storage IAM (`allUsers`/`allAuthenticatedUsers`), uniform bucket-level access |
| Temporary access tokens | Presigned URLs (S3), STS tokens | SAS tokens (account/container/blob-scoped) | Signed URLs, short-lived service account tokens |
| Audit logging | CloudTrail | Azure Monitor / Storage diagnostic logs, SQL Auditing | Cloud Audit Logs |
| Threat detection | GuardDuty | Microsoft Defender for Cloud (incl. Defender for SQL/Storage) | Security Command Center (Premium) |
| Secrets management | Secrets Manager / Parameter Store | Key Vault | Secret Manager |
| Multi-cloud CSPM tooling | Prowler, ScoutSuite, Steampipe — all three cover AWS natively and most also cover Azure/GCP; confirm current provider coverage in the tool's own docs before assuming parity |

## What this module checks

- Public IP addresses attached to infrastructure.
- Firewall, security group, and network ingress rules that are too permissive.
- Publicly reachable storage, databases, and management services.
- Exposed ports on public-facing hosts.
- Deployment artifacts for insecure defaults before they go live.

## Cloud posture

When cloud accounts are in scope and read-only access is available:

- Inventory cloud resources and network exposure.
- List attached public IPs.
- Flag overly permissive ingress rules such as open access from anywhere.
- Flag public storage buckets, exposed databases, and other externally reachable services.
- Use read-only cloud tooling where possible.

## Public IP and whitelisting verification

Public IP and whitelisting checks are explicit parts of this skill.

- Confirm which public IPs are attached to the deployment.
- Confirm which source IPs or ranges are allowed for sensitive access.
- Look for wildcard or overly broad IP whitelists.
- Look for services that should not be internet-facing.
- Map which internal services are reachable from the public internet.

## External surface and port verification

Where external surface mapping is in scope:

- Verify which TCP/UDP ports are open and reachable on public IPs or domains.
- Confirm whether expected services are exposed and whether unexpected ones are reachable.
- Record the reachable surface rather than assuming it.

## IaC and deployment configuration

Where deployment manifests are in scope:

- Review Terraform, CloudFormation, Kubernetes YAMLs, Dockerfiles, Helm charts, and similar artifacts.
- Flag wildcard IP whitelists, unencrypted volumes, containers running as root, and missing network policies.
- Flag privilege and RBAC issues where relevant.
- Prefer pre-deployment review to catch misconfigurations before release.

## Output

- Public IP inventory.
- Open or overly permissive access rules.
- Exposed services and reachable ports.
- Deployment configuration issues.
- Whether findings are confirmed or need deeper review.

Keep cloud and network tests read-only unless the engagement explicitly authorizes otherwise.
