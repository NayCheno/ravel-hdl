# Phase 7 Control-Flow Backlog

本文把 Phase 6+ parking lot 中的 sequential control-flow 目标拆成可独立提交的
issue-sized tasks。当前 RavelHDL 已支持 `seq` 内一层
`when expr { ... }` guard、一层 `when expr { ... } else { ... }` guard，以及
自然递归 nested `when` ordinary assignment guard、nested sync memory read/write
guard、`else if` parser sugar，以及 `examples/fsm_minimal.rvl` /
`examples/fsm_memory.rvl` / `examples/fsm_memory_guarded.rvl` 这种 minimal
enum-state sequential `match` gates；
dangling `else`、除 statement-level `.write` sugar 外的 full/read-side memory
method-call surface 和 arbiter-scale FSM 仍是 unsupported design targets，并由
当前 parser/checker diagnostics 锁定。

权威状态仍以 `docs/project_status_zh.md`、`PROJECT_MANIFEST.json` 和实际
CLI/tests 为准。任何条目只有在 grammar、AST/parser、checker、formatter、
emitter、CLI/golden tests 和文档一起落地后，才能从 design target 升级为
current support。

## Entry Criteria

进入本 backlog 前必须保持：

- `examples/ready_valid_when.rvl` 继续作为当前 one-level seq `when` gate；
- `examples/nested_seq_when.rvl`、`examples/deep_nested_seq_when.rvl` 和
  `examples/nested_sync_memory.rvl` 继续作为当前 nested seq `when` gates；
- `examples/invalid/unsupported_seq_when_else.rvl` 和
  `examples/invalid/unsupported_seq_match.rvl` / `examples/invalid/unsupported_enum_decl.rvl`
  继续锁定剩余 unsupported behavior；
- 不引入 CIRCT/MLIR、Verilator 或 Yosys 作为当前 validation gate；
- 不把 ready/valid pipeline、FIFO、FSM 或 memory accumulator 绑定到本阶段；
- 每个功能切片提交前运行对应 owner tests，必要时再运行 `make validate`。

## Phase 7A：One-Level `when else` 设计冻结

### P7A-01 冻结 one-level `when else` 语义（已完成）

范围：

- 在 `docs/seq_control_flow_semantics_zh.md` 记录 `when expr { ... } else { ... }`
  只允许出现在 `seq` reset-else 分支。
- true branch 和 else branch 中相同 register assignment 视为同一 control node
  内的互斥合法 owner。
- top-level seq assignment 与 guarded branch assignment 仍视为 sibling-level conflict。
- else branch 允许复用当前 one-level `when` 内的 sync memory operation rules。

验收：

- 设计文档明确上述行为和 non-goals。
- `RVL0006` 的未来处理策略明确：普通 one-level else 毕业后，该 code 只保留给
  dangling else、nested malformed else 或其他仍 unsupported/malformed 形态。
- 不修改 parser/checker/emitter。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

## Phase 7B：One-Level `when else` 最小垂直切片

### P7B-01 实现 AST/parser 支持（已完成）

范围：

- 为 `SeqWhen` 增加 else branch 的显式 AST 表示。
- parser 接受一层 `when expr { ... } else { ... }`。
- 继续拒绝 `match` 和悬空 `else`；`else if` 后续作为 parser sugar 单独毕业。
- 更新 grammar 中的 current core syntax。

验收：

- parser unit tests 覆盖 accepted one-level else、当时仍 unsupported 的 deeper
  nested when、unsupported match、unsupported dangling else。
- `ast-json` golden 覆盖含 else branch 的最小示例。
- 当前 unsupported fixtures 按新的 diagnostic policy 调整，不留下误导性 failing
  fixture。

验证：

```bash
cargo test -p ravel-parser
cargo test -p ravel-cli --test cli
```

### P7B-02 接入 checker semantics（已完成）

范围：

- 对 true branch 和 else branch 中的普通 seq assignment 复用现有 target、RHS symbol、
  RHS type inference 和 assignment compatibility checks。
