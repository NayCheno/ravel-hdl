# 评测计划

RavelHDL 的评测不能只看 pass@1。新版问题是：在几乎没有预训练语料的情况下，显式 intent structure 是否能抵消 Verilog/SystemVerilog 的预训练优势，并让生成结果更易审查、更易验证、QoR 更可控。

## Baselines

- direct Verilog/SystemVerilog；
- direct Chisel；
- CPPL-style structured frontend / JSON-like IR；
- Arch-style AI-native HDL baseline（如果可获得可运行基线）；
- raw CIRCT/MLIR textual IR；
- RavelHDL surface profile；
- RavelHDL canonical profile。

## Hypotheses

H1：RavelHDL 在紧凑 grammar 和少量 examples 下，可以取得有竞争力的 cold-start parse/check/sim pass rate。

H2：RavelHDL 在 ready/valid、FIFO、pipeline、memory latency 等 protocol-heavy tasks 上，比 direct SystemVerilog 减少 protocol-specific failures。

H3：RavelHDL 通过显式 interface、state、protocol、pipeline、property 和 QoR intent，提高 human review 效率。

H4：RavelHDL 通过 latency、II、resource 和 fmax 约束，让 QoR objectives 更可控；是否更好由 area/Fmax/latency/throughput 实验衡量。

H5：RavelHDL trace maps 能把仿真、断言和综合问题映射回 `.rvl` source，提高调试和 LLM repair 成功率。

## Benchmark Matrix

| Category | Tasks | Main metric |
|---|---|---|
| Cold-start generation | comb, counter, FSM, small sequential | parse/static/sim pass |
| Protocol correctness | ready_valid, FIFO, skid buffer, arbiter | protocol assertion pass |
| QoR controllability | pipelined arithmetic, resource sharing, memory | target satisfaction rate |
| Human review | compare SV vs JSON IR vs RavelHDL | review time / bug finding |
| Verification collateral | property/SVA/monitor generation | mutant detection / SVA pass |
| Traceability | injected parser/checker/sim/synth errors | localization / repair success |

## Metrics

- first-pass parse success；
- first-pass static check success；
- simulation pass；
- protocol assertion pass；
- pass@k under fixed repair budget；
- average repair iterations；
- human review time；
- review accuracy and time-to-first-bug；
- generated SVA/monitor/coverage completeness；
- protocol monitor mutant detection rate（来自 `build/evidence/protocol_summary.json` 的 `metrics.mutant_detection_rate`）；
- source localization accuracy；
- area、cell/LUT count、Fmax、latency、throughput；
- synthesis warnings and target satisfaction rate。

## Controls

- 同一模型；
- 同一 temperature；
- 同一自然语言 spec；
- 同一 prompt budget；
- 同一 example budget；
- 同一最大修复轮数；
- 同一 parser/checker/simulator/synthesis flow；
- 同一 timeout。

## Ablations

- 无 canonical profile；
- 无 grammar-constrained decoding；
- 无 width checker；
- 无 protocol primitive；
- 无 property generation；
- 无 QoR hints；
- 无 trace map CLI 暴露（库级 TraceMap 已实现于 ravel-ir）；
- 无 structured repair diagnostics；
- 无 formatter。

## Result JSONL

每次 run 输出 JSONL：

```json
{
  "task_id": "rv_pipe_001",
  "target": "ravel_core",
  "model": "model-name",
  "parse_ok": true,
  "check_ok": true,
  "sim_ok": true,
  "protocol_ok": true,
  "sva_ok": null,
  "repair_iters": 0,
  "review_time_sec": null,
  "trace_localization_ok": null,
  "area": null,
  "fmax_mhz": null,
  "latency": 2,
  "throughput": null
}
```

## Interpretation Rules

- 不能把“新语言语法更简单”直接解释为 LLM 更会生成；必须报告 cold-start example budget 和 repair budget。
- 不能只和 weak direct-Verilog prompt 比；Verilog/SystemVerilog 是强 baseline。
- QoR 改善必须由 area/Fmax/latency/throughput 数据支持。
- Property/SVA/monitor 和 traceability 必须作为独立指标，不附属于 RTL pass。
