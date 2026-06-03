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
- 增加 `tests/golden/counter.rvl` 或 crate-local snapshot 类 golden。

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

## Phase 6+ Parking Lot

以下仍是设计目标，不是下一批实现 gate：

- ready/valid stream；
- sync memory primitive；
- pipeline/QoR hints；
- Verilator/Yosys gates；
- CIRCT/MLIR backend；
- real model client integration。
