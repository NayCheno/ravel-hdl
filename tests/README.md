# Tests

Suggested test layers:

1. parser unit tests;
2. checker unit tests;
3. golden SystemVerilog snapshot tests;
4. invalid-input diagnostics tests;
5. end-to-end CLI tests;
6. Verilator/Icarus simulation tests;
7. Yosys synthesis smoke tests.

The seed package includes `tests/golden/counter.sv` for the counter example
and a basic `make validate` CI workflow.

Current automated seed coverage:

- parser unit tests for the counter-class Phase 0 subset, the chumsky-backed Parser v1 module-header rollout hook, the Parser v1 expression token hook with legacy AST parity coverage, limited `wire` / `comb` / `assert` skeleton syntax, module-scope `param` declaration skeleton plus limited decimal / `0b` / `0x` / sized based integer literals, `+` / `-` / `*` / `/` / `%`, and `log2ceil` / `clog2` constant expressions and `sync_mem depth=PARAM`, statement-level `.write` memory method sugar, sequential `match` branch memory surfaces including guarded branch-local memory operations, and parse diagnostic mapping;
- parser unit tests for internal seed `Expr` parser, field access and method-call AST foundation, assignment target ref foundation, ready/valid stream declarations, and serde-skipped parsed RHS/target fields; module AST JSON still stores raw RHS/LHS strings;
- AST unit tests for internal `Expr` identifier reference traversal;
- checker diagnostics tests for missing drives, empty reset values, invalid seq targets, duplicate symbols, enum declaration/reset/direct assignment diagnostics, enum-target ternary assignment typing, enum equality/inequality comparison typing, parsed `match` branch assignment, branch owner, direct/guarded branch memory acceptance and branch memory diagnostics, statement-level `.write` memory method sugar acceptance, parsed/fallback RHS symbol references, assertion property symbol checking and unsupported assertion property rejection, limited comb target/driver diagnostics including direct and indirect dependency cycles, conservative latch/partial-driver coverage, unsupported RHS field access, unsupported LHS field target, unsupported RHS method call, unsupported RHS call/cast diagnostics, ready/valid stream field diagnostics including duplicate field drives, invalid `.fire` targets, and simple `.ready` dependency cycles, one-level and nested seq `when` plus `else if` condition diagnostics, nested seq owner diagnostics, sync memory diagnostics, width helper shape/type/direction errors, direct helper-call result compatibility, arithmetic exact-match type inference, shift and bitwise operand checking, comparison operand and contextual literal checking, ternary condition/branch and contextual literal checking, boolean operator operand checking, direct signed/unsigned integer literal fit, signed/based reset literal fit, simple identifier assignment compatibility, and clock/reset type errors;
- CLI integration tests for `check` current-gate success derived from `examples/status.json`, `check --json`, `ravelc check` success and failure parity, `ravelc check --json` parse/check channel parity, non-JSON `check` checker/parse-error output safety, `emit-sv` current-gate stdout goldens derived from `examples/status.json`, direct helper-call, binary helper-call, comparison lowering, ternary lowering, boolean lowering, `emit-sv` file output and invalid checker/parse failure paths, `ast-json` current-gate goldens derived from `examples/status.json` plus parse failure path, Parser v1 `parse-tree-json` stdout/file-output coverage, and `format` current-gate stdout goldens derived from `examples/status.json` plus checker/parse failure paths;
- AST JSON schema documentation and current-gate golden fixtures derived from `examples/status.json` for `examples/counter.rvl`, `examples/saturating_add.rvl`, `examples/ready_valid_pass.rvl`, `examples/ready_valid_fire.rvl`, `examples/ready_valid_when.rvl`, `examples/ready_valid_register_slice.rvl`, `examples/ready_valid_two_slot_buffer.rvl`, `examples/seq_when_else.rvl`, `examples/seq_when_else_memory.rvl`, `examples/seq_else_if.rvl`, `examples/nested_seq_when.rvl`, `examples/deep_nested_seq_when.rvl`, `examples/nested_sync_memory.rvl`, `examples/fsm_minimal.rvl`, `examples/fsm_memory.rvl`, `examples/fsm_memory_guarded.rvl`, `examples/guarded_sync_memory.rvl`, `examples/dual_port_mem.rvl`, `examples/edge_detect.rvl`, `examples/fsm_3state.rvl`, `examples/fsm_traffic.rvl`, `examples/pulse_stretch.rvl`, `examples/simple_adder.rvl`, `examples/single_port_read.rvl`, and `examples/single_port_mem.rvl`;
- diagnostics JSON contract tests for current-gate ok payloads derived from `examples/status.json`, JSON-mode parse/check-error stdout/stderr channel separation, parse-phase errors including expected-module, unsupported parameter constant expressions including forward, unknown, overflow, bad width, and self/circular references, and unterminated-block cases, spanless diagnostics, spanned diagnostics, duplicate declarations, module-scope drive target diagnostics including read-only param targets, missing seq clock/reset/target diagnostics including read-only param assignment, parsed `match` memory-boundary diagnostics, subject/case-label diagnostics, branch assignment diagnostics, branch owner diagnostics, and branch memory diagnostics, limited `comb` target diagnostics including read-only param targets and indirect dependency cycles, RHS symbol references including fixed drive-RHS, comb-RHS, and seq-RHS coverage, unsupported RHS field access, unsupported LHS field target, unsupported RHS method call, unsupported RHS call/cast, raw RHS fallback rejection, unsupported assertion property rejection, dangling/malformed `else` / malformed `match` control blocks, dedicated unsupported pipeline block diagnostics, dedicated statement-level memory method-call diagnostics, ready/valid stream field diagnostics including duplicate field drives, bare stream RHS, invalid `.fire` targets, registered output self-hold diagnostics, and simple ready-cycle diagnostics, one-level seq `when`, `else if`, and match-branch `when` condition diagnostics, nested seq owner diagnostics, sync memory diagnostics including guarded match branch unknown target, address, write-data, write-enable, read-target, and duplicate-operation diagnostics, advanced design-target parse/check goldens, width helper shape/type/direction errors, direct helper-call result compatibility, arithmetic, shift, and bitwise operand mismatch, comparison operand mismatch, comparison literal overflow, ternary condition mismatch, ternary branch mismatch, ternary literal overflow, boolean operator operand mismatch, direct signed/unsigned integer literal fit, signed/based reset literal fit, simple identifier assignment compatibility, and fixture-backed current checker code taxonomy;
- diagnostics JSON golden fixtures for ok, checker-error, declaration/reset/enum `RVL0101`-`RVL0105`, drive `RVL0201`-`RVL0205`, RHS symbol reference `RVL0501`, seq/clock/reset/domain `RVL0301`-`RVL0309`, `when` / `else if` / match-branch `when` condition `RVL0310`, and parsed-match subject/case-label/coverage `RVL0311`-`RVL0314`, limited `comb` `RVL0401`-`RVL0408`, scalar/expression `RVL0601`-`RVL0632`, ready/valid `RVL0701`-`RVL0708`, sync memory `RVL0801`-`RVL0807`, and parser-error payloads, including current parser code coverage;
- diagnostics coverage matrix documented in `docs/diagnostics_coverage_zh.md`;
- diagnostics coverage matrix consistency checked by Python unittest for explicit fixture/golden paths, matrix fixture/golden pair registration in the CLI golden test, all checked-in `check_*.json` goldens, golden diagnostic codes, parser/checker/non-error payload grouping, parse-error/check-error filename suffix phase consistency, group uniqueness, prompt-contract taxonomy coverage, required backticked CLI owner test names, non-error ok payload rows, and checker taxonomy smoke coverage;
- diagnostics code stability policy documented in `prompts/diagnostics_json_contract.md`, with new-code updates tied to owning tests and JSON goldens;
- advanced design target examples covered as unsupported parse/check diagnostics; `examples/fsm_minimal.rvl`, `examples/fsm_memory.rvl`, `examples/fsm_memory_guarded.rvl`, `examples/fsm_arbiter.rvl`, `examples/fsm_priority_arbiter_4.rvl`, and `examples/fsm_priority_arbiter_8.rvl` are now limited `match` / FSM gates, while generic/arbitrary-N arbiter FSMs remain future targets;
- Python unittest coverage for benchmark JSONL harness placeholder output, no-model compiler-check rows, ablation registry metadata, baseline registry metadata, trace-localization ground-truth registry metadata, human-review study protocol metadata, repair-loop replay prompt assembly with v2 stage metadata, redacted provider config parsing, checked example provider config metadata, and analysis status summaries;
- Python unittest coverage for `benchmarks/suites.json`, the 80-task `benchmark_v1` registry, suite category coverage, direct SystemVerilog baseline rows, and `run_benchmarks.py --suite benchmark_v1`;
- Python unittest coverage for benchmark schema v2 stage fields including protocol/formal/synthesis placeholders, seed/token-budget/wall-time metadata, repair iteration aliases, `analyze_results.py` pass@1/pass@5 plus stage-count and failure-taxonomy summaries, and `compare_benchmark_arms.py` executed-arm confidence-interval / descriptive-delta summaries;
- Python unittest coverage for protocol evidence skeleton generation, per-stream ready/valid monitor bind skeletons, pipeline latency, arbiter fairness, and memory latency monitor skeletons, explicit clock/reset coverage accounting, ready/valid checker invalid fixture/golden evidence for `RVL0701`-`RVL0708`, protocol monitor passing-case manifest discovery, protocol mutant manifest discovery, optional Icarus-backed monitor/mutant results, aggregate detection/pass-rate metrics, category-level behavior evidence summaries, and six expected-failing ready/valid/FIFO/pipeline-latency/arbiter-fairness/memory-latency seed fixtures used by future monitor/formal flows;
- Python unittest coverage for D2 FIFO depth evidence template generation, the macro-driven randomized FIFO testbench used by `make fifo-depth-evidence`, and bounded FIFO depth formal-smoke summaries used by `make fifo-formal-smoke`;
- Python unittest coverage for ready/valid hold plus simple FSM reachability bounded formal-smoke summaries, the unified bounded formal-smoke summary, external formal-readiness skip/read summaries, optional bounded Yosys SAT status fields, formal mutant-fail skip/detection summaries, and `make formal-smoke` / `make docker-formal-smoke` / `make formal-yosys-smoke` / `make docker-formal-yosys-smoke` / `make formal-yosys-sat-smoke` / `make docker-formal-yosys-sat-smoke` / `make formal-yosys-mutant-smoke` / `make docker-formal-yosys-mutant-smoke` entrypoints;
- Python unittest coverage for synthesis/QoR smoke evidence generation, Yosys availability handling, structural proxy metrics, and `make synthesis-qor-smoke` / `make docker-synthesis-qor-smoke` entrypoints;
- Python unittest coverage for claim-boundary checking across README, manifest, paper drafts, gate graduation policy, and evaluation docs;
- Python unittest coverage that paper drafts distinguish benchmark/human/trace
  registries from completed live LLM, human-participant, localization, and QoR
  results;
