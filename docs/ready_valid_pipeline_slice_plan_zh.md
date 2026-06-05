# Ready/Valid Pipeline Slice Plan

更新时间：2026-06-04。

本文冻结 `examples/ready_valid_pipeline.rvl` 的拆分方式。v0.4 已将该 example
作为单级显式 register ready/valid pipeline limited gate 毕业；`pipeline` /
`stage` / `valid(stage)` surface 仍是 advanced design target，不是 current
compiler support。

## Current Status

当前 compiler 已支持：

- `stream name: input|output ready_valid<T>;`
- `drive stream.ready = ...;`
- `drive stream.valid = ...;`
- `drive stream.data = ...;`
- RHS `stream.fire` lowering 为 `stream_valid && stream_ready`；
- `seq` 中的 ordinary assignment、nested `when` 和 minimal sync memory gates。

当前不支持：

- `pipeline latency ... initiation ... { ... }`
- `stage name when cond { ... }`
- stage-local temporary lifetime / register insertion；
- `valid(stage)`；
- automatic ready propagation / registered backpressure；
- pipeline scheduling、liveness 或 QoR hints。

## First Implementation Slice

第一实现切片应是 dedicated unsupported diagnostic，而不是 pipeline AST 或调度语义：

- parser 在 module scope 识别以 `pipeline ` 开头的 block header；
- 返回稳定 diagnostics code `RVL0005`，message/hint 明确 pipeline scheduling 尚未实现；
- CLI JSON golden 锁定 `examples/ready_valid_pipeline.rvl` 的失败 payload；
- diagnostics coverage matrix 和 LLM generation contract 同步该 code；
- 不修改 AST、checker、formatter、emitter 或 examples status。

这个切片的价值是让 repair harness 能区分“普通 bad line”和“已知 future
pipeline surface”，同时不把 pipeline 语法升为 supported。

## Later Vertical Slice Checklist

真正实现 full pipeline primitive 前，必须用一个独立 PR 同时覆盖：

- grammar：只接受一个最小 block shape，例如 `pipeline { stage s0 { ... } }`；
- AST/parser：保留 stage order、optional guard 和 stage statements；
- checker：拒绝 stage-local temporaries 或定义清楚它们的 ownership / type rules；
- emitter：如果没有 scheduling model，必须明确 unsupported diagnostic，而不是生成误导性 SV；
- formatter：输出 canonical `pipeline` / `stage` block，或继续拒绝；
- CLI/goldens：`check --json`、`ast-json`、`format`、`emit-sv` 的 pass/fail 边界都有 golden；
- docs/project_status_zh.md：只有对应 tests 和 goldens 完整落地后，才能更新
  `examples/status.json` 和 `docs/project_status_zh.md`。

## Non-Goals For The First Slice

- 不实现 `valid(s2)`。
- 不创建 pipeline registers。
- 不推导 stage valid bits。
- 不实现 ready propagation。
- 不处理 initiation interval 或 latency。
- 不把 FIFO、memory coupling 或 QoR hints 纳入同一切片。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

`examples/ready_valid_pipeline.rvl` 已在 v0.4 以 limited scope 满足以下
graduation 条件。后续 full pipeline / stage syntax 必须重新满足同等条件：

- parser/checker/emitter/formatter 全部支持该 example 中实际使用的 syntax；
- `cargo run -p ravel-cli -- check examples/ready_valid_pipeline.rvl` 通过；
- `cargo run -p ravel-cli -- emit-sv examples/ready_valid_pipeline.rvl` 有 SV golden；
- `cargo run -p ravel-cli -- ast-json examples/ready_valid_pipeline.rvl` 有 AST JSON golden；
- `cargo run -p ravel-cli -- format examples/ready_valid_pipeline.rvl` 有 format golden；
- `make validate` 和 Docker validation 文档同步；
- project status 明确这是 limited pipeline gate，而不是 full scheduling support。

## Validation For This Design Freeze

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```
