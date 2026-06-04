# 论文大纲

## Title

RavelHDL: A Human-Reviewable Hardware Intent Language for LLM-Assisted RTL Generation

## Abstract

提出 RavelHDL，一门面向 LLM 辅助 RTL 生成的人类可审查硬件意图语言。它不假设模型在预训练中见过该语言，而是研究低熵语法、grammar-constrained generation、compiler diagnostics、protocol/property/QoR intent 和 traceability 是否能让 LLM 生成的硬件更易审查、更易验证、更易优化和更易修复。

## 1 Introduction

- LLM 生成 RTL 的机会和问题；
- direct RTL generation 的预训练优势和隐式 intent 问题；
- cold-start 新语言不能只靠 “LLM-friendly” 口号；
- human-reviewable intent layer 的核心主张。

## 2 Motivation

- Verilog 错误模式；
- protocol、memory latency、pipeline、QoR 和 traceability 错误模式；
- Chisel/host-language 问题；
- raw MLIR/CIRCT 难生成；
- 人类 review 仍然必要。

## 3 Language Design

- surface syntax；
- core profile；
- explicit state；
- explicit drive；
- type/width discipline；
- protocol/pipeline/memory intent；
- property/QoR/traceability intent。

## 4 Compiler Implementation

- Rust workspace；
- parser；
- checker；
- diagnostics；
- SV emitter；
- MLIR/CIRCT plan。

## 5 LLM Generation Workflow

- generation prompt；
- compiler diagnostics；
- repair loop；
- canonicalization。

## 6 Evaluation

- tasks；
- baselines；
- metrics；
- ablation；
- cold-start generation；
- human reviewability study；
- protocol correctness；
- verification collateral；
- QoR controllability；
- traceability/debugging。

## 7 Related Work

- VerilogEval；
- RTLLM/OpenLLM-RTL；
- VerilogCoder；
- Chisel/FIRRTL；
- CIRCT/MLIR；
- Calyx；
- CPPL；
- Arch；
- ChatSVA；
- representation-bottleneck work。

## 8 Limitations

- current subset；
- lack of pretraining data；
- tool adoption risk；
- MLIR backend deferred；
- QoR attribution challenge；
- property/SVA/trace map still future work。

## 9 Conclusion

RavelHDL offers a compiler-mediated human-reviewable intent-to-RTL framework for LLM-assisted hardware generation.
