# Ready/Valid Primitive 最小切片计划

更新时间：2026-06-04。

本文记录 Phase 6 ready/valid primitive 的第一垂直切片。当前已实现
`stream ... ready_valid<T>` 的 minimal passthrough gate；advanced ready/valid
pipeline/FIFO examples 仍应作为 unsupported diagnostics 测试，而不是 pass gate。

## 当前状态

- `examples/ready_valid_pass.rvl` 当前作为 minimal ready/valid passthrough
  compiler gate。
- `examples/ready_valid_pipeline.rvl` 当前在 `pipeline latency ...` 行返回
  parse-phase `RVL0002`；`examples/sync_fifo.rvl` 当前在 `param DEPTH ...` 行返回
  parse-phase `RVL0002`。
- AST 已有 `StreamPort`，但只覆盖 `ready_valid<T>` stream port declaration。
- checker 已注册 field-level symbols，并用 `RVL0701`-`RVL0706` 检查 unknown
  field、wrong direction/misplaced assignment、missing module-owned field drive、
  bare stream RHS、duplicate field drive 和 unsupported `.fire` helper。
- emitter 已把 declared stream fields flatten 为 `stream_field` SystemVerilog
  ports/signals，并 lower RHS/LHS field access。
- method-call AST foundation 仍只有 `RVL0605` unsupported diagnostic，属于后续
  memory slice 前置工作。

## 第一垂直切片决策

第一个 ready/valid 实现切片只覆盖 stream port declaration 和 field-level
drive/check/emission，目标是一个 combinational passthrough 或 register-free
adapter。它已由 `examples/ready_valid_pass.rvl`、SV/formatter golden 和 CLI tests
锁定。它不实现 FIFO、pipeline、`fire` helper 或 memory。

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
- `stream.fire` 当前是 unsupported helper，使用 `RVL0706`，不能静默当作
  unknown field 或合法 one-bit expression；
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
Field access 不得用 ad hoc string replace 隐藏实现；第一切片已在 parser
foundation 之上接入 field-level symbols、checker 和 lowering 测试。

## Non-Goals

- `when in.fire`；
- `fire` helper lowering；
- pipeline stage insertion；
- skid buffer / FIFO generation；
- memory coupling；
- multi-channel arbitration；
- QoR hints；
- simulation or synthesis gate；
- CIRCT/MLIR backend。

## Implemented Tests

当前第一切片已覆盖：

- parser unit test：`stream in: input ready_valid<u32>;`；
- AST JSON CLI test 和 golden：`streams` top-level field；
- checker diagnostics：missing module-owned field drive、drive wrong direction、
  unknown field、bare stream RHS、duplicate field drive、unsupported `.fire`
  helper；
- emitter golden：ready/valid passthrough flattened SV；
- CLI invalid test：advanced syntax outside the first slice still fails with
  diagnostics；
- docs/status update：只把该最小 slice 标为 supported，不宣传 FIFO/pipeline。

## Graduation Rule

`examples/ready_valid_pipeline.rvl` 或 `examples/sync_fifo.rvl` 只有在对应
pipeline/FIFO 语义、SV golden 或 simulation gate、docs/status 更新和 diagnostics
tests 都存在后，才能从 design target 升级为 current gate。
