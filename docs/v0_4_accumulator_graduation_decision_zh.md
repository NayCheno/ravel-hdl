# Memory Accumulator v0.4 Release Decision

## Decision: Remain advanced_design_target

`examples/memory_accumulator.rvl` stays as `advanced_design_target` for v0.4.
It is NOT graduating to limited_current_gate.

## Blockers

| Blocker | Detail |
|---|---|
| Expression-level `ram.read(addr)` | Uses expression-level memory read as RHS, which requires latency-aware expression model |
| Ready/valid coupling | Uses ready/valid handshake + memory interaction that requires protocol-memory semantics binding |
| Multi-cycle semantic proof | Read→compute→writeback cycle model not yet verified against SV lowering |

## What exists

`examples/memory_accumulator_seed.rvl` is a `limited_current_gate` providing a 3-cycle FSM accumulator with explicit read target register. It demonstrates the core pattern (read→compute→writeback) without expression-level reads.

## What would be needed for graduation

- Latency-aware expression model (E1-E3)
- Expression-level memory read with explicit latency type
- Full checker diagnostics for read latency misuse (RVL0820-0829 range)
- Protocol-memory semantics binding (E3+E4)
- Ready/valid handshake integration

## Timeline

Target v0.5 or later.
