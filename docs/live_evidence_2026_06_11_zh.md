# 2026-06-11 Live Evidence Log

本文记录 2026-06-11 在本地工作树实际执行的 live LLM、LLM-as-reviewer、
trace localization 和 release artifact 证据。它是一次受控 pilot 记录，不是
完整 CCF-A 主会实验结果。

## 环境与边界

- 工作树：`D:/Code/research/ravel-hdl`
- 日期：2026-06-11
- provider：OpenCode Go OpenAI-compatible endpoint，配置从
  `config/llm_provider.toml` 读取；本文不记录 API key。
- proxy：通过环境变量使用本机代理，`--proxy-url system`。
- claim boundary：以下 live evidence 只能支持 pilot / artifact readiness，不支持
  “RavelHDL 已优于 direct SystemVerilog” 或 “human review superiority”。

## Release Gate

已运行：

```powershell
make release-check
make artifact
```

结果：

- `make release-check`：退出码 0。
- `make artifact`：退出码 0。
- 主机 PATH 中 `iverilog` / `verilator` 仍缺失，release gate 中 `sv-lint`
  分支按脚本规则 skipped；不能写成 42/42 Icarus/Verilator lint pass。
- `make artifact` 生成的 release bundle 已包含此前 live sim smoke artifact。

已核对 release bundle 内的 live sim artifact：

```text
build/release_artifacts/build/benchmarks/live_live_sim_deepseek_v4_flash_1row_20260611_manifest.json
build/release_artifacts/build/benchmarks/live_live_sim_deepseek_v4_flash_1row_20260611_paired_summary.json
build/release_artifacts/build/benchmarks/live_live_sim_deepseek_v4_flash_1row_20260611_ravel_canonical.jsonl
build/release_artifacts/build/benchmarks/live_live_sim_deepseek_v4_flash_1row_20260611_direct_systemverilog.jsonl
build/release_artifacts/build/benchmarks/live_live_sim_deepseek_v4_flash_1row_20260611_comparison.json
```

该 1-row paired live sim pilot 的 manifest `acceptance.all_ok=true`，
`shared_controls.sim="icarus"`；两条 raw JSONL 行均为 `sim_tool="icarus"`、
`sim_ok=true`、`sim_status="pass"`。这只证明 `comb_001` 的 paired pilot
可经参考 testbench 跑通，不证明完整 benchmark 或 lint/formal/QoR 通过。

## LLM-as-Reviewer Pilot

首次使用 `deepseek-v4-flash` 运行 15 行 reviewer pilot：

```powershell
uv run --extra live python scripts/llm_review_pilot.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --temperature 0.0 `
  --max-tokens 512 `
  --artifact-char-limit 6000 `
  --out-jsonl build/evidence/llm_review_pilot_deepseek_v4_flash_20260611.jsonl `
  --summary build/evidence/llm_review_pilot_deepseek_v4_flash_20260611_summary.json
```

结果：退出码 1，15/15 行 `runner_failed`。失败原因是该模型在这个 JSON
reviewer prompt 下把 completion token budget 全部用于 reasoning tokens，最终
返回空 content。该运行只作为 provider/model failure evidence，不能计入 reviewer
指标。

改用同一 OpenCode Go endpoint 的 `mimo-v2.5`，先做 1 行探测，再运行完整
5 task x 3 arm reviewer pilot：

```powershell
uv run --extra live python scripts/llm_review_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 6000 `
  --out-jsonl build/evidence/llm_review_pilot_mimo_v2_5_20260611_1024.jsonl `
  --summary build/evidence/llm_review_pilot_mimo_v2_5_20260611_1024_summary.json
```

结果：

- 15 行 reviewer result，`row_status_counts={"review_scored": 15}`。
- `runner_failed_count=0`，`all_ok=true`。
- `completed_participants=0`，`completed_llm_reviewers=1`。
- claim boundary：LLM reviewer rows are automation evidence and do not count as
  human participant evidence.

Summary 中的 pilot 指标：

| Arm | Rows | Bug accuracy | Median review time |
| --- | ---: | ---: | ---: |
| `systemverilog` | 5 | 1.0 | 3.935s |
| `ravelhdl` | 5 | 1.0 | 3.270s |
| `structured_ir` | 5 | 0.4 | 3.329s |

这些指标只说明一个 LLM reviewer、一个模型、一个固定 prompt 下的自动评审
pilot；不能替代 `benchmarks/human_review_study.json` 中要求的 8-12 名人类参与者。

## Trace Localization Pilot

运行 7-case trace localization pilot，包含 compiler check JSON：

```powershell
uv run --extra live python scripts/llm_trace_localization_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --condition trace_feedback_with_check_json `
  --include-check-json `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 5000 `
  --trace-char-limit 5000 `
  --out-jsonl build/evidence/llm_trace_localization_pilot_mimo_v2_5_20260611.jsonl `
  --summary build/evidence/llm_trace_localization_pilot_mimo_v2_5_20260611_summary.json
```

结果：

- 7 行 prediction result，`row_status_counts={"prediction_scored": 7}`。
- `runner_failed_count=0`，`all_ok=true`。
- `top1_accuracy=0.42857142857142855`。
- `top3_accuracy=0.42857142857142855`。
- `mean_reciprocal_rank=0.42857142857142855`。
- `repair_pass_rate=null`，`median_repair_iters=null`，因为本次只做定位预测，
  没有执行 repair ablation。
- claim boundary：LLM localization rows are bounded automation evidence and do
  not constitute a completed trace-localization study.

### Trace / No-Trace Ablation

随后新增 `--exclude-trace-artifacts` 控制，重跑一组可由 raw JSONL 证明反馈通道的
trace/no-trace 对照。两组均保留 `--include-check-json`，只改变 registry 中
`trace_artifacts` 是否进入 prompt。

Trace+check 条件：

```powershell
uv run --extra live python scripts/llm_trace_localization_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --condition trace_feedback_with_check_json `
  --include-check-json `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 5000 `
  --trace-char-limit 5000 `
  --out-jsonl build/evidence/llm_trace_localization_pilot_mimo_v2_5_trace_20260611.jsonl `
  --summary build/evidence/llm_trace_localization_pilot_mimo_v2_5_trace_20260611_summary.json
```

