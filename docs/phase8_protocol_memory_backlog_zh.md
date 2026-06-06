# RavelHDL Phase 8 Protocol / Memory / Advanced FSM Backlog

更新时间：2026-06-04。

本文记录 Phase 8 对 protocol / memory / advanced FSM 顶层 examples 的拆分。
其中 `ready_valid_pipeline.rvl`、`sync_fifo.rvl`、C3 canonical
`fsm_arbiter.rvl` 和 D4 `memory_accumulator.rvl` 已以 limited scope 毕业。
后续 full pipeline / arbitrary-depth FIFO 继续拆成 issue-sized tasks：

- full multi-stage pipeline（`examples/ready_valid_pipeline.rvl` 之外的 future surface）
- full arbitrary-depth FIFO（`examples/sync_fifo.rvl` 之外的 future surface）
- full/generic memory accumulator beyond `examples/memory_accumulator.rvl`
- generic N-request arbiter beyond `examples/fsm_arbiter.rvl`

权威状态仍以 `docs/project_status_zh.md`、`PROJECT_MANIFEST.json`、
`examples/status.json` 和实际 CLI/tests 为准。本文件只描述后续工作，不把
advanced examples 提升为当前支持能力。

## Entry Criteria

进入本 backlog 前必须保持：

- `make validate` 和 `make docker-validate` 在当前 baseline 通过；
- `examples/status.json` 把 `ready_valid_pipeline.rvl`、`sync_fifo.rvl`、
  C3 canonical `fsm_arbiter.rvl` 和 D4 `memory_accumulator.rvl` 标为 limited
  gates；small
  register-slice / fixed-depth / 2-request gates 不自动毕业 full FIFO、full
  pipeline 或 generic N-request arbiter；
- current limited gates 的 check / emit-sv / format / ast-json / diagnostics
  goldens 继续从 `examples/status.json` 派生；
- 不引入 CIRCT/MLIR、Verilator 或 Yosys 作为必需 gate；
- 不把真实 LLM provider 接入和 protocol/memory/FSM 语义混在同一个提交中。

## Non-Goals

- 不把单级 `examples/ready_valid_pipeline.rvl` 夸大为 full pipeline support。
- 不把固定深度 `examples/sync_fifo.rvl` 夸大为 full FIFO support。
- 不把 D4 `examples/memory_accumulator.rvl` 夸大为 expression-level read、
  ready-valid memory integration 或 full/generic accumulator support。
- 不把 C3 `examples/fsm_arbiter.rvl` 夸大为 generic N-request arbiter support。
- 不在第一批切片中实现 scheduling/liveness/QoR 分析。
- 不把 memory method-call surface 和 core-style sync memory surface 混成同一变更。

## Phase 8R：Graduation Planning

### P8R-01 建立 Phase 8 advanced-target backlog（已完成）

范围：

- 新增本 backlog，显式列出剩余 advanced top-level examples。
- 把 pipeline、FIFO、memory accumulator 和 arbiter-scale FSM 拆成后续
  issue-sized tasks。
- 同步 repo-local backlog 结构测试，使本文件也受 reviewable shape 约束。
- 不修改 parser、checker、formatter、emitter、examples/status 或 golden payload。

验收：

- 后续 advanced-target 工作有可引用的 Phase 8 任务边界。
- 本文件中的 issue entries 包含 `范围：`、`验收：` 和 `验证：`。
- validation command blocks 不引入 CIRCT/MLIR、Verilator 或 Yosys 必需 gate。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

### P8R-02 冻结 ready/valid pipeline primitive 切片（已完成）

范围：

- 只设计第一个 pipeline-related vertical slice，例如 parser-only `pipeline`
  skeleton 或单一 stage metadata preservation。
- 明确是否允许 stage-local temporaries、stage valid tracking、ready propagation 和
  reset interaction。
- 明确 `valid(s2)`、registered backpressure 和 initiation interval 不进入第一切片。
- 不修改 compiler 行为；实现必须另开 P8E 条目。

