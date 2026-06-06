# Ready/Valid FIFO Slice Plan

更新时间：2026-06-04。

本文冻结 `examples/sync_fifo.rvl` 的拆分顺序和 v0.4 毕业边界。v0.4 已将
固定 depth=4 的 `sync_fifo.rvl` 升级为 `limited_current_gate`；完整任意深度
FIFO 仍是 `advanced_design_target`。

## v0.4 Current Boundary

`examples/sync_fifo.rvl` 当前使用以下 module metadata skeleton：

```ravel
param DEPTH: u32 = 16;
```

并已支持后续 memory declaration 中的 constant-only depth reference：

```ravel
memory data: sync_mem<u32, depth=DEPTH, read_latency=1, ports=2>;
```

`depth=DEPTH` 会解析为 `DEPTH` 的求值后常量；RHS expression 中的 `DEPTH`
也会作为 constant reference 处理，并在 SystemVerilog 中引用 module-local
`localparam`。当前已支持 decimal / `0b` / `0x` / sized based integer
literal、此前声明 param reference、`+` / `-` / `*` / `/` / `%` 常量表达式和
`log2ceil` / `clog2` 单参 helper，但 memory array range 仍使用已求值
numeric depth；这仍不代表完整 constant propagation、
前向引用、SV `parameter` override lowering 或 arbitrary-depth FIFO。
`data.write(...)` statement sugar 已 desugar 到现有 core write，`ports=2` 的
limited two-port memory gate 已支持。v0.4 的 `sync_fifo.rvl` 使用 fixed-depth、
explicit-register/pointer/count pattern 毕业为 current gate。

完整 FIFO（L5）仍至少依赖以下未实现能力：

- expression-level / read-side memory method surface，例如 `data.read(...)`；
- arbitrary-depth / parameterized memory-backed FIFO；
- FIFO-specific structural checker for full/empty/count/pointer invariants；
- formal 或更强 simulation coverage for full/empty correctness and liveness reasoning。

## Completed Frontend Slices

第一实现切片已完成 module-scope `param` declaration skeleton：

- parser/AST 接受 `param NAME: type = const_expr;`；
- formatter 能输出 canonical param declaration；
- parser 这个历史切片当时只支持 decimal literal、此前声明 param reference
  和 `+` / `-`；后续切片已扩展到 `*` / `/` / `%`、`log2ceil` / `clog2`
  以及 based/sized integer literal；
- checker 当时不把 params 当作 RHS symbols，也不做 general constant evaluator；
- `examples/status.json` 不变。

第二个 frontend slice 已完成 constant-only memory depth reference：

- `memory ... sync_mem<T, depth=PARAM, read_latency=1, ports=1>;` 可引用此前
  module-scope 可求值 param；
- parser 会把该 reference 解析为 `MemoryDecl.depth` 数值，checker/emitter 沿用
  现有 single-port sync memory policy；
- 不支持 arbitrary parameter expression、param 前向引用、general 参数 RHS signal、
  SystemVerilog parameter/localparam emission 或 FIFO-specific lowering；
- `sync_fifo` 不因此毕业，因为 two-port memory、expression-level read method
  surface 和 ready/valid buffering 仍未实现。

第三个 frontend slice 已完成 statement-level write method sugar：

- `memory_ident.write(addr, data);` 可出现在 `seq`、supported `when` / `match`
  branch statement context；
- parser 直接 desugar 到现有 `MemoryWrite`，checker/emitter 复用 single-port
  sync memory policy；
- formatter canonicalizes 为 `write memory[addr] := data;`；
- 不支持 write enable argument、expression-level `data.read(...)`、two-port
  memory 或 FIFO-specific lowering；
- `sync_fifo` 不因此毕业，因为 `ports=2`、`data.read(...)`
  和 ready/valid buffering 仍未实现。

第四个 frontend/checker slice 已完成 evaluated param RHS reference：

- checker 将 prior evaluated param 作为只读 RHS constant symbol 处理；
- current parsed RHS expression slice 可引用 param；comparison 中的 param 会复用
  现有 unsigned contextual integer literal fit 检查；
- emitter 现在会生成 module-local `localparam`，并将 supported RHS param ident
  lower 为对应 localparam 名称；memory array range 仍使用已求值 numeric depth；
