# RavelHDL v0.4 Release Status

更新时间：2026-06-05。

本文档记录 v0.4 发布包的编译器功能门控状态、追踪与证据产物、基准测试协议、语义边界和已知限制。所有状态数据以 `examples/status.json`（schema `ravel.examples.status.v1`）为单一事实来源。

---

## 1. 当前门控（Current Gates）

`examples/` 下每个 `.rvl` 文件在 `status.json` 中标注为三种状态之一。当前门控总计 42 个（1 个 phase0_mvp_gate + 41 个 limited_current_gate），另有 0 个 advanced_design_target。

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
| `examples/ready_valid_register_slice.rvl` | 单条目 registered buffer；使用正则单赋值 next-state 逻辑。**非 FIFO**（见第 7 节） |
| `examples/ready_valid_two_slot_buffer.rvl` | 双槽 registered buffer；显式寄存器和 canonical next-state 逻辑。**非 memory-backed FIFO**（见第 7 节） |
| `examples/ready_valid_fifo4_register_seed.rvl` | 4-deep FIFO-like explicit register seed；无 sync_mem，使用 4 个 data reg + 移位寄存器 valid 逻辑 |

#### FIFO 与 Pipeline（有限门控）

| 示例 | 说明 |
|---|---|
| `examples/sync_fifo.rvl` | **v0.4 新毕业**：固定深度 memory-backed 同步 FIFO，`BASE_DEPTH -> DEPTH` prior-param dependency，two-port sync_mem，显式 rptr/wptr/count。源码使用 `depth=DEPTH` 和 RHS param reference，但非任意深度 full FIFO。 |
| `examples/param_fifo_depth.rvl` | **B4 新增 gate**：compile-time parameterized FIFO depth slice，使用 `DATA_W`、`BASE_DEPTH -> DEPTH`、`log2ceil` 派生 `ADDR_W`、`COUNT_W=ADDR_W+1`、param vector width 和 two-port sync_mem；非 runtime FIFO depth selection 或任意深度 full FIFO。 |
| `examples/ready_valid_pipeline.rvl` | **v0.4 新毕业**：单级 ready/valid pipeline，显式 valid/data 寄存器和 backpressure hold。非多级/可变深度流水线。 |

> **注意**：`sync_fifo.rvl` 和 `ready_valid_pipeline.rvl` 在 v0.3 中为 `advanced_design_target`，v0.4 中已毕业为 `limited_current_gate`；`param_fifo_depth.rvl` 是 B4 后续补齐的参数化 FIFO-depth limited gate。毕业决策见 `docs/v0_4_gate_graduation_policy_zh.md`。

#### C1 多模块与实例化（有限门控）

| 示例 | 说明 |
|---|---|
| `examples/two_module_counter_top.rvl` | 同一文件内 child counter instance，named port connection，多 module SV emission。 |
| `examples/rv_pipeline_two_stage_by_instance.rvl` | 两个 ready/valid-shaped plain-port stage instance 通过内部 wire 连接；非自动 pipeline scheduling。 |
| `examples/fifo_wrapper.rvl` | fixed-depth FIFO core 的 stream instance wrapper，flattened ready/valid SV binding；不使用 parameter override。 |
| `examples/param_instance_override.rvl` | scalar child param override 的 same-file hierarchy gate，lower 为 SV `parameter` / `#(...)` binding；非完整参数系统。 |

#### 存储器累加器

| 示例 | 说明 |
|---|---|
| `examples/memory_accumulator.rvl` | **v0.4 新毕业**：D4 latency-aware FSM 存储器累加器，显式 core sync read + accumulator/result reg。非 expression-level memory read、ready-valid memory integration 或 generic accumulator scheduling。 |
| `examples/memory_accumulator_seed.rvl` | 3-cycle FSM 存储器累加器 seed（read→compute→writeback），显式 addr/data reg + single-port sync_mem。非完整 multi-stage accumulator。 |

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
| `examples/fsm_arbiter.rvl` | C3 有限 2 请求优先级仲裁器 FSM：canonical enum/match 形式，grant mutual exclusion 结构化保持；非 generic N-request arbiter |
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

v0.4 毕业变化：

- `sync_fifo.rvl`（固定深度 memory-backed FIFO）已从 `advanced_design_target` 毕业为 `limited_current_gate`。
- `ready_valid_pipeline.rvl`（单级 pipeline）已从 `advanced_design_target` 毕业为 `limited_current_gate`。
- `fsm_arbiter.rvl`（2-request canonical priority arbiter FSM）已从 `advanced_design_target` 毕业为 `limited_current_gate`。
- `memory_accumulator.rvl`（D4 latency-aware FSM accumulator）已从 `advanced_design_target` 毕业为 `limited_current_gate`。
- 完整任意深度 full FIFO、多级 full pipeline、expression-level memory-read accumulator scheduling 与 generic N-request arbiter 仍是未来目标。

