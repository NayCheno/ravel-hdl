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
make docker-release-check
make docker-artifact
```

结果：

- `make release-check`：退出码 0。
- `make artifact`：退出码 0。
- 主机 PATH 中 `iverilog` / `verilator` 仍缺失，release gate 中 `sv-lint`
  分支按脚本规则 skipped；不能写成 42/42 Icarus/Verilator lint pass。
- `make artifact` 生成的 release bundle 已包含此前 live sim smoke artifact。
- Docker 中 `make docker-release-check`：2026-06-11T11:13:14Z 至
  2026-06-11T11:23:20Z 在 commit
  `10e552790c03676f67a074de6b16046c15b1eb6e` 上运行，退出码 0；
  `iverilog` lint 42/42、`verilator` lint 42/42、sim 42/42，0 skipped。
- Docker 中 `make docker-artifact`：2026-06-11T11:23:20Z 至
  2026-06-11T11:48:21Z 在同一 commit 上运行，容器退出码 0；release
  artifact builder 报告 copied items=167。
- Docker release evidence refresh：2026-06-11T22:09:59Z 至
  2026-06-11T22:41:30Z 在 commit
  `30442a71fe680c2d592571dc1bda0010726b71f1` 上运行
  `uv run python scripts/docker_release_evidence.py --timeout-seconds 3600`，
  `docker-release-check` 与 `docker-artifact` 均退出码 0；Docker 内
  `iverilog` lint 42/42、`verilator` lint 42/42、sim 42/42，0 skipped。
  该 refresh 的 release manifest 包含 169 个 entries，并包含
  `build/evidence/docker_release_evidence_summary.json`。
- `build/evidence/docker_release_evidence_summary.json`：
  latest refresh `git_commit=30442a71fe680c2d592571dc1bda0010726b71f1`、
  `acceptance.docker_release_check_passed=true`、
  `acceptance.docker_artifact_passed=true`、
  `acceptance.manifest_contains_docker_release_evidence=true`、`all_ok=true`。
- 2026-06-12 provider-usage commit 后再次刷新 Docker release evidence：
  直接运行 `make docker-release-evidence` 的外层 shell 命令在 30 分钟
  Codex tool timeout 后返回 timeout，不能把该外层命令本身记录为 passed；
  但被该脚本启动的第二个 Docker 容器继续运行并最终退出码 0。最终写出的
  `build/evidence/docker_release_evidence_summary.json` 记录
  `git_commit=83f90d5166f9f0246fc490a9a365c77d9de4516e`、
  `docker-release-check` 2026-06-12T00:51:17Z 至 2026-06-12T01:00:11Z
  退出码 0、`docker-artifact` 2026-06-12T01:00:11Z 至
  2026-06-12T01:22:20Z 退出码 0；
  `acceptance.docker_release_check_passed=true`、
  `acceptance.docker_artifact_passed=true`、
  `acceptance.manifest_contains_docker_release_evidence=true`、`all_ok=true`。
  该次 release manifest 报告 copied items=182，并包含新的 Docker stdout/stderr
  logs 和 summary。
- Docker stdout/stderr 已归档并复制进
  `build/release_artifacts/build/evidence/`。该证据来自当前工作树 mounted
  container，不是独立 clean clone；CI main green 未在本轮验证。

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

## Docker Yosys Formal / QoR Smoke

在 opt-in Yosys Docker layer 上新增运行：

```powershell
make docker-build-yosys
make docker-formal-yosys-smoke
make docker-formal-yosys-sat-smoke
docker run --rm --mount type=bind,source=<repo>,target=//workspace `
  -w //workspace ravel-hdl-dev:ubuntu24.04-yosys make synthesis-qor-smoke
```

产物：

```text
build/evidence/docker_build_yosys.20260611.log
build/evidence/docker_formal_yosys_smoke.20260611.log
build/evidence/docker_yosys_synthesis_qor_smoke.20260611.log
build/evidence/formal_yosys_docker_yosys_20260611_summary.json
build/evidence/formal_yosys_docker_yosys_readiness_20260611_summary.json
build/evidence/formal_yosys_docker_yosys_sat_20260611_summary.json
build/evidence/synthesis_qor_docker_yosys_20260611_summary.json
```

2026-06-12 refresh 产物：

```text
build/evidence/docker_build_yosys.20260612.log
build/evidence/docker_formal_yosys_smoke.20260612.log
build/evidence/docker_formal_yosys_sat_smoke.20260612.log
build/evidence/docker_yosys_synthesis_qor_smoke.20260612.log
build/evidence/formal_yosys_docker_yosys_readiness_20260612_summary.json
build/evidence/formal_yosys_docker_yosys_sat_20260612_summary.json
build/evidence/synthesis_qor_docker_yosys_20260612_summary.json
```

Formal read 结果：首次 `make docker-formal-yosys-smoke` 暴露出 Yosys 0.33
不能直接读取 `assert property (@...)`，随后新增 formal-read view，将支持的
clocked-SVA 子集降低为 clocked immediate assertions。重跑后
`make docker-formal-yosys-smoke` 退出码 0，Yosys 0.33 可用，
SymbiYosys 不可用；5 个 assertion-bearing target 均 `emit_ok=true`，
`formal_view_assertions_lowered=13`，`yosys_read_passed=5`、
`yosys_read_failed=0`，`proof_skipped_or_not_run=5`。这只证明
Yosys-readiness，不是 completed formal proof。

2026-06-12 refresh：`make docker-build-yosys`、`make docker-formal-yosys-smoke`
均退出码 0。`formal_yosys_docker_yosys_readiness_20260612_summary.json`
记录 `claim_status=readiness_only_no_symbiyosys_no_formal_claim`、
`target_count=5`、`yosys_read_passed=5`、
`formal_view_assertions_lowered=13`、`proof_passed=0`、
`yosys_sat_passed=0`、`all_ok=true`。

Bounded SAT 结果：新增 `make docker-formal-yosys-sat-smoke`，显式运行
Yosys 内置 `sat -seq 6 -set-init-zero -prove-asserts -verify`。summary
`formal_yosys_docker_yosys_sat_20260611_summary.json` 中
`claim_status=bounded_yosys_sat_results_available`，`target_count=5`，
`yosys_read_passed=5`，`proof_passed=5`，`yosys_sat_passed=5`，
`yosys_sat_failed=0`，`formal_view_assertions_lowered=13`，`all_ok=true`。
该结果只支持 “depth-6 bounded assertion evidence” 表述；仍没有
SymbiYosys/induction proof、cover proof、mutant-fail rows 或 unbounded
formal claim。后续 2026-06-12 formal-mutant smoke 已补齐一组 negative-control
mutant-fail rows，但仍不是 completed formal proof。

2026-06-12 refresh：`make docker-formal-yosys-sat-smoke` 退出码 0。
`formal_yosys_docker_yosys_sat_20260612_summary.json` 记录
`claim_status=bounded_yosys_sat_results_available`、`target_count=5`、
`yosys_read_passed=5`、`proof_passed=5`、`yosys_sat_passed=5`、
`yosys_sat_failed=0`、`formal_view_assertions_lowered=13`、`all_ok=true`。
逐项 target 为 `ready_valid_register_slice`、`ready_valid_fifo4_register_seed`、
`fsm_arbiter`、`fsm_round_robin_arbiter_2` 和 `fsm_priority_arbiter_4`。

2026-06-12 current-commit rerun：在
`ravel-hdl-dev:ubuntu24.04-yosys` 镜像内对 commit
`c039ea7` 直接运行
`uv run python scripts/formal_yosys_smoke.py --run-yosys-sat --out build/evidence/formal_yosys_docker_yosys_sat_c039ea7_20260612_summary.json`，
退出码 0。summary 记录 `yosys_version=Yosys 0.33`、
`symbiyosys_available=false`、`target_count=5`、`property_class_count=4`、
`formal_view_assertions_lowered=13`、`yosys_read_passed=5`、
`proof_passed=5`、`yosys_sat_passed=5`、`all_ok=true`。该 run 仍是
depth-6 bounded SAT evidence，不是 SymbiYosys/induction/unbounded proof。

Formal mutant-fail smoke：2026-06-12 在
`ravel-hdl-dev:ubuntu24.04-yosys` 镜像内运行
`uv run python scripts/formal_yosys_mutant_smoke.py --out-jsonl build/evidence/formal_yosys_mutants_docker_yosys_20260612.jsonl --summary build/evidence/formal_yosys_mutants_docker_yosys_20260612_summary.json`，
退出码 0。summary 记录 `schema=ravel.formal_yosys_mutant.summary.v1`、
`yosys_version=Yosys 0.33`、`target_count=3`、`property_class_count=3`、
`read_passed=3`、`proof_failed_expected=3`、`detected_count=3`、
`proof_passed_unexpected=0`、`claim_status=formal_yosys_mutants_detected`、
`all_ok=true`。raw JSONL 覆盖 `ready_valid_hold_safety`、
`fifo_underflow_safety` 和 `arbiter_mutual_exclusion_safety` 三类
negative-control fixture。该证据只说明 bounded SAT 能检出预期失败负例；
它不是 Ravel-generated designs 的完整证明，也没有 SBY/induction/cover。

QoR smoke 结果：Yosys synthesis smoke 退出码 0，`all_ok=true`，
`synthesis_passed=5/5`，`synthesis_failed=0`，并输出非空 Yosys cell/wire
proxy metrics。`fsm_priority_arbiter_8` 使用 synthesis-only view 剥离 28 行
SVA assertion；summary 中记录 `synthesis_view_assertions_stripped=28` 和
claim boundary。代表性 cell counts：`simple_adder=40`、
`ready_valid_pipeline=35`、`param_fifo_depth=295`、
`fsm_priority_arbiter_8=139`、`memory_accumulator=251`。

2026-06-12 refresh：在 `ravel-hdl-dev:ubuntu24.04-yosys` 镜像内运行
`make synthesis-qor-smoke`，退出码 0。
`synthesis_qor_docker_yosys_20260612_summary.json` 记录
`yosys_available=true`、`target_count=5`、`synthesis_passed=5`、
`synthesis_failed=0`、`all_ok=true`。cell/wire proxy metrics 为：
`simple_adder` 40 cells / 35 wires / 56 wire bits；
`ready_valid_pipeline` 35 / 11 / 104；`param_fifo_depth` 295 / 110 / 370；
`fsm_priority_arbiter_8` 139 / 149 / 157；`memory_accumulator` 251 / 179 / 351。
所有 rows 的 `area` 与 `fmax_mhz` 仍为 null。

2026-06-12 current-commit rerun：在同一 Yosys 镜像内对 commit
`c039ea7` 直接运行
`uv run python scripts/synthesis_qor_smoke.py --out build/evidence/synthesis_qor_docker_yosys_c039ea7_20260612_summary.json`，
退出码 0。summary 记录 `yosys_available=true`、`target_count=5`、
`synthesis_passed=5`、`synthesis_failed=0`、`all_ok=true`；
cell/wire proxy metrics 与前述 2026-06-12 refresh 一致：
`simple_adder` 40/35/56、`ready_valid_pipeline` 35/11/104、
`param_fifo_depth` 295/110/370、`fsm_priority_arbiter_8` 139/149/157、
`memory_accumulator` 251/179/351。`area`、`lut_count` 和 `fmax_mhz`
仍为 null。

claim boundary：该 QoR 证据只支持“固定 Docker/Yosys 上有 synthesis smoke 和
cell/wire proxy metrics”；它不支持 area/Fmax 改善、不支持 QoR optimization
claim，也不替代 formal proof。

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
pilot；不能替代真实 human participants 或 human-review superiority 结论。

随后按同一 registry、同一 OpenCode Go OpenAI-compatible endpoint、同一
temperature / token budget / artifact limit，增加第二个 LLM reviewer
`kimi-k2.5`。该模型属于 OpenCode Go `chat/completions` endpoint 支持的
model ID。

先运行 1 行探测：

```powershell
uv run --extra live python scripts\llm_review_pilot.py `
  --config config\llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 6000 `
  --limit-rows 1 `
  --out-jsonl build\evidence\llm_review_pilot_kimi_k2_5_probe_20260611.jsonl `
  --summary build\evidence\llm_review_pilot_kimi_k2_5_probe_20260611_summary.json