- 不支持 arbitrary parameter expression、前向引用、完整 param constant propagation 或
  FIFO-specific lowering；
- `sync_fifo` 不因此毕业，因为 `ports=2`、`data.read(...)` 和 ready/valid
  buffering 仍未实现。

第五个 protocol slice 已完成 explicit-register two-slot buffer gate：

- `examples/ready_valid_two_slot_buffer.rvl` 使用显式 `count` / payload registers
  表达一个 two-slot registered buffer；
- accept / consume / simultaneous fire 的更新都通过每个 register 一个
  canonical next-state assignment 表达；
- 该 gate 不使用 `memory` declaration、array syntax、two-port RAM 或 read latency
  modeling；
- `sync_fifo` 不因此毕业，因为 `ports=2`、`data.read(...)`、memory-backed FIFO 和
  full FIFO correctness 仍未实现。

这个顺序优于直接实现 FIFO：`param` / constant depth reference 是独立 frontend
surface，可以用小型 fixture 验证，不需要同时设计 memory ports、ready/valid
liveness 或 scheduling。

## Follow-Up Order

推荐后续顺序：

1. `param` skeleton：module metadata only，不做 constant folding（已完成）。
2. Constant-only parameter reference：只允许 memory depth 读取 prior literal param
   （已完成）。
3. Dedicated unsupported diagnostics for statement-level memory method calls（已完成）。
4. Statement-level `.write(addr, data)` sugar desugar（已完成）。
5. Decimal-literal param RHS reference（已完成）。
6. Single-entry ready/valid register slice gate，不使用 memory（已完成）。
7. Single-port FIFO-like buffer gate，只支持 depth 1 或 fixed depth without
   two-port RAM（已完成为 two-slot explicit-register buffer）；该 gate 必须先单独冻结
   data/register state、full/empty update 和 ready/valid handshake boundary，
   不能直接复用 full FIFO example。
8. Two-port memory design decision and checker/emitter slice；必须先有端口、
   read/write collision、latency 和 SV lowering policy，不能只因为
   single-port memory gate 已存在就接受 `ports=2`。
9. Expression-level / read-side memory method design；必须先冻结 latency / target
   register policy，再考虑 `data.read(...)`。
10. Full arbitrary-depth FIFO graduation review（v0.4 只毕业 fixed-depth
    `examples/sync_fifo.rvl`）。

每一步都必须独立更新 grammar/AST/parser/checker/emitter/formatter/CLI/golden/tests/docs；
不能因为某个前置 slice 通过就把 full/arbitrary-depth FIFO 写成 current gate。

## Single-Entry Register Slice Decision

FIFO 前的第一个 protocol implementation candidate 已作为 single-entry
ready/valid register slice gate 落地，而不是直接支持 `examples/sync_fifo.rvl`。

该 slice 的目标是验证最小 registered buffering policy：

- 一个 `full` / valid bit register；
- 一个 data payload register；
- `in.ready` 由 buffer 空闲或 downstream ready 决定；
- `out.valid` 由 `full` 决定；
- `out.data` 来自 data register；
- sequential logic 在 accept 和 consume events 上更新 registers。

该 slice 不应引入 memory、multi-entry FIFO、two-port RAM、formal liveness 或
QoR scheduling。它也不应依赖 `pipeline` / `stage` syntax。

主要设计阻塞点不是 ready/valid field flattening，而是 sequential assignment
ownership：一个真实 register slice 通常需要在 accept / consume / simultaneous
fire 等互斥或优先级分支中更新同一 register。当前 checker 对 duplicate seq
assignment 保持保守策略。第一个 register-slice implementation gate 应采用
`docs/seq_control_flow_semantics_zh.md` 中冻结的 canonical single-assignment
route：每个 register 一个 next-state assignment，用 expression 表达 priority；
不要在该 slice 中新增 same-register branch merge analysis。

已完成的 first implementation gate 使用 `examples/ready_valid_register_slice.rvl`
这个小 fixture，并在同一提交补齐：

- grammar / canonical profile 状态说明；
- parser/AST tests；
- checker tests 覆盖 accepted path 和 duplicate/unsupported path；
- SV golden；
- `check --json`、`ast-json`、`format`、`emit-sv` goldens；
- `examples/status.json`、`PROJECT_MANIFEST.json`、`docs/project_status_zh.md` 和
  `tests/README.md` 同步。

