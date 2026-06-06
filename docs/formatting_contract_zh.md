# RavelHDL Canonical Formatting Contract

更新时间：2026-06-03。

本文定义 Phase 4 formatter / canonicalizer 的初始输出契约。它是 formatter 实现和 golden tests 的依据；当前实现状态以 `docs/project_status_zh.md` 为准。

## 目标

- 让 LLM 和人类生成的 Phase 0 / limited seed source 可以被重写成稳定、可 diff、可 review 的 canonical source。
- 为后续 `ravel format <file.rvl>`、round-trip tests 和 prompt examples 提供单一格式标准。
- 保持 formatter 行为可预测：只格式化已解析 AST，不修复语义错误，不引入新语言功能。

## 输入边界

formatter 的输入应是 parser 已经接受的 AST：

- counter-class subset：`module`、ports、`reg reset`、`seq`、`drive`。
- limited seed surface：`wire`、`comb`、`assert` 的当前 parser/AST skeleton。
- module-scope `enum` declaration skeleton；这只是 parser/AST/formatter 支持，
  不代表 enum/state checker semantics、FSM 或 SV enum lowering。
- module-scope `param NAME: type = const_expr;` skeleton；formatter 会保留 param
  declaration 中的原始常量表达式，但 `sync_mem depth=PARAM` 和 `uWIDTH` /
  `iWIDTH` vector width 经 parser 解析为 numeric value 后会输出为 `depth=N`
  和 `uN` / `iN`。`log2ceil` / `clog2` 在 parser const_expr 求值后也遵循该
  numeric 输出策略；这不代表 general constant folding、前向引用、
  parameterized port-width recomputation 或 symbolic width/depth formatting。
  SystemVerilog emitter 会为 module params 生成 module-local `localparam`；
  同一 compile unit 内被 child instance override 的 scalar param 会生成 SV
  `parameter` / `#(...)` binding。这是 backend 行为而非 formatter 行为。

formatter 不负责接受 parser 不支持的 surface syntax。Phase 4 初始 contract
早于 `ready_valid_pipeline.rvl` 和 `sync_fifo.rvl` 的 v0.4 limited-gate 毕业；
当前 formatter gate 状态以 `examples/status.json` 为准；完整 pipeline/FIFO
surface 不是 Phase 4 初始范围，`memory_accumulator.rvl` 已作为 D4 limited
current gate 拥有 canonical format golden。

## 全局格式

- 使用 LF 换行，文件末尾保留一个换行。
- 缩进使用两个空格，不使用 tab。
- `module Name {` 独占一行，结束 `}` 独占一行。
- 顶层 item 按固定 category 输出，不按原始源码位置交错输出。
- 非空 category 之间保留一个空行。
- 行尾不保留空格。
- formatter 不保留注释。comment preservation 需要单独设计 span/trivia model，不能混入 Phase 4 初始实现。

## 顶层 category 顺序

canonical source 按以下顺序输出：

1. `input` / `output` ports，保持 AST 中 port 顺序；
2. `stream` declarations，保持 AST 中 stream 顺序；
3. `enum ... { ... }` declarations，保持 AST 中 enum 顺序；
4. `param ...: ... = ...;` declarations，保持 AST 中 param 顺序；
5. `reg ... reset ...;`，保持 AST 中 reg 顺序；
6. `wire ...;`，保持 AST 中 wire 顺序；
7. `memory ...;` declarations，保持 AST 中 memory 顺序；
8. `comb { ... }` blocks，保持 AST 中 comb block 顺序；
9. `seq on rising(clk) reset rst { ... }` blocks，保持 AST 中 seq block 顺序；
10. `drive ... = ...;` declarations，保持 AST 中 drive 顺序；
11. `assert ...;` declarations，保持 AST 中 assertion 顺序。

该顺序是 formatter contract，不改变 checker 语义。后续如果 parser 保留原始 item order，需要通过单独 issue 决定是否保留 source order。

## Item 格式

Ports：

```ravel
  input clk: clock;
  input rst: reset;
  output value: u8;
```

Registers：

```ravel
  reg count: u8 reset 0;
```

Wires：

```ravel
  wire tmp: u8;
```

Enums：

```ravel
  enum State {
    Idle,
    Busy,
  }
```

Params：

```ravel
  param DEPTH: u32 = 16;
```

Comb blocks：

```ravel
  comb {
    tmp = a;
  }
```

Seq blocks：

```ravel
  seq on rising(clk) reset rst {
    count := en ? count + 1 : count;
  }
```

Drives：

```ravel
  drive value = count;
```

Assertions：

```ravel
  assert never tmp == 8'hff;
```

## Raw RHS 策略

当前 AST 仍把 RHS expression 保存为 raw string。formatter 初始版本只能：

- 对 `lhs` 和 `rhs` 两端做 trim；
- 在 assignment operator 周围使用单个空格；
- 保留 RHS 内部文本，不重排 token，不换行，不折叠括号；
- 不 lower `zext` / `sext` / `trunc`；
- 不做宽度、类型、latch 或综合检查。

RHS 内部表达式格式化必须等待表达式 parser 和 typed expression AST 出现后再做。

## Counter-Class 示例

```ravel
module Counter {
  input clk: clock;
  input rst: reset;
  input en: bit;
  output value: u8;

  reg count: u8 reset 0;

  seq on rising(clk) reset rst {
    count := en ? count + 1 : count;
  }

  drive value = count;
}
```

## Limited Surface 示例

```ravel
module LimitedSurface {
  input clk: clock;
  input rst: reset;
  input a: u8;
  output y: u8;

  reg acc: u8 reset 0;

  wire tmp: u8;

  comb {
    tmp = a;
  }

  seq on rising(clk) reset rst {
    acc := tmp;
  }

  drive y = acc;

  assert never tmp == 8'hff;
}
```

`assert` 在这里仍只是 parser/AST skeleton。formatter 输出 `assert` 行不代表 formal assertion lowering 或可综合验证。

## 初始测试要求

Phase 4 formatter 实现时至少应补：

- counter-class golden formatting test；
- limited `wire` / `comb` / `assert` golden formatting test；
- `parse -> format -> parse` round-trip test；
- invalid input 不产生 formatted source 的 CLI test；
- 文档同步，明确 formatter 不提升 advanced examples 支持状态。

## 非目标

- 不保留注释、空行数量或原始 item 交错顺序。
- 不写回文件作为初始 CLI 默认行为。
- 不新增 Makefile target。
- 不解析或格式化 RHS expression 内部结构。
- 不把 advanced examples 作为 formatter pass/fail gate。
