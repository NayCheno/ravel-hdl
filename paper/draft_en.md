# RavelHDL: A Human-Reviewable Hardware Intent Language for LLM-Assisted RTL Generation

## Abstract

Large language models can already generate Verilog/SystemVerilog, but direct RTL generation leaves protocol behavior, microarchitectural choices, verification collateral, QoR intent, and source traceability implicit in low-level code. This paper proposes RavelHDL, a human-reviewable hardware intent language for LLM-assisted RTL generation. RavelHDL does not rely on pretraining familiarity; instead, it defines LLM-friendliness as low syntactic entropy, grammar-constrained generation, compiler-checkable structure, semantic diagnostics, and short repair paths. Before deterministic lowering to synthesizable RTL, RavelHDL makes interfaces, state, protocols, pipelines, memory timing, properties, QoR hints, and traceability explicit. A Rust compiler lowers the current supported subset into SystemVerilog, selected SystemVerilog Assertions, monitor skeleton artifacts, and trace maps. We evaluate RavelHDL against direct SystemVerilog and structured-IR baselines on cold-start generation, human reviewability, protocol correctness, verification collateral, QoR controllability, and source-level debugging.

## 1 Introduction

LLM-assisted code generation is now common, and direct Verilog/SystemVerilog generation is improving quickly. Verilog remains a strong target because it has extensive pretraining data, mature tooling, and an established engineering workflow. However, direct RTL generation often hides design intent inside low-level code: ready/valid backpressure, valid/data alignment, FIFO full/empty behavior, memory read latency, pipeline stalls, arbitration fairness, resource binding, verification intent, and timing goals are reconstructed after generation rather than checked before lowering.

RavelHDL explores a different point in the design space. It introduces a source-level intent layer that an LLM can generate under a compact grammar and canonical profile, that a human can review at the level of interfaces and contracts, and that a compiler can statically check before deterministic lowering to RTL, assertions, monitors, and trace maps.

The central research question is not whether a new language is automatically easier for LLMs. It is whether explicit intent structure can make LLM-generated hardware easier to review, verify, optimize, and repair despite little or no language-specific pretraining data.

## 2 Language Design

RavelHDL separates module interfaces, state, combinational definitions, sequential updates, output drives, protocol contracts, properties, QoR intent, and traceability metadata. The current seed compiler starts with a small executable subset:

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

Future protocol, property, and QoR constructs make intent explicit before RTL expansion:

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

These advanced constructs are design targets unless the parser, checker, emitter, and validation gates support them.

## 3 Compiler Architecture

The trusted compiler core is written in Rust. It owns spans, AST definitions, parsing, semantic checks, diagnostics, formatting, a canonical IR placeholder, and SystemVerilog emission. Python is kept outside the trusted compiler boundary and used for prompting, repair-loop orchestration, benchmarks, synthesis-report parsing, and result analysis.

The MVP emits SystemVerilog directly for controllability and rapid evaluation. Later versions can lower to textual MLIR/CIRCT or integrate through MLIR/CIRCT APIs to reuse existing hardware compiler infrastructure.

## 4 Contributions

This paper makes four contributions:

1. A human-reviewable intent-layer language for LLM-assisted RTL generation, with separate human and canonical profiles.
2. A compiler architecture that checks state, width, protocol, property, QoR, and traceability constraints before lowering to RTL.
3. A generation-and-repair framework that studies cold-start LLM generation rather than assuming pretraining familiarity.
4. An evaluation methodology covering not only functional correctness, but also reviewability, protocol correctness, verification collateral, QoR controllability, and diagnostic traceability.

## 5 Evaluation Plan

We evaluate the following hypotheses:

H1: RavelHDL can achieve competitive cold-start generation pass rates under a compact grammar and small example budget.

H2: RavelHDL reduces protocol-specific failures compared with direct SystemVerilog on ready/valid, FIFO, pipeline, and memory tasks.

H3: RavelHDL improves human review efficiency by exposing interface, state, protocol, pipeline, property, and QoR intent.

H4: RavelHDL may make QoR objectives more controllable by exposing latency, II, resource, and fmax constraints before RTL lowering, but QoR claims require synthesis data.

H5: RavelHDL trace maps improve debugging and LLM repair success compared with raw generated RTL diagnostics.

Current artifact status: `benchmarks/benchmark_v1.csv` defines an 80-task
paper-facing registry, `benchmarks/baselines.json` defines strong-baseline
prompts and shared controls, `benchmarks/ablations.json` defines the planned
ablation conditions, `benchmarks/trace_localization.json` defines injected-error
ground truth for localization studies, and `benchmarks/human_review_study.json`
defines a pilot human-review protocol with zero completed participants. These
registries make the planned evaluation auditable, but they are not completed
multi-model LLM results, human-participant results, confusion matrices, or
synthesis-derived QoR results.

## 6 Artifact Boundary and Non-Claims

The current artifact is a limited-gate compiler and evaluation harness. Advanced
property, pipeline, FIFO, and QoR syntax shown above is a design target unless
`examples/status.json`, goldens, and validation commands classify it as current.
The formal-smoke evidence is not a Yosys/SymbiYosys proof. The
`synthesis_qor_summary.json` artifact distinguishes real synthesis smoke data
from `skipped_no_yosys`; QoR claims require synthesis data. The current
fixed-depth FIFO and single-stage pipeline gates are not full FIFO,
arbitrary-depth buffering, or automatic pipeline scheduling support.
Generated paper tables summarize registries and evidence summaries; they must
not be interpreted as completed live LLM, human-review, trace-localization, or
QoR experiments without corresponding raw result artifacts.

## 7 Related Work Positioning

Direct RTL generation and VerilogCoder-style agent flows repair low-level RTL after generation. CPPL emphasizes compiler-visible structure through a Python DSL and JSON-based IR. Arch is positioned as a full AI-native HDL for microarchitecture specification. RavelHDL instead studies a human-reviewable intent layer for LLM-assisted RTL generation, with an explicit focus on cold-start generatability, human review, verification collateral, QoR feedback, and source-to-RTL traceability.

## 8 Conclusion

RavelHDL is not a drop-in replacement for SystemVerilog and does not claim that a new language automatically improves LLM generation. It is a compiler-mediated intent-to-RTL framework for making LLM-generated hardware more reviewable, verifiable, QoR-controllable, traceable, and repairable.
