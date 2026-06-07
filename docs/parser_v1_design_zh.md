# Parser v1 设计冻结

更新时间：2026-06-06。

本文档冻结 RavelHDL Parser v1 的工程边界。目标不是在一次改动中替换
现有 parser，而是先把 supported grammar、parser 技术选择、差分测试入口
和 AST schema 迁移政策写成可执行约束，后续实现必须按此文档推进。

## 1. 权威来源

- `examples/status.json` 是 current gate 的唯一状态源。
- `grammar/ravel_core.ebnf` 是语法边界的文档源。
- `grammar/canonical_profile.md` 是 LLM 生成与 formatter 输出的 canonical
  profile 约束。
- `docs/v0_4_semantic_boundary_zh.md` 是 v0.4 supported/reserved 语义边界。

Parser v1 只能把 `examples/status.json` 中 current gates 已覆盖的 construct
标记为 supported。`grammar/ravel_core.ebnf` 中列出的 future syntax 不因为出现在
grammar 文件里自动变成 supported。

## 2. Supported Grammar Subset

Parser v1 的 supported subset 冻结为 v0.4 current gates 已经验证的组合：

- `module Name { ... }` 单模块编译单元。
- `input` / `output` scalar ports and `stream name: direction ready_valid<T>;`。
- module-scope `enum`，仅用于当前 minimal FSM / match slice。
- module-scope `param NAME: type = const_expr;` limited slice with decimal /
  `0b` / `0x` / sized based integer literals, prior params, `+` / `-` / `*` /
  `/` / `%`, and `log2ceil` / `clog2`。
- `reg` with `reset`, `wire`, and limited `sync_mem<T, depth=N|PARAM,
  read_latency=1, ports=1|2>` declarations。
- module-scope `drive target = expr;`。
- `comb { target = expr; }` limited block。
- `seq on rising(clk) reset rst { ... }` with `:=`, core memory read/write,
  statement-level memory `write`/`read` method sugar, `when` / `else` /
  `else if`, nested `when`, and limited enum `match` arms。
- `assert expr;` immediate assertion slice already emitted as SVA when parseable。
- expression forms currently covered by v0.4: identifiers, decimal integer and
  bool literals, field access, method-call syntax for diagnostics, `zext` /
  `sext` / `trunc`, `+`, `-`, comparisons, ternary, boolean operators, and
  ready/valid `.fire` RHS helper。

Anything outside this list is reserved until a later release record graduates it
with parser/checker/emitter/golden/evidence coverage.

## 2.1 Grammar-to-parser test mapping

Every supported construct must have an owning parser/differential test hook
before Parser v1 can claim parity:

| Construct | Current gate / fixture | Owning test / gate |
| --- | --- | --- |
| `module Name { ... }` header | all current gates | `chumsky_module_header_parser_*`; `make parser-v1-current-gates` |
| current-gate block structure | `examples/status.json` current gates | `parse_tree_json_reports_parser_v1_block_structure`; `tests.python.test_parser_v1_current_gates` |
| multi-module compile unit | `examples/two_module_counter_top.rvl`, `examples/rv_pipeline_two_stage_by_instance.rvl`, `examples/fifo_wrapper.rvl` | `compile_unit_auxiliary_commands_accept_instances`; `tests.python.test_parser_v1_current_gates` |
| `param` constant expressions | `examples/param_fifo_depth.rvl`, `examples/param_instance_override.rvl` | `typed_ast_json_reports_*param*`; `tests.python.test_example_status` param-dependency checks |
| `drive` / `comb` / parsed expressions | `examples/simple_adder.rvl`, `examples/saturating_add.rvl`, `examples/ready_valid_pass.rvl` | `emit_sv_*_lowering_matches_golden`; `typed_ast_json_current_seed_examples_match_goldens`; `make expression-support-matrix` |
| `seq`, `when`, `else`, `else if`, nested `when` | `examples/seq_when_else.rvl`, `examples/seq_else_if.rvl`, `examples/nested_seq_when.rvl`, `examples/deep_nested_seq_when.rvl` | current-gate CLI goldens; `tests.python.test_sim_coverage`; `make parser-v1-current-gates` |
| enum / match FSM slice | `examples/fsm_minimal.rvl`, `examples/fsm_memory.rvl`, `examples/fsm_memory_guarded.rvl`, arbiter gates | `ast_json_enum_skeleton_includes_variants`; current-gate AST/SV goldens; simulation smoke |
| sync memory declarations and operations | `examples/single_port_mem.rvl`, `examples/guarded_sync_memory.rvl`, `examples/dual_port_mem.rvl`, `examples/read_method_sugar.rvl` | current-gate AST/SV goldens; `tests.python.test_sim_coverage`; sync-memory checker tests |
| ready/valid stream fields and `.fire` | `examples/ready_valid_*`, `examples/rv_pipeline_two_stage_by_instance.rvl`, `examples/fifo_wrapper.rvl` | ready/valid checker tests; trace/sv-trace goldens; full simulation smoke |
| parser-phase reserved syntax rejection | `examples/invalid/unsupported_pipeline_block.rvl`, `unsupported_property_block.rvl`, `unsupported_qor_block.rvl`, `unsupported_stage_block.rvl`, `unsupported_tune_block.rvl` | `diagnostics_json` parser-phase goldens; `tests.python.test_diagnostics_coverage_matrix` |

