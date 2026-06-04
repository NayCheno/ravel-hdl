# RavelHDL 冷启动实验协议 v0

生成日期：2026-06-04
关联文档：`benchmarks/benchmark_plan.md`、`docs/benchmark_jsonl_schema.md`

## 实验目标

回答以下研究问题：
1. RavelHDL 相比直接 SystemVerilog 描述，LLM 生成成功率是否有差异？
2. RavelHDL 的 diagnostics-driven repair 是否比 raw SV repair 更有效？
3. 生成的代码通过外部 SV 工具（iverilog/verilator）的比例。

## 实验指标

| 指标 | 含义 | 如何计算 |
| --- | --- | --- |
| `parse_ok` | 生成文本是否被 parser 接受 | `ravel check` phase == "check" |
| `check_ok` | 生成代码是否通过语义检查 | `ravel check` ok == true |
| `emit_ok` | 是否成功生成 SV | `ravel emit-sv` returncode == 0 |
| `sv_lint_ok` | 生成 SV 是否通过外部工具 lint | verilator/iverilog exit code == 0 |
| `repair_iterations` | 修复轮数 | 成功为止或达到 max rounds |
| `source_chars` | 生成代码字符数 | len(generated_text) |
| `generated_lines` | 生成代码行数 | len(lines) |
| `model_calls` | LLM API 调用次数 | 1 + repair_iterations |

## 数据集

`benchmarks/seed_tasks.csv` 包含 15 个任务，分层如下：

| 任务层 | 数量 | Target | 示例 |
| --- | --- | --- | --- |
| cold_start | 5 ravel + 5 sv | 基础计数器/加法器/边沿检测/脉宽拉伸 | counter, saturating_add, edge_detect, pulse_stretch, simple_adder |
| protocol | 2 ravel | Ready/valid 握手 | ready_valid_pass, ready_valid_register_slice |
| memory | 1 ravel | 同步内存读取 | single_port_read |
| control | 2 ravel | 有限状态机 | fsm_3state, fsm_traffic |

## 实验模式

### No-model baseline（确定性本地验证）

```bash
uv run python scripts/run_benchmarks.py --mode check --output build/check.jsonl
uv run python scripts/analyze_results.py build/check.jsonl
```

产出：所有有 `source_path` 的 ravel target 任务的 check 结果。
用途：验证参考实现通过编译器检查，建立地面真值基线。

### Live model smoke（LLM 冷启动）

```bash
uv run python scripts/run_benchmarks.py \
  --mode live --target ravel --config config/llm_provider.toml \
  --repair-rounds 3 --output build/live_smoke.jsonl
uv run python scripts/analyze_results.py build/live_smoke.jsonl
```

产出：LLM 从 task description 生成 RavelHDL/SV，检查，可选 lint。
用途：首轮冷启动成功率测量。

### 当前限制（v0）

- 不把 live model 结果写成 CI gate。
- 不把 `model_calls` / `elapsed_ms` 作为论文性能数据。
- 不在此协议中做跨模型对比或 token-budget 消融。
- 统计结果仅作首轮证据，不宣称统计显著性。

## 验证

```bash
uv run python -m unittest tests.python.test_run_benchmarks
uv run python -m unittest tests.python.test_benchmark_jsonl_schema
```
