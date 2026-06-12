# RavelHDL Phase 0 项目状态

更新时间：2026-06-04。

## 项目定位

RavelHDL 是一门面向 LLM 辅助 RTL 生成的人类可审查硬件意图语言，用于在确定性降到可综合 RTL 之前，将协议行为、微架构选择、验证属性、QoR 约束和源码追踪信息显式化。当前仓库是小型编译器/研究系统的 Phase 0 基线：

- Rust 是可信编译器核心，负责 parser、AST、checker、diagnostics 和 SystemVerilog emission。
- Python 是 benchmark、analysis 和 LLM repair harness。
- CIRCT/MLIR 是后续后端方向，不是 day-one blocker。
- Windows 宿主机主要作为编辑器和 Docker Desktop 运行环境；Rust/Python/EDA 依赖优先放在 Ubuntu 24.04 容器内统一管理。

项目不声称“新语言天然更适合 LLM”。新版研究问题是：在几乎没有预训练语料的情况下，低熵语法、canonical profile、grammar-constrained generation、compiler diagnostics、protocol/property/QoR intent 和 traceability 能否让 LLM 生成的硬件更易审查、更易验证、更易优化和更易修复。

## 当前支持能力

当前 seed compiler 已经能跑通 `examples/counter.rvl` 的最小端到端路径：

- parser API 与 `ravel check` 已支持一个文件中多个独立 top-level `module`，并逐个汇总 checker diagnostics；`emit-sv`、`format`、`trace-json`、`typed-ast-json` 等其他 CLI 子命令仍以单个 `module` 为输入。
- 解析 `input` / `output` port、`reg ... reset ...`、`seq on rising(clk) reset rst { ... }`、`drive ... = ...;`。
- 对重复符号、未驱动输出、非法 `:=` 目标、重复 seq assignment、clock/reset 类型、single clock/reset domain policy、RHS 未声明标识符和当前表达式小切片做基础检查。
- 输出简单 SystemVerilog，包括 port declaration、register declaration、`always_ff` reset branch 和 continuous assign。
- `ravel` 与 `ravelc` 两个 binary 共享同一 CLI driver；`format` 子命令可预览 canonical source 到 stdout。
- Python benchmark / analysis / repair-loop 脚本已从 harness skeleton 迭代为可用工具链：benchmark runner 支持 placeholder mode 和 no-model local check mode，repair-loop 支持 deterministic JSON replay（`--replay`）和 live LLM repair（`--repair`，默认可用 stdlib OpenAI-compatible chat completions client，安装 `live` extra 后可用官方 OpenAI Python SDK），并能解析脱敏的 provider config。

已有但仅为有限骨架的能力：

