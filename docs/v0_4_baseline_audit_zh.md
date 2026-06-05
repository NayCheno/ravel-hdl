# RavelHDL v0.4 Baseline Audit

生成日期: 2026-06-04
仓库: NayCheno/ravel-hdl

## Current Gates (31 gates)

All 31 current gates (phase0_mvp_gate + limited_current_gate) pass `make validate`.

### Known lint exceptions (pre-existing, not regressions):

| Example | Tool | Issue |
|---|---|---|
| `ready_valid_register_slice.rvl` | Icarus | Emits clocked SVA assertion; Icarus `--lint-only` rejects the syntax |
| `fsm_3state.rvl` | Verilator | Emits case-default construct that triggers Verilator warning |

Both are protocol-level syntax gaps, not compiler bugs.

## Advanced Targets (4 gates)

| Example | Status | Blocker |
|---|---|---|
| `sync_fifo.rvl` | advanced | Expression-level memory read `ram.read(addr)` unsupported; param arithmetic needed |
| `ready_valid_pipeline.rvl` | advanced | `pipeline` syntax unsupported; needs rewrite with explicit FSM |
| `memory_accumulator.rvl` | advanced | Expression-level `ram.read(addr)` unsupported; accumulator seed exists |
| `fsm_arbiter.rvl` | advanced | N-request parameterized arbiter; 2-request seeds exist |

## Evidence baseline

- `build/evidence/summary.json`: schema `ravel.evidence.summary.v1`, 31 gates
- Icarus Verilog: 30/31 pass
- Verilator: 30/31 pass
- Docker image: `ravel-hdl-dev:ubuntu24.04`
- `make docker-validate` passes
