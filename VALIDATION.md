# Validation Status

Generated package date: 2026-06-03.

Last Docker validation: 2026-06-04, recorded by the validation-status commit.

Last host validation: 2026-06-04, recorded by the validation-status commit.

The record intentionally avoids naming the commit hash that updates this file:
a commit cannot know its final hash before it is created. Use the git history of
this file to identify the validation-status commit.

Environment:

- Host: Windows with Docker Desktop.
- Container: `ravel-hdl-dev:ubuntu24.04`.
- Docker base image: `ubuntu:24.04`.
- Rust in container: stable toolchain with cargo, rustfmt, and clippy.
- Python in container: Python 3 with uv.

Host commands validated:

```powershell
docker build -t ravel-hdl-dev:ubuntu24.04 .
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04 make validate
```

Host Make target validated:

```bash
make docker-validate
```

Container commands executed by `make validate`:

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- ast-json examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl
cargo run -p ravel-cli -- check examples/saturating_add.rvl
cargo run -p ravel-cli -- emit-sv examples/saturating_add.rvl
cargo run -p ravel-cli -- check examples/ready_valid_pass.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_pass.rvl
cargo run -p ravel-cli -- check examples/ready_valid_fire.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_fire.rvl
cargo run -p ravel-cli -- check examples/ready_valid_when.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_when.rvl
cargo run -p ravel-cli -- check examples/ready_valid_register_slice.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_register_slice.rvl
cargo run -p ravel-cli -- check examples/ready_valid_two_slot_buffer.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_two_slot_buffer.rvl
cargo run -p ravel-cli -- check examples/seq_when_else.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_when_else.rvl
cargo run -p ravel-cli -- check examples/seq_when_else_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_when_else_memory.rvl
cargo run -p ravel-cli -- check examples/seq_else_if.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_else_if.rvl
cargo run -p ravel-cli -- check examples/nested_seq_when.rvl
cargo run -p ravel-cli -- emit-sv examples/nested_seq_when.rvl
cargo run -p ravel-cli -- check examples/deep_nested_seq_when.rvl
cargo run -p ravel-cli -- emit-sv examples/deep_nested_seq_when.rvl
cargo run -p ravel-cli -- check examples/nested_sync_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/nested_sync_memory.rvl
cargo run -p ravel-cli -- check examples/fsm_minimal.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_minimal.rvl
cargo run -p ravel-cli -- check examples/fsm_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_memory.rvl
cargo run -p ravel-cli -- check examples/fsm_memory_guarded.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_memory_guarded.rvl
cargo run -p ravel-cli -- check examples/guarded_sync_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/guarded_sync_memory.rvl
cargo run -p ravel-cli -- check examples/single_port_mem.rvl
cargo run -p ravel-cli -- emit-sv examples/single_port_mem.rvl
cargo run -p ravel-cli -- check examples/dual_port_mem.rvl
cargo run -p ravel-cli -- emit-sv examples/dual_port_mem.rvl
cargo run -p ravel-cli -- check examples/edge_detect.rvl
cargo run -p ravel-cli -- emit-sv examples/edge_detect.rvl
cargo run -p ravel-cli -- check examples/pulse_stretch.rvl
cargo run -p ravel-cli -- emit-sv examples/pulse_stretch.rvl
cargo run -p ravel-cli -- check examples/simple_adder.rvl
cargo run -p ravel-cli -- emit-sv examples/simple_adder.rvl
cargo run -p ravel-cli -- check examples/single_port_read.rvl
cargo run -p ravel-cli -- emit-sv examples/single_port_read.rvl
cargo run -p ravel-cli -- check examples/fsm_3state.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_3state.rvl
cargo run -p ravel-cli -- check examples/fsm_traffic.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_traffic.rvl
cargo run -p ravel-cli -- check examples/fsm_arbiter.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter.rvl
cargo run -p ravel-cli -- check examples/fsm_arbiter_match_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter_match_seed.rvl
cargo run -p ravel-cli -- check examples/read_method_sugar.rvl
cargo run -p ravel-cli -- emit-sv examples/read_method_sugar.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_2.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_2.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_8.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_8.rvl
cargo run -p ravel-cli -- check examples/fsm_round_robin_arbiter_2.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_round_robin_arbiter_2.rvl
cargo run -p ravel-cli -- check examples/memory_accumulator.rvl
cargo run -p ravel-cli -- emit-sv examples/memory_accumulator.rvl
cargo run -p ravel-cli -- check examples/memory_accumulator_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/memory_accumulator_seed.rvl
cargo run -p ravel-cli -- check examples/ready_valid_fifo4_register_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_fifo4_register_seed.rvl
cargo run -p ravel-cli -- check examples/sync_fifo.rvl
cargo run -p ravel-cli -- emit-sv examples/sync_fifo.rvl
cargo run -p ravel-cli -- check examples/param_fifo_depth.rvl
cargo run -p ravel-cli -- emit-sv examples/param_fifo_depth.rvl
cargo run -p ravel-cli -- check examples/ready_valid_pipeline.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_pipeline.rvl
cargo run -p ravel-cli -- check examples/two_module_counter_top.rvl
cargo run -p ravel-cli -- emit-sv examples/two_module_counter_top.rvl
cargo run -p ravel-cli -- check examples/rv_pipeline_two_stage_by_instance.rvl
cargo run -p ravel-cli -- emit-sv examples/rv_pipeline_two_stage_by_instance.rvl
cargo run -p ravel-cli -- check examples/fifo_wrapper.rvl
cargo run -p ravel-cli -- emit-sv examples/fifo_wrapper.rvl
cargo run -p ravel-cli -- check examples/param_instance_override.rvl
cargo run -p ravel-cli -- emit-sv examples/param_instance_override.rvl
uv lock --check
uv run python -m unittest discover -s tests/python
uv run python scripts/run_benchmarks.py --help
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode todo --limit 1
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