---

## 3. v0.4 语义边界

详见 `docs/v0_4_semantic_boundary_zh.md`。本节为摘要。

### 3.1 ready/valid 协议

- `stream` 端口在 canonicalization 阶段展开为独立 `_valid`/`_data`/`_ready` 信号。
- RHS `.fire` 定义为 `stream.valid && stream.ready`，仅在 RHS 位置合法。
- 字段所有权：输出 stream 的 `.valid`/`.data` 由模块 `drive`，`.ready` 只读；输入 stream 相反。
- 组合 `ready` 允许（直通/透传），编译器不检测组合环。
- backpressure 保持规则：`valid && !ready ⇒ valid(t+1) && data(t+1) == data(t)`。编译器不形式化验证，lint/sim 作为行为证据。

### 3.2 sync memory

- read-first 语义：`read ram[addr] -> rdata;` 返回旧值，`rdata` 在下个 cycle 可见（read latency = 1）。
- `ports=1`：同一 cycle 最多一对 read/write；`ports=2`：同一 cycle 允许两个同类操作。
- 地址冲突行为未定义（同一 cycle 同地址 read/write 由仿真器调度决定）。
- **不支持** expression-level memory read：`ram.read(addr)` 作为 RHS 触发 `RVL0605`。
- `ram.write(addr, data)` 和 `ram.read(addr) -> rdata` 为 statement-level 语法糖。

### 3.3 FIFO

- 仅支持固定深度 `DEPTH = 4` 的 memory-backed 同步 FIFO。
- 实现模式：显式 `rptr`/`wptr`/`count` register + `sync_mem<u32, depth=DEPTH, read_latency=1, ports=2>`；emitter 为 module params 生成 `localparam`（被 same-file child override 的 scalar param 生成 `parameter`），但 memory array range 仍使用 AST 中已求值的 numeric depth。
- full/empty 规则：`count == DEPTH` → full（`in.ready = 0`）；`count == 0` → empty（`out.valid = 0`）。
- 同时 push/pop：`count` 不变，`wptr`/`rptr` 各自前进。
- 代表 gates：`examples/sync_fifo.rvl`、`examples/param_fifo_depth.rvl`。

### 3.4 pipeline

- 仅支持单级 ready/valid pipeline。
- 必须显式声明 hold/forward 寄存器（`valid_reg`/`data_reg`）。
- backpressure 由显式 comb（`fire`/`stall`）+ seq（寄存器更新）逻辑管理。
- **不支持**：`pipeline { }` 语法糖、多级 stage、retiming、stage scheduling。
- 代表 gate：`examples/ready_valid_pipeline.rvl`。

### 3.5 expressions

- 支持：`+`、`-`、`*`、`/`、`%`、`<<`、`>>`、`==`、`!=`、`<`、`>`、`<=`、`>=`、`&&`、`||`、`!`、`&`、`|`、`^`、`~`、`?:`、`zext`/`sext`/`trunc`。
- 不支持：expression-level memory read、arithmetic shift variants（`<<<`/`>>>`）、任意函数调用 / arbitrary cast（`RVL0606` / `RVL0605`）。
- raw RHS 回退策略：v0.4 current gate 禁止依赖 raw RHS string fallback；所有 RHS 必须成功 parse 为 `Expr` AST。`RVL0630` 在检测到 operators 但 parse 失败时触发。

---

## 4. 追踪产物（Trace Artifacts）

`ravel-ir` canonicalization pass 提供两类追踪输出，均通过 CLI 子命令暴露。

### 4.1 Intent-Level Trace Map

```bash
ravel trace-json <file.rvl>
```

输出 JSON 包含 `schema: "ravel.trace_map.v1"` 和 `entries` 映射（IntentId → intent 元数据）。覆盖所有 intent-bearing 节点：module、port、reg、drive、seq assign、comb assign、memory write、memory read、match arm、seq when 等。

Golden 测试覆盖代表性 gate 的 trace-json 输出。

### 4.2 SV Line-Range Trace Sidecar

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

### 4.3 v0.4 新增：FIFO / pipeline Trace 覆盖

v0.4/B4 新增 graduated gate 的 trace 覆盖：

