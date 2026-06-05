# Memory-Backed FIFO 设计冻结文档

更新时间：2026-06-04。
关联文档：`docs/ready_valid_fifo_slice_plan_zh.md`、`docs/sync_memory_slice_plan_zh.md`、`docs/memory_accumulator_latency_policy_zh.md`、`examples/sync_fifo.rvl`。

## 目标

本文最初用于在实现 `examples/sync_fifo.rvl` 之前冻结 memory-backed FIFO 的
微架构语义边界。v0.4 已将固定 depth=4 的 `sync_fifo.rvl` 毕业为
`limited_current_gate`；本文仍用于记录 full/arbitrary-depth FIFO 的后续边界。

本文档定义的 design freeze 覆盖以下具体实现后的 FIFO 行为，与
`examples/ready_valid_two_slot_buffer.rvl`（显式寄存器）的 registered buffer gate
**不是同一设计**：memory-backed FIFO 使用 dual-port sync memory 做数据存储，
而 two-slot buffer 使用显式 `payload` / `count` 寄存器。

## 微架构模型

FIFO 的 reference microarchitecture 如下：

```
                  ┌─────────────────────────────────────┐
                  │              SyncFifo                │
                  │                                     │
in  ──┬─► ready ──┤         ┌───────────────────┐       │
      │           │         │   sync_mem<T>     │       │
      │   data ──►├───write─►                   │       │
      │           │         │   depth=DEPTH      │       │
      │           │         │   ports=2          │       │
      │           │         │   read_latency=1   │       │
      │           │         │                   │       │
      │           │         │          read  ───├──► out.data
      │           │         └───────────────────┘       │
      │           │                                     │
      │           │  wptr ───► write_addr              │
      │           │  rptr ───► read_addr               │
      │           │  count ──► occupancy               │
      │           │                                     │
      │   fire ───┤  seq {                              │
      │           │    when in.fire {                   │
      │           │      write mem[wptr] := in.data;    │
      │           │      wptr := wptr + 1;              │
      │           │    }                                │
      │           │    when out.fire {                  │
      │           │      rptr := rptr + 1;              │
      │           │    }                                │
      │           │    count := count + (in.fire ? 1:0) │
      │           │          - (out.fire ? 1:0);        │
      │           │  }                                  │
      │           │                                     │
out ◄─┼─── valid ─┤  drive out.valid = count != 0;     │
      │   ready ◄─┤  drive in.ready  = count != DEPTH; │
      │   data  ◄─┤  drive out.data  = data.read(rptr);│
      └───────────┴─────────────────────────────────────┘
```

## 设计决策

### D1：Memory ports allocation

**每个 FIFO 使用一个 `sync_mem<T, depth=D, read_latency=1, ports=2>` 实例。**

- 一个 write port（由 `seq when in.fire { write mem[wptr] := in.data; }` 驱动）。
- 一个 read port（由 combinational `data.read(rptr)` 驱动，写回 `out.data`）。
- checker 强制每个 seq block 中最多一个 memory write operation。
- checker 强制每个 memory 在 combinational drive 中最多一个 read reference。
- `ports=2` 是唯一允许的 dual-port 值；`ports=1` 和 `ports=2` 是仅有的合法值。
- `ports=2` 且 `read_latency=0` 非法（与 latency 模型冲突）。

Dual-port requirement 原因：

| 场景 | read port | write port | 是否允许 |
|---|---|---|---|
| 只读单端口 | 1 | 0 | ✅ `ports=1`（当前支持） |
| 只写单端口 | 0 | 1 | ❌ 无 use case |
| 读写同周期 | 1 | 1 | ✅ **仅此配置** |
| 双写 | 0 | 2 | ❌ 不支持 |
| 双读 | 2 | 0 | ❌ 不支持 |

### D2：Same-cycle read/write collision policy

**Read-before-write（读优先）。同周期 read 看到旧数据，write 写入新数据，两者互不干扰。**

理由：

- 这是最常见的 FIFO RAM 策略：read 用组合逻辑从 array 中取数，write 在时钟沿写入。
- 在 FIFO 中，read（`rptr`）和 write（`wptr`）通常指向不同地址，collision 极少发生；
  但当 DEPTH=1 且同时 fire 时，read 会看到旧数据（这正是预期行为）。
