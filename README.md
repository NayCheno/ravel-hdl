# RavelHDL

RavelHDL is a human-reviewable hardware intent language for LLM-assisted RTL generation, designed to make protocol behavior, microarchitectural choices, verification properties, QoR constraints, and source traceability explicit before deterministic lowering to synthesizable RTL.

The project is organized around the following names:

```text
Project:   RavelHDL
Compiler:  ravelc
CLI:       ravel
Extension: .rvl
Repo:      ravel-hdl
```

This seed project is a revised version of the original hardware-intent-language plan. The main change is architectural:

```text
Rust = trusted compiler core
Python = LLM/evaluation harness
CIRCT/MLIR = staged backend target, not a day-one blocker
```

## Why RavelHDL?

Direct LLM-to-SystemVerilog generation benefits from pretraining data and mature tools, but it leaves protocol behavior, pipeline timing, memory latency, verification collateral, QoR intent, and source traceability implicit in low-level RTL. RavelHDL does not assume that LLMs have seen the language during pretraining. Instead, it is designed for cold-start generation using a compact grammar, a canonical generation profile, compiler diagnostics, and repair feedback.

RavelHDL shifts human review from low-level RTL expansion to intent-level artifacts: interfaces, state, protocol contracts, pipeline stages, memory timing, QoR hints, and properties.

## Non-goals

- RavelHDL is not a drop-in replacement for SystemVerilog.
- RavelHDL does not claim that a new language automatically improves LLM generation.
- RavelHDL does not promise better QoR without explicit constraints, candidate generation, and synthesis feedback.
- RavelHDL does not remove human review from hardware design.

## Design thesis

LLM-generated hardware should be reviewed at the intent level, checked by a compiler, lowered deterministically, and evaluated by simulation, formal checks, and synthesis feedback.

```text
Natural language spec
  -> LLM-generated RavelHDL
  -> parser/checker/protocol checker/property checker
  -> SystemVerilog + SVA + trace map
  -> simulation/formal/synthesis
  -> diagnostics + QoR feedback
  -> LLM repair or human review
```

The goal is not to create another cosmetic HDL. The goal is to design a hardware intent layer with:

- human-readable surface syntax;
- cold-start LLM generation through a low-entropy canonical subset;
- compiler-grade static checks;
- repairable diagnostics;
- SystemVerilog emission first;
- SVA immediate / clocked property lowering for parseable assertion properties, including `assert never expr` as a negated boolean property; unsupported assertion properties are checker errors;
- trace-map construction (`trace-json` for intent-level trace, `sv-trace-json` for SV line-range sidecar with `sv_line_start`/`sv_line_end`/`sv_text_hash` per intent);
- MLIR/CIRCT lowering later;
- evaluation on correctness, repair iterations, readability, area, timing, and throughput.

## Quick start

```bash
# Requires a stable Rust toolchain.
cargo build
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv
cargo run -p ravel-cli -- ast-json examples/counter.rvl
cargo run -p ravel-cli -- parse-tree-json examples/counter.rvl
cargo run -p ravel-cli -- format examples/counter.rvl

# The package also builds both user-facing and compiler-oriented binaries.
cargo run -p ravel-cli --bin ravel -- check examples/counter.rvl
cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl
```

On Windows, the recommended baseline is Docker Desktop with the Ubuntu 24.04
development image:

```powershell
docker build -t ravel-hdl-dev:ubuntu24.04 .
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04 make validate
```

The Docker base image is pinned in `Dockerfile` as
`ubuntu:24.04@sha256:786a8b558f7be160c6c8c4a54f9a57274f3b4fb1491cf65146521ae77ff1dc54`.
Artifact reviewers can reproduce the core release profile with:

```bash
make docker-release-check
make docker-artifact
make docker-release-evidence
make paper-tables
```

`make synthesis-qor-smoke` records representative synthesis/QoR smoke evidence
under `build/evidence/synthesis_qor_summary.json`; without Yosys it records
`skipped_no_yosys` and does not support QoR improvement claims.
For synthesis-backed QoR smoke, build the optional Yosys Docker layer:

```bash
make docker-build-yosys
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04-yosys make synthesis-qor-smoke
```

## Artifact Evaluation

Artifact reviewers should use Docker as the primary reproduction environment:

```bash
make docker-release-check
make docker-artifact
make docker-release-evidence
```

