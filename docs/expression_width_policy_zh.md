# Expression AST / Width Policy 决策

更新时间：2026-06-06。

本文是 Phase 6 readiness 的设计边界记录，不实现新语法或新 checker
行为。当前编译器仍以 `docs/project_status_zh.md` 为能力清单。

## 当前状态

- `ravel-ast` 中 `Drive`、`CombAssign`、`SeqAssign` 的 `rhs` 都是 raw
  string；`Reg.reset` 也是 raw string。
- `parse_module` 仍只按 `=`, `:=`, `reset` 分割并 trim RHS，module AST JSON
  仍保存 raw string。
- `ravel_parser::parse_expr` 已有 seed internal API，可解析 counter 和
  saturating-add style RHS 的最小 `Expr` AST，并已有 field access 和
  method-call AST foundation。
- `parse_module` 已在 assignment AST nodes 上保存 serde-skipped target refs；
  declared ready/valid stream field target 已进入 minimal passthrough slice，其他
  field target 当前报告 `RVL0604`，直到对应 field-level symbols / ownership
  checks 落地。
- `parse_module` 会在 assignment AST nodes 上保存 serde-skipped parsed RHS
  when available；`ast-json` 仍只暴露 raw RHS string。checker 已优先使用
  parsed RHS；declared ready/valid stream field access 和 RHS `.fire` helper
  已进入 minimal passthrough slice，其他 field access 当前报告 `RVL0603`，含 method call 的 RHS 当前报告
  `RVL0605`，非 width-helper RHS call / arbitrary cast 当前报告 `RVL0606`；statement-level `memory.write(addr, data)` 已 desugar 到现有
  `MemoryWrite`，其他 statement-level memory method call 当前报告 parser
  diagnostic `RVL0010`，直到对应 field-level symbols / checker、sync memory read
  semantics / lowering 落地。emitter 只在当前 supported expression lowering
  slice 中使用 parsed RHS。
- `Expr::identifier_refs` 已能遍历 identifier references，并跳过 helper call
  callee；field access 当前只收集 base identifier，不把 field name 当作普通
  symbol；method call 当前收集 receiver 和 args 中的 identifier，不把 method
  name 当作普通 symbol。
- `ravel-check` 对 assignment RHS 优先使用 parsed RHS refs，并在 `rhs_expr`
  缺失时回退到 raw scanner；`zext`、`sext`、`trunc`、`true`、`false` 被视作
  内建名字，避免误报 `RVL0501`。declared ready/valid stream fields 使用
  `RVL0701`-`RVL0708` 表达 protocol diagnostics；`.fire` 仅能出现在 RHS；
  其他 field access 目前使用
  `RVL0603`、method call 使用 `RVL0605`、非 width-helper RHS call / arbitrary cast
  使用 `RVL0606` 明确诊断，不再落回 raw identifier
  scanner。
- parsed RHS 中的 `zext` / `sext` / `trunc` 已做最小 call shape check：
  必须写成两个参数，第二个参数必须是正整数字面量（支持 decimal、`0b` /
  `0x` 和 sized based integer literal）；错误使用 `RVL0601`。helper operand
  signedness/type 错误使用 `RVL0602`。
- parsed `zext` / `sext` / `trunc` 已能推导最小 result type，并用于 direct
  helper-call assignment compatibility；helper result 与 target 不兼容时使用
  `RVL0620`。这仍不是完整 typed width checking。
- helper width direction 已做最小检查：`zext` / `sext` 不能变窄，`trunc`
  不能变宽；错误使用 `RVL0611`。
- direct integer literal assignment 已对 `bit` / `uN` / `iN` target 做最小 fit check；
  based binary/hex literal、sized literal 和 signed sized literal 已进入 parser /
  typed inference；comparison 中的 contextual integer literal 会按已知 `bit` /
  `uN` / `iN` operand width 检查；ternary branch 中的 contextual integer literal 也会
  按另一侧已知 branch width 检查；reset literal 会按 `bit` / `uN` / `iN`
  register width 检查；放不下时报 `RVL0610`。arbitrary reset expression 和其他
  expression literal contexts 仍未纳入。
- simple identifier assignment 已做最小 compatibility check；`bit` 和 `u1`
  视作兼容，`uN` / `iN` 要求同 signedness 和同宽度，错误使用 `RVL0620`。
  `Custom` / `Raw` 类型和复杂表达式仍未纳入。
- binary arithmetic `+` / `-` / `*` / `/` / `%` 已做最小 exact-match type
  inference：两侧必须是同 signedness、同宽度的 integer-like 类型，错误使用
  `RVL0612`；result type 会继续用于 assignment compatibility，target mismatch
  仍使用 `RVL0620`。