验收：

- 有明确 grammar / AST / checker / emitter / formatter / CLI/golden checklist。
- v0.4 已将 `examples/ready_valid_pipeline.rvl` 作为单级 explicit-register
  limited gate 毕业；full pipeline syntax 仍需单独 checklist。
- 第一实现切片小到一个 PR 可 review，且不会自动毕业 FIFO。
- `docs/ready_valid_pipeline_slice_plan_zh.md` 记录 first diagnostic slice、
  later vertical checklist、non-goals 和 graduation rule。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P8R-03 冻结 FIFO / registered buffer 切片顺序（已完成）

范围：

- 拆分 `examples/sync_fifo.rvl` 的阻塞点：`param` declaration、parameterized
  memory depth、two-port memory、ready/valid buffering、method-call memory surface。
- 决定第一个可交付切片是 `param` skeleton、single-entry buffer，还是
  ready/valid register slice。
- 明确 multi-port memory 和 full FIFO correctness 不进入第一切片。
- 不修改 compiler 行为；实现必须另开 P8E 条目。

验收：

- FIFO 后续实现顺序不依赖一次性支持 full/arbitrary-depth FIFO。
- `examples/sync_fifo.rvl` 后续已作为 fixed-depth limited gate 进入 current
  pass gate；full FIFO 仍需独立 graduation。
- 每个后续实现条目都能绑定单独 diagnostics/golden tests。
- `docs/ready_valid_fifo_slice_plan_zh.md` 记录 first implementation slice、
  follow-up order、non-goals 和 graduation rule。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P8R-04 冻结 memory method-call surface 切片（已完成）

范围：

- 明确 `ram.read(addr)` / `ram.write(addr, data)` 是否作为 core-style
  read/write syntax 的 frontend sugar。
- 决定 read latency、read target、write enable、address width 和 data width 如何复用
  `RVL0801`-`RVL0807`。
- 明确 `examples/memory_accumulator.rvl` 中的 expression-level read 与 sequential
  read target 不是同一小切片。
- 不修改 compiler 行为；实现必须另开 P8E 条目。

验收：

- memory method-call 后续设计不会绕过当前 sync memory checker policy。
- `examples/memory_accumulator.rvl` 的 D4 current pass gate 不会扩大为
  expression-level read 或 ready-valid memory integration。
- 第一实现切片不同时引入 full/generic memory accumulator scheduling。
- `docs/memory_method_call_slice_plan_zh.md` 记录 statement-level write sugar、
  expression-level read non-goal、first diagnostic slice 和 graduation rule。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P8R-05 冻结 arbiter-scale FSM expression boundary（已完成）

范围：

- 拆分 `examples/fsm_arbiter.rvl` 的阻塞点：enum declaration、compound enum
  expression typing、multi-line ternary parsing、assert policy 和 grant mutual
  exclusion semantics。
- 决定是否先支持 enum-valued ternary expression，还是要求显式 `match` gate。
- 明确 `assert never` 仍不是 formal lowering gate，除非有单独 diagnostics/emitter
  policy。
- 不修改 compiler 行为；实现必须另开 P8E 条目。

验收：

- arbiter-scale FSM 不会因为 minimal FSM gates 已存在而自动毕业。
- 后续 enum-expression 支持有独立 parser/checker/emitter/golden tests。
- assertion policy 不与 FSM expression work 混在同一提交。
- `docs/arbiter_fsm_slice_plan_zh.md` 记录 explicit-match first path、
  enum-valued ternary boundary、assertion boundary 和 graduation rule。

