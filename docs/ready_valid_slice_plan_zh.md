# Ready/Valid Primitive 最小切片计划

更新时间：2026-06-04。

本文记录 Phase 6 ready/valid primitive 的第一垂直切片和紧随其后的
RHS `.fire` helper / one-level sequential `when` guard / single-entry register
slice / two-slot explicit-register buffer 小切片。当前已实现
`stream ... ready_valid<T>` 的 minimal passthrough gate、`stream.fire` RHS
lowering、`seq` 内一层 `when expr { ... }` guard、canonical single-assignment
ready/valid register slice、two-slot explicit-register buffer，以及独立 control-flow
slice 中的一层 `when expr { ... } else { ... }` guard 和自然递归 nested
`when` ordinary assignment guard；advanced ready/valid
pipeline 和 memory-backed/full FIFO examples 仍应作为 unsupported diagnostics
测试，而不是 pass gate。

## 当前状态

- `examples/ready_valid_pass.rvl` 当前作为 minimal ready/valid passthrough
  compiler gate；`examples/ready_valid_fire.rvl` 当前作为 RHS `.fire` helper
  gate；`examples/ready_valid_when.rvl` 当前作为 one-level seq `when` guard gate；
  `examples/ready_valid_register_slice.rvl` 当前作为 single-entry registered
  buffer gate，`examples/ready_valid_two_slot_buffer.rvl` 当前作为 two-slot
  explicit-register buffer gate，均使用 canonical single-assignment next-state
  logic。
  `examples/seq_when_else.rvl`、`examples/seq_when_else_memory.rvl`、`examples/nested_seq_when.rvl`、
  `examples/deep_nested_seq_when.rvl` 和 `examples/nested_sync_memory.rvl` 是独立
  control-flow / memory gates，不升级 pipeline 或 memory-backed/full FIFO。
- `examples/ready_valid_pipeline.rvl` 已在 v0.4 毕业为 limited_current_gate（单级显式寄存器 pipeline，含 backpressure hold）。多级/可变深度 pipeline 仍是 advanced。
- `examples/sync_fifo.rvl` 已在 v0.4 毕业为 limited_current_gate（固定深度 depth=4，two-port sync_mem）。完整任意深度 FIFO 仍是 advanced。
- AST 已有 `StreamPort`，但只覆盖 `ready_valid<T>` stream port declaration。
- checker 已注册 field-level symbols，并用 `RVL0701`-`RVL0708` 检查 unknown
  field、wrong direction/misplaced assignment、missing module-owned field drive、
  bare stream RHS、duplicate field drive、`.fire` 非 RHS 用法，以及 direct-register
  output self-hold pattern。
- emitter 已把 declared stream fields flatten 为 `stream_field` SystemVerilog
  ports/signals，lower RHS/LHS field access，并把 RHS `stream.fire` lower 为
  `stream_valid && stream_ready`。
- RHS method-call AST foundation 仍只有 `RVL0605` unsupported diagnostic；
  statement-level `.write(addr, data)` 已 desugar 到 core memory write，其他
  statement-level memory method call 仍有 parser `RVL0010` unsupported diagnostic。
  expression-level read 属于后续 memory slice。
- `examples/ready_valid_register_slice.rvl` 不引入 same-register branch merge
  analysis；accept/consume priority 通过单一 ternary next-state assignment 表达。
- `examples/ready_valid_two_slot_buffer.rvl` 同样不引入 memory、array-like syntax
  或 same-register branch merge analysis；occupancy 和 payload state 均用显式
  registers 与单一 next-state assignment 表达。

## 第一垂直切片决策

第一个 ready/valid 实现切片只覆盖 stream port declaration 和 field-level
drive/check/emission，目标是一个 combinational passthrough 或 register-free
adapter。它已由 `examples/ready_valid_pass.rvl`、SV/formatter golden 和 CLI tests
锁定。后续 `.fire` RHS helper 和一层 seq `when` guard 已作为独立小切片补齐。
这些切片仍不实现 memory-backed/full FIFO、pipeline stage/scheduling 或 memory
coupling。

推荐最小 source shape：

```ravel
module ReadyValidPass {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
```

该切片必须是 grammar / AST / parser / checker / emitter / CLI tests / docs 的
完整垂直变更。不能只让 parser 接受语法而 checker/emitter 仍无定义。

## Flattening Contract

`ready_valid<T>` 在 SystemVerilog 中 flatten 为三根信号：

| Ravel field | Input stream direction | Output stream direction |
| --- | --- | --- |
| `.valid` | input from upstream | output to downstream |
| `.ready` | output to upstream | input from downstream |
| `.data` | input from upstream | output to downstream |

建议 SV 命名：