```

探测结果：1/1 `review_scored`，`runner_failed_count=0`。

完整 5 task x 3 arm reviewer pilot：

```powershell
uv run --extra live python scripts\llm_review_pilot.py `
  --config config\llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --temperature 0.0 `
  --max-tokens 1024 `
  --artifact-char-limit 6000 `
  --out-jsonl build\evidence\llm_review_pilot_kimi_k2_5_20260611.jsonl `
  --summary build\evidence\llm_review_pilot_kimi_k2_5_20260611_summary.json
```

结果：

- 15 行 reviewer result，`row_status_counts={"review_scored": 15}`。
- `runner_failed_count=0`，`all_ok=true`。
- `completed_participants=0`，`completed_llm_reviewers=1`；单个 summary
  仍只代表一个 LLM reviewer。

为报告两个 LLM reviewer 的一致性，新增并运行：

```powershell
uv run python scripts\llm_review_agreement.py `
  --input mimo=build\evidence\llm_review_pilot_mimo_v2_5_20260611_1024.jsonl `
  --input kimi=build\evidence\llm_review_pilot_kimi_k2_5_20260611.jsonl `
  --out-jsonl build\evidence\llm_review_agreement_mimo_v2_5_kimi_k2_5_20260611.jsonl `
  --summary build\evidence\llm_review_agreement_mimo_v2_5_kimi_k2_5_20260611_summary.json
```

Agreement summary：

| Metric | Value |
| --- | ---: |
| reviewer_count | 2 |
| matched task/arm items | 15 |
| runner_failed_count | 0 |
| `bug_found` agreement | 12/15 = 0.8000 |
| `reviewer_reported_bug` agreement | 13/15 = 0.8667 |
| mean confidence absolute delta | 0.8667 |

Per-arm `bug_found` agreement：

| Arm | Matched items | Agreement |
| --- | ---: | ---: |
| `systemverilog` | 5 | 1.0000 |
| `ravelhdl` | 5 | 1.0000 |
| `structured_ir` | 5 | 0.4000 |

分歧集中在 `structured_ir` arm，包括 `review_arbiter_fairness`、
`review_memory_latency` 和 `review_pipeline_latency`。这说明当前 LLM reviewer
pilot 对 SV/Ravel artifact 的二元 bug score 一致，但 structured-IR prompt/评分
稳定性不足，不能把 LLM reviewer 结果写成人类评审优势。

新增产物：

```text
build/evidence/llm_review_pilot_kimi_k2_5_probe_20260611.jsonl
build/evidence/llm_review_pilot_kimi_k2_5_probe_20260611_summary.json
build/evidence/llm_review_pilot_kimi_k2_5_20260611.jsonl
build/evidence/llm_review_pilot_kimi_k2_5_20260611_summary.json
build/evidence/llm_review_agreement_mimo_v2_5_kimi_k2_5_20260611.jsonl
build/evidence/llm_review_agreement_mimo_v2_5_kimi_k2_5_20260611_summary.json
```

claim boundary：两模型 reviewer agreement 是 automation evidence，不计入
`completed_participants`；它可作为 P6 surrogate review gate 的组成证据，但不能替代
真实 RTL 背景参与者结论。

随后按 OpenCode Go `chat/completions` endpoint 可用模型列表继续扩展第三个 LLM
reviewer。`glm-5` 先做 1-row probe，但仍出现 `finish_reason=length` 且空
content，因此只保留为 provider/model failure evidence，不纳入 agreement：

```powershell
uv run --extra live python scripts/llm_review_pilot.py `
  --config config/llm_provider.toml `
  --model glm-5 `
  --client openai `
  --proxy-url system `
  --limit-rows 1 `
  --max-tokens 1024 `
  --artifact-char-limit 6000 `
  --temperature 0.0 `
  --out-jsonl build/evidence/llm_review_pilot_glm_5_probe_20260611.jsonl `
  --summary build/evidence/llm_review_pilot_glm_5_probe_20260611_summary.json
```

`mimo-v2.5-pro` 1-row probe 通过后，运行完整 5 task x 3 arm reviewer pilot：

```powershell
uv run --extra live python scripts/llm_review_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5-pro `
  --client openai `
  --proxy-url system `
  --max-tokens 1024 `
  --artifact-char-limit 6000 `
  --temperature 0.0 `
  --out-jsonl build/evidence/llm_review_pilot_mimo_v2_5_pro_20260611.jsonl `
  --summary build/evidence/llm_review_pilot_mimo_v2_5_pro_20260611_summary.json
```

结果：

- 15 行 reviewer result，`row_status_counts={"review_scored": 15}`。
- `runner_failed_count=0`，`all_ok=true`。
- `completed_participants=0`，`completed_llm_reviewers=1`；单个 summary
  仍只代表一个 LLM reviewer。

三模型 agreement：

```powershell
uv run python scripts/llm_review_agreement.py `
  --input mimo=build/evidence/llm_review_pilot_mimo_v2_5_20260611_1024.jsonl `
  --input kimi=build/evidence/llm_review_pilot_kimi_k2_5_20260611.jsonl `
  --input mimo_pro=build/evidence/llm_review_pilot_mimo_v2_5_pro_20260611.jsonl `
  --out-jsonl build/evidence/llm_review_agreement_mimo_v2_5_kimi_k2_5_mimo_v2_5_pro_20260611.jsonl `
  --summary build/evidence/llm_review_agreement_mimo_v2_5_kimi_k2_5_mimo_v2_5_pro_20260611_summary.json
```

Agreement summary：

| Pair | Matched items | `bug_found` agreement | `reviewer_reported_bug` agreement | Mean confidence abs delta |
| --- | ---: | ---: | ---: | ---: |
| `kimi-k2.5` / `mimo-v2.5-pro` | 15 | 0.8000 | 0.8667 | 0.4000 |
| `kimi-k2.5` / `mimo-v2.5` | 15 | 0.8000 | 0.8667 | 0.8667 |
| `mimo-v2.5-pro` / `mimo-v2.5` | 15 | 0.7333 | 0.7333 | 1.0000 |

派生 human-review summary：

```powershell
uv run python scripts/human_review_summary.py `
  --results build/evidence/llm_review_agreement_mimo_v2_5_kimi_k2_5_mimo_v2_5_pro_20260611.jsonl `
  --out build/evidence/human_review_summary_llm_3reviewers_20260611.json
```

该 summary 记录 `result_row_count=45`、`scored_result_row_count=45`、
`completed_llm_reviewers=3`、`completed_participants=0`、
`claim_status=llm_review_pilot_not_human_participant_evidence`。它提升了自动 reviewer
pilot 的一致性证据规模，可作为 P6 surrogate review gate 的核心证据；它仍不满足
真人参与者阈值。

2026-06-12 将上述三模型 LLM reviewer evidence 收敛为默认可复现的
surrogate-review summary：

```powershell
uv run python scripts/llm_review_evidence_summary.py
```

产物：

```text
build/evidence/llm_review_evidence_merged.jsonl
build/evidence/llm_review_evidence_summary.json
build/evidence/human_review_summary_llm_review_evidence.json
```

当前 summary 关键值：

| Metric | Value |
| --- | ---: |
| reviewer_count | 3 |
| completed_llm_reviewers | 3 |
| row_count / scored_row_count | 45 / 45 |
| runner_failed_count | 0 |
| pairwise reviewer pairs | 3 |
| RavelHDL bug-finding accuracy | 0.9333 |
| SystemVerilog bug-finding accuracy | 0.9333 |
| Structured IR bug-finding accuracy | 0.7333 |
| completed_participants | 0 |

claim boundary：`llm_review_evidence_summary.json` 是 LLM-as-reviewer surrogate
evidence，不计入 `completed_participants`，也不支持“human review superiority”
主张；它把用户要求的大模型评审作为 P6 surrogate gate 统一成可复现 JSONL/summary。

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

### Paired Trace/No-Trace Live Repair Pilot

为补齐 P5 中“trace feedback 是否减少 repair 成本”的机器可读证据，新增并运行
paired trace/no-trace live repair runner。该 runner 复用
`benchmarks/trace_localization.json` 中的 source-path 和 ground-truth location；
每个 case 生成两个 arm：`trace_feedback_live_repair` 和
`no_trace_feedback_live_repair`。row-level `token_budget` 是 requested completion-token
预算；2026-06-12 起 live benchmark / repair rows 也记录 provider 返回的实际
`provider_prompt_tokens`、`provider_completion_tokens`、`provider_total_tokens` 和
`provider_reasoning_tokens`。如果 provider response 未返回 usage 字段，则这些
字段不能被解释为真实计费为 0。

首次 4-case run 使用 `max_iters=2`、`token_budget=1024`：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --max-iters 2 `
  --token-budget 1024 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_4cases_20260611.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_4cases_20260611_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_4cases_20260611
```

结果：命令退出码 1，artifact 已写出。8 行中 4 行 `repair_pass`、4 行
`runner_failed`；runner failure 原因是 provider 返回 `finish_reason=length` 且
空 content。该 run 是 provider/token-budget failure evidence，不能算 paired repair
成功实验。

随后只保留较确定的 parser/checker/memory 三个 case，并把 per-call completion
budget 提高到 2048：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --case-id parser_bad_line `
  --case-id checker_undeclared_rhs `
  --case-id memory_address_width `
  --max-iters 2 `
  --token-budget 2048 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_2048_20260611.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_2048_20260611_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_3cases_2048_20260611
```

结果：

| Condition | Attempts | Pass rate | Median iters | Requested token budget | Runner failures |
| --- | ---: | ---: | ---: | ---: | ---: |
| `trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 12288 | 0 |
| `no_trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 12288 | 0 |

Summary acceptance：

- `claim_status=paired_trace_no_trace_repair_results_available`。
- `matched_task_count=3`：
  `parser_bad_line`、`checker_undeclared_rhs`、`memory_address_width`。
- `all_ok=true`，`runner_failed_count=0`。

claim boundary：这是 3-case、单模型、单 seed、checker/parser repair pilot。trace
和 no-trace 两个 arm 都在 1 iteration 内修复，不能支持“trace feedback 减少 repair
iterations”的正向结论；它只证明 paired live repair runner 和 JSONL evidence path
可运行。

随后扩展 runner，显式加入 P5 原计划中的 verification feedback / synthesis feedback
arms。该 run 使用 2 个 compiler-failing cases；verification/synthesis feedback 是
二级 prompt evidence，最终仍只用 `ravel check` 验证候选源码，因此不能写成真实
simulation/synthesis repair study。

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --case-id checker_undeclared_rhs `
  --case-id memory_address_width `
  --condition verification_feedback_live_repair `
  --condition synthesis_feedback_live_repair `
  --max-iters 2 `
  --token-budget 2048 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_feedback_arms_2cases_2048_20260611.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_feedback_arms_2cases_2048_20260611_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_feedback_arms_2cases_2048_20260611
