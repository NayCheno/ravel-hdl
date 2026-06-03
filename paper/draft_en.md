# RavelHDL: A Human-Readable and LLM-Generatable Hardware Intent Language

## Abstract

Large language models have shown promise in RTL generation, but direct Verilog/SystemVerilog generation remains difficult to validate, repair, and optimize. Structured JSON-like intermediate representations are easier for models and compilers, but they are less suitable for human review. This paper proposes RavelHDL, a human-readable and LLM-generatable hardware intent language. RavelHDL introduces explicit interfaces, explicit state, explicit output drives, disciplined sequential updates, static checks, repairable diagnostics, and future protocol/pipeline/QoR primitives. We implement a seed compiler architecture in Rust and use Python only for LLM orchestration and evaluation. The proposed workflow treats LLM output as untrusted candidate source and moves trust into parsing, checking, canonicalization, emission, simulation, and synthesis feedback.

## 1 Introduction

LLM-assisted code generation is now common in software development. Hardware design, however, requires stronger guarantees than syntactic plausibility. An RTL module must satisfy timing, width, reset, state-update, interface, handshake, and synthesis constraints. Existing hardware languages were not designed as LLM targets. Verilog has many historically accumulated constructs and ambiguous coding styles. Chisel improves generator expressiveness but mixes host-language semantics with hardware semantics. Raw compiler IRs such as MLIR/CIRCT are powerful but difficult for LLMs and humans to write directly.

RavelHDL explores a middle ground: a source language that remains readable to hardware engineers while exposing enough structure for compiler checks and deterministic lowering.

## 2 Language Design

RavelHDL separates module interfaces, registers, combinational definitions, sequential updates, and output drives. The language uses a compact brace-based syntax:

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

The key design rule is that readability and model-friendliness are not treated as opposites. Humans may use surface syntax, while LLMs are instructed to generate a canonical core profile.

## 3 Compiler Architecture

The compiler core is written in Rust. The workspace includes crates for spans, AST, parsing, semantic checking, canonical IR, SystemVerilog emission, diagnostics, and CLI integration. Python is intentionally kept outside the trusted compiler boundary and used for LLM prompting, repair loops, benchmark orchestration, and result analysis.

## 4 Evaluation Plan

We will compare RavelHDL against direct Verilog, direct Chisel, raw MLIR/CIRCT textual IR, and JSON-like structured IR. Metrics include parse success, check success, simulation success, repair iterations, human readability, area, Fmax, latency, and throughput.

## 5 Conclusion

RavelHDL is not a replacement for expert RTL design. It is a compiler-mediated interface for LLM-assisted hardware generation. Its central claim is that a readable but constrained language can improve both machine generation reliability and human reviewability.