This table is normative: if a construct is not mapped to a checked fixture and
test gate here, it is not yet a graduated Parser v1 supported surface.


## 3. Reserved Grammar

The following syntax remains reserved, even if `grammar/ravel_core.ebnf` names it:

- `property { ... }` blocks beyond the current immediate `assert` slice。
- `qor { ... }` blocks and `tune { ... }` blocks。
- `pipeline { stage ... }` blocks。
- expression-level memory reads such as `ram.read(addr)` as RHS。
- arbitrary-depth FIFO, multi-stage pipeline, module hierarchy, package/import,
  multi-clock policy, and full formal property language。

Parser v1 must produce stable diagnostics for reserved syntax instead of
silently accepting it into raw strings.
Current public parser compatibility path already reserves `property`, `qor`,
`stage`, and `tune` blocks with stable parser diagnostics (`RVL0012`-
`RVL0015`) instead of falling through to generic bad-line errors.


## 4. Parser Technology

Decision: use `chumsky` for Parser v1. The workspace dependency is pinned via
`chumsky = { version = "1.0.0-alpha.8", default-features = false, features = ["std"] }`
and Parser v1 currently exposes narrow `parse_module_header_v1` and
`parse_expr_v1` rollout hooks before replacing the public parser path.

Reasons:

- It fits the existing Rust workspace without a generator build step.
- It supports explicit token spans and parser labels, which are required for
  repairable diagnostics JSON。
- It has recovery combinators suitable for missing brace, unexpected token, and
  multiline expression recovery tests。
- It allows incremental rollout: lexer and expression parser can land before the
  full module/block parser replaces the legacy line-oriented parser。

`lalrpop` remains an acceptable future revisit only if the grammar stabilizes
enough that generated parser tables become easier to maintain than combinators.

## 5. Parser Architecture

Parser v1 will be split into these internal layers:

1. Lexer: produces `Token { kind, text, span }` for keywords, identifiers,
   literals, operators, delimiters, and comments/whitespace skipping.
2. Chumsky header parser: parses `module Name {` as the first checked Parser v1
   combinator entrypoint and is compared against current gates in the
   differential harness.
3. Chumsky expression token hook: `parse_expr_v1` uses chumsky tokenization for
   the current expression token set, then lowers through the existing
   precedence parser as the AST oracle during rollout. It is differential-tested
   against current-gate RHS, condition, parameter, and memory address/data
   expressions that the legacy expression parser accepts.
4. Block parser: module item parser plus nested block parsers for `comb`,
   `seq`, `when`, `match`, and reserved syntax diagnostics.
5. AST lowering: converts parser output to existing `ravel-ast` nodes without
   schema changes during the compatibility window.
6. Diagnostic adapter: maps parser errors to stable `RVL000x` JSON codes.
7. Review artifact: `ravel parse-tree-json <file.rvl>` emits the Parser v1
   block tree (`ravel.parser_v1_block_tree.v1`) for differential review without
   changing the public semantic AST path.

The existing parser is kept as the `parse_module_legacy` compatibility path
during rollout. Public CLI behavior continues to call the compatibility parser
for `check` / `emit-sv` / `ast-json` until differential tests prove Parser v1
parity for current gates.

## 6. Differential Parser Tests

The differential harness must compare Parser v1 against the legacy parser for:

- every current gate listed in `examples/status.json`；
- the checked-in `tests/golden/ast_*.json` payloads；
- invalid fixtures that own parser-phase diagnostics；
- multiline expression and missing-brace recovery samples added for Parser v1。

Required comparison policy:

- current gates must produce equivalent AST JSON after stable normalization；
- `parse_module_header_v1` must agree with the first public module name for
  every current gate；
- `parse_expr_v1` must match legacy expression ASTs for representative
  expression precedence samples and accepted current-gate expression sources；
- `parse-tree-json` must expose block kind, header tokens, statement tokens,
  spans, and nested block structure for parser-v1 review artifacts；
- parser diagnostic code changes require a migration table in this document or
  a sibling parser migration note；
- reserved syntax must remain rejected unless `examples/status.json`, docs,
  checker, emitter, and goldens are updated in the same feature slice。

## 7. AST Schema Migration Policy

Parser-only rewrites must not change AST JSON schema. If Parser v1 needs a schema
change, the commit must include:

- an explicit AST schema version bump；
- regenerated `tests/golden/ast_*.json` files for current gates；
- a migration table listing old field, new field, affected examples, and reason；
- release-note text in `CHANGELOG.md` / `RELEASE.md`；
- Python/Rust tests that fail if old and new schema claims diverge。

No parser implementation commit may update AST goldens without saying whether the
change is schema migration, span repair, or unsupported syntax correction.

## 8. Sprint 2 Acceptance

Sprint 2 is complete only when these commands pass:

```bash
cargo test -p ravel-parser
cargo test -p ravel-cli --test cli parse_tree_json
uv run python -m unittest tests.python.test_file_list tests.python.test_project_status tests.python.test_parser_v1_design -v
```

Later implementation slices may add broader validation, but these commands are
the minimum gate for parser design freeze changes.