Live benchmark coverage audit is generated separately:

```bash
make live-benchmark-coverage-summary
```

`make live-benchmark-coverage-summary` writes
`build/evidence/live_benchmark_coverage_summary.jsonl` and
`build/evidence/live_benchmark_coverage_summary.json` with schema
`ravel.live_benchmark_coverage.*.v1`. It scans completed paired live campaign
summaries in `build/benchmarks/` and reports which `benchmark_v1` Ravel-target
tasks/categories have actual paired Ravel/direct-SV rows. This is a coverage
audit only; it does not claim statistical significance, pass@5 sufficiency,
or full benchmark completion unless every Ravel-target task is covered.

Latest result: passed in Docker Ubuntu 24.04.

Observed latest run:

- `make docker-validate`: passed.
- `make docker-evidence`: evidence collected. 42 gates linted:
  - Icarus Verilog: 42/42 pass with `-gsupported-assertions`.
  - Verilator: 42/42 pass.
  - `param_instance_override.rvl` passes both Icarus and Verilator.
- Latest Docker rerun covered the status-derived golden coverage baseline.
- `docker build -t ravel-hdl-dev:ubuntu24.04 .`: passed.
- `docker run --rm --mount type=bind,source="<repo>",target=//workspace -w //workspace ravel-hdl-dev:ubuntu24.04 make validate`: passed.
- `uv run python -m unittest discover -s tests/python`: Python unittest discovery passed inside the container.

Observed latest host run:

- `make validate`: passed on the Windows host after status-derived golden coverage updates.
- `uv run python -m unittest discover -s tests/python`: Python unittest discovery passed on the host.

Optional evidence gate (not required for `make validate`):

```bash
# Collect external SV tool evidence for all current gates
make evidence

# Generate Docker-based evidence (iverilog + verilator lint)
make docker-evidence

# Evidence output: build/evidence/summary.json
```

`build/evidence/summary.json` uses schema `ravel.evidence.summary.v2` and
summarizes lint plus any existing sim-smoke JSONL. `make sim-smoke` also writes
`build/evidence/sim_summary.json`. The sim-smoke harness runs hand-written
testbenches from `tests/sim/`; `tests/sim/fsm_arbiter_tb.sv` covers bounded
priority and handoff behavior for the C3 2-request arbiter, while
`tests/sim/fsm_round_robin_arbiter_2_tb.sv` covers the bounded N=2 round-robin
fairness path by checking that two contested requests rotate from req1 to req0
after the last-grant state updates.

Protocol evidence is generated separately:

```bash
make protocol-evidence
```

`make protocol-evidence` writes `build/evidence/protocol_summary.json` with
schema `ravel.protocol_evidence.v1`, plus generated skeleton artifacts under
`build/evidence/protocol/`: `ready_valid_hold_monitor.sv`,
`ready_valid_monitor_bindings.sv`, `fifo_property_skeleton.sv`,
`pipeline_latency_monitor.sv`, `arbiter_fairness_monitor.sv`, and
`memory_latency_monitor.sv`. The binding
file contains per-stream `bind` skeletons for ready/valid current gates with an
explicit clock/reset and records clockless combinational gates as
`missing_clock_or_reset` in the JSON summary. The summary also records
ready/valid checker fixtures for `RVL0701`-`RVL0708` and verifies that their
checked-in JSON goldens are check-error payloads. When Icarus Verilog is
available, the summary includes `monitor_case_results` for passing ready/valid,
FIFO, pipeline latency, arbiter fairness, and memory latency monitor fixtures and
`mutant_results` showing whether the generated monitor/property skeletons
detect the six expected-failing ready/valid, FIFO, pipeline-latency,
arbiter-fairness, and memory-latency mutant fixtures; otherwise those rows are
marked `skipped_no_simulator`. The summary also exposes aggregate
`metrics.mutant_detection_rate` and `metrics.monitor_case_pass_rate` fields for
benchmark and paper-table scripts. This is reusable monitor and checker-fixture
evidence, not bounded formal proof.

