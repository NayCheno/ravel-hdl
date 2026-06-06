# Memory Method-Call Slice Plan

更新时间：2026-06-04。

本文冻结 `ram.read(addr)` / `ram.write(...)` 后续切片边界。当前 RavelHDL
主要支持 core-style sync memory syntax：

```ravel
write ram[addr] := data when enable;
read ram[addr] -> reg;
```

statement-level `ram.write(addr, data);` 已作为 frontend sugar desugar 到现有
core write。expression-level `ram.read(addr)` 和 full method-call memory surface
仍是 advanced target，不是 current support。

## Current Status

当前已实现：

- memory declaration：`memory ram: sync_mem<T, depth=N, read_latency=1, ports=1>;`
- core-style sequential write：`write ram[addr] := data when enable;`
- core-style sequential read：`read ram[addr] -> reg;`
- statement-level write sugar：`ram.write(addr, data);`，formatter canonicalizes
  it back to `write ram[addr] := data;`
- checker diagnostics `RVL0801`-`RVL0807`；
- RHS method-call expression AST preservation；
- RHS method-call unsupported checker diagnostic `RVL0605`；
- statement-level non-write memory method-call unsupported parser diagnostic `RVL0010`。

当前未实现：

- expression-level `ram.read(addr)` semantics；
- statement-level `ram.read(addr);` semantics；
- expression-level read latency modeling；
- memory method-call SystemVerilog lowering beyond existing `.write` desugar；
- ready/valid memory coupling。

## Surface Decision

后续 method-call surface 应作为 core-style syntax 的 frontend sugar，而不是新的
memory model：

- `ram.write(addr, data)` 只能出现在 `seq` 或 supported `when` / `match` branch
  statement context；
- 初始 write sugar 不带 enable；conditional write 继续通过 enclosing `when`
  表达；
- write sugar 必须复用 `RVL0802`-`RVL0807` 的 memory target、address、data、
  enable/ownership policy；
- expression-level `ram.read(addr)` 不应在第一语义切片中支持，因为当前
  `read_latency=1` 要求显式 read target register；
- `drive out = ram.read(addr)` 和 `acc + ram.read(addr)` 仍必须保持 unsupported，
  直到有明确 latency/dataflow lowering。

## Completed Slices

第一实现切片已完成 dedicated unsupported diagnostics：

- parser 识别 statement-level method-call shape，例如 `data.write(wptr, in.data);`；
- 返回稳定 `RVL0010` unsupported diagnostic，而不是 generic bad-line parse error；
- CLI JSON golden 锁定 statement-level method-call payload；
- diagnostics matrix 和 LLM contract 同步；
- 不修改 AST、checker、formatter、emitter 或 examples status。

第二实现切片已完成 statement-level `.write` sugar：

- parser 只接受 `memory_ident.write(addr, data);` statement；
- AST 直接 desugar 到现有 `MemoryWrite`，不新增 parallel memory op model；
- checker 复用现有 `RVL0802`-`RVL0807` target/address/data/owner policy；
- formatter canonicalizes 为 `write memory[addr] := data;`；
- emitter 继续使用 existing memory write lowering；
- statement-level `ram.read(addr);` 继续返回 `RVL0010`，RHS/expression-level
  `ram.read(addr)` 继续返回 `RVL0605`。

这个切片让 `examples/sync_fifo.rvl` 在已越过 `param` skeleton、constant-only
`depth=DEPTH` reference 和 `data.write(...)` 后，进入 checker 阶段；当前首先
报告 two-port memory `RVL0801`，后续仍有 `data.read(...)` 等未实现项。

## Later Support Checklist

继续扩展 method-call surface 前，必须同时覆盖：

- grammar/parser：定义 `read` method 是 expression、statement 还是二者皆可；
- AST：避免同时存在 parallel memory op model 和 latency-ambiguous expression op；
- checker：复用现有 memory diagnostics 和 duplicate-owner rules，并显式处理
  read latency / read target；
- formatter：决定是否继续 canonicalize 到 core-style syntax；
- emitter：只有在 latency/target 语义明确后才新增 read lowering；
- CLI/goldens：check、format、emit-sv 和 diagnostics owner tests；
- docs/project_status_zh.md：明确只支持 write sugar，不支持 expression-level read。

## Expression-Level Read Boundary

`ram.read(addr)` 不能按普通 RHS expression 直接 lower。当前 memory primitive 是
`read_latency=1` 的 sequential read-first model，必须有显式 read target register。
因此 first acceptable route 只能是下面两类之一：

- 继续保持 unsupported，但把 diagnostics / hint 精细化到 read-side method；
- 或者设计新的 explicit-latency surface，使 source 明确指定 read result register
  和可观察周期，再复用 core-style memory checker/emitter policy。

在完成 latency design 前，不应支持以下形态：

- `drive out = ram.read(addr);`
- `comb { tmp = ram.read(addr); }`
- `seq { acc := acc + ram.read(addr); }`
- ready/valid response data 直接来自 method-call expression。

如果后续实现 read method，必须在同一提交覆盖：

- parser / AST 对 read method 的具体 source shape；
- checker 对 memory target、address width、read target type 和 duplicate-owner 的
  diagnostics；
- formatter 是否 canonicalize 回 `read memory[addr] -> reg;`；
- SystemVerilog read latency lowering golden；
- `examples/status.json` 和 project status 的 supported / unsupported 边界。

## Non-Goals For The First Slice

- 不支持 `ram.read(addr)` expression。
- 不支持 `drive out = ram.read(addr);`。
- 不支持 accumulator-style `acc + ram.read(...)`。
- 不支持 method-call write enable parameter。
- 不支持 two-port memory。
- 不支持 ready/valid memory request/response。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

`examples/memory_accumulator.rvl` 已作为 D4 limited current gate 毕业；以下条件
只适用于未来 expression-level/read-side memory method-call surface 或 full/generic
accumulator scheduling 的升级：

- expression-level memory read latency semantics 已设计并实现；
- accumulator control-flow 和 read result timing 有 checker tests；
- SV emitter 有 read pipeline / full accumulator golden；
- `check`、`ast-json`、`format` 和 `emit-sv` goldens 全部存在；
- diagnostics matrix 覆盖 unsupported 和 supported memory method-call 边界；
- `examples/status.json`、`docs/project_status_zh.md` 和 validation docs 同步。

## Validation For This Design Freeze

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```