- shift `<<` / `>>` 已做最小 type inference：LHS 必须是 integer-like，shift
  amount 必须是 `bit` / `uN`，错误使用 `RVL0618`；result type 保持 LHS 类型。
- bitwise `&` / `|` / `^` / `~` 已做最小 type inference：operand 必须是
  matching `bit` / `uN` / `iN`，错误使用 `RVL0617`；result type 保持 integer
  signal family。
- comparison 已对 inferable operands 做最小 exact-match type inference：两侧
  必须是同 signedness、同宽度的 integer-like 类型，错误使用 `RVL0613`；
  result type 当前为 one-bit `bit` 并继续用于 assignment compatibility。comparison
  已支持 `bit` / `uN` / `iN` contextual integer literal，例如 `sum > 255`；也支持 enum-typed
  signal 与同 enum variant 或 same-typed enum signal 的 `==` / `!=`。
- ternary 已对 inferable expressions 做最小 type inference：condition 必须是
  `bool` 或 one-bit signal，错误使用 `RVL0614`；两个 branch 必须是同
  signedness、同宽度的 integer-like 类型、同 one-bit 类型或同 `bool`，错误
  使用 `RVL0615`。ternary branch 已支持 `bit` / `uN` / `iN` contextual integer literal。
- boolean operator 已对 inferable expressions 做最小 type inference：unary
  `!`、binary `&&` / `||` 的 operand 必须是 `bool` 或 one-bit signal，错误
  使用 `RVL0616`；result type 当前为 `bool` 并继续用于 assignment
  compatibility。
- typed expression summary 会对可证明的简单常量报告 folded `constant`：
  direct literal / bool / param、`+` / `-` / `*` / `/` / `%`、非负整数
  shift / bitwise、integer comparison、boolean operator、ternary 和单参数
  `log2ceil` / `clog2`；overflow、除零、`log2ceil(0)`、width-dependent
  bitwise not 或非整数 constant 仍报告 `constant: null`。这只影响
  `typed-ast-json` 的 review facts，不代表完整 constant folding、algebraic
  rewrite 或 checker 放宽。
- sequential `when` / `when else` / `else if` condition 复用当前 inferable expression type
  边界：条件必须是 `bool` 或 one-bit signal，错误使用 `RVL0310`。当前只支持
  `seq` 内 one-level guard、`when else` guard、`else if` parser sugar 和自然递归
  nested `when` 的 ordinary assignment / sync memory read-write 子集；advanced
  `match` / FSM control-flow 仍只覆盖 documented minimal gates。
- `ravel-emit-sv` 已 lower direct `zext` / `sext` / `trunc(identifier, width)`
  RHS、supported arithmetic / shift / bitwise binary trees 中的 helper calls、
  supported comparison expressions、supported enum equality/inequality
  comparisons、supported ternary expressions、supported boolean expressions、
  declared ready/valid stream fields、RHS `.fire` helper，
  one-level seq `when` / `when else` guard、自然递归 nested seq `when`
  ordinary assignments、nested sync memory read/write，以及 single-port sync
  memory read/write；enum constant、typed literal、非 stream field access、method
  access 和复杂位宽转换仍保持 raw RHS 或被 checker 拒绝。
- `examples/saturating_add.rvl` 能通过当前 check，且其中 `zext + zext`
  binary sum、`sum > 255` comparison 与 ternary drive RHS 已进入当前
  checker/emitter 小切片；该 example 已有 full-example SystemVerilog golden，
  可作为 limited expression/SV gate，但不代表完整表达式系统或 advanced
  protocol/memory-accumulator examples 已支持。

## 决策

Phase 6 的 protocol / memory primitive 不应建立在 raw RHS 字符串语义之上。
在实现 ready/valid、sync memory、pipeline/QoR hints 之前，必须先完成一个
最小 expression AST / width checker 切片，或明确决定继续禁止这些 primitive
依赖表达式语义。

第一个 expression 切片应优先放在现有 `ravel-ast` / `ravel-parser` /
`ravel-check` / `ravel-emit-sv` 分层内，不新增大型抽象或独立 crate，除非
当前代码已经出现真实复杂度。公共 API 目标是小而明确的 typed expression
检查入口，不暴露临时 parser 细节。

## 最小 Expr AST 边界

第一切片只覆盖当前 examples 和 counter-class 需要的表达式族：

- identifier reference；
- integer literal（decimal、based/sized binary/hex、signed sized）；
- boolean literal；
- unary `!` / `~`；
- binary arithmetic `+` / `-` / `*` / `/` / `%`；
- binary shift `<<` / `>>`；
- binary bitwise `&` / `|` / `^`；
- binary comparison `==` / `!=` / `<` / `<=` / `>` / `>=`；
- binary boolean `&&` / `||`；
- ternary `cond ? a : b`；
- helper call `zext(expr, width)` / `sext(expr, width)` / `trunc(expr, width)`。

