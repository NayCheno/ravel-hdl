# RavelHDL v0.4 Baseline Audit

生成日期: 2026-06-04
仓库: NayCheno/ravel-hdl

> 本文是 v0.4 启动前的历史基线审计，记录 2026-06-04 当时的
> gate 状态。v0.4 发布状态以 `examples/status.json` 和
> `docs/v0_4_release_status_zh.md` 为准。后续 `sync_fifo.rvl` 与
> `ready_valid_pipeline.rvl` 已从 advanced target 毕业为 limited current gate。

## Historical Current Gates (31 gates)

All 31 current gates (phase0_mvp_gate + limited_current_gate) pass `make validate`.

### Known lint exceptions (pre-existing, not regressions):

| Example | Tool | Issue |
|---|---|---|
| `ready_valid_register_slice.rvl` | Icarus | Emits clocked SVA assertion; Icarus `--lint-only` rejects the syntax |
| `fsm_3state.rvl` | Verilator | Emits case-default construct that triggers Verilator warning |

Both are protocol-level syntax gaps, not compiler bugs.

## Historical Advanced Targets (4 gates)

| Example | Status | Blocker |
|---|---|---|
| `sync_fifo.rvl` | advanced | Expression-level memory read `ram.read(addr)` unsupported; param arithmetic needed |
| `ready_valid_pipeline.rvl` | advanced | `pipeline` syntax unsupported; needs rewrite with explicit FSM |
| `memory_accumulator.rvl` | advanced | Expression-level `ram.read(addr)` unsupported; accumulator seed exists |
| `fsm_arbiter.rvl` | advanced | N-request parameterized arbiter; 2-request seeds exist |

## Current v0.4 Status

| Example | v0.4 status | Scope |
|---|---|---|
| `sync_fifo.rvl` | `limited_current_gate` | Fixed depth=4 memory-backed FIFO, two-port `sync_mem`, explicit `rptr`/`wptr`/`count`; not arbitrary-depth full FIFO. |
| `ready_valid_pipeline.rvl` | `limited_current_gate` | Single-stage ready/valid pipeline with explicit `valid_reg`/`data_reg`; no `pipeline {}` sugar or multi-stage scheduling. |
| `memory_accumulator.rvl` | `advanced_design_target` | Full accumulator remains unsupported; `memory_accumulator_seed.rvl` is the current limited gate. |
| `fsm_arbiter.rvl` | `advanced_design_target` | N-request generic arbiter remains unsupported; 2-request priority and round-robin seeds are current gates. |

## Evidence baseline

- Historical `build/evidence/summary.json`: schema `ravel.evidence.summary.v1`, 31 gates
- Icarus Verilog: 30/31 pass
- Verilator: 30/31 pass
- Docker image: `ravel-hdl-dev:ubuntu24.04`
- `make docker-validate` passes
