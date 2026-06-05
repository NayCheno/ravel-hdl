# RavelHDL v0.4 Gate Graduation Policy

## Gate Classification

| Status | Meaning |
|---|---|
| `phase0_mvp_gate` | Founding gate, always in `make validate` |
| `limited_current_gate` | Gate with known scope limits, in `make validate` |
| `advanced_design_target` | Design target, NOT in `make validate`, no validation commands |

## Graduation Requirements

To move from `advanced_design_target` to `limited_current_gate`:

1. `examples/status.json` updated with `limited_current_gate` classification
2. `PROJECT_MANIFEST.json` updated with new limited status
3. `README.md` and `docs/project_status_zh.md` updated
4. `ravel check` passes without errors
5. `ravel check --json` golden with `ok: true`, empty diagnostics
6. `ravel ast-json` golden
7. `ravel format` golden (parse-format-parse idempotent)
8. `ravel emit-sv` golden
9. `ravel trace-json` golden
10. `ravel sv-trace-json` golden
11. `ravel typed-ast-json` golden
12. `make validate` covers the gate (check + emit-sv)
13. Optional SV lint evidence (Icarus + Verilator) — recommended, documented exceptions acceptable
14. `make evidence` covers the gate

## Raw RHS Policy

- v0.4 current gates must not use expression-level `ram.read(addr)` as RHS
- All RHS expressions must have parsed `Expr` (not `None`)
- `RVL0630` fires on unparsed RHS with operators
- `RVL0605` fires on unsupported method calls including `ram.read(addr)`

## Non-claim Rules

- Fixed-depth FIFO must not be claimed as arbitrary-depth FIFO
- Pipeline stage must not be claimed as automatic scheduler
- SVA smoke assertions must not be claimed as formal proof
- Seed benchmark must not be claimed as production QoR result
- Live LLM result must not be claimed as deterministic CI baseline
