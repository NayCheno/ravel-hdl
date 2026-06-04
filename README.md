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
cargo run -p ravel-cli -- format examples/counter.rvl

# The package also builds both user-facing and compiler-oriented binaries.
cargo run -p ravel-cli --bin ravel -- check examples/counter.rvl
cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl
```

On Windows, the recommended baseline is Docker Desktop with the Ubuntu 24.04
development image:

```powershell
docker build -t ravel-hdl-dev:ubuntu24.04 .
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04 make validate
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

`examples/ready_valid_pass.rvl` is a limited ready/valid passthrough gate, and
`examples/ready_valid_fire.rvl` covers the `.fire` RHS helper only.
`examples/saturating_add.rvl` covers the current limited expression and
SystemVerilog lowering slice.
`examples/ready_valid_when.rvl` covers a one-level sequential `when` guard.
`examples/ready_valid_register_slice.rvl` covers a single-entry ready/valid
registered buffer using canonical single-assignment next-state logic; it is not
a FIFO or pipeline scheduling gate.
`examples/ready_valid_two_slot_buffer.rvl` covers a two-slot ready/valid
registered buffer using explicit registers and canonical next-state logic; it is
not a memory-backed or full FIFO gate.
`examples/seq_when_else.rvl` covers the one-level sequential `when/else` slice.
`examples/seq_when_else_memory.rvl` covers core-style sync memory read/write
inside mutually exclusive `when/else` branches.
`examples/seq_else_if.rvl` covers sequential `else if` parser sugar; the
formatter canonicalizes it as nested `else { when ... }` source.
`examples/nested_seq_when.rvl` and `examples/deep_nested_seq_when.rvl` cover
nested sequential `when` ordinary register assignment, and
`examples/nested_sync_memory.rvl` covers core-style sync memory read/write
inside nested guards.
`examples/fsm_minimal.rvl` is a minimal enum-state FSM gate with sequential
`match` lowering, and `examples/fsm_memory.rvl` covers sync memory read/write
operations inside match branches. `examples/fsm_memory_guarded.rvl` covers
branch-local `when` guards around those memory operations; larger
arbiter/control examples remain design targets.
`examples/single_port_mem.rvl` is a limited single-port sync memory gate,
`examples/guarded_sync_memory.rvl` covers sync memory operations inside a
one-level guard, and `examples/seq_when_else_memory.rvl` covers the
corresponding `when/else` branch form. Memory method-call syntax remains
outside the current gate.
Advanced examples such as `fsm_arbiter.rvl`, `ready_valid_pipeline.rvl`,
`sync_fifo.rvl`, and `memory_accumulator.rvl` are language-design targets and
are not yet fully implemented in the seed compiler; `sync_fifo.rvl` remains
advanced even though smaller registered-buffer gates now exist.
Top-level example support status is tracked in `examples/status.json`;
`examples/invalid/` contains diagnostics fixtures rather than feature-support
examples.

## Repository structure

```text
.
├── crates/                         Rust compiler workspace
│   ├── ravel-span/                source spans
│   ├── ravel-ast/                 AST and hardware types
│   ├── ravel-parser/              minimal source parser
│   ├── ravel-check/               semantic checks
│   ├── ravel-ir/                  desugaring/canonical IR placeholder
│   ├── ravel-format/              canonical source formatter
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

The Phase 0 / v0.1 MVP is frozen to the counter-class compiler subset in
`PROJECT_MANIFEST.json` and `docs/04_implementation_plan_rust_zh.md`. See
`docs/project_status_zh.md` for the current support matrix, Docker workflow,
and open-source readiness checklist.

The workspace is expected to pass `make validate` before publishing changes.