明确不纳入第一切片：

- non-stream field access checker / lowering；
- expression-level method call semantics / lowering，例如 `data.read(addr)`；
- arbitrary RHS function call / cast semantics，例如 `foo(a)` 或 `cast(a)`；
- enum declaration / enum literal resolution；
- advanced `match` guard semantics beyond the current minimal gates；
- protocol scheduling beyond a single guarded seq block；
- expression-level memory read、memory accumulator 或 FIFO integration；
- 超出 supported typed summary review facts 的 algebraic rewrite、width-aware
  bitwise-not folding 和跨 statement constant propagation；
- assertion property language。

## 位宽和类型规则

初始规则应保守、可诊断、容易被 LLM 修复：

- assignment target 必须有已知目标类型；未知 `Type::Raw` 只能通过单独诊断
  阻止进入 typed expression gate。
- 不做隐式 extension 或 truncation；宽度不匹配时要求显式
  `zext` / `sext` / `trunc`。
- integer literal 可以在 reset value 和 assignment RHS 中由目标类型约束，
  但必须能无截断地表示；否则报 width diagnostic。
- `zext(expr, width)` 要求 `expr` 是 unsigned-like，结果为 `UInt(width)`。
- `sext(expr, width)` 要求 `expr` 是 signed-like，结果为 `Int(width)`。
- `trunc(expr, width)` 必须显式写出目标 width，结果保留输入 signedness。
- `+` / `-` / `*` / `/` / `%` 的两侧必须 signedness 和 width 一致；结果保持该 width。
- `<<` / `>>` 的左侧必须是 integer-like，shift amount 必须是 `bit` / `uN`；
  结果保持左侧类型。
- `&` / `|` / `^` / `~` 的 operand 必须是 matching integer signal family；
  结果保持 operand 类型。
- 当前 seed checker 中，comparison 结果为 one-bit `bit`；后续如需要 strict
  `Bool` 语义，必须单独迁移并同步 examples / tests。
- boolean operators 要求 `Bool` 或一位 signal；结果为 `Bool`。
- ternary condition 要求 `Bool` 或一位 signal，两个分支类型必须一致。
- enum register assignment target 下，ternary branches 可以是同一 enum type
  的 variants 或 same-typed enum signals；enum-typed signal 可用 `==` / `!=`
  比较同 enum variant 或 same-typed enum signal；这仍不支持 multi-line chained
  ternary 或 arbitrary enum-valued expression inference。

## Assignment Compatibility Matrix

Typed IR owns the current assignment compatibility matrix through
`ravel_ir::assignment_compatibility`. Checker diagnostics such as `RVL0620`
must reuse that matrix instead of duplicating a separate policy.

| Target type | Source type | Result | Notes |
| --- | --- | --- | --- |
| `bit` | `bit` / `u1` | compatible | one-bit signal family is interchangeable in the current slice |
| `u1` | `bit` / `u1` | compatible | same one-bit rule |
| `uN` | `uN` | compatible | exact unsigned width only |
| `uN` | `uM`, `M != N` | incompatible | use explicit `zext` / `trunc` |
| `iN` | `iN` | compatible | exact signed width only |
| `iN` | `iM`, `M != N` | incompatible | use explicit `sext` / `trunc` |
| `uN` | `iN` | incompatible | no implicit signedness conversion |
| `bool` | `bool` | compatible | logical expression result family |
| `bool` | `bit` / `u1` | incompatible | boolean and one-bit signal are distinct assignment targets |
| `clock` | `clock` | compatible | only same clock type |
| `reset` | `reset` | compatible | only same reset type |
| `clock` | `reset` | incompatible | clock/reset are not interchangeable |
| `Custom(...)` / `Raw(...)` | any | unknown | enum/custom handling remains checker-specific; raw types cannot enter the typed expression gate |

## Diagnostics Code 规划

当前已存在的 `RVL0001`-`RVL0501` 不应为表达式检查重编号。
表达式相关 code 建议从新范围开始：

