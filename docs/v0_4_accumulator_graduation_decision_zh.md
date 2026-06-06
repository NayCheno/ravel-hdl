# Memory Accumulator v0.4 Release Decision

## Decision: Graduate Limited D4 Gate

`examples/memory_accumulator.rvl` is now a `limited_current_gate` for v0.4.
The graduated scope is a latency-aware FSM accumulator that uses explicit
core sync memory reads, accumulator/result registers, and enum-state `match`
control.

## Scope

| Item | Decision |
|---|---|
| Core sync read | Supported through `read ram[addr] -> rdata;` |
| Latency handling | Explicit `Read -> Accumulate` state transition |
| Expression-level `ram.read(addr)` | Still unsupported and covered by `RVL0605` invalid fixtures |
| Ready/valid memory coupling | Still future work |
| Generic accumulator scheduling | Still future work |

## Evidence

- `examples/status.json` marks `examples/memory_accumulator.rvl` as
  `limited_current_gate`.
- `Makefile validate` runs `check` and `emit-sv` for the example.
- Golden coverage includes check JSON, AST JSON, typed AST JSON, canonical
  format, SystemVerilog, trace JSON, and SV trace JSON.

## Remaining Future Work

- Expression-level memory read with an explicit latency model.
- Protocol-memory semantics binding for ready/valid memory integration.
- Optional temporal diagnostics for read-result use across FSM states.