FIFO depth variant evidence is generated separately:

```bash
make fifo-depth-evidence
```

`make fifo-depth-evidence` writes
`build/evidence/fifo_depth_summary.json` with schema
`ravel.fifo_depth_evidence.v1`. The script generates
`fifo_depth_2.rvl`, `fifo_depth_4.rvl`, and `fifo_depth_16.rvl` under
`build/evidence/fifo_depth/` from one compile-time parameterized FIFO template,
emits SystemVerilog for each variant, and runs the shared
`tests/sim/fifo_randomized_tb.sv` randomized push/pop/order testbench through
Icarus Verilog. This is depth-variant simulation evidence for the current
limited FIFO slice; it is not language-level module parameter override support
or a full FIFO formal proof.

FIFO bounded state-space evidence is generated separately:

```bash
make fifo-formal-smoke
```

`make fifo-formal-smoke` writes
`build/evidence/fifo_bounded_formal.json` with schema
`ravel.fifo_bounded_formal.v1`. It exhaustively explores bounded push/pop
request sequences over Python reference transition models for depths 2, 4, and
16, covering count bounds, no overflow, no underflow, FIFO ordering, and
simultaneous push/pop count stability. This is a lightweight bounded
formal-smoke check for the generated depth evidence variants, not a
Yosys/SymbiYosys proof flow or a full FIFO language gate.

Fixed arbiter bounded state-space evidence is generated separately:

```bash
make arbiter-formal-smoke
```

`make arbiter-formal-smoke` writes
`build/evidence/arbiter_bounded_formal.json` with schema
`ravel.arbiter_bounded_formal.v1`. It exhaustively checks all input sequences up
to the configured bound over Python transition models for
`examples/fsm_arbiter.rvl` and `examples/fsm_round_robin_arbiter_2.rvl`,
covering mutual exclusion, req0 priority/handoff, and N=2 round-robin rotation.
This is bounded state-space smoke evidence for fixed seed FSMs, not a
Yosys/SymbiYosys proof flow.

Ready/valid hold and simple FSM reachability bounded state-space evidence is
generated separately:

```bash
make protocol-fsm-formal-smoke
```

`make protocol-fsm-formal-smoke` writes
`build/evidence/protocol_fsm_bounded_formal.json` with schema
`ravel.protocol_fsm_bounded_formal.v1`. It exhaustively checks bounded input
sequences over Python transition models for
`examples/ready_valid_register_slice.rvl` and `examples/fsm_3state.rvl`,
covering valid/data hold under backpressure, full-stall ready behavior, no
spurious empty consume, accepted output data consistency, replacement
push/pop, declared-state reachability, and fixed transition progress. This is
bounded state-space smoke evidence, not a Yosys/SymbiYosys proof flow.

Unified bounded formal-smoke evidence is generated separately:

```bash
make formal-smoke
make docker-formal-smoke
```

`make formal-smoke` runs the FIFO, fixed-arbiter, ready/valid hold, and simple
FSM reachability bounded state-space checks and writes
`build/evidence/formal_summary.json` with schema
`ravel.formal_smoke.summary.v1`. The summary records the aggregated gate count,
property count, per-gate source summaries, and `all_ok`. This is the current
paper/artifact formal-smoke entrypoint; it is a Python bounded-state-space
equivalent, not an external Yosys/SymbiYosys proof flow.

External formal-readiness evidence is generated separately:

```bash
make formal-yosys-smoke
make formal-yosys-sat-smoke
make formal-yosys-mutant-smoke
make docker-formal-yosys-smoke
make docker-formal-yosys-sat-smoke
make docker-formal-yosys-mutant-smoke
```

`make formal-yosys-smoke` writes
`build/evidence/formal_yosys_summary.json` with schema
`ravel.formal_yosys_smoke.v1`. It emits assertion-bearing current gates and
records Yosys/SymbiYosys availability, Yosys formal-read status when available,
generated SBY file paths when applicable, and explicit proof skip status. If
Yosys or SymbiYosys is unavailable, or if `--run-sby` is not requested, the
summary uses a `*_no_formal_claim` `claim_status`. This is a release artifact
readiness gate, not a completed formal-proof result.