`make docker-release-check` runs the release profile: compiler validation,
current-gate artifact checks, Parser v1 current-gate block-tree coverage,
expression support matrix coverage, protocol evidence, FIFO depth evidence,
bounded formal-smoke summaries, synthesis/QoR smoke, claim-boundary checks, SV
lint evidence, simulation smoke, and release consistency tests.

`make docker-artifact` reruns the release profile and then writes
`build/release_artifacts/MANIFEST.json`. The manifest records copied source
truth files, docs, prompts, golden artifacts, evidence summaries, paper outputs,
benchmark registry-smoke JSONL, tool versions, the current git commit, available
git tags, and the pinned Docker base digest.

`make docker-release-evidence` runs `make docker-release-check` and, if that
passes, `make docker-artifact`, then archives stdout/stderr logs plus
`build/evidence/docker_release_evidence_summary.json`. The summary distinguishes
passed, failed, timed-out, and skipped Docker commands; it does not support live
LLM, human participant, formal-proof, or QoR improvement claims.
Public artifact schema versions are tracked in `SCHEMA_REGISTRY.json`, covering
example status, grammar, diagnostics, and benchmark registry/result schemas.

Raw release evidence is bundled, not just summarized: the artifact contains
`build/evidence/iverilog.jsonl`, `build/evidence/verilator.jsonl`,
`build/evidence/sim_smoke.jsonl`, protocol monitor skeleton files under
`build/evidence/protocol/`, optional Docker release logs under
`build/evidence/docker_release_*.log` / `build/evidence/docker_artifact.*.log`,
and deterministic benchmark JSONL under `build/benchmarks/`.


Paper-facing derived assets are generated separately with:

```bash
make paper-tables
make paper-figures
make benchmark-artifacts
make ccf-a-readiness-report
```

Optional textual MLIR/CIRCT smoke artifacts can be generated with:

```bash
make circt-smoke
```

This is a secondary backend experiment and does not replace the SystemVerilog
release path.


The generated tables and figure sources live under `build/paper/`. They are
derived from checked registries and evidence summaries; they are not a
substitute for completed live LLM, human-participant, or QoR experiments unless
the corresponding raw results are present in the artifact.
`make ccf-a-readiness-report` writes `build/evidence/ccfa_readiness_report.json`
and `.jsonl`, mapping the P0-P8 CCF-A readiness workstreams to concrete
artifact paths, validation commands, and conservative acceptance status.
`make benchmark-artifacts` writes deterministic benchmark registry-smoke JSONL
plus no-model check-mode v2 JSONL and summaries under `build/benchmarks/`; it
does not run live model generation. `make paper-tables` summarizes
`build/benchmarks/benchmark_artifacts_summary.json` when it is present.

The included Rust compiler skeleton is intentionally small. It supports a narrow subset of RavelHDL for bootstrapping:

```ravel
module Counter {
  input clk: clock;
  input rst: reset;
  input en: bit;
  output value: u8;

  reg count: u8 reset 0;

  seq on rising(clk) reset rst {
    count := en ? count + 1 : count;
  }

  drive value = count;
}
```

