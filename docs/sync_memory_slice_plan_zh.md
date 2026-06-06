# Sync Memory Primitive 最小切片计划

更新时间：2026-06-04。

本文记录 Phase 6 sync memory primitive 的第一垂直切片及 v0.4 limited two-port
扩展。当前已实现
`memory ... sync_mem<..., depth=N|PARAM, read_latency=1, ports=1|2>` 的
read-first core syntax，并已用 `examples/single_port_mem.rvl` 和
`examples/guarded_sync_memory.rvl`、`examples/seq_when_else_memory.rvl` 和
`examples/nested_sync_memory.rvl`、`examples/fsm_memory_guarded.rvl` 锁定 flat seq、
one-level guarded seq、one-level `when/else` branch、nested guarded seq 与
guarded match branch 五种 gate；statement-level `ram.write(addr, data);`
sugar 和 statement-level `ram.read(addr) -> reg;` sugar 已作为 frontend desugar
支持。`examples/dual_port_mem.rvl` 和 `examples/sync_fifo.rvl` 锁定 limited
`ports=2` 使用边界。
`examples/memory_accumulator.rvl` 当前是 D4 limited current gate，使用 explicit
core sync read 和 enum-state FSM 控制；expression-level `ram.read(addr)` 仍由
invalid fixture 覆盖 unsupported diagnostics。

## 当前状态

- 当前 parser / AST 接受 memory declaration、`write ram[addr] := data when en;`、
  statement sugar `ram.write(addr, data);`、`read ram[addr] -> reg;` 和
  statement sugar `ram.read(addr) -> reg;`，并允许
  这些 memory statements 出现在当前一层 seq `when`、`when/else` guard 或 nested
  `when` guard 内。
- 当前 checker 使用 `RVL0801`-`RVL0807` 检查 depth/latency/ports、operation
  target、address width、write data、write enable、read target 和 per-port
  duplicate operation。`ports=2` 是 limited gate，不表示完整 memory controller
  或 collision policy。
- 当前 emitter 生成 module-local unpacked array 和 `always_ff` read/write pattern。
- 当前 formatter 支持 canonical rendering，并把 `.write` sugar 输出为 core-style
  `write ram[addr] := data;`。
- 当前 expression policy 已能把 `data.read(rptr)` 这类 RHS method call 保存为
  internal Expr AST，并用 `RVL0605` 报告 unsupported；除 `.write(addr, data)`
  statement sugar 外，其他 statement-level memory method call 继续使用 parser
  diagnostic `RVL0010`；expression-level read latency semantics 和 lowering 仍未
  实现。

## 第一垂直切片决策

第一个 sync memory 实现切片只覆盖单个 module 内的 single-port synchronous
memory，不绑定 ready/valid、pipeline 或 QoR hints。

推荐先实现 core-style syntax，而不是 advanced example 中的 method-call
surface：

```ravel
module SinglePortMem {
  input clk: clock;
  input rst: reset;
  input wen: bit;
  input addr: u4;
  input wdata: u32;
  output rdata_out: u32;

  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  reg rdata: u32 reset 0;

  seq on rising(clk) reset rst {
    write ram[addr] := wdata when wen;
    read ram[addr] -> rdata;
  }

  drive rdata_out = rdata;
}
```

该 syntax 已作为 grammar / AST / parser / checker / emitter / formatter / CLI
tests / docs 的完整垂直切片实现。`ram.write(addr, data);` 已作为 core write
frontend sugar 支持，并 canonicalize 为 `write ram[addr] := data;`。
`ram.read(addr)` expression/statement semantics 和 lowering 仍未实现；当前分别
使用 RHS `RVL0605` 和 statement-level `RVL0010` unsupported diagnostics。

## Semantics

第一切片固定以下语义：

