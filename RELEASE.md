# Release Gates

This file defines release gates and the current artifact record. The v0.4
record below is checked by `scripts/check_release_consistency.py`; numeric gate
counts must match `examples/status.json`.

## v0.4 Artifact Record

<!-- release-record:v0.4 -->
```json
{
  "version": "v0.4",
  "status": "artifact-baseline",
  "source": "examples/status.json",
  "commit_hash": "b706f92",
  "git_tag": "v0.4-artifact-baseline",
  "gate_count": {
    "phase0_mvp_gate": 1,
    "limited_current_gate": 41,
    "advanced_design_target": 0,
    "current_total": 42,
    "all_examples": 42
  },
  "known_exceptions": [],
  "evidence_summary": {
    "validate": "make validate",
    "artifact_check": "make artifact-check",
    "expression_support_matrix": "make expression-support-matrix checks docs/expression_support_matrix_zh.md and recursive typed expression metadata for all current gates.",
    "parser_v1_current_gates": "make parser-v1-current-gates checks that parse-tree-json accepts every current gate and emits Parser v1 block-tree schema.",
    "release_check": "make release-check",
    "lint": "build/evidence/summary.json records current-gate Icarus and Verilator results; the current Docker baseline is 42/42 for both tools.",
    "sim_smoke": "build/evidence/sim_summary.json records simulation smoke output when make sim-smoke is run.",
    "behavior_evidence": "build/evidence/behavior_evidence_summary.json aggregates lint/sim, protocol monitor pass cases, expected-failing mutants, FIFO depth, and bounded formal-smoke evidence for current limited gates.",
    "protocol_evidence": "build/evidence/protocol_summary.json records ready/valid monitor skeleton coverage when make protocol-evidence is run.",
    "formal_smoke": "build/evidence/formal_summary.json records bounded FIFO, arbiter, ready/valid, and FSM formal-smoke summaries when make formal-smoke is run.",
    "synthesis_qor": "build/evidence/synthesis_qor_summary.json records representative synthesis/QoR smoke status, with skipped_no_yosys when Yosys is unavailable.",
    "trace_repair_ablation": "build/evidence/trace_repair_ablation_summary.jsonl and build/evidence/trace_repair_ablation_summary.json aggregate available trace-localization and live-repair pilot rows while explicitly marking incomplete paired repair ablation acceptance.",
    "claim_check": "scripts/check_claim_boundaries.py keeps paper, README, manifest, and evaluation claims aligned with current artifact evidence.",
    "paper_tables": "build/paper/tables/ records generated paper-facing Markdown tables, including benchmark artifact, ablation, baseline, trace-localization, and human-review plan tables, when make paper-tables is run.",
    "artifact_bundle": "build/release_artifacts/MANIFEST.json records copied release artifact inputs, benchmark registry-smoke and no-model check artifacts, tool versions, the current git commit, available git tags, and the pinned Docker base digest when make artifact or make docker-artifact is run.",
    "docker_release_evidence": "build/evidence/docker_release_evidence_summary.json records pass/fail/skip status plus stdout/stderr log paths for make docker-release-check and make docker-artifact when make docker-release-evidence is run."
  },
  "artifact_bundle": [
    ".github/ISSUE_TEMPLATE/",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "CITATION.cff",
    "CONTRIBUTING.md",
    "LICENSE",
    "SECURITY.md",
    "benchmarks/ablations.json",
    "benchmarks/baselines.json",
    "benchmarks/benchmark_v1.csv",
    "benchmarks/human_review_study.json",
    "benchmarks/suites.json",
    "benchmarks/trace_localization.json",
    "examples/status.json",
    "PROJECT_MANIFEST.json",
    "SCHEMA_REGISTRY.json",
    "tests/golden/",
    "VALIDATION.md",
    "RELEASE.md",
    "CHANGELOG.md",
    "build/evidence/iverilog.jsonl",
    "build/evidence/verilator.jsonl",
    "build/evidence/sim_smoke.jsonl",
    "build/evidence/live_repair.jsonl",
    "build/evidence/summary.json",
    "build/evidence/sim_summary.json",
    "build/evidence/behavior_evidence_summary.json",
    "build/evidence/parser_v1_current_gates.json",
    "build/evidence/protocol_summary.json",
    "build/evidence/protocol/",
    "build/evidence/formal_summary.json",
    "build/evidence/synthesis_qor_summary.json",
    "build/evidence/trace_localization_summary.json",
    "build/evidence/trace_repair_ablation_summary.jsonl",
    "build/evidence/trace_repair_ablation_summary.json",
    "build/evidence/human_review_summary.json",
    "build/evidence/live_repair_summary.json",
    "build/evidence/benchmark_experiment_plan.json",
    "build/paper/tables/",
    "build/paper/figures/",
    "build/benchmarks/",
    "build/circt_smoke/",
    "build/release_artifacts/MANIFEST.json"
  ]
}
```

