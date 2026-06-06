# Phase 6 Entry Criteria

更新时间：2026-06-04。

本文定义进入 protocol / memory primitive 实现前必须满足的工程条件。它是
readiness gate，只把已经有 tests/goldens/status 证明的小切片写成当前能力；
pipeline、memory-backed/full FIFO 或 QoR hints 仍不能被宣称为当前支持能力。

## 当前支持边界

Phase 6 开始前，当前支持能力仍以 `docs/project_status_zh.md` 为准：
机器可读示例状态索引仍以 `examples/status.json` 为准。

- `module` / ports / `reg reset` / `seq` / `drive` 是 counter-class gate；
- `wire` / `comb` 是 limited seed surface；
- `assert` 是 parser/comment skeleton；
- `stream ... ready_valid<T>` 已支持 minimal register-free passthrough gate、
  single-entry register slice gate 和 two-slot explicit-register buffer gate；
- `ast-json` 仍暴露 raw RHS string，但 checker / emitter 已有 parsed RHS
  expression 小切片；
- `examples/fsm_arbiter.rvl` 和 `examples/memory_accumulator.rvl` 已是有限
  current gates；`examples/ready_valid_pipeline.rvl` 已是单级显式 register
  pipeline limited gate，`examples/sync_fifo.rvl` 已是固定深度 memory-backed
  FIFO limited gate；full pipeline / arbitrary-depth FIFO、generic N-request
  arbiter、expression-level memory-read accumulator scheduling 和 ready-valid
  memory integration 仍是 design targets；`examples/ready_valid_pass.rvl`、
  `examples/ready_valid_fire.rvl`、`examples/ready_valid_when.rvl`、
  `examples/ready_valid_register_slice.rvl` 和
  `examples/ready_valid_two_slot_buffer.rvl` 是当前 limited ready/valid /
  seq-guard / registered-buffer gates；
  `examples/seq_when_else.rvl`、`examples/seq_when_else_memory.rvl`、`examples/nested_seq_when.rvl`、
  `examples/deep_nested_seq_when.rvl` 和 `examples/nested_sync_memory.rvl` 是当前
  limited control-flow / memory gates；
  `examples/single_port_mem.rvl`、`examples/guarded_sync_memory.rvl` 和
  `examples/seq_when_else_memory.rvl` 是当前
  limited sync memory gates。

任何 Phase 6 功能只有在对应 grammar、AST/parser、checker、emitter、tests 和
docs 同步完成后，才能进入 current support 声明。

## 必须满足的进入条件

开始后续 ready/valid 扩展（pipeline/FIFO）或 sync memory 前，至少需要：

- `make validate` 在当前基线通过；
- advanced examples 的 unsupported parse/check diagnostics 已有测试锁定；
- expression AST / width policy 已有决策文档；
- diagnostics code range 已为新 feature 预留，且不会复用既有 code；
- benchmark graduation criteria 已明确 JSONL run result 不等于支持声明；
- feature 切片的 non-goals 已写清楚，避免一次实现多个 primitive；
- Windows + Docker Ubuntu 24.04 workflow 仍保持可运行，不新增 host-only gate。

已满足的 readiness evidence：

- `crates/ravel-cli/tests/diagnostics_json.rs` 锁定 advanced design target examples
  当前 parse-phase diagnostics；
- `docs/expression_width_policy_zh.md` 定义 expression / width 前置边界；
- `docs/ready_valid_slice_plan_zh.md` 定义 ready/valid 第一垂直切片；
- `docs/sync_memory_slice_plan_zh.md` 定义 sync memory 第一垂直切片；
- `docs/benchmark_graduation_criteria_zh.md` 定义 advanced benchmark 升级规则。
- `ravel-ast` / `ravel-parser` 已有 internal seed `Expr` AST 和 `parse_expr`
  parser tests；`parse_expr` has field access and method-call AST foundation,
  assignment AST nodes carry serde-skipped parsed RHS/target refs when
  available, and checker reports unsupported non-stream RHS field access with
  `RVL0603`, unsupported non-stream LHS field targets with `RVL0604`,
  unsupported RHS method calls with `RVL0605`, unsupported RHS calls/arbitrary casts with `RVL0606`, statement-level `.write(addr, data)`
  memory sugar desugared to core writes, and unsupported non-write statement-level
  memory method calls with parser diagnostic `RVL0010` while broader field
  semantics, read-side memory method-call semantics and non-stream field lowering are still pending;
  checker uses parsed RHS references with raw fallback, validates
  width helper call shape, operand types, and width direction, infers direct
  helper-call result types for assignment compatibility, and checks direct
  integer literal fit for `bit` / `uN` / `iN` assignment targets and reset
  literals for `bit` / `uN` / `iN` registers, simple identifier assignment compatibility, exact-match binary
  arithmetic result types for
  `+` / `-`, comparison operand types with one-bit results, and contextual
  integer literals in comparisons, plus ternary condition/branch
  type checking and contextual integer literals in ternary branches;
  checker also validates inferable boolean operator operands with `bool`
  results;
  emitter lowers direct helper-call RHS, supported binary arithmetic helper
  expressions, supported comparison expressions, and supported ternary
  expressions, plus supported boolean expressions, declared ready/valid
  stream fields, RHS `.fire` helper, one-level seq `when` / `when else` guard,
  recursive nested seq `when` ordinary assignments, nested sync memory
  read/write, and single-port sync memory read/write;
  `examples/saturating_add.rvl`,
  `examples/ready_valid_pass.rvl`, `examples/ready_valid_fire.rvl`,
  `examples/ready_valid_when.rvl`, `examples/seq_when_else.rvl`,
  `examples/ready_valid_register_slice.rvl`,
  `examples/ready_valid_two_slot_buffer.rvl`,
  `examples/seq_when_else_memory.rvl`, `examples/nested_seq_when.rvl`, `examples/deep_nested_seq_when.rvl`,
  `examples/nested_sync_memory.rvl`, `examples/single_port_mem.rvl`,
  `examples/guarded_sync_memory.rvl`, and `examples/fsm_memory_guarded.rvl` now
  have full-example SV goldens; `ast-json` still keeps raw-RHS behavior.