- Python unittest coverage for paper table generation including ablation, baseline, trace-localization, and human-review plan tables, Mermaid figure-source generation, release artifact manifest generation, and `make artifact` / `make docker-artifact` wiring;
- Python unittest coverage for benchmark artifact generation and release-bundle
  copying of `build/benchmarks/` registry-smoke plus no-model check JSONL and
  summaries;
- Python unittest coverage for paper table generation from benchmark artifact
  summaries, including v2 stage and simulation-status breakdowns;
- Python unittest coverage for benchmark v2 `--sim icarus` status recording,
  including deterministic no-testbench rows that do not require local Icarus;
- Python unittest coverage for benchmark analysis summaries that count v2
  `sim_status` values for paper-facing simulation breakdowns;
- Python unittest coverage for live paired benchmark coverage auditing against
  `benchmark_v1`, including completed-vs-failed paired campaign handling and
  covered/uncovered task/category summaries;
- Python unittest coverage for open-source metadata: CONTRIBUTING, SECURITY, CITATION, LICENSE, and GitHub issue templates including artifact reproduction reports;
- Python unittest coverage for `FILE_LIST.json` consistency against `git ls-files`;
- Python unittest coverage for `PROJECT_MANIFEST.json` identity fields, scope lists, referenced paths, limited gates, limited-gate SV golden test registration, `make validate` gate registration, and advanced-target limitations;
- Python unittest coverage for `docs/project_status_zh.md` Phase 0 scope authorities, current validation gates, unsupported advanced targets, Docker/Windows baseline, external-toolchain non-gates, and LLM provider placeholder schema;
- Python unittest coverage for `README.md` project identity, Phase 0 quick-start entrypoints, Windows Docker baseline, limited-gate wording, advanced-target limitations, and links to authoritative status docs;
- Python unittest coverage for the README artifact evaluation guide, Docker
  reproduction commands, generated manifest path, paper output commands, and
  experiment-completion limitations;