| Gate | trace-json | sv-trace-json | trace comments |
|---|---|---|---|
| `sync_fifo.rvl` | ✅ | ✅ | ✅ |
| `param_fifo_depth.rvl` | ✅ | ✅ | ✅ |
| `param_instance_override.rvl` | ✅ | ✅ | ✅ |
| `ready_valid_pipeline.rvl` | ✅ | ✅ | ✅ |

### 4.4 SV Trace Comments

```bash
ravel emit-sv --trace-comments <file.rvl>
```

在 emitted SV 中以注释形式嵌入 IntentId 追踪信息。

---

## 5. 证据产物（Evidence Artifacts）

### 5.1 External SV Lint Evidence（继承 v0.3）

`make evidence` 对所有 current gate 的 emitted SV 运行外部 lint 工具，并重新运行 Icarus simulation smoke 后在 `build/evidence/` 下产生证据产物：

| 产物 | 格式 | Schema | 说明 |
|---|---|---|---|
| `build/evidence/iverilog.jsonl` | JSONL | — | Icarus Verilog `-g2012 -gsupported-assertions` 逐 gate lint 结果 |
| `build/evidence/verilator.jsonl` | JSONL | — | Verilator `--lint-only` 逐 gate 结果 |
| `build/evidence/summary.json` | JSON | `ravel.evidence.summary.v2` | lint + sim 摘要和 known exceptions |

当前 Docker lint 证据基线（42 gates，由 `make evidence` 按 `examples/status.json` 重算）：

| 工具 | 通过/总数 | 已知例外 |
|---|---|---|
| Icarus Verilog 12.0 | 42/42 | 使用 `-gsupported-assertions` 解析 current-gate clocked SVA |
| Verilator 5 | 42/42 | FIFO width-compare lowering 和 enum match default lowering 已消除当前 warning |

### 5.2 SV Simulation Smoke Evidence（v0.4 新增）

v0.4 引入 SV 仿真冒烟证据作为新增证据类别：

```bash
make sim-smoke          # 冒烟仿真（需 Icarus Verilog 在 PATH）
make docker-sim-smoke   # Docker 内冒烟仿真
```

| 产物 | 格式 | 说明 |
|---|---|---|
| `build/evidence/sim_smoke.jsonl` | JSONL | 逐 gate 仿真冒烟结果（`run_ok` 字段） |
| `build/evidence/sim_summary.json` | JSON | 仿真冒烟摘要（`ravel.sim_smoke.summary.v1`） |

仿真冒烟流程：

1. 对每个 current gate 发射 SV。
2. 使用 Icarus Verilog（`iverilog` + `vvp`）编译并执行最小仿真。
3. 仿真执行 reset → 若干 cycle → 检查基本不变量。
4. 不要求覆盖 corner case、不要求 functional coverage、不要求 protocol checker pass。
5. 仅提供 "generated SV compiles and simulates without crash" 的证据。

### 5.3 Evidence Summary v2 Schema（v0.4）

`build/evidence/summary.json` 在 v0.4 使用扩展 schema `ravel.evidence.summary.v2`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `schema` | string | `"ravel.evidence.summary.v2"` |
| `lint.total_gates` | integer | lint 覆盖门控总数 |
| `lint.iverilog_ok` | integer | Icarus 通过数 |
| `lint.verilator_ok` | integer | Verilator 通过数 |
| `lint.all_ok` | boolean | lint 全部通过标志 |
| `sim.total_gates` | integer | sim-smoke JSONL 总行数 |
| `sim.total_testbenches` | integer | 实际有 testbench 的 gate 数 |
| `sim.ok` | integer | **v0.4 新增**：仿真冒烟通过数 |
| `sim.failed` | integer | **v0.4 新增**：仿真冒烟失败数 |
| `sim.skipped_gates` | integer | **v0.4 新增**：无 testbench 跳过数 |
| `sim.all_ok` | boolean | 所有实际 testbench 通过标志 |
| `known_exceptions` | array | lint/sim 已知失败或例外列表 |
| `all_ok` | boolean | lint + sim 全部通过标志 |

v1 schema（`ravel.evidence.summary.v1`，仅 `total_gates`/`iverilog_ok`/`verilator_ok`/`all_ok`）保持向后兼容读取。

### 5.4 SV Lint 独立命令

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

## 6. 基准测试协议 v2（Benchmark Protocol v2）

v0.4 基准测试协议从 v1 扩展至 v2。v1 JSONL 输出保持向后兼容。

### 6.1 JSONL Schema（`ravel.benchmark.result.v2`）

v2 schema 在 v1 公共字段基础上新增 per-stage 字段：

