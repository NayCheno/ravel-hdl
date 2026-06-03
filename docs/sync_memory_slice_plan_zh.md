# Sync Memory Primitive 最小切片计划

更新时间：2026-06-03。

本文是 Phase 6 readiness 文档，不实现 `memory` / `sync_mem` 语法。
`examples/memory_accumulator.rvl` 当前仍是 design target，并已作为
unsupported parse-phase diagnostics 测试锁定。

## 当前状态

- 当前 parser 不接受 `memory ram: sync_mem<...>;`。
- 当前 AST 没有 memory declaration、memory read 或 memory write statement。
- 当前 checker 不检查 address width、data width、read/write collision 或 port
  conflict。
- 当前 emitter 没有 RAM pattern。
- 当前 expression policy 已能把 `data.read(rptr)` 这类 method call 保存为
  internal Expr AST，并用 `RVL0605` 报告 unsupported；memory semantics 和
  lowering 仍未实现。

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

该 syntax 是计划，不是当前 grammar。实现时必须作为 grammar / AST / parser /
checker / emitter / CLI tests / docs 的完整垂直切片提交。

## Semantics

第一切片固定以下语义：

- `ports=1` only；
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
- 每个 memory 每个 seq block 最多一个 read 和一个 write，直到 port model 扩展。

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

## Required Tests

第一实现 commit 至少需要：

- parser unit test：memory declaration、read statement、write statement；
- checker tests：bad depth、unsupported latency/ports、addr width too small、wrong
  data width、read target not reg、duplicate memory operation；
- CLI JSON diagnostics for one invalid memory fixture；
- emitter golden for `SinglePortMem`；
- formatter behavior decision：either support memory syntax in canonical renderer or
  explicitly reject formatting until renderer support lands in the same slice；
- status docs update that only the single-port read-first slice is supported。

## Non-Goals

- method-call surface `ram.read(addr)` / `ram.write(addr, data)`；
- `memory_accumulator` as a pass gate；
- ready/valid memory request/response ports；
- multiple ports；
- `read_latency > 1`；
- memory initialization；
- byte enable；
- QoR attributes；
- CIRCT/MLIR memory lowering。

## Graduation Rule

`examples/memory_accumulator.rvl` can graduate only after expression checking,
memory read/write syntax, SV golden or simulation gate, diagnostics tests, and
status docs all exist. A benchmark JSONL `check_pass` row alone is not a support
claim.