- 与 `read_latency=1` 的 memory 模型一致：read result 在当前 clock edge 之前可见，
  write 的数据在下一 clock edge 才生效。
- SV lowering 映射为：`assign out_data = mem[rptr];`（组合 read），
  `always_ff @(posedge clk) mem[wptr] <= in_data;`（sequential write）。

**不支持** write-first 策略。如果后续需要 write-first RAM（例如 register file 的
read-modify-write），应在新的设计冻结中定义，不能复用当前 FIFO 的设计。

### D3：Head/tail pointer width

**Head pointer（`rptr`）和 tail pointer（`wptr`）均为 `log2(DEPTH)` 位宽的 unsigned
register（`uN` 类型），其中 `N = ceil(log2(DEPTH))`。**

- 对于 `DEPTH=16`：`reg rptr: u5 reset 0; reg wptr: u5 reset 0;`
- 指针不实现 wrap-around 检测；自然的 modular overflow 处理 wrap：
  当 `wptr = 2^N - 1` 时 `wptr + 1` 溢出为 0。
- checker 检查 pointer width 与 DEPTH 匹配：
  - `uN` 必须满足 `2^N >= DEPTH`。
  - `uN` 允许比 `ceil(log2(DEPTH))` 宽（例如 DEPTH=16 时 `u6` 也可接受），
    但不能更窄。
- 不使用 gray code encoding（full/empty 通过 `count` 寄存器判断，不依赖 pointer
  comparison）。

### D4：Occupancy semantics

**使用独立的 `count` 寄存器跟踪 occupancy，不依赖 head/tail 比较。**

```
reg count: uN reset 0;
```

- `count` 在每个时钟沿按以下方式更新：

  ```
  count := count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0);
  ```

- `count` 是 unsigned 寄存器，和 pointer 一样 `N = ceil(log2(DEPTH))`。
- **不允许** count 溢出：
  - `count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0)` 的结果由 checker 验证在
    `[0, DEPTH]` 范围内（关于二进制补码/unsigned 的计算语义）。
  - 当 `count == DEPTH` 时 `in.ready` 为 `0`，禁止 in.fire；
  - 当 `count == 0` 时 `out.valid` 为 `0`，禁止 out.fire；
  - checker 验证这两个 guard 条件已存在，否则发出 diagnostic。
- 不使用 `rptr == wptr` 推断 empty/full（因为 full 时 rptr==wptr 与 empty 时相同，
  需要额外区分），而是单纯依赖 count 判断。
- 暂不引入 `almost_full` / `almost_empty` signals；这些是 FIFO 微架构变体，
  应在单独的 design freeze 中定义。

### D5：Backpressure semantics

**两个 drive 表达式控制 ready/valid backpressure：**

```
drive in.ready  = count != DEPTH;
drive out.valid = count != 0;
```

- `in.ready` 为高时表示 FIFO 未满（`count < DEPTH`），可接受写入。
- `out.valid` 为高时表示 FIFO 非空（`count > 0`），可读取数据。
- `out.data` 由 combinational `data.read(rptr)` 驱动，与 `out.valid` 同步。
- `in.fire == in.ready && in.valid`（由 stream protocol 定义）。
- `out.fire == out.ready && out.valid`（由 stream protocol 定义）。
- Checker 应验证 `in.ready` 和 `out.valid` 的 drive 表达式与 count register
  和 DEPTH constant 一致。
- 不实现 downstream `out.ready` 对 count update 的条件性影响：
  `out.fire` 已经要求 `out.ready && out.valid`，不需要额外语义。

### D6：Comb drive forwarding for read data

**`out.data = data.read(rptr)` 是 combinational drive，不是 sequential read。**

- `data.read(rptr)` 读出的值在同一时钟周期内直接出现在 `out.data` 上。
- 这与 `sync_mem` 的 `read_latency=1` 模型**不冲突**：
  `read_latency=1` 指的是 `read mem[addr] -> reg` 这种 read-target-register 的
  sequential read。而 combinational `data.read(rptr)` 是通过一个单独的
  combinational read port 实现的，它在 SV 中映射为 `assign out_data = mem[rptr]`。