#### 公共字段（同 v1）

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `schema` | string | 是 | `"ravel.benchmark.result.v2"` |
| `task_id` | string | 是 | 来自 seed_tasks.csv |
| `status` | string | 是 | `todo` / `check_pass` / `check_failed` / `runner_failed` |
| `category` | string | 是 | 来自 seed_tasks.csv |
| `name` | string | 是 | 来自 seed_tasks.csv |
| `target` | string | 是 | `ravel` 或 `systemverilog` |
| `git_commit` | string | 是 | Git HEAD commit hash |
| `compiler_version` | string | 是 | 编译器版本号 |

#### v2 新增：per-stage 字段

| 字段 | 类型 | 必需 | 说明 |
|---|---|---|---|
| `parse_ok` | boolean | ravel 目标 | `ravel check --json` parse 阶段通过 |
| `check_ok` | boolean | ravel 目标 | `ravel check --json` check 阶段通过 |
| `emit_ok` | boolean | ravel 目标 | `ravel emit-sv` 成功产出 SV |
| `lint_ok` | boolean 或 null | `--lint` 时 | SV lint 通过（Icarus/Verilator） |
| `lint_tool` | string 或 null | `--lint` 时 | `iverilog` / `verilator` |
| `sim_ok` | boolean 或 null | `--sim` 时 | **v0.4 新增**：仿真冒烟通过 |
| `sim_tool` | string 或 null | `--sim` 时 | **v0.4 新增**：`icarus` |
| `sim_status` | string 或 null | `--sim` 时 | `pass`、`no_testbench`、`tool_missing` 或具体失败阶段 |

#### v1 向后兼容

v1 schema（`ravel.benchmark.result.v1`）的 JSONL 输出可被 v2 工具链读取。`parse_ok`/`check_ok`/`emit_ok`/`lint_ok`/`sim_ok`/`sim_status` 字段缺失时视为 `null`。

### 6.2 种子任务

`benchmarks/seed_tasks.csv` 定义任务类别：

| 类别 | 示例任务 | 主指标 |
|---|---|---|
| cold_start | comb、FSM、小顺序逻辑 | parse/static/sim 通过率 |
| protocol | ready_valid、FIFO、skid buffer、arbiter | 协议断言通过率 |
| memory | 单/双端口存储器、memory accumulator | 编译通过 + SV lint |
| control | FSM、仲裁器、流水线 | parse/check 通过率 |
| qor | 流水线算术、资源共享、存储器 | 约束满足率 |
| traceability | 注入错误 | 定位/修复成功率 |

### 6.3 Runner 模式

| 模式 | 命令 | 行为 |
|---|---|---|
| `todo` | `uv run python scripts/run_benchmarks.py --mode todo` | 发出占位行（`status: "todo"`） |
| `check` | `uv run python scripts/run_benchmarks.py --mode check` | 对每个任务的 `source_path` 运行 `ravel check --json` |
| `replay` | `uv run python scripts/run_benchmarks.py --mode replay --replay-input prior.jsonl` | no-model JSONL replay，按 `task_id` 重跑 prior `source_path` |
| `live` | `uv run python scripts/run_benchmarks.py --mode live --temperature 0.0` | 调用 LLM 生成代码 → check → lint → sim |
| `--repair-rounds N` | 与 `--repair` 联用 | 对 ravel target 任务进行多轮修复 |
| `--replay` | `uv run python scripts/llm_repair_loop.py --replay <fixture-or-dir>` | 确定性重放单 fixture 或 protocol/FIFO fixture 目录 |

### 6.4 分析工具

```bash
uv run python scripts/analyze_results.py <results.jsonl>
```

输出 JSON 摘要：状态计数、按 target 的通过率、模型统计。

### 6.5 修复循环

```bash
uv run python scripts/llm_repair_loop.py --replay tests/fixtures/repair
uv run python scripts/llm_repair_loop.py --repair repair_task.json --max-iters 3
```

默认基于 stdlib OpenAI-compatible chat completions client；安装 `live` extra 后可使用官方 OpenAI Python SDK client。支持
`--config` 解析脱敏 provider 配置。目录 replay 输出 schema
`ravel.repair_eval.v2`，用于统计 protocol/FIFO diagnostic coverage，并记录与
benchmark v2 对齐的 replay stage fields（`parse_ok`、`check_ok`、
`repair_iters`、`diagnostics_count` 等）。

### 6.6 当前协议状态

