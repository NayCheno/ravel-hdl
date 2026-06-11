# LLM 生成契约

## 目标

让 LLM 生成可解析、可检查、易修复的 RavelHDL intent，而不是自由发挥式 RTL。这里的 LLM-friendly 不表示模型在预训练中熟悉 RavelHDL，而是表示目标表示低熵、可 grammar-constrained generation、暴露 compiler-checkable structure、能产生 semantic diagnostics，并且 repair path 短。

## LLM 必须遵守的 core profile

1. 只输出一个完整 `module`。
2. 不输出 Markdown code fence。
3. 所有端口写在 module 顶层。
4. 所有 `reg` 写在 module 顶层，且必须有 reset。
5. 输出必须用 `drive`。
6. 寄存器只能在 `seq` 内用 `:=` 更新。
7. 组合赋值只能用 `=`。
8. 不使用隐式位宽转换；需要扩展/截断时使用 `zext/sext/trunc`。
9. 不生成未声明标识符。
10. 不生成多个 module，除非 prompt 明确要求 hierarchy。
11. 优先使用协议原语表达 ready/valid、memory、pipeline 和 FIFO intent；不要手写低层协议展开，除非当前 compiler gate 明确只支持该小切片。
12. 如果 spec 包含 safety、latency、protocol、area、Fmax、throughput、resource 或 traceability 要求，在输出中保留可审查 intent；当前 compiler 未支持的 block 必须按任务目标和验证 gate 区分为 design target。

## Live prompt guardrails

2026-06-11 的 live taxonomy pilot 显示，Ravel canonical prompt 的主要失败来自
SystemVerilog surface drift、表达式/位宽不匹配和接口方向错误。因此 live prompt
必须额外强调以下硬约束：

- 端口必须写成 `input name: type;` / `output name: type;`，不能写
  `input [7:0] a`、`input logic`、`output reg` 或 ANSI-style SV module header。
- 不输出 `endmodule`、`assign`、`always @`、`always_ff`、`always_comb`、
  `logic`、`parameter`、`localparam`、`begin`、`end` 等 SystemVerilog-only
  surface token。
- Ravel 的 `wire name: type;` 和 `comb { ... }` 是合法 canonical surface；
  不应把它们当成 SystemVerilog drift。
- `wire` 不能 inline initialization；必须先声明 `wire tmp: type;`，再在
  `comb { tmp = expr; }` 中赋值。
- 顺序控制流使用 `when cond { ... }`、`else if cond { ... }` 和
  `else { ... }`；不使用 `if`、`elif`、`else when` 或 `if (cond)`。
- `drive` 只出现在 module 顶层；不要放在 `comb` 或 `seq` 内。
- 组合条件值优先用 ternary：`tmp = cond ? a : b;`。
- 如果任务或 interface contract 使用 `ready_valid` stream，保持
  `stream name: input ready_valid<T>;` / `stream name: output ready_valid<T>;`
  形式，不展开成 `name_valid` / `name_ready` / `name_data` 标量端口。
- 如果 prompt 中有 interface contract，必须精确保留 module 名、端口名、方向和
  Ravel 类型；输入端口只读，输出端口用 `drive out = expr;`。
- `RVL06xx` 类位宽错误优先用 `zext(expr, width)`、`sext(expr, width)` 或
  `trunc(expr, width)` 修复，不引入 SystemVerilog cast/slice/concat。

## 推荐 prompt 输出格式

```text
Return RavelHDL source only.
Use the RavelHDL canonical profile.
Do not include explanation.
Do not include Markdown fences.
```

## Repair loop 输入

当编译器返回错误时，repair prompt 应包含：

```text
1. Original natural-language spec
2. Current RavelHDL source
3. Compiler diagnostics
4. Requirement: return the full corrected RavelHDL source only
```

## Repair loop 不应该包含

- 大段无关历史；
- 多个候选版本；
- “解释为什么错”；
- 未经压缩的仿真日志。