| Ravel field | SV signal |
| --- | --- |
| `in.valid` | `in_valid` |
| `in.ready` | `in_ready` |
| `in.data` | `in_data` |

Symbol table 应注册 field-level symbols，而不是把 bare stream name 当作普通
RHS identifier。`drive in.ready = ...;` 和 `drive out.valid = ...;` 应复用现有
drive ownership 检查：模块负责驱动 output-direction fields，不能 drive
input-direction fields。

## Checker Rules

第一切片已经实现：

- stream field 名称只能是 `valid`、`ready`、`data`；
- input stream 必须 drive `.ready`，不能 drive `.valid` 或 `.data`；
- output stream 必须 drive `.valid` 和 `.data`，不能 drive `.ready`；
- 每个 module-owned stream field 必须 at least once driven；重复 stream field
  drive 使用 `RVL0705`；
- RHS 中的 stream field reference 必须解析到已声明 field；
- RHS `stream.fire` 是合法 one-bit helper，等价于
  `stream.valid && stream.ready`；
- `.fire` 不是 field target；`drive stream.fire = ...;` 等非 RHS 用法使用
  `RVL0706`；
- 当 output stream 的 `.valid` 和 `.data` 都直接由寄存器 drive 时，checker
  会检查对应 seq next-state RHS 是否包含显式 self-hold 分支；缺失时使用
  `RVL0707`。这是 single-stage / register-slice pattern diagnostic，不是
  完整 temporal proof；
- `seq` 内可用一层 `when expr { ... }` 或 `when expr { ... } else { ... }`
  guard；条件必须是 `bool` 或 one-bit
  signal，错误使用 `RVL0310`，guard 体当前只包含普通 seq assignment 和 sync
  memory read/write；
- `ready_valid<T>` 的 payload type 必须能映射到 flat SV logic declaration；
- 不检查 liveness、deadlock、backpressure fairness 或 throughput。

Diagnostics 应使用新的 protocol range，例如 `RVL0701`-`RVL0799`，不要复用
当前 RHS raw-string `RVL0501` 表达协议错误。

## Emitter Rules

第一切片只需要输出 flattened SV ports 和 continuous assigns：

```systemverilog
input logic in_valid,
output logic in_ready,
input logic [31:0] in_data,
output logic out_valid,
input logic out_ready,
output logic [31:0] out_data
```

RHS/LHS field access lowering 使用同一映射：`stream.field` -> `stream_field`。
RHS `stream.fire` lower 为 `stream_valid && stream_ready`。
Field access 不得用 ad hoc string replace 隐藏实现；第一切片已在 parser
foundation 之上接入 field-level symbols、checker 和 lowering 测试。

## Non-Goals

- advanced `match` guards beyond the current minimal gates；
- pipeline stage insertion；
- memory-backed/full FIFO generation；
- memory coupling；
- protocol scheduling beyond a single guarded seq block；
- multi-channel arbitration；
- QoR hints；
- simulation or synthesis gate；
- CIRCT/MLIR backend。
- 完整多级 pipeline（单级已毕业，多级仍是 non-goal）；
- 任意深度 FIFO（固定 depth=4 已毕业，可变深度仍是 non-goal）。

## Implemented Tests

当前第一切片已覆盖：

- parser unit test：`stream in: input ready_valid<u32>;`；
- AST JSON CLI test 和 golden：`streams` top-level field；
- checker diagnostics：missing module-owned field drive、drive wrong direction、
  unknown field、bare stream RHS、duplicate field drive、`.fire` invalid target、
  bad seq `when` condition；
- CLI JSON diagnostics：`RVL0701`-`RVL0708` 均有 representative invalid
  fixture 和 golden payload；
- emitter golden：ready/valid passthrough flattened SV、`.fire` RHS lowering 和
  one-level seq `when` lowering；
- CLI invalid test：advanced syntax outside the first slice still fails with
  diagnostics；
- single-entry register-slice golden：canonical single-assignment full/data_q
  next-state logic、flattened ready/valid fields、format/AST/SV/check goldens；
- two-slot registered-buffer golden：显式 occupancy/payload registers、flattened
  ready/valid fields、format/AST/SV/check goldens；
- `docs/project_status_zh.md` update：只把该最小 slice 标为 supported，不宣传 FIFO/pipeline。

## v0.4 毕业状态

`examples/ready_valid_pipeline.rvl`（单级 pipeline）和 `examples/sync_fifo.rvl`（固定深度 memory-backed FIFO，depth=4）已在 v0.4 从 advanced_design_target 毕业为 limited_current_gate。

毕业不覆盖：多级 pipeline、任意深度 FIFO、pipeline stage scheduling、expression-level memory read、formal proof。

这些 advanced 能力仍是 v0.5+ 目标，对应 example 保持 advanced_design_target 直到对应语义完整实现。
