# Changelog

All notable release-facing changes are tracked here. Release gate counts are
derived from `examples/status.json`; do not edit counts by hand without running
`uv run python scripts/check_release_consistency.py`.

## Unreleased

- Added a machine-checkable release consistency gate for release records,
  artifact bundle contents, and Makefile wiring.

## v0.4 Artifact Baseline - 2026-06-05

- Commit hash: `b706f92`.
- Gate count: 38 current gates from `examples/status.json`:
  1 `phase0_mvp_gate` and 37 `limited_current_gate`.
- Advanced design targets: 0 top-level examples remain outside the current compiler gate.
- Evidence summary: `make validate`, `make artifact-check`,
  `make release-check`, lint evidence in `build/evidence/summary.json`,
  simulation smoke evidence in `build/evidence/sim_summary.json`, and protocol
  monitor skeleton evidence in `build/evidence/protocol_summary.json`.
- Known evidence exceptions:
  `examples/ready_valid_register_slice.rvl` for Icarus clocked SVA lint, and
  `examples/fsm_3state.rvl` for Verilator case-default lint.
- Artifact bundle inputs: `examples/status.json`, `PROJECT_MANIFEST.json`,
  `tests/golden/`, `VALIDATION.md`, `RELEASE.md`, `CHANGELOG.md`, and evidence
  summaries under `build/evidence/`.
