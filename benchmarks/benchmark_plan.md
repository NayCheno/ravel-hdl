# Benchmark Plan

RavelHDL benchmarks should test whether explicit intent structure improves
cold-start generation, reviewability, protocol correctness, verification
collateral, QoR controllability, and traceability. They should not only report
parse/check pass rates.

## Benchmark Matrix

| Category | Tasks | Main metric |
|---|---|---|
| Cold-start generation | comb, FSM, small sequential | parse/static/sim pass |
| Protocol correctness | ready_valid, FIFO, skid buffer, arbiter | protocol assertion pass |
| QoR controllability | pipelined arithmetic, resource sharing, memory | target satisfaction rate |
| Human review | compare SV vs RavelHDL vs JSON IR | review time / bug finding |
| Verification collateral | SVA/monitor generation | mutant detection / SVA pass |
| Traceability | injected errors | localization / repair success |

Protocol evidence writes `build/evidence/protocol_summary.json` with aggregate
`metrics.mutant_detection_rate` and `metrics.monitor_case_pass_rate` fields.
Benchmark and paper-table scripts should consume those structured fields rather
than recomputing rates from console output.

## Baselines

- direct Verilog/SystemVerilog;
- direct Chisel;
- CPPL-style structured frontend / JSON-like IR;
- Arch-style AI-native HDL baseline when a runnable baseline exists;
- raw CIRCT/MLIR textual IR;
- RavelHDL surface;
- RavelHDL canonical profile.

## Tool Flow

```text
natural language spec
  -> model output
  -> parse/check/protocol/property check
  -> SystemVerilog + SVA/monitor/trace map
  -> simulation/formal/synthesis
  -> metrics JSONL
  -> repair or human review
```

## Controls

- same model;
- same temperature;
- same prompt budget;
- same example budget;
- same repair budget;
- same simulator/synthesis flow;
- same timeout.

## Interpretation Rules

- Direct Verilog/SystemVerilog is a strong baseline because of pretraining data and mature tools.
- RavelHDL results must report cold-start conditions and repair budget.
- QoR claims require area/Fmax/latency/throughput data.
- Verification collateral and traceability are independent metrics, not implied by RTL pass.