```

结果：

| Condition | Attempts | Pass rate | Median iters | Requested token budget | Runner failures |
| --- | ---: | ---: | ---: | ---: | ---: |
| `verification_feedback_live_repair` | 2 | 1.0 | 1.0 | 8192 | 0 |
| `synthesis_feedback_live_repair` | 2 | 1.0 | 1.0 | 8192 | 0 |

Summary acceptance：

- `claim_status=live_repair_results_unpaired`，因为这两个 arms 不是 trace/no-trace
  matched pair。
- `all_ok=true`，`runner_failed_count=0`。
- row-level flags 记录 `verification_feedback_available` /
  `synthesis_feedback_available`，供 derived P5 summary 区分 condition class。

claim boundary：该 run 只证明 verification/synthesis feedback arms 的 live
provider path、prompt plumbing 和 JSONL evidence path 可运行。它不证明这些 feedback
减少 repair iterations，也不证明真实 simulation/synthesis bug 被修复。

2026-06-12 追加 provider-usage instrumentation 后，重新运行 trace/no-trace
3-case live repair pilot，用于记录实际 provider usage 并补齐至少两个模型的 pilot
rows。`mimo-v2.5` 的首次 usage run 有 1 个 trace row 因
`finish_reason=length` / empty content 进入 `runner_failed`，该失败 row 是
provider/token-budget 风险证据；随后修正失败响应 usage accounting，并以新 artifact
重跑同一 3-case subset。

Kimi run：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --case-id parser_bad_line `
  --case-id checker_undeclared_rhs `
  --case-id memory_address_width `
  --max-iters 2 `
  --token-budget 2048 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_kimi_k2_5_3cases_usage_20260612.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_kimi_k2_5_3cases_usage_20260612_summary.json `
  --workdir build/repair/trace_repair_ablation_kimi_k2_5_3cases_usage_20260612
```

Mimo rerun：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --case-id parser_bad_line `
  --case-id checker_undeclared_rhs `
  --case-id memory_address_width `
  --max-iters 2 `
  --token-budget 2048 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage2_20260612.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage2_20260612_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_3cases_usage2_20260612
```

结果：

| Model | Condition | Attempts | Pass rate | Median iters | Provider total tokens | Provider retries |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `kimi-k2.5` | `trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 3168 | 0 |
| `kimi-k2.5` | `no_trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 2323 | 0 |
| `mimo-v2.5` | `trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 4635 | 0 |
| `mimo-v2.5` | `no_trace_feedback_live_repair` | 3 | 1.0 | 1.0 | 3497 | 0 |

对应产物：

```text
build/evidence/trace_repair_ablation_pilot_kimi_k2_5_3cases_usage_20260612.jsonl
build/evidence/trace_repair_ablation_pilot_kimi_k2_5_3cases_usage_20260612_summary.json
build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage2_20260612.jsonl
build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage2_20260612_summary.json
build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage_20260612.jsonl
build/evidence/trace_repair_ablation_pilot_mimo_v2_5_3cases_usage_20260612_summary.json
```

claim boundary：Kimi 和 Mimo rerun 是 3 matched tasks、2 models 的 pilot evidence；
它们补齐了 provider usage reporting 和 two-model condition rows；20-case scale
evidence 见下一小节。首次 Mimo usage run 的 `runner_failed` row 仍保留为 provider
length-stop 风险证据，不计为完整 paired success。

### 20-Case Trace/No-Trace Live Repair Scale Pilot

为补齐 P5 的 repair-scale 要求，本轮先从真实 compiler diagnostics 生成 22-case
scale registry：

```powershell
uv run python scripts/trace_repair_scale_registry.py
```

产物：

```text
build/evidence/trace_repair_scale_registry.json
build/evidence/trace_repair_scale_registry.jsonl
build/evidence/trace_repair_scale_registry_summary.json
```

`trace_repair_scale_registry_summary.json` 记录 `case_count=22`、`min_cases=20`、
`all_cases_have_ground_truth=true`、`errors_zero=true`，但它只是 repair-scale 输入
registry，不是 live repair 结果。

随后对前 20 个 scale cases 运行真实 paired trace/no-trace repair。第一轮使用
`deepseek-v4-flash`、OpenAI SDK client、system proxy、`max_iters=1`、
`token_budget=2048`：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --registry build/evidence/trace_repair_scale_registry.json `
  --client openai `
  --proxy-url system `
  --max-iters 1 `
  --token-budget 2048 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_deepseek_v4_flash_scale20_20260612.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_deepseek_v4_flash_scale20_20260612_summary.json `
  --workdir build/repair/trace_repair_ablation_deepseek_v4_flash_scale20_20260612
```

结果：命令退出码 1，但 raw JSONL/summary 已写出。40 rows 中有 32 个 repair
attempts、8 个 `runner_failed` rows；失败全部是 `finish_reason=length` 导致
OpenAI SDK 返回 empty content，并记录 provider usage。该 run 的
`matched_task_count=13`，不能单独满足 scale。

为补齐缺失 pair，本轮没有覆盖 DeepSeek 失败证据，而是对 7 个缺失配对 case 运行
单独 retry artifact，使用同一两臂、`mimo-v2.5`、`token_budget=4096`：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --registry build/evidence/trace_repair_scale_registry.json `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --max-iters 1 `
  --token-budget 4096 `
  --temperature 0.0 `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_scale_retry7_20260612.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_scale_retry7_20260612_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_scale_retry7_20260612
```

结果：命令退出码 0，14 rows，`claim_status=paired_trace_no_trace_repair_results_available`，
`matched_task_count=7`，`runner_failed_count=0`。Mimo retry subset 的 per-arm
结果：

| Condition | Attempts | Pass rate | Median iters | Provider total tokens | Provider retries |
| --- | ---: | ---: | ---: | ---: | ---: |
| `trace_feedback_live_repair` | 7 | 0.7143 | 1.0 | 19534 | 0 |
| `no_trace_feedback_live_repair` | 7 | 0.5714 | 1.0 | 18698 | 0 |

claim boundary：这组 scale evidence 支持“已有 20+ matched trace/no-trace live
repair rows、真实 provider usage 和 provider failure evidence”。它不证明 trace
feedback 一般优于 no-trace，也不满足完整 P5；verification/synthesis feedback rows
仍缺真实 post-validation。

随后补充 verification/synthesis feedback post-validation。第一步在 Windows host
用同一 provider/proxy 跑 live repair，并让 pilot 写出 post-validation artifact；
本机缺少外部 EDA 工具，因此这些原始 rows 的 `post_validation_ok=false` 是工具缺失
负证据：

```powershell
uv run --extra live python scripts/trace_repair_ablation_pilot.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --max-iters 1 `
  --token-budget 4096 `
  --temperature 0.0 `
  --case-id checker_undeclared_rhs `
  --case-id memory_address_width `
  --condition verification_feedback_live_repair `
  --condition synthesis_feedback_live_repair `
  --out-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_feedback_post_validation_2cases_20260612.jsonl `
  --summary build/evidence/trace_repair_ablation_pilot_mimo_v2_5_feedback_post_validation_2cases_20260612_summary.json `
  --workdir build/repair/trace_repair_ablation_mimo_v2_5_feedback_post_validation_2cases_20260612
```

结果：命令退出码 0，4 rows，4/4 `repair_pass`，verification/synthesis 各 2/2；
provider total tokens 分别为 3499 / 2628。由于 host 无
`iverilog/yosys/verilator`，同 run 写出的 4 个
`trace_repair_post_validation_*.json` 均为 `emit_ok=true`、
`tool_available=false`、`post_validation_ok=false`。

第二步不再调用 LLM，而是在已有 `ravel-hdl-dev:ubuntu24.04-yosys` 镜像中对同一
repair 输出做离线 post-validation：

```powershell
docker run --rm --mount "type=bind,source=$workspace,target=/workspace" `
  -w /workspace `
  -e UV_PROJECT_ENVIRONMENT=.venv-docker `
  ravel-hdl-dev:ubuntu24.04-yosys `
  uv run python scripts/trace_repair_post_validation.py `
    --input-jsonl build/evidence/trace_repair_ablation_pilot_mimo_v2_5_feedback_post_validation_2cases_20260612.jsonl `
    --out-jsonl build/evidence/trace_repair_post_validation_mimo_v2_5_feedback_2cases_docker_20260612.jsonl `
    --summary build/evidence/trace_repair_post_validation_mimo_v2_5_feedback_2cases_docker_20260612_summary.json `
    --artifact-dir build/evidence
