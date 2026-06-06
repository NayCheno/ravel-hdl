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

`RVL0001`-`RVL0011` 当前保留给 parser diagnostics，其中 `RVL0005` 锁定 unsupported pipeline/stage scheduling block，`RVL0006`-`RVL0009` 分别锁定 dangling/malformed sequential `else` form、malformed/unsupported sequential `match` syntax、top-level enum declaration 和未闭合 enum block，`RVL0010` 锁定 statement-level memory method-call syntax 中除 `.write(addr, data)` sugar 外的 unsupported 形态，`RVL0011` 锁定 unsupported parameter constant expression、forward / unknown param reference、overflow、bad width 和 self/circular reference。checker diagnostics 当前按主题分段：`RVL0101`-`RVL0105` 用于声明/reset/enum-state declaration 和 direct enum register assignment，`RVL0201`-`RVL0205` 用于 `drive` 和 output drive，`RVL0301`-`RVL0309` 用于 seq/clock/reset/domain/`:=`，其中 `RVL0309` 锁定当前 profile 的 single clock/reset domain policy，`RVL0310` 用于 sequential `when` / `else if` condition 类型错误，`RVL0311`-`RVL0314` 用于 parsed sequential `match` subject、case-label 和 coverage 结构性错误；checker/emitter 当前只实现 `examples/fsm_minimal.rvl`、`examples/fsm_memory.rvl` 和 `examples/fsm_memory_guarded.rvl` 这种 limited enum-state `match` / FSM slice，以及 enum register target 下的单行 ternary branch typing/lowering 和 enum `==` / `!=` comparison 小切片，不代表 arbiter-scale FSM、multi-line chained ternary、pipeline/FIFO、expression-level memory read / full memory method-call surface 或 memory accumulator。`RVL0401`-`RVL0408` 用于 limited `comb` assignment，其中 `RVL0406` 覆盖 parsed RHS 中直接读取 assignment target 的保守自依赖检查，以及 module-local comb-assigned wire 之间的简单 dependency cycle；`RVL0407` 锁定当前 flat `comb` slice 的 wire driver coverage，`RVL0408` 锁定 wire 同时被 `comb` 和 module-scope `drive` 驱动的 cross-driver 情况；`RVL0501` 用于 RHS 未声明符号检查；checker 优先使用 parsed RHS refs，缺失时回退 raw scanner。`RVL0601` 用于 parsed `zext` / `sext` / `trunc` helper call shape 错误，`RVL0602` 用于 width helper operand type 错误，`RVL0603` 用于 parsed RHS field access 在非 stream field-level symbols/lowering 前暂不支持，`RVL0604` 用于 parsed LHS field target 在非 stream field-level symbols/ownership checks 前暂不支持，`RVL0605` 用于 parsed RHS method call 在 expression-level memory semantics/lowering 前暂不支持，`RVL0606` 用于 parsed RHS 非 width-helper call 或任意 cast 在当前 profile 中不支持，`RVL0610` 用于 assignment、comparison、ternary 或 reset 的 `bit` / `uN` / `iN` context 中整数字面量无法放入目标 width，`RVL0611` 用于 helper widening/narrowing direction 错误，`RVL0612` 用于 binary arithmetic operand 类型或位宽不匹配，`RVL0613` 用于 comparison operand 类型或位宽不匹配（含 enum comparison operand mismatch），`RVL0614` 用于 ternary condition 类型不匹配，`RVL0615` 用于 ternary branch 类型或位宽不匹配，`RVL0616` 用于 boolean operator operand 类型不匹配，`RVL0617` 用于 bitwise operator operand 类型或位宽不匹配，`RVL0618` 用于 shift lhs 或 shift amount 类型不匹配，`RVL0620` 用于 simple identifier、helper-result、binary arithmetic result、comparison result、ternary result 或 boolean result assignment 的类型或位宽不兼容。`RVL0701`-`RVL0708` 用于 limited ready/valid stream diagnostics：field name、drive direction、missing drive、bare-stream、duplicate-drive、invalid `.fire` target/context、direct-register output self-hold pattern，以及简单 `.ready` dependency graph 的组合环；RHS `stream.fire` 当前是 one-bit helper。`RVL0801`-`RVL0807` 用于 single-port sync memory declaration/read/write diagnostics，也会覆盖 parsed `when` / nested `when` / `match` branch 内的 memory operations。repair prompt 应优先消费 `ravel check --json` 的结构化输出，不应该解析普通 stderr。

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
