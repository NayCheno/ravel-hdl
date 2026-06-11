# RavelHDL Phase 4+ Backlog

更新时间：2026-06-03。

本文件把 `docs/04_implementation_plan_rust_zh.md` 中 Phase 4 之后的方向拆成 issue-sized tasks。它延续 Phase 0 的工程原则：小切片、可验证、一个语义边界一个提交，不把 advanced examples 宣称为当前能力。

## 进入条件

- Phase 1-3 immediate backlog 已完成。
- `make validate` 与 `make docker-validate` 在当前基线通过。
- `docs/project_status_zh.md` 仍是当前能力清单；本文件只描述下一阶段工作，不提升能力声明。

## 非目标

- 不在 Phase 4 引入 ready/valid、sync memory、pipeline/QoR hints。
- 不在 Phase 4 引入 CIRCT/MLIR、Verilator、Yosys 必需依赖。
- 不把 formatter 当作语义检查替代品；checker 仍是可信边界。
- 不新增大量 wrapper scripts 或 Makefile targets。

## Phase 4：Formatter / Canonicalizer

### P4-01 定义 canonical source formatting contract（已完成）

范围：

- 记录 canonical source 的 item 顺序、缩进、空行、port/reg/wire/comb/seq/drive/assert 排列。
- 明确 raw RHS 表达式保持原文，不做表达式重排。
- 明确 formatter 不改变语义，不修复 diagnostics。

验收：

- 文档包含 counter-class subset 和 limited `wire` / `comb` / `assert` 的格式例子。
- 文档明确 advanced examples 不是 formatter gate。
- `docs/formatting_contract_zh.md` 记录 canonical source 的 category 顺序、raw RHS 策略和非目标。

验证：

```bash
git diff --check
```

### P4-02 决定 formatter crate/API 边界（已完成）

范围：

- 决定是否新增 `ravel-format` crate，或先在现有 crate 内放置 formatter。
- 如果新增 crate，同步 README、architecture、Cargo workspace 和 FILE_LIST。
- 公共 API 先保持最小：AST module -> canonical source string。

验收：

- crate/API 边界与现有 `ravel-ast`、`ravel-parser`、`ravel-cli` 分层一致。
- 没有引入 CLI 行为变化。
- 架构决策记录在 `docs/02_rust_compiler_architecture_zh.md`：实现使用独立 `ravel-format` crate，初始 API 为 AST module -> canonical source string。

验证：

```bash
cargo fmt --all --check
cargo test --workspace
```

### P4-03 实现 counter-class canonical renderer（已完成）

范围：

- 渲染 `module`、ports、`reg reset`、`seq` 和 `drive`。
- 保留 raw RHS 字符串。
- 增加 `tests/golden/format_counter.rvl` 或 crate-local snapshot 类 golden。

验收：

- `examples/counter.rvl` 格式化输出稳定。
- renderer 单元测试覆盖 counter-class subset。
- `ravel-format::format_module` 已通过 `tests/golden/format_counter.rvl` 锁定 counter-class 输出。

验证：

```bash
cargo test --workspace
```

### P4-04 增加 CLI format preview 命令（已完成）

范围：

- 增加只输出到 stdout 的 `ravel format <file.rvl>` 或等价 preview 命令。
- 不默认写回文件，不新增 Makefile target。
- parse/check 错误仍返回现有 diagnostics 路径。

验收：

- CLI integration test 验证 stdout 与 golden 一致。
- invalid input 不产生格式化输出。
- `ravel format <file.rvl>` 只输出 stdout，不写回文件，也不新增 Makefile target。

验证：

```bash
cargo test -p ravel-cli --test cli
make validate
```

### P4-05 增加 parse-format-parse round-trip test（已完成）

范围：

- 对 counter-class subset 验证 `parse -> format -> parse` 后 AST JSON 等价。
- 先不要求保留注释或原始 whitespace。

验收：

- round-trip 测试覆盖 counter。
- 文档明确 comments preservation 不是 Phase 4 初始目标。
- `ravel-format` crate 已覆盖 `examples/counter.rvl` 的 `parse -> format -> parse` round-trip。

验证：

```bash
cargo test --workspace
```

### P4-06 覆盖 limited `wire` / `comb` / `assert` formatting（已完成）

范围：

- 在 P4-03/P4-04 基础上覆盖 limited `wire` / `comb` / `assert`。
- `assert` 仍只是 parser/comment skeleton，不提升为 formal assertion。

验收：

- limited surface golden 不暗示 width/type checking 或 assertion lowering。
- `tests/golden/format_limited_wire_comb_assert.rvl` 锁定当前 limited surface 的 canonical source 输出。

验证：

```bash
cargo test --workspace
make validate
```

### P4-07 扩展 current limited gate formatter round-trip 覆盖（已完成）

范围：

- 为当前 limited gate examples 增加 `parse -> format -> parse -> format`
  幂等测试。
- 覆盖 `examples/saturating_add.rvl`、`examples/ready_valid_pass.rvl`、
  `examples/ready_valid_fire.rvl`、`examples/ready_valid_when.rvl`、
  `examples/seq_when_else.rvl`、`examples/seq_when_else_memory.rvl`、
  `examples/nested_seq_when.rvl`、`examples/guarded_sync_memory.rvl` 和
  `examples/single_port_mem.rvl`。
- 不新增 formatter 语义，不改变 canonical source golden，不扩大 advanced
  examples 支持范围。

验收：

- 当前 limited gate examples 的 formatted source 可重新解析。
- 二次 formatting 输出保持稳定。
- ready/valid pipeline、FIFO、memory accumulator 等 advanced examples 不进入
  formatter round-trip gate。

验证：

```bash
cargo test -p ravel-format
git diff --check
```

### P4-08 补齐 current limited gate CLI format golden 覆盖（已完成）

范围：

- 为 `examples/saturating_add.rvl`、`examples/ready_valid_fire.rvl` 和后续 current
  limited gates 增加 canonical source golden。
- 在 `ravel-format` crate 和 `ravel-cli` integration tests 中复用这些 golden。
- 不新增 formatter 语义，不写回文件，不把 advanced examples 纳入 CLI format
  gate。

验收：

- 当前 limited gate examples 的 `ravel format <file>` stdout 具备 golden 覆盖。
- `format` 仍是 preview-only stdout command。
- ready/valid pipeline、FIFO、memory accumulator 等 advanced examples 不进入
  format gate。

验证：

```bash
cargo test -p ravel-format
cargo test -p ravel-cli --test cli
git diff --check
```

## Phase 5：LLM Repair Harness Without Model Dependency

### P5-01 文档化 benchmark JSONL schema（已完成）

范围：

- 记录 `scripts/run_benchmarks.py` 当前 JSONL 字段和 status 枚举。
- 明确哪些字段是 placeholder，哪些字段将被真实模型/EDA 流程填充。