```

结果：命令退出码 0，4 rows，4/4 post-validation pass，stage counts 为
verification=2、synthesis=2，`tool_missing_count=0`。该 supplemental JSONL 只复用
既有 live repair 输出，不产生新的 LLM repair attempts。

### Derived Trace/Repair Ablation Summary

为避免把定位 pilot、repair pilot 和 P5 完整验收混在一起，新增机器可读聚合：

```powershell
uv run python scripts\trace_repair_ablation_summary.py
```

产物：

```text
build/evidence/trace_repair_ablation_summary.jsonl
build/evidence/trace_repair_ablation_summary.json
```

该脚本不调用 LLM，只读取已存在的 raw JSONL。当前工作树中它会自动聚合
`llm_trace_localization_pilot_mimo_v2_5_trace_20260611.jsonl`、
`llm_trace_localization_pilot_mimo_v2_5_no_trace_20260611.jsonl` 和可用的
`live_repair*.jsonl` / `trace_repair_ablation_pilot*.jsonl` /
`trace_repair_post_validation*.jsonl`。summary 分别报告：

- source-location top-1/top-3/MRR；
- generated-artifact top-1/top-3/MRR；
- trace/no-trace localization descriptive delta；
- live repair pass rate、median/mean repair iterations、diagnostic-code counts；
- `acceptance.paired_trace_no_trace_repair_available` 和
  `acceptance.p5_acceptance_satisfied`。

当前 claim boundary：已有 paired trace/no-trace localization metrics、paired
trace/no-trace live repair metrics、Kimi/Mimo/DeepSeek provider-usage rows，以及
verification/synthesis feedback 条件的 2-case live rows。derived summary 现在要求
condition coverage 来自真实 repair attempts，并额外要求至少 20 个 matched repair
tasks、至少 2 个模型，以及 raw repair rows 证明 verification/synthesis feedback 后
实际执行了 post-validation。2026-06-12 新增 host live feedback run 记录
4/4 repair pass，但本机缺少 `iverilog/yosys/verilator`，其原始 post-validation
为 0/4；随后用 `ravel-hdl-dev:ubuntu24.04-yosys` 对同一 repair 输出做离线
post-validation，4/4 通过。derived summary 因此达到当前 P5 harness acceptance：
`claim_status=full_p5_trace_repair_ablation_results_available`、
`acceptance.p5_acceptance_satisfied=true`。这只表示当前定义下的 P5 trace-repair
ablation 证据闭环，不等同于完整 CCF-A 论文级实验闭环。

本地当前 summary 关键值：

| Metric | Value |
| --- | ---: |
| derived rows | 118 |
| repair result rows | 104 |
| trace source top-1/top-3/MRR | 0.7143 / 0.7143 / 0.7143 |
| no-trace source top-1/top-3/MRR | 0.5714 / 0.5714 / 0.5714 |
| trace generated-artifact top-1 | 1.0 |
| no-trace generated-artifact top-1 | 0.5 |
| paired trace/no-trace repair matched tasks | 23 |
| repair model count | 3 |
| trace live repair attempts/pass rate | 34 / 0.9118 |
| no-trace live repair attempts/pass rate | 39 / 0.8718 |
| verification feedback attempts/pass rate | 2 / 1.0 |
| synthesis feedback attempts/pass rate | 2 / 1.0 |
| verification post-validation count/passes | 4 / 2 |
| synthesis post-validation count/passes | 4 / 2 |
| feedback Docker post-validation pass rate | 4/4 = 1.0 |
| trace/no-trace median repair iterations | 1.0 / 1.0 |
| trace/no-trace provider total tokens | 52235 / 55473 |
| P5 acceptance | true |
| P5 acceptance | false (`p5_real_feedback_validation_complete=false`) |
| `acceptance.paired_trace_no_trace_core_satisfied` | true |
| `acceptance.p5_scope_complete` | true |
| `acceptance.p5_scale_complete` | true |
| `acceptance.p5_real_feedback_validation_complete` | false |
| `acceptance.p5_acceptance_satisfied` | false |

## 3-Arm Paired Live Benchmark/Ablation Pilot

在 `benchmark_v1` 上运行 5 个 paired Ravel-target tasks，使用同一 task subset
生成三个 arm：Ravel canonical prompt、Ravel canonical prompt without grammar
constraints，以及 direct SystemVerilog baseline。模型为 `mimo-v2.5`，provider
仍为 OpenCode Go OpenAI-compatible endpoint；本次使用 `--sim icarus`，`--repair-rounds 1`。

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,ravel_no_grammar,direct_systemverilog `
  --limit 5 `
  --repair-rounds 1 `
  --seed 70 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label mimo_v2_5_3arm_5rows_20260611
```

Manifest acceptance：

- `acceptance.all_ok=true`。
- `all_commands_succeeded=true`。
- `runner_failed_count=0`。
- `arm_count=3`，`completed_arm_count=3`。
- paired summary acceptance：`all_ok=true`、`task_ids_identical=true`、
  `paired_task_view=true`。

这里的 `all_ok=true` 只表示 campaign runner、raw JSONL、summary、comparison 和
paired summary 产物完整且没有 runner/provider failure；它不表示生成结果全部正确，
也不表示 RavelHDL 优于 direct SystemVerilog。

Shared controls：

| Field | Value |
| --- | --- |
| suite | `benchmark_v1` |
| task view | `paired_ravel` |
| task count | 5 |
| model | `mimo-v2.5` |
| client | `openai` |
| proxy | `system` |
| seed | 70 |
| temperature | 0.0 |
| token budget | 4096 |
| repair rounds | 1 |
| sim | `icarus` |

Per-arm result：

| Arm | Rows | Check/pass@1 | Sim status | Runner failures | Model calls | Repair iters |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| `ravel_canonical` | 5 | 20.0% | `pass=1`, `not_run_emit_failed=4` | 0 | 9 | 4 |
| `ravel_no_grammar` | 5 | 0.0% | `not_run_emit_failed=5` | 0 | 10 | 5 |
| `direct_systemverilog` | 5 | 100.0% check pass | `pass=2`, `assertion_failed=2`, `compile_failed=1` | 0 | 5 | 0 |

Paired descriptive deltas：

| Baseline | Candidate | Matched tasks | Delta pass rate | Interpretation |
| --- | --- | ---: | ---: | --- |
| `ravel_canonical` | `ravel_no_grammar` | 5 | -20.0 pp | Removing grammar constraints hurt this small Ravel prompt pilot. |
| `ravel_canonical` | `direct_systemverilog` | 5 | +80.0 pp | Direct SV check-pass outperformed Ravel canonical on this 5-task subset. |

Important boundary：

- 这只是 5 个 `comb_arithmetic` tasks、1 个模型、1 个 seed、1 个 repair round 的
  descriptive pilot。
- Direct SV 的 `check_pass=5/5` 不等于 functional correctness：sim 只有 2/5 pass。
- Ravel canonical 只有 1/5 check+emit+sim pass；当前 evidence 不能支持
  “RavelHDL 已优于 direct SV baseline”。
- `ravel_no_grammar` 的 0/5 支持一个有限结论：grammar/canonical prompt
  guidance 对该小样本有正面作用；这仍不是统计显著性结论。
- 没有 multi-model、full-registry、pass@5、QoR/formal 或 protocol monitor 结果。

产物：

```text
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_manifest.json
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_paired_summary.json
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_comparison.json
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_ravel_canonical_summary.json
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_ravel_no_grammar.jsonl
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_ravel_no_grammar_summary.json
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_direct_systemverilog.jsonl
build/benchmarks/live_mimo_v2_5_3arm_5rows_20260611_direct_systemverilog_summary.json
```

### Live Failure Taxonomy

为避免只报告 pass rate 而缺少可执行定位，基于同一 3-arm raw JSONL 生成了
row-level failure taxonomy：

```powershell
uv run python scripts/live_failure_taxonomy.py `
  --arm ravel_canonical=build\benchmarks\live_mimo_v2_5_3arm_5rows_20260611_ravel_canonical.jsonl `
  --arm ravel_no_grammar=build\benchmarks\live_mimo_v2_5_3arm_5rows_20260611_ravel_no_grammar.jsonl `
  --arm direct_systemverilog=build\benchmarks\live_mimo_v2_5_3arm_5rows_20260611_direct_systemverilog.jsonl `
  --out-jsonl build\evidence\live_failure_taxonomy_mimo_v2_5_3arm_5rows_20260611.jsonl `
  --summary build\evidence\live_failure_taxonomy_mimo_v2_5_3arm_5rows_20260611_summary.json
```

结果：

- 15 行 taxonomy row，12 行 failure row，3 行 passed row。
- `runner_failed_count=0`，`acceptance.all_rows_classified=true`。
- bucket counts：`ravel_syntax_drift_systemverilog_surface=5`，
  `ravel_parse_failure=1`，
  `simulation_behavior_failure=3`，
  `ravel_expression_width_or_helper_mismatch=2`，
  `ravel_interface_direction_violation=1`，`passed=3`。
- Ravel canonical 的 failure 主要是 1 个 SystemVerilog surface syntax drift、
  2 个 expression/helper mismatch、1 个 interface direction violation。
- Ravel no-grammar 的 5 个 failure 中，4 个是 SystemVerilog surface syntax
  drift，1 个是 Ravel parse failure；这仍支持“grammar/canonical constraints
  是下一轮 prompt 必须保留并强化的控制变量”，但不能把所有 parse failure 都归因为
  SystemVerilog drift。
- Direct SystemVerilog 的 3 个 failure 均是 simulation behavior failure；
  它们 check pass，但不能算 functional pass。

产物：

```text
build/evidence/live_failure_taxonomy_mimo_v2_5_3arm_5rows_20260611.jsonl
build/evidence/live_failure_taxonomy_mimo_v2_5_3arm_5rows_20260611_summary.json
```

claim boundary：
`live_failure_taxonomy_is_descriptive_debug_evidence_not_a_benchmark_result`。
该 taxonomy 是 prompt/repair triage 证据，不替代 paired summary、raw JSONL 或统计实验。

### Prompt Guardrail Follow-up Pilot

基于 failure taxonomy，将 canonical Ravel prompt 和 live repair prompt 加入硬性
Ravel syntax guardrails：禁止 SV port surface / `endmodule` / `assign` /
`always_*` / `logic` / `parameter` 等 SystemVerilog-only token，明确 Ravel
`wire` / `comb` 是合法 surface，强化 interface contract 和 `RVL06xx` width
helper 修复规则。随后只重跑受该 prompt 改动影响的 `ravel_canonical` arm，
并与上面的旧 `ravel_canonical` raw JSONL 做描述性 comparison。

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config\llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical `
  --limit 5 `
  --repair-rounds 1 `
  --seed 70 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label mimo_v2_5_prompt_guard_ravel_5rows_20260611
```

结果：

- `acceptance.all_ok=true`，`runner_failed_count=0`。
- 5 行 `comb_arithmetic` Ravel canonical prompt-guard pilot。
- check/pass：4/5 = 80.0%；旧 canonical 为 1/5 = 20.0%。
- 描述性 delta：+60.0 pp check/pass；这是同一 5-task subset 的 pilot delta，
  不是统计显著性结论。
- sim：2/5 pass，2/5 compile_failed，1/5 not_run_emit_failed；check pass
  仍不等价于 functional correctness。
- model calls：7；repair iterations：2；mean repair iterations：0.4。

新 failure taxonomy：

| Bucket | Count |
| --- | ---: |
| `passed` | 2 |
| `simulation_behavior_failure` | 2 |
| `ravel_parse_failure` | 1 |

与旧 canonical taxonomy 相比，prompt-guard run 中未再出现
`ravel_syntax_drift_systemverilog_surface`、`RVL0202` interface direction 或
`RVL06xx` width/helper bucket；但仍存在 1 个 parse failure 和 2 个 simulation
behavior failure。

产物：

```text
build/benchmarks/live_mimo_v2_5_prompt_guard_ravel_5rows_20260611_manifest.json
build/benchmarks/live_mimo_v2_5_prompt_guard_ravel_5rows_20260611_paired_summary.json
build/benchmarks/live_mimo_v2_5_prompt_guard_ravel_5rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_mimo_v2_5_prompt_guard_ravel_5rows_20260611_ravel_canonical_summary.json
build/benchmarks/live_mimo_v2_5_prompt_guard_ravel_5rows_20260611_old_vs_prompt_guard_comparison.json
build/evidence/live_failure_taxonomy_mimo_v2_5_prompt_guard_ravel_5rows_20260611.jsonl
build/evidence/live_failure_taxonomy_mimo_v2_5_prompt_guard_ravel_5rows_20260611_summary.json
```

claim boundary：本节只是 5-task、单模型、单 seed、单 repair round 的
prompt-guard follow-up pilot。它支持“taxonomy-informed prompt guardrails
在该小样本上减少了 check-stage failure”这一有限工程结论；不支持 full
benchmark、multi-model、Ravel-vs-direct-SV superiority 或 functional
correctness claim。

### 20-Task Prompt-Guard Paired Pilot

