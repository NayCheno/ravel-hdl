# RavelHDL v0.4 Semantic Boundary

更新时间：2026-06-05。

本文档定义 v0.4 编译器对各语言构造的语义边界：支持什么、不支持什么、以及跨构造的互操作合约。所有 "支持" 指 `make validate` 覆盖的 `limited_current_gate` 语义范围。

---

## 1. ready/valid 协议

### 1.1 Stream 字段展开

`stream` 端口在 canonicalization 阶段展开为独立信号：

| Stream 声明 | 展开结果 |
|---|---|
| `stream s: input ready_valid<T>` | `s_valid` (input bit)、`s_data` (input T)、`s_ready` (output bit) |
| `stream s: output ready_valid<T>` | `s_valid` (output bit)、`s_data` (output T)、`s_ready` (input bit) |

规则：

- 用户代码中通过 `.valid`、`.data`、`.ready`、`.fire` 访问 stream 字段；RHS `.fire` 定义为 `s.valid && s.ready`。
- SV emitter 将 stream 展开为 `stream_field` 端口；不再保留 `struct` 或 packed bundle。

### 1.2 `.fire` 定义

`stream.fire` 仅在 RHS 位置合法，等价于：

```text
stream.fire ≡ stream.valid && stream.ready
```

- `.fire` 在非 RHS 位置触发 `RVL0706`。
- `.fire` 使用仅限 stream 端口；bare wire/reg 上不存在 `.fire`。

### 1.3 字段所有权

| 字段 | 所有权 | 规则 |
|---|---|---|
| `s.valid` | 输出 stream → 模块驱动；输入 stream → 外部驱动 | 输出 stream 的 `.valid` 必须由模块 `drive`；未驱动触发 `RVL0704` |
| `s.ready` | 输出 stream → 外部驱动（模块只读）；输入 stream → 模块 `drive` | 输入 stream 的 `.ready` 必须由模块 `drive` |
| `s.data` | 同 `.valid` | 输出 stream 的 `.data` 必须由模块 `drive` |

### 1.4 backpressure 保持规则

当 consumer 未就绪（`ready == 0`）时，producer 必须保持 `valid` 和 `data` 不变：

```text
valid(t) && !ready(t) ⇒ valid(t+1) && data(t+1) == data(t)
```

- 编译器不会形式化验证此性质；当前 checker 只在 output stream 的 `.valid`
  和 `.data` 都直接由寄存器 drive 时，检查对应 seq next-state 是否包含显式
  self-hold 分支，缺失时报告 `RVL0707`。这覆盖 `ready_valid_pipeline` /
  register-slice 类显式寄存器 pattern，不是 full temporal proof。
- 违反导致协议死锁的代码通过 `make validate` 后仍是协议 bug — lint/sim 作为行为证据。

### 1.5 组合 ready 规则

- `ready` 可以是组合逻辑：允许 `stream.out.ready` 直接驱动 `stream.in.ready`（直通/透传）。
- 组合 `ready` 链必须避免组合环。编译器不进行组合环检测 — 这是 synthesis/lint 工具的责任。
- 示例：`ready_valid_pass.rvl` 中 `drive in.ready = out.ready` 是单跳组合 ready。

---

## 2. sync memory

### 2.1 read-first 策略

同步存储器采用 read-first 语义：

```text
read ram[addr] -> rdata;
```

- 读操作将目标地址的当前值写入 read target register `rdata`。
- `rdata` 在下个 cycle 可见（read latency = 1）。
- 同一 cycle 内对同一地址的写操作不影响本次读结果（read-first: read returns old value）。

### 2.2 端口语义

| 参数 | 值 | 语义 |
|---|---|---|
| `ports=1` | 单端口 | 同一 cycle 最多一对 read/write；重复 read 或 write 触发 `RVL0807` |
| `ports=2` | 双端口 | 同一 cycle 允许两个同类操作（两个 read、两个 write）；单独跟踪每端口 owner |

两个端口共享同一数组和时钟域，不是独立时钟的双端口 RAM。

