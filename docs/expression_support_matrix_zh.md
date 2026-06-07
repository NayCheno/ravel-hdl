# RavelHDL 表达式支持矩阵

生成日期：2026-06-06
关联文档：`docs/expression_width_policy_zh.md`、`PROJECT_MANIFEST.json`

本文档标记每类 RHS / condition / assertion 表达式的当前支持状态。

## 版本分层

| 类别 | v0.4 limited | v0.5 stretch | future |
| --- | --- | --- | --- |
| 算术/位移/位运算/比较/布尔/三元 | `+`、`-`、`*`、`/`、`%`、`<<`、`>>`、`&`、`\|`、`^`、`~`、比较、`&&`、`\|\|`、`!`、`?:`，并由 parser/checker/emitter tests 覆盖；typed summary folds safe arithmetic, non-negative shift/bitwise, comparison, boolean, ternary, and `log2ceil` / `clog2` review constants | algebraic rewrite and width-aware bitwise-not folding | 完整 signed/unsigned promotion 和隐式宽度规则 |
| 参数 | decimal / `0b` / `0x` / sized based integer literal `param`、此前声明 param reference、`+` / `-` / `*` / `/` / `%` constant expression、`log2ceil(PARAM)` / `clog2(PARAM)`；支持 `depth=PARAM`、`uWIDTH` / `iWIDTH` vector width、RHS param reference、module-local SV `localparam` emission，以及同一 compile unit 内 scalar child param override 的 SV `parameter` / `#(...)` lowering；unknown param、u32 overflow、bad vector width、self/circular references、除零和负值 signed param literal 诊断为 `RVL0011` | additional const helpers, param dependency reporting, and symbolic memory depth ranges | general constant folding、前向引用、SV `parameter` override lowering beyond the scalar same-file slice |
| memory read | statement-level `read ram[addr] -> reg` 和 `ram.read(addr) -> reg` sugar | latency-aware expression-level read seed | full read-side method-call surface |
| raw fallback | current gates 不依赖 raw RHS；non-trivial raw RHS 触发 `RVL0630`，backend support check 对任何非空 raw expression 触发 `RVL0905` | 删除更多 legacy raw RHS 逃逸 | 完整 AST JSON v2 parsed expression contract |

## 状态标记

| 标记 | 含义 |
| --- | --- |
| `parsed_supported` | Parser 解析为 `Expr`，Checker 接受，Emitter 确定性 lowering。 |
| `parsed_unsupported` | Parser 可解析构造 AST，但 Checker 或 Emitter 显式拒绝（有 diagnostic）。 |
| `raw_allowed` | Parser 未解析为 `Expr`，保留 raw string；仅用于 legacy AST/formatter 兼容，不是 `emit-sv` supported path。 |
| `raw_rejected` | Parser 未解析为 `Expr`，Emitter 的 `check_emit_supported()` 拒绝 raw fallback。 |

## 字面量

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| 十进制整数字面量 `0`, `255` | `parsed_supported` | 解析为 `IntLiteral`，支持 contextual fit 检查。 |
| sized binary / hex literal `4'b1010`, `8'hff` | `parsed_supported` | token layer 和 typed inference 保留显式 width；reset/assignment fit 检查覆盖 based literal。 |
| signed sized literal `8'shff` | `parsed_supported` | signed literal 按 declared width 和 signedness 推导；signed reset bounds 有 checker 覆盖。 |
| 布尔字面量 `true`, `false` | `parsed_supported` | 解析为 `BoolLiteral`。 |
| 枚举变体 `State::Idle` | 不支持 | 当前 parser 未解析 `::` 前缀表达式。枚举变体仅通过 `reset` 和 `assign` 的 raw string 支持。 |

## 标识符引用

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| 寄存器/端口引用 `count`, `value` | `parsed_supported` | 解析为 `Ident`；Checker 验证声明。 |
| Ready/Valid 字段 `in.valid`, `out.data` | `parsed_supported` | 解析为 `FieldAccess`；Checker/Emitter 支持。 |
| 非流字段访问 `x.field` | `parsed_unsupported` | Checker 拒绝（RVL0603）。 |
| `.fire` RHS helper | `parsed_supported` | Emitter 降为 `in_valid && in_ready`。 |

## 一元运算

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| `!x` | `parsed_supported` | 逻辑取反，Checker 检查 operand 类型。 |
| `~x` | `parsed_supported` | bitwise not，operand 必须是 `bit` / `uN` / `iN`。 |

## 二元运算

