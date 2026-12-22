# 07 Reporting

Every run should produce a structured report using `report-template.md`.

## Before writing the report

Confirm:
- What was actually run.
- What scope was covered.
- What destructive level was used.
- What data or state was touched.
- Which findings are confirmed, which are leads, and which are inconclusive.

## Report content rules

- Be specific. Name the endpoint, parameter, file, or resource where relevant.
- Include evidence references, not just conclusions.
- Separate confirmed issues from suspected issues.
- Note anything that could not be tested safely at the chosen destructive level.
- Note cleanup or state-change impact where applicable.
- Flag high-risk items for human review.

## Finding format: proof + why it matters

Every finding gets two short, mandatory parts beyond its description, in this order:

1. **Proof** — the minimum reproduction that lets a skeptical reader verify the claim themselves: the exact request and response (status code, key header or body fragment), the exact config setting read, or the exact source file/line. Redact secret values and PII; the *shape* of the evidence is what proves the claim, not the sensitive content. One or two lines is usually enough — a proof block that needs paragraphs of explanation is a sign the finding needs tightening, not more words.
2. **Why it matters** — one plain-language sentence a non-technical stakeholder can read without decoding the proof: what a real attacker could do with this, not a restatement of the technical mechanism. ("Anyone on the internet can download every customer's loan file," not "the container's anonymous access level is Container.")

This pairing is what separates a finding someone can act on from a line item nobody double-checks. Apply it per-finding, not just once at the top of the report — see `report-template.md` for the exact fields.

## Confidence language

Use clear language — see `11-verification.md` for how to decide which applies before writing it down:
- Confirmed: there is reproducible evidence under the tested conditions, and it survived a self-adversarial check for a simpler non-vulnerable explanation.
- Likely: strong indicators but not fully confirmed.
- Lead / Needs validation: a real signal, not yet proven — state the exact missing fact.
- Inconclusive: not enough evidence at this time.
- Rejected: investigated and disproved; keep out of the main findings list.

Do not overstate certainty. A report with three well-proven Critical findings is more useful, and more credible under follow-up questions, than one with ten "Confirmed" items where half don't hold up.

## Review handling

If the run touched auth, state mutation, or destructive-level testing, include a section that says what a reviewer should validate manually. This is especially important for:
- Authorization logic.
- Business logic abuse.
- Exploitability judgments.
- Any live credential or secret exposure.

## Delivery

Prefer the report format requested in the run config. If both markdown and JSON are useful, provide both: markdown for reading and JSON for machine handling.