- Checker 必须区分两种 memory read：
  - **Sequential read**：`read mem[addr] -> reg;`，结果下一周期可见。
  - **Combinational read**：`data.read(addr)` 在 comb drive 中使用，结果同周期可见。
- 不支持 `out.data` 使用 sequential read + pipeline register 的形式
  （即 `data.read(rptr) -> out_data_reg;` 的方式来驱动 `out.data`），
  因为这会引入额外一周期延迟，改变 FIFO 的 cycle-level 行为。
  **如果需要 registered read-output FIFO，应在新的设计冻结中定义。**

### D7：Reset behavior

**所有 registers 在 reset 时归零：**

```
reg rptr: u5 reset 0;
reg wptr: u5 reset 0;
reg count: u5 reset 0;
```

- `rptr = 0`, `wptr = 0`, `count = 0` → FIFO 初始为 empty。
- Memory 本身不需要 reset（`sync_mem` 不要求 reset）。
- SV lowering 生成：
  ```systemverilog
  always_ff @(posedge clk) begin
    if (rst) begin
      rptr <= 0;
      wptr <= 0;
      count <= 0;
    end else begin
      // seq body
    end
  end
  ```
- `out.data` 在 reset 后无定义（`mem[0]` 初始状态未知），但 `out.valid` 为 0，
  downstream 不应采样 `out.data`。

## 设计边界总结

| 维度 | 决策 | 状态 |
|---|---|---|
| Memory ports | 1 read + 1 write，`ports=2`，`read_latency=1` | 🔮 待实现 |
| Collision policy | Read-before-write | 🔮 待实现 |
| Pointer width | `log2(DEPTH)`，unsigned modular wrap | 🔮 待实现 |
| Occupancy tracking | 独立 count register | 🔮 待实现 |
| Backpressure | `in.ready = count != DEPTH`，`out.valid = count != 0` | 🔮 待实现 |
| Reset | 所有 reg 归零，head=tail=0 | 🔮 待实现 |
| Read data forwarding | Combinational `data.read(rptr)` → `out.data` | 🔮 待实现 |
| Collision diagnostic | 同地址 read-after-write → checker diagnostic | 🔮 待实现 |

## 非目标

- 不支持 registered read-output FIFO（`out.data` 多一周期 pipeline）。
- 不支持 `almost_full` / `almost_empty` / `count` 的 programmable threshold。
- 不支持异步 FIFO、dual-clock FIFO。
- 不支持 `DEPTH=1` 的退化情况（技术上可达，但 checker 可能发出警告）。
- 不支持 out-of-order read/write、memory bypassing、store-and-forward 语义。
- 不支持 `reset(1) / reset(0)` 以外的 reset 极性。
- 不支持 write-first collision policy。
- 不支持 `data.read(rptr)` 以外的 expression-level read method 形式
  （例如 `x := data.read(ptr) + 1`，保持 RVL0605）。

## Trace/evidence 预期

以下 golden artifacts 必须随 memory-backed FIFO 的第一实现 gate 一起产生：

| Artifact | 来源 | 预期 |
|---|---|---|
| `check` golden | `cargo run -- check examples/sync_fifo.rvl` | ✅ 无 diagnostic |
| `check --json` golden | `cargo run -- check --json examples/sync_fifo.rvl` | ✅ 完整 JSON |
| `ast-json` golden | `cargo run -- ast-json examples/sync_fifo.rvl` | ✅ FIFO AST |
| `format` golden | `cargo run -- format examples/sync_fifo.rvl` | ✅ 等价的 canonical 输出 |
| `emit-sv` golden | `cargo run -- emit-sv examples/sync_fifo.rvl` | ✅ 可综合 SV |
| Trace sidecar | `sv-trace-json` | ✅ 覆盖所有 intent kinds |
| Golden diff 检查 | `git diff --check` | ✅ 无 whitespace error |

Verification gates：

