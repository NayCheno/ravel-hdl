# Memory Accumulator 延迟策略设计文档

更新时间：2026-06-04。
关联文档：`docs/memory_method_call_slice_plan_zh.md`、`docs/sync_memory_slice_plan_zh.md`。

## 目标

在 `examples/memory_accumulator.rvl` 毕业为 D4 limited current gate 之后，继续冻结
expression-level memory read 的语义边界和延迟模型。当前 gate 使用 explicit core
sync read、accumulator/result reg 和 enum-state match 控制；不支持 RHS
`ram.read(addr)`。

## 设计决策

### Q1：`ram.read(addr)` expression 是否允许？

**不允许。** 当前及下一实现切片都不支持 expression-level `ram.read(addr)`。

理由：
- `sync_mem` 的 `read_latency=1` 是 sequential read-first model，
  读取结果在下一个时钟周期才可见；expression-level read 在 RHS 中暗示
  combinational/combinatoric 语义，与当前模型冲突。
- 在 latency model 未明确定义之前，expression-level read 会导致 SystemVerilog
  lowering 歧义：是 `assign out = ram_read_result` 还是 `assign out = ram[addr]`？

### Q2：Read latency 是 0、1，还是需要 explicit target register？

**当前强制显式 read target register，latency=1。**

所有 memory read 必须通过 `read ram[addr] -> reg;` 语句，
read result 在下一个时钟周期对 `reg` 可用。不允许 `read_latency=0` 的
combinational read——这需要不同的 memory primitive。

### Q3：Expression-level read 是否可能违反 synchronous memory 模型？

**是的。** 允许 `x := ram.read(addr) + 1` 会使 latency 歧义进入 boolean/value
evaluation。Nonblocking assignment 的 read result 在同一 always_ff block 中
不可立即使用，这与 RavelHDL 的 `:=` 语义冲突。

### Q4：Accumulator 的 read-modify-write 是一个 cycle 还是 multi-cycle？

**Multi-cycle，需显式 FSM 控制。**

accumulator 的最小模型：

```
Cycle 0: read ram[addr] -> acc_reg;  // 发出读取
Cycle 1: acc_reg := acc_reg + delta;   // 累加（read result 已可用）
Cycle 2: write ram[addr] := acc_reg;   // 写回
```

因此 accumulator 是至少 3-cycle 的微架构，不是单 cycle 的 `acc + ram.read(addr)`。

### Q5：是否需要 ready/valid handshaking？

**第一切片不需要。** Ready/valid 引入 backpressure 和 stall 语义，不是
accumulator 的最小数学模型。第一 accumulator seed 应假设无 stall 环境，
使用显式 FSM 状态转移。

后续扩展可增加 ready/valid output 来信号化 accumulator busy/done。

### Q6：`read ram[addr] -> reg` 与 `ram.read(addr) -> reg` 的 canonical relation

两个形式等价：
- `read ram[addr] -> reg;` 是 core syntax
- `ram.read(addr) -> reg;` 是 statement-level sugar
- Formatter canonicalizes sugar → core syntax
- Checker/emitter 只看到 core syntax

Expression-level `ram.read(addr)`（无 `-> target`）不等于这两者，不应支持。

## 延迟模型总结

| 操作 | 延迟 | 结果可见于 | 状态 |
|---|---|---|---|
| `read ram[addr] -> reg;` | 1 cycle | 下一时钟周期 `reg` | ✅ 当前支持 |
| `ram.read(addr) -> reg;` | 1 cycle | 下一时钟周期 `reg` | ✅ 当前支持（sugar） |
| `x := ram.read(addr);` | N/A | N/A | ❌ 禁止（RVL0605） |
| `drive out = ram.read(addr);` | N/A | N/A | ❌ 禁止（RVL0605） |
| `acc_reg := acc_reg + delta;` | 1 cycle | 同 cycle `acc_reg` | ✅ 当前支持（seq assign） |
| Accumulator FSM (read→accumulate→done) | 2+ cycles | multi-cycle | ✅ D4 limited current gate |

## 未来实现子任务

Accumulator 后续支持分解为以下独立子任务，每个对应一次 implement-test-document 垂直切片：

### Subtask 1：Parser / AST（accumulator source shape）
- 已完成 D4 limited source shape：`examples/memory_accumulator.rvl`
- 不需要新 parser 语法；复用现有 match/when/read/write
- 后续如需 ready/valid memory integration，应新增独立 gate 而不是扩大 D4 含义

### Subtask 2：Checker（accumulator cycle semantics）
- D4 使用显式状态 `Read -> Accumulate` 表达 1-cycle read latency
- 后续如需自动检查 read target temporal use，再新增 checker diagnostics（RVL0820-0829 range）

### Subtask 3：Emitter（accumulator SV lowering）
- 已生成显式 FSM + sync memory read 的 SystemVerilog golden
- 后续可补仿真/形式证据验证 cycle-level behavior

### Subtask 4：Formatter / Goldens / Docs
- Formatter golden
- AST JSON golden
- Trace golden
- Check JSON golden
- status.json、PROJECT_MANIFEST、Makefile 同步
- README/project_status 更新

### Subtask 5：Diagnostics 覆盖
- 覆盖 unsupported accumulator patterns（expression-level read 等）
- Update diagnostics_coverage_zh.md

### Subtask 6：Benchmark Protocol
- Benchmark seed task 包含 accumulator 变体
- No-model check pass

## 非目标

- 不支持 `ram.read(addr)` RHS expression（RVL0605 保持）
- 不支持 expression-level `ram.read(addr)` 自动调度或 ready/valid memory integration
- 不做 vendor RAM inference
- 不做 formal equivalence proof
- 不做 dual-port accumulator

## 验收

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list tests.python.test_project_status
```

当前 `memory_accumulator.rvl` 是 D4 limited current gate。所有 expression-level
memory read 继续由 `examples/invalid/unsupported_method_call.rvl` 覆盖稳定
diagnostic（RVL0605），repair hint 指向 core syntax。
