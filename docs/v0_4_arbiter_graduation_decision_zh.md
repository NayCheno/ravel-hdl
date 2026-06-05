# FSM Arbiter v0.4 Release Decision

## Decision: Remain advanced_design_target

`examples/fsm_arbiter.rvl` stays as `advanced_design_target` for v0.4.
It is NOT graduating to limited_current_gate.

## Blockers

| Blocker | Detail |
|---|---|
| N-request generic syntax | Uses chained ternary with state comparison that parser does not support |
| Parameterized request width | Would require parameterized port arrays or vector input |
| Multi-line chained expression | `state := state == Idle ? (req0 ? Grant0 : (req1 ? Grant1 : Idle)) :` exceeds current expression parser limits |
| Compact ternary chain | Plan explicitly forbids compact chained ternary as a current gate pattern |

## What exists

Three 2-request arbiter seeds are `limited_current_gate`:
- `fsm_arbiter_match_seed.rvl` — basic match skeleton
- `fsm_priority_arbiter_2.rvl` — priority arbiter with ternary grants
- `fsm_round_robin_arbiter_2.rvl` — round-robin with nested when

These demonstrate the explicit match/when/default programming model.

## What would be needed for graduation

- Parser support for multi-line chained expressions or alternative arbiter syntax (E1-E2)
- Parameterized request width (E2)
- Fixed 4-request seed gate as intermediate step (Section 5.5)
- Full N>2 arbiter semantics with one-hot grant, fairness policy

## Timeline

Target v0.5 or later. A fixed 4-request seed may be viable for v0.4 stretch if parameter infrastructure matures.