- v2 JSONL schema 已冻结，向后兼容 v1。
- Runner 支持 `todo`/`check`/`replay`/`live` 四个 mode。
- 修复循环支持 deterministic 单 fixture / 目录 `--replay` 和 live `--repair`。
- v0.4 新增 sim-smoke 可选阶段（`--sim icarus`）；综合/QoR 通过
  `make synthesis-qor-smoke` 记录代表性 smoke summary 和 `qor_metrics`
  schema（area / LUT / cell count / Fmax / latency / throughput / warnings）。
  Yosys 不可用时显式 `skipped_no_yosys`，area/Fmax 等 synthesis-derived
  字段保持 `null`，不作为 QoR 改善结论。
- **当前 benchmark 是 seed scale**：counter-class 和 `satadd_001` 作为 compiler validation gate；pipeline/FIFO/accumulator 等任务仅定义研究目标，不成为 Phase 0 pass/fail 门控。

---

## 7. 已知限制

以下功能是设计目标或后续研究方向，**v0.4 未实现**，不得作为已支持能力宣传。

### 7.1 FIFO 与 Pipeline

- **有限固定深度 FIFO 已支持**：`sync_fifo.rvl` 是 limited current gate，使用 `BASE_DEPTH -> DEPTH` prior-param dependency 和 two-port sync_mem；`param_fifo_depth.rvl` 进一步锁定 compile-time FIFO depth / width dependency gate。源码可引用这些常量 param，但完整任意深度 full FIFO（runtime FIFO depth selection、expression-level memory read）仍是未来目标。
- **有限单级 pipeline 已支持**：`ready_valid_pipeline.rvl` 是 limited current gate，单级显式寄存器和 backpressure hold。多级/可变深度 full pipeline、pipeline stage scheduling、retiming 仍是未来目标。
- `ready_valid_register_slice.rvl` 是显式单寄存器 slice，不代表 FIFO 语义或 memory-backed 队列。`ready_valid_two_slot_buffer.rvl` 是显式双寄存器 buffer，不代表多条目 FIFO。`ready_valid_fifo4_register_seed.rvl` 是 4-deep register-based seed，不代表 memory-backed FIFO。
- 后续 FIFO 设计需要分别实现 arbitrary-depth FIFO、expression-level memory read latency 和 full FIFO review。

### 7.2 形式验证

- **无 formal assertion gate**：`assert` 目前支持 property-parsing SVA immediate / clocked assertion lowering（可 parse 的表达式 → `assert (expr);` 或 clocked `assert property`），`assert never expr` 会 lower 为 negated property；不可 parse 的 property 使用 `RVL0632` 拒绝。这不是 full formal assertion、assume/cover lowering 或 SVA property language 支持。
- 有 `make formal-yosys-smoke` 的外部 formal-readiness / skip evidence：
  该目标输出 `build/evidence/formal_yosys_summary.json`，记录 Yosys /
  SymbiYosys 可用性、Yosys formal-read 状态和 proof skip 状态。新增
  `make formal-yosys-sat-smoke` 可显式运行 Yosys depth-limited SAT；
  `make formal-yosys-mutant-smoke` 可运行 negative-control mutant-fail smoke。
  这些都不是 completed Yosys/SymbiYosys proof gate。
- 当前 SVA 输出中 `ready_valid_register_slice.rvl` 包含的 clocked `assert property` 可用作协议验证冒烟测试；`make formal-smoke` 另有 Python bounded state-space summary 覆盖 FIFO ordering、ready/valid hold、arbiter mutual exclusion/rotation 和 simple FSM reachability，但不能作为 Yosys/SymbiYosys 形式验证覆盖。

### 7.3 CIRCT/MLIR

- **CIRCT/MLIR 集成已刻意推迟**。Docker 镜像不包含 `firtool`、`circt-opt` 或任何 CIRCT 工具链。
- `circt-opt --version` 和 `firtool --version` 不是当前 validation gate。
- 后续 MLIR 后端是 Phase 4+ 路线图内容。

### 7.4 其他

