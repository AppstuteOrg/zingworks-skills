# 02 SAST, SCA, and secret detection

Purpose: inspect source, dependencies, and Git history for known insecure patterns and exposed credentials.

Goal: produce exact, reproducible findings with file paths, versions, or verified exposures where possible.

## SAST

Use static analysis on the .NET and Angular source when available.

- Run a configurable static analyzer such as Semgrep against the source tree.
- Focus on insecure coding patterns that match the app stack, including input handling, deserialization, authz enforcement, and injection-prone patterns.
- Record the file path, line number, and rule or pattern that fired.
- Treat findings as leads unless they can be confirmed in code review.

## SCA

Use software composition analysis on package manifests and, where relevant, container images.

- Scan package lockfiles and manifests for known published vulnerabilities.
- Where container images are in scope, scan the image as well.
- Record exact library versions and matched advisories.
- Prefer confirmed version matches over generic warnings.

## Secret detection

Use secret scanning on the repo and, where authorized, on Git history.

- Run a fast local secret scanner for current files.
- Run a verified-history scanner where the goal is to confirm whether discovered credentials are live.
- If a credential is found, do not test it against systems you do not own or have permission to test.
- Record what was found, where, and what verification was performed.

## Output

- SAST findings with file and line references.
- SCA findings with versions and advisories.
- Secret findings with location and verification status.

This module is read-only in nature and is usually safe at destructive level 0.
