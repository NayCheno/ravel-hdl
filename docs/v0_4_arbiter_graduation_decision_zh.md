# FSM Arbiter v0.4 Release Decision

## Decision: Graduated as a Limited C3 Gate

`examples/fsm_arbiter.rvl` now graduates to `limited_current_gate` as a
2-request canonical enum/match priority arbiter. This does not graduate generic
N-request arbitration, weighted priority, or formal fairness/liveness support.

## Remaining Blockers for Full Arbiter Support

| Blocker | Detail |
|---|---|
| N-request generic syntax | Requires parameterized request width or vector ports |
| Parameterized request width | Would require parameterized port arrays or vector input |
| Compact ternary chain | The graduated gate uses explicit `match`; compact chained ternary remains outside the current profile |
| Formal fairness/liveness | Current assertion support is smoke-level and not a bounded proof |

## What exists

Four 2-request arbiter examples are `limited_current_gate`:
- `fsm_arbiter.rvl` — canonical priority arbiter gate
- `fsm_arbiter_match_seed.rvl` — basic match skeleton
- `fsm_priority_arbiter_2.rvl` — priority arbiter with ternary grants
- `fsm_round_robin_arbiter_2.rvl` — round-robin with nested when

These demonstrate the explicit match/when/default programming model.

## What would be needed for full/generic graduation

- Parameterized request width (E2)
- Fixed 4-request seed gate as intermediate step (Section 5.5)
- Full N>2 arbiter semantics with one-hot grant, fairness policy

## Timeline

Target v0.5 or later for generic N-request support. A fixed 4-request seed may
be viable before parameter infrastructure matures.