- Minimal ready/valid passthrough is implemented and gated by
  `examples/ready_valid_pass.rvl`, `tests/golden/ready_valid_pass.sv`, formatter
  golden coverage, and `RVL0701`-`RVL0706` diagnostics tests.
- Ready/valid RHS `.fire` helper is implemented and gated by
  `examples/ready_valid_fire.rvl`, `tests/golden/ready_valid_fire.sv`, checker
  tests, CLI tests, and `RVL0706` invalid-target diagnostics.
- One-level sequential `when` guard is implemented and gated by
  `examples/ready_valid_when.rvl`, `tests/golden/ready_valid_when.sv`,
  formatter/AST goldens, checker tests, CLI tests, and `RVL0310` bad-condition
  diagnostics.
- Single-entry ready/valid register slice is implemented and gated by
  `examples/ready_valid_register_slice.rvl`,
  `tests/golden/ready_valid_register_slice.sv`, formatter/AST/check JSON
  goldens, CLI tests, and the canonical single-assignment ownership policy.
- Two-slot ready/valid registered buffer is implemented and gated by
  `examples/ready_valid_two_slot_buffer.rvl`,
  `tests/golden/ready_valid_two_slot_buffer.sv`, formatter/AST/check JSON
  goldens, CLI tests, and the same explicit-register canonical next-state
  policy; this is not a memory-backed/full FIFO gate.
- One-level sequential `when else` guard is implemented and gated by
  `examples/seq_when_else.rvl`, `tests/golden/seq_when_else.sv`,
  formatter/AST goldens, checker tests, CLI tests, and an else-branch
  duplicate-assignment diagnostic fixture.
- One-level sequential `when else` sync memory is gated by
  `examples/seq_when_else_memory.rvl`,
  `tests/golden/seq_when_else_memory.sv`, formatter/AST goldens, checker
  ownership rules, and CLI tests.
- Recursive nested sequential `when` ordinary assignment and sync memory guard is implemented and gated by
  `examples/nested_seq_when.rvl`, `examples/deep_nested_seq_when.rvl`,
  `examples/nested_sync_memory.rvl`, `tests/golden/nested_seq_when.sv`,
  `tests/golden/deep_nested_seq_when.sv`, `tests/golden/nested_sync_memory.sv`,
  formatter/AST goldens, checker tests, CLI tests, and parent/child duplicate
  assignment / memory-owner diagnostics.
- Minimal match branch sync memory is implemented and gated by
  `examples/fsm_memory.rvl` and `examples/fsm_memory_guarded.rvl`, with direct
  and branch-local guarded read/write lowering covered by SV, formatter, AST,
  and check JSON goldens.

## 不作为进入条件

以下工具和能力仍不是 Phase 6 的必需依赖：

- Verilator / Icarus / Yosys；
- CIRCT / MLIR / firtool / circt-opt；
- vendor model SDK；
- real model repair loop；
- QoR feedback；
- synthesis pass/fail；
- multi-module hierarchy。

这些可以作为后续可选增强 gate，但不能阻塞第一个 protocol / memory
implementation slice。

## 第一个实现切片的提交要求

任一 Phase 6 feature commit 至少必须满足：

- 一个小语法边界，例如 expression helper lowering、ready/valid passthrough、
  或 single-port sync memory，不能混合多个 primitive；
- owning crate 附近的 unit tests；
- CLI JSON diagnostics 或 golden fixtures 覆盖 user-visible invalid behavior；
- SystemVerilog 变化必须有 golden test 或明确的非 emitter 决策；
- `docs/project_status_zh.md` 只声明已测试的最小 slice；
- `README.md` / grammar / prompts 不能把 broader advanced examples 写成已支持；
- `make validate` 通过；如果 Docker gate 被要求但不可用，必须记录具体原因。

## 推荐实现顺序

1. Expression parser / typed expression AST 的最小内部切片。
2. Width checker 和 helper lowering for `zext` / `sext` / `trunc` plus minimal
   binary arithmetic, comparison, and ternary inference。
3. Minimal ready/valid passthrough、RHS `.fire` helper、one-level seq `when`
   guard、single-entry register slice 和 two-slot explicit-register buffer（已由
   ready/valid examples 覆盖）。
4. One-level seq `when else` guard（已由 `examples/seq_when_else.rvl` 覆盖）。
5. Recursive nested seq `when` ordinary assignment / sync memory guard（已由
   `examples/nested_seq_when.rvl`、`examples/deep_nested_seq_when.rvl` 和
   `examples/nested_sync_memory.rvl` 覆盖）。
6. Single-port sync memory primitive（已由 `examples/single_port_mem.rvl`、
   `examples/guarded_sync_memory.rvl`、`examples/seq_when_else_memory.rvl` 和
   `examples/fsm_memory_guarded.rvl` 覆盖）。
7. Pipeline、memory-backed/full FIFO、full/generic memory accumulator 等组合 feature。

这个顺序比直接实现 advanced examples 更可审查，也能保持每个 commit
bisectable。