- 对 else branch 中的 sync memory read/write 复用现有 `RVL0801`-`RVL0807` checks，或在
  P7A-01 明确后先拒绝。
- 明确同一 `when else` 两个互斥 branch 中的同一 register assignment 策略。

验收：

- checker unit tests 覆盖 branch-local duplicate assignment、cross-branch assignment、
  top-level assignment conflict 和 bad condition。
- CLI JSON golden 覆盖至少一个 else branch diagnostic。
- 不引入完整 control-flow dataflow analysis。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
```

### P7B-03 接入 SystemVerilog emitter 和 formatter（已完成）

范围：

- emitter 将 one-level `when else` lower 为 reset-else 分支中的
  `if (...) begin ... end else begin ... end`。
- formatter 输出 canonical one-level `when ... else ...` block。
- 不支持 `else if` pretty-printing；后续 parser sugar 进入后仍输出 canonical nested form。

验收：

- 新增 `tests/golden/*.sv` 和 `tests/golden/format_*.rvl`。
- CLI `emit-sv` 和 `format` tests 覆盖新示例。
- `make validate` 通过。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-format
cargo test -p ravel-cli --test cli
make validate
```

### P7B-04 升级状态文档和 benchmark graduation matrix（已完成）

范围：

- 在 `docs/project_status_zh.md`、`PROJECT_MANIFEST.json`、
  `docs/expression_width_policy_zh.md`、`docs/ready_valid_slice_plan_zh.md` 和
  `docs/diagnostics_coverage_zh.md` 中同步 one-level `when else` current support。
- benchmark graduation criteria 只允许新增明确的 minimal gate，不推广 FSM、pipeline、
  FIFO 或 memory accumulator。

验收：

- 文档不再把 one-level `when else` 写成 unsupported，但仍明确 memory
  full/read-side memory method-call surface 和 advanced `match` unsupported。
- `FILE_LIST.json` 与新增示例/golden 同步。

验证：

```bash
uv run python -m unittest discover -s tests/python
make validate
```

## Phase 7C：Nested `when` 后续切片

### P7C-01 冻结 nested `when` 语义（已完成）

范围：

- 在 `docs/seq_control_flow_semantics_zh.md` 记录 nested `when` 在 P7C-02 落地前
  仍不是 current support。
- nested `when` 只允许出现在 `seq` reset-else 分支内；每层 condition 复用当前
  `RVL0310` bool/one-bit condition policy。
- 第一版 nested `when` 只要求 ordinary seq assignment；sync memory operation
  是否纳入 P7C-02 必须由对应 owner tests 决定。
- assignment ownership 使用保守策略：同一路径、parent/child、sibling nested
  control nodes 对同一 register 的 assignment 都报告 `RVL0305`；只有同一个
  `when else` 的 true/else branch 继续享有互斥 owner。
- formatter/emitter 必须直接保留显式 block nesting，不把 nested `when` 重写为
  `&&` condition。

验收：

- 设计记录明确 reset interaction、condition policy、assignment ownership、
  memory operation boundary、formatter policy 和 SV lowering target。
- depth-limit diagnostic 在实现前继续保持；P7C-02 完成后该 fixture
  改为 deeper-than-supported diagnostic，P7C-04 自然递归切片完成后退休。
- 不修改 parser/checker/emitter 行为。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P7C-02 实现 nested `when` 最小垂直切片（已完成）

范围：

- 该切片当时只支持 `seq` 内单层 nested `when`；P7C-04 已升级为自然递归
  ordinary assignment 子集。
- 支持 ordinary seq assignments；sync memory operations 初始继续保持 one-level
  `when` / `when else` 能力，后续如要放入 nested branch 需要补齐 ownership tests。
- 不实现 `match` 或 FSM lowering。

验收：

- parser/checker/emitter/formatter/golden tests 成套落地。
- unsupported diagnostics 更新后仍覆盖剩余 unsupported control-flow forms。
- deeper-than-supported fixture 已在 P7C-04 自然递归切片中退休。

验证：

```bash
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-emit-sv
cargo test -p ravel-format
cargo test -p ravel-cli --test cli
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P7C-03 定义 recursive nested `when` graduation criteria（已完成）

范围：

- 决定是否从当时的单层 nested `when` 升级到有限深度 N 或自然递归。
- 决定 nested branch 是否纳入 sync memory read/write owner tests。
- 明确 depth-limit diagnostic 在任意深度支持后是否保留给 malformed deeper forms，
  或从 diagnostics taxonomy 中退休。
- 在 `docs/seq_control_flow_semantics_zh.md` 记录 depth policy、branch statement
  policy、ownership policy、diagnostic policy 和 formatting policy 的后续决策入口。

验收：

- 新增设计记录，不修改 parser/checker/emitter 行为。
- 当前 `examples/nested_seq_when.rvl` pass gate 和 deeper unsupported fixture 均保持。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P7C-04 实现 recursive nested `when` 后续切片（已完成）

范围：

- P7C-03 决策选择自然递归 ordinary assignment 子集。
- depth-limit parser fixture 已退休；current parser taxonomy 不再登记 nested
  `when` 深度限制 diagnostic。
- core-style sync memory read/write 已在 P7C-05 通过 checker/emitter/golden tests
  进入 nested branch current support。

验收：

- parser/checker/emitter/formatter/CLI/golden tests 成套落地。
- `make validate` 通过。
- 不升级 `match`、FSM、pipeline 或 FIFO。

验证：

```bash
cargo test -p ravel-parser nested_seq_when
cargo test -p ravel-check nested_seq_when
cargo test -p ravel-cli --test cli nested_seq_when
make validate
```

### P7C-05 实现 nested sync memory 后续切片（已完成）

范围：

- 在自然递归 nested `when` branch 内接受 core-style
  `write ram[addr] := data when en;` 和 `read ram[addr] -> reg;`。
- 复用现有 `RVL0801`-`RVL0807` sync memory diagnostics 和 conservative owner
  rules。
- 不实现 full/read-side memory method-call surface、ready/valid memory integration、FIFO 或
  pipeline scheduling。

验收：

- `examples/nested_sync_memory.rvl` 拥有 `check`、`ast-json`、`format` 和
  `emit-sv` goldens。
- checker unit tests 覆盖 accepted nested memory operations 和 parent/child
  duplicate memory owner conflict。
- `make validate` 通过。

验证：

```bash
cargo test -p ravel-parser nested_seq_when_memory
cargo test -p ravel-check nested_seq_when_memory
cargo test -p ravel-cli --test cli nested_sync_memory
make validate
```

## Phase 7D：最小 `match` / FSM gates 与 advanced backlog

### P7D-01 定义 `match` 与 FSM graduation criteria（已完成）

范围：

- 明确 `match` 是否仅用于 enum/state dispatch。
- 明确 enum、state register、transition、default branch 和 exhaustiveness 的最小模型。
- 明确与 future CIRCT/MLIR backend 的关系，但不把 CIRCT/MLIR 作为实现依赖。
- 在 `docs/seq_control_flow_semantics_zh.md` 记录 dispatch model、state model、
  transition model、exhaustiveness、lowering 和 graduation tests 的决策入口。

验收：

- `RVL0007` 在 parser skeleton 前保持 unsupported diagnostic；parser skeleton
  落地后保留给 malformed/unsupported match syntax。历史上的 well-formed
  skeleton check-phase 拒绝已被 `fsm_minimal` / `fsm_memory` /
  `fsm_memory_guarded` limited gates 取代。
- FSM examples 只有在 parser/checker/emitter/golden tests 全部落地后才能作为
  limited pass gate；`fsm_minimal` / `fsm_memory` / `fsm_memory_guarded`
  已满足该要求，arbiter-scale
  FSM 仍不满足。
- 不修改 parser/checker/emitter 行为。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P7D-02 冻结最小 `match` / FSM concrete syntax（已完成）

范围：

- 在 `docs/seq_control_flow_semantics_zh.md` 记录 future syntax sketch，不修改
  current grammar。
- 约束第一版 enum/state declaration、sequential `match` 位置、subject、case label、
  default branch、case body 和 lowering boundary。
- 明确 syntax sketch 在实现前不是 canonical profile 默认生成子集，也不是
  current support；实现后仍只把对应 tested examples 升为 limited gates。

验收：

- 文档给出 small FSM syntax sketch；well-formed skeleton parser 落地前保留
  `RVL0007` unsupported behavior，落地后必须用 check-phase diagnostic 明确
  checker/emitter 仍未支持。
- 不修改 parser/checker/emitter 行为。
- 不把 `examples/fsm_arbiter.rvl` 加入 pass gate。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P7D-03 实现最小 `match` / FSM 垂直切片（limited gates 已完成）

范围：

- 只在 P7D-01/P7D-02 的 dispatch/state/exhaustiveness/syntax 决策确认后实施。
- 首个 gate 必须是 small FSM example，不直接使用 `examples/fsm_arbiter.rvl`。
- 不引入 CIRCT/MLIR、Verilator 或 Yosys 必需依赖。
- 不升级 pipeline/FIFO/ready-valid scheduling。
- `examples/fsm_minimal.rvl` 是首个 small FSM limited current gate；
  `examples/fsm_memory.rvl` 是 match branch sync-memory limited current gate；
  `examples/fsm_memory_guarded.rvl` 是 guarded match branch sync-memory limited
  current gate；
  C3 `examples/fsm_arbiter.rvl` 后续已作为 2-request canonical priority
  arbiter limited gate 毕业；generic N-request arbiter 仍是 future target。
- 本条目只覆盖 seed-scale executable gates；compound enum expression、完整
  transition model、arbiter-scale FSM、full/read-side memory method-call surface 和更复杂的
  FSM/memory integration 必须作为后续独立设计和实现切片。

验收：

- parser/checker/emitter/formatter/CLI/golden tests 成套落地。
- diagnostics matrix 和 prompt contract 同步 `RVL0007` 的保留，以及 `RVL0309`
  的退休。
- `make validate` 通过。

拆分提交顺序：

1. P7D-03a：Enum declaration AST/parser skeleton（已完成）。
   - 为 module-scope `enum State { ... }` 增加 AST 表示、parser unit tests 和
     `ast-json` visibility。
   - checker/emitter 不把 enum 当作可综合能力；如果只完成 parser skeleton，
     文档必须明确它类似 `assert` skeleton，不代表 FSM support。
   - `RVL0008` 现在保留给 top-level enum declaration；module-scope enum
     declaration skeleton 已进入 AST/parser/formatter，但不包含 checker enum/state
     semantics 或 SV enum lowering。该拒绝路径已在 P7D-03e 最小版本中删除。
   - 验证：`cargo test -p ravel-parser`、
     `cargo test -p ravel-cli --test cli`、
     `cargo test -p ravel-cli --test diagnostics_json`。

2. P7D-03b：Enum/state checker semantics（limited checks 已完成）。
   - 检查 duplicate enum、duplicate variant、unknown state type、reset variant
     不存在已完成，覆盖 `RVL0101` / `RVL0103` / `RVL0104`。
   - direct state register assignment compatibility、direct RHS enum literal typing
     和 variant reference suppression 已完成，覆盖 `RVL0105`。
   - compound enum expression 和 full FSM transition semantics 明确留作后续
     advanced FSM work，不阻塞 `fsm_minimal` / `fsm_memory` /
     `fsm_memory_guarded` limited gates。
   - parsed `match` skeleton 已进入 P7D-03c；`examples/fsm_minimal.rvl` 已在
     P7D-03e 最小版本中毕业为 limited gate，`examples/fsm_memory.rvl` 已作为
     match branch sync-memory limited gate，`examples/fsm_memory_guarded.rvl`
     已作为 guarded match branch sync-memory limited gate。
   - 新增 checker code 前必须同步 diagnostics matrix、prompt contract、
     invalid fixtures 和 CLI JSON goldens。
   - 验证：`cargo test -p ravel-check`、
     `cargo test -p ravel-cli --test diagnostics_json`。

3. P7D-03c：Sequential `match` AST/parser surface（已完成）。
   - 只接受 P7D-02 冻结的 `seq` reset-else 分支内 `match state { ... }`
     形态、case label、`default` 和现有 seq branch statements。
   - `RVL0007` 已收窄为 malformed/unsupported match syntax；well-formed parsed
     skeleton 的普通 branch assignment 已进入最小 FSM gate，含 sync-memory
     operations 的 parsed match 已进入 `examples/fsm_memory.rvl` limited gate。
   - 验证：`cargo test -p ravel-parser`、
     `cargo test -p ravel-cli --test diagnostics_json`。

4. P7D-03d：`match` / FSM checker semantics（limited checks 已完成）。
   - subject 必须是 enum/state register、case label 必须存在且不重复、duplicate
     `default` diagnostics、无 `default` 时覆盖所有 enum variants 已作为 P7D-03d
     前两小步完成，覆盖 `RVL0311`-`RVL0314`。
   - branch 内普通 assignment target / RHS / direct enum assignment compatibility 已复用
     现有 seq 和 enum diagnostics；branch-local assignment ownership 已复用 `RVL0305`
     并把不同 match arms 视作互斥 owner；branch 内 direct / guarded sync-memory
      diagnostics 已复用 `RVL0802`-`RVL0807`；普通 branch assignment 和 direct
      sync-memory branch operation 的结构合法 `match` 已进入 executable minimal
      FSM gates；guarded match branch sync-memory operation 已由
      `examples/fsm_memory_guarded.rvl` 锁定。完整 state transition model 留作
      后续 advanced FSM work。
   - 不引入 full control-flow dataflow、pipeline/FIFO scheduling 或 memory method
     surface。
   - 验证：`cargo test -p ravel-check`、
     `cargo test -p ravel-cli --test diagnostics_json`。

5. P7D-03e：SystemVerilog emitter 和 formatter（最小版本已完成）。
   - formatter 输出 canonical enum/match block。
   - emitter 将最小 FSM lower 为 enum/localparam + `case` 或等价 seed-scale SV；
     不依赖 CIRCT/MLIR、Verilator 或 Yosys。
   - enum-skeleton `RVL0901` 拒绝路径已删除；`RVL0309` 已在 match branch
     sync-memory lowering gate 完成后退休。
   - 已新增 `tests/golden/fsm_minimal.sv` / `format_fsm_minimal.rvl`、
     `tests/golden/fsm_memory.sv` / `format_fsm_memory.rvl` 和
     `tests/golden/fsm_memory_guarded.sv` / `format_fsm_memory_guarded.rvl`，并把
     `examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl`、
     `examples/fsm_memory_guarded.rvl` 从 advanced target 升为 limited current
     gates。
   - 验证：`cargo test -p ravel-format`、
     `cargo test -p ravel-emit-sv`、
     `cargo test -p ravel-cli --test cli`。

6. P7D-03f：Graduation and status update（最小版本已完成）。
   - 已更新 `examples/status.json`、`PROJECT_MANIFEST.json`、`README.md`、
     `docs/project_status_zh.md`、`tests/README.md` 和 `FILE_LIST.json`。
   - `examples/fsm_arbiter.rvl` 后续只以 2-request canonical priority
     arbiter 形式毕业；不能随 `fsm_minimal` / `fsm_memory` /
     `fsm_memory_guarded` 自动夸大为 generic N-request arbiter。
   - 最终验证必须运行 `make validate`；如记录到 `VALIDATION.md`，需写明 host
     或 container 环境。

## Validation Policy

Docs-only backlog updates:

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

Parser/checker/emitter behavior updates must add owner tests and run the relevant
commands listed above. Any feature graduation commit should finish with:

```bash
make validate
```