为检验 5-task prompt-guard 改善是否能扩展到更多类别，继续在
`benchmark_v1` 的前 20 个 Ravel-target tasks 上运行 paired view，比较
prompt-guard 后的 `ravel_canonical` 与 `direct_systemverilog`。覆盖类别为：
`comb_arithmetic=6`、`sequential_control=6`、`ready_valid_protocol=6`、
`fifo_buffer=2`。本次仍是单模型、单 seed、单 repair round。

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config\llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 70 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label mimo_v2_5_prompt_guard_pair_20rows_20260611
```

Campaign acceptance：

- `acceptance.all_ok=true`。
- `all_commands_succeeded=true`。
- `runner_failed_count=0`。
- `paired_summary_acceptance.all_ok=true`。
- `task_ids_identical=true`，`matched_task_count=20`。

Per-arm result：

| Arm | Rows | Check/pass@1 | Sim status | Runner failures | Model calls | Repair iters |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| `ravel_canonical` | 20 | 30.0% | `pass=4`, `assertion_failed=1`, `compile_failed=1`, `not_run_emit_failed=14` | 0 | 37 | 17 |
| `direct_systemverilog` | 20 | 100.0% check pass | `pass=11`, `assertion_failed=9` | 0 | 20 | 0 |

Paired descriptive delta：

| Baseline | Candidate | Matched tasks | Delta check/pass | Interpretation |
| --- | --- | ---: | ---: | --- |
| `ravel_canonical` | `direct_systemverilog` | 20 | +70.0 pp | Direct SV check/pass remains much stronger on this 20-task pilot. |

Failure taxonomy：

| Arm | Passed rows | Main failure buckets |
| --- | ---: | --- |
| `ravel_canonical` | 4 | `ravel_parse_failure=12`, `simulation_behavior_failure=2`, `ravel_seq_assignment_ownership=1`, `ravel_check_failure_other=1` |
| `direct_systemverilog` | 11 | `simulation_behavior_failure=9` |

Important boundary：

- 这是 20-task、单模型、单 seed、单 repair round 的 expanded pilot，不是 full
  `benchmark_v1`、不是多模型结果，也没有 pass@5 sampling。
- 该结果是 Ravel 负面证据：prompt guardrails 没有在跨类别 20-task pilot 中
  带来 Ravel-vs-direct-SV 优势。
- Direct SV 的 100% check/pass 不等于 functional correctness；其 sim 只有
  11/20 pass。
- Ravel canonical 的主要失败已从 5-task pilot 的 SV surface drift 转为 Ravel
  parse/check failure，下一轮应优先修 prompt examples、repair loop 和 parser
  feedback，而不是继续扩大主张。

产物：

```text
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_manifest.json
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_paired_summary.json
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_comparison.json
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_ravel_canonical_summary.json
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_direct_systemverilog.jsonl
build/benchmarks/live_mimo_v2_5_prompt_guard_pair_20rows_20260611_direct_systemverilog_summary.json
build/evidence/live_failure_taxonomy_mimo_v2_5_prompt_guard_pair_20rows_20260611.jsonl
build/evidence/live_failure_taxonomy_mimo_v2_5_prompt_guard_pair_20rows_20260611_summary.json
```

### DeepSeek 20-Task Paired Campaign

为补齐 P4 multi-model paired evidence，本轮用 `deepseek-v4-flash` 重新运行同一
20-task paired view，而不是复用此前 native/unpaired 20-row comparison。该 run
比较 `ravel_canonical` 与 `direct_systemverilog`，使用同一 Ravel-target task
subset、同一 seed、同一 token budget、同一 repair budget 和同一 proxy policy。

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 90 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611
```

Campaign acceptance：

- `acceptance.all_ok=true`。
- `all_commands_succeeded=true`。
- `runner_failed_count=0`。
- `paired_summary_acceptance.all_ok=true`。
- `task_ids_identical=true`，`matched_task_count=20`。

Per-arm result：

| Arm | Rows | Check/pass@1 | Sim status | Runner failures | Model calls | Repair iters |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| `ravel_canonical` | 20 | 80.0% | `pass=8`, `assertion_failed=5`, `compile_failed=3`, `not_run_emit_failed=4` | 0 | 33 | 13 |
| `direct_systemverilog` | 20 | 100.0% check pass | `pass=8`, `assertion_failed=11`, `compile_failed=1` | 0 | 20 | 0 |

Paired descriptive delta：

| Baseline | Candidate | Matched tasks | Delta check/pass | Interpretation |
| --- | --- | ---: | ---: | --- |
| `ravel_canonical` | `direct_systemverilog` | 20 | +20.0 pp | Direct SV check/pass is stronger on this DeepSeek paired pilot. |

Important boundary：

- 这是 20-task、单模型、单 seed、单 repair round paired pilot，不是 full
  `benchmark_v1`、不是 pass@5、多 seed 或统计显著性结果。
- 该结果不能支持 RavelHDL 优于 direct SV；它是第二个完整 paired 模型证据，
  同时也是 Ravel canonical 在当前 prompt/repair budget 下弱于 direct SV 的负向证据。
- 两个 arm 的 sim pass 都只有 8 rows；direct SV 100% check/pass 不等于
  functional correctness。

产物：

```text
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_manifest.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_paired_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_comparison.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_ravel_canonical_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_direct_systemverilog.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_direct_systemverilog_summary.json
build/evidence/live_benchmark_multimodel_summary_20260611.jsonl
build/evidence/live_benchmark_multimodel_summary_20260611_summary.json
```

### DeepSeek 20-Task Two-Seed Replicated Timeout Attempts

为补 P4 的 fixed-seed repeated evidence，本轮对 `deepseek-v4-flash` 运行同一
20-task paired view、同一 seed schedule `[90, 91]`、同一 repair/token/proxy
policy 的 2-replicate campaign。两次尝试都产生了完整 JSONL/summary artifact，
但各有 1 个 provider/runner timeout，因此不能计入 complete replicated paired
campaign。

运行命令（第一次）：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 90 `
  --replicates 2 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611
```

第一次结果：

- `acceptance.all_ok=false`，`runner_failed_count=1`。
- `paired_summary_acceptance.all_ok=false`，`replicate_counts_balanced=true`。
- 失败行：`ravel_canonical` arm，`task_id=proto_004`，`seed=90`，
  `error="Request timed out."`。
- `ravel_canonical`：40 rows，row pass@1 40.0%，task pass@k 65.0% @ k=2，
  runner failures 1。
- `direct_systemverilog`：40 rows，row pass@1 100.0%，task pass@k 100.0%
  @ k=2，runner failures 0。

运行命令（retry1，同一 controls，仅 label 不同）：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 90 `
  --replicates 2 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611
```

retry1 结果：

- `acceptance.all_ok=false`，`runner_failed_count=1`。
- `paired_summary_acceptance.all_ok=false`，`replicate_counts_balanced=true`。
- 失败行：`direct_systemverilog` arm，`task_id=seq_006`，`seed=90`，
  `error="Request timed out."`。
- `ravel_canonical`：40 rows，row pass@1 60.0%，task pass@k 75.0% @ k=2，
  runner failures 0。
- `direct_systemverilog`：40 rows，row pass@1 95.0%，task pass@k 100.0%
  @ k=2，runner failures 1。

Important boundary：

- 这两次都是 partial replicated provider/runtime evidence，不满足
  `all_campaign_runner_failures_zero`，也不满足 paired summary `all_ok`。
- multi-model audit 会把它们列入 `incomplete_paired_models` 和
  `incomplete_replicated_paired_models`，但不会增加
  `replicated_paired_model_count`。
- timeout 说明当前 P4 scale-up 仍有 provider/runtime stability 风险；不能把这些
  attempts 写成 DeepSeek replicated acceptance，也不能从失败 retry 中挑选成功行
  汇总成完整 benchmark。

产物：

```text
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611_manifest.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611_paired_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611_ravel_canonical.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611_direct_systemverilog.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611_manifest.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611_paired_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611_ravel_canonical.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611_direct_systemverilog.jsonl
build/evidence/live_benchmark_multimodel_summary_20260611.jsonl
build/evidence/live_benchmark_multimodel_summary_20260611_summary.json
```

### DeepSeek Retry-Controlled 20-Task Two-Seed Campaign

2026-06-12 使用同一 20-task paired view、同一 seed schedule `[90, 91]`
重跑 `deepseek-v4-flash` 2-replicate campaign，并显式启用 provider
timeout/retry controls。该运行使用本机代理环境：

```powershell
$env:UV_PROJECT_ENVIRONMENT='.venv-Windows'
$env:HTTP_PROXY='http://127.0.0.1:3067'
$env:HTTPS_PROXY='http://127.0.0.1:3067'
$env:NO_PROXY='localhost,127.0.0.1'

uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 90 `
  --replicates 2 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --provider-timeout-seconds 240 `
  --provider-max-retries 1 `
  --label live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612
```

Campaign acceptance：

- `acceptance.all_ok=true`。
- `matched_task_count=20`，`pass_at_k=2`。
- 两个 arm 均为 40 rows，`min_attempts_per_task=2`，
  `max_attempts_per_task=2`，`replicate_counts_balanced=true`。
- `runner_failed_count=0`；row-level `provider_retry_count` 合计为 0，
  `provider_last_error` 为空。

Per-arm result：

| Arm | Rows | Check/pass@1 | Task pass@k | Sim status | Model calls | Repair iters |
| --- | ---: | ---: | ---: | --- | ---: | ---: |
| `ravel_canonical` | 40 | 28/40 = 70.0% | 17/20 = 85.0% @ k=2 | `pass=16`, `assertion_failed=8`, `compile_failed=4`, `not_run_emit_failed=12` | 62 | 22 |
| `direct_systemverilog` | 40 | 40/40 = 100.0% | 20/20 = 100.0% @ k=2 | `pass=19`, `assertion_failed=17`, `compile_failed=4` | 40 | 0 |

Paired descriptive delta：

| Baseline | Candidate | Matched tasks | Delta task pass@k | Interpretation |
| --- | --- | ---: | ---: | --- |
| `ravel_canonical` | `direct_systemverilog` | 20 | +15.0 pp | Direct SV remains stronger on this fixed-seed DeepSeek pilot. |

Important boundary：

- 这是 completed 20-task、2-replicate paired evidence，可以计入
  `deepseek-v4-flash` 的 replicated paired model coverage。
- 本轮没有触发 transport retry；因此它证明 provider timeout/retry controls 可记录并
  完成该批次，但不能证明 retry 提高 pass rate 或消除 DeepSeek long-tail latency。
- 该结果仍不支持 RavelHDL 优于 direct SV；Ravel canonical 在该模型/任务/预算下
  低于 direct SV。两个 arm 的 functional sim pass 都明显低于 check pass。

产物：

```text
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_manifest.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_paired_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_comparison.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_direct_systemverilog_summary.json
```

### Kimi 20-Task Paired Campaign

为补齐 P4 的第三个完整 paired 模型，本轮用 `kimi-k2.5` 运行同一 20-task
paired view。选择该模型的原因是 OpenCode Go 当前将 `kimi-k2.5` 列为
chat-completions / OpenAI-compatible endpoint 模型；MiniMax/Qwen rows 走
`/messages` / Anthropic adapter，当前 Python benchmark harness 尚未接入。

先运行 1-row paired probe 验证 provider、proxy 和 OpenAI SDK path：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 1 `
  --repair-rounds 1 `
  --seed 91 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_kimi_k2_5_probe_pair_1row_20260611
```

