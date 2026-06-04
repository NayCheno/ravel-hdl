# Memory Method-Call Slice Plan

更新时间：2026-06-04。

本文冻结 `ram.read(addr)` / `ram.write(...)` 后续切片边界。当前 RavelHDL
只支持 core-style sync memory syntax：

```ravel
write ram[addr] := data when enable;
read ram[addr] -> reg;
```

method-call surface 仍是 advanced target，不是 current support。

## Current Status

当前已实现：

- memory declaration：`memory ram: sync_mem<T, depth=N, read_latency=1, ports=1>;`
- core-style sequential write：`write ram[addr] := data when enable;`
- core-style sequential read：`read ram[addr] -> reg;`
- checker diagnostics `RVL0801`-`RVL0807`；
- RHS method-call expression AST preservation；
- RHS method-call unsupported checker diagnostic `RVL0605`；
- statement-level memory method-call unsupported parser diagnostic `RVL0010`。

当前未实现：

- statement-level `ram.write(addr, data);` semantics；
- expression-level `ram.read(addr)` semantics；
- expression-level read latency modeling；
- memory method-call SystemVerilog lowering；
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

## First Implementation Slice

第一实现切片已完成 dedicated unsupported diagnostics：

- parser 识别 statement-level method-call shape，例如 `data.write(wptr, in.data);`；
- 返回稳定 `RVL0010` unsupported diagnostic，而不是 generic bad-line parse error；
- CLI JSON golden 锁定 statement-level method-call payload；
- diagnostics matrix 和 LLM contract 同步；
- 不修改 AST、checker、formatter、emitter 或 examples status。

这个切片让 `examples/sync_fifo.rvl` 在已越过 `param` skeleton 和
constant-only `depth=DEPTH` reference 后，后续仍能对 `data.write(...)` 给出
可修复诊断，而不是误导为普通语法错误。

## Later Support Checklist

真正支持 method-call write sugar 前，必须同时覆盖：

- grammar/parser：只接受 `memory_ident.write(addr, data);` statement；
- AST：可选择 desugar 到现有 `MemoryWrite`，避免新增 parallel memory op model；
- checker：复用现有 memory diagnostics 和 duplicate-owner rules；
- formatter：决定输出 method-call source 还是 canonical core-style syntax；
- emitter：不新增 lowering path，继续由 existing memory op lowering 处理；
- CLI/goldens：check、format、emit-sv 和 diagnostics owner tests；
- docs/status：明确只支持 write sugar，不支持 expression-level read。

## Non-Goals For The First Slice

- 不支持 `ram.read(addr)` expression。
- 不支持 `drive out = ram.read(addr);`。
- 不支持 accumulator-style `acc + ram.read(...)`。
- 不支持 method-call write enable parameter。
- 不支持 two-port memory。
- 不支持 ready/valid memory request/response。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

`examples/memory_accumulator.rvl` 只有在以下条件全部满足后才能从
`advanced_design_target` 升为 current gate：

- expression-level memory read latency semantics 已设计并实现；
- accumulator control-flow 和 read result timing 有 checker tests；
- SV emitter 有 read pipeline / accumulator golden；
- `check`、`ast-json`、`format` 和 `emit-sv` goldens 全部存在；
- diagnostics matrix 覆盖 unsupported 和 supported memory method-call 边界；
- `examples/status.json`、`docs/project_status_zh.md` 和 validation docs 同步。

## Validation For This Design Freeze

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```
