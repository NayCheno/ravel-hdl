# Arbiter-Scale FSM Slice Plan

更新时间：2026-06-04。

本文冻结 arbiter-scale FSM 的后续拆分方式。当前 compiler 已支持
`examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl` 和
`examples/fsm_memory_guarded.rvl` 这种 minimal enum-state `match` / FSM gates；
`examples/fsm_arbiter.rvl` 已改写为 canonical enum/match 形式并作为 C3
2-request limited current gate 毕业。Compact chained ternary 和 generic
N-request arbiter 仍是 future targets。

## Current Blocking Points

旧版 `examples/fsm_arbiter.rvl` 曾首先在 multi-line chained ternary transition
处失败：

```ravel
state := state == Idle  ? (req0 ? Grant0 : (req1 ? Grant1 : Idle)) :
         state == Grant0 ? (req0 ? Grant0 : Idle) :
         state == Grant1 ? (req1 ? Grant1 : Idle) :
         Idle;
```

该 target 已通过 explicit enum/match 改写毕业为 2-request limited gate。完整
generic arbiter 仍至少依赖：

- explicit `enum ArbState { Idle, Grant0, Grant1 }` declaration；
- enum-valued comparison typing，例如 `state == Idle`（`==` / `!=` 小切片已完成，
  但尚不能支撑整段 chained transition）；
- enum-valued ternary branch typing（enum target 下的单行 ternary 小切片已完成）；
- multi-line expression parsing / formatting policy；
- compact transition expression lowering；
- `assert never grant0 && grant1;` 的 assertion policy。

## Surface Decision

arbiter-scale FSM 的第一条实现路径应优先使用显式 sequential `match`，而不是先支持
compact enum-valued chained ternary：

- minimal FSM 已经有 `match state { ... }` parser/checker/emitter/formatter gates；
- explicit `match` 能复用现有 branch ownership、exhaustiveness 和 case-label
  diagnostics；
- chained ternary 同时要求 expression parser、enum type inference、multi-line
  parsing 和 emitter lowering，适合作为后续 expression feature；
- `assert never` 继续作为 parser/comment skeleton，不是 formal assertion lowering。

当前 `examples/fsm_arbiter.rvl` 已采用这一 explicit `match` 路径毕业；后续
compact ternary arbiter syntax 仍应进入 expression roadmap。

## First Implementation Slice

第一实现切片已采用 arbiter-style explicit-match source：

- 使用 small arbiter match example，显式声明 enum；
- 使用 `match state { Idle => { ... } ... }` 而不是 chained ternary；
- 只使用当前已支持的 ordinary assignment、direct enum assignment 和 `drive`；
- 添加 check / ast-json / format / emit-sv goldens；
- 更新 `examples/status.json` 时只把 canonical 2-request arbiter gate 标为
  limited current gate；generic N-request arbiter 继续 future。

该切片完成后，才考虑是否让 compact ternary arbiter syntax 进入 expression roadmap。

## Enum-Valued Ternary Boundary

当前已有两个很小的 enum expression slice：

- 当 assignment target 是 enum register 时，checker 接受同一 enum type 的
  单行 ternary branches，emitter 会把 target enum variants lower 为 enum
  localparam labels；
- enum-typed signal 可以用 `==` / `!=` 比较同 enum variant 或 same-typed enum
  signal，checker 产出 one-bit result，emitter 会把 variant lower 为 enum
  localparam label。

这些能力仍不支持旧 compact chained / multi-line transition 形式。

后续若继续扩展 enum-valued ternary，必须单独提交：

- parser 支持对应 source shape，包括是否允许 multi-line expression；
- checker 只接受同一 enum type 的 true/false branch；
- `state == Variant` 之外的 comparison 形态和 direct variant literals 有明确
  type rules；
- emitter 对新增 enum expression shape 有 golden；
- diagnostics 覆盖 branch mismatch、unknown variant、unsupported multi-line syntax；
- 旧 compact ternary arbiter source 只有在全部 expression gates 完成后才能毕业。

## Compact Arbiter Expression Boundary

现有 compact arbiter source 同时触发多个未完成问题，不能作为单一 first gate：

- 缺少 explicit `enum ArbState { ... }` declaration 或等价 state type policy；
- transition expression 是 multi-line chained ternary，当前 parser 仍按更窄的
  assignment RHS surface 工作；
- `state == Variant` comparison、nested enum-valued ternary 和 final fallback
  expression 必须组合成同一 enum result type；
- formatter 需要决定是否保留 multi-line expression、canonicalize 为单行，还是
  要求 explicit `match`；
- emitter 必须给整段 transition expression 生成 exact golden，而不是依赖 raw RHS；
- `assert never` 仍只是 assertion skeleton/comment policy，不是 formal proof。

后续 compact expression work 必须至少拆成两个独立 issue：

1. expression parser/formatter slice：定义 multi-line RHS continuation、precedence
   和 canonical formatting；
2. enum expression checker/emitter slice：组合 enum comparison、nested ternary 和
   state assignment compatibility，并补 diagnostics/goldens。

在这些完成前，arbiter-style current gate 应优先使用 explicit `match` small
fixture。该 fixture 可以验证 arbiter control intent，但不能把现有 compact
arbiter example 或 assertion semantics 一并毕业。

## Assertion Boundary

`assert never grant0 && grant1;` 当前不能作为 formal guarantee：

- parser 可以保留 assertion text；
- emitter 当前不应把它宣传为 SVA/formal lowering；
- 如果后续支持 assertion lowering，必须单独设计 property language、diagnostics、
  emitter golden 和 optional simulation/formal gate；
- arbiter FSM graduation 不应依赖未实现的 assertion semantics。

## Non-Goals For The First Slice

- 不支持 compact chained ternary FSM transition。
- 不支持 multi-line expression parser。
- 不支持 arbitrary enum-valued expression inference；当前只覆盖 enum target 下的
  single-line ternary assignment。
- 不实现 formal assertion lowering。
- 不引入 full FSM transition dataflow analysis。
- 不引入 Verilator/Yosys/CIRCT/MLIR gate。

## Graduation Rule

`examples/fsm_arbiter.rvl` 只有在以下条件全部满足时才能从
`advanced_design_target` 升为 current gate：

- enum declaration 或 equivalent state type policy 已显式存在；
- multi-line chained ternary expression parsing 已实现；
- enum comparison、enum-valued ternary 和 state assignment compatibility 有 checker tests；
- SystemVerilog emitter 有 exact golden；
- `assert never` 要么有明确 lowering，要么文档和 tests 明确其仍只是 comment/skeleton；
- `check`、`ast-json`、`format` 和 `emit-sv` goldens 全部存在；
- status docs、benchmark graduation criteria 和 validation docs 同步。

## Validation For This Design Freeze

```bash
git diff --check
uv run python -m unittest tests.python.test_file_list
```