### 2.3 地址冲突约束

v0.4 中，同一 cycle 对同一地址的 read/write 冲突行为未定义：

| 场景 | v0.4 行为 |
|---|---|
| 同一 port，同一 cycle，同一地址 read + write | read-first 保证 read 拿到旧值，但 checker 不跟踪该 pattern |
| 不同 port，同一 cycle，同一地址 write + write | 未定义（unspecified）；不触发 diagnostics，但 SV 行为取决于仿真器调度 |
| 不同 port，同一 cycle，同一地址 read + write | 未定义 |

### 2.4 声明格式

| 声明 | 说明 | 示例 |
|---|---|---|
| `memory name: sync_mem<T, depth=N, read_latency=1, ports=1\|2>` | 基本格式 | `memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>` |
| `depth=PARAM` | 可引用此前声明并可求值的 param；param value 支持 decimal / `0b` / `0x` / sized based integer literal、此前声明 param、`+` / `-` / `*` / `/` / `%`、`log2ceil` / `clog2` | `param DEPTH: u32 = 16; param ADDR_W: u32 = log2ceil(DEPTH);` |
| `uWIDTH` / `iWIDTH` | vector width 可引用此前声明并可求值的 positive param；bad width 触发 `RVL0011` | `param WIDTH: u32 = 8; input a: uWIDTH;` |

- `read_latency` 当前固定为 `1`，未来扩展。
- `ports` 当前仅支持 `1` 或 `2`。

### 2.5 操作语法

| 操作 | 语法 | 上下文 |
|---|---|---|
| write | `write ram[addr] := data;` | `seq` block |
| write with guard | `write ram[addr] := data when enable;` | `seq` block |
| read | `read ram[addr] -> rdata;` | `seq` block |
| 语法糖 write | `ram.write(addr, data);` | `seq` block（canonicalize 为 core write 语法） |
| 语法糖 read | `ram.read(addr) -> rdata;` | `seq` block（canonicalize 为 core read 语法） |

- **不支持** expression-level memory read：`x = ram.read(addr);` 作为 RHS 方法调用触发 `RVL0605`。
- `ram.write(addr, data)` 和 `ram.read(addr) -> rdata` 是 statement-level 语法糖，与 core 语法等价。

---

## 3. FIFO

### 3.1 固定/编译期参数深度 limited gates

v0.4 仅支持编译期可求值为固定 numeric value 的 memory-backed 同步 FIFO。不是 runtime 参数化/任意深度 full FIFO。

| 属性 | v0.4 约定 |
|---|---|
| 深度 | `DEPTH = 4` 或经 prior param / `log2ceil` 派生后可在 parser 中求值的固定 numeric value（非用户可选 runtime parameter） |
| 指针宽度 | `log2(DEPTH) = 2`（`u2`） |
| 计数宽度 | `log2(DEPTH) + 1 = 3`（`u3`） |
| 存储器 | `sync_mem<u32, depth=DEPTH, read_latency=1, ports=2>`（emitter 生成 param `localparam`；被 same-file child override 的 scalar param 生成 `parameter`，array range 仍使用 numeric depth） |
| 实现模式 | 显式 `rptr` / `wptr` / `count` register + `sync_mem` |

代表 gates：`examples/sync_fifo.rvl`、`examples/param_fifo_depth.rvl`。

### 3.2 full / empty 规则

| 状态 | 条件 | 行为 |
|---|---|---|
| full | `count == DEPTH` | `in.ready = 0`；producer 不被允许 push |
| empty | `count == 0` | `out.valid = 0`；consumer 不看到有效数据 |
| 非空非满 | `0 < count < DEPTH` | 正常 push/pop |

### 3.3 同时 push/pop

当 `in.fire && out.fire` 同时为真时：

- `count` 不变（push +1, pop -1, 抵消）。
- `wptr` 前进（写入新数据到已释放的 slot）。
- `rptr` 前进（读出下一个 slot）。
- 不产生 overflow/underflow。

