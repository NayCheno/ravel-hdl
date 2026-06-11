# RavelHDL Assertion 支持矩阵

生成日期：2026-06-04
关联文档：`docs/project_status_zh.md`、`docs/expression_support_matrix_zh.md`、`docs/ready_valid_slice_plan_zh.md`

本文档记录 RavelHDL `assert` 能力的当前状态、用途限制以及与 SVA / formal verification 的关系。

## 状态标记

| 标记 | 含义 |
| --- | --- |
| `immediate_assert` | Emitter 生成 `assert (expr);` —— 无时钟的立即断言。 |
| `clocked_sva_property` | Emitter 生成 `assert property (@(posedge clk) disable iff (rst) (expr));`。 |
| `checker_error` | Checker 拒绝该 assertion property，不允许 current gate 静默降级。 |
| `unsupported` | Parser / Emitter 显式拒绝或有已知限制。 |

## Assertion 类型矩阵

| 断言形式 | 支持状态 | 输出形式 | 说明 |
| --- | --- | --- | --- |
| `assert (expr)` —— property 可 parse 为 Expr | `clocked_sva_property` (module 有 clock 上下文), `immediate_assert` (module 无 clock) | `assert property (@(posedge clk) disable iff (rst) (expr));` 或 `assert (expr);` | 推荐形式。property 必须是单个 parseable Expr（布尔表达式、比较、三元等，见 `expression_support_matrix_zh.md`）。 |
| `assert always expr` | `clocked_sva_property` (module 有 clock 上下文), `immediate_assert` (module 无 clock) | `assert property (... (expr));` 或 `assert (expr);` | `always expr` 被 parser 规范化为 simple boolean property；不支持任意 SVA temporal expression。 |
| `assert never expr` | `clocked_sva_property` (module 有 clock 上下文), `immediate_assert` (module 无 clock) | `assert property (... (!(expr)));` 或 `assert (!(expr));` | `never expr` 被 parser 规范化为 negated boolean property；仍只是 runtime/SVA smoke，不是 formal proof。 |
| `assert s_eventually expr` / `assert eventually expr` | `checker_error` | — | Parser 不识别为当前 property Expr，checker 报告 `RVL0632`。 |
| 含 `##N` 时序操作符 | `unsupported` | — | G4 语法不包含 cycle delay。 |
| 含 `|->` / `|=>` property | `unsupported` | — | G4 语法不包含 implication operator。 |
| `assume property (…)` | `unsupported` | — | 未来设计目标。 |
| `cover property (…)` | `unsupported` | — | 未来设计目标。 |

### 已锁定的 SV golden 示例

| RavelHDL 源 | 生成 SV |
| --- | --- |
| `assert (out.valid == full) && (in.ready == (full ? out.ready : 1));` | `assert property (@(posedge clk) disable iff (rst) (((out_valid == full) && (in_ready == (full ? out_ready : 1)))));` |
| `assert out.data == data_q;` | `assert property (@(posedge clk) disable iff (rst) ((out_data == data_q)));` |
| `assert never tmp == 8'hff;` | `assert property (@(posedge clk) disable iff (rst) ((!(tmp == 8'hff))));` |
| `assert never g0 == 1 && g1 == 1;` | `assert property (@(posedge clk) disable iff (rst) ((!((g0 == 1) && (g1 == 1)))));` |

## Clocked SVA Property —— Limited（Simple Boolean Property Only）

Clocked SVA 的支持范围 **仅限于单个布尔表达式**，构成 simple boolean property：

```
assert (out.valid == full) && (in.ready == (full ? out.ready : 1));
```

- ✅ parseable boolean expression 使用 `Expr` AST → SVA property
- ✅ Emitter 自动在 property 外包裹 `@(posedge clk) disable iff (rst)`
- ✅ clock 通过检查 module 内最近的 `seq on rising(clk)` 推断
- ✅ reset 通过检查 module 内最近的 `seq … reset rst` 推断