- Python unittest coverage for `examples/status.json` top-level example classification, validation command vocabulary, entry-doc discoverability, manifest limited-gate alignment, bidirectional `make validate` command alignment, current-gate format/SV CLI and crate-local coverage, checked-in SV / format / AST JSON golden inventory, and format / AST JSON / check JSON golden coverage;
- Python unittest coverage for `.github/workflows/ci.yml` Rust/uv setup, single `make validate` entrypoint, and absence of future-toolchain Phase 0 gates;
- Python unittest coverage for `VALIDATION.md` container command alignment with expanded `make validate`, host Docker commands, and future-toolchain non-gate wording;
- Python unittest coverage for `Dockerfile` Ubuntu 24.04/Rust stable/uv/package baseline, future-toolchain exclusion, and `.dockerignore` host-artifact/provider-secret exclusions;
- Python unittest coverage for `TOOLCHAIN.md` Docker host/container commands, Dockerfile install baseline, uv/provider-config guidance, ignore-file secret exclusions, and optional future hardware tools;
- benchmark JSONL seed schema documented in `docs/benchmark_jsonl_schema.md`;
- canonical source formatting golden and round-trip tests for counter-class, current limited gate examples, and limited `wire` / `comb` / `assert` source via `ravel-format`;
- crate-local formatter coverage for module-scope `param NAME: type = const_expr;`
  skeleton output, parser coverage for additive/multiplicative param constant
  expressions plus based/sized param integer literals, and statement-level
  `.write` memory method sugar
  canonicalization; checker/emitter have narrow coverage for memory-depth
  `depth=PARAM`, module-local SV `localparam` emission, same-file scalar child
  parameter override lowering to SV `parameter` / `#(...)`, and supported param
  RHS references in the current parsed expression slice, but params are not
  generally constant-folded, memory depth ranges still use evaluated numeric
  depths, and FIFO is not arbitrary-depth;
