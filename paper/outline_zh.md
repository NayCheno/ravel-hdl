# 论文大纲

## Title

RavelHDL: A Human-Readable and LLM-Generatable Hardware Intent Language

## Abstract

提出 RavelHDL，一门介于 HDL 与 compiler IR 之间的硬件意图语言，用于提升 LLM-assisted RTL generation 的功能正确率、可修复性和人类可审查性。

## 1 Introduction

- LLM 生成 RTL 的机会和问题；
- direct RTL generation 的低可靠性；
- JSON/IR 的人类可读性问题；
- RavelHDL 的核心主张。

## 2 Motivation

- Verilog 错误模式；
- Chisel/host-language 问题；
- raw MLIR/CIRCT 难生成；
- 人类 review 仍然必要。

## 3 Language Design

- surface syntax；
- core profile；
- explicit state；
- explicit drive；
- type/width discipline；
- protocol/pipeline/memory intent。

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
- human readability study。

## 7 Related Work

- VerilogEval；
- RTLLM/OpenLLM-RTL；
- VerilogCoder；
- Chisel/FIRRTL；
- CIRCT/MLIR；
- Calyx；
- CPPL。

## 8 Limitations

- current subset；
- complex SoC not targeted；
- MLIR backend deferred；
- QoR attribution challenge。

## 9 Conclusion

RavelHDL offers a compiler-mediated middle ground between human HDL and machine IR for LLM-assisted hardware generation.