`make formal-yosys-mutant-smoke` writes
`build/evidence/formal_yosys_mutants.jsonl` and
`build/evidence/formal_yosys_mutants_summary.json` with schema
`ravel.formal_yosys_mutant.*.v1`. It runs three negative-control formal
fixtures for ready/valid data hold, FIFO underflow, and arbiter mutual
exclusion. With Yosys available, acceptance requires all expected proof
failures to be detected by bounded SAT; without Yosys, the summary records
`skipped_no_yosys_no_mutant_claim`. This is a mutant-fail smoke gate for the
external proof harness, not a completed proof of Ravel-generated designs.

Synthesis/QoR smoke evidence is generated separately:

```bash
make synthesis-qor-smoke
make docker-synthesis-qor-smoke
make docker-build-yosys
```

`make synthesis-qor-smoke` writes
`build/evidence/synthesis_qor_summary.json` with schema
`ravel.synthesis_qor_smoke.v1`. It emits representative current-gate
SystemVerilog and records deterministic structural proxy metrics for
pipelined arithmetic, FIFO depth, arbiter scaling, and memory tradeoff tasks.
If Yosys is available on PATH, the script also runs a small synthesis smoke
pass; otherwise it records `skipped_no_yosys` and `qor_claim_status:
not_claimed_without_synthesis`. The default Docker image intentionally follows
the skip path; `make docker-build-yosys` builds an opt-in image with the Ubuntu
`yosys` package for artifact environments that want synthesis-backed smoke
evidence. This keeps QoR claims tied to actual synthesis data.

Claim-boundary checks are generated separately:

```bash
make claim-check
```

`make claim-check` runs `scripts/check_claim_boundaries.py` and verifies that
README, manifest, paper drafts, and canonical evaluation docs keep current
claims tied to artifact evidence. It rejects phrases that would equate
formal-smoke with formal proof or structural QoR smoke with synthesis-backed
QoR improvement.

Current-slice semantic-closure evidence is generated separately:

```bash
make semantic-closure-summary
```

`make semantic-closure-summary` writes
`build/evidence/semantic_closure_summary.jsonl` and
`build/evidence/semantic_closure_summary.json` with schema
`ravel.semantic_closure.*.v1`. It runs the current-gate artifact/golden check,
parser-v1 block-tree parity check, and expression-support matrix check, then
records one command row per check plus top-level acceptance flags. This is a
P7 current-slice closure gate for examples marked `phase0_mvp_gate` or
`limited_current_gate`; it is not a full-language semantic completeness claim.

CCF-A readiness evidence is generated separately:

```bash
make ccf-a-readiness-report
```

`make ccf-a-readiness-report` writes
`build/evidence/ccfa_readiness_report.jsonl` and
`build/evidence/ccfa_readiness_report.json` with schema
`ravel.ccfa_readiness_report.v1`. The report maps the P0-P8 paper-readiness
workstreams to concrete artifact paths, validation commands, conservative
acceptance status, and remaining critical gaps. The Makefile entry runs
`make claim-check` through the report script so P0 records a real command
result. It is otherwise a ledger over generated evidence; it does not call a
live LLM provider or run Docker by default.

Paper and release artifact outputs are generated separately:

```bash
make paper-tables
make paper-figures
make artifact
make docker-artifact
make docker-release-evidence
```

`make paper-tables` writes `build/paper/tables/` with schema
`ravel.paper_tables.v1`; `make paper-figures` writes `build/paper/figures/`
with schema `ravel.paper_figures.v1`. `make artifact` runs the release gate,
paper output generators, and `scripts/build_release_artifact.py`, then writes
`build/release_artifacts/MANIFEST.json` with schema
`ravel.release_artifact_manifest.v1`, copied artifact inputs, open-source
metadata, commit hash, tool versions, and the pinned Docker base digest from
`Dockerfile`. `make docker-artifact` runs the same flow inside the Docker
image. `make docker-release-evidence` runs the Docker release gate and Docker
artifact gate as a host-side evidence capture, preserving stdout/stderr logs as
`build/evidence/docker_release_check.*.log` and
`build/evidence/docker_artifact.*.log` plus
`build/evidence/docker_release_evidence_summary.json`. It is intentionally not
part of `make release-check`, because hosts without a running Docker daemon must
remain able to validate the non-container release profile.