## 诊断压缩规则

把工具日志归一化为：

```json
{
  "phase": "parse | check",
  "diagnostics": [
    {
      "code": "RVL0201",
      "severity": "Error",
      "message": "output `value` is not driven",
      "line": 4,
      "hint": "Add drive value = <expr>;"
    }
  ]
}
```

`RVL0001`-`RVL0015` 当前保留给 parser diagnostics，其中 `RVL0005` 锁定 unsupported pipeline/stage scheduling block，`RVL0006`-`RVL0009` 分别锁定 dangling/malformed sequential `else` form、malformed/unsupported sequential `match` syntax、top-level enum declaration 和未闭合 enum block，`RVL0010` 锁定 statement-level memory method-call syntax 中除 `.write(addr, data)` sugar 外的 unsupported 形态，`RVL0011` 锁定 unsupported parameter constant expression、forward / unknown param reference、overflow、bad width 和 self/circular reference，`RVL0012`-`RVL0015` 分别锁定 reserved `property` / `qor` / `stage` / `tune` block。checker diagnostics 当前按主题分段：`RVL0101`-`RVL0105` 用于声明/reset/enum-state declaration 和 direct enum register assignment，`RVL0201`-`RVL0205` 用于 `drive` 和 output drive，`RVL0301`-`RVL0309` 用于 seq/clock/reset/domain/`:=`，其中 `RVL0309` 锁定当前 profile 的 single clock/reset domain policy；`RVL0310`-`RVL0314` 用于 `when` / `else if` / `match` typed control-flow diagnostics，`RVL0401`-`RVL0408` 用于 limited comb assignment，`RVL0501` 用于 RHS undeclared symbol，`RVL0601`-`RVL0632` 用于 parsed expression / width / assertion property 小切片，`RVL0701`-`RVL0708` 用于 ready/valid，`RVL0801`-`RVL0807` 用于 sync memory，`RVL0901`-`RVL0912` 用于 hierarchy / instance checking；`RVL0902`-`RVL0905` 和 `RVL0913` 也暂时承载 emitter support boundary，修改时必须同步 migration table 与 golden。

`emit-sv` 当前已经 lower minimal enum-state `match` / FSM slice；后续如果新增
新的 emit-only 拒绝路径，必须重新登记到 `prompts/diagnostics_json_contract.md`。

diagnostic code 是 repair contract：已有 code 不应为了重新分组而重编号或复用到不同修复语义。新增 code 时必须同步 parser/checker 测试、CLI JSON contract/golden、`prompts/diagnostics_json_contract.md`，以及依赖该 code 的 repair prompt 文本。

表达式 AST、位宽检查、`zext` / `sext` / `trunc` lowering 的计划边界记录在
`docs/expression_width_policy_zh.md`。在对应 parser/checker/emitter/tests
完全落地前，direct `zext` / `sext` / `trunc(identifier, width)` RHS 和
supported arithmetic / shift / bitwise expressions 已有 SystemVerilog lowering；
comparison 已有 inferable operand、contextual integer literal checker
和 SystemVerilog lowering 小切片；ternary 已有 condition / branch checker、
contextual branch literal checker 和 SystemVerilog lowering 小切片。
boolean operator 已有 checker 和 SystemVerilog lowering 小切片；declared
`ready_valid<T>` stream fields 已支持 minimal passthrough flattening。其他
non-stream field access 和 method call 仍只有 AST/unsupported diagnostic
foundation。当前 memory 支持只覆盖 core-style single-port read/write，不代表
memory accumulator、FIFO、method-call surface 或 ready/valid memory integration
已支持。

## 评估指标

- first-pass parse success；
- first-pass check success；
- protocol/property check success；
- repair success within N iterations；
- average repair iterations；
- semantic test pass；
- synthesis pass；
- human review time；
- trace localization success；
- QoR metrics。