- `wire` / `comb` 是 v0.1 limited seed surface：parser/AST 接收 `wire name: type;` 和 `comb { lhs = rhs; }`，checker 检查 LHS 是否为已声明 wire、是否重复赋值、是否错误赋给 output/reg/input、是否存在直接自依赖或 module-local wire dependency cycle、declared wire 是否有 explicit driver、以及 wire 是否同时被 `comb` 和 module-scope `drive` 驱动，并对 RHS 做保守未声明标识符扫描和当前 parsed expression 小切片检查；SystemVerilog emitter 生成 wire declaration 和 `always_comb`。多数 RHS 语义仍是有限 parsed expression slice，没有完整表达式 parser、完整宽度/类型检查、完整 CFG latch 分析或综合 gate。
- `assert` 目前支持 property-parsing SVA immediate / clocked assertion lowering：parser 尝试将 property 字符串 parse 为 Expr，并支持 `assert never expr;` 作为 negated boolean property；checker 对不可解析的 assertion property 报告 `RVL0632`，避免 current gate 静默降级；SystemVerilog emitter 在 property 可 parse 时生成 `assert (expr);` 或 `assert property (@(posedge clk) disable iff (rst) (expr));`。这不是 full formal assertion 或 coverage/monitor generation。
module-scope `enum` declaration 和 minimal enum-state sequential `match` / FSM slice 已进入 parser/AST/checker/formatter/ast-json/SystemVerilog emission，当前 gates 是 `examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl`、`examples/fsm_memory_guarded.rvl`、`examples/fsm_priority_arbiter_2.rvl`、`examples/fsm_priority_arbiter_4.rvl`、`examples/fsm_priority_arbiter_8.rvl`、`examples/fsm_round_robin_arbiter_2.rvl`、`examples/memory_accumulator.rvl` 和 `examples/memory_accumulator_seed.rvl`；
- module-scope `param NAME: type = const_expr;` 目前是 parser/AST/formatter skeleton 加窄的常量表达式 slice：parser 接受 decimal literal、`0b` / `0x` literal、sized based integer literal、此前声明 param reference、`+` / `-` / `*` / `/` / `%` 和 `log2ceil` / `clog2` 单参 helper，param 常量表达式 u32 overflow 诊断为 `RVL0011`，负值 signed literal 和除零仍按 unsupported parameter expression 诊断；`sync_mem` declaration 的 `depth=PARAM` 可引用此前声明并可求值的 param，`uWIDTH` / `iWIDTH` vector width 可引用此前声明的正值 param，未知 param 和 bad width 诊断为 `RVL0011`；checker 还允许该类 param 作为只读 RHS 常量参与当前 parsed expression slice，并在 comparison 中复用 contextual integer literal fit 检查；SystemVerilog emitter 会为 module params 生成 module-local `localparam`，同一 compile unit 内被 child instance override 的 scalar param 会生成 SV `parameter` 并由 parent instance 生成 `#(...)` binding；`examples/param_fifo_depth.rvl` 是 B4 compile-time FIFO-depth limited gate，覆盖 `BASE_DEPTH -> DEPTH -> ADDR_W -> COUNT_W` dependency、`log2ceil`、param vector width 和 two-port `sync_mem` depth；`examples/param_instance_override.rvl` 是 C1 same-file scalar child parameter override limited gate；memory array depth 和 vector width 仍使用 AST 中已求值的 numeric value，不支持 general constant folding、前向引用、symbolic memory depth lowering、parameterized port-width recomputation 或完整参数系统；它不是任意深度 FIFO 或完整参数系统 gate。
- `instance name: Module { ... }` 是 C1 limited hierarchy surface：parser/AST/formatter 接受 instance block、`param NAME = const_expr;` override 和 `connect child = parent;` named connection；`ravel check` 对同一 compile unit 建立 module symbol table，诊断 duplicate / unknown module、missing child port/stream、unknown child endpoint、unknown parent signal、direction mismatch、type mismatch 和 param override mismatch，并把 child output connection 计入 parent output/wire driver coverage；`emit-sv` 已能输出同一文件内多个 module、普通 named-port instance、flattened ready/valid stream instance connection，以及 scalar child param override 的 SV `#(...)` binding；`trace-json` / `sv-trace-json` 已支持 compile-unit ID 空间和 instance intent。当前还没有跨 module stream scheduling 或 scalar override 之外的 parameterized backend lowering。当前 C1 gates 是 `examples/two_module_counter_top.rvl`、`examples/rv_pipeline_two_stage_by_instance.rvl`、`examples/fifo_wrapper.rvl` 和 `examples/param_instance_override.rvl`。
- `tests/golden/counter.sv` 覆盖 counter-class subset；`tests/golden/limited_wire_comb_assert.sv` 锁定 limited wire/comb 的 emitter contract 和 `assert never expr` 的 negated SVA lowering。
- `ravel-format` library crate 已能把 counter-class、current limited gate examples 和 limited `wire` / `comb` / `assert` AST 渲染为 canonical source；CLI `format` 目前只做 stdout preview，不写回文件。
- `ravel-ast` / `ravel-parser` 已有 internal seed `Expr` AST、assignment target ref AST、identifier reference walker 和 `parse_expr` API；assignment AST nodes 会在可解析时携带 serde-skipped parsed RHS 和 target refs。`parse_expr` 已有 field access 和 method-call AST foundation；declared ready/valid stream fields 与 RHS `.fire` helper 已进入 minimal passthrough slice，其他 RHS field access 报告 `RVL0603`，其他 LHS field target 报告 `RVL0604`，RHS method call 报告 `RVL0605`，非 width-helper RHS call / arbitrary cast 报告 `RVL0606`；statement-level `ram.write(addr, data);` 会 desugar 为现有 core `MemoryWrite`，其他 statement-level memory method call 继续报告 parser diagnostic `RVL0010`。`ast-json` 仍只暴露 raw RHS 和 raw LHS，checker 已优先使用 parsed RHS refs、验证 `zext` / `sext` / `trunc` call shape、operand type 和 width direction、推导 direct helper-call result type 以检查 assignment compatibility、检查 decimal/based/sized/signed integer literal 是否能放入当前支持的 `bit` / `uN` / `iN` context、检查 simple identifier assignment compatibility、推导 exact-match arithmetic `+` / `-` / `*` / `/` / `%` result type、检查 shift `<<` / `>>` lhs 和 shift amount、检查 bitwise `&` / `|` / `^` / `~` operand、检查 comparison operands 和 contextual integer literals（含求值后的 param RHS）、检查 ternary condition / branch types 以及 ternary contextual integer literals、检查 boolean operator operands，支持 enum register target 下同一 enum type 的单行 ternary branch typing，并支持 enum-typed signal 与同 enum variant / same-typed enum signal 的 `==` / `!=` comparison；emitter 已 lower direct `zext` / `sext` / `trunc(identifier, width)` RHS、supported arithmetic / shift / bitwise expressions、supported comparison expressions（含 param localparam/parameter reference）、supported enum equality/inequality comparisons、supported ternary expressions、supported enum-target ternary assignments、supported boolean expressions、declared ready/valid stream fields 和 RHS `.fire` helper，并对 emitted SystemVerilog identifiers 做关键字规避和 flatten collision 去重；非 parsed RHS 不再属于 `emit-sv` supported path，会被 checker 或 backend support check 拒绝。`examples/saturating_add.rvl` 已有 checked SystemVerilog golden gate。
- `seq` 内的一层 `when expr { ... }`、`when expr { ... } else { ... }`、`else if` parser sugar 和自然递归 nested `when` guard 已支持：条件必须是 `bool` 或 one-bit signal，错误使用 `RVL0310`；`else if` 会 canonicalize 为 nested `else { when ... }` AST/source，formatter 不保留 surface sugar；`when` branch 内目前支持普通 seq assignment 和 core-style sync memory read/write；同一个 `when/else` 的 true/else branch 可互斥赋值同一 register 或使用同一 sync memory read/write owner，但 top-level/sibling/parent-child owner 仍冲突；不支持超过 `fsm_minimal` / `fsm_memory` / `fsm_memory_guarded` 的 full `match` / FSM surface。当前 gates 是 `examples/ready_valid_when.rvl`、`examples/seq_when_else.rvl`、`examples/seq_when_else_memory.rvl`、`examples/seq_else_if.rvl`、`examples/nested_seq_when.rvl`、`examples/deep_nested_seq_when.rvl`、`examples/nested_sync_memory.rvl`、`examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl`、`examples/fsm_memory_guarded.rvl` 和 `examples/guarded_sync_memory.rvl`。
- `stream name: input|output ready_valid<T>;` 的 limited ready/valid slices 已支持：checker 注册 `.valid` / `.ready` / `.data` field-level symbols，RHS `.fire` helper 推导为 `bit`，使用 `RVL0701`-`RVL0708` 报告 unknown field、wrong direction、missing module-owned field drive、bare stream RHS、duplicate field drive、`.fire` 非 RHS 用法、registered output self-hold pattern 错误和简单 `.ready` dependency graph 组合环；SystemVerilog emitter flatten 为 `stream_field` ports，并把 `stream.fire` RHS lower 为 `stream_valid && stream_ready`。`make protocol-evidence` 会从 current gate 自动生成 ready/valid hold monitor skeleton、pipeline latency monitor skeleton、arbiter fairness monitor skeleton、memory latency monitor skeleton、per-stream SystemVerilog `bind` skeleton 和 FIFO property skeleton，并在 `build/evidence/protocol_summary.json` 中记录可 bind 的时序 gate、缺少 clock/reset 的组合 gate、`RVL0701`-`RVL0708` checker-caught invalid fixtures、ready/valid / FIFO / pipeline latency / arbiter fairness / memory latency monitor passing cases、6 个 expected-failing ready/valid / FIFO / pipeline-latency / arbiter-fairness / memory-latency mutant fixture、Icarus 可用时由 monitor/property skeleton 捕获这些 mutants 的 `mutant_results`，以及可被 benchmark/论文表格脚本读取的 `metrics.mutant_detection_rate` / `metrics.monitor_case_pass_rate`（无 simulator 时结果标记 `skipped_no_simulator` 且 rate 为 null）；`formal_status` 仍是 `not_run`，这不是 bounded formal proof。`make fifo-depth-evidence` 会从单一 compile-time FIFO 模板在 `build/evidence/fifo_depth/` 下生成 `fifo_depth_2.rvl`、`fifo_depth_4.rvl` 和 `fifo_depth_16.rvl`，emit SV 后用共享的 randomized push/pop/order testbench 跑 Icarus 仿真，并写出 `build/evidence/fifo_depth_summary.json`；`make fifo-formal-smoke` 会对同一组 depth 2/4/16 FIFO reference transition model 做 bounded state-space 检查，覆盖 count bounds、overflow/underflow rejection、ordering 和 simultaneous push/pop count stability，并写出 `build/evidence/fifo_bounded_formal.json`；`make protocol-fsm-formal-smoke` 会对 `ready_valid_register_slice.rvl` 和 `fsm_3state.rvl` 的 Python reference transition models 做 bounded state-space 检查，覆盖 ready/valid backpressure hold、no spurious consume 和 simple FSM reachability/progress；`make formal-smoke` 聚合 FIFO、固定 arbiter、ready/valid hold 与 simple FSM reachability bounded state-space summaries，写出 `build/evidence/formal_summary.json`（schema `ravel.formal_smoke.summary.v1`）；这些只是当前 limited FIFO/arbiter/protocol/FSM slices 的 depth-variant simulation / bounded-model evidence，不是完整语言级 module parameterization、Yosys/SymbiYosys proof 或 full FIFO language gate。当前 gates 是 `examples/ready_valid_pass.rvl`、`examples/ready_valid_fire.rvl`、`examples/ready_valid_when.rvl`、`examples/ready_valid_register_slice.rvl`、`examples/ready_valid_two_slot_buffer.rvl`、`examples/ready_valid_fifo4_register_seed.rvl`、`examples/sync_fifo.rvl`、`examples/param_fifo_depth.rvl`、`examples/param_instance_override.rvl`、`examples/ready_valid_pipeline.rvl`、`examples/rv_pipeline_two_stage_by_instance.rvl` 和 `examples/fifo_wrapper.rvl`；registered-buffer / single-stage pipeline gates 只覆盖 explicit registers with canonical single-assignment next-state logic 和窄的 self-hold pattern diagnostic，memory-backed FIFO gates 只覆盖显式 pointer/count/register + sync_mem 结构，不代表 full FIFO 或多级 pipeline scheduling；ready_valid_fifo4_register_seed.rvl 是一个 depth-4 的 explicit-register FIFO-like buffer，使用四个显式寄存器、comb 逻辑和 seq when 守卫实现 push/pop 控制，不是 memory-backed FIFO。
- `memory name: sync_mem<T, depth=N|PARAM, read_latency=1, ports=1|2>;` 的 first single-port read-first slice 和 limited two-port slice 已支持：`depth=PARAM` 仅限引用同一 module 中此前声明并可求值的 param；`seq` 内可使用 `write ram[addr] := data when enable;`、statement sugar `ram.write(addr, data);` 和 `read ram[addr] -> reg;`，也可放在 `when` / `when else` / nested `when` guard 或 limited enum-state `match` branch 内；formatter 会把 `.write` sugar canonicalize 为 core-style `write`；checker 使用 `RVL0801`-`RVL0807` 覆盖参数、target、地址宽度、写数据、enable、read target 和单端口重复操作，对于 `ports=2` 允许多个同类操作；SystemVerilog emitter 生成 module-local unpacked array 和 `always_ff` read/write pattern。当前 gates 是 `examples/single_port_mem.rvl`、`examples/guarded_sync_memory.rvl`、`examples/seq_when_else_memory.rvl`、`examples/nested_sync_memory.rvl`、`examples/fsm_memory.rvl`、`examples/fsm_memory_guarded.rvl`、`examples/read_method_sugar.rvl`、`examples/dual_port_mem.rvl`、`examples/sync_fifo.rvl`、`examples/param_fifo_depth.rvl`、`examples/memory_accumulator.rvl` 和 `examples/memory_accumulator_seed.rvl`；`ports=2` 是 limited current gate，不使用独立 port 语法。memory_accumulator.rvl 是 D4 latency-aware FSM 内存累加器 gate，使用 explicit core sync read、accumulator/result reg 和 enum-state match 控制；memory_accumulator_seed.rvl 是一个 3-cycle FSM 内存累加器 seed gate，使用 enum state match、sync_mem 的 statement-level read/write 和 ternary next-state logic。expression-level memory read 和 full/generic memory accumulator scheduling 仍不支持。

