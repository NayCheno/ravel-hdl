# 评测计划

## RQ1：RavelHDL 是否提高 LLM 生成成功率？

对比：

- direct Verilog；
- direct Chisel；
- direct raw CIRCT/MLIR textual IR；
- JSON-like structured IR；
- RavelHDL surface；
- RavelHDL core profile。

指标：

- parse pass@1；
- static check pass@1；
- simulation pass@1；
- pass@k；
- average repair iterations。

## RQ2：RavelHDL 是否保留人类可读性？

方法：

- 给人类 reviewer 展示同一设计的 Verilog、JSON IR、RavelHDL；
- 记录错误定位时间；
- 记录主观可读性评分；
- 记录 review comments 数量。

指标：

- time-to-first-bug；
- review accuracy；
- readability score；
- preferred representation。

## RQ3：RavelHDL 是否改善 QoR 可控性？

任务：

- counters/FSM；
- arbiters；
- FIFO；
- ready/valid pipeline；
- small ALU；
- multiply-add pipeline；
- memory accumulator。

指标：

- area；
- LUT/cell count；
- Fmax；
- latency；
- throughput；
- synthesis warnings。

## RQ4：哪些语言特性最有用？

Ablation：

- 无 canonical profile；
- 无 width checker；
- 无 protocol primitive；
- 无 repair diagnostics；
- 无 QoR hints；
- 无 formatter。

## 实验控制变量

- 同一模型；
- 同一 temperature；
- 同一自然语言 spec；
- 同一最大修复轮数；
- 同一仿真工具；
- 同一综合 flow；
- 同一 timeout。

## 结果格式

每次 run 输出 JSONL：

```json
{
  "task_id": "counter_001",
  "target": "ravel_core",
  "model": "model-name",
  "parse_ok": true,
  "check_ok": true,
  "sim_ok": true,
  "repair_iters": 0,
  "area": null,
  "fmax_mhz": null
}
```