验收：

- Python analysis 不需要读脚本源码也能理解 seed output。
- `docs/benchmark_jsonl_schema.md` 记录当前 `task_id` / `status` seed schema、analysis fallback 和后续 no-model 字段。

验证：

```bash
git diff --check
uv run python -m unittest discover -s tests/python
```

### P5-02 增加 no-model compiler-check runner（已完成）

范围：

- 在 Python harness 中增加只调用本地 `ravel check --json` 的评估模式。
- 不调用模型 API，不引入 vendor SDK。
- 输出 JSONL，包含 task id、source path、compiler status、diagnostic codes。

验收：

- seed unittest 覆盖 ok 和 checker-error 两类结果。
- 不要求 Verilator/Yosys/CIRCT。
- `scripts/run_benchmarks.py --mode check` 调用本地 `ravel check --json`，输出 task id、source path、compiler status 和 diagnostic codes。

验证：

```bash
uv run python -m unittest discover -s tests/python
make validate
```

### P5-03 增加 repair-loop replay fixture（已完成）

范围：

- 用固定输入 JSON 或 JSONL 模拟一次 repair loop 迭代。
- 验证 prompt assembly 消费 diagnostics JSON，而不是 stderr 文本。
- 不调用真实模型。

验收：

- replay test 能在无网络、无 API key 环境运行。
- `scripts/llm_repair_loop.py --replay tests/fixtures/repair_missing_drive_replay.json` 从 diagnostics JSON 组装 prompt，并使用 fixture response 模拟一次修复迭代。

验证：

```bash
uv run python -m unittest discover -s tests/python
```

### P5-04 预留 LLM provider config schema（已完成）

范围：

- 新增 `config/llm_provider.example.toml`，包含 `base_url`、`model`、`api_key`、`client`、`proxy_url`、`timeout_seconds`、`max_retries` 字段。
- `config/llm_provider.toml` 作为用户本地真实配置，加入 gitignore / dockerignore。
- `scripts/llm_repair_loop.py` 增加 `--config ... --print-config`，只验证 TOML 并脱敏打印 provider metadata。
- 不引入 vendor SDK，不调用模型 API，不改变 replay 模式。

验收：

- Python unittest 覆盖 provider config 解析和 `api_key` 脱敏输出。
- 文档明确这是后续真实模型集成入口，不是 current support。

验证：

```bash
uv run python -m unittest discover -s tests/python
uv run python scripts/llm_repair_loop.py --config config/llm_provider.example.toml --print-config
make validate
```

### P5-05 锁定 LLM provider example config 验证入口（已完成）

范围：

- 为仓库内 `config/llm_provider.example.toml` 增加直接 Python unittest。
- 通过 `scripts/llm_repair_loop.py --config ... --print-config` 验证 example
  config 可解析。
- 断言 example config 暴露 `base_url`、`model`、timeout/retry 控制，且 `api_key` 为空并标记为未配置。
- 不引入 vendor SDK，不调用模型 API。

验收：

- 用户复制 example config 前，CI 可以证明示例文件仍符合预留 schema。
- 后续真实 provider 集成仍必须作为单独切片实现。

验证：

```bash
uv run python -m unittest tests.python.test_llm_repair_loop
git diff --check
```

## Phase 6 Readiness：Protocol / Memory 前置切片

以下任务只做进入 Phase 6 前的工程准备。P6R 条目本身不把 ready/valid、
sync memory、pipeline/QoR hints 变成当前支持能力，也不把 advanced
examples 升级为 validation gate；后续 P6E 条目只有在对应 grammar、checker、
emitter、tests 和 status docs 都完成后，才能毕业为 narrow current gate。

### P6R-01 定义 Phase 6 进入条件（已完成）

范围：

- 明确 protocol / memory primitive 开始实现前必须满足的测试、文档和诊断契约。
- 记录必须先完成 expression AST / width policy 决策，避免在 raw RHS 字符串上堆协议语义。
- 明确 Verilator/Yosys/CIRCT 仍是可选后续 gate，不是进入条件。

验收：

- 文档列出 Phase 6 进入条件和非目标。
- `docs/project_status_zh.md` 仍不宣称 protocol / memory 已支持。
- `docs/phase6_entry_criteria_zh.md` 记录进入条件、非条件、第一实现切片提交要求和推荐实现顺序。

验证：

```bash
git diff --check
```

### P6R-02 锁定 advanced examples 的 unsupported diagnostics（已完成）

范围：

- 为 FSM、ready/valid pipeline、FIFO、memory accumulator 等 advanced examples 增加 CLI JSON diagnostics tests。
- 只验证它们当前稳定地返回 parse/check diagnostics，不要求通过。
- 不修改 parser 以接受新语法。

验收：

- advanced examples 的失败模式有测试记录。
- 测试名称明确说明这些 examples 是 design targets，不是 current gates。
- FSM 和 FIFO examples 已在 CLI JSON tests 中锁定为 parse-phase `RVL0002`
  diagnostics；ready/valid pipeline 后续拆出 dedicated parse-phase `RVL0005`
  diagnostics；memory accumulator 当前锁定为 checker diagnostics。
- FSM、ready/valid pipeline、FIFO、memory accumulator examples 均有 CLI JSON
  golden，避免 future target 被误升级为 current gate。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6R-03 决定 expression AST / width policy 最小边界（已完成）

范围：

- 记录是否先实现 expression parser、typed expression AST、width checker，还是只做更保守的 raw-expression policy。
- 明确 `zext` / `sext` / `trunc` helper 的语义、错误码范围和 SV lowering 入口。
- 不在此任务实现 parser/checker/emitter。

验收：

- 有一页设计决策说明：表达式语法、类型/位宽规则、diagnostics code 范围、golden test 需求。
- 后续 protocol / memory task 可以引用该决策。
- `docs/expression_width_policy_zh.md` 明确 raw RHS 当前限制、最小 Expr AST、width policy、diagnostics code 范围和后续实现 checklist。

验证：

```bash
git diff --check
```

### P6R-04 设计 ready/valid primitive 的最小垂直切片（已完成）

范围：

- 只定义第一个可交付切片的语法、AST 节点、checker 规则、SV 输出和 CLI/golden tests。
- 切片必须小到一个 PR 可完成，例如单一 `stream` port declaration 或单一 `fire` helper，不同时实现完整 pipeline。
- 明确 reset、backpressure、data/valid 对齐暂不纳入第一切片，除非测试覆盖。

验收：

- 有明确 grammar / parser / checker / emitter / tests / docs checklist。
- 不把 pipeline、FIFO 或 memory example 纳入同一切片。
- `docs/ready_valid_slice_plan_zh.md` 记录 stream flattening contract、field ownership、checker/emitter rules、non-goals 和 graduation rule。