- **多模块 / 层次化实例化**：同一 compile unit 内 named instance、stream flattening wrapper 和 scalar child param override 已有 limited gates；跨 module stream scheduling、package/import 和更完整 backend parameterization 仍不支持。
- **完整参数系统**：`param` 目前支持 decimal / `0b` / `0x` / sized based integer literal、此前声明 param reference、`+` / `-` / `*` / `/` / `%` 常量表达式和 `log2ceil` / `clog2` 单参 helper；支持 `sync_mem` 的 `depth=PARAM`、`uWIDTH` / `iWIDTH` vector width、parsed RHS 中的 param 引用，以及同一 compile unit 内 scalar child param override 的 SV `parameter` / `#(...)` lowering；SystemVerilog emitter 会生成 module-local `localparam`，被 override 的 child param 生成 `parameter`。不做 general constant folding、前向引用、symbolic memory depth ranges 或 scalar override 之外的 parameterized backend lowering。
- **完整表达式语义**：无完整类型推导、位宽兼容检查、隐式/显式扩展规则。当前只覆盖 arithmetic / shift / bitwise 的保守 exact-match 小切片，不代表完整 SystemVerilog 表达式语义。
- **Expression-level memory read**：`ram.read(addr)` 作为 RHS 表达式不支持，触发 `RVL0605`。仅支持 statement-level read 语法糖。
- **Arbiter-scale FSM**：`fsm_arbiter.rvl` 仅覆盖 C3 有限 2-request canonical priority arbiter；N-request generic 仲裁器不在 Phase 0 范围内。
- **Memory accumulator**：`memory_accumulator.rvl` 是 D4 有限 current gate；`memory_accumulator_seed.rvl` 是 3-cycle limited seed。expression-level memory read、ready-valid memory integration 和 full/generic accumulator scheduling 仍是未来目标。
- **Yosys 仿真/综合**：Yosys 不在 Docker 镜像内，不作为 Phase 0 必需工具；
  `make synthesis-qor-smoke` 只记录可复现 smoke 状态、`qor_metrics` schema
  和 structural proxy metrics，Yosys 不可用时不产生 synthesis-derived QoR
  claim。
- **QoR 约束**：面积、Fmax、延迟、吞吐量约束在语法设计中预留，但未用于编译器决策或 SV 输出。

---

## 8. Release 命令速查

### 8.1 快速本地门控

```bash
make validate           # fast local gate（fmt + test + clippy + check/emit-sv for all current gates + uv lock + Python tests）
```

`make validate` 执行：

1. `cargo fmt --all --check`
2. `cargo test --workspace`
3. `cargo clippy --workspace --all-targets -- -D warnings`
4. 对所有 current gate 运行 `check` + `emit-sv`（含 v0.4 新毕业的 `sync_fifo.rvl`、`ready_valid_pipeline.rvl`、C3 `fsm_arbiter.rvl`、D4 `memory_accumulator.rvl`、B4 `param_fifo_depth.rvl` 和 C1 `param_instance_override.rvl`）
5. 对 `counter.rvl` 额外运行 `ast-json`
6. `uv lock --check`
7. Python unittest discovery
8. Python 脚本 `--help` smoke test

### 8.2 证据收集

```bash
make evidence           # lint evidence（Icarus + Verilator）+ simulation smoke summary
make sim-smoke          # simulation smoke only（Icarus vvp）
```

`make evidence` 在 `make validate` 基础上增加：

1. 对所有 current gates 运行 Icarus Verilog lint → `build/evidence/iverilog.jsonl`
2. 对所有 current gates 运行 Verilator lint → `build/evidence/verilator.jsonl`
3. 生成摘要 → `build/evidence/summary.json`（schema `ravel.evidence.summary.v2`）

`make sim-smoke`（v0.4 新增）：

1. 对所有 current gates 发射 SV
2. 使用 Icarus Verilog 编译并执行最小仿真冒烟
3. 输出 `build/evidence/sim_smoke.jsonl`
4. 更新 `build/evidence/sim_summary.json` 和 `build/evidence/summary.json`

### 8.3 产物覆盖检查

```bash
make artifact-check     # artifact coverage check
```

`make artifact-check`（v0.4 新增，v0.5 扩展）检查所有 current gate 的：

- Expression support matrix 文档覆盖，并递归检查 typed expression metadata
- Parser v1 block-tree parser 可接受所有 current gates，并输出稳定
  `ravel.parser_v1_block_tree.v1` schema
- Golden SV 文件存在
- Golden AST JSON 文件存在
- Golden trace JSON 文件存在
- Golden SV trace JSON 文件存在
- Golden format 文件存在
- Golden typed-ast-json 文件存在
- Golden typed-ast-json 中 assignments、drives、conditions、memory operations、
  match subjects 和 assertions 的 expression object 不为 raw/null fallback

### 8.4 完整发布门控

```bash
make release-check      # full release gate（validate + artifact-check/parser-v1/expression matrix + semantic closure + protocol/formal/fifo/synthesis-QoR evidence + claim-check + evidence + sim-smoke + release consistency tests）
```

`make release-check` 依次执行：

1. `make validate`
2. `make artifact-check`
   - `make expression-support-matrix`
   - `make parser-v1-current-gates`
