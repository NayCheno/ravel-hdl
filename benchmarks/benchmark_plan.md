# Benchmark Plan

## Seed task classes

1. combinational arithmetic;
2. counter/register logic;
3. FSM;
4. arbiter;
5. ready/valid stage;
6. FIFO;
7. memory read/write;
8. pipelined multiply-add;
9. small ALU;
10. saturating arithmetic.

## Baselines

- direct Verilog;
- direct Chisel;
- raw CIRCT/MLIR textual IR;
- JSON-like structured IR;
- RavelHDL surface;
- RavelHDL core.

## Tool flow

```text
model output
  ↓
compile/check
  ↓
simulation
  ↓
synthesis
  ↓
metrics JSONL
```