验证：

```bash
git diff --check
```

### P6R-05 设计 sync memory primitive 的最小垂直切片（已完成）

范围：

- 只定义一个 minimal sync memory primitive 的 surface/core 形态、read latency 语义和 SV pattern。
- 先明确单端口还是双端口、read-first/write-first 行为、初始化是否支持。
- 不同时实现 ready/valid protocol 或 QoR hints。

验收：

- 有 memory primitive 的 grammar / checker / emitter / golden test checklist。
- 文档明确哪些 memory accumulator 示例仍是 future target。
- `docs/sync_memory_slice_plan_zh.md` 记录 single-port read-first memory contract、core-style read/write syntax、checker/emitter boundary、non-goals 和 graduation rule。

验证：

```bash
git diff --check
```

### P6R-06 定义 advanced benchmark graduation criteria（已完成）

范围：

- 规定一个 advanced example 何时可以从 design target 升级为 compiler gate。
- 最低要求包括 parse/check tests、SV golden 或 simulation gate、
  `docs/project_status_zh.md` 更新和 diagnostics behavior。
- 明确 benchmark JSONL status 不等价于语言支持声明。

验收：

- `benchmarks/seed_tasks.csv` 中的每类任务都有 graduation checklist。
- README / status docs 仍区分 current support 与 research target。
- `docs/benchmark_graduation_criteria_zh.md` 记录每个 seed task 的当前状态、升级阻塞项、验证要求和 JSONL compatibility 规则。

验证：

```bash
git diff --check
```

## Phase 6 Implementation Foundations

以下任务从 expression foundation 逐步进入 Phase 6 的前置实现和少量垂直切片。
已完成且具备 tests/status docs 的 ready/valid passthrough、RHS `.fire` helper、
one-level seq `when` guard、single-port sync memory 和 guarded sync memory 是
当前 narrow gates；pipeline、FIFO、memory accumulator、method-call memory
surface、ready/valid memory integration 和 QoR hints 仍不是当前支持能力。

### P6E-01 增加 internal seed Expr AST 和 parser API（已完成）

范围：

- 在 `ravel-ast` 中增加最小 `Expr` / operator AST。
- 在 `ravel-parser` 中增加 `parse_expr` internal API。
- 覆盖 counter RHS、saturating-add helper calls、boolean/comparison precedence。
- 明确 field access 仍不在第一切片，`parse_module` 继续保存 raw RHS string。

验收：

- parser unit tests 覆盖表达式 parser。
- `ast-json` golden 不变化，不宣称 checker / emitter 已接入 typed expression。
- 状态文档明确这是 internal foundation，不是用户可见语言能力升级。

验证：

```bash
cargo test -p ravel-parser
make validate
```

### P6E-02 增加 Expr identifier reference walker（已完成）

范围：

- 在 `ravel-ast::Expr` 上增加 identifier reference 遍历 API。
- 跳过 integer / boolean literal 和 helper call callee，只返回真实 identifier refs。
- 不把 checker 从 raw RHS scanner 切到 Expr AST；该切换必须单独提交并验证。

验收：

- `ravel-ast` unit test 覆盖 ternary / helper call / binary expression 中的 refs。
- 状态文档明确 checker 仍未接入 Expr AST。

验证：

```bash
cargo test -p ravel-ast
make validate
```

### P6E-03 在 assignment AST 上携带 parsed RHS（已完成）

范围：

- `Drive` / `CombAssign` / `SeqAssign` 增加 serde-skipped `rhs_expr`。
- `parse_module` opportunistically 填充 parsed RHS；不支持的 RHS 仍保留 raw string。
- 不改变 `ast-json` golden，不把 checker / emitter 切到 parsed RHS。

验收：

- parser tests 覆盖 counter/saturating-add RHS carrying parsed expressions。
- parser tests 覆盖 unsupported field access 仍保存 raw RHS 且 `rhs_expr = None`。
- `ast-json` 兼容性由 CLI golden test 保持。

验证：

```bash
cargo test -p ravel-parser
cargo test -p ravel-cli --test cli
make validate
```

### P6E-04 将 RHS symbol check 接到 parsed RHS refs（已完成）

范围：

- `ravel-check` 在 `rhs_expr` 可用时使用 parsed Expr references。
- `rhs_expr` 缺失时保留 raw RHS scanner fallback。
- 非内建 call callee 仍报告 `RVL0501`，避免因为迁移到 Expr AST 放宽行为。
- 不做位宽检查、类型检查或 helper lowering。

验收：

- checker unit tests 覆盖 parsed-RHS priority。
- checker unit tests 覆盖 unknown call callee 仍报 `RVL0501`。
- CLI JSON diagnostics contract 不变。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-05 检查 width helper call shape（已完成）

范围：

- 在 parsed RHS 中检查 `zext` / `sext` / `trunc` 的最小 call shape。
- helper 必须有两个参数，第二个参数必须是正整数字面量。
- 新增 `RVL0601` 用于 helper shape diagnostics。
- 不做 typed expression checking、assignment width compatibility 或 SV helper lowering。

验收：

- checker unit tests 覆盖缺参数、非 literal width 和 0 width。
- CLI JSON golden 覆盖 `examples/invalid/bad_width_helper.rvl`。
- diagnostics taxonomy 和 LLM generation contract 同步 `RVL0601`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-06 检查 direct integer literal 是否适配 assignment target（已完成）

范围：

- 对 parsed RHS 中直接出现的整数字面量做最小 fit check。
- 覆盖 `drive`、limited `comb` 和 `seq` assignment。
- 当前只检查 `bit` / `uN` assignment target。
- 新增 `RVL0610` 用于整数字面量无法放入目标位宽。
- 不检查复杂表达式、signed target、reset literal、隐式扩展/截断或 helper lowering。
  十进制 reset literal 后续由 P6E-21 单独补齐。

验收：

- checker unit tests 覆盖 `drive` / `comb` / `seq` 三类 assignment。
- CLI JSON golden 覆盖 `examples/invalid/int_literal_overflow.rvl`。
- diagnostics taxonomy 和 LLM generation contract 同步 `RVL0610`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-07 检查 simple identifier assignment compatibility（已完成）

范围：

- 对 parsed RHS 中单个 identifier assignment 做最小类型/位宽兼容检查。
- 覆盖 `drive`、limited `comb` 和 `seq` assignment。
- `bit` 和 `u1` 视作兼容；`uN` / `iN` 要求同 signedness 和同宽度。
- 新增 `RVL0620` 用于 simple identifier assignment 不兼容。
- 不检查复杂表达式、`Custom` / `Raw` 类型、隐式扩展/截断或 helper lowering。

验收：