Probe acceptance：`acceptance.all_ok=true`、`runner_failed_count=0`、
`paired_summary_acceptance.all_ok=true`。随后运行完整 20-task paired campaign：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 91 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_kimi_k2_5_prompt_guard_pair_20rows_20260611
```

Campaign acceptance：

- `acceptance.all_ok=true`。
- `all_commands_succeeded=true`。
- `runner_failed_count=0`。
- `paired_summary_acceptance.all_ok=true`。
- `task_ids_identical=true`，`matched_task_count=20`。

Per-arm result：

| Arm | Rows | Check/pass@1 | Sim status | Runner failures | Model calls | Repair iters |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| `ravel_canonical` | 20 | 75.0% | `pass=7`, `assertion_failed=7`, `compile_failed=1`, `not_run_emit_failed=5` | 0 | 31 | 11 |
| `direct_systemverilog` | 20 | 100.0% check pass | `pass=10`, `assertion_failed=10` | 0 | 20 | 0 |

Paired descriptive delta：

| Baseline | Candidate | Matched tasks | Delta check/pass | Interpretation |
| --- | --- | ---: | ---: | --- |
| `ravel_canonical` | `direct_systemverilog` | 20 | +25.0 pp | Direct SV check/pass is stronger on this Kimi paired pilot. |

Important boundary：

- 这是 20-task、单模型、单 seed、单 repair round paired pilot，不是 full
  `benchmark_v1`、不是 pass@5、多 seed 或统计显著性结果。
- 该结果让 P4 audit 达到“三个完整 paired 20-task 模型”的 pilot 门槛，
  但它仍不支持 RavelHDL 优于 direct SV。
- Ravel canonical 的 sim pass 为 7/20，direct SV 为 10/20；check/pass 不能写成
  functional correctness。

产物：

```text
build/benchmarks/live_live_kimi_k2_5_probe_pair_1row_20260611_manifest.json
build/benchmarks/live_live_kimi_k2_5_probe_pair_1row_20260611_paired_summary.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_manifest.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_paired_summary.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_comparison.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_ravel_canonical_summary.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_direct_systemverilog.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_20260611_direct_systemverilog_summary.json
build/evidence/live_benchmark_multimodel_summary_20260611.jsonl
build/evidence/live_benchmark_multimodel_summary_20260611_summary.json
```

### Kimi 20-Task Two-Seed Replicated Campaign

为补 P4 验收中“pass@5 或固定 seed 重复”的缺口，本轮在同一 Kimi
20-task paired view 上追加 2-replicate run，使用固定 seed schedule `[92, 93]`。
该 run 不是新的模型，也不扩大 task coverage；它只把 Kimi arm 从 single-seed
pilot 推进到 fixed-seed repeated evidence。

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model kimi-k2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 92 `
  --replicates 2 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611
```

Campaign acceptance：

- `acceptance.all_ok=true`。
- `all_commands_succeeded=true`。
- `runner_failed_count=0`。
- `paired_summary_acceptance.all_ok=true`。
- `paired_summary_acceptance.replicate_counts_balanced=true`。
- `seed_schedule=[92, 93]`，`matched_task_count=20`，`pass_at_k=2`。

Per-arm result：

| Arm | Rows | pass@1 | pass@k | Sim status | Runner failures | Model calls | Repair iters |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| `ravel_canonical` | 40 | 75.0% | 85.0% @ k=2 | `pass=16`, `assertion_failed=9`, `compile_failed=5`, `not_run_emit_failed=10` | 0 | 60 | 20 |
| `direct_systemverilog` | 40 | 100.0% | 100.0% @ k=2 | `pass=19`, `assertion_failed=20`, `compile_failed=1` | 0 | 40 | 0 |

Paired descriptive delta：

| Baseline | Candidate | Matched tasks | Delta pass@1 | Delta pass@k | Interpretation |
| --- | --- | ---: | ---: | ---: | --- |
| `ravel_canonical` | `direct_systemverilog` | 20 | +25.0 pp | +15.0 pp @ k=2 | Direct SV remains stronger on this Kimi replicated pilot. |

Important boundary：

- 这是 single-model、20-task、2 fixed-seed replicate evidence；不是 full
  `benchmark_v1`、不是 3-model replicated benchmark，也不是 pass@5。
- `pass_at_5_pct` in `analyze_results.py` is computed from available repeated
  attempts and here corresponds to k=2, not five independent samples.
- 该结果改善了 P4 的 repeated-seed evidence surface，但仍不支持 RavelHDL 优于
  direct SV，也不能写成 functional correctness。

产物：

```text
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_manifest.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_paired_summary.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_comparison.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_ravel_canonical.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_ravel_canonical_rep01.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_ravel_canonical_rep02.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_ravel_canonical_summary.json
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_direct_systemverilog.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_direct_systemverilog_rep01.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_direct_systemverilog_rep02.jsonl
build/benchmarks/live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_direct_systemverilog_summary.json
build/evidence/live_benchmark_multimodel_summary_20260611.jsonl
build/evidence/live_benchmark_multimodel_summary_20260611_summary.json
```

### P4 Multi-Model Benchmark Audit

为避免把 native/unpaired run 或 partial provider attempt 误写成完整 P4 证据，
新增 multi-model audit summary。该 summary 聚合：

- `mimo-v2.5` 的完整 20-task paired Ravel/direct-SV campaign。
- `deepseek-v4-flash` 的完整 20-task paired Ravel/direct-SV campaign。
- `deepseek-v4-flash` 的两次 20-task、2-replicate paired timeout attempts；
  它们是 paired view 且 replicate counts balanced，但各有 1 个 runner/provider
  timeout，因此只作为 incomplete replicated paired evidence。
- `deepseek-v4-flash` 的 retry-controlled 20-task、2-replicate paired campaign；
  使用 provider timeout/retry controls 后完整完成，可计入 completed replicated
  paired evidence。
- `kimi-k2.5` 的完整 20-task、2-replicate paired Ravel/direct-SV campaign。
- `mimo-v2.5` 的 2026-06-12 retry-controlled 20-task、2-replicate paired
  Ravel/direct-SV campaign；使用同一 OpenAI-compatible SDK path、本机代理、
  provider timeout/retry controls 和 seeds 70/71，完整完成。
- `deepseek-v4-flash` 的早期 20-row native/unpaired comparison summary；它不是同一
  Ravel task subset 的 paired view，因此只作为历史调试 evidence，不重复计入 P4
  paired acceptance。
- `mimo-v2.5-pro` 的 separate high-cost model 尝试；该 20-task paired campaign
  在本轮 20 分钟工具超时后只写出 Ravel arm 15/20 rows，未产生 direct-SV arm、
  manifest 或 paired summary，因此只记为 partial single-arm provider/runtime
  evidence。

Partial high-cost model attempt 命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5-pro `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 70 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label mimo_v2_5_pro_prompt_guard_pair_20rows_20260611
```

结果：该命令未完成；运行到 `ravel_canonical` arm 的 15/20 rows 后卡在 provider
调用，本轮停止了相关后台进程。为该 partial arm 单独生成 analyze summary：

```powershell
uv run python scripts/analyze_results.py `
  build/benchmarks/live_mimo_v2_5_pro_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl
```

Partial arm summary：

| Metric | Value |
| --- | ---: |
| rows | 15 |
| check pass | 11/15 = 73.3% |
| sim status | `pass=6`, `assertion_failed=3`, `compile_failed=2`, `not_run_emit_failed=4` |
| model calls | 21 |
| repair iterations | 6 |
| runner failures | 0 |

2026-06-12 `mimo-v2.5` repeated paired campaign：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 20 `
  --repair-rounds 1 `
  --seed 70 `
  --replicates 2 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --provider-timeout-seconds 240 `
  --provider-max-retries 1 `
  --label live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612
```

Paired summary：`matched_task_count=20`、`pass_at_k=2`、
`acceptance.all_ok=true`、`replicate_counts_balanced=true`、两臂 task ids
一致。row-level summary：

| Arm | Rows | Check pass | Sim pass | pass@2 | Model calls | Runner failures | Provider retries |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `ravel_canonical` | 40 | 27/40 | 11/40 | 75.0% | 64 | 0 | 0 |
| `direct_systemverilog` | 40 | 40/40 | 18/40 | 100.0% | 40 | 0 | 0 |

该 run 的 descriptive paired delta 为 direct-SV arm 高 25.0 percentage points；
它是 fixed-seed repeated pilot evidence，不是统计显著性或 Ravel 优势结论。

Multi-model audit command：

```powershell
uv run python scripts/live_benchmark_multimodel_summary.py `
  --out-jsonl build/evidence/live_benchmark_multimodel_summary_20260612.jsonl `
  --summary build/evidence/live_benchmark_multimodel_summary_20260612_summary.json
```

Audit summary：

| Field | Value |
| --- | --- |
| `claim_status` | `p4_multimodel_paired_benchmark_results_available` |
| `complete_paired_models` | `["deepseek-v4-flash", "kimi-k2.5", "mimo-v2.5"]` |
| `incomplete_paired_models` | `["deepseek-v4-flash"]` |
| `incomplete_replicated_paired_models` | `["deepseek-v4-flash"]` |
| `native_or_unpaired_models` | `["deepseek-v4-flash"]` |
| `partial_attempt_models` | `["mimo-v2.5-pro"]` |
| `complete_paired_model_count` | 3 |
| `complete_paired_campaign_count` | 5 |
| `incomplete_paired_campaign_count` | 2 |
| `incomplete_replicated_paired_campaign_count` | 2 |
| `replicated_paired_models` | `["deepseek-v4-flash", "kimi-k2.5", "mimo-v2.5"]` |
| `replicated_paired_model_count` | 3 |
| `min_complete_paired_models` | 3 |
| `min_matched_tasks_per_model` | 20 |
| `p4_multimodel_paired_acceptance_satisfied` | true |

新增产物：

```text
build/benchmarks/live_mimo_v2_5_pro_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl
build/benchmarks/live_mimo_v2_5_pro_prompt_guard_pair_20rows_20260611_ravel_canonical_partial_summary.json
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_manifest.json
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_paired_summary.json
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_comparison.json
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_direct_systemverilog_summary.json
build/evidence/live_benchmark_multimodel_summary_20260612.jsonl
build/evidence/live_benchmark_multimodel_summary_20260612_summary.json
```

claim boundary：该 audit 说明目前 P4 已有三个完整 paired 20-task 模型，其中
`deepseek-v4-flash`、`kimi-k2.5` 与 `mimo-v2.5` 都有 completed fixed-seed
2-replicate evidence；
另保留 `deepseek-v4-flash` 两次 2-replicate timeout attempts 作为 incomplete
provider/runtime evidence。另有一个 native/unpaired historical comparison 和一个
partial high-cost-model attempt。它满足本仓库当前 3-model / 20-task paired audit 的
pilot acceptance flag，但仍不等价于完整 P4 验收：还缺 full `benchmark_v1`、第三个
模型以外的更大 task scale/pass@5、统计检验和完整 raw generation/tool-log release
policy。三模型结果整体仍不支持 RavelHDL 优于 direct SV 的结论。

### Heldout Benchmark Coverage Shard

为避免重复的 20-task pilot 被误读成 `benchmark_v1` 覆盖，本轮新增
`scripts/live_benchmark_coverage_summary.py`，按 completed paired campaign
统计 Ravel-target task/category 覆盖。首次运行 coverage audit 时，现有 paired
live artifacts 只覆盖 `benchmark_v1` 中 20/57 个 Ravel-target tasks，且
`arbiter_fairness`、`memory_accumulator`、`pipeline_latency` 和
`qor_constrained` 仍为 0 覆盖。

