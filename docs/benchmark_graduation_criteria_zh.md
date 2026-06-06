# Advanced Benchmark Graduation Criteria

更新时间：2026-06-04。

本文定义 seed benchmark 从 design target 升级为 current compiler gate 的条件。
它不改变 `scripts/run_benchmarks.py` 的 JSONL schema，也不让 advanced examples
自动成为已支持语言能力。

## 原则

- 示例文件存在不等于语言支持。
- `run_benchmarks.py --mode check` 输出 `check_pass` 不等于 synthesizable gate。
- 一个 task 只能在 parser、checker、emitter、tests、docs 都覆盖后升级。
- 每次升级必须是一个独立 issue / commit，并更新 `docs/project_status_zh.md`。
- Verilator/Yosys/CIRCT 可以作为后续增强 gate，但不能 retroactively 改写当前支持声明。

## 通用升级 Checklist

任一 advanced benchmark task 升级为 gate 前必须满足：

- grammar / canonical profile 记录该 syntax 的当前支持范围；
- parser / AST tests 覆盖 happy path 和至少一个 invalid path；
- checker diagnostics 覆盖主要 misuse，并分配稳定 diagnostic code；
- CLI JSON diagnostics test 或 golden fixture 覆盖 invalid behavior；
- emitter 有 SystemVerilog golden 或明确说明该 task 不经过 SV emitter；
- formatter 决策明确：支持 canonical rendering，或在同一切片中明确不支持；
- `docs/project_status_zh.md` 明确从 design target 升级到 limited/current support；
- benchmark JSONL schema 如有新 status/field，必须同步文档和 Python tests；
- advanced example 不再依赖未实现的其他 primitive。

## 当前 Seed Task 状态

| Task | Current status | Graduation blocker |
| --- | --- | --- |
| `counter_001` | current compiler gate | 已覆盖 parser/checker/SV/CLI validation |
| `satadd_001` | current limited expression/SV gate | 已覆盖 parser/checker/SV/CLI validation；不代表完整表达式系统 |
| `arbiter_001` | design target, parse diagnostic | enum/FSM state modeling、expression parser、assertion policy |
| `pipe_001` | design target, parse diagnostic | pipeline/stage semantics、registered/backpressure behavior |
| `fifo_001` | design target, parse diagnostic | FIFO semantics、ready/valid+memory integration |
| `memacc_001` | design target, checker diagnostic | memory accumulator semantics、method/core integration、control semantics |

## Suggested Upgrade Order

1. `examples/ready_valid_pass.rvl`、`examples/ready_valid_fire.rvl`、
   `examples/ready_valid_when.rvl`、`examples/ready_valid_register_slice.rvl`
   和 `examples/ready_valid_two_slot_buffer.rvl`
   已作为 small ready/valid / seq-guard / registered-buffer gates；
   `pipe_001` 仍需 pipeline semantics。
2. `examples/seq_when_else.rvl`、`examples/seq_when_else_memory.rvl`、`examples/seq_else_if.rvl`、`examples/nested_seq_when.rvl`、
   `examples/deep_nested_seq_when.rvl`、`examples/nested_sync_memory.rvl`、
   `examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl` 和
   `examples/fsm_memory_guarded.rvl` 已作为 small
   control-flow / minimal FSM gates；arbiter-scale FSM 仍需单独 graduation
   criteria。
3. `examples/single_port_mem.rvl`、`examples/guarded_sync_memory.rvl`、
   `examples/seq_when_else_memory.rvl`、`examples/fsm_memory.rvl` 和
   `examples/fsm_memory_guarded.rvl` 已作为 small single-port memory gates；`memacc_001`
   仍需 memory accumulator semantics。
4. Memory-backed/full FIFO only after ready/valid buffer and memory slices both
   have gates.
5. Arbiter-scale FSM after full enum/state modeling and assertion policy are explicit.

This order prevents a large advanced example from forcing several independent
language features into one change.

## Required Validation By Task Class

Counter-class tasks:

- `make validate`;
- CLI check / ast-json / emit-sv path covered.

Raw-expression arithmetic tasks:

- expression parser/checker tests;
- direct helper lowering tests for `zext` / `sext` / `trunc`;
- binary arithmetic exact-match checker tests for `+` / `-` / `*` / `/` / `%`;
- binary arithmetic helper lowering tests proving helper calls inside `+` / `-`
  expressions are not raw passthrough;
- extended operator lowering tests for `*` / `/` / `%`, shift, and bitwise
  expressions;
- shift and bitwise checker tests for `<<` / `>>` and `&` / `|` / `^` / `~`;
- comparison operand checker tests for inferable operands;
- comparison contextual integer literal tests;
- comparison lowering tests;
- ternary expression checker tests;
- ternary lowering tests;
- full-example SV golden before a task becomes an SV gate.

FSM tasks:

- enum/state declaration tests;
- next-state checker diagnostics;
- assertion status decision if examples include `assert`;
- SV golden for state encoding or explicit non-support decision.

Ready/valid tasks:

- field ownership checker diagnostics;
- flattened SV port golden;
- no memory-backed/full FIFO or pipeline semantics unless explicitly tested.

Memory tasks:

- memory declaration and read/write parser tests;
- address/data/latency/port diagnostics;
- RAM SV golden or simulation gate;
- clear collision policy.

FIFO / combined protocol-memory tasks:

- ready/valid and memory primitives already supported independently;
- backpressure and occupancy checks tested;
- at least one end-to-end golden or simulation fixture.

## JSONL Compatibility

Benchmark JSONL rows are evidence about a run, not a support declaration.
New statuses or fields may be added only when a runner produces them and Python
tests cover them. Documentation must keep this distinction visible:

- `check_pass`: local compiler accepted the current source under current checker rules;
- `sim_pass`: planned future simulation runner accepted generated SV;
- `synth_pass`: planned future synthesis runner accepted generated SV;
- `supported_gate`: not a JSONL status; this belongs in docs/tests/release notes.

Do not infer `supported_gate` from a single JSONL row.