- `ports=1|2` only；`ports=2` 允许有限双端口 read/write pattern；
- `read_latency=1` only；
- synchronous read；
- optional synchronous write；
- read-first collision behavior：同一 cycle 对同一地址 read/write 时，read 返回旧值；
- memory array 本身不 reset；
- read target 必须是 register；
- write 只能出现在 `seq` 中；
- address type 必须是 unsigned integer，width 至少能覆盖 `depth`；
- data type 必须和 memory element type exact match；
- no initialization。

Read-first SV ordering 可以用 nonblocking assignment 表达：

```systemverilog
always_ff @(posedge clk) begin
  if (wen) begin
    ram[addr] <= wdata;
  end
  rdata <= ram[addr];
end
```

## AST / Checker Boundary

需要新增的最小 AST 概念：

- `MemoryDecl { name, elem_ty, depth, read_latency, ports, span }`；
- `MemoryWrite { memory, addr, data, enable, span }`；
- `MemoryRead { memory, addr, target_reg, span }`。

Checker 最少需要：

- duplicate memory name 使用现有 symbol duplicate 规则或新 memory symbol kind；
- memory element type 必须可映射到 SV packed logic；
- `depth` 必须为正整数 constant；
- `read_latency` 只能为 `1`；
- `ports` 只能为 `1`；
- address expression width 覆盖 `ceil_log2(depth)`；
- write data expression type exact match；
- write enable 是 `bit` / `bool` / `u1`；
- read target 是 declared register，且遵守现有 seq single-assignment 规则；
- `ports=1` 时每个 memory 每个 seq block 最多一个 read 和一个 write；
- `ports=2` 时允许有限两个同类 operation，但不做 port role 命名、仲裁或
  same-address collision diagnostic。

建议 memory diagnostics 使用 `RVL0801`-`RVL0899`，不要复用 protocol 或 raw RHS
diagnostics 范围。

## Emitter Boundary

第一切片只需要生成 module-local unpacked array：

```systemverilog
logic [31:0] ram [0:15];
```

并在 owning `always_ff` 中 lower read/write。不要在第一切片加入：

- vendor RAM attributes；
- initialization files；
- byte enable；
- dual-port generation；
- async read；
- write-first/no-change policy options；
- Verilator/Yosys synthesis gates。

## Implemented Tests

当前第一切片已覆盖：

- parser unit test：memory declaration、read statement、core write statement 和
  `.write` method-call statement sugar；
- checker tests：bad depth、unsupported latency/ports、addr width too small、wrong
  data width、write enable mismatch、read target not reg、duplicate memory
  operation；
- CLI JSON diagnostics for `examples/invalid/bad_sync_memory.rvl` plus
  per-code `RVL0802`-`RVL0807` invalid fixtures；
- emitter golden for `examples/single_port_mem.rvl` and
  `examples/guarded_sync_memory.rvl` / `examples/seq_when_else_memory.rvl` /
  `examples/nested_sync_memory.rvl` / `examples/fsm_memory_guarded.rvl`；
- formatter golden for `examples/single_port_mem.rvl` and
  `examples/guarded_sync_memory.rvl` / `examples/seq_when_else_memory.rvl` /
  `examples/nested_sync_memory.rvl` / `examples/fsm_memory_guarded.rvl`，plus
  crate-local `.write` sugar canonicalization test；
- status docs update that only the single-port read-first slice is supported。

## Non-Goals

- expression-level `ram.read(addr)` and full method-call memory surface beyond
  statement-level `.write(addr, data)` sugar；
- `memory_accumulator` as a pass gate；
- ready/valid memory request/response ports；
- `ports > 2`、独立端口命名、仲裁、collision forwarding；
- `read_latency > 1`；
- memory initialization；
- byte enable；
- QoR attributes；
- CIRCT/MLIR memory lowering。

## Graduation Rule

`examples/memory_accumulator.rvl` can graduate only after accumulator/control
semantics, memory method/core integration, SV golden or simulation gate,
diagnostics tests, and status docs all exist. A benchmark JSONL `check_pass`
row alone is not a support claim.
