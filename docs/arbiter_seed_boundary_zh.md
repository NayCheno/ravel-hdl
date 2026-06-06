# Arbiter Seed 切片边界文档

更新时间：2026-06-04。
关联示例：`examples/fsm_arbiter.rvl`、`examples/fsm_arbiter_match_seed.rvl`、`examples/fsm_priority_arbiter_2.rvl`、
`examples/fsm_priority_arbiter_4.rvl`、`examples/fsm_priority_arbiter_8.rvl`、`examples/fsm_round_robin_arbiter_2.rvl`。

## 当前支持范围

当前 RavelHDL 支持四类 2-request arbiter seeds，以及 4-request / 8-request
fixed-size priority arbiter benchmark variants。所有 gate 均限制为 explicit enum
state + explicit match/when/default 编程模型：

| 示例 | 类型 | 状态 | 互斥断言 |
|---|---|---|---|
| `fsm_arbiter.rvl` | canonical priority arbiter（C3 gate） | `limited_current_gate` | `assert never g0 == 1 && g1 == 1` |
| `fsm_arbiter_match_seed.rvl` | match seed（基础 FSM 骨架） | `limited_current_gate` | per-state assign |
| `fsm_priority_arbiter_2.rvl` | priority arbiter（req0 > req1） | `limited_current_gate` | per-state assign |
| `fsm_priority_arbiter_4.rvl` | fixed 4-request priority arbiter | `limited_current_gate` | pairwise `assert never` |
| `fsm_priority_arbiter_8.rvl` | fixed 8-request priority arbiter | `limited_current_gate` | pairwise `assert never` |
| `fsm_round_robin_arbiter_2.rvl` | round-robin arbiter（旋转优先级） | `limited_current_gate` | `assert never g0 == 1 && g1 == 1` |

所有 seeds / variants 的共同约束：
- fixed request count only（当前 priority benchmark variants 覆盖 N=2、4、8；round-robin 仍只覆盖 N=2）
- Explicit enum state（Idle, Grant0, Grant1, ...）
- Explicit `match state { Arm => { ... } }` 编程模型
- 不使用紧凑链式 ternary（compact chained ternary）
- 不使用 multi-request 可扩展语法（no parameterized request vector）
- 不提供 full liveness/fairness proof
- 不提供 formal mutual exclusion proof
- 提供 fixed N=2 bounded state-space smoke（`make arbiter-formal-smoke`），
  但不等价于 Yosys/SymbiYosys proof flow

## 边界声明

以下能力不在当前 gate 内，不应被解读为 supported：

- ❌ **Full arbiter-scale FSM**：当前只代表 fixed-size explicit benchmark gates；
  arbitrary / parameterized N-request 通用仲裁器当前不支持。
- ❌ **Parameterized request width**：不支持 `input req: logic [N-1:0]` 和 loop-based grant。
- ❌ **Compact chained ternary**：多级嵌套 ternary expression 不在 parser 支持范围内。
- ❌ **Multi-line boolean expression**：复杂 condition expression chain（如
  `(req0 & !req1) | (!req0 & req1 & last_grant)`）未完全支持。
- ❌ **Formal liveness/fairness proof**：`assert never g0 && g1` 只是 SVA smoke
  assertion，不证明 mutual exclusion 在所有可达状态成立；当前 N=2 round-robin
  fairness 仅有 `tests/sim/fsm_round_robin_arbiter_2_tb.sv` 的 bounded
  simulation coverage，priority handoff 仅有 `tests/sim/fsm_arbiter_tb.sv`
  的 bounded simulation coverage；`scripts/arbiter_bounded_formal.py` 仅对
  fixed 2-request Python transition model 做 bounded state-space smoke。

## 断言措辞策略

当前 arbiter seed 中的 `assert` 仅作为文档化 SVA smoke test 使用：

- `assert never g0 == 1 && g1 == 1;` 生成 `assert property (@(posedge clk) !(g0 && g1));`
- 这被明确标记为 smoke assertion，不传递 formal proof 语义
- 不承诺 cover check 或 liveness；bounded fairness simulation coverage 是独立的
  `make sim-smoke` evidence，不是 formal proof
- `make arbiter-formal-smoke` 是 fixed seed transition model 的 bounded
  state-space evidence，不是外部 formal engine proof

## 下一步可选小切片

在继续扩展 arbiter 前，建议按以下顺序探索小切片：

### Slice 1：2-request arbiter with stable grants
- 目标：grant 在 request 撤销前保持有效，而非当前脉冲式 grant
- 实现：添加 stable_grant 寄存器、hold 状态
- Gate：`examples/fsm_stable_grant_arbiter_2.rvl`

### Slice 2：round-robin 4/8 variants
- 目标：验证 rotating priority 在 N=4 / N=8 下的显式 FSM 写法和 evidence 成本
- 实现：添加固定状态/last pointer，不引入 parameterized request vector
- Gate：`examples/fsm_round_robin_arbiter_4.rvl` / `examples/fsm_round_robin_arbiter_8.rvl`

### Slice 3：Fixed grant encoding helper
- 目标：提取 grant assignment 到 named helper，减少重复代码
- 实现：定义 grant encoding function-like syntax
- Gate：需要设计新语法元素（RVL function/helper）

### Slice 4：Mutual exclusion assertion for all seeds
- 目标：确保所有 arbiter seeds 都有 `assert never` smoke assertion
- 实现：在 `fsm_arbiter_match_seed.rvl` 和 `fsm_priority_arbiter_2.rvl` 中添加 SVA
- Gate：更新 goldens（SV / AST JSON / trace）

## Full Arbiter Graduation 条件

Generic / full arbiter 只有在以下全部条件满足后才能从 future target
升为 `limited_current_gate`：

- parser 支持 parameterized request width
- checker 支持 N-bit request vector 和 priority encoding diagnostics
- SV emitter 生成 parameterized priority logic
- 所有 goldens 完整（check / emit-sv / ast-json / format / trace / sv-trace）
- `examples/status.json`、`docs/project_status_zh.md` 同步
- no-model benchmark 包含 full arbiter check pass

## 非目标

- 不把 C3 `examples/fsm_arbiter.rvl` 夸大为 generic arbiter
- 不做 N-request generic arbiter
- 不做 full liveness/fairness proof
- 不做 compact multi-line expression parser
- 不把 formal/assertion 作为 validation gate

## 验收

```bash
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_4.rvl
cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_8.rvl
cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_8.rvl
make sim-smoke
make arbiter-formal-smoke
make validate
git diff --check
```

当前 priority arbiter benchmark variants 覆盖 fixed N=2/4/8；generic /
parameterized N-request arbiter 仍是 future target。当前 round-robin fairness
仅覆盖 N=2 的 bounded simulation 和 bounded state-space smoke，不代表 generic
liveness proof。
