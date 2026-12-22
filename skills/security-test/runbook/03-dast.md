# 03 DAST and template scanning

Purpose: test the running application from the outside using controlled HTTP requests.

Goal: confirm runtime behavior such as missing security controls, misconfigurations, and exploitable response patterns.

## Scope

- Run only against staging or an environment you own or have explicit written authorization to test.
- Work from the recon inventory so the scan is focused instead of blind.
- Include both the Angular front end and the .NET API where reachable.

## How to do it deterministically

- Use template-based scanning where helpful, with a defined template set.
- Use a proxy-based scanner to observe behavior and collect evidence.
- Compare responses against expected behavior and record the exact request and response that support each observation.
- Keep the test scope bounded to what was authorized.

## What to look for

- Missing or weak security headers.
- Exposed admin or management surfaces.
- Input handling differences that suggest injection or validation issues.
- Authentication and session weaknesses visible from the outside.
- Misconfigured CORS, redirects, or access control visible in HTTP behavior.
- Information leakage in errors or responses.

## Output

- Finding location and HTTP evidence.
- Observed versus expected behavior.
- Whether the observation is a confirmed issue, a lead, or inconclusive.

Treat scanner output as a starting point. Confirm manually where possible before labeling something high risk.