- checker unit tests 覆盖 `drive` / `comb` / `seq` 三类 assignment mismatch。
- checker unit test 覆盖 `bit` / `u1` compatibility。
- CLI JSON golden 覆盖 `examples/invalid/identifier_width_mismatch.rvl`。
- diagnostics taxonomy 和 LLM generation contract 同步 `RVL0620`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-08 推导 direct width helper call result type（已完成）

范围：

- 对 parsed RHS 中 direct `zext` / `sext` / `trunc` helper call 推导 result type。
- `zext` 要求 unsigned-like input，结果为 `u<width>`。
- `sext` 要求 signed input，结果为 `i<width>`。
- `trunc` 要求 integer / bit input，结果保留 signedness。
- 新增 `RVL0602` 用于 helper operand type 错误。
- 复用 `RVL0620` 报告 helper result type 与 assignment target 不兼容。
- 不检查 binary/ternary 复杂表达式整体类型，不做 SystemVerilog helper lowering。

验收：

- checker unit tests 覆盖 helper operand type 错误。
- checker unit tests 覆盖 helper result 与 target mismatch。
- checker unit tests 覆盖 helper result 与 target compatible。
- CLI JSON golden 覆盖 `examples/invalid/helper_operand_type_mismatch.rvl`。
- CLI JSON golden 覆盖 `examples/invalid/helper_result_width_mismatch.rvl`。
- diagnostics taxonomy 和 LLM generation contract 同步 `RVL0602` 与 helper-result `RVL0620`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-09 检查 width helper widening/narrowing direction（已完成）

范围：

- 对 parsed RHS 中 direct `zext` / `sext` / `trunc` helper call 检查 width direction。
- `zext` / `sext` 目标 width 必须大于等于 source width。
- `trunc` 目标 width 必须小于等于 source width。
- 新增 `RVL0611` 用于 helper direction diagnostics。
- 不做 binary/ternary 复杂表达式整体类型检查，不做 SystemVerilog helper lowering。

验收：

- checker unit tests 覆盖 `zext` / `sext` 变窄和 `trunc` 变宽。
- CLI JSON golden 覆盖 `examples/invalid/helper_width_direction_mismatch.rvl`。
- diagnostics taxonomy 和 LLM generation contract 同步 `RVL0611`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-10 Lower direct width helper calls in SV emitter（已完成）

范围：

- `ravel-emit-sv` lower direct `zext(identifier, width)` RHS。
- `ravel-emit-sv` lower direct `sext(identifier, width)` RHS。
- `ravel-emit-sv` lower direct `trunc(identifier, width)` RHS。
- 只使用已声明 symbol type 和 parsed RHS；raw RHS string 仅为 AST/formatter
  兼容保留，不再作为 current-gate `emit-sv` supported fallback。
- 不 lower binary / ternary 内部 helper expression，不把 `saturating_add` 升级为 SV gate。

验收：

- `ravel-emit-sv` golden 覆盖三种 direct helper lowering。
- CLI `emit-sv` integration test 覆盖同一 golden。
- project status 明确 direct helper lowering 与 compound expression lowering 的边界。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
make validate
```

### P6E-11 Infer binary arithmetic expression types（已完成）

范围：

- `ravel-check` 对 parsed `+` / `-` binary arithmetic RHS 做 exact-match
  type inference。
- 两侧 operand 必须是同 signedness、同宽度的 integer-like 类型。
- 新增 `RVL0612` 用于 binary arithmetic operand type/width mismatch。
- binary arithmetic result type 继续用于 assignment compatibility；target
  mismatch 复用 `RVL0620`。
- 不检查 comparison、boolean operator、ternary、`Custom` / `Raw` 类型，不改变
  SV emitter 的 compound expression fallback。

验收：

- checker unit tests 覆盖 binary arithmetic pass、operand mismatch 和 result
  assignment mismatch。
- CLI JSON golden 覆盖 `examples/invalid/binary_arithmetic_operand_mismatch.rvl`。
- diagnostics taxonomy、project status 和 expression width policy 同步 `RVL0612`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-12 Lower binary arithmetic helper expressions in SV emitter（已完成）

范围：

- `ravel-emit-sv` lower supported `+` / `-` binary arithmetic expression trees。
- Binary operands 复用当前 parsed expression lowering：identifier、integer
  literal、direct `zext` / `sext` / `trunc(identifier, width)`。
- 输出使用括号包住 binary arithmetic expression，避免 precedence ambiguity。
- 不 lower comparison、boolean operator、ternary、unary 或 arbitrary nested
  helper expressions，不把 `saturating_add` 升级为 SV gate。

验收：

- `ravel-emit-sv` golden 覆盖 binary helper lowering。
- CLI `emit-sv` integration test 覆盖同一 golden。
- project status、canonical profile、test docs 和 benchmark graduation criteria
  明确 binary lowering 与 comparison/ternary lowering 的边界。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
make validate
```

### P6E-13 Check inferable comparison operand types（已完成）

范围：

- `ravel-check` 对 parsed comparison operators `==` / `!=` / `<` / `<=` /
  `>` / `>=` 做最小 type inference。
- 只有两侧 operands 都能推导类型时才检查；两侧必须是同 signedness、同宽度的
  integer-like 类型。
- Comparison result 当前为 one-bit `bit`，并继续用于 assignment compatibility。
- 新增 `RVL0613` 用于 comparison operand type/width mismatch。
- 不处理 contextual integer literal，例如 `sum > 255`；不实现 boolean operator、
  ternary 或 comparison SV lowering。

验收：

- checker unit tests 覆盖 comparison pass、operand mismatch 和 result assignment
  mismatch。
- CLI JSON golden 覆盖 `examples/invalid/comparison_operand_mismatch.rvl`。
- diagnostics taxonomy、project status、canonical profile 和 expression width
  policy 同步 `RVL0613` 与当前 comparison 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-14 Check comparison contextual integer literals（已完成）

范围：

- `ravel-check` 在 comparison expression 中支持 unsigned contextual integer
  literal，例如 `sum > 255`。
- Literal 会按另一侧已知 `bit` / `uN` operand width 检查 fit。
- 复用 `RVL0610` 报告 comparison literal 放不进已知 operand width。
- 支持 literal 在左侧或右侧，例如 `0 < sum` 和 `sum > 255`。
- 不处理 signed literal、reset literal、ternary literal context、boolean operator
  或 comparison SV lowering；十进制 reset literal 后续由 P6E-21 单独补齐。

验收：

- checker unit tests 覆盖 comparison contextual literal pass 和 overflow。
- CLI JSON golden 覆盖 `examples/invalid/comparison_literal_overflow.rvl`。
- diagnostics taxonomy、project status、canonical profile 和 expression width
  policy 同步 comparison literal 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