### 3.4 out.data 延迟

`out.data` 由 read target register `read_data_reg` 驱动：

```text
out.data(t+1) == data[ rptr(t) ]   （pop 后下一 cycle 可见）
```

- pop 发生在 cycle `t` 当 `out.fire` 为真。
- 该 pop 的读取结果在 cycle `t+1` 通过 `read_data_reg` 驱动到 `out.data`。

---

## 4. pipeline

### 4.1 单级 only

v0.4 仅支持单级 ready/valid pipeline。多级/可变深度 pipeline 是未来目标。

代表 gate：`examples/ready_valid_pipeline.rvl`。

### 4.2 显式寄存器

pipeline 必须显式声明 hold/forward 寄存器：

| 寄存器 | 类型 | 用途 |
|---|---|---|
| `valid_reg` | `bit reset 0` | 保存当前 stage 是否有有效数据 |
| `data_reg` | `T reset 0` | 保存当前 stage 的数据副本 |

### 4.3 backpressure 逻辑

backpressure 由显式 comb/seq 逻辑管理：

```text
fire = in.valid && in.ready            // 输入握手成功
stall = out.valid && !out.ready        // 输出被阻塞

valid_reg := fire ? 1 : (stall ? valid_reg : 0)
data_reg := fire ? in.data : data_reg
```

- comb string 计算 `fire` / `stall` 中间信号。
- seq block 更新 `valid_reg` 和 `data_reg`。

### 4.4 不支持

| 不支持特性 | 说明 |
|---|---|
| `pipeline { }` 语法糖 | 不存在；必须显式写寄存器 + seq/comb |
| 多级 stage | 只能一个 stage；串联需用户手动编码多个 stage register 组 |
| retiming | 没有自动 retiming pass；寄存器位置由用户显式指定 |
| stage scheduling | 没有调度器；backpressure 由用户显式编码 |

---

## 5. expressions

### 5.1 支持的操作符

| 类别 | 操作符 | 示例 |
|---|---|---|
| 算术 | `+`、`-`、`*`、`/`、`%` | `a + b`、`count - 1`、`(a * b) % c` |
| 位移 | `<<`、`>>` | `value << sh` |
| 比较 | `==`、`!=`、`<`、`>`、`<=`、`>=` | `count < 4`、`write_ptr == 0` |
| 布尔 | `&&`、`\|\|`、`!` | `in.valid && in.ready`、`!rst` |
| 位运算 | `&`、`\|`、`^`、`~` | `(~(a & b)) | c` |
| 三元 | `? :` | `overflow ? 255 : trunc(sum, 8)` |
| 宽度辅助 | `zext(expr, N)`、`sext(expr, N)`、`trunc(expr, N)` | `zext(a, 9)`、`trunc(sum, 8)` |

### 5.2 宽度辅助函数

| 函数 | 行为 | 约束 |
|---|---|---|
| `zext(expr, N)` | 零扩展至 `uN` | `N > expr_width`；触发 `RVL0602` |
| `sext(expr, N)` | 符号扩展至 `uN` | `N > expr_width` |
| `trunc(expr, N)` | 截断至 `uN` | `N < expr_width` |

### 5.3 不支持

| 不支持 | 说明 | 错误码 |
|---|---|---|
| expression-level memory read | `ram.read(addr)` 作为 RHS 表达式 | `RVL0605` |
| 任意函数调用 / cast | RHS call 或 method-call（除 `zext`/`sext`/`trunc` 和 `.fire` RHS helper） | `RVL0606`/`RVL0605` |
| 算术 shift variants | `<<<`、`>>>` 未在 Expr parser 中定义 | — |
| 关系/逻辑运算符的位宽结果 | 比较运算符产生 `bit`，不是 `u1` | — |

### 5.4 raw RHS 回退策略

v0.4 的 current gate 禁止依赖 raw RHS string fallback：

