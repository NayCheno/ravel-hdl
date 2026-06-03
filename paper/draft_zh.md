# RavelHDL：一门人类可读且适合 LLM 生成的硬件意图语言

## 摘要

大语言模型已经展示出辅助生成 RTL 的潜力，但直接生成 Verilog/SystemVerilog 仍然面临语法正确但语义错误、位宽不一致、协议处理不完整、修复反馈难以结构化等问题。另一方面，JSON 风格的结构化 IR 虽然适合 LLM 和编译器处理，却不适合人类硬件工程师审查。本文提出 RavelHDL，一门人类可读、LLM 易生成、编译器可严格检查的硬件意图语言。RavelHDL 通过显式端口、显式状态、显式输出驱动、受限时序语义、类型/位宽检查、协议/流水线意图表达来降低 LLM 生成硬件的错误空间。我们实现一个 Rust 编写的编译器原型，包含 parser、AST、checker、diagnostics、canonicalization placeholder 和 SystemVerilog emitter，并设计了面向 LLM 的 repair loop。我们的目标是证明：相比直接生成 RTL 或机器友好的 JSON IR，RavelHDL 能在保持人类可读性的同时提升生成成功率和可修复性。

## 1 引言

LLM 生成代码已经成为软件开发中的常见实践。然而在 RTL 设计中，LLM 的输出仍然很难直接进入工程流程。RTL 设计不仅要求语法正确，还要求时序、位宽、状态更新、握手协议、资源映射和综合质量正确。Verilog/SystemVerilog 是成熟语言，但它拥有大量历史语义和多种等价写法，使 LLM 容易生成不一致或难以维护的代码。Chisel 等高级 HDL 提高了硬件构造能力，但其 embedded DSL 需要模型同时处理 host language 和硬件语义。Raw CIRCT/MLIR IR 适合编译器优化，却对 LLM 和人类都不够自然。

本文关注一个问题：能否设计一门语言，使它像 RTL 一样可读，但像 IR 一样可检查，并像受限 DSL 一样容易让 LLM 生成？

## 2 设计原则

RavelHDL 的设计原则包括：

1. 人类可读优先，避免 JSON/YAML 作为主语法；
2. LLM 生成低熵，语法结构固定；
3. 所有状态显式声明；
4. 寄存器更新和组合赋值严格分离；
5. 输出必须显式 `drive`；
6. 编译器负责位宽、reset、多驱动、未声明符号等检查；
7. 协议、memory、pipeline 应逐步成为一等公民；
8. 后端先输出 SystemVerilog，再接 CIRCT/MLIR。

## 3 语言示例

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

这个例子把端口、状态、时序更新和输出驱动分离，避免 LLM 自行选择 `always_ff`、continuous assignment、blocking/non-blocking assignment 的细节。

## 4 Rust 编译器原型

RavelHDL 编译器采用 Rust workspace。Rust 负责可信编译器核心，Python 负责实验。当前原型包括：

- `ravel-span`：源位置；
- `ravel-ast`：AST 和类型；
- `ravel-parser`：最小 parser；
- `ravel-check`：静态检查；
- `ravel-ir`：canonical IR placeholder；
- `ravel-emit-sv`：SystemVerilog emitter；
- `ravel-diagnostics`：诊断数据模型；
- `ravel-cli`：命令行。

## 5 LLM repair loop

LLM 输出 RavelHDL 后，编译器给出结构化 diagnostics。LLM 根据 diagnostics 修改完整源文件。与直接修复 Verilog 相比，RavelHDL 的诊断空间更小，错误更局部，修复建议更明确。

## 6 评测计划

我们计划对比 direct Verilog、direct Chisel、raw CIRCT/MLIR、JSON-like IR 和 RavelHDL。评估指标包括语法通过率、静态检查通过率、仿真通过率、平均修复轮数、人类阅读评分、面积、Fmax、latency、throughput。

## 7 结论

RavelHDL 的核心贡献不是创造另一门通用 HDL，而是提供一个面向 LLM 的硬件生成中间层。它用人类可读语法保留 reviewability，用 Rust 编译器提供可信检查，用后端 lowering 接入现有 RTL 工具链。
