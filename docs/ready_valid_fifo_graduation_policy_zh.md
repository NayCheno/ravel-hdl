# Ready/Valid FIFO 毕业策略

更新时间：2026-06-04。
关联文档：`docs/ready_valid_fifo_slice_plan_zh.md`、`docs/ready_valid_slice_plan_zh.md`、`docs/phase8_protocol_memory_backlog_zh.md`。

## 目标

本文档冻结从当前 explicit-register slice 到完整 memory-backed FIFO 的毕业策略和
层级关系。核心立场：`examples/sync_fifo.rvl` 保持 `advanced_design_target`，
直到完整语义、编译器垂直切片和测试全部到位；任何单个前置切片的通过都不能
自动毕业该 example。

## 层级体系

FIFO 能力不是二进制开关，而是一个逐步收敛的层级体系。每一层都有独立的实现
切片、测试覆盖和毕业条件。

| 层级 | 名称 | 实现状态 | 毕业条件 |
|---|---|---|---|
| L1 | 单 entry registered slice | limited_current_gate | 已完成（`ready_valid_register_slice.rvl`） |
| L2 | 双槽 explicit-register buffer | limited_current_gate | 已完成（`ready_valid_two_slot_buffer.rvl`） |
| L3 | FIFO4 seed | 未实现 | 需要毕业审查 |
| L4 | Memory-backed FIFO | 未实现 | 需要 memory/port 切片就位 |
| L5 | 完整 FIFO（含大小/参数化/formal proof） | 未实现 | 需要完整语义和自动化测试 |

### L1: Single-entry registered slice（已完成）

- 一个 `full` register + 一个 data payload register。
- `in.ready` 由 buffer 空闲或 downstream ready 决定。
- `out.valid` 由 `full` 决定。
- sequential logic 在 accept 和 consume events 上更新 registers。
- 目的：验证最小 registered buffering policy。
- 不引入 memory、multi-entry FIFO、two-port RAM、formal liveness 或 pipeline scheduling。

### L2: Two-slot explicit-register buffer（已完成）

- 使用显式 `count` / `data0` / `data1` registers 表达 two-slot occupancy。
- `in.ready` / `out.valid` 只由 occupancy 和 downstream ready 组合得到。
- accept / consume / simultaneous fire 的 next-state 通过每个 register 一个
  canonical assignment 表达（已使用 ternary 和 comparison 完成）。
- 不使用 `memory` declaration、two-port RAM、array-like syntax 或 read latency。
- 目的：验证比 single-entry 多一个 occupancy 状态转移场景。
- **该 gate 不能自动毕业 FIFO。** 两槽 buffer 没有参数化深度、没有 memory-backed
  存储、没有指针自增算法、没有 read-latency-aware 控制和没有 full/empty
  liveness reasoning。

### L3: FIFO4 seed（候选 gate，未实现）

L3 是一个固定深度为 4 的 FIFO-like buffer，仍然使用 explicit registers 而非
memory。它是 L2 的合理扩展，但不是 memory-backed FIFO 的替代品。

设计要点：
- 使用 `u3` `count` + 4 个 data registers（或 unpacked array-like surface）。
- `in.ready = count != 4`；`out.valid = count != 0`。
- `out.data = data[rd_ptr]` 需要 array indexing。
- `count` 更新：`count := count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0)`。
- 指针更新：`wptr := wptr + 1 when in.fire`；类似需 read pointer。

L3 的毕业条件：
- parser / AST 需要 array-type register declaration 支持或等价表面。
- checker 需要 array element assignment 和 array element RHS 的规则。
- emitter 需要 SystemVerilog `reg [W-1:0] data [0:3]` 的 lowering。
- `check`、`ast-json`、`format`、`emit-sv` goldens 全部存在。
- `examples/status.json`、`docs/project_status_zh.md`、`tests/README.md` 同步。
- `examples/sync_fifo.rvl` **不因此自动毕业**。

L3 不是 memory-backed FIFO 的实现，不涉及 `sync_mem`、`ports=2`、read latency
或 memory collision。即使 L3 实现并毕业，`sync_fifo.rvl` 仍保持在
`advanced_design_target`。

### L4: Memory-backed FIFO（候选 gate，未实现）

L4 使用 `sync_mem` 作为数据存储，替代 explicit registers。这至少在 L3 之上
额外需要：