- `ravel-ir` canonicalization pass 提供 IntentId 分配和 TraceMap 构建能力：`canonicalize()` 遍历 AST 并为每个 intent-bearing node 分配 IntentId，`canonicalize_compile_unit()` 为同一文件多个 module 建立单调唯一 ID 空间并记录 instance intent，构建 trace map；`ravel trace-json <file.rvl>` CLI 子命令已暴露 intent-level trace map；`ravel sv-trace-json <file.rvl>` CLI 子命令已暴露 SV line-range trace sidecar（v1 schema，包含 `sv_line_start`、`sv_line_end`、`sv_text_hash`），覆盖 module、port、reg、drive、instance、seq assign、comb assign、memory read/write、match arm 等 intent kind；`ravel emit-sv --trace-comments` 继续可用。
## 当前不支持能力

以下是设计目标或后续研究方向，不能作为当前已实现功能宣传：

- 跨 module stream scheduling、scalar same-file override 之外的 parameterized backend lowering 和完整参数系统。
- 用户可见的完整表达式语义、类型推导、位宽兼容检查、隐式/显式扩展规则。
- full enum/state transition semantics、multi-line chained ternary expression、arbiter-scale FSM、expression-level memory read / full memory method-call surface；当前 enum comparison 仅覆盖 `==` / `!=` 的 same-enum variant/signal 小切片，memory method-call 仅覆盖 statement-level `.write` sugar。
- 多级/可变深度 ready/valid pipeline scheduling、memory-backed/full FIFO、full/generic memory accumulator scheduling、expression-level memory read、QoR hints。
- 可执行 assertion / assume / cover lowering。
- Yosys/SymbiYosys completed formal proof、production synthesis gate 或 QoR 改善结论；当前只有
  `make formal-yosys-smoke` / `make formal-yosys-sat-smoke` 的外部 formal-readiness
  / depth-limited bounded SAT evidence、`make formal-yosys-mutant-smoke` 的
  negative-control mutant-fail smoke，以及 `make synthesis-qor-smoke` 的代表性
  综合/QoR smoke summary；Yosys 不可用时这些外部工具路径记录显式 skip。
- CIRCT/MLIR textual emitter、`firtool` / `circt-opt` 集成、MLIR binding。