验证：

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```

### P8R-06 冻结 single-entry ready/valid register slice 边界（已完成）

范围：

- 明确 FIFO 前的第一个 protocol implementation candidate 是 single-entry
  ready/valid register slice，而不是 full `examples/sync_fifo.rvl`。
- 记录该 slice 的最小 state：valid/full bit、data register、ready propagation
  和 accept/consume update。
- 明确当前最大阻塞点是 guarded sequential assignments 对同一 register 的
  ownership / merge policy，而不是 stream field flattening。
- 不修改 compiler 行为，不新增 example，不把 register slice 或 FIFO 写成
  current support。

验收：

- `docs/ready_valid_fifo_slice_plan_zh.md` 有 single-entry register slice 决策、
  non-goals、主要阻塞点和 future gate checklist；后续 P8E-10 已把该小 slice
  作为 limited current gate 落地。
- v0.4 后续只毕业 fixed-depth `examples/sync_fifo.rvl`；larger FIFO 仍需单独
  grammar/parser/checker/emitter/formatter/CLI/golden/docs。
- 后续 larger FIFO 实现必须单独补齐 grammar/parser/checker/emitter/formatter/CLI/golden/docs。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### P8R-07 冻结 guarded same-register assignment policy（已完成）

范围：

- 明确当前 checker 只在同一个 supported `when else` 节点内承认 true/else
  branch mutual exclusion。
- 冻结 first ready/valid register-slice implementation route：保持每个 register
  在一个 `seq` block 中只有一个 canonical next-state assignment。
- 明确 sibling guarded assignments 的 same-register branch merge analysis 不进入
  第一个 register-slice gate。
- 不修改 checker、parser、emitter、formatter、examples/status 或 golden payload。

验收：

- `docs/seq_control_flow_semantics_zh.md` 记录 canonical single-assignment route
  和 future branch merge policy checklist。
- `docs/ready_valid_fifo_slice_plan_zh.md` 指向该 policy，避免直接把 multiple
  guarded assignments 用作 first register-slice gate。
- 当前 `RVL0305` duplicate-owner 行为保持不变。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### P8R-08 冻结 post-register-slice advanced-target 顺序（已完成）

范围：

- 在 P8E-10 single-entry register slice gate 完成后，重新冻结后续
  advanced-target 顺序，避免把该小 slice 误解为 FIFO、pipeline 或 memory
  accumulator 的毕业条件。
- 明确下一批 work items 应先处理 design-freeze 和 diagnostics/golden boundary，
  而不是直接把 full advanced examples 变成 pass gates。
- 固定 FIFO / memory / arbiter 的最小后续顺序：先做 fixed-depth single-port
  FIFO-like buffer design，随后再单独设计 two-port memory、expression-level
  memory read latency 和 compact arbiter expression。
- 不新增 compiler behavior，不新增 example，不修改 `examples/status.json`。

验收：

- `docs/ready_valid_fifo_slice_plan_zh.md` 说明 register-slice 之后仍必须先走
  small FIFO-like buffer / two-port memory / full FIFO review 的分步路线。
- `docs/project_status_zh.md` 的 open-source readiness checklist 记录 Phase 8
  post-register-slice order 已冻结，且 advanced examples 仍不是 current gates。
- 本 backlog 保持 issue-sized task 结构，并继续禁止 CIRCT/MLIR、Verilator 或
  Yosys 作为必需 validation gate。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

### P8R-09 冻结 fixed-depth FIFO-like buffer first gate（已完成）

范围：

- 定义 P8E-10 之后第一个 FIFO-adjacent implementation candidate：fixed-depth
  FIFO-like buffer，但只作为 small registered-buffer gate，不作为 full FIFO。
- 约束该 gate 使用现有 language surface：ready/valid stream fields、ordinary
  registers、supported ternary / boolean / comparison expressions 和 canonical
  single-assignment next-state logic。
- 明确 first gate 不使用 `memory`、two-port RAM、arrays、pipeline/stage syntax、
  same-register branch merge analysis、liveness proof 或 QoR scheduling。
- 冻结验收资产：一个 small future fixture、check / ast-json / format / emit-sv
  goldens、status/doc sync 和 diagnostics boundary；实现必须单独提交。

验收：

- `docs/ready_valid_fifo_slice_plan_zh.md` 有 fixed-depth FIFO-like first gate 的
  state model、non-goals、expected tests 和 graduation boundary。
- 当时 fixed-depth small gate 不自动允许 `ports=2` 或 expression-level memory
  read；v0.4 后续只毕业 fixed-depth `sync_fifo.rvl`，full FIFO 仍是 future。
- 后续 P8E-11 已作为独立 implementation issue 落地，未同时设计 two-port memory
  或 full FIFO correctness。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

### P8R-10 冻结 two-port sync memory first gate（已完成）

范围：

- 冻结 `ports=2` 的第一个 memory implementation candidate，作为 sync memory
  checker/emitter slice，而不是 FIFO graduation。
- 约束 first gate 继续使用 core-style sequential memory syntax：最多一个 write
  operation 和一个 read operation；read latency 仍为 1；read target 仍必须是
  register。
- 明确 collision policy、operation ownership、SV lowering 和 diagnostics 必须先
  文档化并测试；不支持 expression-level `read` method、dual-write、dual-read、
  arbitrary port counts 或 vendor-specific RAM inference。
- 不新增 compiler behavior，不修改 advanced examples 的 current status。

验收：

- `docs/ready_valid_fifo_slice_plan_zh.md` 有 two-port memory first gate 的
  port-count、operation、collision、diagnostics 和 non-goals 边界。
- 后续 implementation issue 可以独立覆盖 checker/emitter/golden tests，不需要
  同时支持 `data.read(...)` 或 full FIFO。
- 当时 `examples/sync_fifo.rvl` 先留在 diagnostics/golden contract 中；v0.4
  后续毕业 fixed-depth gate，read-side method surface 和 full FIFO semantics
  仍需后续实现。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

### P8R-11 冻结 expression-level memory read latency boundary（已完成）

范围：

- 冻结 expression-level `memory.read(addr)` 的后续边界：它不是 statement-level
  `.write` sugar 的对称小改动，而是 read latency / target register / dataflow
  语义问题。
- 明确 current supported surface 仍是 core-style `read memory[addr] -> reg;`；
  RHS method-call expression 继续由 checker unsupported diagnostic 保护。
- 要求任何 future read-method implementation 先定义 latency model、目标寄存器、
  formatter canonicalization、SV lowering 和 invalid-input diagnostics。
- 不新增 compiler behavior，不修改 `examples/memory_accumulator.rvl` 或
  `examples/sync_fifo.rvl` 的 current status。

验收：

- `docs/memory_method_call_slice_plan_zh.md` 明确 expression-level read 的
  latency/target boundary、first acceptable route 和 non-goals。
- D4 memory accumulator 已是 limited current gate；`ram.read(...)` 不能被写成
  current expression support 或 full accumulator scheduling support。
- 后续 implementation issue 可以先做 diagnostics refinement 或 explicit-latency
  design，不需要同时支持 accumulator/FIFO。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

### P8R-12 冻结 compact arbiter expression boundary（已完成）

范围：

- 冻结 `examples/fsm_arbiter.rvl` 中 compact chained ternary transition 的后续
  boundary；它不是 minimal `match` / FSM gates 的自然延伸。
- 明确该 surface 至少依赖 multi-line expression parsing、enum declaration /
  state type policy、enum comparison + enum-valued ternary composition、formatter
  reflow policy 和 exact SV lowering。
- 保持 first arbiter implementation route 优先使用 explicit `match` seed，而不是
  直接毕业现有 compact arbiter example。
- 不新增 compiler behavior，不改变 assertion skeleton policy。

验收：

- `docs/arbiter_fsm_slice_plan_zh.md` 明确 compact expression 的 parser/checker/
  formatter/emitter/assertion boundary 和 required tests。
- minimal FSM gates 与 arbiter-scale FSM target 继续分离；`examples/fsm_arbiter.rvl`
  仍是 advanced design target。
- 后续 implementation issue 可以先做 explicit-match arbiter small gate 或
  expression parser slice，两者不混在同一提交。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog tests.python.test_file_list
git diff --check
```

