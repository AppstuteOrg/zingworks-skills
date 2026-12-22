# 06 Destructive ladder

This runbook defines what the skill may do at each destructive level.

The level is an explicit input. The skill does not raise it on its own.

## Level 0
- Passive only.
- Discovery and read-only observation.
- No state changes.
- No active scanning against targets unless separately authorized.

## Level 1
- Read-oriented probing.
- Light parameter and header probing.
- No state changes.
- No auth abuse.

## Level 2
- Low-impact input variation.
- Non-destructive fuzzing focused on validation and error behavior.
- May include bounded active scanning where authorized.

## Level 3
- Expanded probing.
- Broader parameter coverage and richer payload variety.
- Still no intentional state change or auth abuse.

## Level 4
- Safe stateful mutation on resettable test data.
- Exercises state-changing endpoints with a cleanup or reset path.
- No auth abuse.

## Level 5
- Controlled destructive actions on throwaway or resettable data.
- May intentionally change or remove test data that is known to be disposable.
- Requires confirmed disposable or resettable data.

## Level 6
- Auth and access-control stress under controlled conditions.
- IDOR, role/claim variation, session patterns, and flow reordering on isolated test identities and data.
- Requires disposable or isolated test data.

## Level 7
- Aggressive mutation with strict guardrails.
- Higher volume and broader coverage.
- Requires monitoring and rollback readiness.

## Level 8
- Heavy adversarial testing.
- Combined input fuzzing, authz variation, and state-transition abuse within owned scope.

## Level 9
- Near-live stress destructive pass.
- Hostile-style pass restricted to owned test scope.
- Only after lower levels validated safety and rollback.

## Level 10
- Full destructive red-team-style pass.
- Highest impact and widest scope.
- Requires explicit approval, isolated environment, controlled data, monitoring, and rollback plan.
- Not a default.

## When to stop

Stop or dampen if:
- The app shows instability.
- Responses become unpredictable.
- Test data is not clearly disposable or resettable.
- Scope or approval is unclear.

## Cleanup expectation

For any level that can mutate state:
- Record what may change.
- Use test data that can be reset or discarded.
- Capture cleanup steps.
- Do not leave the environment dirty without a documented reason.