cargo run -p ravel-cli -- check examples/saturating_add.rvl
make validate
```

### P6E-15 Lower supported comparison expressions in SV emitter（已完成）

范围：

- `ravel-emit-sv` lower supported comparison operators `==` / `!=` / `<` /
  `<=` / `>` / `>=`。
- Operands 复用当前 parsed expression lowering：identifier、integer literal、
  direct helper call 和 supported binary arithmetic tree。
- 输出使用括号包住 comparison expression。
- 不 lower boolean operator、ternary、unary 或 arbitrary nested helper
  expressions，不把完整 `saturating_add` 升级为 SV gate。

验收：

- `ravel-emit-sv` golden 覆盖 comparison lowering。
- CLI `emit-sv` integration test 覆盖同一 golden。
- project status、canonical profile、test docs 和 benchmark graduation criteria
  明确 comparison lowering 与 ternary lowering 的边界。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
make validate
```

### P6E-16 Check ternary expression types（已完成）

范围：

- `ravel-check` 对 parsed ternary expression 做最小 type inference。
- Condition 必须是 `bool` 或 one-bit signal，错误使用 `RVL0614`。
- 两个 branch 必须是同 signedness、同宽度的 integer-like 类型、同 one-bit
  类型或同 `bool`，错误使用 `RVL0615`。
- Ternary branch 支持 unsigned contextual integer literal，例如
  `overflow ? 255 : trunc(sum, 8)`。
- 复用 `RVL0610` 报告 ternary literal 放不进已知 branch width。
- 不实现 boolean operator checking，不实现 ternary SV lowering，不把
  `saturating_add` 升级为 SV gate。

验收：

- checker unit tests 覆盖 ternary pass、condition mismatch、branch mismatch 和
  literal overflow。
- CLI JSON golden 覆盖 `examples/invalid/ternary_condition_type_mismatch.rvl`、
  `examples/invalid/ternary_branch_type_mismatch.rvl` 和
  `examples/invalid/ternary_literal_overflow.rvl`。
- diagnostics taxonomy、project status、canonical profile 和 expression width
  policy 同步 `RVL0614` / `RVL0615` 与 ternary checker 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
cargo run -p ravel-cli -- check examples/saturating_add.rvl
make validate
```

### P6E-17 Lower supported ternary expressions in SV emitter（已完成）

范围：

- `ravel-emit-sv` lower supported ternary expression trees。
- Ternary condition / branch 复用当前 parsed expression lowering：identifier、
  integer literal、direct helper call、supported binary arithmetic、supported
  comparison，以及 nested supported ternary。
- 输出使用括号包住 ternary expression，避免 precedence ambiguity。
- 不 lower boolean operator、field access、method call 或 arbitrary helper
  nesting。
- 不把 `saturating_add` 自动升级为 benchmark gate；full-example SV golden 和
  gate 决策保留为后续独立切片。

验收：

- `ravel-emit-sv` golden 覆盖 ternary lowering。
- CLI `emit-sv` integration test 覆盖同一 golden。
- `tests/golden/counter.sv` 同步 counter seq RHS 的 parsed ternary lowering。
- project status、canonical profile、test docs 和 benchmark graduation criteria
  明确 ternary lowering 与 full-example benchmark graduation 的边界。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
cargo run -p ravel-cli -- emit-sv examples/saturating_add.rvl
make validate
```

### P6E-18 Graduate saturating_add as an expression SV gate（已完成）

范围：

- 将 `examples/saturating_add.rvl` 固化为 current limited expression/SV gate。
- 新增 full-example SystemVerilog golden `tests/golden/saturating_add.sv`。
- `ravel-emit-sv` 和 CLI `emit-sv` tests 覆盖该 full example。
- 不扩大到 boolean operator、field access、method call、ready/valid、memory、
  FSM 或 assertion lowering。

验收：

- `cargo test -p ravel-emit-sv` 覆盖 `examples/saturating_add.rvl` golden。
- `cargo test -p ravel-cli --test cli` 覆盖 CLI `emit-sv` 输出。
- benchmark graduation criteria 明确 `satadd_001` 已毕业，同时 advanced
  protocol/memory/FSM examples 仍是 design targets。
- project status 和 test docs 同步 current gate 范围。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
cargo run -p ravel-cli -- emit-sv examples/saturating_add.rvl
make validate
```

### P6E-19 Check boolean operator expression types（已完成）

范围：

- `ravel-check` 对 parsed unary `!` 和 binary `&&` / `||` 做最小 type
  inference。
- Operands 必须是 `bool` 或 one-bit signal，错误使用 `RVL0616`。
- Boolean operator result 当前为 `bool`，并继续用于 assignment compatibility；
  result assignment mismatch 复用 `RVL0620`。
- 不实现 boolean operator SystemVerilog lowering，不改变 `Bool` 与 `bit` 的
  assignment compatibility。

验收：

- checker unit tests 覆盖 boolean operator pass、unary operand mismatch、
  binary operand mismatch 和 boolean result assignment mismatch。
- CLI JSON golden 覆盖
  `examples/invalid/boolean_unary_operand_mismatch.rvl`、
  `examples/invalid/boolean_binary_operand_mismatch.rvl` 和
  `examples/invalid/boolean_result_assignment_mismatch.rvl`。
- diagnostics taxonomy、project status、canonical profile 和 expression width
  policy 同步 `RVL0616` 与 boolean checker-only 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-20 Lower supported boolean expressions in SV emitter（已完成）

范围：

- `ravel-emit-sv` lower supported unary `!` 和 binary `&&` / `||` expression
  trees。
- `true` / `false` bool literals lower 为 `1'b1` / `1'b0`。
- Boolean expression 子节点复用当前 parsed expression lowering：identifier、
  integer literal、bool literal、direct helper call、supported binary arithmetic、
  supported comparison、supported ternary，以及 nested supported boolean
  expressions。
- 不 lower field access、method call 或 arbitrary helper nesting。

验收：

- `ravel-emit-sv` golden 覆盖 boolean lowering。
- CLI `emit-sv` integration test 覆盖同一 golden。
- project status、canonical profile、test docs 和 expression width policy 同步
  boolean lowering 边界。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
make validate
```

### P6E-21 Check decimal reset literal width（已完成）

范围：

- `ravel-check` 对 `reg name: bit/uN reset <decimal>;` 的十进制 reset
  literal 做最小 fit check。
- 复用 `RVL0610` 报告 reset literal 无法放入 register width。
- 不解析非十进制 reset literal，不实现 arbitrary reset expression，也不检查
  signed reset target。signed reset target 后续由 P6E-22 单独补齐。

验收：

- checker unit tests 覆盖 reset literal overflow 和 non-decimal reset literal
  ignored-for-now 行为。
- CLI JSON golden 覆盖
  `examples/invalid/reset_literal_overflow.rvl`。