## Phase 8E：Implementation Candidates

### P8E-01 增加 module-scope `param` declaration skeleton（已完成）

范围：

- 为 `param NAME: type = literal;` 增加 parser/AST/formatter skeleton。
- 该切片当时不把 params 注册为 RHS symbols，也不做 constant evaluator。
- 不把 parameterized memory depth、FIFO 或 `examples/sync_fifo.rvl` 毕业为 gate。

验收：

- parser unit tests 覆盖 module-scope param declaration。
- parser 这个历史切片当时拒绝 expression-valued param value，并且仅接受
  decimal literal；后续参数切片已扩展到 limited `const_expr`。
- formatter crate-local test 覆盖 canonical param declaration 输出。
- 该历史切片当时没有改变 `examples/status.json`；`sync_fifo.rvl` 的 diagnostic
  已越过 `param DEPTH` 阻塞并推进到 parameterized/two-port memory declaration。

验证：

```bash
cargo test -p ravel-parser parses_module_scope_param_decl_skeleton
cargo test -p ravel-parser rejects_expression_valued_param_decl_skeleton
cargo test -p ravel-format formats_param_declaration_skeleton
cargo test -p ravel-cli --test diagnostics_json unsupported_method_call_json_preserves_assignment_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P8E-02 增加 memory method-call statement unsupported diagnostics（已完成）

范围：

- 对 statement-level memory method call 提供稳定 unsupported diagnostics，而不是
  泛化 bad-line parse error。后续 P8E-07 已把 `.write(addr, data)` 升级为
  supported sugar；当前 unsupported fixture 保留在 statement-level `.read(...)`。
- 不实现 method-call memory semantics，不改变 core-style `write ram[addr]`
  支持能力。
- 不把 FIFO 或 memory accumulator 毕业为 gate。

验收：

- invalid fixture 和 JSON golden 锁定 statement-level method-call unsupported code
  `RVL0010`，当前使用 `.read(...)` statement 形态。
- diagnostics matrix 和 prompt contract 同步。
- existing `RVL0605` RHS method-call diagnostic 边界保持清晰。

验证：

```bash
cargo test -p ravel-parser reports_unsupported_memory_method_call_statement
cargo test -p ravel-cli --test diagnostics_json unsupported_memory_method_statement_reports_parse_diagnostic
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P8E-03 增加 enum-valued ternary expression typing slice（已完成）