顶层 `advanced_design_target` examples 目前为空；full FIFO / multi-stage pipeline / expression-level memory-read accumulator scheduling / generic arbiter-scale FSM 等仍是设计目标，它们存在的目的是约束路线图和论文叙事，不代表 seed compiler 已支持；当前 ready/valid 支持覆盖 `examples/ready_valid_pass.rvl` 这种 passthrough slice、`examples/ready_valid_fire.rvl` 这种 RHS helper slice、`examples/ready_valid_when.rvl` 这种 one-level seq guard slice、`examples/ready_valid_register_slice.rvl` 这种 single-entry registered buffer slice、`examples/ready_valid_two_slot_buffer.rvl` 这种 two-slot explicit-register buffer slice、`examples/ready_valid_fifo4_register_seed.rvl` 这种 depth-4 explicit-register FIFO-like buffer slice、`examples/ready_valid_pipeline.rvl` 这种 single-stage explicit-register pipeline slice、`examples/rv_pipeline_two_stage_by_instance.rvl` 这种 two-stage plain-port instance composition slice，以及 `examples/fifo_wrapper.rvl` 这种 stream instance wrapper slice；当前 C1 hierarchy 支持覆盖 `examples/two_module_counter_top.rvl`、`examples/rv_pipeline_two_stage_by_instance.rvl`、`examples/fifo_wrapper.rvl` 和 `examples/param_instance_override.rvl`；当前 basic pattern 支持只覆盖 `examples/edge_detect.rvl` 这种 rising-edge detector slice、`examples/pulse_stretch.rvl` 这种 pulse stretch slice 和 `examples/simple_adder.rvl` 这种 combinational adder slice；当前 control-flow 支持覆盖 `examples/seq_when_else.rvl` 这种 one-level `when/else` slice、`examples/seq_when_else_memory.rvl` 这种 `when/else` sync memory slice、`examples/seq_else_if.rvl` 这种 `else if` sugar canonicalization slice、`examples/nested_seq_when.rvl` / `examples/deep_nested_seq_when.rvl` 这种 nested `when` 普通赋值 slice、`examples/nested_sync_memory.rvl` 这种 nested sync memory slice、`examples/fsm_minimal.rvl` 这种 minimal enum-state FSM slice、`examples/fsm_memory.rvl` 这种 match branch sync memory slice、`examples/fsm_memory_guarded.rvl` 这种 guarded match branch sync memory slice、`examples/fsm_3state.rvl` 这种 3-state FSM slice、`examples/fsm_traffic.rvl` 这种 traffic light controller slice、`examples/fsm_arbiter.rvl` 这种 C3 canonical 2-request priority arbiter FSM slice、`examples/fsm_arbiter_match_seed.rvl` 这种 arbiter match seed slice、`examples/memory_accumulator.rvl` 这种 D4 latency-aware FSM memory accumulator slice 和 `examples/memory_accumulator_seed.rvl` 这种 3-cycle FSM memory accumulator seed slice；当前 memory 支持只覆盖 `examples/single_port_mem.rvl`、`examples/guarded_sync_memory.rvl`、`examples/seq_when_else_memory.rvl`、`examples/nested_sync_memory.rvl`、`examples/fsm_memory.rvl`、`examples/fsm_memory_guarded.rvl`、`examples/single_port_read.rvl` 这种 single-port read-first slice、`examples/read_method_sugar.rvl` 这种 memory read method sugar slice、`examples/memory_accumulator.rvl` 这种 explicit core-read latency-aware accumulator slice 和 `examples/memory_accumulator_seed.rvl` 这种 FSM memory accumulator seed slice；`ready_valid_fifo4_register_seed.rvl` 和 `memory_accumulator_seed.rvl` 是 limited seed gates，`memory_accumulator.rvl` 是 D4 limited core-read FSM gate，不代表 full FIFO 或 full/generic memory accumulator 支持。

顶层示例的机器可读状态索引见 `examples/status.json`；`examples/invalid/` 下的文件是 diagnostics fixtures，不是功能支持示例。

## Phase 0 / v0.1 MVP 冻结范围

Phase 0 以 `PROJECT_MANIFEST.json` 的 `compiler_mvp` 和 `docs/04_implementation_plan_rust_zh.md` 的 Phase 1-3 为准：

- parse `module` / ports / registers / seq / drive；
- check duplicate symbols；
- check outputs are driven；
- check register assignments appear in seq blocks；
- emit simple SystemVerilog for the counter-class subset；
- provide stable local and Docker validation commands。

不纳入 Phase 0 的内容：

- 不扩展语言语法；
- 不引入 CIRCT/MLIR、Yosys 强依赖；Icarus/Verilator 作为 optional SV lint 工具已安装于 Docker image。
- 不把 benchmark advanced task 作为当前 gate；
- 不把 `assert`、unsupported raw-expression examples 或 advanced protocol/memory examples 宣称为 synthesizable baseline。

## Phase 1-3 近期路线图

Phase 1：parser / AST hardening。

- 为当前 MVP 语法补 parser unit tests。
- 为 `ast-json examples/counter.rvl` 补 CLI 验证。
- 继续约束 advanced syntax；full pipeline / full FIFO 仍作为 unsupported target
  测试记录，`ready_valid_pipeline.rvl`、`sync_fifo.rvl` 和
  `param_fifo_depth.rvl` 和 `param_instance_override.rvl` 的 limited scope 以
  `examples/status.json` 为准。

Phase 2：checker hardening。

- 为 duplicate symbol、missing drive、bad reg assignment、clock/reset 类型和 domain policy 错误补 diagnostics tests。
- 保持 diagnostics JSON 稳定，服务后续 LLM repair loop。
- raw RHS 未声明标识符 scanner 仍作为 fallback；当前只接入有限 parsed expression / width checker 小切片，不代表完整表达式系统。

Phase 3：SystemVerilog emitter hardening。

- 把 `examples/counter.rvl` 到 `tests/golden/counter.sv` 做成自动 golden test。
 明确 `saturating_add`、`ready_valid_pass`、`ready_valid_fire`、`ready_valid_when`、`ready_valid_register_slice`、`ready_valid_two_slot_buffer`、`ready_valid_fifo4_register_seed`、`ready_valid_pipeline`、`two_module_counter_top`、`rv_pipeline_two_stage_by_instance`、`fifo_wrapper`、`param_instance_override`、`seq_when_else`、`seq_when_else_memory`、`seq_else_if`、`nested_seq_when`、`deep_nested_seq_when`、`nested_sync_memory`、`fsm_minimal`、`fsm_memory`、`fsm_memory_guarded`、`single_port_mem`、`guarded_sync_memory`、`dual_port_mem`、`read_method_sugar`、`sync_fifo`、`param_fifo_depth`、`fsm_arbiter`、`fsm_arbiter_match_seed`、`fsm_priority_arbiter_2`、`fsm_priority_arbiter_4`、`fsm_priority_arbiter_8`、`fsm_round_robin_arbiter_2`、`memory_accumulator` 和 `memory_accumulator_seed` 已是 limited gates，但不能带动 full pipeline、full FIFO、完整参数系统、full/generic memory accumulator 或 generic/arbitrary-N arbiter-scale FSM 等 advanced examples 自动毕业。
