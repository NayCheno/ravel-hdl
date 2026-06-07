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

`benchmarks/suites.json` defines named suites. `benchmark_v1` currently points
to `benchmarks/benchmark_v1.csv`, an 80-task registry across comb arithmetic,
sequential control, ready/valid protocol, FIFO/buffer, pipeline latency,
memory accumulator, arbiter fairness, and QoR-constrained task families, with
at least 10 rows per family. Each row records a natural-language spec, target
language, oracle class, canonical check command, difficulty, and
protocol/QoR/property/trace flags.

Protocol evidence writes `build/evidence/protocol_summary.json` with aggregate
`metrics.mutant_detection_rate` and `metrics.monitor_case_pass_rate` fields.
Benchmark and paper-table scripts should consume those structured fields rather
than recomputing rates from console output.

`benchmarks/trace_localization.json` defines injected-error localization cases
with ground-truth Ravel source locations. It currently covers parser, checker,
protocol, simulation, and synthesis/QoR feedback stages and is intended to
drive future confusion-matrix and repair-iteration studies.

`benchmarks/human_review_study.json` defines the pilot human-review protocol
for comparing SystemVerilog, RavelHDL, and structured IR review tasks. It
records study arms, experience controls, metrics, seeded bug fixtures, and
ground-truth source locations; it is protocol metadata only and currently has
zero completed participants.

`scripts/llm_repair_loop.py` can accept optional `synthesis_feedback` payloads
in replay and live repair tasks. The harness compresses synthesis status,
selected QoR metrics, warnings, and a bounded diagnostic excerpt into the
repair prompt. This is a feedback schema and prompt plumbing layer; it is not
yet evidence that QoR improves without completed synthesis-backed experiments.

The same repair harness can accept optional `trace_feedback` payloads derived
from the trace-localization registry or a future simulator/formal/synthesis
runner. It compresses the localized Ravel source location, generated-artifact
location, expected signal, and trace artifacts into the prompt. This supports
trace-localized repair experiments without claiming that the confusion matrix
or repair-iteration study has already been run.

Replay and live repair tasks may also carry optional `verification_feedback`
payloads for lint, simulator, protocol-monitor, or formal runner output. The
harness compresses stage status, tool name, signals, artifacts, and a bounded
diagnostic excerpt into the prompt. This is runner feedback plumbing; it does
not imply that a full simulator/formal campaign has been executed.

## Baselines

`benchmarks/baselines.json` defines the paper-facing baseline registry and the
shared controls that must stay equal across compared runs: model, temperature,
natural-language spec, prompt budget, example budget, repair budget, and
timeout.

Current quantitative baseline candidates:

- direct Verilog/SystemVerilog;
- RavelHDL surface profile;
- RavelHDL canonical profile.

Prompt-open baselines that remain qualitative or future quantitative entries
until their toolchains are pinned:

- CPPL/Arch-style structured frontend;
- JSON-like structured IR;
- direct Chisel;
- raw CIRCT/MLIR textual IR.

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