### 不支持的高级 SVA 语法

以下 SVA / SystemVerilog Assertion 语法已明确 **不支持**，future gates 也未计划：

- **Cycle delay** `##N` / `##[N:M]` —— 序列跨周期不是 RavelHDL v0.3 语义目标
- **Implication** `|->` / `|=>` —— property 级组合/触发不是当前目标
- **Sequence concatenation** `seq_a ##N seq_b` —— 多 cycle sequences 不是当前目标
- **Repetition** `[*N]` / `[->N]` —— goto / non-consecutive repetition 不在 surface 中
- **`$past` / `$stable` / `$rose` / `$fell`** —— system functions 未在 parser 中注册
- **`s_eventually` / `s_until` / nested temporal operators** —— temporal operators 不在 G4 语法中；只支持 `assert always expr` 这个 simple boolean wrapper
- **`intersect` / `within` / `throughout`** —— sequence operators 不在支持范围内

这些语法被 Verilator / Icarus 接受，但 RavelHDL parser 不解析且 current-gate checker 会拒绝。如果未来需要 advanced sequential assertion，需要先扩展 property AST/checker，而不是依赖静默注释回退。

## Unsupported Property（No Silent Fallback）

当 `assert` 的 property 字符串不可 parse 为 `Expr` 时，Checker 使用 `RVL0632` 拒绝：

```text
error[RVL0632]: unsupported raw assertion property expression
```

**行为规则：**
- Parser 支持 `assert expr;`、`assert always expr;` 和 `assert never expr;`
- Checker 会验证可解析 property 中引用的 symbol
- 不可解析 property 不进入 SV emission

**可预期的 checker error 场景：**
- property 包含 parser 不识别的符号（如 `##`、`|->`、`$past`）会触发 `RVL0632`，不会注释回退
- property 拼写错误但 parser 拒绝（如 `eventually`）会触发 `RVL0632`，不会注释回退

## Unc/SVA 仿真器接受差异：Icarus vs Verilator

| 特性 | Verilator | Icarus (iverilog) | 说明 |
| --- | --- | --- | --- |
| `assert (expr);` | ✅ | ✅ | Immediate assertion，两工具均支持。 |
| `assert property (@(posedge clk) …);` | ✅ | ⚠️ 2015+ 或 v11+ 才支持 | 旧版 Icarus 可能报 `syntax error`；Verilator 默认接受但需要 `--assert` flag 开启 runtime checking。 |
| `assert property (disable iff (rst) …);` | ✅ | ⚠️ 取决于版本 | `disable iff` 在 Icarus 的 SVA 支持有限；Verilator >= 4.0 支持。 |
| 非 cyclic 的 clocked property | ✅ 仿真 | ✅ 仿真 | 仅 boolean expression 作为 property 时两工具均可接受。 |
**对 RavelHDL 的影响：**
- RavelHDL 当前输出少量 `assert property`（仅 simple boolean property）。Verilator 接受。Icarus 在足够新版本（v11+）上接受，旧版本可能需要手动删除或替换为 `assert (expr);`。
- Default Emitter 选择 clocked SVA 形式（当 module 有 clock 上下文时）。Verilator tb 使用 `--assert` 检查。Icarus tb 可能需要去 clock 或升级。

## assert never 是 Runtime/SVA Smoke，不是 Formal Proof

RavelHDL 中的 `assert never expr` 会 lower 为 `assert property (... (!(expr)))` 或无 clock 的 `assert (!(expr));`。因此：

- `assert never grant0 && grant1;` 在仿真/SVA smoke 中检查两个 signal 不同时为 1
- 该 assertion 不是 bounded proof 或 induction proof
- 未来 formal tool 可以识别 SV golden `assert property (…)` 并做 formal proof。RavelHDL 当前提供 `make formal-yosys-smoke` readiness / skip summary，并可显式运行 `make formal-yosys-sat-smoke` 的 depth-limited bounded SAT；仍不承诺 completed formal verification