Latest evidence run (2026-06-06): current v2 baseline, 42 gates, Icarus 42/42, Verilator 42/42.
Evidence is collected but not a CI gate; it is an optional protocol
artifact for papers and reviews.
- `make validate`: passed on the Windows host after status-derived golden coverage updates.
- `uv run python -m unittest discover -s tests/python`: Python unittest discovery passed on the host.

Known validation gaps:

- Rust tests are seed-scale only; parser/checker/emitter coverage is focused on Phase 0 behavior and is not exhaustive.
- CLI integration tests cover the Phase 0 happy path, JSON diagnostics, AST JSON, and SV emission, but not every failure mode yet.
- Verilator and Icarus are installed in the default Docker image for optional SV lint (`make docker-sv-lint`). They are optional debugging gates, not required for `make validate`. Yosys is available only in the opt-in `make docker-build-yosys` image; CIRCT and MLIR tools are not installed and are not required gates.
- Icarus lint uses `-gsupported-assertions` so current clocked SVA `assert property` output is parsed by the Docker lint evidence profile.
- Icarus-backed simulation flows may still use `-gno-assertions` where a testbench needs executable simulation rather than SVA syntax lint.
- `ready_valid_register_slice.rvl` includes protocol invariants emitted as clocked SVA `assert property` assertions. This is protocol verification smoke, not formal proof coverage.

Optional SV lint validation:

```bash
# Emit all current gate examples to build/sv_lint/ (no external tools needed)
make sv-lint

# Run iverilog syntax check on emitted SV (requires iverilog on PATH)
make sv-lint SV_LINT_ARGS="--lint iverilog"

# Run verilator --lint-only (requires verilator on PATH)
make sv-lint SV_LINT_ARGS="--lint verilator"

# Write results as JSONL
make sv-lint SV_LINT_ARGS="--lint iverilog --jsonl build/sv_lint.jsonl"

# Docker-based optional lint
make docker-sv-lint SV_LINT_ARGS="--lint iverilog"
```

`make validate` does not require external SV tools; `make sv-lint` is an optional gate.

Current compiler skeleton supports the small MVP subset in
`examples/counter.rvl` and a limited expression/SV gate in
`examples/saturating_add.rvl`, plus a minimal ready/valid passthrough gate in
`examples/ready_valid_pass.rvl`, a ready/valid `.fire` RHS helper gate in
`examples/ready_valid_fire.rvl`, a limited seq `when` guard gate in
`examples/ready_valid_when.rvl`, a single-entry ready/valid register-slice gate in
`examples/ready_valid_register_slice.rvl`, a two-slot ready/valid registered-buffer
gate in `examples/ready_valid_two_slot_buffer.rvl`, a depth-4 explicit-register FIFO-like
buffer gate in `examples/ready_valid_fifo4_register_seed.rvl`, a limited seq `when/else` guard gate in
`examples/seq_when_else.rvl`, a one-level `when/else` sync-memory gate in
`examples/seq_when_else_memory.rvl`, a sequential `else if` parser-sugar gate in
`examples/seq_else_if.rvl`, a one-level nested seq `when` gate in
`examples/nested_seq_when.rvl`, a recursive nested seq `when` gate in
`examples/deep_nested_seq_when.rvl`, a nested sync-memory guard gate in
`examples/nested_sync_memory.rvl`, a minimal enum-state FSM gate in
`examples/fsm_minimal.rvl`, a match branch sync-memory gate in
`examples/fsm_memory.rvl`, a guarded match branch sync-memory gate in
`examples/fsm_memory_guarded.rvl`, plus single-port sync memory gates in
`examples/single_port_mem.rvl` and `examples/guarded_sync_memory.rvl`, a limited two-port sync memory gate in
`examples/dual_port_mem.rvl`, a 2-request match-seed arbiter gate in
`examples/fsm_arbiter_match_seed.rvl`, a 2-request priority arbiter gate in
`examples/fsm_priority_arbiter_2.rvl`, a 2-request round-robin arbiter gate in
`examples/fsm_round_robin_arbiter_2.rvl`, a latency-aware memory accumulator FSM gate in
`examples/memory_accumulator.rvl`, a 3-cycle FSM memory accumulator seed gate in
`examples/memory_accumulator_seed.rvl`, a single-stage ready/valid pipeline gate in
`examples/ready_valid_pipeline.rvl`, a fixed-depth memory-backed sync FIFO gate in
`examples/sync_fifo.rvl`, and a compile-time parameterized FIFO-depth gate in
`examples/param_fifo_depth.rvl`. Full/arbitrary-depth FIFO, multi-stage pipeline,
expression-level memory-read accumulator scheduling, and generic arbiter-scale FSM examples
remain language-design targets.