3. `make protocol-evidence`
4. `make fifo-depth-evidence`
5. `make formal-smoke`
6. `make formal-yosys-smoke`
7. `make synthesis-qor-smoke`
8. `make formal-yosys-mutant-smoke`
9. `make live-benchmark-coverage-summary`
10. `make claim-check`
11. `make semantic-closure-summary`
12. `make evidence`
13. `make sim-smoke`
14. Release status consistency tests（`test_release_status`、`test_example_status`、`test_project_status`、`test_validation_doc`）

### 8.5 Paper / Artifact 输出

```bash
make paper-tables       # 生成 build/paper/tables/
make paper-figures      # 生成 build/paper/figures/
make artifact           # release-check + paper outputs + build/release_artifacts/MANIFEST.json
```

`make artifact` 会生成 paper-facing Markdown tables、Mermaid figure source 和 release artifact manifest。`build/release_artifacts/MANIFEST.json` 使用 `ravel.release_artifact_manifest.v1` schema，记录复制的 source truth files、docs snapshot、goldens、evidence summaries、synthesis/QoR smoke summary、live benchmark coverage summary、paper outputs、commit hash、git tags、Docker digest 和工具版本。若 `build/evidence/` 下存在额外 live benchmark、live repair、LLM reviewer pilot 或 LLM trace-localization pilot 的 JSONL/summary 文件，artifact builder 会把这些已执行的 raw evidence 一并复制；这些文件仍保留各自的 claim boundary。LLM reviewer evidence 可替代当前 P6 surrogate review gate，但不能写成真人参与者结果或 human-review superiority；其他 pilot 文件也不能替代完整 live LLM 或 trace-repair ablation 实验。
`make ccf-a-readiness-report` 额外生成 `build/evidence/ccfa_readiness_report.jsonl`
和 `build/evidence/ccfa_readiness_report.json`，把 P0-P8 CCF-A readiness
workstream 绑定到实际 artifact path、validation command 和保守验收状态；它是
paper-readiness ledger，不替代 listed commands 的实际执行日志。

### 8.6 Docker 命令

```bash
make docker-build
make docker-validate            # Docker-based validation
make docker-evidence            # Docker-based lint + simulation evidence
make docker-sim-smoke           # Docker-based simulation smoke only
make docker-synthesis-qor-smoke # Docker-based synthesis/QoR smoke summary
make docker-formal-yosys-smoke  # Docker Yosys-readiness formal smoke; proof may still be skipped without sby
make docker-formal-yosys-sat-smoke # Docker Yosys depth-limited SAT smoke
make docker-formal-yosys-mutant-smoke # Docker Yosys mutant-fail smoke
make docker-release-check       # containerized release gate
make docker-artifact            # containerized artifact bundle generation
make docker-release-evidence    # host-side Docker gate log capture + JSON summary
```

`make docker-release-evidence` 会先运行 `make docker-release-check`，成功后再运行
`make docker-artifact`，并把 stdout/stderr 归档为
`build/evidence/docker_release_check.*.log` 和
`build/evidence/docker_artifact.*.log`，同时写出
`build/evidence/docker_release_evidence_summary.json`（schema
`ravel.docker_release_evidence.v1`）。该 summary 只说明 Docker 复现门控的
pass/fail/skip 状态，不替代 live LLM、人类参与者、formal proof 或 QoR improvement
证据。

### 8.7 可选 SV Lint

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

### 8.8 Benchmark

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

### 8.8 追踪

```bash
# Intent-level trace map
cargo run -p ravel-cli -- trace-json examples/counter.rvl

# SV line-range trace sidecar
cargo run -p ravel-cli -- sv-trace-json examples/counter.rvl

# SV with trace comments
cargo run -p ravel-cli -- emit-sv --trace-comments examples/counter.rvl
```

---

## 9. 产物清单（Artifact Inventory）

### 9.1 源码

| 产物 | 说明 |
|---|---|
| Source commit | `<git-commit-hash-placeholder>` |
| `examples/*.rvl` (41 current gates) | RavelHDL 源文件 |

### 9.2 Emitted SV

对全部 current gate 的 `ravel emit-sv` 产物（`tests/golden/<name>.sv`），Golden 测试锁定输出契约。

### 9.3 Golden JSON 文件

| 产物 | Schema | 说明 |
|---|---|---|
| `tests/golden/ast_<name>.json` | `ravel.ast.v1` | AST JSON golden |
| `tests/golden/typed_ast_<name>.json` | `ravel.typed_ast.v1` | Typed AST JSON golden |
| `tests/golden/format_<name>.rvl` | — | Canonical format golden |