- `ports=2` 的 checker/emitter 切片完整实现。
- Expression-level / read-side memory method surface 或等价显式 read 语法。
- FIFO 地址指针自增的 protocol arithmetic：`wptr := wptr + 1 when in.fire`。
- Memory read latency 与 ready/valid handshake 的时序耦合策略。
- 写指针与读指针分离，处理 wrap-around。
- `count` 更新中的 protocol arithmetic（加法、减法、比较）。

L4 的毕业条件：
- `ports=2` 已作为独立切片完整实现并测试。
- Sync memory read 的 latency model 已冻结（当前为 `read_latency=1`，显式 read
  target register）。
- `in.ready` / `out.valid` 驱动正确且通过 checker。
- `out.data` 使用 memory read result 而非 data register。
- SystemVerilog emitter 生成正确的 RAM inference + read/write + pointer update。
- `check`、`ast-json`、`format`、`emit-sv` goldens 全部存在。
- `examples/status.json`、`docs/project_status_zh.md`、`tests/README.md` 同步。
- `examples/sync_fifo.rvl` **仍不自动毕业**，还需 full FIFO review。

### L5: 完整 FIFO（advanced_design_target）

`examples/sync_fifo.rvl` 最终 upgrade 到 current gate 的条件：
- `param DEPTH` 和 `depth=PARAM` 的 memory depth reference 已实现并测试。
- L2-L4 的每层毕业条件已逐层通过。
- `sync_mem` 的 `ports=2`、read latency、write forwarding 等 policy 已冻结。
- `count` 更新中的 protocol arithmetic（`count != DEPTH`、`count != 0`、
  `count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0)`）通过 complete checker。
- SystemVerilog golden 明确 RAM 行为（infer `sync_ram` 或 `reg_array` pattern）。
- `check`、`ast-json`、`format`、`emit-sv` goldens 全部存在。
- Docker validation 通过或记录具体失败原因。
- `docs/project_status_zh.md`、`examples/status.json`、`tests/README.md`、
  `VALIDATION.md`、`PROJECT_MANIFEST.json` 全部同步。

## 为什么当前两层 buffer 不是 full FIFO

### 1. 深度不可参数化

- `ready_valid_two_slot_buffer.rvl` 的 `count` 是 `u2`，数据上限 = 2。
- 当深度变为 16 时，`u5` `count` 不能通过展开 explicit registers 处理。
- 参数化 FIFO 需要 indirect memory indexing，而非 flat register file。

### 2. 无 memory/存储抽象

- Two-slot buffer 的数据路径是 `data0` / `data1` 寄存器一对一。
- Memory-backed FIFO 使用 `data[addr]` 间接存储，天然要求 address generation
  和 read/write 分离。

### 3. 无 read latency coupling

- Two-slot buffer 的 `out.data = data0` 是 combinational / zero-latency。
- Memory-backed FIFO 的 `out.data = data.read(rptr)` 至少需要 1-cycle read
  latency，必须降低 `out.valid` 或插入 pipeline stage。

### 4. 无写满/读空的形式化保证

- Two-slot buffer 的 `count` 更新是手工 ternary expression，正确性依赖
  代码审查。
- 完整 FIFO 的 `count` 合法性需要形式化分析或结构性检查
  （`count <= DEPTH`、`wptr == rptr ⟹ full or empty` 等）。

### 5. 无 write forwarding / read-before-write collision

- Two-slot buffer 不存在 memory collision：寄存器同时读写在硬件级由
  write-first 寄存器语义保证。
- Memory-backed FIFO 中，同一时钟 cycle 的 read 和 write 到同一地址会产生
  bypass / forward / undefined 语义，需要显式 policy。

## Memory-backed FIFO 需要独立的 memory/port/collision policy

当前 `sync_mem` 的 limited two-port 切片允许 `ports=2`，但以下决策尚未冻结，
阻止 memory-backed FIFO 毕业：

### Port 分配策略

FIFO 的标准模式是 write port / read port 分离：
- Write port 由 `in.fire` guard 保护，写 `wptr` 地址。
- Read port 由 `out.fire` guard 保护，读 `rptr` 地址。

当前两个 port 的 checker 策略是允许最多一个 write + 一个 read，但不验证
write port 和 read port 不属于同一 role。

### Collision policy

当 `wptr == rptr`（FIFO 满或空时 read/write 到同一地址），不同实现选择：
- **Read-first**：read 拿到旧值，write 覆盖后后续 read 看到新值。
- **Write-first**（forwarding）：read 拿到刚写入的值。
- **Undefined**：仿真结果不可预测。