`examples/ready_valid_pass.rvl` is a limited ready/valid passthrough gate, and
`examples/ready_valid_fire.rvl` covers the `.fire` RHS helper only.
`examples/saturating_add.rvl` covers the current limited expression and
SystemVerilog lowering slice, including arithmetic, shift, bitwise, comparison,
logical, ternary, and explicit width-helper expressions.
`examples/ready_valid_when.rvl` covers a one-level sequential `when` guard.
`examples/ready_valid_register_slice.rvl` covers a single-entry ready/valid
registered buffer using canonical single-assignment next-state logic; it is not
a FIFO or pipeline scheduling gate.
`examples/ready_valid_two_slot_buffer.rvl` covers a two-slot ready/valid
registered buffer using explicit registers and canonical next-state logic; it is
not a memory-backed or full FIFO gate.
`examples/ready_valid_fifo4_register_seed.rvl` covers a depth-4 explicit-register
FIFO-like buffer using comb push/pop logic, seq `when` guard for write-pointer
and read-pointer update, and ternary-based data-register selection; it is not a
memory-backed or full FIFO gate.
`examples/ready_valid_pipeline.rvl` covers a single-stage ready/valid pipeline using
explicit registers and seq block; it is not a `pipeline` sugar syntax gate.
`examples/sync_fifo.rvl` covers a depth-4 memory-backed sync FIFO using a
prior-param `BASE_DEPTH -> DEPTH` dependency, dual-port sync memory, explicit
read target register, and ternary-based flow control; it is not a full FIFO gate.
`examples/param_fifo_depth.rvl` covers the B4 compile-time parameterized FIFO
depth slice using `DATA_W`, `BASE_DEPTH -> DEPTH`, `log2ceil`-derived address
width, param vector widths, and dual-port sync memory; it is not runtime
FIFO depth selection or arbitrary-depth full FIFO support.
`examples/two_module_counter_top.rvl` covers a C1 same-file hierarchy gate with
one child counter instance, named port connections, and multi-module
SystemVerilog emission.
`examples/rv_pipeline_two_stage_by_instance.rvl` covers a two-stage
ready/valid-shaped plain-port composition using internal wires and two child
instances; it is not automatic pipeline scheduling or stage insertion.
`examples/fifo_wrapper.rvl` covers a C1 wrapper around the fixed-depth FIFO core
using ready/valid stream instance connections and flattened SystemVerilog port
binding; it does not use parameter override.
`examples/param_instance_override.rvl` covers a C1 same-file hierarchy gate with
a scalar child parameter override lowered to SystemVerilog `#(...)` binding; it
is not parameterized port-width recomputation, symbolic memory depth lowering,
or a complete parameter system gate.
Module-scope `param` declarations emit deterministic module-local SystemVerilog
`localparam` declarations unless a same-file child instance overrides that param,
in which case the child declaration is emitted as `parameter`; supported RHS
references use those param names, and memory array ranges still use evaluated
numeric depths.
The SystemVerilog backend deterministically sanitizes emitted identifiers that
would collide with SystemVerilog keywords or flattened ready/valid names.
`examples/seq_when_else.rvl` covers the one-level sequential `when/else` slice.
`examples/seq_when_else_memory.rvl` covers core-style sync memory read/write
inside mutually exclusive `when/else` branches.
`examples/seq_else_if.rvl` covers sequential `else if` parser sugar; the
formatter canonicalizes it as nested `else { when ... }` source.
`examples/nested_seq_when.rvl` and `examples/deep_nested_seq_when.rvl` cover
nested sequential `when` ordinary register assignment, and
`examples/nested_sync_memory.rvl` covers core-style sync memory read/write
inside nested guards.
`examples/fsm_minimal.rvl` is a minimal enum-state FSM gate with sequential
`match` lowering, and `examples/fsm_memory.rvl` covers sync memory read/write
operations inside match branches. `examples/fsm_memory_guarded.rvl` covers
guarded sync memory operations inside match branches.
`examples/fsm_arbiter_match_seed.rvl` is a minimal 2-request arbiter FSM gate
covering match/when/default state transitions with per-state grant assertion;
generic/arbitrary-N arbiter/control examples remain design targets.
`examples/fsm_arbiter.rvl` is a C3 limited 2-request priority arbiter FSM gate
in canonical enum/match form with structural grant mutual exclusion;
`tests/sim/fsm_arbiter_tb.sv` covers bounded priority and handoff behavior under
`make sim-smoke`, and `make arbiter-formal-smoke` exhaustively checks the fixed
2-request Python transition model. Generic N-request arbitration remains a
design target.
`examples/fsm_priority_arbiter_2.rvl`, `examples/fsm_priority_arbiter_4.rvl`,
and `examples/fsm_priority_arbiter_8.rvl` are explicit priority arbiter FSM
benchmark variants with match/when/default state transitions, pairwise grant
mutual-exclusion assertions, and fixed request counts; generic/arbitrary-N
arbitration remains a design target.
`examples/fsm_round_robin_arbiter_2.rvl` is a 2-request round-robin arbiter FSM gate
with explicit match/when/default state transitions and nested when-based rotating
priority; a last-grant register tracks fair round-robin scheduling, and
`tests/sim/fsm_round_robin_arbiter_2_tb.sv` covers the bounded two-contest
rotation path under `make sim-smoke`; `make arbiter-formal-smoke` also checks
the fixed N=2 rotation transition model. Larger round-robin and
generic/arbitrary-N arbiter/control examples remain design targets.
`examples/memory_accumulator.rvl` covers a D4 limited latency-aware memory
accumulator FSM using explicit core sync memory reads, accumulator/result
registers, and enum-state match control; expression-level memory reads and
ready/valid memory integration remain design targets.
`examples/memory_accumulator_seed.rvl` covers a 3-cycle FSM memory accumulator
gate with enum state match, single-port sync memory read/write in match
branches, and ternary-based data-path register updates; it is not a full memory
accumulator.
`examples/single_port_mem.rvl` is a limited single-port sync memory gate,
`examples/dual_port_mem.rvl` is a limited two-port sync memory gate,
`examples/guarded_sync_memory.rvl` covers sync memory operations inside a
one-level guard, and `examples/seq_when_else_memory.rvl` covers the
corresponding `when/else` branch form. Expression-level memory method-call
syntax remains outside the current gate.
`examples/read_method_sugar.rvl` covers statement-level memory read method-call
syntax (`ram.read(addr) -> rdata`) canonicalizing to core-style sync memory
read; expression-level/read-side memory method-call surface remains outside the
current gate.
`examples/edge_detect.rvl` covers sequential edge detection on a single-bit
signal.
`examples/pulse_stretch.rvl` covers sequential pulse stretching to a
configurable number of cycles.
`examples/simple_adder.rvl` covers a basic combinational adder with expression
lowering.
`examples/single_port_read.rvl` covers single-port sync memory single-cycle
read.
`examples/fsm_3state.rvl` covers a three-state FSM with sequential match
lowering and explicit transition conditions.
`examples/fsm_traffic.rvl` covers a traffic-light FSM with timed state
transitions and match-based next-state logic.
Top-level example support status is tracked in `examples/status.json`;
`examples/invalid/` contains diagnostics fixtures rather than feature-support
examples.