范围：

- 在 parsed expression checker 中支持 enum register assignment target 下同一
  enum type 的 ternary branches。
- 不支持 multi-line ternary parsing、不支持 arbitrary FSM transition analysis、不支持
  `assert never` formal lowering。
- 不把 `examples/fsm_arbiter.rvl` 毕业为 gate，除非后续 parser/emitter/golden
  条件也满足。

验收：

- checker unit tests 覆盖 enum-valued ternary accepted 和 branch mismatch errors。
- emitter 对 enum-valued ternary assignment target 有 explicit lowering golden。
- project status 仍区分 minimal FSM gates 和 arbiter-scale target。

验证：

```bash
cargo test -p ravel-check accepts_enum_valued_ternary_assignment
cargo test -p ravel-check reports_enum_valued_ternary_branch_mismatch
cargo test -p ravel-emit-sv emits_enum_ternary_lowering_contract
git diff --check
```

### P8E-04 增加 pipeline block unsupported diagnostics（已完成）

范围：

- parser 在 module scope 识别 `pipeline ... {` block header，并返回 dedicated
  `RVL0005` parse diagnostic。
- 更新 `examples/ready_valid_pipeline.rvl` 的 CLI JSON golden payload。
- 同步 diagnostics coverage matrix、prompt contract、ready/valid docs 和 parser/CLI
  owner tests。
- 不接受 pipeline AST，不修改 checker、formatter、emitter 或 examples status。

