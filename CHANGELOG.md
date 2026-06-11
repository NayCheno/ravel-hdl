# Changelog

All notable release-facing changes are tracked here. Release gate counts are
derived from `examples/status.json`; do not edit counts by hand without running
`uv run python scripts/check_release_consistency.py`.

## Unreleased
- Updated `CITATION.cff` to the `v0.5-typed-hardening-candidate` software
  release tag so the citation metadata matches the current tagged release
  anchor.

- Added a machine-checkable release consistency gate for release records,
  artifact bundle contents, and Makefile wiring.
- Added one-command paper table, figure-source, and release artifact bundle
  generation targets with a machine-readable release manifest.
- Added open-source metadata for contribution, security disclosure, citation,
  and GitHub issue reporting, and included it in the release artifact bundle.
- Pinned the Docker Ubuntu 24.04 base image by digest and record that digest in
  generated release artifact manifests.
- Added `make synthesis-qor-smoke` and release artifact wiring for
  synthesis/QoR smoke evidence without claiming QoR results when Yosys is not
  available.
- Added claim-boundary checks for README, manifest, paper drafts, and
  evaluation docs so non-claims remain evidence-aligned.
- Added a paper-facing ablation registry, runner metadata flags, and generated
  ablation plan table support.
- Added a strong-baseline registry with open prompt sources and generated
  baseline plan table support.
- Added a trace-localization registry with injected-error ground truth and
  generated trace-localization plan table support.
- Added a human-review study protocol registry with SV, RavelHDL, and
  structured-IR arms plus generated study-plan table support.
- Added benchmark failure-taxonomy summaries for paper-facing failure
  breakdowns.
- Added a README artifact evaluation guide for Docker release reproduction,
  generated manifests, paper outputs, and current experiment limitations.
- Tightened paper draft claim boundaries around benchmark registries,
  human-review protocol status, trace-localization plans, and incomplete live
  experiment results.
- Added deterministic benchmark registry-smoke artifacts to the release bundle
  path via `make benchmark-artifacts`.
- Wired benchmark check-mode `--sim icarus` to record Icarus simulation smoke
  status in v2 JSONL rows when a checked-in testbench is available.
- Added benchmark analysis counts for v2 `sim_status` values.
- Extended benchmark artifact generation to archive no-model check-mode v2 JSONL
  and summaries alongside registry-smoke rows.
- Added paper table generation for benchmark artifact summaries and ordered
  `make artifact` so benchmark artifacts are generated before paper tables.
- Added v2 stage metadata to deterministic repair replay and live repair
  result JSON outputs.
- Added `ravel parse-tree-json` for Parser v1 block-tree review artifacts.
- Added the first chumsky-backed Parser v1 module-header rollout hook and
  current-gate differential coverage.
- Added a chumsky-backed Parser v1 expression token hook with legacy AST parity
  coverage across representative expressions and accepted current-gate
  expression sources.
- Moved the current assignment compatibility matrix into typed IR with checker
  reuse and documented the matrix in the expression width policy.
- Added typed-IR assignment compatibility labels to `typed-ast-json`
  assignment and drive summaries.
- Added simple integer constant folding facts to typed expression summaries.
- Extended module-scope parameter constant evaluation to `*`, `/`, and `%`.
- Extended module-scope parameter constant evaluation to `0b` / `0x` and
  sized based integer literals.
- Extended width helper target widths to accept positive based and sized
  integer literals.
- Extended typed expression constant review facts to safe shift, bitwise,
  comparison, boolean, and ternary folds.
- Extended integer literal fit diagnostics to signed assignment, comparison,
  and ternary contexts.
- Added checked-in SystemVerilog golden coverage for extended arithmetic,
  shift, and bitwise expression lowering.
- Added a dedicated `RVL0606` diagnostic for unsupported RHS calls and
  arbitrary casts.

## v0.4 Artifact Baseline - 2026-06-05

- Commit hash: `b706f92`.
- Gate count: 42 current gates from `examples/status.json`:
  1 `phase0_mvp_gate` and 41 `limited_current_gate`.
- Advanced design targets: 0 top-level examples remain outside the current compiler gate.
- Evidence summary: `make validate`, `make artifact-check`,
  `make release-check`, lint evidence in `build/evidence/summary.json`,
  simulation smoke evidence in `build/evidence/sim_summary.json`,
  category-level behavior evidence in
  `build/evidence/behavior_evidence_summary.json`, protocol monitor skeleton
  evidence in `build/evidence/protocol_summary.json`, plus bounded formal-smoke
  evidence in `build/evidence/formal_summary.json`.
- Known evidence exceptions:
  `examples/ready_valid_register_slice.rvl` for Icarus clocked SVA lint, and
  `examples/fsm_3state.rvl` for Verilator case-default lint.
- Artifact bundle inputs: `examples/status.json`, `PROJECT_MANIFEST.json`,
  `CONTRIBUTING.md`, `SECURITY.md`, `CITATION.cff`, `LICENSE`, GitHub issue
  templates, `tests/golden/`, `VALIDATION.md`, `RELEASE.md`, `CHANGELOG.md`,
  and evidence summaries under `build/evidence/`; generated paper tables/figures and
  `build/release_artifacts/MANIFEST.json` are produced by `make artifact`.