- 所有 RHS 必须成功 parse 为 `Expr` AST。
- raw RHS（`Expr::Raw`）仅作为 legacy gate 的向后兼容保留，新兴 gate 不依赖。
- `RVL0630` 在检测到 operators 但 parse 失败时触发。
- 此策略由 `v0_4_gate_graduation_policy_zh.md` 强制执行。

---

## 6. evidence

### 6.1 lint evidence（继承 v0.3）

外部 SV lint 工具作为语法级证据：

| 工具 | 命令 | 产物 | 覆盖 |
|---|---|---|---|
| Icarus Verilog 12.0 | `iverilog -g2012 -gsupported-assertions` | `build/evidence/iverilog.jsonl` | 当前 Docker baseline 为 42/42 gates；由 `make evidence` 按 `examples/status.json` 重算 |
| Verilator 5 | `verilator --lint-only` | `build/evidence/verilator.jsonl` | 当前 Docker baseline 为 42/42 gates；由 `make evidence` 按 `examples/status.json` 重算 |

lint 证据收集命令：

```bash
make evidence            # 收集 lint 证据并刷新 simulation smoke summary
make docker-evidence     # Docker 内收集 lint + simulation evidence
```

### 6.2 sim evidence（v0.4 新增）

行为冒烟仿真作为 v0.4 新增证据类别：

| 阶段 | 状态 |
|---|---|
| sim smoke test runner infrastructure | v0.4 已引入 |
| Icarus 仿真 | v0.4 已支持 hand-written testbench smoke（`make sim-smoke` / `make docker-sim-smoke`） |
| Verilator 仿真 | 延迟至 v0.5+；当前 Verilator 仅作为 lint evidence |
| formal proof（Yosys-smtbmc / SymbiYosys） | 延迟至 v0.5+ |

sim evidence 的初始目标：

- 对 emit-sv 产物运行最小仿真冒烟（reset → few cycles → check basic invariants）。
- 不要求覆盖 corner case、不要求 functional coverage、不要求 protocol checker pass。
- 仅提供 "generated SV compiles and simulates without crash" 的证据。

### 6.3 formal evidence（未来）

| 类别 | v0.4 状态 |
|---|---|
| SVA assertion lowering | immediate assertion 支持（`assert (expr);`）；clocked `assert property` 部分支持 |
| bounded formal-smoke summary | `make formal-smoke` 聚合 Python bounded state-space checks；非外部 proof flow |
| formal proof integration | `make formal-yosys-smoke` 提供 Yosys/SymbiYosys readiness / skip summary；`make formal-yosys-sat-smoke` 可显式运行 Yosys depth-limited SAT；`make formal-yosys-mutant-smoke` 提供 negative-control mutant-fail smoke；**无 completed SBY/induction proof gate** |
| assume/cover | **无** |
| Yosys formal / SymbiYosys | Yosys 仅在 opt-in Docker layer；SymbiYosys 不在默认镜像中 |

当前 SVA 输出仅提供仿真级断言冒烟；`make formal-smoke` 覆盖 FIFO ordering、ready/valid hold、arbiter mutual exclusion/rotation 和 simple FSM reachability 的 Python bounded state-space smoke evidence，但不构成 Yosys/SymbiYosys formal verification。`make formal-yosys-smoke` 只把外部 formal 工具可用性、Yosys read 状态和 proof skip 状态写成 machine-readable artifact；`make formal-yosys-sat-smoke` 的 successful rows 只能写成 depth-limited bounded assertion evidence；`make formal-yosys-mutant-smoke` 的 detected rows 只说明 negative-control fixture 被 bounded SAT 反例检出。没有 successful SBY rows 时不得写成 completed SymbiYosys proof。

---

## 7. 跨构造互操作合约

### 7.1 ready/valid + sync memory（FIFO）

`sync_fifo.rvl` 和 `param_fifo_depth.rvl` 是 ready/valid + sync memory 的互操作 gates：

- 输入 ready 组合驱动（基于 count）。
- 输出 valid 组合驱动（基于 count）。
- 内部通过 seq block 中的 `.fire` guard 控制 memory write/read。
- count 更新使用 expression-level ternary（非 memory read）。

