# RavelHDL v0.3 Release Status

更新时间：2026-06-04。

本文档记录 v0.3 发布包的编译器功能门控状态、追踪与证据产物、基准测试协议和已知限制。所有状态数据以 `examples/status.json`（schema `ravel.examples.status.v1`）为单一事实来源。

---

## 1. 当前门控（Current Gates）

`examples/` 下每个 `.rvl` 文件在 `status.json` 中标注为三种状态之一。

### 1.1 Phase 0 MVP Gate

编译器的 Phase 0 最小可行路径。覆盖从 parse → check → ast-json → SystemVerilog emission 的端到端基线。

| 示例 | 验证命令 | 说明 |
|---|---|---|
| `examples/counter.rvl` | check, ast-json, emit-sv | 计数器类 MVP 路径，包含 `module` / ports / `reg reset` / `seq on rising(clk) reset rst` / `drive` 核心语法 |

### 1.2 Limited Current Gates

当前有限支持门控。示例经过编译器 check + emit-sv，通过 SystemVerilog emission；功能范围受限于小切片（slice），不代表完整语法或语义。

#### 表达式与运算

| 示例 | 说明 |
|---|---|
| `examples/saturating_add.rvl` | 有限表达式和宽度辅助（`zext`/`sext`/`trunc`）小切片；支持的运算：`+`、`-` 二元、比较、三元、布尔运算 |
| `examples/simple_adder.rvl` | 组合 8-bit 加法器 |
| `examples/edge_detect.rvl` | 上升沿检测器，产生 1-cycle 脉冲输出 |
| `examples/pulse_stretch.rvl` | 1-cycle 脉冲拉伸至 4 cycles |
| `examples/single_port_read.rvl` | 单端口同步存储器读取地址 |

#### ready/valid 协议

| 示例 | 说明 |
|---|---|
| `examples/ready_valid_pass.rvl` | 最小无寄存器 ready/valid 直通 |
| `examples/ready_valid_fire.rvl` | RHS `.fire` helper 降级 |
| `examples/ready_valid_when.rvl` | 一层 `seq when` guard + ready/valid helper |
| `examples/ready_valid_register_slice.rvl` | 单条目 registered buffer；使用正则单赋值 next-state 逻辑。**非 FIFO**（见第 5 节） |
| `examples/ready_valid_two_slot_buffer.rvl` | 双槽 registered buffer；显式寄存器和 canonical next-state 逻辑。**非 memory-backed FIFO**（见第 5 节） |
| `examples/ready_valid_fifo4_register_seed.rvl` | 4-deep FIFO-like explicit register seed；无 sync_mem，使用 4 个 data reg + 移位寄存器 valid 逻辑 |

#### FIFO 与 Pipeline（有限门控）

| 示例 | 说明 |
|---|---|
| `examples/sync_fifo.rvl` | **limited current gate**：固定深度 memory-backed 同步 FIFO，depth=4，two-port sync_mem，显式 rptr/wptr/count。非任意深度 full FIFO。 |
| `examples/param_fifo_depth.rvl` | **limited current gate**：compile-time parameterized FIFO depth slice，使用 `DATA_W`、`BASE_DEPTH -> DEPTH`、`log2ceil` 派生地址宽度、param vector width 和 two-port sync_mem。非 runtime FIFO depth selection 或任意深度 full FIFO。 |
| `examples/ready_valid_pipeline.rvl` | **limited current gate**：单级 ready/valid pipeline，显式寄存器和 backpressure hold。非多级/可变深度流水线。 |

#### C1 多模块与实例化（有限门控）

| 示例 | 说明 |
|---|---|
| `examples/two_module_counter_top.rvl` | **limited current gate**：同一文件内 child counter instance，named port connection，多 module SV emission。 |
| `examples/rv_pipeline_two_stage_by_instance.rvl` | **limited current gate**：两个 ready/valid-shaped plain-port stage instance 通过内部 wire 连接；非自动 pipeline scheduling。 |
| `examples/fifo_wrapper.rvl` | **limited current gate**：fixed-depth FIFO core 的 stream instance wrapper，flattened ready/valid SV binding；不使用 parameter override。 |
| `examples/param_instance_override.rvl` | **limited current gate**：同一 compile unit 内 scalar child param override，lower 为 SV `parameter` / `#(...)` binding；非完整参数系统。 |

