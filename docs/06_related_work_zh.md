# 相关工作笔记

## Direct Verilog / SystemVerilog Generation

Verilog/SystemVerilog 是当前 LLM 硬件生成的强 baseline：预训练语料多，工具链成熟，工程师熟悉。VerilogEval、RTLLM、OpenLLM-RTL 等 benchmark 表明 spec-to-RTL 生成已经是活跃研究问题，也提供了 RavelHDL 不应回避的对照任务。

VerilogCoder 等 agent-based flow 进一步说明，直接 Verilog 生成可以通过 parser、simulator、waveform tracing 和 repair loop 显著提升结果。RavelHDL 不应声称 direct RTL flow 没有工具反馈；差异在于：

```text
Direct RTL flows repair low-level RTL after generation.
RavelHDL moves many checks earlier, at the intent level: protocol contracts, memory timing, pipeline latency, properties, and QoR hints.
```

## CPPL

CPPL 是最接近的相关工作之一。它把 LLM hardware generation 转化为 statically checkable frontend problem，使用 Python frontend DSL 和 JSON-based circuit IR，compiler 负责 width inference、IR validation、hierarchy/port binding checks，并 lowering 到 CIRCT 生成 synthesizable Verilog。

RavelHDL 不能声称 CPPL 缺少 compiler checking。差异应表述为：

```text
CPPL emphasizes compiler-visible structure through a Python DSL and JSON-based IR.
RavelHDL emphasizes human-reviewable intent syntax plus explicit protocol, verification, QoR, and traceability contracts.
```

具体差异维度：

1. 人类可审查 surface syntax；
2. LLM canonical profile 与 cold-start generation 评测；
3. protocol / QoR / property / traceability 作为核心主张；
4. human review 和 design-space exploration 作为评测维度。

## Arch

Arch 是最接近“AI-native HDL”的工作之一，从 first principles 设计 AI-native HDL，支持 pipelines、FSMs、FIFOs、arbiters、register files、bus handshakes、CDC 等 first-class constructs，并强调 AI-generatability contract。

RavelHDL 不能写成“第一个 AI-native HDL”。更准确的差异化是：

```text
Arch is positioned as a full AI-native HDL for micro-architecture specification.
RavelHDL is positioned as a human-reviewable intent layer for LLM-assisted RTL generation, with an explicit research focus on cold-start generatability, human review, verification collateral, QoR feedback, and source-to-RTL traceability.
```

本文应研究的是：即使语言本身几乎没有预训练数据，intent-layer representation 是否能提升 reviewability、verification integration 和 QoR controllability。

## CIRCT / MLIR

CIRCT/MLIR 是 RavelHDL 后端方向，不是 MVP 的 day-one 依赖。推荐叙事：

```text
The MVP emits SystemVerilog directly for controllability and rapid evaluation. Later versions lower to textual MLIR/CIRCT or integrate through MLIR/CIRCT APIs to reuse existing hardware compiler infrastructure.
```

RavelHDL 不让 LLM 直接写 raw MLIR，而是用人类可审查 source syntax 作为前端，由 compiler deterministic lowering 到 RTL 或硬件 compiler infrastructure。

## Calyx

Calyx 证明了结构/控制分离和硬件 compiler IR 的价值，尤其是 structural intent、control scheduling、lowering to synthesizable hardware 和 accelerator-oriented optimization。

区别应表述为：

```text
Calyx is a compiler IR/infrastructure for accelerator generators.
RavelHDL is a source-level, human-reviewable LLM target language for intent-to-RTL generation.
```

## Chisel / FIRRTL

Chisel 证明高级硬件构造语言和 host-language embedding 能显著提升生成能力与复用能力。但作为 LLM target，Chisel 也要求模型同时处理 Scala host semantics、硬件 semantics 和 generator style。RavelHDL 借鉴强类型和 lowering 思想，但刻意限制 host-language freedom，让默认生成形态更接近 grammar-constrained source。

## Verification-Focused LLM Work

ChatSVA 和其他 LLM-assisted circuit verification 工作关注从自然语言或已有 RTL 生成 SVA/assertions。它们说明验证制品本身也是硬件设计成本的重要部分。

RavelHDL 的差异是：

```text
Existing work often generates assertions from natural language or RTL after the design exists.
RavelHDL embeds properties and protocol contracts into the design intent, allowing assertions/monitors/coverage to be derived during lowering.
```

## Representation Bottleneck

Representation-bottleneck 类工作强调：硬件生成中目标表示的选择可能比模型选择更重要。Verilog 的强势来自预训练数据和工具生态；RavelHDL 的研究价值在于检验低熵、可约束、可诊断、可追踪的意图表示，是否能在 cold-start 条件下抵消预训练语料劣势。
