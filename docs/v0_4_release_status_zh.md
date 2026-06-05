# RavelHDL v0.4 Release Status

## Release Overview

v0.4 graduates two advanced design targets to limited current gates:

- `examples/sync_fifo.rvl` — memory-backed sync FIFO (fixed depth=4, two-port sync_mem, ready/valid)
- `examples/ready_valid_pipeline.rvl` — single-stage ready/valid pipeline (explicit valid/data registers, backpressure)

Both gates use existing supported syntax only: no expression-level memory reads, no pipeline scheduling sugar.

## Gate Status Summary

| Category | Count | Detail |
|---|---|---|
| Current gates (phase0_mvp_gate + limited_current_gate) | 33 | All pass `make validate` |
| Advanced design targets | 2 | fsm_arbiter.rvl, memory_accumulator.rvl |
| Total examples | 35 | 33 current + 2 advanced |

## Advanced Targets (Not Graduated)

| Example | Reason |
|---|---|
| `memory_accumulator.rvl` | Expression-level `ram.read(addr)` unsupported; needs latency-aware expression model (E1-E3) |
| `fsm_arbiter.rvl` | Chained ternary exceeds parser limits; needs parameterized request width (E1-E2) |

Both have explicit v0.4 release decisions: `docs/v0_4_accumulator_graduation_decision_zh.md`, `docs/v0_4_arbiter_graduation_decision_zh.md`.

## Evidence

- `make validate`: 274 Rust tests + 101 Python tests pass

- `make docker-evidence`: 31 gates pre-collected, Icarus 30/31, Verilator 30/31 (2 new v0.4 gates pending Docker re-collection)
## Known Limitations

- No expression-level memory read (`ram.read(addr)` remains unsupported)
- No pipeline scheduling sugar (explicit registers only)
- No arbitrary-depth FIFO (fixed depth=4)
- No formal proof (SVA assertions are smoke tests only)
- No CIRCT/MLIR backend
- No Yosys/synthesis gate
- Optional SV lint evidence, not required for `make validate`

## Acceptance

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
uv lock --check
uv run python -m unittest discover -s tests/python
make validate
make docker-validate         # Docker-based validation
make docker-evidence         # Docker-based SV lint evidence
```