RavelHDL 需要为 `sync_mem` 选择默认 policy，并在 checker 文档中明确。
当前 `sync_mem` 未冻结这一决策，因此 memory-backed FIFO 无法正确 lowering。

### Read latency 控制

`read_latency=1` 意味着 `ram.read(rptr)` 的结果在下个时钟 cycle 才可用。
FIFO 的 read- pointer update 和 read-data forwarding 必须处理这一 latency：

```ravel
drive out.data = data.read(rptr);  // result not available until next cycle
```

当前 seed 仅允许 `read ram[addr] -> reg;` 的 statement-level read（结果写入
显式 register），不支持 expression-level `data.read(rptr)`。Memory-backed FIFO
的 `out.data` 需要 read-side method surface 或等效的显式数据路径。

### SV lowering 不确定性

当前 `ports=2` 的 SystemVerilog 生成模式未定义 write/read 在同一 `always_ff`
block 中的相对顺序。如果 SV golden 不固定 read-first / write-first / mux
forwarding，则工具链在不同仿真器上行为不一致。

## Liveness / progress proof 不是当前 gate

Liveness（不产生 deadlock：每个 flit 最终都被消费）、progress（ready/valid
不会永久 deassert）和 bounded fairness（不会 starvation）是 FIFO 的形式化证明
目标，但：

- 不属于 Phase 0 / v0.1 MVP 范围。
- 不属于每个 FIFO 层级切片的毕业条件。
- 即使 `examples/sync_fifo.rvl` 最终升级为 current gate，也不会要求形式化
  liveness proof 作为门槛。
- 当前阶段，FIFO 的验证上限是 checker 结构性检查 + SystemVerilog emitter
  golden + 仿真运行监督。

Liveness 属于后续研究方向和论文内容，不是编译器实现的 blocker。

## Pipeline stage scheduling 不是 FIFO gate

`examples/ready_valid_pipeline.rvl` 是一个独立的 advanced_design_target，与
FIFO 是正交话题：

| 特性 | Pipeline stage | FIFO buffer |
|---|---|---|
| 功能 | 划分组合逻辑、减少 critical path | 存储 flit、吸收 backpressure |
| 深度 | 固定为 1（一个 stage） | 可参数化（`param DEPTH`） |
| 控制 | valid/ready 气泡控制 | count / rptr / wptr 更新 |
| 关键路径 | data path 时序 | read-write collision + count 算法 |
| Memory | 无 | 通常使用同步双口 RAM |

Pipeline stage 不会自动毕业 FIFO，反之亦然。即使 pipeline stage slice 实现
完成，`sync_fifo.rvl` 仍保持 `advanced_design_target`。

## `sync_fifo.rvl` 保持 `advanced_design_target`

`examples/sync_fifo.rvl` 的当前状态不因此文档或任何单个 slice 的完成而改变。
具体承诺：

- 每一层（L1-L5）的毕业是独立的。
- 不存在「slice x 已通过 → sync_fifo 自动毕业」的传递规则。
- 只有当 L5 的毕业条件全部满足，且 `examples/status.json` 显式更新后，
  `sync_fifo.rvl` 才能离开 `advanced_design_target`。
- 即使 L3（FIFO4 seed）或 L4（memory-backed FIFO）实现并毕业，
  `sync_fifo.rvl` 中的 `param DEPTH`、`ports=2`、`data.read(rptr)` 和
  `in.ready = count != DEPTH` 都需要各自独立的完整测试覆盖。

## 非目标

- 不将 liveness/progress proof 纳入任何层级毕业条件。
- 不将 pipeline stage scheduling 视为 FIFO 前置依赖。
- 不因 `ready_valid_two_slot_buffer.rvl` 毕业而改变 `examples/sync_fifo.rvl`
  状态。
- 不做 vendor RAM inference 或 RAM style hints（当前不生成
  `syn_ramstyle` / `ram_style` attribute）。
- 不做 formal equivalence checking 或仿真覆盖证明。
- 不引入 `deq` / `enq` sugar 或先入先出的特殊语法关键字。

## 验收

```bash
uv run python -m unittest tests.python.test_project_status tests.python.test_example_status
```

当前 `examples/sync_fifo.rvl` 仍是 `advanced_design_target`。
`ready_valid_two_slot_buffer.rvl` 是 `limited_current_gate`，不改变 FIFO
支持状态。