- `wire` / `comb` 已冻结为 limited seed surface；`assert` 目前支持 property-parsing SVA immediate / clocked assertion lowering，`assert never expr` 会 lower 为 negated property，不可 parse 的 property 使用 `RVL0632` 拒绝。对应 emitter golden 已锁定当前输出契约，但不能暗示完整的 formal assertion 或 SVA property language 支持。

## Benchmark / Evaluation Scale

当前 benchmark 仍是实验准备阶段，但已有 seed suite 和 paper-oriented registry：

- `benchmarks/seed_tasks.csv` 包含 counter、saturating add、arbiter、pipeline、FIFO、memory accumulator 等任务类别。
- `benchmarks/suites.json` 定义 `seed` 与 `benchmark_v1`；`benchmarks/benchmark_v1.csv` 是 80-task registry，覆盖 comb arithmetic、sequential control、ready/valid protocol、FIFO/buffer、pipeline latency、memory accumulator、arbiter fairness 和 QoR-constrained 八类任务，并包含 direct SystemVerilog baseline rows。
- `benchmarks/ablations.json` 定义 8 个 paper-facing ablation 条件（canonical profile、grammar constraints、typed width checker、protocol primitive、property/monitor、trace feedback、formatter、QoR feedback）；runner 可用 `--list-ablations` / `--ablation <name>` 记录实验条件和 failure-trace 字段，但这只是可复现实验元数据，不等价于已经完成 ablation 统计结果。
- `benchmarks/baselines.json` 定义 strong baseline registry 和统一实验控制（model、temperature、natural-language spec、prompt/example/repair budget、timeout）；direct SystemVerilog、Ravel surface、Ravel canonical 目前是可量化候选，structured JSON IR、Chisel、raw MLIR/CIRCT、CPPL/Arch-style baseline 只有开源 prompt 与定性/future-toolchain 记录，不能进入 quantitative comparison，除非相应工具链被固定并验证。
- `benchmarks/trace_localization.json` 定义 G6 trace localization study 的 injected-error cases 和 ground-truth source locations，覆盖 parser、checker、protocol、simulation 和 synthesis/QoR feedback stages；它是 future localization / repair-iteration study 的结构化输入，不等价于已经完成 confusion matrix 或 participant/model study。
- `benchmarks/human_review_study.json` 定义 G5 human-review pilot protocol，包含 SystemVerilog、RavelHDL、structured IR 三个 review arms、experience controls、metrics、seeded bug fixtures 和 ground-truth Ravel source locations；pilot target 是 8-12 participants，`completed_participants=0`，它不是已经完成的人类评审实验结果。
- counter-class subset 和 `comb_002` limited expression slice 可作为当前 compiler validation gate。
- 其他任务用于定义研究目标、baseline prompt 和后续 issue，不用于 Phase 0 pass/fail。
- Python scripts 支持 suite selection（`--suite benchmark_v1`）、ablation 条件记录、baseline 条件记录与开源 prompt 加载、占位结果输出、no-model local compiler checks、benchmark JSONL replay（`--mode replay --replay-input <jsonl>`）、deterministic diagnostics repair fixture replay（`llm_repair_loop.py --replay`）、live LLM repair（`--repair`，默认 stdlib OpenAI-compatible client，安装 `live` extra 后可用官方 OpenAI Python SDK）、可选 `trace_feedback` / `verification_feedback` / `synthesis_feedback` 压缩进入 repair prompt，和已有 JSONL 分析（pass@k、stage counts、failure taxonomy）；benchmark harness 不调用 EDA 工具，EDA 工具只由独立 evidence/smoke 脚本调用。`benchmark_v1`、ablation registry、baseline registry、trace-localization registry 与 human-review protocol registry 是 task/condition/prompt/ground-truth/study-protocol registry 和 no-model/replay/live entrypoint，不等价于已经完成的多模型或人类参与者统计实验；trace/verification/QoR feedback plumbing 不等价于已完成 trace localization study、完整验证实验或 QoR 改善结论。Python harness 已由 `pyproject.toml` / `uv.lock` 锁定，默认 validation 没有必需第三方依赖，live provider 可选择锁定的 `live` extra。

## Docker Ubuntu 24.04 开发方式

Docker 镜像只负责提供一致的 Ubuntu 24.04 Rust/Python 开发与验证环境，不承担项目架构职责。
`make validate` 会导出平台相关的 `UV_PROJECT_ENVIRONMENT`，避免 Windows 宿主机和 Ubuntu 容器在 bind mount 上复用同一个 `.venv`。

Host commands（Windows PowerShell）：

```powershell
docker build -t ravel-hdl-dev:ubuntu24.04 .
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04 make validate
```

Host commands（Make 可用时）：

```bash
make docker-build
make docker-validate
```

Container commands：

```bash
make validate
```

容器包含：

- Ubuntu 24.04；
- Rust stable、cargo、rustfmt、clippy；
- Python 3、uv；
- Node.js runtime（仅用于可选 Pi mock sidecar contract smoke；默认验证不运行
  `npm install`，也不调用真实 Pi/live provider）；
- build-essential、pkg-config、curl、git、ca-certificates、make。

容器包含但不依赖：

- Icarus Verilog 12.0（optional `make docker-sv-lint` gate）；
- Verilator 5（optional `make docker-sv-lint` gate）。

容器不包含：

- CIRCT/MLIR；
- Yosys；
- vendor model SDK。

LLM provider 配置目前只是后续真实模型集成的占位 schema。真实配置文件
`config/llm_provider.toml` 被 gitignore / dockerignore，示例文件是
`config/llm_provider.example.toml`，字段为 `base_url`、`model`、`api_key`、`client`、`proxy_url`、`timeout_seconds` 和 `max_retries`。
当前 harness 支持 `--replay` deterministic replay 和 `--repair` live LLM repair；`--config` 可解析并脱敏打印 provider config。repair task / replay fixture 可以携带可选 `trace_feedback`、`verification_feedback` 和 `synthesis_feedback`，脚本会压缩 trace-localized source location、trace artifacts、verification stage status、tool signals、synthesis status、QoR metrics、warnings 和有限 diagnostics excerpt，再加入 repair prompt。

这些工具可以作为后续可选工具链加入，但不能成为 Phase 0 validation gate。

## Windows 宿主机推荐流程

推荐 Windows 用户：

1. 在宿主机安装 Git、编辑器和 Docker Desktop。
2. 用 PowerShell 或 IDE 编辑源码。
3. 用 Docker Desktop 构建 `ravel-hdl-dev:ubuntu24.04`。
4. 优先通过 `docker run ... make validate` 或 `make docker-validate` 运行验证。
5. 仅在 Docker 不可用时才退回宿主机 Rust/Python，并在 `VALIDATION.md` 记录原因。

