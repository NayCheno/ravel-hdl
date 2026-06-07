# RavelHDL：面向 LLM 辅助 RTL 生成的人类可审查硬件意图语言

## 摘要

大语言模型已经可以直接生成 Verilog/SystemVerilog，但直接 RTL 生成仍然面临协议错误、QoR 不可控、验证制品缺失、人类审查困难和调试追踪困难等问题。本文提出 RavelHDL，一门面向 LLM 辅助 RTL 生成的人类可审查硬件意图语言。RavelHDL 并不假设模型在预训练中见过该语言；相反，它将 LLM-friendly 定义为低熵语法、grammar-constrained generation、compiler-checkable structure、semantic diagnostics 和短修复路径的组合。RavelHDL 在降到 RTL 之前显式表示接口、状态、协议、pipeline、memory timing、property、QoR hint 和 source traceability；当前支持子集由 Rust 编译器生成 SystemVerilog、部分 SystemVerilog Assertions、monitor skeleton artifacts 和 trace maps。我们计划通过 direct SystemVerilog、CPPL-style structured IR、AI-native HDL baseline 与 RavelHDL 的对比，评估其在 cold-start generation、human reviewability、protocol correctness、verification collateral、QoR controllability 和 traceability 上的效果。

## 1 引言

LLM 辅助硬件设计正在快速进步。Verilog/SystemVerilog 由于预训练数据丰富、工具链成熟、工程师熟悉，仍然是强 baseline。直接生成 RTL 的问题不只是语法错误；许多失败来自 ready/valid backpressure、valid/data 对齐、FIFO full/empty、memory read latency、pipeline stall、arbiter fairness、资源绑定和时序目标等隐式意图。

RavelHDL 探索另一个设计点：让 LLM 生成一层人类可审查的硬件意图表示，由编译器在 lowering 到 RTL 之前检查接口、状态、协议、pipeline、memory timing、property、QoR hint 和 traceability。核心问题不是“新语言是否天然更适合 LLM”，而是：在几乎没有预训练语料的情况下，显式意图结构是否能让 LLM 生成的硬件更易审查、更易验证、更易优化、更易修复。

## 2 设计原则

RavelHDL 的设计原则包括：

1. 人类审查 intent-level artifacts，而不是所有低层 RTL 展开细节；
2. LLM 默认生成 canonical profile，避免 shorthand、隐式状态和隐式位宽转换；
3. 编译器把 LLM 输出当作不可信 candidate intent；
4. protocol、pipeline、memory timing、property、QoR 和 traceability 是核心语言目标；
5. MVP 先直接输出 SystemVerilog，后续接入 SVA/monitor/trace map 和 CIRCT/MLIR；
6. QoR 主张必须通过综合反馈和设计空间探索验证，不能作为先验结论。

## 3 语言示例

当前 MVP 的可执行子集从 counter-class 设计开始：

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

长期 protocol/property/QoR 目标示例：

```ravel
stream in  : input  ready_valid<u32>;
stream out : output ready_valid<u32>;

qor {
  objective: maximize_fmax subject_to area <= 1200;
  target_fmax_mhz: 500;
  latency: 2;
  initiation_interval: 1;
  resource mul: dsp;
}

pipeline latency 2 initiation 1 {
  stage s0 when in.fire {
    x = in.data;
  }

  stage s1 {
    y = x + 1;
  }

  stage s2 {
    out.data = y;
  }
}

property data_latency {
  in.fire -> after[2] out.valid && out.data == delay(in.data + 1, 2);
}
```

上述 advanced syntax 是研究目标，当前 seed compiler 的实际支持范围以 `docs/project_status_zh.md` 和 `examples/status.json` 为准。

## 4 编译器原型

RavelHDL 编译器采用 Rust workspace。Rust 是可信编译器核心，负责 spans、AST、parser、checker、diagnostics、formatter、IR placeholder 和 SystemVerilog emission。Python 保留给 LLM prompting、repair loop、benchmark orchestration、综合报告解析和结果分析。