#### 存储器累加器

| 示例 | 说明 |
|---|---|
| `examples/memory_accumulator.rvl` | **limited current gate**：D4 latency-aware FSM 存储器累加器，显式 core sync read + accumulator/result reg。非 expression-level memory read 或 ready-valid memory integration。 |
| `examples/memory_accumulator_seed.rvl` | **limited current gate**：存储器累加器 seed，single-port memory + accumulator reg。非完整 multi-stage accumulator。 |

#### 顺序控制流

| 示例 | 说明 |
|---|---|
| `examples/seq_when_else.rvl` | 一层 `when/else` guard，分支互斥赋值 |
| `examples/seq_when_else_memory.rvl` | 一层 `when/else` guard + 互斥同步存储器读写 |
| `examples/seq_else_if.rvl` | `else if` 语法糖（canonicalize 为嵌套 `else { when ... }`） |
| `examples/nested_seq_when.rvl` | 一层嵌套 `when` guard + 普通寄存器赋值 |
| `examples/deep_nested_seq_when.rvl` | 递归嵌套 `when` guard + 普通寄存器赋值 |
| `examples/nested_sync_memory.rvl` | 嵌套 `when` guard + 单端口同步存储器读写 |

#### 同步存储器

| 示例 | 说明 |
|---|---|
| `examples/single_port_mem.rvl` | 单端口 read-first 同步存储器核心小切片 |
| `examples/guarded_sync_memory.rvl` | `when` guard 内单端口同步存储器操作 |
| `examples/dual_port_mem.rvl` | 有限双端口同步存储器；`ports=2` 声明，两端口各自独立读写同一数组 |
| `examples/read_method_sugar.rvl` | 语句级 `ram.read(addr) -> rdata;` 方法语法糖（canonicalize 为核心读语法） |

#### FSM / 枚举状态机

| 示例 | 说明 |
|---|---|
| `examples/fsm_minimal.rvl` | 最小枚举状态 `match`/FSM 小切片 |
| `examples/fsm_memory.rvl` | `match` 分支内同步存储器读写小切片 |
| `examples/fsm_memory_guarded.rvl` | 带 `when` guard 的 `match` 分支同步存储器操作 |
| `examples/fsm_3state.rvl` | 3 状态 FSM：IDLE → BUSY → DONE → IDLE |
| `examples/fsm_traffic.rvl` | 2 状态交通灯控制器 |
| `examples/fsm_arbiter.rvl` | C3 有限 2 请求优先级仲裁器 FSM：canonical enum/match 形式 |
| `examples/fsm_arbiter_match_seed.rvl` | 最小 2 请求仲裁器 FSM：`match/when/default` |
| `examples/fsm_priority_arbiter_2.rvl` | 2 请求优先级仲裁器 FSM；req0 > req1 |
| `examples/fsm_priority_arbiter_4.rvl` | 4 请求优先级仲裁器 FSM benchmark variant；显式 match/when/default 和 pairwise grant mutual-exclusion assertions |
| `examples/fsm_priority_arbiter_8.rvl` | 8 请求优先级仲裁器 FSM benchmark variant；显式 match/when/default 和 pairwise grant mutual-exclusion assertions |
| `examples/fsm_round_robin_arbiter_2.rvl` | 2 请求轮询仲裁器 FSM；旋转优先级，寄存器跟踪上次授权 |

---

## 2. 高级设计目标（Advanced Design Targets）

当前顶层 `examples/status.json` 中没有 `advanced_design_target` 示例。以下未来目标仍用于约束路线图和论文叙事；它们不能作为已实现功能宣传。

| 示例 | 说明 |
|---|---|
| — | 完整任意深度 full FIFO、多级 full pipeline、expression-level memory-read accumulator scheduling、ready-valid memory integration 和 generic N-request arbiter |

**当前没有顶层示例保持为 `advanced_design_target` 状态。**

