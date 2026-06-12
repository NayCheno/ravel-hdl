# CCF-A Readiness Evidence Status

更新时间：2026-06-12。

本文档把 `D:/Download/ravel_hdl_ccf_a_review.md` 的 P0-P8 下一步计划映射到仓库中的可执行命令和机器可读产物。目标是让论文主张、实验状态和 artifact 边界可审查，而不是把 pilot 或 smoke 证据写成完成态主会结果。

## 关键缺口

当前最关键的 CCF-A 缺口仍是实证强度，而不是仓库组织：

1. P4 真实 live benchmark 仍需扩展到完整 `benchmark_v1` paired coverage、多模型和重复 seed。
2. P5 trace localization / repair ablation 已有 registry、summary 和 pilot 入口，但需要更大规模 paired trace/no-trace repair 数据。
3. P6 已改为 LLM-review surrogate gate：至少 3 个完整 LLM reviewer、零 runner failure、pairwise agreement 可替代当前真人研究交付项；但不能写 human-review superiority claim。
4. P3/P8 只能按实际工具结果声明：Docker Yosys bounded SAT 与 mutant-fail 可作为 bounded external formal gate，但不是 unbounded formal proof；Docker Yosys synthesis smoke 有 cell/wire metrics，但不是 QoR improvement claim。

## 新增机器账本

```bash
make ccf-a-readiness-report
```

该命令生成：

| 产物 | 说明 |
|---|---|
| `build/evidence/ccfa_readiness_report.jsonl` | P0-P8 每个 workstream 一行，含 artifact path、validation command、acceptance status |
| `build/evidence/ccfa_readiness_report.json` | 汇总状态、critical gaps、provider/config 脱敏元数据和 claim boundary |

账本只汇总现有产物；默认不调用 live provider，也不运行 Docker。Makefile 入口会把 P0 claim-check 的实际命令结果写入账本：

```bash
uv run python scripts/ccfa_readiness_report.py --run-claim-check
```

## Provider 边界

`config/llm_provider.toml` 是本地 live LLM 配置文件，已被 `.gitignore` 和 `.dockerignore` 排除。任何报告只允许记录 `base_url`、`model`、`client`、`api_key_configured=true/false`，不得记录真实 API key。

OpenCode Go 的 chat completions endpoint 当前用于本仓库 Python harness：

```toml
[provider]
base_url = "https://opencode.ai/zen/go/v1/chat/completions"
model = "deepseek-v4-flash"
client = "urllib"
```

当前 stdlib/OpenAI-compatible Python client 只覆盖 chat-completions endpoint 模型，例如 `glm-5.1`、`glm-5`、`kimi-k2.5`、`kimi-k2.6`、`deepseek-v4-pro`、`deepseek-v4-flash`、`mimo-v2.5` 和 `mimo-v2.5-pro`。OpenCode Go 中使用 `/messages` endpoint 的模型需要单独 adapter 后才能纳入同一 live benchmark harness。

## P0-P8 验收映射

| 阶段 | 当前仓库入口 | 主要 artifact | 完成态判断 |
|---|---|---|---|
| P0 claim-boundary/docs consistency | `make claim-check`; `make ccf-a-readiness-report` | `build/evidence/ccfa_readiness_report.*` | claim-check 通过，paper/README/release docs 不把 plan、registry、smoke 写成 result |
| P1 clean Docker reproducibility | `make docker-release-check`; `make docker-artifact`; `make docker-release-evidence` | `build/evidence/docker_release_evidence_summary.json`; `build/release_artifacts/MANIFEST.json` | clean Docker gate 和 artifact gate 退出码为 0，日志归档 |
| P2 behavior evidence | `make evidence`; `make protocol-evidence`; `make behavior-evidence-summary` | `build/evidence/summary.json`; `build/evidence/protocol_summary.json`; `build/evidence/behavior_evidence_summary.json` | lint/sim/protocol/mutant/category evidence 均有 summary 且 acceptance 为真 |
| P3 formal evidence | `make formal-smoke`; `make docker-formal-yosys-sat-smoke`; `make docker-formal-yosys-mutant-smoke` | `build/evidence/formal_summary.json`; `build/evidence/formal_yosys*_summary.json`; `build/evidence/formal_yosys_mutants*_summary.json` | bounded external formal gate 需要 >=4 类 property 的 Docker Yosys SAT 通过和 negative-control mutant detection；不能写 unbounded formal proof claim |
| P4 live LLM benchmark | `scripts/live_benchmark_campaign.py`; `make live-benchmark-coverage-summary`; `make live-benchmark-multimodel-summary` | `build/benchmarks/live_*`; `build/evidence/live_benchmark_*` | 完整 paired `benchmark_v1` coverage、多模型、raw JSONL、summary、comparison |
| P5 trace localization / repair ablation | `make trace-localization-summary`; `make trace-repair-ablation-summary`; `make trace-repair-ablation-pilot` | `build/evidence/trace_localization_summary.json`; `build/evidence/trace_repair_ablation*.json*` | top-k/MRR 与 paired repair pass/iteration/token metrics 可由 raw JSONL 再现 |
| P6 LLM-review surrogate | `scripts/llm_review_pilot.py`; `make llm-review-evidence-summary` | `build/evidence/llm_review_evidence_summary.json`; `build/evidence/llm_review_evidence_merged.jsonl`; `build/evidence/human_review_summary_llm_review_evidence.json` | 3 个完整 LLM reviewer、零 runner failure、pairwise agreement；不计作 human participants，不写 human superiority claim |
| P7 semantic closure | `make semantic-closure-summary`; `make artifact-check`; `make parser-v1-current-gates`; `make expression-support-matrix` | `build/evidence/semantic_closure_summary.json`; `build/evidence/semantic_closure_summary.jsonl`; `build/evidence/parser_v1_current_gates.json`; current-gate goldens | 当前支持语法都有 grammar/AST/checker/emitter/formatter/diagnostic/golden/trace 登记；该验收只覆盖 current slice，不是完整语言语义证明 |
| P8 synthesis/QoR | `make synthesis-qor-smoke`; `make docker-synthesis-qor-smoke` | `build/evidence/synthesis_qor_summary.json` | 只有固定 toolchain 下非 null synthesis metrics 才能启用 QoR improvement claim |

若宿主机缺少 Icarus/Verilator/Yosys，宿主机 summary 中的 skip 只能作为环境说明，不能作为强证据。`ccf-a-readiness-report` 会把带标签的 Docker Yosys summary（例如 `formal_yosys_docker_yosys*_summary.json`、`formal_yosys_mutants_docker_yosys*_summary.json`、`synthesis_qor_docker_yosys*_summary.json`）纳入 artifact 列表并优先用于 P3/P8 评估；bounded SAT 和 synthesis smoke 仍分别不能写成完整 formal proof 或 area/Fmax improvement claim。

## 写作边界

在 P4/P5 未扩展、P6 采用 LLM surrogate 而非真人实验时，论文应使用以下边界：

- 可以写：artifact-ready seed compiler、current-gate evidence、trace/diagnostic/repair infrastructure、controlled benchmark protocol、small live/pilot evidence、LLM reviewer surrogate evidence。
- 不应写：RavelHDL 已经优于 direct SystemVerilog generation、human reviewers 已经显著更快或更准、formal proof 已完成、QoR 已改善。

当 `build/evidence/ccfa_readiness_report.json` 的 highest-priority gaps 仍非空时，项目不能宣称达到 CCF-A 主会完成态。