**Terminology 说明：** 内部文档和 issue 中将 `assert never` 称为 "smoke assertion" 或 "smoke check"，即：
- 对 human reviewer 的意图文档（「这块不应该 deadlock」或「这两个信号永远不会同时为 1」）
- 在 formal 语境下，property 形式是可证明的，RavelHDL 当前只提供 SVA lowering，不提供 proof flow
- 「Smoke」指项目质量的轻量警示，不是 formal correctness guarantee

## ready_valid_register_slice Protocol Invariants 是 Smoke，不是 Proof

`examples/ready_valid_register_slice.rvl` 中的 protocol invariants：

```
assert (out.valid == full) && (in.ready == (full ? out.ready : 1));
assert out.data == data_q;
```

在 SV golden 中作为 clocked SVA `assert property` 输出：

```systemverilog
assert property (@(posedge clk) disable iff (rst) (((out_valid == full) && (in_ready == (full ? out_ready : 1)))));
assert property (@(posedge clk) disable iff (rst) ((out_data == data_q)));
```

**重要限制：**
- 这些是 **runtime simulation check**，不是 **formal proof**
- Verilator + `--assert` 会在仿真中检查；formal tool 也可以消费该 property 做证明，但 RavelHDL 不提供 formal flow 配置或 proof integration
- Property 仅覆盖单个 cycle 的组合关系（`==`、三元），不覆盖跨 cycle 行为、liveness 或 starvation
- 示例中标注为「Protocol invariants (emitted as clocked SVA assert property)」，但 RavelHDL 不提供 formal completeness guarantee

## Future assume / cover（Design Targets）

以下不在 v0.3 路线图中，但已登记为设计目标：

| 特性 | 预期位置 | 当前状态 |
| --- | --- | --- |
| `assume property (…)` | `assert` 类似的 syntax，sink 不同 | `unsupported` —— Emitter 不生成 `assume` |
| `cover property (…)` | `assert` 类似的 syntax，sink 不同 | `unsupported` —— Emitter 不生成 `cover` |
| Formal proof tool integration | Emitted SV 作为 formal tool（SymbiYosys、JasperGold 等）的输入 | `readiness_or_bounded_sat_only` —— `make formal-yosys-smoke` 记录工具可用性和 skip/read 状态；`make formal-yosys-sat-smoke` 可显式运行 Yosys depth-limited SAT；无 completed SBY/induction proof configuration |

## Future Formal Proof（Design Target）

Formal proof 在 RavelHDL 路线图中是上层集成问题：

- Verilator `--assert` 提供仿真检查，不是 formal proof
- Formal tools（SymbiYosys、JasperGold、VC Formal）可以消费 RavelHDL 的 `assert property` 输出做 Bounded Model Checking (BMC) 或 Induction/Prove
- 当前 artifact 中有 `formal_yosys_summary.json` 的 readiness evidence：脚本可为
  Yosys read 生成 `.formal.sv` view 并降低当前 simple clocked assertion subset；
  没有 successful SBY proof rows 时仍不能写成 completed SymbiYosys proof result
- 显式 `--run-yosys-sat` rows 若通过，只能写成 depth-limited bounded SAT
  assertion evidence；不能写成 unbounded proof、equivalence proof 或完整 formal
  verification
- RavelHDL 当前 **不** 提供：
  - Formal constraints / assumptions configuration
  - Clock/reset binding 的 formal-friendly 声明
  - Cover property / unreachability checking
  - Formal proof 的 CLI integration
  - Proof completion criteria

## 验证

```bash
# 验证 assertion emitter contract
cargo test -p ravel-emit-sv

# 验证 assert-never lowering golden
cargo test -p ravel-emit-sv -- emits_limited_wire_comb_assert_contract
# 或等效 CLI golden test
cargo test -p ravel-cli

# 验证 clocked SVA property golden（ready_valid_register_slice）
cargo test -p ravel-emit-sv -- test_ready_valid_register_slice