注意：`memory_accumulator.rvl`（D4 latency-aware FSM accumulator）、`sync_fifo.rvl`（固定深度 memory-backed FIFO）、`param_fifo_depth.rvl`（compile-time parameterized FIFO depth slice）、`param_instance_override.rvl`（scalar same-file parameter override slice）、`ready_valid_pipeline.rvl`（单级 pipeline）、`fsm_arbiter.rvl`（2-request canonical priority arbiter FSM）以及 `fsm_priority_arbiter_4.rvl` / `fsm_priority_arbiter_8.rvl`（fixed-size priority arbiter benchmark variants）已升级/补齐为 limited current gate（见 §1.2）。完整任意深度 full FIFO、多级 full pipeline、expression-level memory-read accumulator scheduling、完整参数系统与 generic/arbitrary-N arbiter 仍是未来目标。
---

## 3. 追踪产物（Trace Artifacts）

`ravel-ir` canonicalization pass 提供两类追踪输出，均通过 CLI 子命令暴露：

### 3.1 Intent-Level Trace Map

```bash
ravel trace-json <file.rvl>
```

输出 JSON 包含 `schema: "ravel.trace_map.v1"` 和 `entries` 映射（IntentId → intent 元数据）。覆盖所有 intent-bearing 节点：module、port、reg、drive、seq assign、comb assign、memory write、memory read、match arm、seq when 等。

Golden 测试覆盖 6 个代表性 gate 的 trace-json 输出。

### 3.2 SV Line-Range Trace Sidecar

```bash
ravel sv-trace-json <file.rvl>
```

输出 JSON（schema `ravel.sv_trace.v1`）包含每个 intent kind 的 SV line range 映射：`sv_line_start`、`sv_line_end`、`sv_text_hash`。覆盖以下 intent kind：

| Intent Kind | 覆盖状态 | 备注 |
|---|---|---|
| Module、Port、Reg、Wire、Memory、Enum | ✅ mapped | 声明级范围 |
| Drive、CombBlock、CombAssign | ✅ mapped | 组合逻辑 |
| SeqBlock、SeqAssign、SeqWhen、SeqMatch、MatchArm | ✅ mapped | 顺序逻辑 |
| MemoryWrite、MemoryRead | ✅ mapped | 存储器操作 |
| Assertion | ✅ mapped | SVA 断言行 |

已知限制：stream 端口因 canonicalization 展开为多个单独信号而不产生单行 range；同一寄存器多次赋值只记录首次出现的 SeqAssign line range。

### 3.3 SV Trace Comments

```bash
ravel emit-sv --trace-comments <file.rvl>
```

在 emitted SV 中以注释形式嵌入 IntentId 追踪信息。

---

## 4. 证据产物（Evidence Artifacts）

### 4.1 External SV Lint Evidence

`make evidence` 对所有 current gate 的 emitted SV 运行外部 lint 工具，在 `build/evidence/` 下产生证据产物：

| 产物 | 格式 | 说明 |
|---|---|---|
| `build/evidence/iverilog.jsonl` | JSONL | Icarus Verilog `--lint-only` 逐 gate 结果 |
| `build/evidence/verilator.jsonl` | JSONL | Verilator `--lint-only` 逐 gate 结果 |
| `build/evidence/summary.json` | JSON | `ravel.evidence.summary.v1` 摘要：gate 总数、各工具通过数、全部通过标志 |

v0.3 最新 Docker evidence 运行结果（2026-06-04）：

- 门控总数：29
- Icarus Verilog：28/29 通过（`ready_valid_register_slice.rvl` 发出含时钟 SVA，iverilog `--lint-only` 不接受，Verilator 接受）
- Verilator：28/29 通过（`fsm_3state.rvl` case-default lint 警告，Icarus 接受）
- `fsm_round_robin_arbiter_2.rvl` 在 Icarus 和 Verilator 上均通过

### 4.2 SV Lint 独立命令

```bash
# 仅 emit（无需外部工具）
make sv-lint

# 选择 lint 工具
make sv-lint SV_LINT_ARGS="--lint iverilog"
make sv-lint SV_LINT_ARGS="--lint verilator"
make sv-lint SV_LINT_ARGS="--lint yosys --jsonl build/sv_lint.jsonl"
```

支持 `--jsonl` 输出 JSONL 格式证据文件，由 `scripts/sv_lint_current_gates.py` 实现。

---

## 5. 基准测试协议 v1（Benchmark Protocol v1）

### 5.1 JSONL Schema

Benchmark 输出使用 schema `ravel.benchmark.result.v1`，JSONL 格式（每行一个 JSON 对象）。

#### 种子任务

`benchmarks/seed_tasks.csv` 定义任务类别：