```bash
git diff --check
cargo test -p ravel-parser    # parser/AST tests
cargo test -p ravel-check     # checker accepted/unsupported tests
cargo test -p ravel-emit-sv   # SV golden tests
cargo test -p ravel-cli --test cli  # CLI golden tests
uv run python -m unittest tests.python.test_file_list tests.python.test_project_status
```

## 未来实现子任务

### Subtask 1：Parser / AST（dual-port memory and combinational read surface）

- 扩展 `MemoryDecl` 支持 `ports=2` 和 `read_latency=0`（comb read port）的 parsing。
- 在 parser 中接受 `data.read(addr)` 作为 combinational expression
  （当前仅在 sequential read-target 上下文中解析 `memory.read(addr)`）。
- 新增 golden example `examples/sync_fifo.rvl` 为 `limited_current_gate`。
- Parser/AST tests 覆盖 dual-port declaration 和 combinational read expression。

### Subtask 2：Checker（FIFO structural semantics and collision policy）

- 验证 `ports=2` 的 memory 声明与 `read_latency=1` 不冲突。
- 验证 sequential block 中最多一个 write operation 到 dual-port memory。
- 验证 combinational drive 中最多一个 `data.read(addr)` reference。
- 验证每个 read/write 的 address expression 是 pointer register。
- 验证 `count` 更新公式合法，backpressure guard 存在。
- 验证 pointer width = `log2(DEPTH)`。
- 新增 checker diagnostics（RVL08xx range，具体号码在实现时分配）。

### Subtask 3：Emitter（dual-port SV lowering）

- Dual-port memory 的 SV lowering：`logic [DATA_WIDTH-1:0] mem [0:DEPTH-1];`
  （数据声明与 single-port 相同，但 read/write 各用独立端口）。
- Comb drive forwarding：`assign out_data = mem[rptr];`。
- Sequential write：`always_ff @(posedge clk) if (in.fire) mem[wptr] <= in.data;`。
- Seq block 中的 register update（rptr, wptr, count）保持现有 singleton-assignment
  SV lowering。
- SV golden 验证 cycle-level behavior。

### Subtask 4：Formatter / Goldens / Docs

- Formatter golden 验证 `data.read(rptr)` 的 canonical form（属 expression-level read，
  应该直接保留；不 desugar 到 sequential `read ... -> reg`）。
- AST JSON golden 验证 dual-port memory 的完整 AST。
- Trace golden 覆盖 MemoryRead、MemoryWrite、SeqAssign（wptr, rptr, count）、
  Drive（in.ready、out.valid、out.data）。
- Check JSON golden 验证 zero-diagnostic 通过。
- `examples/status.json`、`PROJECT_MANIFEST.json`、`docs/project_status_zh.md`、
  `tests/README.md` 同步。

### Subtask 5：Diagnostics coverage

- 覆盖 unsupported FIFO patterns：
  - `ports=2` + `read_latency=0` 的组合。
  - 缺少 backpressure guard（无 `in.ready` 或 `out.valid` drive）。
  - `data.read(rptr)` 出现在 seq block 内而非 comb drive。
  - Pointer width 小于 `log2(DEPTH)`。
  - 同一 seq block 中两次 write 到 dual-port memory。
  - 同一 comb drive 中两次 read 同一个 memory。
- Update `docs/diagnostics_coverage_zh.md`。

### Subtask 6：Benchmark Protocol

- Benchmark seed task 包含 FIFO-related 变体（例如 full-parameterized FIFO，
  minimal DEPTH=2 FIFO，registered-output FIFO 等作为 negative/unimplemented
  边界测试）。
- No-model check pass。

### Subtask 7：Graduation review

当以上所有 subtask 完成且 FIFO 每项设计决策均已实现，full/arbitrary-depth
FIFO 才能从 future target 升为 current gate。固定 depth=4 的
`examples/sync_fifo.rvl` 已在 v0.4 作为 limited gate 毕业。

Graduation 后的 follow-up 方向（不在当前范围内）：

- `almost_full` / `almost_empty` 的可编程阈值。
- 异步 FIFO、dual-clock FIFO。
- Formal liveness verification（assertion support for FIFO empty/full）。
- Registered read-output FIFO（增加一级 output pipeline register）。