- SystemVerilog golden tests for `examples/counter.rvl`, `examples/saturating_add.rvl`, `examples/ready_valid_pass.rvl`, `examples/ready_valid_fire.rvl`, `examples/ready_valid_when.rvl`, `examples/ready_valid_register_slice.rvl`, `examples/ready_valid_two_slot_buffer.rvl`, `examples/seq_when_else.rvl`, `examples/seq_when_else_memory.rvl`, `examples/seq_else_if.rvl`, `examples/nested_seq_when.rvl`, `examples/deep_nested_seq_when.rvl`, `examples/nested_sync_memory.rvl`, `examples/fsm_minimal.rvl`, `examples/fsm_memory.rvl`, `examples/fsm_memory_guarded.rvl`, `examples/guarded_sync_memory.rvl`, `examples/dual_port_mem.rvl`, `examples/edge_detect.rvl`, `examples/fsm_3state.rvl`, `examples/fsm_traffic.rvl`, `examples/fsm_round_robin_arbiter_2.rvl`, `examples/pulse_stretch.rvl`, `examples/simple_adder.rvl`, `examples/single_port_read.rvl`, `examples/single_port_mem.rvl`, direct helper-call lowering, binary helper-call lowering, extended arithmetic/shift/bitwise lowering, comparison lowering, ternary lowering, enum-target ternary lowering, boolean lowering, crate-local SystemVerilog identifier sanitizer coverage, `emit-sv` file output and invalid checker/parse failure paths, `ast-json` current-gate goldens derived from `examples/status.json` plus parse failure path, and `format` current-gate stdout goldens derived from `examples/status.json` plus checker/parse failure paths;