| 运算符 | 状态 | 说明 |
| --- | --- | --- |
| 算术 `+`, `-`, `*`, `/`, `%` | `parsed_supported` | Checker 要求 integer-like operand signedness/width exact match；Emitter lowers。 |
| 移位 `<<`, `>>` | `parsed_supported` | LHS 必须是 integer-like，shift amount 必须是 `bit` / `uN`；结果保持 LHS 类型。 |
| 位运算 `&`, `\|`, `^` | `parsed_supported` | Checker 要求 matching `bit` / `uN` / `iN` operand；Emitter lowers。 |
| 比较 `==`, `!=`, `<`, `<=`, `>`, `>=` | `parsed_supported` | Checker 检查 operand 类型；contextual literal allowed。 |
| 布尔 `&&`, `\|\|` | `parsed_supported` | Checker 检查 operand 为 bit/u1。 |

## 三元运算

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| `cond ? a : b` | `parsed_supported` | Checker 检查 condition 和 branch 类型；Emitter lowers。 |
| `examples/saturating_add.rvl` representative regression | `parsed_supported` | Current gate exercises arithmetic, shifts, bitwise ops, unary `~`, comparison, boolean `||`, ternary, and `zext` / `sext` / `trunc` helper metadata in checked typed AST goldens. |

## 函数/方法调用

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| Width helper `zext(x, 8)` / `zext(x, 4'h8)` | `parsed_supported` | Checker 验证 operand/width，width 支持 positive decimal / based / sized integer literal；Emitter lowers。 |
| Width helper `sext(x, 8)` | `parsed_supported` | 同上。 |
| Width helper `trunc(x, 8)` | `parsed_supported` | 同上。 |
| 非 width-helper call / arbitrary cast `foo(a)` / `cast(a)` | `parsed_unsupported` | checker 明确拒绝（RVL0606）；`check_emit_supported` 拒绝（RVL0903）。 |
| Statement-level `.write(addr, data)` | `parsed_supported` | Parser 降为 core `write`；Formatter canonicalizes；Emitter lowers。 |
| RHS method call `.read()`, `.fire()` | `parsed_unsupported` | 非 `.fire` method call 由 Checker 拒绝（RVL0605）；`check_emit_supported` 拒绝（RVL0904）。 |
| `.fire` RHS helper | `parsed_supported` | Ready/valid stream helper；Emitter 降为 `valid && ready`，仅 RHS 合法。 |

## Assertion Property

| 表达式 | 状态 | 说明 |
| --- | --- | --- |
| Parseable property `x == 1` | `parsed_supported` | Emitter 生成 `assert (expr);` 或 clocked SVA。 |
| `assert always overflow` | `parsed_supported` | Parser 将 `always expr` 规范化为 simple boolean property；Emitter 生成 immediate 或 clocked assertion。 |
| `assert never overflow` | `parsed_supported` | Parser 将 `never expr` 规范化为 negated boolean property；Emitter 生成 immediate 或 clocked assertion。 |
| 非 parseable property `eventually overflow` | `raw_rejected` | Checker 报告 `RVL0632`，不允许 current gate 静默降级。 |

## Raw Fallback 策略

当前 `emit-sv` supported path 不允许 raw RHS fallback：

- AST / formatter 仍保留 raw RHS string 以维持 schema 和 source 兼容。
- current-gate typed AST golden 要求 assignment、drive、condition、memory 和 assertion property 表达式不能静默落到 `Raw`。
- `check_emit_supported()` 对任何非空 raw expression 使用 `RVL0905` 拒绝，避免 simple identifier / literal raw fallback 成为 supported backend path。

## Unsupported Expression 诊断覆盖

| Diagnostic | 场景 |
| --- | --- |
| `RVL0603` | 非流 RHS 字段访问 |
| `RVL0604` | 非流 LHS 字段 target |
| `RVL0605` | 非 `.fire` RHS method call |
| `RVL0606` | 非 width-helper RHS call / arbitrary cast |
| `RVL0617` | bitwise operand mismatch |
| `RVL0618` | shift lhs / amount type mismatch |
| `RVL0630` | non-trivial RHS did not parse and would require raw fallback |
| `RVL0632` | assertion property did not parse and is rejected before emission |
| `RVL0902` | Unsupported binary operator |
| `RVL0903` | Unsupported call（非 width helper） |
| `RVL0904` | Unsupported method call（所有） |
| `RVL0905` | backend support check saw a non-empty raw expression without parsed Expr |

## 验证

```bash
uv run python -m unittest tests.python.test_expression_support_matrix
uv run python scripts/check_expression_support_matrix.py
cargo test -p ravel-check
cargo test -p ravel-emit-sv
```