验收：

- 该历史切片当时保持 `examples/ready_valid_pipeline.rvl` 为 future surface；
  v0.4 后续以 explicit-register rewrite 毕业为 limited gate。
- repair harness 可以区分 unsupported pipeline surface 和 generic bad-line parse error。
- `RVL0005` 纳入 parser diagnostics taxonomy。

验证：

```bash
cargo test -p ravel-parser reports_unsupported_pipeline_syntax_after_stream_ports
cargo test -p ravel-cli --test diagnostics_json unsupported_method_call_json_preserves_assignment_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_issue_backlog
git diff --check
```

### P8E-05 增加 constant-only memory depth param reference（已完成）

范围：

- 允许 `sync_mem` declaration 的 `depth=PARAM` 引用同一 module 内此前声明的
  decimal-literal `param`。
- parser 将该引用解析为 `MemoryDecl.depth` 的 numeric value；checker/emitter
  继续使用现有 single-port sync memory contract。
- 不支持 parameter expression、前向引用、general params as signal symbols、SV
  parameter/localparam emission、two-port memory、FIFO 或 method-call memory
  semantics。
- 该历史切片当时未毕业 `examples/sync_fifo.rvl`；它现在会越过
  `depth=DEPTH`，后续 P8E-07 会越过 `data.write(...)`，P8E-08 会越过
  RHS expression 中的 `DEPTH`，并在 checker phase 首先报告 two-port memory
  `RVL0801`。

验收：

- parser unit tests 覆盖 supported `depth=PARAM` 和 unknown param rejection。
- checker unit test 覆盖 constant-param single-port sync memory no-diagnostics。
- emitter snapshot-like test 覆盖 resolved depth 进入 SystemVerilog array range。
- diagnostics coverage matrix 和 advanced-target golden 同步到新的
  `examples/sync_fifo.rvl` unsupported payload。

验证：

```bash
cargo test -p ravel-parser parses_constant_param_sync_memory_depth
cargo test -p ravel-parser rejects_unknown_param_sync_memory_depth
cargo test -p ravel-check accepts_constant_param_sync_memory_depth
cargo test -p ravel-emit-sv emits_constant_param_sync_memory_depth_contract
cargo test -p ravel-cli --test diagnostics_json unsupported_method_call_json_preserves_assignment_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P8E-06 增加 enum equality/inequality comparison slice（已完成）

范围：

- 支持 enum-typed signal 与同 enum variant 或 same-typed enum signal 的
  `==` / `!=` comparison。
- checker 将该 expression 推导为 one-bit `bit`，可用于 `drive` RHS 和
  sequential `when` condition。
- emitter 将 enum variant lower 为现有 enum localparam label。
- 不支持 relational enum comparison、multi-line chained ternary parsing、完整
  arbiter transition expression、assertion formal lowering 或 `examples/fsm_arbiter.rvl`
  graduation。

验收：

- checker unit tests 覆盖 accepted enum equality/inequality comparison。
- checker unit test 覆盖 unknown enum variant 使用 `RVL0613` 且不额外误报
  `RVL0501`。
- emitter snapshot-like test 覆盖 module-level drive 和 `when` condition 的
  enum comparison lowering。
- project status、canonical profile、expression policy 和 arbiter slice plan 同步。

验证：

```bash
cargo test -p ravel-check accepts_enum_equality_comparison_operands
cargo test -p ravel-check reports_enum_equality_unknown_variant
cargo test -p ravel-emit-sv emits_enum_comparison_lowering_contract
git diff --check
```

### P8E-07 增加 statement-level memory write method sugar（已完成）

范围：

- 支持 `memory_ident.write(addr, data);` statement 出现在 `seq`、supported
  `when` / `match` branch statement context。
- parser 直接 desugar 到现有 `MemoryWrite` AST，不新增 parallel memory op model。
- checker 复用 `RVL0802`-`RVL0807` memory target/address/data/owner policy。
- formatter canonicalizes 为 `write memory[addr] := data;`，emitter 继续使用
  existing memory write lowering。
- 不支持 write enable argument、statement-level read method、expression-level
  `ram.read(addr)`、two-port memory、FIFO 或 memory accumulator。

验收：

- parser unit tests 覆盖 `.write` desugar 和 `.read` unsupported boundary。
- checker unit test 覆盖 `.write` sugar no-diagnostics。
- formatter unit test 覆盖 `.write` sugar canonicalizes to core-style write。
- emitter snapshot-like test 覆盖 `.write` sugar lowers to existing memory write SV。
- 该历史切片当时让 `examples/sync_fifo.rvl` 的 JSON payload 进入 checker
  phase 并首先报告 `ports=2` 的 `RVL0801`；v0.4 后续已毕业 fixed-depth gate。

验证：

```bash
cargo test -p ravel-parser parses_memory_write_method_call_statement_as_core_write
cargo test -p ravel-parser reports_unsupported_memory_method_call_statement
cargo test -p ravel-check accepts_memory_write_method_call_sugar
cargo test -p ravel-format formats_memory_write_method_call_as_core_write
cargo test -p ravel-emit-sv emits_memory_write_method_call_sugar_contract
cargo test -p ravel-cli --test diagnostics_json unsupported_memory_method_statement_reports_parse_diagnostic
cargo test -p ravel-cli --test diagnostics_json unsupported_method_call_json_preserves_assignment_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P8E-08 增加 decimal-literal param RHS reference（已完成）