- diagnostics taxonomy、project status、test docs、expression width policy 和
  prompt contract 同步 reset literal checker 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-22 Check signed decimal reset literal width（已完成）

范围：

- `ravel-check` 对 `reg name: iN reset <signed-decimal>;` 的十进制 signed
  reset literal 做最小 fit check。
- 负数 reset literal 对 `bit` / `uN` register 也复用 `RVL0610` 报告不适配。
- 不扩展 RHS expression parser，不实现 signed assignment/comparison/ternary
  literal context，不解析非十进制 reset literal，也不实现 arbitrary reset
  expression。

验收：

- checker unit tests 覆盖 signed reset overflow、signed reset bounds 和 unsigned
  negative reset overflow。
- CLI JSON golden 覆盖
  `examples/invalid/signed_reset_literal_overflow.rvl`。
- diagnostics taxonomy、project status、canonical profile、test docs、
  expression width policy 和 prompt contract 同步 signed reset checker 边界。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-23 Add parser-only field access Expr foundation（已完成）

范围：

- 在 `ravel-ast::Expr` 增加 field access AST node。
- `ravel_parser::parse_expr` 可解析 `in.valid` / `out.ready` 这类 field
  access expression；method call foundation 留给后续独立切片。
- `Expr::identifier_refs` 对 field access 只收集 base identifier，不把 field
  name 当作普通 symbol。
- 此切片只提供 parser foundation；后续 P6E-24 让 module RHS 保留 field
  access AST 并报告 unsupported diagnostic。
- 不实现 `stream` 语法，不实现 ready/valid checker，不实现 field access
  SystemVerilog lowering，不改变 advanced examples 的 unsupported gate。

验收：

- `ravel-parser` unit tests 覆盖 field access expression AST，并记录 method call
  尚未进入该切片。
- `ravel-ast` unit test 覆盖 field access identifier reference traversal。
- `ravel-check` / `ravel-emit-sv` 保持当前 unsupported boundary。
- project status、expression width policy、ready/valid slice plan 和 tests docs
  同步 parser-only 边界。

验证：

```bash
cargo test -p ravel-ast
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-emit-sv
make validate
```

### P6E-24 Report unsupported field access diagnostics（已完成）

范围：

- `parse_module` 对含 field access 的 assignment RHS 保留 parsed `rhs_expr`。
- `ravel-check` 对 parsed field access 报告 `RVL0603`，避免落回 raw RHS
  scanner 并误把 field name 当普通 symbol。
- `Expr::identifier_refs` 仍只把 field access base 当 identifier reference。
- 不实现 field-level symbols，不实现 `stream` 语法，不实现 ready/valid checker，
  不实现 field access SystemVerilog lowering。

验收：

- checker unit test 覆盖 unsupported field access diagnostic。
- CLI JSON golden 覆盖 `examples/invalid/unsupported_field_access.rvl`。
- diagnostics taxonomy、LLM contract、project status、test docs 和 ready/valid
  slice plan 同步 `RVL0603` 边界。

验证：

```bash
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-25 Add assignment target refs and field target diagnostics（已完成）

范围：

- 在 `ravel-ast` 中增加 assignment target ref AST，用于 `drive` / `comb` /
  `seq` LHS 的 internal target representation。
- `ravel-parser` 对 LHS `ident(.field)*` 填充 serde-skipped target ref；AST
  JSON 仍只暴露 raw `lhs` string。
- `ravel-check` 对 parsed LHS field target 报告 `RVL0604`，避免当作未声明
  flat symbol 或重复 drive/assignment 处理。
- 不实现 field-level symbols，不实现 field ownership rules，不实现 `stream`
  语法，不实现 field access SystemVerilog lowering。

验收：

- `ravel-ast` unit test 覆盖 target ref label / field detection。
- `ravel-parser` unit test 覆盖 LHS field target ref。
- checker unit test 覆盖 unsupported field assignment target。
- CLI JSON golden 覆盖 `examples/invalid/unsupported_field_target.rvl`。
- diagnostics taxonomy、LLM contract、project status、test docs 和 ready/valid
  slice plan 同步 `RVL0604` 边界。

验证：

```bash
cargo test -p ravel-ast
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-26 Add method-call Expr foundation and unsupported diagnostics（已完成）

范围：

- 在 `ravel-ast::Expr` 增加 method-call AST node，例如 `ram.read(addr)`。
- `ravel-parser` 对 RHS method call 保留 serde-skipped parsed expression；
  `ast-json` 仍只暴露 raw RHS string。
- `Expr::identifier_refs` 对 method call 收集 receiver 和 args 中的 identifier，
  不把 method name 当作普通 symbol。
- `ravel-check` 对 parsed RHS method call 报告 `RVL0605`，避免 raw scanner
  误把 method name 当作未声明符号。
- 不实现 memory declaration，不实现 method semantics，不实现 memory checker，
  不实现 method-call SystemVerilog lowering。

验收：

- `ravel-ast` unit test 覆盖 method-call identifier reference traversal。
- `ravel-parser` unit tests 覆盖 method-call expression AST 和 module RHS
  carrying parsed method call。
- checker unit test 覆盖 unsupported method-call diagnostic。
- CLI JSON golden 覆盖 `examples/invalid/unsupported_method_call.rvl`。
- diagnostics taxonomy、expression policy、project status、test docs 和 sync
  memory slice plan 同步 `RVL0605` 边界。

验证：