| Range | Owner | Meaning |
| --- | --- | --- |
| `RVL0005` | parser | unsupported pipeline/stage scheduling block |
| `RVL0006` | parser | unsupported sequential `else` form |
| `RVL0007` | parser | malformed or unsupported sequential `match` syntax |
| `RVL0311`-`RVL0314` | checker | parsed sequential `match` subject, case-label, and coverage diagnostics before executable FSM semantics |
| `RVL0008` | parser | top-level enum declarations are unsupported |
| `RVL0009` | parser | unterminated enum block |
| `RVL0010` | parser | statement-level memory method-call syntax is recognized but unsupported outside `.write(addr, data)` sugar |
| `RVL0310` | checker | sequential `when` / `else if` condition must be bool or one-bit signal |
| `RVL0601` | checker | parsed width helper call shape errors |
| `RVL0602` | checker | parsed width helper operand type errors |
| `RVL0603` | checker | non-stream RHS field access is parsed but unsupported until field-level symbols/lowering exist |
| `RVL0604` | checker | non-stream LHS field target is parsed but unsupported until field-level symbols/ownership checks exist |
| `RVL0605` | checker | RHS method call is parsed but unsupported until expression-level memory semantics/lowering exist |
| `RVL0606` | checker | non-width-helper RHS call / arbitrary cast is parsed but unsupported |
| `RVL0607`-`RVL0609` | checker | expression name / literal / additional helper shape errors |
| `RVL0610` | checker | integer literal does not fit assignment/comparison/ternary `bit` / `uN` / `iN` context, or reset `bit` / `uN` / `iN` context |
| `RVL0611` | checker | width helper direction does not match widening/narrowing semantics |
| `RVL0612` | checker | binary arithmetic operand type/width mismatch |
| `RVL0613` | checker | comparison operand type/width mismatch, including enum comparison operand mismatch |
| `RVL0614` | checker | ternary condition type mismatch |
| `RVL0615` | checker | ternary branch type/width mismatch |
| `RVL0616` | checker | boolean operator operand type mismatch |
| `RVL0617` | checker | bitwise operand type/width mismatch |
| `RVL0618` | checker | shift lhs or shift amount type mismatch |
| `RVL0619` | checker | reserved for explicit conversion errors |
| `RVL0620` | checker | identifier, helper-result, binary arithmetic result, comparison result, ternary result, or boolean result assignment type/width incompatibility |
| `RVL0621`-`RVL0629` | checker | additional assignment compatibility errors |
| `RVL0701`-`RVL0708` | checker | limited ready/valid stream field diagnostics, including invalid `.fire` target/context, registered output self-hold pattern, and simple `.ready` dependency cycle detection |
| `RVL0801`-`RVL0807` | checker | limited single-port sync memory diagnostics |

新增 code 时必须同步 owning tests、CLI JSON contract/golden、
`prompts/diagnostics_json_contract.md` 和 repair prompt 文本。

## 后续实现 Checklist

实现 expression AST / width checker 时，一个可提交切片至少要同步：

- `grammar/ravel_core.ebnf` 和 `grammar/canonical_profile.md`；
- `crates/ravel-ast` 的 `Expr` / typed result 数据结构；
- `crates/ravel-parser` 的 RHS expression parser tests；
- `crates/ravel-check` 的 symbol、type、width diagnostics tests；
- `crates/ravel-emit-sv` 的 helper lowering 和 golden tests；
- `crates/ravel-cli/tests/diagnostics_json.rs` 的 JSON diagnostics；
- `tests/golden/` 中相关 CLI JSON / SV fixtures；
- `docs/ast_json_schema.md` 和 `docs/project_status_zh.md`；
- `prompts/diagnostics_json_contract.md` 和 repair prompt contract。

在这些测试和文档到位之前，不应把 memory accumulator、FIFO 或 pipeline
examples 升级为当前支持能力。ready/valid 当前只支持
`examples/ready_valid_pass.rvl` 这类 register-free passthrough 和
`examples/ready_valid_fire.rvl` 这类 RHS helper，以及
`examples/ready_valid_when.rvl` 这类 one-level seq guard；control-flow 当前支持
`examples/seq_when_else.rvl` 这类 one-level `when/else` guard、
`examples/seq_when_else_memory.rvl` 这类 `when/else` memory guard 和
`examples/nested_seq_when.rvl` / `examples/deep_nested_seq_when.rvl` 这类
nested `when` ordinary assignment guard；memory 当前只支持
`examples/single_port_mem.rvl`、`examples/guarded_sync_memory.rvl`、
`examples/seq_when_else_memory.rvl`、`examples/nested_sync_memory.rvl`、
`examples/fsm_memory.rvl` 和 `examples/fsm_memory_guarded.rvl` 这类 single-port
read-first core syntax。

Ready/valid 的第一垂直切片计划见 `docs/ready_valid_slice_plan_zh.md`。该计划
已有 field access / target AST foundation、`RVL0603` RHS diagnostic 和 `RVL0604`
LHS diagnostic；method-call AST foundation 也已有 `RVL0605` RHS unsupported
diagnostic，statement-level `.write(addr, data)` 已 desugar 到 core memory write；
其他 statement-level memory method-call syntax 仍有 `RVL0010` parser diagnostic。
当前 minimal ready/valid passthrough 已具备 field-level symbol、ownership check、
RHS `.fire` helper、one-level seq `when` / `when else` guard 和 lowering 支持；后续
pipeline/FIFO 仍不能通过 ad hoc raw-string replacement 实现 stream field 语义。