范围：

- 将 prior module-scope decimal-literal `param` 注册为只读 RHS constant symbol；
  后续切片已扩展到 based/sized literal 和有限 param arithmetic。
- checker 在当前 parsed RHS expression slice 中允许 param reference，并在
  comparison expression 中复用 existing unsigned contextual integer literal fit checks。
- 该历史切片中的 emitter 将 RHS param ident lower 为 decimal literal，不生成
  SystemVerilog `parameter` / `localparam`；后续 current gate 已改为生成
  module-local `localparam`，并支持 same-file scalar child override 的
  `parameter` / `#(...)` binding。
- 不支持 parameter expression、前向引用、完整 constant propagation、
  FIFO lowering 或 two-port memory。

验收：

- checker unit test 覆盖 accepted decimal-param comparison。
- checker unit test 覆盖 decimal-param comparison overflow 使用 `RVL0610`。
- emitter snapshot-like test 覆盖 param RHS lower 为 literal。
- 该历史 unsupported JSON payload 不再包含 `DEPTH` undeclared diagnostic；
  当时首先报告 `ports=2` 的 `RVL0801`，并继续报告
  expression-level `data.read(...)` 的 `RVL0605`。

验证：

```bash
cargo test -p ravel-check accepts_decimal_param_rhs_comparison
cargo test -p ravel-check reports_decimal_param_rhs_comparison_overflow
cargo test -p ravel-emit-sv emits_decimal_param_rhs_as_literal_contract
cargo test -p ravel-cli --test diagnostics_json unsupported_method_call_json_preserves_assignment_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P8E-09 固化 param read-only target diagnostics（已完成）

范围：

- 增加 invalid fixtures 覆盖 module-scope `drive DEPTH = ...`、`comb` 中
  `DEPTH = ...` 和 `seq` 中 `DEPTH := ...`。
- checker 对 `seq` 赋值到 param 返回专用 `RVL0303` message，而不是泛化
  “not a register”。
- CLI JSON goldens、diagnostics matrix 和 tests README 同步 param read-only
  边界。
- 不修改 param RHS read semantics，不实现完整 constant evaluator 或
  SystemVerilog `parameter` / `localparam` emission。

验收：

- `RVL0204` 覆盖 `drive` 到 read-only param。
- `RVL0303` 覆盖 `seq` 赋值到 read-only param。
- `RVL0402` 覆盖 `comb` 赋值到 read-only param。
- 新增 fixtures/goldens 被 `check_json_matches_golden_payloads` 和
  diagnostics coverage matrix consistency tests 覆盖。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json drive_target_diagnostics_json_preserve_assignment_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json bad_reg_assignment_json_preserves_source_span
cargo test -p ravel-cli --test diagnostics_json comb_target_diagnostics_json_preserve_assignment_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

### P8E-10 增加 single-entry ready/valid register slice gate（已完成）

范围：

- 新增 `examples/ready_valid_register_slice.rvl`，使用现有 stream fields、
  limited `wire` / `comb`、ternary expressions 和 canonical single-assignment
  sequential next-state logic。
- 新增 check JSON、AST JSON、format 和 SystemVerilog goldens。
- 更新 `examples/status.json`、`PROJECT_MANIFEST.json`、`Makefile`、project
  status、ready/valid/FIFO slice docs 和 tests docs。
- 不实现 pipeline/stage syntax、FIFO/memory coupling、multi-entry buffering、
  same-register branch merge analysis 或 liveness checking。

验收：

- `cargo run -p ravel-cli -- check examples/ready_valid_register_slice.rvl` 通过。
- `emit-sv`、`ast-json` 和 `format` goldens 进入 current-gate dynamic tests。
- `make validate` 包含该 example 的 `check` 和 `emit-sv` gate。
- `examples/sync_fifo.rvl` 后续已在 v0.4 作为 fixed-depth limited gate 毕业。

验证：

```bash
cargo test -p ravel-cli --test cli ravel_check_current_gate_examples_return_ok
cargo test -p ravel-cli --test cli emit_sv_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli ast_json_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli format_current_gate_examples_match_goldens
uv run python -m unittest tests.python.test_example_status tests.python.test_project_manifest tests.python.test_project_status tests.python.test_readme_status tests.python.test_validation_doc tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

