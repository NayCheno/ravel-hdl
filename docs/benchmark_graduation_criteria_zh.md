# Advanced Benchmark Graduation Criteria

更新时间：2026-06-03。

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
- docs/status 明确从 design target 升级到 limited/current support；
- benchmark JSONL schema 如有新 status/field，必须同步文档和 Python tests；
- advanced example 不再依赖未实现的其他 primitive。

## 当前 Seed Task 状态

| Task | Current status | Graduation blocker |
| --- | --- | --- |
| `counter_001` | current compiler gate | 已覆盖 parser/checker/SV/CLI validation |
| `satadd_001` | check-pass partial typed-expression example | ternary lowering、SV golden、explicit synthesizable gate decision |
| `arbiter_001` | design target, parse diagnostic | enum/FSM state modeling、expression parser、assertion policy |
| `pipe_001` | design target, parse diagnostic | ready/valid slice、field access、pipeline semantics |
| `fifo_001` | design target, parse diagnostic | ready/valid slice、sync memory slice、FIFO semantics |
| `memacc_001` | design target, parse diagnostic | sync memory slice、method/core memory syntax、expression checking |

## Suggested Upgrade Order

1. `satadd_001` after expression AST / width policy implementation.
2. A small ready/valid passthrough fixture before `pipe_001`.
3. A small single-port memory fixture before `memacc_001`.
4. FIFO only after ready/valid and memory slices both have gates.
5. FSM/arbiter after enum/state modeling and assertion policy are explicit.

This order prevents a large advanced example from forcing several independent
language features into one change.

## Required Validation By Task Class

Counter-class tasks:

- `make validate`;
- CLI check / ast-json / emit-sv path covered.

Raw-expression arithmetic tasks:

- expression parser/checker tests;
- direct helper lowering tests for `zext` / `sext` / `trunc`;
- binary arithmetic exact-match checker tests for `+` / `-`;
- binary arithmetic helper lowering tests proving helper calls inside `+` / `-`
  expressions are not raw passthrough;
- comparison operand checker tests for inferable operands;
- comparison unsigned contextual integer literal tests;
- comparison lowering tests;
- ternary expression checker tests;
- ternary lowering tests before the full `saturating_add` example can become
  an SV gate.

FSM tasks:

- enum/state declaration tests;
- next-state checker diagnostics;
- assertion status decision if examples include `assert`;
- SV golden for state encoding or explicit non-support decision.

Ready/valid tasks:

- field ownership checker diagnostics;
- flattened SV port golden;
- no FIFO/pipeline semantics unless explicitly tested.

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