随后生成 6-task heldout shard：

```text
pipe_001, pipe_002, mem_001, mem_006, arb_001, qor_003
```

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --provider-timeout-seconds 180 `
  --provider-max-retries 2 `
  --tasks build/benchmarks/p4_heldout_shard_20260612.csv `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --label live_mimo_v2_5_heldout_p4_6rows_20260612 `
  --repair-rounds 1 `
  --seed 20260612 `
  --token-budget 3072 `
  --temperature 0.0
```

结果：命令退出码 0，`paired_summary_acceptance.all_ok=true`，
`matched_task_count=6`，`runner_failed_count=0`。Ravel canonical arm
6 行中 3 行 `check_pass`、3 行 `check_failed`，失败主因是 `RVL0002`
parse failure；direct SystemVerilog arm 6/6 `check_pass`。该 run 的
descriptive paired delta 为 direct-SV 高 50.0 percentage points；这是负面
或混合证据，不能支持 Ravel 优于 direct-SV。

新增产物：

```text
build/benchmarks/p4_heldout_shard_20260612.csv
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_manifest.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_paired_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_comparison.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_6rows_20260612_direct_systemverilog_summary.json
build/evidence/live_benchmark_coverage_summary.jsonl
build/evidence/live_benchmark_coverage_summary.json
```

第一次刷新后的 coverage summary 记录 `claim_status=partial_benchmark_v1_live_paired_coverage_available`，
`covered_ravel_task_count=26`、`benchmark_ravel_task_count=57`、`covered_pct=45.614`。
类别覆盖变为：`arbiter_fairness` 1/7、`memory_accumulator` 2/7、
`pipeline_latency` 2/7、`qor_constrained` 1/7；full coverage 仍为 false。

随后为低覆盖类别继续生成 10-task heldout shard：

```text
fifo_003, fifo_004, pipe_003, pipe_004, mem_002, mem_003, arb_002, arb_003, qor_004, qor_005
```

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --provider-timeout-seconds 180 `
  --provider-max-retries 2 `
  --tasks build/benchmarks/p4_heldout_shard2_20260612.csv `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --label live_mimo_v2_5_heldout_p4_shard2_10rows_20260612 `
  --repair-rounds 1 `
  --seed 20260622 `
  --token-budget 3072 `
  --temperature 0.0
```

结果：`paired_summary_acceptance.all_ok=true`，`matched_task_count=10`，
`runner_failed_count=0`。Ravel canonical arm 10 行中 4 行 `check_pass`、
6 行 `check_failed`，失败 diagnostic 分布为 `RVL0002` 2、`RVL0006` 2、
`RVL0012` 2；direct SystemVerilog arm 10/10 `check_pass`。Ravel 通过的任务是
`pipe_004`、`mem_002`、`arb_002` 和 `arb_003`；其余 Ravel rows 仍暴露 parser
和 unsupported-syntax failure。该 run 的 descriptive paired delta 为 direct-SV
高 60.0 percentage points，仍是负面或混合证据，不能支持 Ravel 优于 direct-SV。

第二个 shard 的新增产物：

```text
build/benchmarks/p4_heldout_shard2_20260612.csv
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_manifest.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_paired_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_comparison.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard2_10rows_20260612_direct_systemverilog_summary.json
```

第二次刷新后的 `build/evidence/live_benchmark_coverage_summary.json` 记录
`covered_ravel_task_count=36`、`benchmark_ravel_task_count=57`、
`covered_pct=63.1579`、`complete_paired_summary_count=15`，且
`full_benchmark_v1_coverage=false`。类别覆盖变为：`arbiter_fairness` 3/7、
`comb_arithmetic` 6/7、`fifo_buffer` 4/8、`memory_accumulator` 4/7、
`pipeline_latency` 4/7、`qor_constrained` 3/7、`ready_valid_protocol` 6/7、
`sequential_control` 6/7。这只说明真实 live paired coverage 从 20/57 扩展到
36/57，不构成 full benchmark_v1、pass@5、统计显著性或功能正确性结论。

第三轮继续覆盖非 `_009` 的剩余低覆盖任务，生成 11-task heldout shard：

```text
arb_004, arb_005, arb_006, fifo_005, fifo_006, mem_004, mem_005, pipe_005, pipe_006, qor_001, qor_002
```

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --provider-timeout-seconds 180 `
  --provider-max-retries 2 `
  --tasks build/benchmarks/p4_heldout_shard3_20260612.csv `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --label live_mimo_v2_5_heldout_p4_shard3_11rows_20260612 `
  --repair-rounds 1 `
  --seed 20260623 `
  --token-budget 3072 `
  --temperature 0.0
```

结果：命令退出码 0，`paired_summary_acceptance.all_ok=true`，
`matched_task_count=11`，`runner_failed_count=0`。Ravel canonical arm 11 行中
4 行 `check_pass`、7 行 `check_failed`；其中 3 行同时 `emit_ok=true`
（`fifo_005`、`qor_001`、`qor_002`），`arb_005` 通过 check 但 emit 失败。
失败 diagnostic 分布为 `RVL0002` 4、`RVL0006` 2、`RVL0620` 3。
direct SystemVerilog arm 11/11 `check_pass`。该 run 的 descriptive check-pass
delta 为 direct-SV 高 63.6 percentage points，仍是负面或混合证据。

第三个 shard 的新增产物：

```text
build/benchmarks/p4_heldout_shard3_20260612.csv
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_console.log
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_manifest.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_paired_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_comparison.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard3_11rows_20260612_direct_systemverilog_summary.json
```

第三次刷新后的 coverage summary 记录 `covered_ravel_task_count=47`、
`benchmark_ravel_task_count=57`、`covered_pct=82.4561`、
`complete_paired_summary_count=16`，且 `full_benchmark_v1_coverage=false`。
类别覆盖变为：`arbiter_fairness` 6/7、`comb_arithmetic` 6/7、`fifo_buffer` 6/8、
`memory_accumulator` 6/7、`pipeline_latency` 6/7、`qor_constrained` 5/7、
`ready_valid_protocol` 6/7、`sequential_control` 6/7。剩余未覆盖任务为
`arb_009`、`comb_009`、`fifo_009`、`fifo_010`、`mem_009`、`pipe_009`、
`proto_009`、`qor_006`、`qor_009` 和 `seq_009`。这仍只是 coverage 扩展，
不构成 full benchmark_v1、pass@5、统计显著性或功能正确性结论。

第四轮覆盖所有剩余任务，生成 10-task final heldout shard：

```text
arb_009, comb_009, fifo_009, fifo_010, mem_009, pipe_009, proto_009, qor_006, qor_009, seq_009
```

运行命令：

```powershell
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --provider-timeout-seconds 180 `
  --provider-max-retries 2 `
  --tasks build/benchmarks/p4_heldout_shard4_remaining_20260612.csv `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --label live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612 `
  --repair-rounds 1 `
  --seed 20260624 `
  --token-budget 3072 `
  --temperature 0.0
```

结果：命令退出码 0，`paired_summary_acceptance.all_ok=true`，
`matched_task_count=10`，`runner_failed_count=0`。Ravel canonical arm 10 行中
5 行 `check_pass` 且 5 行均 `emit_ok=true`，5 行 `check_failed`；失败 diagnostic
分布为 `RVL0002` 1、`RVL0012` 1、`RVL0305` 4、`RVL0606` 1、`RVL0617` 7、
`RVL0620` 2。direct SystemVerilog arm 10/10 `check_pass` 且 10/10
`emit_ok=true`。该 run 的 descriptive check-pass delta 为 direct-SV 高
50.0 percentage points，仍不能支持 Ravel 优于 direct-SV。

第四个 shard 的新增产物：

```text
build/benchmarks/p4_heldout_shard4_remaining_20260612.csv
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_console.log
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_manifest.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_paired_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_comparison.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_mimo_v2_5_heldout_p4_shard4_remaining_10rows_20260612_direct_systemverilog_summary.json
```

第四次刷新后的 coverage summary 记录
`claim_status=full_benchmark_v1_live_paired_coverage_available`、
`covered_ravel_task_count=57`、`benchmark_ravel_task_count=57`、
`covered_pct=100.0`、`complete_paired_summary_count=17`，且
`full_benchmark_v1_coverage=true`。所有 8 个 category 的 Ravel-target task
coverage 均为 100%。这个 full coverage 只表示每个 Ravel-target task 都至少
出现在一个 completed paired live campaign 中；它不表示 full pass@5、多模型
statistical significance、functional correctness、QoR/formal success 或
Ravel quality superiority。

### Focused Ravel Syntax Repair Pilot

基于 20-task prompt-guard paired pilot 的 Ravel failure rows，本轮只针对高频且
可由 prompt/repair guardrail 影响的失败模式做定向修复：`if` / `elif` /
`else when` 误用、`drive` 出现在 `comb` / `seq` 内、`wire` inline
initialization、ready/valid stream 被展开成标量端口，以及 FIFO 任务缺少合法
Ravel module surface。修改后只重跑 8 个相关任务，而不是扩大为新 benchmark。

任务子集：

```text
comb_002, comb_006, seq_002, seq_004,
proto_001, proto_002, proto_003, fifo_001
```

运行命令：

```powershell
uv run --extra live python scripts\live_benchmark_campaign.py `
  --config config\llm_provider.toml `
  --model mimo-v2.5 `
  --client openai `
  --proxy-url system `
  --tasks build\benchmarks\live_focus_ravel_syntax_8tasks_20260611_tasks.csv `
  --task-view native `
  --arms ravel_canonical `
  --repair-rounds 1 `
  --seed 71 `
  --token-budget 4096 `
  --temperature 0.0 `
  --sim icarus `
  --label mimo_v2_5_ravel_syntax_focus_8tasks_20260611
```

结果：

- `acceptance.all_ok=true`，`runner_failed_count=0`。
- 8 行 Ravel canonical focused pilot；类别覆盖 `comb_arithmetic=2`、
  `sequential_control=2`、`ready_valid_protocol=3`、`fifo_buffer=1`。
- check/pass：5/8 = 62.5%；旧 20-task run 中相同任务子集为 0/8。
- 描述性 delta：+62.5 pp check/pass。旧子集来自 seed 70 的 20-task run，
  本 focused run 使用 seed 71，因此该 delta 只能作为 prompt 修改前后的
  descriptive debugging evidence，不能写成严格重复-seed 统计结论。
- parse_ok：7/8；emit_ok：5/8；sim pass：3/8。
- sim status：`pass=3`，`assertion_failed=2`，`not_run_emit_failed=3`。
- model calls：15；repair iterations：7；mean repair iterations：0.88。

Focused taxonomy：

| Bucket | Count |
| --- | ---: |
| `passed` | 3 |
| `simulation_behavior_failure` | 2 |
| `ravel_check_failure_other` | 2 |
| `ravel_parse_failure` | 1 |

剩余 diagnostic codes：

| Code | Count | Interpretation |
| --- | ---: | --- |
| `RVL0501` | 2 | 仍有 RHS undeclared symbol / helper staging mismatch |
| `RVL0602` | 1 | 表达式类型或位宽不匹配 |
| `RVL0630` | 1 | 断言/表达式支持边界 |
| `RVL0002` | 1 | 仍有 parser surface failure |

产物：