该 gate 不支持 memory、multi-entry FIFO、two-port RAM、pipeline/stage syntax 或
same-register branch merge analysis；v0.4 后续毕业的 `examples/sync_fifo.rvl`
属于独立 fixed-depth memory-backed FIFO gate。

## Fixed-Depth FIFO-Like Buffer Boundary

single-entry register slice 之后的 first FIFO-adjacent gate 已作为
two-slot registered-buffer gate 落地，而不是 memory-backed FIFO。该边界为：

- 使用少量显式 registers 表达 occupancy 和 payload state；
- `in.ready` / `out.valid` 只由 occupancy 和 downstream ready 组合得到；
- accept / consume / simultaneous fire 的 next-state 通过每个 register 一个
  canonical assignment 表达；
- 只使用当前已支持的 ternary、comparison、boolean 和 simple arithmetic slices；
- 不使用 `memory` declaration、two-port RAM、array-like syntax 或 read latency
  modeling。

该 gate 的目的不是证明 full FIFO correctness，而是验证比 single-entry
register slice 多一个 occupancy/state transition 场景。已完成的实现提交补齐：

- `examples/ready_valid_two_slot_buffer.rvl` 的 `check`、`ast-json`、`format` 和
  `emit-sv` goldens；
- checker accepted path 通过 current-gate `check` / `check --json` goldens 覆盖；
- `examples/status.json`、`PROJECT_MANIFEST.json`、`docs/project_status_zh.md`、
  `tests/README.md` 和 validation docs；
- 明确说明该 gate 不支持 `examples/sync_fifo.rvl`、`ports=2`、`data.read(...)`
  或 memory-backed FIFO。

如果实现需要 guarded sibling assignments、array indexing、multi-port memory 或
expression-level read，则说明该 fixture 超出 first gate，必须拆回 design issue。

## Two-Port Memory Boundary

`ports=2` 的 first gate 应该是 sync memory primitive 的小切片，而不是 FIFO
小切片。推荐 first policy：

- declaration 只接受 `ports=2` 和 `read_latency=1` 的 narrow case；
- statement surface 仍使用 core-style `write memory[addr] := data when enable;`
  和 `read memory[addr] -> reg;`；
- 每个 memory 在同一个 sequential owner 下最多一个 write operation 和一个 read
  operation；
- collision policy 必须先显式选择，例如 same-address read/write 是 read-first、
  write-first、undefined，还是 checker diagnostic；
- SV lowering 必须只针对该 narrow policy 生成 deterministic golden；
- diagnostics 必须区分 unsupported port count、duplicate read/write、bad address、
  bad data 和 bad read target。

该 gate 不支持：

- expression-level `memory.read(addr)`；
- statement-level `read` method call；
- two write ports 或 two read ports；
- arbitrary `ports=N`；
- FIFO full/empty correctness；
- vendor-specific RAM inference attributes。

two-port memory gate 完成后，fixed-depth `examples/sync_fifo.rvl` 已在 v0.4
毕业；这仍不自动毕业完整任意深度 FIFO，因为它还依赖 read-side method surface、
FIFO-specific structural checker 和 full FIFO graduation review。

## Non-Goals For The First Slice

- 不实现 arbitrary-depth FIFO 的参数推导或 SV `parameter` override lowering。
- 不支持 param 前向引用、symbolic memory depth ranges 或完整 constant
  propagation；当前仅有 memory-depth numeric evaluation、module-local
  `localparam` emission 和 parsed RHS expression param reference slices。
- 不支持 `ports > 2` 或独立端口命名/仲裁。
- 不支持 expression-level memory read 或 method-call read surface。
- 不实现 full/empty correctness checks。
- 不生成 FIFO-specific SystemVerilog。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

完整任意深度 FIFO 只有在以下条件全部满足时才能从 future target 升为
current gate：

- `param DEPTH` declaration 和 `depth=DEPTH` policy 已实现并测试；
- memory surface、ports、read/write latency 和 data width policy 已实现并测试；
- ready/valid `in.ready` / `out.valid` / `.fire` usage 全部通过 checker；
- FIFO full/empty/count/pointer 结构性检查和 invalid fixtures 已实现；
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