Formatter golden inventory is checked path-by-path:
`tests/golden/format_counter.rvl`,
`tests/golden/format_saturating_add.rvl`,
`tests/golden/format_ready_valid_pass.rvl`,
`tests/golden/format_ready_valid_fire.rvl`,
`tests/golden/format_ready_valid_when.rvl`,
`tests/golden/format_ready_valid_register_slice.rvl`,
`tests/golden/format_ready_valid_two_slot_buffer.rvl`,
`tests/golden/format_seq_when_else.rvl`,
`tests/golden/format_seq_when_else_memory.rvl`,
`tests/golden/format_seq_else_if.rvl`,
`tests/golden/format_nested_seq_when.rvl`,
`tests/golden/format_deep_nested_seq_when.rvl`,
`tests/golden/format_nested_sync_memory.rvl`,
`tests/golden/format_fsm_minimal.rvl`,
`tests/golden/format_fsm_memory.rvl`,
`tests/golden/format_fsm_memory_guarded.rvl`,
`tests/golden/format_fsm_arbiter.rvl`,
`tests/golden/format_fsm_arbiter_match_seed.rvl`,
`tests/golden/format_fsm_priority_arbiter_2.rvl`,
`tests/golden/format_fsm_priority_arbiter_4.rvl`,
`tests/golden/format_fsm_priority_arbiter_8.rvl`,
`tests/golden/format_fsm_round_robin_arbiter_2.rvl`,
`tests/golden/format_guarded_sync_memory.rvl`,
`tests/golden/format_dual_port_mem.rvl`,
`tests/golden/format_single_port_mem.rvl`,
`tests/golden/format_edge_detect.rvl`,
`tests/golden/format_fsm_3state.rvl`,
`tests/golden/format_fsm_traffic.rvl`,
`tests/golden/format_pulse_stretch.rvl`,
`tests/golden/format_read_method_sugar.rvl`,
`tests/golden/format_simple_adder.rvl`,
`tests/golden/format_single_port_read.rvl`, and
`tests/golden/format_limited_wire_comb_assert.rvl`,
`tests/golden/format_memory_accumulator.rvl`,
`tests/golden/format_memory_accumulator_seed.rvl`,
`tests/golden/format_ready_valid_fifo4_register_seed.rvl`,
`tests/golden/format_sync_fifo.rvl`,
`tests/golden/format_param_fifo_depth.rvl`,
`tests/golden/format_ready_valid_pipeline.rvl`,
`tests/golden/format_two_module_counter_top.rvl`,
`tests/golden/format_rv_pipeline_two_stage_by_instance.rvl`,
`tests/golden/format_fifo_wrapper.rvl`, and
`tests/golden/format_param_instance_override.rvl`.

SV golden inventory is checked path-by-path:
`tests/golden/edge_detect.sv`,
`tests/golden/pulse_stretch.sv`,
`tests/golden/read_method_sugar.sv`,
`tests/golden/simple_adder.sv`,
`tests/golden/single_port_read.sv`,
`tests/golden/fsm_3state.sv`, and
`tests/golden/fsm_arbiter.sv`,
`tests/golden/fsm_priority_arbiter_2.sv`,
`tests/golden/fsm_priority_arbiter_4.sv`,
`tests/golden/fsm_priority_arbiter_8.sv`,
`tests/golden/fsm_round_robin_arbiter_2.sv`,
`tests/golden/fsm_arbiter_match_seed.sv`,
`tests/golden/fsm_traffic.sv`,
`tests/golden/memory_accumulator.sv`,
`tests/golden/memory_accumulator_seed.sv`,
`tests/golden/ready_valid_fifo4_register_seed.sv`,
`tests/golden/sync_fifo.sv`,
`tests/golden/param_fifo_depth.sv`,
`tests/golden/ready_valid_pipeline.sv`,
`tests/golden/two_module_counter_top.sv`,
`tests/golden/rv_pipeline_two_stage_by_instance.sv`,
`tests/golden/fifo_wrapper.sv`, and
`tests/golden/param_instance_override.sv`.

Trace SV goldens (--trace-comments) are at:
`tests/golden/trace_counter.sv`,
`tests/golden/trace_ready_valid_register_slice.sv`,
`tests/golden/trace_single_port_read.sv`, and
`tests/golden/trace_fsm_memory_guarded.sv`.

AST JSON golden inventory is checked against the CLI `ast-json` golden tests
and the path list in `docs/ast_json_schema.md`. Current gate artifact coverage
also includes status-derived `trace-json`, `sv-trace-json`, and `typed-ast-json`
goldens plus parser-v1 `parse-tree-json` CLI coverage; `scripts/check_current_gate_artifacts.py` verifies the inventory and
rejects raw/null typed expression objects in current-gate typed AST summaries.
`tests/python/test_example_status.py` also audits those typed AST goldens so
current-gate assignment, drive, memory, and assertion property expression
fields cannot silently fall back to `Raw`; it also checks typed AST parameter
dependency graphs for the current `sync_fifo` and `param_fifo_depth` param
slices.

