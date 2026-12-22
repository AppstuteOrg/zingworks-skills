# 11 Independent verification before a finding is "Confirmed"

Purpose: the single biggest failure mode of an AI-assisted security review isn't missing a bug — it's **over-claiming** one: reporting "Confirmed" on something that's actually a misread response, a client-side-only control that's backed by a real server-side check, or a defense-in-depth gap dressed up as an exploit. This runbook borrows a pattern from Cloudflare's `security-audit-skill`: the step that checks a finding should not be the same reasoning pass that found it.

## The three verdicts

Every finding gets exactly one of these — never report something as "Confirmed" if it only fits "Needs validation":

- **Confirmed** — there is a complete, reproducible chain of evidence: the exact request/response, config read, or source lines, *and* nothing contradicts it (e.g. a client-side-only restriction that a server-side check actually backs up would not be "Confirmed" broken auth).
- **Needs validation** — there's a real signal (a suspicious pattern, a partial response, a sink that looks unsafe) but the chain isn't complete — e.g. a code-level SSRF sink was found but live exploitation wasn't attempted or approved, or a config flag suggests exposure but retrieval wasn't in scope to prove it. State the exact missing fact ("not confirmed because live SSRF against cloud metadata wasn't approved for this run").
- **Rejected** — investigated and disproved. Keep rejected candidates out of the final report's findings list, but it's fine to note a couple in an appendix/notes section if they're the kind of thing a reviewer would otherwise ask about ("checked X for SQL injection, parameterized, not exploitable").

## Before marking anything "Confirmed"

Run a short self-adversarial pass on each candidate finding, asking:

1. **Is there a simpler, non-vulnerable explanation?** (A 200 response with an empty body isn't a data leak. A client validation error isn't the same as a missing server-side check. A rate-limit header absent from one response doesn't mean no rate limiting exists anywhere.)
2. **Does the evidence actually show what the write-up claims?** Re-read the raw response/config next to the claim sentence by sentence.
3. **Is this a defense-in-depth gap, not a vulnerability?** If an outer control (auth middleware, a WAF, a gateway) would already block the attack path in practice, say so — report the inner gap as a hardening note, not as an exploitable finding, unless the outer control was also shown to be missing or bypassable.
4. **Would a skeptical reviewer, reading only the proof block, reach the same conclusion?** If the proof block needs the surrounding prose to be convincing, the proof is too thin — tighten it or downgrade the verdict.

## When higher assurance is worth it

For a small number of the highest-impact candidates (typically the ones that will become the report's headline findings), it's worth spending a second, independent pass before finalizing:

- If working with a subagent architecture, hand the *raw evidence only* (the request/response, the code excerpt, the config) to a fresh subagent with no framing beyond "does this evidence support the claim '<finding>' being true? Answer Confirmed / Needs validation / Rejected and say why" — not the narrative write-up, and not "please confirm this vulnerability." Framing the ask as a conclusion to agree with defeats the point.
- Without a subagent available, do the same thing mentally: set the draft write-up aside, re-derive the conclusion from the raw evidence alone, and see if it still matches.
- This is worth the extra step for Critical/High findings and skippable for Low/Informational ones — calibrate effort to what the finding will be used for (a Critical finding presented to leadership or regulators deserves more scrutiny than a missing security header).

## Report language discipline

- State confidence in plain words, consistently: "Confirmed", "Likely" (strong evidence, one assumption short of proof), "Lead"/"Needs validation" (real signal, not proven), "Inconclusive" (tried, couldn't tell either way).
- Never present a Lead as a Confirmed finding to make the report look more impactful — an inflated report that doesn't hold up under question damages trust in the whole engagement, including the parts that were solid.
- Where a finding is a chain (e.g. "broken authz → reachable SSRF sink"), say so explicitly and note which link in the chain was actually proven vs inferred.
