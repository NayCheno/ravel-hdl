# RavelHDL

RavelHDL is a human-readable, LLM-generatable hardware intent language that lowers checked design intent into synthesizable RTL.

The project is organized around the following names:

```text
Project:   RavelHDL
Compiler:  ravelc
CLI:       ravel
Extension: .rvl
Repo:      ravel-hdl
```

This seed project is a revised version of the original hardware-intent-language plan. The main change is architectural:

```text
Rust = trusted compiler core
Python = LLM/evaluation harness
CIRCT/MLIR = staged backend target, not a day-one blocker
```

The goal is not to create another cosmetic HDL. The goal is to design a hardware language with:

- human-readable surface syntax;
- LLM-friendly canonical subset;
- compiler-grade static checks;
- repairable diagnostics;
- SystemVerilog emission first;
- MLIR/CIRCT lowering later;
- evaluation on correctness, repair iterations, readability, area, timing, and throughput.

## Quick start

```bash
# Requires a stable Rust toolchain.
cargo build
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv
cargo run -p ravel-cli -- ast-json examples/counter.rvl

# The package also builds both user-facing and compiler-oriented binaries.
cargo run -p ravel-cli --bin ravel -- check examples/counter.rvl
cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl
```

The included Rust compiler skeleton is intentionally small. It supports a narrow subset of RavelHDL for bootstrapping:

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

Advanced examples such as `ready_valid_pipeline.rvl` and `sync_fifo.rvl` are language-design targets. They are not yet fully implemented in the seed compiler.

## Repository structure

```text
.
├── crates/                         Rust compiler workspace
│   ├── ravel-span/                source spans
│   ├── ravel-ast/                 AST and hardware types
│   ├── ravel-parser/              minimal source parser
│   ├── ravel-check/               semantic checks
│   ├── ravel-ir/                  desugaring/canonical IR placeholder
│   ├── ravel-emit-sv/             SystemVerilog backend
│   ├── ravel-diagnostics/         diagnostic data model
│   └── ravel-cli/                 command-line driver
├── docs/                           idea, architecture, syntax, plan
├── grammar/                        EBNF and LLM core profile
├── examples/                       RavelHDL examples
├── paper/                          Chinese and English paper drafts
├── prompts/                        LLM generation and repair prompts
├── scripts/                        Python experiment harness stubs
├── benchmarks/                     benchmark plan and seed tasks
└── tests/                          testing strategy and golden output
```

## Design thesis

RavelHDL should be:

```text
more readable than JSON IR;
more constrained than Verilog;
less host-language-dependent than Chisel;
easier for LLMs than raw CIRCT/MLIR IR;
more QoR/protocol-aware than a simple syntax wrapper.
```

## Current status

This is a seed package for starting the project and paper. It contains:

- Rust workspace architecture;
- minimal compiler skeleton;
- language specification draft;
- paper draft in Chinese and English;
- related work notes;
- LLM generation contract;
- implementation and evaluation plans.

The Rust workspace is expected to pass `cargo fmt`, `cargo test`, and `cargo clippy` before publishing changes.