### 9.4 Trace JSON

| 产物 | Schema | 说明 |
|---|---|---|
| `tests/golden/trace_<name>.json` | `ravel.trace_map.v1` | Intent-level trace map |
| `tests/golden/sv_trace_<name>.json` | `ravel.sv_trace.v1` | SV line-range trace sidecar |

v0.4 新增覆盖：`sync_fifo.rvl`、`param_fifo_depth.rvl`、`param_instance_override.rvl`、`ready_valid_pipeline.rvl` 和 `memory_accumulator.rvl`。

### 9.5 Evidence JSONL

| 产物 | 说明 |
|---|---|
| `build/evidence/iverilog.jsonl` | Icarus Verilog lint 逐 gate 结果 |
| `build/evidence/verilator.jsonl` | Verilator lint 逐 gate 结果 |
| `build/evidence/sim_smoke.jsonl` | **v0.4 新增**：仿真冒烟逐 gate 结果 |
| `build/evidence/protocol/ready_valid_hold_monitor.sv` | ready/valid hold monitor skeleton |
| `build/evidence/protocol/ready_valid_monitor_bindings.sv` | per-stream ready/valid monitor bind skeletons |
| `build/evidence/protocol/fifo_property_skeleton.sv` | FIFO property skeleton |

### 9.6 Evidence Summary JSON

| 产物 | Schema | 说明 |
|---|---|---|
| `build/evidence/summary.json` | `ravel.evidence.summary.v2` | Lint + sim 证据摘要 |
| `build/evidence/behavior_evidence_summary.json` | `ravel.behavior_evidence.summary.v1` | current-gate behavior evidence 聚合摘要：lint/sim、protocol monitor 正例、mutant detection、FIFO depth、bounded formal-smoke |
| `build/evidence/protocol_summary.json` | `ravel.protocol_evidence.v1` | ready/valid monitor skeleton、bind skeleton、checker invalid fixture、FIFO property skeleton 和 mutant fixture 摘要 |
| `build/evidence/formal_yosys_summary.json` | `ravel.formal_yosys_smoke.v1` | Yosys/SymbiYosys readiness / skip 摘要；无 successful SBY rows 时不构成 formal proof |
| `build/evidence/formal_yosys_mutants_summary.json` | `ravel.formal_yosys_mutant.summary.v1` | negative-control formal mutant-fail smoke；Yosys 不可用时显式 skip，Yosys 可用时要求 expected proof failures 被 SAT 检出 |
| `build/evidence/synthesis_qor_summary.json` | `ravel.synthesis_qor_smoke.v1` | representative synthesis/QoR smoke 状态；Yosys 不可用时记录 `skipped_no_yosys` |
| `build/evidence/ccfa_readiness_report.json` | `ravel.ccfa_readiness_report.v1` | P0-P8 CCF-A readiness 证据账本；记录完成项、partial/unmet 项和 critical gaps |

### 9.7 Benchmark Results JSONL

| 产物 | Schema | 说明 |
|---|---|---|
| `results.jsonl`（或自定义路径） | `ravel.benchmark.result.v2` | 基准测试运行结果 |

### 9.8 Release Status

| 产物 | 说明 |
|---|---|
| `docs/v0_4_release_status_zh.md` | 本文档 |
| `docs/v0_4_semantic_boundary_zh.md` | 语义边界文档 |
| `docs/v0_4_gate_graduation_policy_zh.md` | 门控毕业策略 |
| `docs/v0_4_baseline_audit_zh.md` | Baseline 审计 |
| `docs/v0_4_arbiter_graduation_decision_zh.md` | Arbiter 毕业决策 |
| `docs/v0_4_accumulator_graduation_decision_zh.md` | Accumulator 毕业决策 |
| `docs/repair_eval_protocol_v0_4_zh.md` | protocol/FIFO repair replay 评估口径 |
| `examples/status.json` | 机器可读示例状态索引（`ravel.examples.status.v1`） |
| `PROJECT_MANIFEST.json` | 项目清单 |

---

## 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v0.3 | 2026-06-04 | 初始 release status，29 current gates，4 advanced targets |
| v0.4 | 2026-06-05 | sync_fifo、param_fifo_depth、param_instance_override、ready_valid_pipeline、fsm_arbiter、fsm_priority_arbiter_4、fsm_priority_arbiter_8 和 memory_accumulator 毕业/补齐为 limited_current_gate；SV sim smoke evidence；artifact-check + release-check gate；evidence summary v2 schema；benchmark protocol v2；semantic boundary 文档 |