宿主机可以安装 Rust 和 uv 以加快本地开发，但不作为项目推荐基线。

## Validation Commands

Phase 0 gate：

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- ast-json examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl
cargo run -p ravel-cli -- check examples/saturating_add.rvl
cargo run -p ravel-cli -- emit-sv examples/saturating_add.rvl
cargo run -p ravel-cli -- check examples/ready_valid_pass.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_pass.rvl
cargo run -p ravel-cli -- check examples/ready_valid_fire.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_fire.rvl
cargo run -p ravel-cli -- check examples/ready_valid_when.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_when.rvl
cargo run -p ravel-cli -- check examples/ready_valid_register_slice.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_register_slice.rvl
cargo run -p ravel-cli -- check examples/ready_valid_two_slot_buffer.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_two_slot_buffer.rvl
cargo run -p ravel-cli -- check examples/seq_when_else.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_when_else.rvl
cargo run -p ravel-cli -- check examples/seq_when_else_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_when_else_memory.rvl
cargo run -p ravel-cli -- check examples/seq_else_if.rvl
cargo run -p ravel-cli -- emit-sv examples/seq_else_if.rvl
cargo run -p ravel-cli -- check examples/nested_seq_when.rvl
cargo run -p ravel-cli -- emit-sv examples/nested_seq_when.rvl
cargo run -p ravel-cli -- check examples/deep_nested_seq_when.rvl
cargo run -p ravel-cli -- emit-sv examples/deep_nested_seq_when.rvl
cargo run -p ravel-cli -- check examples/nested_sync_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/nested_sync_memory.rvl
cargo run -p ravel-cli -- check examples/fsm_minimal.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_minimal.rvl
cargo run -p ravel-cli -- check examples/fsm_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_memory.rvl
cargo run -p ravel-cli -- check examples/fsm_memory_guarded.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_memory_guarded.rvl
cargo run -p ravel-cli -- check examples/guarded_sync_memory.rvl
cargo run -p ravel-cli -- emit-sv examples/guarded_sync_memory.rvl
cargo run -p ravel-cli -- check examples/single_port_mem.rvl
cargo run -p ravel-cli -- emit-sv examples/single_port_mem.rvl
cargo run -p ravel-cli -- check examples/dual_port_mem.rvl
cargo run -p ravel-cli -- emit-sv examples/dual_port_mem.rvl
cargo run -p ravel-cli -- check examples/edge_detect.rvl
cargo run -p ravel-cli -- emit-sv examples/edge_detect.rvl
cargo run -p ravel-cli -- check examples/pulse_stretch.rvl
cargo run -p ravel-cli -- emit-sv examples/pulse_stretch.rvl
cargo run -p ravel-cli -- check examples/simple_adder.rvl
cargo run -p ravel-cli -- emit-sv examples/simple_adder.rvl
cargo run -p ravel-cli -- check examples/single_port_read.rvl
cargo run -p ravel-cli -- emit-sv examples/single_port_read.rvl
cargo run -p ravel-cli -- check examples/fsm_3state.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_3state.rvl
cargo run -p ravel-cli -- check examples/fsm_traffic.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_traffic.rvl
cargo run -p ravel-cli -- check examples/fsm_arbiter.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter.rvl
cargo run -p ravel-cli -- check examples/fsm_arbiter_match_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter_match_seed.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_2.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_2.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_8.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_8.rvl
cargo run -p ravel-cli -- check examples/fsm_round_robin_arbiter_2.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_round_robin_arbiter_2.rvl
cargo run -p ravel-cli -- check examples/read_method_sugar.rvl
cargo run -p ravel-cli -- emit-sv examples/read_method_sugar.rvl
cargo run -p ravel-cli -- check examples/ready_valid_fifo4_register_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_fifo4_register_seed.rvl
cargo run -p ravel-cli -- check examples/memory_accumulator.rvl
cargo run -p ravel-cli -- emit-sv examples/memory_accumulator.rvl
cargo run -p ravel-cli -- check examples/memory_accumulator_seed.rvl
cargo run -p ravel-cli -- emit-sv examples/memory_accumulator_seed.rvl
cargo run -p ravel-cli -- check examples/sync_fifo.rvl
cargo run -p ravel-cli -- emit-sv examples/sync_fifo.rvl
cargo run -p ravel-cli -- check examples/param_fifo_depth.rvl
cargo run -p ravel-cli -- emit-sv examples/param_fifo_depth.rvl
cargo run -p ravel-cli -- check examples/ready_valid_pipeline.rvl
cargo run -p ravel-cli -- emit-sv examples/ready_valid_pipeline.rvl
cargo run -p ravel-cli -- check examples/two_module_counter_top.rvl
cargo run -p ravel-cli -- emit-sv examples/two_module_counter_top.rvl
cargo run -p ravel-cli -- check examples/rv_pipeline_two_stage_by_instance.rvl
cargo run -p ravel-cli -- emit-sv examples/rv_pipeline_two_stage_by_instance.rvl
cargo run -p ravel-cli -- check examples/fifo_wrapper.rvl
cargo run -p ravel-cli -- emit-sv examples/fifo_wrapper.rvl
cargo run -p ravel-cli -- check examples/param_instance_override.rvl
cargo run -p ravel-cli -- emit-sv examples/param_instance_override.rvl
uv lock --check
uv run python -m unittest discover -s tests/python
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

可选 evidence gate（不进入 `make validate`）：

```bash
make docker-sv-lint SV_LINT_ARGS="--lint iverilog"
make docker-sv-lint SV_LINT_ARGS="--lint verilator"
make synthesis-qor-smoke
make docker-synthesis-qor-smoke
```

当前不作为 gate：

```bash
yosys -V
firtool --version
circt-opt --version
```

## Open-Source Readiness Checklist