当前原型已经支持一个小而可验证的垂直切片，包括 `module`、ports、`reg reset`、`seq`、`drive`、有限 `wire/comb`、有限表达式检查、有限 ready/valid、有限 sync memory、有限 enum-state FSM 和 SystemVerilog golden tests。Protocol checker、property/SVA lowering、QoR block、trace map 和 CIRCT/MLIR backend 是后续阶段。

## 5 贡献

本文计划贡献：

1. 一门面向 LLM 辅助 RTL 生成的人类可审查 intent-layer language，并区分 human profile 与 canonical profile。
2. 一个在 RTL lowering 前检查 state、width、protocol、property、QoR 和 traceability constraints 的编译器架构。
3. 一个研究 cold-start LLM generation 的 generation-and-repair framework，而不是假设模型已经熟悉该语言。
4. 一套评测方法，不只覆盖功能正确性，也覆盖 reviewability、protocol correctness、verification collateral、QoR controllability 和 diagnostic traceability。

## 6 评测计划

实验围绕以下假设：

H1：RavelHDL 在 compact grammar 和 small example budget 下可以取得有竞争力的 cold-start generation pass rate。

H2：RavelHDL 在 ready/valid、FIFO、pipeline 和 memory tasks 上减少 direct SystemVerilog 的 protocol-specific failures。

H3：RavelHDL 通过暴露 interface、state、protocol、pipeline、property 和 QoR intent，提高 human review efficiency。

H4：RavelHDL 可能通过在 RTL lowering 前暴露 latency、II、resource 和 fmax constraints，提高 QoR objectives 的可控性；QoR 主张必须有 synthesis data。

H5：RavelHDL trace maps 比 raw generated RTL diagnostics 更能提升 debugging 和 LLM repair success。

当前 artifact 状态：`benchmarks/benchmark_v1.csv` 定义 80-task paper-facing
registry，`benchmarks/baselines.json` 定义 strong-baseline prompts 和 shared
controls，`benchmarks/ablations.json` 定义 planned ablation conditions，
`benchmarks/trace_localization.json` 定义 localization study 的 injected-error
ground truth，`benchmarks/human_review_study.json` 定义
`completed_participants=0` 的 pilot human-review protocol。这些 registry 让
评测计划可审计，但它们不是已经完成的 multi-model LLM results、
human-participant results、confusion matrices 或 synthesis-derived QoR
results。

## 7 Artifact Boundary and Non-Claims

当前 artifact 是 limited-gate compiler 和 evaluation harness。上文展示的
advanced property、pipeline、FIFO 和 QoR syntax 只有在 `examples/status.json`、
goldens 和 validation commands 将其列为 current gate 时才是当前能力。
formal-smoke evidence 不是 Yosys/SymbiYosys 形式证明；
`synthesis_qor_summary.json` 会区分真实 synthesis smoke data 和
`skipped_no_yosys`。QoR 主张必须有 synthesis data。当前 fixed-depth FIFO 和 single-stage pipeline gate 不是 full FIFO、arbitrary-depth buffering 或 automatic pipeline scheduling 支持。
生成的 paper tables 只汇总 registries 和 evidence summaries；如果没有对应
raw result artifacts，不能把它们解释为已经完成的 live LLM、human-review、
trace-localization 或 QoR experiments。

## 8 相关工作定位

Direct Verilog/SystemVerilog generation 是强 baseline，VerilogCoder 等 agent flow 已经证明工具反馈能显著改善直接 RTL 生成。CPPL 已经提出 compiler-mediated frontend，并通过 Python DSL、JSON-based IR 和 CIRCT lowering 进行静态检查。Arch 更接近完整 AI-native HDL，支持大量 first-class microarchitecture constructs。RavelHDL 的差异不在于否认这些工作，而在于研究 human-reviewable intent syntax、cold-start generatability、verification collateral、QoR feedback 和 source-to-RTL traceability 的组合。

## 9 结论

RavelHDL 的核心贡献不是创造另一门通用 HDL，也不是宣称新语言天然适合 LLM。它探索的是一套 human-reviewable intent-to-RTL 编译框架：让 LLM 生成候选意图，让人类审查关键设计选择，让编译器静态检查并确定性 lowering，让仿真、形式验证和综合反馈进入 repair loop。
