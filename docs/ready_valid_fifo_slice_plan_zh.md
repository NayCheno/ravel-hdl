# Ready/Valid FIFO Slice Plan

更新时间：2026-06-04。

本文冻结 `examples/sync_fifo.rvl` 的后续拆分顺序。当前 `sync_fifo` 仍是
`advanced_design_target`，不是 current compiler gate。

## Current Blocking Points

`examples/sync_fifo.rvl` 当前已接受以下 module metadata skeleton：

```ravel
param DEPTH: u32 = 16;
```

完整 FIFO 仍首先在以下未实现 memory declaration 处失败：

```ravel
memory data: sync_mem<u32, depth=DEPTH, read_latency=1, ports=2>;
```

后续至少还依赖以下未实现能力：

- parameterized memory depth，例如 `depth=DEPTH`；
- two-port sync memory；
- method-call memory surface，例如 `data.write(...)` / `data.read(...)`；
- ready/valid registered buffering policy；
- count update 中的 protocol arithmetic；
- full/empty correctness and liveness reasoning。

## First Implementation Slice

第一实现切片已完成 module-scope `param` declaration skeleton：

- parser/AST 接受 `param NAME: type = literal;`；
- formatter 能输出 canonical param declaration；
- parser 当前只接受 decimal literal value，不接受 parameter expression；
- checker 不把 params 当作 signal symbols，也不做 constant evaluator；
- `sync_fifo` 不因此毕业，因为 `depth=DEPTH`、two-port memory 和 method-call
  memory surface 仍未实现；
- `examples/status.json` 不变。

这个顺序优于直接实现 FIFO：`param` 是独立 frontend surface，可以用小型 fixture
验证，不需要同时设计 memory ports、ready/valid liveness 或 scheduling。

## Follow-Up Order

推荐后续顺序：

1. `param` skeleton：module metadata only，不做 constant folding（已完成）。
2. Constant-only parameter reference：只允许 memory depth 读取 literal param。
3. Dedicated unsupported diagnostics for statement-level memory method calls（已完成）。
4. Single-entry ready/valid register slice gate，不使用 memory。
5. Single-port FIFO-like buffer gate，只支持 depth 1 或 fixed depth without two-port RAM。
6. Two-port memory design decision and checker/emitter slice。
7. Full `examples/sync_fifo.rvl` graduation review。

每一步都必须独立更新 grammar/AST/parser/checker/emitter/formatter/CLI/golden/tests/docs；
不能因为某个前置 slice 通过就把 `examples/sync_fifo.rvl` 加入 validation gate。

## Non-Goals For The First Slice

- 不实现 parameter expression evaluation。
- 不支持 `depth=DEPTH`。
- 不支持 multi-port memory。
- 不支持 memory method calls。
- 不实现 full/empty correctness checks。
- 不生成 FIFO-specific SystemVerilog。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

`examples/sync_fifo.rvl` 只有在以下条件全部满足时才能从
`advanced_design_target` 升为 current gate：

- `param DEPTH` declaration 和 `depth=DEPTH` policy 已实现并测试；
- memory surface、ports、read/write latency 和 data width policy 已实现并测试；
- ready/valid `in.ready` / `out.valid` / `.fire` usage 全部通过 checker；
- SystemVerilog emitter 有 golden，并明确 RAM/register behavior；
- `check`、`ast-json`、`format` 和 `emit-sv` goldens 全部存在；
- `examples/status.json`、`docs/project_status_zh.md`、`tests/README.md` 和
  `VALIDATION.md` 同步；
- Docker validation 通过或记录具体失败原因。

## Validation For This Design Freeze

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```