| 类别 | 示例任务 | 主指标 |
|---|---|---|
| cold_start | comb、FSM、小顺序逻辑 | parse/static/sim 通过率 |
| protocol | ready_valid、FIFO、skid buffer、arbiter | 协议断言通过率 |
| memory | 单/双端口存储器、memory accumulator | 编译通过 + SV lint |
| control | FSM、仲裁器、流水线 | parse/check 通过率 |
| qor | 流水线算术、资源共享、存储器 | 约束满足率 |
| traceability | 注入错误 | 定位/修复成功率 |

#### Runner 模式

| 模式 | 命令 | 行为 |
|---|---|---|
| `todo` | `uv run python scripts/run_benchmarks.py --mode todo` | 发出占位行（`status: "todo"`） |
| `check` | `uv run python scripts/run_benchmarks.py --mode check` | 对每个任务的 `source_path` 运行 `ravel check --json` |
| `live` | `uv run python scripts/run_benchmarks.py --mode live` | 调用 LLM 生成代码 → check → lint |
| `--repair-rounds N` | 与 `--repair` 联用 | 对 ravel target 任务进行多轮修复 |
| `--replay` | `uv run python scripts/llm_repair_loop.py --replay <jsonl>` | 从 JSONL 确定性重放 diagnostics |

### 5.2 分析工具

```bash
uv run python scripts/analyze_results.py <results.jsonl>
```

输出 JSON 摘要：状态计数、按 target 的通过率、模型统计。

### 5.3 修复循环

```bash
uv run python scripts/llm_repair_loop.py --repair --replay <jsonl> --rounds 3
```

默认基于 stdlib OpenAI-compatible chat completions client；安装 `live` extra 后可使用官方 OpenAI Python SDK client。支持 `--config` 解析脱敏 provider 配置。

### 5.4 当前协议 v1 状态

- JSONL schema 已冻结，不可变向后兼容。
- Runner 支持 `todo`/`check`/`live` 三个 mode。
- 修复循环支持 deterministic `--replay` 和 live `--repair`。
- 不调用 EDA 工具（仿真、综合、形式验证）。
- **当前 benchmark 是 seed scale**：counter-class 和 `satadd_001` 作为 compiler validation gate；pipeline/FIFO/accumulator 等任务仅定义研究目标，不成为 Phase 0 pass/fail 门控。

---

## 6. 已知限制

以下功能是设计目标或后续研究方向，**v0.3 未实现**，不得作为已支持能力宣传。

### 6.1 FIFO 与 Pipeline

- **有限固定深度 FIFO 已支持**：`sync_fifo.rvl` 和 `param_fifo_depth.rvl` 是 limited current gates，均使用 compile-time numeric depth 和 two-port sync_mem。完整任意深度 full FIFO（runtime FIFO depth selection、expression-level memory read）仍是未来目标。
- **有限单级 pipeline 已支持**：`ready_valid_pipeline.rvl` 是 limited current gate，单级显式寄存器和 backpressure hold。多级/可变深度 full pipeline、pipeline stage scheduling、retiming 仍是未来目标。
- `ready_valid_register_slice.rvl` 是显式单寄存器 slice，不代表 FIFO 语义或 memory-backed 队列。`ready_valid_two_slot_buffer.rvl` 是显式双寄存器 buffer，不代表多条目 FIFO。
- 后续 FIFO 设计需要分别实现 arbitrary-depth FIFO、expression-level memory read latency 和 full FIFO review。

### 6.2 形式验证

- **无 formal assertion gate**：`assert` 目前支持 property-parsing SVA immediate / clocked assertion lowering（可 parse 的表达式 → `assert (expr);` 或 clocked `assert property`），`assert never expr` 会 lower 为 negated property；不可 parse 的 property 使用 `RVL0632` 拒绝。这不是 full formal assertion、assume/cover lowering 或 SVA property language 支持。
- 无 Yosys formal 或 SymbiYosys 集成。
- 当前 SVA 输出中 `ready_valid_register_slice.rvl` 包含的 clocked `assert property` 可用作协议验证冒烟测试，但不能作为形式验证覆盖。

### 6.3 CIRCT/MLIR