### 7.2 ready/valid + pipeline

`ready_valid_pipeline.rvl` 是 ready/valid + explicit register 的唯一互操作 gate：

- 显式 `valid_reg` / `data_reg` 作为 stage register。
- comb block 计算 fire/stall。
- seq block 根据 fire/stall 更新寄存器。

### 7.3 stream + non-stream mix

允许：同一 module 同时使用 `stream` 端口和 plain `input`/`output` 端口。

| 示例 | 模式 |
|---|---|
| `ready_valid_fire.rvl` | stream 端口 + plain `output` 驱动 `.fire` debug 信号 |
| `ready_valid_fifo4_register_seed.rvl` | 纯 plain 端口 + 显式 `in_valid`/`in_ready`/`out_valid`/`out_ready`/`out_data`（无 stream 语法糖） |

---

## 8. 已知限制

### 8.1 expression 层面

- 无 expression-level memory read：`ram.read(addr)` 作为 RHS 不支持。
- 无完整 SystemVerilog 表达式语义；当前 arithmetic / shift / bitwise 只覆盖保守 exact-match 小切片。
- 无完整类型推导或隐式位宽扩展规则。

### 8.2 FIFO 与 Pipeline

- FIFO depth 只支持编译期求值到 numeric depth，源码可使用 param，但不是用户可选的 runtime arbitrary-depth full FIFO。
- Pipeline 单级 only，无 `pipeline { }` 语法糖。
- 无 automatic stage scheduling 或 retiming。

### 8.3 形式验证

- 无 completed Yosys/SymbiYosys formal proof gate；当前有 `make formal-smoke` 的 Python bounded state-space smoke summary、`make formal-yosys-smoke` 的外部 formal-readiness / skip summary，以及 `make formal-yosys-mutant-smoke` 的 negative-control mutant-fail smoke。
- SVA smoke assertions 仅仿真级，不构成 formal verification。
- 无 completed Yosys formal / SymbiYosys proof 集成；仅有 readiness / skip evidence。

### 8.4 后端

- 无 CIRCT/MLIR 集成。
- 无 production synthesis gate 或 QoR 改善结论。
- `make synthesis-qor-smoke` 仅生成代表性 synthesis/QoR smoke summary：
  Yosys 可用时运行小型综合冒烟；不可用时记录 `skipped_no_yosys` 和
  structural proxy metrics。

### 8.5 其他

- 同一 compile unit 内 named instance、stream flattening wrapper 和 scalar child param override 已有 limited gates；跨 module stream scheduling、package/import 和完整层次化 backend 仍不支持。
- `param` 支持 decimal / `0b` / `0x` / sized based integer literal、此前声明 param reference、`+` / `-` / `*` / `/` / `%` 常量表达式和 `log2ceil` / `clog2` 单参 helper；用于 `sync_mem` depth、`uWIDTH` / `iWIDTH` vector width 和 RHS 常量引用；SystemVerilog emitter 会生成 module-local `localparam` 并在 supported RHS 中引用它，同一 compile unit 内被 child instance override 的 scalar param 会生成 SV `parameter` / `#(...)` binding，但 memory array range 和 vector width 仍使用已求值 numeric value；不支持前向引用、symbolic memory depth lowering、parameterized port-width recomputation 或完整参数化 backend。

---

## 9. v0.5+ 延伸目标

| 领域 | 目标 |
|---|---|
| expression | full expression semantics、arithmetic shift variants、expression-level memory read |
| FIFO | 参数化 depth、arbitrary-depth full FIFO |
| pipeline | 多级 stage、`pipeline { }` 语法糖 |
| memory | latency-aware expression model、地址冲突策略 |
| evidence | 行为仿真门控、formal proof integration |
| 后端 | CIRCT/MLIR 文本 emitter |
| 多模块 | 层次化实例化、模块间连接 |
| 参数系统 | 通用 constant folding、前向引用、scalar same-file override 之外的 SV `parameter` override lowering、symbolic memory depth ranges |