## v0.5 Typed-Hardening Candidate Record

<!-- release-record:v0.5 -->
```json
{
  "version": "v0.5",
  "status": "typed-hardening-candidate",
  "source": "examples/status.json",
  "commit_hash": "deec36a",
  "git_tag": "v0.5-typed-hardening-candidate",
  "gate_count": {
    "phase0_mvp_gate": 1,
    "limited_current_gate": 41,
    "advanced_design_target": 0,
    "current_total": 42,
    "all_examples": 42
  },
  "known_exceptions": [],
  "evidence_summary": {
    "validate": "make validate",
    "artifact_check": "make artifact-check",
    "parser_v1_current_gates": "make parser-v1-current-gates checks Parser v1 block-tree coverage and legacy AST module-name parity for every current gate.",
    "expression_support_matrix": "make expression-support-matrix checks docs/expression_support_matrix_zh.md plus recursive typed expression metadata coverage for all current gates.",
    "typed_ast": "cargo test -p ravel-cli --test cli typed_ast_json_current_seed_examples_match_goldens and tests.python.test_example_status keep typed-ast-json current-gate coverage stable.",
    "release_check": "make release-check",
    "artifact_bundle": "build/release_artifacts/MANIFEST.json records copied release artifact inputs, benchmark registry-smoke and no-model check artifacts, tool versions, the current git commit, available git tags, and the pinned Docker base digest when make artifact or make docker-artifact is run."
  }
}
```


## v0.5 Release Gate

v0.5 is the parser and typed-artifact hardening release. Before a v0.5 release
record can be marked released, it must include:

- Parser v1 design freeze in `docs/parser_v1_design_zh.md`.
- Grammar-to-parser test mapping for every supported construct.
- AST schema migration policy for golden JSON updates.
- `typed-ast-json` coverage for every current gate.
- Expression support matrix generated or checked by automation.
- A release record with a concrete commit hash for the tagged artifact.

## v1.0 Release Gate

v1.0 is the paper artifact release. Before a v1.0 release record can be marked
released, it must include:

- Protocol evidence via `make protocol-evidence`.
- Formal or documented bounded-proof evidence for protocol/FIFO/pipeline/FSM
  gates that require it.
- Synthesis or QoR evidence for QoR-facing claims.
- `make synthesis-qor-smoke` output distinguishing real synthesis data from
  skipped/no-tool structural proxy metrics.
- `make claim-check` output showing paper and artifact claims stay within
  evidence-backed boundaries.
- Paper table, figure, and benchmark artifact generation commands, including
  `make paper-tables` and `make benchmark-artifacts`.
- Docker artifact reproduction via `make docker-release-check` and
  `make docker-artifact`.
- Docker release stdout/stderr archived by `make docker-release-evidence`.
- A pinned Docker base image digest recorded by the artifact manifest.
- Open-source metadata (`CONTRIBUTING.md`, `SECURITY.md`, `CITATION.cff`, and
  GitHub issue templates) copied into the artifact bundle.
- A release record with a concrete commit hash for the tagged artifact.