No-trace+check 条件：

```powershell
uv run --extra live python scripts/llm_trace_localization_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --condition no_trace_feedback_with_check_json `
  --include-check-json `
  --exclude-trace-artifacts `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 5000 `
  --trace-char-limit 5000 `
  --out-jsonl build/evidence/llm_trace_localization_pilot_mimo_v2_5_no_trace_20260611.jsonl `
  --summary build/evidence/llm_trace_localization_pilot_mimo_v2_5_no_trace_20260611_summary.json
```

结果：

| Condition | Rows | Runner failures | Trace in prompt | Check JSON in prompt | Top-1 | Top-3 | MRR |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| `trace_feedback_with_check_json` | 7 | 0 | true | true | 0.7142857142857143 | 0.7142857142857143 | 0.7142857142857143 |
| `no_trace_feedback_with_check_json` | 7 | 0 | false | true | 0.5714285714285714 | 0.5714285714285714 | 0.5714285714285714 |

两组 raw JSONL 行分别记录 `trace_artifacts_in_prompt=true/false` 和
`check_json_in_prompt=true`。这是一个 7-case、单模型、单 seed 的定位 ablation
pilot；它支持“已有可复现 trace/no-trace 自动定位证据”的工程进展，但仍不足以满足
P5 的完整验收，因为本轮没有执行 repair loop，也没有统计 token cost 或多模型置信区间。

## Live LLM Repair Pilot

运行默认 3 个 repair fixtures，模型使用同一 OpenCode Go endpoint 的 `mimo-v2.5`，
repair budget 为 `--max-iters 3`。该命令在 `scripts/live_repair_artifacts.py`
已记录 row-level `max_iters` 后重跑，以下结果以最终 JSONL/summary 为准。

```powershell
uv run --extra live python scripts/live_repair_artifacts.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --max-iters 3 `
  --out-jsonl build/evidence/live_repair_mimo_v2_5_20260611.jsonl `
  --summary build/evidence/live_repair_mimo_v2_5_20260611_summary.json `
  --workdir build/repair/live_mimo_v2_5_20260611
```

结果：

- 3 个 repair attempts，`status_counts={"repair_failed": 2, "repair_pass": 1}`。
- `runner_failed_count=0`，`all_ok=true`；这里 `all_ok` 只表示 provider/runner
  没失败，不表示修复全通过。
- `repair_pass_rate=0.3333`。
- `mean_repair_iters=2.33`。
- `clients=["openai"]`，`requested_clients=["openai"]`，`proxy_modes=["system"]`。

逐项结果：

| Task | Status | Repair iters | Max iters | Final diagnostics |
| --- | --- | ---: | ---: | --- |
| `missing_drive_replay` | `repair_pass` | 1 | 3 | `[]` |
| `repair-pipeline-missing-ready-drive` | `repair_failed` | 3 | 3 | `["RVL0620", "RVL0620"]` |
| `repair-fifo-read-target-not-reg` | `repair_failed` | 3 | 3 | `["RVL0305", "RVL0305", "RVL0305"]` |

产物：

```text
build/evidence/live_repair_mimo_v2_5_20260611.jsonl
build/evidence/live_repair_mimo_v2_5_20260611_summary.json
build/repair/live_mimo_v2_5_20260611/
```

这是 live repair pilot evidence；它说明真实 provider 路径和 repair artifact
记录可运行，但当前模型/fixture 组合只修复 1/3，不能作为 repair superiority claim。

## 与 CCF-A 下一步验收标准的关系

| 项 | 本次进展 | 是否满足完整验收 |
| --- | --- | --- |
| P1 clean/release evidence | 本机 `make release-check`、`make artifact` 通过；release bundle 含 live sim artifact | 部分满足；未运行 clean Docker |
| P2 behavior evidence | 1-row live paired sim `sim_ok=true` | 不满足；不是 42 gate category-level functional smoke |
| P4 real LLM benchmark | 已有 1-row paired live sim pilot 和 3-fixture live repair pilot | 不满足；不是 full benchmark_v1、多模型、pass@k |
| P5 trace localization | 7-case trace/no-trace LLM localization pilot 有 top1/top3/MRR | 部分满足；未做 repair ablation/token-cost/多模型对照 |
| P6 human review | 15-row LLM-as-reviewer pilot | 不满足；LLM reviewer 不计入 human participants |
| P8 QoR/formal | 本次未新增 QoR/formal 运行 | 不满足 |

下一轮优先级：

1. 将 `mimo-v2.5`、`deepseek-v4-flash` 和至少一个第三模型纳入 controlled
   `benchmark_v1` paired live campaign，小批量扩展到 5-10 tasks。
2. 对 trace localization 增加 `no_trace_feedback` 条件，形成 trace/no-trace
   ablation summary。
3. 在 reviewer pilot 中增加第二个 LLM reviewer 模型，并报告模型间一致性。
4. 在有 Docker 环境时运行 `make docker-release-check` 和 `make docker-artifact`，
   归档 stdout/stderr。