### P8E-11 增加 two-slot ready/valid registered buffer gate（已完成）

范围：

- 新增 `examples/ready_valid_two_slot_buffer.rvl`，使用现有 stream fields、
  limited `wire` / `comb`、comparison / ternary / boolean / simple arithmetic
  expressions、显式 occupancy/payload registers 和 canonical single-assignment
  sequential next-state logic。
- 新增 check JSON、AST JSON、format 和 SystemVerilog goldens。
- 更新 `examples/status.json`、`PROJECT_MANIFEST.json`、`Makefile`、project
  status、ready/valid/FIFO slice docs、benchmark graduation docs 和 tests docs。
- 不实现 memory-backed FIFO、two-port RAM、array syntax、pipeline/stage syntax、
  same-register branch merge analysis、liveness proof 或 QoR scheduling。

验收：

- `cargo run -p ravel-cli -- check examples/ready_valid_two_slot_buffer.rvl` 通过。
- `emit-sv`、`ast-json` 和 `format` goldens 进入 current-gate dynamic tests。
- `make validate` 包含该 example 的 `check` 和 `emit-sv` gate。
- `examples/sync_fifo.rvl` 后续已在 v0.4 作为 fixed-depth limited gate 毕业。

验证：

```bash
cargo test -p ravel-cli --test cli ravel_check_current_gate_examples_return_ok
cargo test -p ravel-cli --test cli emit_sv_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli ast_json_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli format_current_gate_examples_match_goldens
uv run python -m unittest tests.python.test_example_status tests.python.test_project_manifest tests.python.test_project_status tests.python.test_readme_status tests.python.test_validation_doc tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

## Parking Lot

以下仍然不是 Phase 8 first slices：

- full ready/valid pipeline scheduling；
- full FIFO correctness/liveness proof；
- multi-port memory and vendor-specific RAM inference;
- memory accumulator with expression-level read latency modeling;
- arbiter-scale FSM graduation as a single commit;
- Verilator/Yosys simulation gates;
- CIRCT/MLIR backend;
- real model client integration.