Top-level advanced-design examples are currently empty in `examples/status.json`;
full FIFO/pipeline scheduling, expression-level memory-read accumulator
scheduling, generic arbiter-scale FSMs, and other language-design targets are
not yet fully implemented in the seed compiler.

## Repository structure

├── crates/                         Rust compiler workspace
│   ├── ravel-span/                source spans
│   ├── ravel-ast/                 AST and hardware types
│   ├── ravel-parser/              minimal source parser
│   ├── ravel-check/               semantic checks
│   ├── ravel-ir/                  canonicalization, IntentId, TraceMap
│   ├── ravel-format/              canonical source formatter
│   ├── ravel-emit-sv/             SystemVerilog backend
│   ├── ravel-diagnostics/         diagnostic data model
│   └── ravel-cli/                 command-line driver
├── docs/                           idea, architecture, syntax, plan
├── grammar/                        EBNF and LLM core profile
├── examples/                       RavelHDL examples
├── paper/                          Chinese and English paper drafts
├── prompts/                        LLM generation and repair prompts
├── scripts/                        Python experiment harness
├── benchmarks/                     benchmark plan and suite/task/baseline/ablation/trace/study registries
├── .github/ISSUE_TEMPLATE/          bug, feature, and artifact reports
├── CONTRIBUTING.md                  contribution and validation workflow
├── SECURITY.md                      vulnerability reporting and secret policy
├── CITATION.cff                     software citation metadata
└── tests/                          testing strategy and golden output
```

## Positioning

```text
LLM:      generate candidate intent, repair diagnostics, propose microarchitectures
Human:    review interfaces, state, protocol, pipeline, QoR intent, and properties
Compiler: parse, type-check, protocol-check, property-check, lower, and trace
Tools:    simulate, formally check, synthesize, and return QoR feedback
```

The central research question is whether a human-reviewable, grammar-constrained hardware intent language can make LLM-generated RTL more reviewable, verifiable, and QoR-controllable than direct RTL generation despite little or no pretraining data.

## Current status

This is a seed package for starting the project and paper. It contains:

- Rust workspace architecture;
- minimal compiler skeleton;
- language specification draft;
- paper draft in Chinese and English;
- related work notes;
- LLM generation contract;
- implementation and evaluation plans.

The Phase 0 / v0.1 MVP is frozen to the counter-class compiler subset in
`PROJECT_MANIFEST.json` and `docs/04_implementation_plan_rust_zh.md`. See
`docs/project_status_zh.md` for the current support matrix, Docker workflow,
and open-source readiness checklist.

The workspace is expected to pass `make validate` before publishing changes.
Use `CONTRIBUTING.md`, `SECURITY.md`, and `CITATION.cff` for contribution,
private disclosure, and citation metadata.