- **CIRCT/MLIR 集成已刻意推迟**。Docker 镜像不包含 `firtool`、`circt-opt` 或任何 CIRCT 工具链。
- `circt-opt --version` 和 `firtool --version` 不是当前 validation gate。
- 后续 MLIR 后端是 Phase 4+ 路线图内容。

### 6.4 其他

- **多模块 / 层次化实例化**：同一 compile unit 内 named instance、stream flattening wrapper 和 scalar child param override 已有 limited gates；跨 module stream scheduling、package/import 和更完整 backend parameterization 仍不支持。
- **完整参数系统**：`param` 目前支持 decimal literal、此前声明 param reference、`+`/`-` 常量表达式和 `log2ceil` / `clog2` 单参 helper；支持 `sync_mem` 的 `depth=PARAM`、`uWIDTH` / `iWIDTH` vector width、parsed RHS 中的 param 引用，以及同一 compile unit 内 scalar child param override 的 SV `parameter` / `#(...)` lowering。不做 general constant folding、前向引用、symbolic memory depth ranges 或 scalar override 之外的 SV parameterized backend lowering。
- **完整表达式语义**：无完整类型推导、位宽兼容检查、隐式/显式扩展规则。
- **完整 memory method-call surface**：仅支持 statement-level `.write` 和 `ram.read(addr) -> rdata;` 语法糖。expression-level memory read 和完整 read-side method-call 未实现。
- **Arbiter-scale FSM**：`fsm_arbiter.rvl` 仅覆盖 C3 有限 2-request canonical priority arbiter；N-request generic 仲裁器不在 Phase 0 范围内。
- **Memory accumulator**：`memory_accumulator.rvl` 是 D4 有限 current gate；expression-level memory read、ready-valid memory integration 和 full/generic accumulator scheduling 仍是未来目标。
- **Yosys 仿真/综合**：Yosys 不在 Docker 镜像内，不纳入门控。
- **QoR 约束**：面积、Fmax、延迟、吞吐量约束在语法设计中预留，但未用于编译器决策或 SV 输出。

---

## 7. Release 命令速查

### 7.1 完整验证（Docker）

```bash
make docker-build
make docker-validate
```

`make validate` 在容器内执行：

1. `cargo fmt --all --check`
2. `cargo test --workspace`
3. `cargo clippy --workspace --all-targets -- -D warnings`
4. 对所有 Phase 0 MVP gate 和 limited current gates 运行 `check` + `emit-sv`
5. 对 `counter.rvl` 额外运行 `ast-json`
6. `uv lock --check`
7. Python unittest discovery
8. Python 脚本 `--help` smoke test

### 7.2 证据收集（Docker）

```bash
make docker-evidence
```

在 `make validate` 基础上增加：

1. 对所有 current gates 运行 Icarus Verilog lint → `build/evidence/iverilog.jsonl`
2. 对所有 current gates 运行 Verilator lint → `build/evidence/verilator.jsonl`
3. 生成摘要 → `build/evidence/summary.json`

### 7.3 主机验证（Docker 不可用时）

```bash
make validate
```

依赖主机安装的 Rust stable + clippy + rustfmt + Python 3/uv。

### 7.4 SV Lint（可选）

```bash
# 仅发射 SV
make sv-lint

# Icarus lint（需有 iverilog 在 PATH）
make sv-lint SV_LINT_ARGS="--lint iverilog --jsonl build/sv_lint.jsonl"

# Verilator lint
make sv-lint SV_LINT_ARGS="--lint verilator --jsonl build/sv_lint.jsonl"

# Docker 版
make docker-sv-lint SV_LINT_ARGS="--lint iverilog"
```

### 7.5 Benchmark

```bash
# 占位模式
uv run python scripts/run_benchmarks.py --mode todo

# 本地 check 模式
uv run python scripts/run_benchmarks.py --mode check

# 分析已有 JSONL
uv run python scripts/analyze_results.py results.jsonl

# 修复循环（确定性重放）
uv run python scripts/llm_repair_loop.py --replay results.jsonl
```

### 7.6 追踪

```bash
# Intent-level trace map
cargo run -p ravel-cli -- trace-json examples/counter.rvl

# SV line-range trace sidecar
cargo run -p ravel-cli -- sv-trace-json examples/counter.rvl

# SV with trace comments
cargo run -p ravel-cli -- emit-sv --trace-comments examples/counter.rvl
```