- [x] Rust workspace crate 分层已建立。
- [x] README 说明 advanced examples 不是当前已支持功能。
- [x] Phase 0 MVP 范围与 manifest / Rust implementation plan 对齐。
- [x] Docker Ubuntu 24.04 开发环境已定义。
- [x] Windows + Docker Desktop 推荐流程已记录。
- [x] Phase 0 validation commands 已定义。
- [x] Rust seed tests 覆盖 parser/checker/emitter Phase 0 行为和 parser diagnostic mapping。
- [x] SystemVerilog counter golden test 自动化。
- [x] Limited `wire` / `comb` / `assert` SystemVerilog emitter contract 已有 golden test。
- [x] CLI integration tests 覆盖 Phase 0 happy path、AST JSON golden 和 JSON diagnostics。
- [x] AST JSON seed schema 已文档化，并以 `tests/golden/ast_counter.json` 验证。
- [x] `wire` / `comb` / `assert` v0.1 状态已冻结：`wire` / `comb` 是 limited seed surface，`assert` 是 parser/comment skeleton。
- [x] Diagnostics JSON contract tests / golden fixtures 覆盖 ok、parse-phase error、spanless、spanned payload 和当前 checker code taxonomy。
- [x] Declaration/reset/enum diagnostics `RVL0101`-`RVL0105` 已有 invalid fixtures、CLI JSON goldens 和 span/hint tests。
- [x] Minimal enum-state sequential `match` / FSM slice 已以 `examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl`、`examples/fsm_memory_guarded.rvl`、`examples/fsm_priority_arbiter_2.rvl`、`examples/fsm_priority_arbiter_4.rvl`、`examples/fsm_priority_arbiter_8.rvl`、`examples/fsm_round_robin_arbiter_2.rvl`、`examples/memory_accumulator.rvl` 和 `examples/memory_accumulator_seed.rvl` 作为 limited current gates；subject/case-label/coverage 结构性错误已用 `RVL0311`-`RVL0314` 覆盖，match branch sync memory diagnostics 复用 `RVL0802`-`RVL0807`。
- [x] Module-scope `param NAME: type = const_expr;` skeleton 已有 parser/AST/formatter 覆盖，并支持 decimal literal、`0b` / `0x` literal、sized based integer literal、此前声明 param reference、`+` / `-` / `*` / `/` / `%` 常量表达式和 `log2ceil` / `clog2` 单参 helper；param 常量表达式 u32 overflow 诊断为 `RVL0011`，负值 signed literal、除零、未知 param 和 bad width 也诊断为 `RVL0011`；single-port / two-port `sync_mem` 可使用 `depth=PARAM`，`uWIDTH` / `iWIDTH` vector width 可使用此前声明的正值 param，`examples/param_fifo_depth.rvl` 锁定 compile-time FIFO depth / width dependency gate，`examples/param_instance_override.rvl` 锁定 same-file scalar child param override lowering，current parsed RHS expression 也可引用 param，SystemVerilog emitter 会生成 module-local `localparam`，被 same-file child override 的 scalar param 会生成 SV `parameter` / `#(...)` binding；当前不做 general constant folding、前向引用、self/circular references、symbolic memory depth lowering、parameterized port-width recomputation 或任意深度 FIFO gate。
- [x] RHS undeclared symbol diagnostic `RVL0501` 已有 checker tests、drive/comb/seq invalid fixtures 和 CLI JSON goldens；checker 优先使用 parsed RHS refs，缺失时回退 raw scanner。
- [x] Width helper diagnostics `RVL0601` / `RVL0602` / `RVL0611` 已有 checker unit tests、invalid fixtures 和 CLI JSON golden；当前仍不做完整 typed width checking 或 compound helper lowering。
- [x] Binary arithmetic diagnostic `RVL0612` 已覆盖 `+` / `-` exact-match operand type inference 和 CLI JSON golden。
- [x] Comparison diagnostic `RVL0613` 已覆盖 operand exact-match type inference、enum comparison operand mismatch 和 CLI JSON golden。
- [x] Ternary diagnostics `RVL0614` / `RVL0615` 已覆盖 condition 类型检查、branch 类型/位宽匹配和 CLI JSON golden。
- [x] Boolean operator diagnostic `RVL0616` 已覆盖 unary `!`、binary `&&` / `||` operand 类型检查和 CLI JSON golden。
- [x] Integer literal fit diagnostic `RVL0610` 已覆盖 `drive` / `comb` / `seq` assignment、comparison contextual literal、ternary contextual literal 和 decimal/based/sized/signed `reg reset` literal（含 `bit` / `uN` / `iN`）；当前仍不检查 arbitrary reset expression。
- [x] Assignment compatibility diagnostic `RVL0620` 已覆盖 simple identifier、direct helper-call result、binary arithmetic result、inferable comparison result、inferable ternary result 和 inferable boolean result；当前仍不检查 `Custom` / `Raw` 类型。
- [x] SystemVerilog expression lowering 已覆盖 direct `zext` / `sext` / `trunc(identifier, width)`、supported arithmetic / shift / bitwise expressions、supported comparison expressions、supported ternary expressions、supported boolean expressions、declared ready/valid stream fields、RHS `.fire` helper、SV keyword identifier sanitization、flatten-name collision 去重、single-entry ready/valid register slice、two-slot ready/valid registered buffer、depth-4 explicit-register FIFO-like buffer、one-level seq `when` / `when else` guard、自然递归 nested seq `when` 普通赋值、nested sync memory read/write、single-port sync memory read/write、dual-port sync memory read/write、statement-level `.write` sugar desugar、guarded match branch sync memory read/write 和 FSM-based memory accumulator match branch read/write，并有 emitter golden 与 CLI `emit-sv` tests；当前仍不 lower non-stream field access、expression-level memory read/method call 或 arbitrary helper expression。
- [x] `examples/saturating_add.rvl` 已有 checked SystemVerilog golden 和 CLI `emit-sv` test，作为 limited expression slice 的 current gate；这不升级其他 advanced examples。
- [x] Diagnostics code stability policy 已文档化，新增 code 需要同步 owning tests、CLI JSON contract/golden 和 repair prompt contract。
- [x] CI workflow 覆盖 Rust gate、counter CLI gate 和 Python help gate。
- [x] Python harness 依赖通过 `pyproject.toml` / `uv.lock` 锁定。
- [x] Python benchmark / analysis harness JSONL 输出和 status summary 有 seed unittest 覆盖。
- [x] Phase 1-3 work items 已拆分到 repo-local backlog。
- [x] Phase 4+ formatter/canonicalizer 与 no-model repair harness work items 已拆分到 repo-local backlog。
- [x] Phase 6 protocol / memory readiness work items 已拆分，且不提升当前支持能力声明。
- [x] Phase 6 entry criteria 已文档化，明确 protocol / memory 进入条件和非目标。
- [x] Phase 7 control-flow follow-up backlog 已拆分，且不提升 expression-level / full read-side memory method-call surface 或 arbiter-scale FSM 的当前支持能力声明。
- [x] Phase 8 post-register-slice follow-up 顺序已冻结：single-entry register slice 不会自动毕业 FIFO，后续仍需分别设计 fixed-depth FIFO-like buffer、two-port memory、expression-level memory read latency 和 full FIFO review。
- [x] One-level `when else`、`else if` parser sugar canonicalization、自然递归 nested `when` 普通赋值、nested sync memory read/write、minimal enum-state `match` / FSM、direct match branch sync memory、guarded match branch sync memory 和 FSM-based memory accumulator match branch 语义决策已文档化，并已作为 limited current gates 实现；statement-level `.write` sugar 已支持，但 expression-level memory read / full memory method-call surface 和 arbiter-scale FSM 仍不支持。
- [x] Phase 4 canonical formatting contract 已文档化。
- [x] Phase 4 formatter crate/API 边界已决策并新增 `ravel-format` crate。
- [x] Counter-class canonical renderer 已有 crate-local test 和 `tests/golden/format_counter.rvl`。
- [x] Limited `wire` / `comb` / `assert` canonical renderer 已有 crate-local test 和 `tests/golden/format_limited_wire_comb_assert.rvl`。
Current limited gate examples canonical renderer 已有 crate-local tests、CLI stdout tests 和 `tests/golden/format_saturating_add.rvl`、`tests/golden/format_ready_valid_pass.rvl`、`tests/golden/format_ready_valid_fire.rvl`、`tests/golden/format_ready_valid_when.rvl`、`tests/golden/format_ready_valid_register_slice.rvl`、`tests/golden/format_ready_valid_two_slot_buffer.rvl`、`tests/golden/format_ready_valid_fifo4_register_seed.rvl`、`tests/golden/format_sync_fifo.rvl`、`tests/golden/format_param_fifo_depth.rvl`、`tests/golden/format_param_instance_override.rvl`、`tests/golden/format_ready_valid_pipeline.rvl`、`tests/golden/format_two_module_counter_top.rvl`、`tests/golden/format_rv_pipeline_two_stage_by_instance.rvl`、`tests/golden/format_fifo_wrapper.rvl`、`tests/golden/format_seq_when_else.rvl`、`tests/golden/format_seq_when_else_memory.rvl`、`tests/golden/format_seq_else_if.rvl`、`tests/golden/format_nested_seq_when.rvl`、`tests/golden/format_deep_nested_seq_when.rvl`、`tests/golden/format_nested_sync_memory.rvl`、`tests/golden/format_fsm_minimal.rvl`、`tests/golden/format_fsm_memory.rvl`、`tests/golden/format_fsm_memory_guarded.rvl`、`tests/golden/format_guarded_sync_memory.rvl`、`tests/golden/format_single_port_mem.rvl`、`tests/golden/format_dual_port_mem.rvl`、`tests/golden/format_edge_detect.rvl`、`tests/golden/format_fsm_3state.rvl`、`tests/golden/format_fsm_traffic.rvl`、`tests/golden/format_fsm_arbiter.rvl`、`tests/golden/format_pulse_stretch.rvl`、`tests/golden/format_simple_adder.rvl`、`tests/golden/format_single_port_read.rvl`、`tests/golden/format_read_method_sugar.rvl`、`tests/golden/format_fsm_arbiter_match_seed.rvl`、`tests/golden/format_fsm_priority_arbiter_2.rvl`、`tests/golden/format_fsm_priority_arbiter_4.rvl`、`tests/golden/format_fsm_priority_arbiter_8.rvl`、`tests/golden/format_fsm_round_robin_arbiter_2.rvl`、`tests/golden/format_memory_accumulator.rvl`、`tests/golden/format_memory_accumulator_seed.rvl`。
- [x] Counter-class 和 current limited gate examples canonical formatting 已有 `parse -> format -> parse` / idempotence round-trip tests。
- [x] CLI `format` preview command 已覆盖 counter 和 current limited gate stdout goldens，以及 invalid-input failure。
- [x] Benchmark JSONL seed schema 已文档化，覆盖 placeholder `todo`、no-model check rows、ablation metadata fields、baseline metadata fields、trace-localization study registry 和 human-review study registry。
- [x] Benchmark runner no-model check mode 已覆盖 check-pass 和 check-failed seed rows。
- [x] Repair-loop 已覆盖 `--replay` deterministic diagnostics JSON replay、压缩 diagnostics / trace-localized / verification / synthesis feedback prompt schema 和 `--repair` live LLM repair（stdlib client；可选 OpenAI Python SDK client）。
- [x] LLM provider config 示例已预留 `base_url` / `model` / `api_key` / `client` / `proxy_url` / `timeout_seconds` / `max_retries`，支持 `--config` 解析脱敏验证和 `--repair` live repair 调用。
- [x] Advanced design target examples 已作为 unsupported diagnostics 测试锁定，不作为当前 pass gate。
- [x] Expression AST / width policy 边界已文档化；checker 已接入 parsed RHS references、helper shape/type/direction check、direct helper-call result compatibility、integer literal fit check、signed/based reset literal fit check、simple identifier assignment compatibility、arithmetic exact-match inference、shift lhs/amount checking、bitwise operand checking、comparison operand checking、comparison contextual literals、ternary type checking、enum-target ternary assignment typing、enum equality/inequality comparison typing 和 boolean operator checking；`parse_expr` 已有 field access 和 method-call AST foundation，assignment LHS 已有 target ref foundation，checker 已用 `RVL0603` / `RVL0604` / `RVL0605` / `RVL0606` 锁定 unsupported non-stream field access/field target/RHS method call/RHS call or cast，parser 已用 `RVL0010` 锁定 unsupported statement-level memory method-call syntax，并已支持 `.write` statement sugar desugar；emitter 已支持 direct helper-call、arithmetic / shift / bitwise、comparison、enum equality/inequality comparison、ternary、enum-target ternary assignment、boolean、ready/valid field lowering、RHS `.fire` helper、nested sync memory read/write 和 single-port sync memory read/write，当前仍未实现完整位宽检查、non-stream field access lowering、expression-level memory read、multi-line chained ternary 或复杂表达式 lowering。
- [x] Ready/valid primitive 的第一垂直切片已实现为 minimal passthrough，RHS `.fire` helper、one-level seq `when` guard、single-entry register slice、two-slot explicit-register buffer 和 depth-4 explicit-register FIFO-like buffer 已作为独立小切片支持；one-level seq `when else` 作为独立 control-flow 小切片支持；当前仍未实现 pipeline/stage scheduling 或 memory-backed/full FIFO。
- [x] Sync memory primitive 的第一垂直切片已实现为 single-port read-first core syntax，并已有 flat seq、one-level `when`、one-level `when/else`、nested `when`、direct match branch、guarded match branch 和 FSM-based memory accumulator match branch gates；statement-level `.write` sugar 已作为 core write desugar 小切片支持；当前仍未实现 expression-level memory read、full memory accumulator、FIFO 或 ready-valid memory integration。
- [x] `ravel-ir` canonicalization pass 提供 IntentId 分配、TraceMap 构建和 stream flattening 工具；trace map 已通过 `ravel trace-json` 和 `ravel sv-trace-json` CLI 子命令暴露；sv-trace-json 提供 SV line-range trace sidecar（v1 schema），覆盖 module、port、reg、drive、seq/comb assign、memory read/write、match arm 等 intent kind。
- [x] Advanced benchmark graduation criteria 已文档化；JSONL run result 不等于支持能力声明。