```bash
cargo test -p ravel-ast
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-27 Implement minimal ready/valid passthrough（已完成）

范围：

- 增加 `stream name: input|output ready_valid<T>;` AST/parser surface。
- 为 declared stream 注册 `.valid` / `.ready` / `.data` field-level symbols。
- checker 使用 `RVL0701`-`RVL0706` 覆盖 unknown field、wrong direction、
  missing module-owned field drive、bare stream RHS、duplicate field drive 和
  当时的 unsupported `.fire` helper boundary。
- emitter 将 stream ports flatten 为 `stream_field` SystemVerilog ports，并 lower
  declared stream field RHS/LHS。
- formatter 支持 canonical stream declarations。
- 本切片不实现 pipeline、FIFO、RHS `.fire` helper、memory coupling、
  backpressure liveness 或 simulation/synthesis gate；RHS `.fire` helper 后续由
  P6E-31 单独毕业。

验收：

- `examples/ready_valid_pass.rvl` 通过 `check` 与 `emit-sv`。
- `tests/golden/ready_valid_pass.sv` 和
  `tests/golden/format_ready_valid_pass.rvl` 锁定输出。
- `tests/golden/check_ready_valid_pass.json` 和
  `tests/golden/ast_ready_valid_pass.json` 锁定 JSON contracts。
- CLI tests 覆盖 check/emit/format；diagnostics JSON tests 覆盖 `RVL070x`。
- 该条目记录历史 Phase 4 状态；`ready_valid_pipeline.rvl` / `sync_fifo.rvl`
  后续已在 v0.4 以 limited scope 毕业，完整 pipeline/FIFO 仍不在该条目范围。
- project status、grammar、AST JSON schema、diagnostics taxonomy 和 ready/valid
  slice plan 同步当前 limited support。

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

### P6E-28 Add duplicate ready/valid field drive diagnostic（已完成）

范围：

- 对 declared stream field 的重复 `drive` 使用 dedicated protocol diagnostic
  `RVL0705`。
- 普通 output/wire 的重复 drive 继续使用既有 `RVL0203`。
- 不改变 ready/valid passthrough semantics；本切片不实现 pipeline/FIFO/RHS
  `.fire` helper，RHS `.fire` helper 后续由 P6E-31 单独毕业。

验收：

- checker unit test 覆盖 duplicate stream field drive。
- CLI JSON golden 覆盖 `examples/invalid/duplicate_ready_valid_drive.rvl`。
- diagnostics taxonomy、project status、ready/valid slice plan 和 tests docs 同步
  `RVL0705`。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-29 Add unsupported ready/valid fire diagnostic（已完成）

范围：

- 在该历史切片中，对 declared ready/valid stream 上的 `.fire` reference 使用
  dedicated unsupported diagnostic `RVL0706`。
- P6E-31 之后，RHS `stream.fire` 已是 supported helper 并 lower 为
  `stream_valid && stream_ready`；`RVL0706` 当前保留给 `.fire` assignment
  target 或其他非 RHS context。
- 不改变 ready/valid passthrough semantics，不实现 pipeline/FIFO/protocol
  scheduling。

验收：

- checker unit test 覆盖 `.fire` reference。
- CLI JSON golden 覆盖 `examples/invalid/unsupported_ready_valid_fire.rvl`。
- diagnostics taxonomy、project status、ready/valid slice plan 和 tests docs 同步
  `RVL0706`。

注：P6E-31 已将 RHS `.fire` helper 升级为 supported 小切片；`RVL0706`
现在保留给 `.fire` assignment target 或其他非 RHS context。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-30 Implement single-port sync memory slice（已完成）

范围：

- 增加 `memory name: sync_mem<T, depth=N, read_latency=1, ports=1>;` core
  syntax。
- 在 `seq` 中支持 `write ram[addr] := data when enable;` 和
  `read ram[addr] -> reg;`。
- checker 使用 `RVL0801`-`RVL0807` 覆盖 memory 参数、operation target、address
  width、write data、write enable、read target 和 duplicate operation。
- emitter 生成 module-local unpacked array 和 read-first `always_ff` pattern。
- formatter 支持 memory declaration 和 read/write statement。
- 不实现 method-call surface、memory accumulator、FIFO、ready/valid memory
  request/response、multi-port、initialization、byte enable 或 vendor QoR
  attributes。

验收：

- `examples/single_port_mem.rvl` 通过 `check`、`emit-sv` 和 `format`。
- `tests/golden/single_port_mem.sv` 和
  `tests/golden/format_single_port_mem.rvl` 锁定输出。
- checker unit tests 覆盖 `RVL0801`-`RVL0807`。
- CLI JSON golden 覆盖 `examples/invalid/bad_sync_memory.rvl`。
- `memory_accumulator.rvl` 后续已在 v0.4 以 D4 latency-aware FSM limited
  scope 毕业；expression-level memory read 仍由 invalid fixture 覆盖
  unsupported diagnostics。`sync_fifo.rvl` 后续已在 v0.4 以固定深度
  memory-backed FIFO limited scope 毕业。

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

### P6E-31 Implement ready/valid `.fire` RHS helper（已完成）

范围：

- 对 declared ready/valid stream 的 RHS `stream.fire` 推导为 one-bit helper。
- emitter 将 `stream.fire` lower 为 `stream_valid && stream_ready`。
- `.fire` 不是 field target；`drive stream.fire = ...;` 继续使用 `RVL0706`。
- 不实现 `when in.fire`、pipeline stage、FIFO、protocol scheduling、liveness
  check 或 memory coupling。

验收：

- `examples/ready_valid_fire.rvl` 通过 `check` 和 `emit-sv`。
- `tests/golden/ready_valid_fire.sv` 锁定 RHS `.fire` lowering。
- checker unit tests 覆盖 supported RHS helper 和 invalid `.fire` target。
- CLI JSON golden 覆盖 `examples/invalid/unsupported_ready_valid_fire.rvl`。
- project status、diagnostics taxonomy、ready/valid plan 和 tests docs 同步当前
  limited support。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-32 Implement limited seq `when` guard（已完成）

范围：

- 在 `seq` 内支持一层 `when expr { ... }` guard。
- guard condition 复用当前 expression type inference，必须是 `bool` 或 one-bit
  signal；错误使用 `RVL0310`。
- guard 体当前只支持普通 seq assignment 和 single-port sync memory read/write。
- emitter 将 guard lower 为 `always_ff` reset-else 分支中的 `if (...) begin`。
- formatter 输出 canonical one-level `when` block。
- 本切片不实现 `else`、nested `when`、`match`、pipeline stage scheduling、FIFO 或
  protocol liveness checking。注：one-level `when/else` 后续已由 Phase 7B
  单独毕业。

验收：

- `examples/ready_valid_when.rvl` 通过 `check`、`emit-sv` 和 `format`。
- `tests/golden/ready_valid_when.sv` 和
  `tests/golden/format_ready_valid_when.rvl` 锁定输出。
- `tests/golden/ast_ready_valid_when.json` 锁定 AST JSON contract。
- checker unit tests 覆盖 supported guard 和 `RVL0310` bad-condition diagnostic。
- CLI JSON golden 覆盖 `examples/invalid/bad_seq_when_condition.rvl`。
- project status、grammar、canonical profile、AST schema、diagnostics taxonomy、
  ready/valid plan 和 tests docs 同步当前 limited support。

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

### P6E-33 Add guarded sync memory gate（已完成）

范围：

- 新增 `examples/guarded_sync_memory.rvl`，覆盖 one-level seq `when` 内的
  single-port sync memory write/read。
- 不新增语法或 memory semantics，只把 P6E-30/P6E-32 已支持的交集变成
  parser/checker/emitter/formatter/CLI gate。
- 不实现 memory accumulator、memory method-call surface、ready/valid memory
  integration、FIFO 或 scheduling semantics。

验收：

- `examples/guarded_sync_memory.rvl` 通过 `check`、`emit-sv` 和 `format`。
- `tests/golden/guarded_sync_memory.sv` 和
  `tests/golden/format_guarded_sync_memory.rvl` 锁定 guarded memory 输出。
- parser/checker unit tests 覆盖 guarded memory statements。
- `make validate` 和 Docker gate 包含 guarded memory CLI commands。
- project status、sync memory slice plan、test docs 和 validation docs 同步当前
  gate。

验证：

```bash
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-emit-sv
cargo test -p ravel-format
cargo test -p ravel-cli --test cli
make validate
```

### P6E-34 Lock unsupported seq control-block diagnostics（已完成）

范围：

- 为超过当前深度限制的 nested seq `when`、当时 unsupported 的 sequential `else`
  form 和 `match` block 增加 invalid fixtures。
- 锁定当时剩余 parse-phase control-flow JSON diagnostics，避免 future target 被误
  认为 current support。
- 本切片不修改 parser 以接受这些语法，不实现 control-flow semantics。注：
  one-level `when/else` 后续已由 Phase 7B 单独毕业，nested `when` 后续已由
  Phase 7C 单独毕业，`else if` parser sugar 后续已单独毕业；dangling/malformed
  sequential else forms 继续由 `RVL0006` 覆盖。

验收：

- `examples/invalid/unsupported_seq_when_else.rvl` 和
  `examples/invalid/unsupported_seq_match.rvl` 都有 CLI JSON golden。
- diagnostics JSON tests 覆盖 code、phase、message、hint、span line。
- diagnostics taxonomy 和 LLM generation contract 同步 current parser codes。
- tests docs 明确剩余 unsupported control blocks 仍是 unsupported 行为。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-35 Lock sync memory diagnostics goldens（已完成）

范围：

- 为 `RVL0802`-`RVL0807` 增加 per-code invalid fixtures 和 CLI JSON golden。
- 保留 `examples/invalid/bad_sync_memory.rvl` 作为 `RVL0801` declaration
  parameter diagnostic fixture。
- 不修改 sync memory parser/checker/emitter 语义，不引入 method-call surface、
  memory accumulator 或 ready/valid memory integration。

验收：

- `tests/golden/` 对 `RVL0801`-`RVL0807` 均有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对这些 payload，
  避免 Windows/Linux 绝对路径差异。
- sync memory slice plan 和 tests docs 同步当前 diagnostics coverage。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-36 Lock ready/valid diagnostics goldens（已完成）

范围：

- 为 `RVL0701`、`RVL0702` 和 `RVL0704` 增加 per-code invalid fixtures 和
  CLI JSON golden。
- 保留已有 `missing_ready_valid_drive`、`duplicate_ready_valid_drive` 和
  `unsupported_ready_valid_fire` fixtures 覆盖 `RVL0703`、`RVL0705` 和
  `RVL0706`。
- 不修改 ready/valid checker/emitter 语义，不引入 pipeline、FIFO、registered
  backpressure 或 memory coupling。

验收：

- `tests/golden/` 对 `RVL0701`-`RVL0706` 均有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对这些 payload。
- ready/valid slice plan 和 tests docs 同步当前 diagnostics coverage。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P6E-37 Add one-level `when/else` sync memory gate（已完成）

范围：

- 新增 `examples/seq_when_else_memory.rvl`，覆盖 one-level sequential
  `when/else` 两个互斥 branch 内的 core-style single-port sync memory
  write/read。
- 不新增语法或 memory semantics，只把已有 `when/else` ownership 规则和
  sync memory read/write slice 的交集变成 parser/checker/emitter/formatter/CLI
  gate。
- 不实现 memory method-call surface、memory accumulator、ready/valid memory
  integration、FIFO 或 scheduling semantics。

验收：

- `examples/seq_when_else_memory.rvl` 通过 `check`、`ast-json`、`format` 和
  `emit-sv`。
- `tests/golden/seq_when_else_memory.sv`、
  `tests/golden/format_seq_when_else_memory.rvl`、
  `tests/golden/ast_seq_when_else_memory.json` 和
  `tests/golden/check_seq_when_else_memory.json` 锁定输出。
- `examples/status.json`、`PROJECT_MANIFEST.json`、status docs、diagnostics
  matrix 和 validation docs 同步当前 gate。

验证：

```bash
cargo test -p ravel-emit-sv seq_when_else_memory
cargo test -p ravel-format seq_when_else_memory
cargo test -p ravel-cli --test cli seq_when_else_memory
cargo test -p ravel-cli --test diagnostics_json current_gate_check_json_ok_payloads_have_empty_diagnostics
uv run python -m unittest tests.python.test_example_status tests.python.test_project_manifest tests.python.test_project_status tests.python.test_readme_status tests.python.test_validation_doc tests.python.test_diagnostics_coverage_matrix
make validate
```

### P6E-38 Add guarded match branch sync memory gate（已完成）

范围：

- 新增 `examples/fsm_memory_guarded.rvl`，覆盖 minimal enum-state `match`
  branch 内的 `when` guarded core-style single-port sync memory write/read。
- 不新增语法或 FSM semantics，只把已有 `match` branch、nested `when` 和 sync
  memory read/write slice 的交集变成 parser/checker/emitter/formatter/CLI gate。
- 不实现 arbiter-scale FSM、memory method-call surface、memory accumulator、
  ready/valid memory integration、FIFO 或 scheduling semantics。

验收：

- `examples/fsm_memory_guarded.rvl` 通过 `check`、`ast-json`、`format` 和
  `emit-sv`。
- `tests/golden/fsm_memory_guarded.sv`、
  `tests/golden/format_fsm_memory_guarded.rvl`、
  `tests/golden/ast_fsm_memory_guarded.json` 和
  `tests/golden/check_fsm_memory_guarded.json` 锁定输出。
- `examples/status.json`、`PROJECT_MANIFEST.json`、status docs、diagnostics
  matrix 和 validation docs 同步当前 gate。

验证：

```bash
cargo test -p ravel-emit-sv fsm_memory_guarded
cargo test -p ravel-format fsm_memory_guarded
cargo test -p ravel-cli --test cli fsm_memory_guarded
cargo test -p ravel-cli --test diagnostics_json current_gate_check_json_ok_payloads_have_empty_diagnostics
uv run python -m unittest tests.python.test_example_status tests.python.test_project_manifest tests.python.test_project_status tests.python.test_readme_status tests.python.test_validation_doc tests.python.test_diagnostics_coverage_matrix
make validate
```

## Phase 6+ Parking Lot

以下仍是设计目标，不是下一批实现 gate：

- ready/valid pipeline / FIFO / registered backpressure scheduling；
- memory method-call surface / advanced `match` control blocks，
  后续 issue-sized tasks 已拆到 `docs/phase7_control_flow_backlog_zh.md`；
- memory accumulator、memory method-call surface 和 ready/valid memory integration；
- pipeline/QoR hints；
- Verilator/Yosys gates；
- CIRCT/MLIR backend；
- real model client integration。