Current `wire` / `comb` coverage proves only the limited seed surface: declared
`assert` coverage proves parser/AST acceptance and limited SVA lowering for
parseable properties, including `assert never expr` as a negated boolean
property; `tests/golden/limited_wire_comb_assert.sv` is not formal proof
coverage or a synthesizable advanced-example gate.
Minimal enum-state `match` lowering is covered by
`tests/golden/fsm_minimal.sv`; match branch sync-memory lowering is covered by
`tests/golden/fsm_memory.sv`; fixed-size priority arbiter variants are covered
by `tests/golden/fsm_priority_arbiter_2.sv`,
`tests/golden/fsm_priority_arbiter_4.sv`, and
`tests/golden/fsm_priority_arbiter_8.sv`; generic/arbitrary-N arbiter-style FSMs
remain outside the current gate.
`tests/sim/fsm_arbiter_tb.sv` provides bounded sim-smoke coverage for the C3
2-request priority arbiter by checking single-request grants, req0 priority on
simultaneous requests, req1 handoff after req0 releases, and mutual exclusion.
`tests/sim/fsm_round_robin_arbiter_2_tb.sv` provides bounded sim-smoke coverage
for the N=2 round-robin fairness path by checking two contested requests rotate
from req1 to req0 after the last-grant state updates; this is not formal
liveness proof.
`tests/python/test_arbiter_bounded_formal.py` covers
`scripts/arbiter_bounded_formal.py`, which writes bounded state-space smoke
evidence for the fixed C3 priority and round-robin arbiter transition models.
`tests/golden/direct_helper_lowering.sv` covers direct `zext` / `sext` /
`trunc(identifier, width)` lowering only. `tests/golden/binary_helper_lowering.sv`
covers helper calls inside supported `+` / `-` expressions.
`tests/golden/extended_operator_lowering.sv` covers supported `*` / `/` / `%`,
`<<`, `&`, `|`, and unary `~` lowering.
`tests/golden/comparison_lowering.sv` covers supported comparison lowering only.
`tests/golden/ternary_lowering.sv` covers supported ternary lowering only;
`tests/golden/enum_ternary_lowering.sv` covers enum-target ternary assignment
lowering only. `emits_enum_comparison_lowering_contract` covers enum
equality/inequality comparison lowering in a crate-local snapshot-like test.
Neither slice is an arbiter-scale FSM gate.
`tests/golden/boolean_lowering.sv` covers supported boolean lowering only;
`tests/golden/saturating_add.sv` covers the current full saturating-add
expression gate; `tests/golden/ready_valid_pass.sv` covers minimal ready/valid
passthrough flattening, `tests/golden/ready_valid_fire.sv` covers `.fire`
RHS lowering only, `tests/golden/ready_valid_register_slice.sv` covers a
single-entry registered buffer using canonical single-assignment next-state
logic, and `tests/golden/ready_valid_two_slot_buffer.sv` covers a two-slot
explicit-register buffer without memory-backed FIFO lowering.
`tests/golden/ready_valid_when.sv` covers one-level seq
`when` register assignment lowering, `tests/golden/seq_when_else.sv` covers
one-level seq `when/else` lowering, `tests/golden/seq_when_else_memory.sv`
covers sync memory operations inside mutually exclusive `when/else` branches,
`tests/golden/seq_else_if.sv` covers
sequential `else if` canonicalization, `tests/golden/nested_seq_when.sv` and
`tests/golden/deep_nested_seq_when.sv` cover nested seq `when` ordinary
assignment lowering, `tests/golden/nested_sync_memory.sv` covers sync memory
operations inside nested guards, `tests/golden/fsm_minimal.sv` covers minimal
enum-state sequential `match` lowering, `tests/golden/fsm_memory.sv` covers
match branch sync-memory read/write lowering,
`tests/golden/fsm_memory_guarded.sv` covers guarded match branch sync-memory
read/write lowering, and
`tests/golden/guarded_sync_memory.sv` covers sync memory operations inside
one-level guards. `tests/golden/single_port_mem.sv` covers the direct
single-port sync memory read/write slice. `tests/golden/dual_port_mem.sv` covers
a limited two-port sync memory read/write slice. `emits_memory_write_method_call_sugar_contract`
covers statement-level `.write` sugar lowering in a crate-local snapshot-like
test. None of these is a pipeline or full-FIFO scheduling gate.
Non-stream field access, expression-level memory read/method-call semantics,
arbitrary helper nesting, and raw RHS fallback remain outside the current
emitter gate. `backend_check_flags_simple_raw_rhs_fallback` covers the backend
support check for simple raw identifiers as well as operator expressions.