```text
build/benchmarks/live_focus_ravel_syntax_8tasks_20260611_tasks.csv
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_manifest.json
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_ravel_canonical.jsonl
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_ravel_canonical_summary.json
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_previous_prompt_guard_subset.jsonl
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_previous_prompt_guard_subset_summary.json
build/benchmarks/live_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_comparison.json
build/evidence/live_failure_taxonomy_mimo_v2_5_ravel_syntax_focus_8tasks_20260611.jsonl
build/evidence/live_failure_taxonomy_mimo_v2_5_ravel_syntax_focus_8tasks_20260611_summary.json
```

claim boundary：本节只支持“20-task failure taxonomy 指向的语法/stream guardrails
在一个 8-task focused subset 上提升了 check-stage pass rate”这一有限工程结论。
它不支持 RavelHDL 相对 direct-SV 的优势、不支持 functional correctness，也不替代
full `benchmark_v1` / multi-model / pass@5 benchmark。

## Provider Timeout/Retry Control Smoke（2026-06-12）

DeepSeek repeated campaign 的 2 次 20-task、2-replicate attempts 各有 1 个
provider/runner timeout。为避免继续把 transient provider failure 混入模型/语言质量
判断，本轮先加入显式 provider timeout/retry controls，并跑一个 1-task paired live
probe 验证 controls 会进入 manifest 与 JSONL row。

运行命令：

```powershell
$env:UV_PROJECT_ENVIRONMENT='.venv-Windows'
$env:HTTP_PROXY='http://127.0.0.1:3067'
$env:HTTPS_PROXY='http://127.0.0.1:3067'
$env:NO_PROXY='localhost,127.0.0.1'
uv run --extra live python scripts/live_benchmark_campaign.py `
  --config config/llm_provider.toml `
  --model deepseek-v4-flash `
  --client openai `
  --proxy-url system `
  --suite benchmark_v1 `
  --task-view paired_ravel `
  --arms ravel_canonical,direct_systemverilog `
  --limit 1 `
  --repair-rounds 0 `
  --seed 100 `
  --replicates 1 `
  --token-budget 1024 `
  --temperature 0.0 `
  --sim icarus `
  --provider-timeout-seconds 180 `
  --provider-max-retries 1 `
  --label live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612
```

结果：

- campaign `acceptance.all_ok=true`，`runner_failed_count=0`。
- manifest `shared_controls.provider_timeout_seconds=180.0`，
  `shared_controls.provider_max_retries=1`。
- `ravel_canonical` row：`status=check_pass`，`sim_status=compile_failed`，
  `provider_request_attempts=1`，`provider_retry_count=0`。
- `direct_systemverilog` row：`status=check_pass`，`sim_status=pass`，
  `provider_request_attempts=1`，`provider_retry_count=0`。

产物：

```text
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_manifest.json
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_paired_summary.json
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_comparison.json
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_ravel_canonical.jsonl
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_ravel_canonical_summary.json
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_direct_systemverilog.jsonl
build/benchmarks/live_live_deepseek_v4_flash_provider_retry_probe_pair_1row_20260612_direct_systemverilog_summary.json
```

claim boundary：本节只证明 Python OpenAI SDK provider path 能使用本机代理、
timeout/retry controls 能写入 campaign/row artifact，且 1-task smoke 未出现
runner/provider failure。它不证明 retry 能提高 pass rate，也不替代 20-task /
multi-seed / pass@5 benchmark；本轮没有触发 retry，因此不能据此声称 DeepSeek
timeout 风险已经消失。

## 与 CCF-A 下一步验收标准的关系

| 项 | 本次进展 | 是否满足完整验收 |
| --- | --- | --- |
| P1 clean/release evidence | 本机 `make release-check`、`make artifact` 通过；Docker `make docker-release-check`、`make docker-artifact` 在 2026-06-11 初始 run、2026-06-12 refresh commit `30442a71fe680c2d592571dc1bda0010726b71f1` 和 provider-usage commit `83f90d5166f9f0246fc490a9a365c77d9de4516e` 均通过；最新 Docker release evidence summary 已同步进 release artifact manifest | 大部分满足；仍是 mounted-worktree Docker evidence，不是独立 clean clone，CI main green 未在本轮验证；本轮外层 `make docker-release-evidence` 命令在 Codex tool 30 分钟限制下超时，但内部 Docker `docker-release-check`/`docker-artifact` summary 均为 pass |
| P2 behavior evidence | Docker release-check 记录 Icarus lint 42/42、Verilator lint 42/42、sim 42/42；`behavior_evidence_summary.json` 聚合 protocol monitor 正例 5/5、expected-failing mutants 6/6 detected、FIFO depth variants 3/3 和 bounded formal-smoke 33 properties；live paired sim 和 20-task paired pilot 仍是小规模 LLM evidence | 部分满足；已有 category-level limited-gate summary，但仍缺 full corner-case coverage、coverage metrics 和 full benchmark_v1 behavior comparison |
| P4 real LLM benchmark | 已有 1-row paired live sim pilot、3-fixture live repair pilot、3-arm 5-row paired campaign、5-row prompt-guard follow-up、`mimo-v2.5` 20-task paired pilot 与 20-task 2-replicate paired pilot、`deepseek-v4-flash` 20-task paired pilot、两次 `deepseek-v4-flash` 20-task 2-replicate timeout attempts、一次 retry-controlled `deepseek-v4-flash` completed 20-task 2-replicate paired campaign、`kimi-k2.5` 20-task 2-replicate paired pilot、`deepseek-v4-flash` 20-row native/unpaired historical comparison、`mimo-v2.5-pro` 15-row partial attempt、8-task focused syntax repair pilot，以及新增 `mimo-v2.5` 6-task、10-task、11-task 与 final 10-task heldout coverage shards；`live_benchmark_multimodel_summary_20260612_summary.json` 明确 `complete_paired_model_count=3`、`complete_paired_campaign_count=5`、`replicated_paired_model_count=3`、`incomplete_replicated_paired_campaign_count=2`、`p4_multimodel_paired_acceptance_satisfied=true`；新增 `live_benchmark_coverage_summary.json` 记录 completed paired coverage 为 57/57 Ravel-target tasks，`claim_status=full_benchmark_v1_live_paired_coverage_available` | 部分满足；completed paired coverage 已达到 `benchmark_v1` 全部 Ravel-target tasks，所有 8 个 category coverage 均 100%；但 heldout shards 中 Ravel check-pass 为 3/6、4/10、4/11、5/10，direct-SV 为 6/6、10/10、11/11、10/10，仍缺 pass@5、更大 task-scale/multi-seed 统计检验、functional sim/protocol/formal/QoR stage coverage 和完整 release-grade raw log policy |
| P5 trace localization | 7-case trace/no-trace LLM localization pilot 有 top1/top3/MRR；Kimi/Mimo 两模型 3-case paired trace/no-trace live repair usage runs 均为 3/3 repair pass、median iters=1，并记录 provider token usage；新增 DeepSeek 20-case scale run 和 Mimo 7-case retry run，derived summary 现在记录 `matched_repair_task_count=23`、`repair_model_count=3`、`p5_scale_complete=true`；新增 Mimo 2-case verification/synthesis feedback live run，各 2/2 repair pass、median iters=1；host raw post-validation 保留工具缺失负证据，Docker supplemental post-validation 4/4 通过；`trace_repair_ablation_summary.jsonl/.json` 将定位 metrics、generated-artifact localization、live repair pass rate/iters、provider usage、真实 feedback post-validation flags 和 P5 acceptance flags 聚合到同一证据表 | 满足当前 P5 harness acceptance：`p5_acceptance_satisfied=true`、`p5_real_feedback_validation_complete=true`；但仍只是 2-case feedback post-validation 和 23 matched repair tasks，不等同于 full benchmark_v1 / pass@5 / 统计检验级别的 CCF-A 主会实验证据 |
| P6 LLM-review surrogate | `mimo-v2.5`、`kimi-k2.5` 与 `mimo-v2.5-pro` 三个 15-row LLM-as-reviewer pilot，并有 45-row merged agreement artifact；新增 `llm_review_evidence_summary.json` / `llm_review_evidence_merged.jsonl` / `human_review_summary_llm_review_evidence.json`，统一记录 3 reviewers、45/45 scored rows、runner_failed=0、3 个 pairwise agreement pairs；另有 `glm-5` 1-row provider failure probe | 满足用户要求的 LLM reviewer surrogate evidence；LLM reviewer 不计入 human participants，`completed_participants=0`，不能声称 human-review superiority |
| P8 QoR/formal | Docker Yosys formal read 5/5 passed via formal-read view；Yosys depth-6 bounded SAT 5/5 passed；新增 formal mutant-fail smoke，3 个 negative-control fixture 在 Docker Yosys SAT 下均 `proof_failed_expected` / `detected=true`；Docker Yosys synthesis/QoR smoke 5/5 passed with non-null cell/wire metrics；2026-06-12 refresh 产出 `formal_yosys_docker_yosys_readiness_20260612_summary.json`、`formal_yosys_docker_yosys_sat_20260612_summary.json`、`formal_yosys_mutants_docker_yosys_20260612_summary.json` 和 `synthesis_qor_docker_yosys_20260612_summary.json` 且均 `all_ok=true`；current-commit rerun 另产出 `formal_yosys_docker_yosys_sat_c039ea7_20260612_summary.json` 与 `synthesis_qor_docker_yosys_c039ea7_20260612_summary.json`，二者均 `all_ok=true` | 部分满足 formal-readiness、bounded assertion evidence、negative-control mutant-fail smoke 和 QoR smoke；完整 formal proof 不满足，仍缺 SBY/induction/cover，QoR 仍无 area/Fmax 或 improvement claim |

下一轮优先级：

1. 在已达到 57/57 completed paired coverage 后，下一步不再扩大 coverage，
   而是升级到 pass@5 / multi-seed / stronger statistical analysis，并把
   functional sim、protocol monitor、formal 和 synthesis/QoR stages 纳入同一
   result schema；当前 `mimo-v2.5-pro` 仍只能作为 partial provider/runtime
   evidence。
2. 针对 Ravel canonical 的 focused failures 继续做 prompt/repair-error taxonomy，
   优先解决 `RVL0501`、`RVL0602`、`RVL0630` 和 `RVL0002`。
3. 扩展 verification/synthesis feedback post-validation：从当前 2-case Mimo
   supplemental Docker evidence 扩到更多 failure stages、至少第二个模型和 direct-SV
   baseline；当前 P5 harness 已闭环，但还不足以支撑论文级泛化结论。
4. 若继续使用 LLM reviewer 作为人工对照替代项，优先改进 structured-IR scoring
   prompt、加入更多模型/replicate，并补充真实 RTL 背景参与者；当前 canonical
   LLM reviewer summary 仍不计入 human participants。
5. 在 Docker image 中加入可复现 SymbiYosys 或 `yosys-smtbmc` solver flow，
   用当前 `.formal.sv` view 运行 proof/cover，并把新增 negative-control
   mutant-fail smoke 扩展到 Ravel-emitted design variants；当前 Yosys 内置 SAT
   仅覆盖 depth-6 bounded assertion evidence 和 3-fixture negative controls。
6. 在独立 clean clone + CI main green 条件下重跑 Docker release evidence，
   与当前 mounted-worktree Docker 证据交叉验证。
