# RavelHDL Benchmark JSONL Schema

Updated: 2026-06-06.

This document defines the benchmark JSONL contract used by the Python harness.
Live model mode calls an OpenAI-compatible API and produces per-task rows with
compiler, lint, and model metrics.

## Seed Tasks

Named suites are listed in `benchmarks/suites.json` (schema
`ravel.benchmark.suites.v1`). The current suites are:

| Suite | Task file | Purpose |
| --- | --- | --- |
| `seed` | `benchmarks/seed_tasks.csv` | Small smoke suite used by the current harness. |
| `benchmark_v1` | `benchmarks/benchmark_v1.csv` | Paper-oriented 80-task registry across eight task families, including direct SystemVerilog baseline rows. |

Task CSV columns:

| Column | Type | Meaning |
| --- | --- | --- |
| `id` | string | Unique row id. |
| `task_id` | string | Task id used as key in JSONL output. |
| `category` | string | cold_start / protocol / memory / control / qor / traceability. |
| `name` | string | Short human-readable name. |
| `description` | string | One-paragraph natural-language task specification. |
| `target` | string | `ravel` or `systemverilog` — which language the model should generate. |
| `requires_protocol` | boolean string | Task needs ready/valid or other protocol correctness. |
| `requires_qor` | boolean string | Task needs area/fmax/latency/throughput assertions. |
| `requires_property` | boolean string | Task needs safety/liveness SVA properties. |
| `requires_trace` | boolean string | Task benefits from intent-level traceability. |
| `source_path` | string | Path to hand-written reference .rvl file, or empty. |
| `reference_source_path` | string | Optional reference `.rvl` source used only to derive a prompt interface contract for comparable live arms; paired direct-SV views keep this while leaving `source_path` empty. |
| `oracle` | string | Reference/oracle class, such as `reference_current_gate`, `direct_sv_baseline`, `generated_oracle`, or `future_oracle`. |
| `check_command` | string | Canonical check, monitor, simulation, or expected-unsupported command for the task. |
| `difficulty` | string | `easy`, `medium`, or `hard`. |
| `generated_artifact_criteria` | semicolon-separated string | Required generated artifacts or evidence classes for the task, such as `check_json`, `emit_sv`, `trace_json`, `sv_trace_json`, `protocol_evidence`, or `synthesis_qor_smoke`. |
| `evidence_command` | string | Command or external evidence class used to evaluate the generated artifact. |

## Ablations

Paper-facing ablation conditions are listed in `benchmarks/ablations.json`
(schema `ravel.benchmark.ablations.v1`). The runner supports
`--list-ablations` and `--ablation <name>` for all modes. An ablation records
the controlled experiment condition and failure-trace fields in JSONL output;
it does not silently mutate compiler internals. In live mode, prompt-facing
ablations can also change the system prompt: `no_grammar_constraints` uses a
weakened Ravel intent prompt without the canonical grammar checklist, and
`no_canonical_profile` uses the broader Ravel surface-profile prompt.

Current ablations:

| Ablation | Purpose |
| --- | --- |
| `no_canonical_profile` | Measure the effect of removing canonical-profile prompting and source constraints. |
| `no_grammar_constraints` | Measure the effect of removing grammar-constrained generation guidance. |
| `no_typed_width_checker` | Track failures that would be hidden without typed width-checker feedback. |
| `no_protocol_primitive` | Measure protocol-task regressions without ready/valid primitive guidance. |
| `no_property_monitor` | Measure loss of property/monitor feedback fields. |
| `no_trace_feedback` | Measure repair/localization behavior without trace feedback. |
| `no_formatter` | Measure the effect of omitting formatter/canonicalization feedback. |
| `no_qor_feedback` | Measure QoR-task regressions without synthesis/QoR feedback. |

Rows include these common fields. When no ablation is selected, all values are
`null`.

| Field | Type | Meaning |
| --- | --- | --- |
| `ablation` | string or null | Ablation name from `benchmarks/ablations.json`. |
| `ablation_label` | string or null | Human-readable ablation label. |
| `ablation_disabled_capability` | string or null | Capability intentionally withheld in this experiment condition. |
| `ablation_runner_flag` | string or null | Reproducible runner flag, such as `--ablation no_trace_feedback`. |
| `ablation_expected_effect` | string or null | Paper-facing hypothesis for this ablation. |
| `ablation_failure_trace_fields` | array or null | JSONL fields to inspect when summarizing failures for this ablation. |

## Baselines

Strong baseline definitions are listed in `benchmarks/baselines.json` (schema
`ravel.benchmark.baselines.v1`). The runner supports `--list-baselines` and
`--baseline <name>` for all modes. Baselines record prompt source, target
representation, quantitative eligibility, and shared controls in JSONL output.
They do not imply that every external toolchain is available locally.

Current baselines:

| Baseline | Quantitative Now | Prompt |
| --- | --- | --- |
| `direct_systemverilog` | yes | `prompts/baselines/direct_systemverilog_system.md` |
| `ravel_surface_profile` | yes | `prompts/baselines/ravel_surface_profile_system.md` |
| `ravel_canonical_profile` | yes | `prompts/ravel_generator_system_prompt.md` |
| `structured_json_ir` | no | `prompts/baselines/structured_json_ir_system.md` |
| `chisel` | no | `prompts/baselines/chisel_system.md` |
| `raw_mlir_circt` | no | `prompts/baselines/raw_mlir_circt_system.md` |
| `cppl_arch_qualitative` | no | `prompts/baselines/cppl_arch_qualitative_system.md` |

Rows include these common fields. When no baseline is selected, all values are
`null`.

| Field | Type | Meaning |
| --- | --- | --- |
| `baseline` | string or null | Baseline name from `benchmarks/baselines.json`. |
| `baseline_label` | string or null | Human-readable baseline label. |
| `baseline_target` | string or null | Target representation such as `ravel` or `systemverilog`. |
| `baseline_prompt_path` | string or null | Open prompt file used by live mode. |
| `baseline_runner_flag` | string or null | Reproducible runner flag, such as `--baseline direct_systemverilog`. |
| `baseline_quantitative` | boolean or null | Whether the baseline is eligible for quantitative runs with current tooling. |
| `baseline_expected_output` | string or null | Expected output representation. |
| `baseline_comparison_role` | string or null | Role in the paper comparison. |
| `baseline_shared_controls` | object or null | Shared experiment controls: model, temperature, spec, prompt/example/repair budgets, and timeout. |

## Live Repair

`scripts/live_repair_artifacts.py` writes live repair-loop evidence with
schema `ravel.live_repair.result.v1` and a companion
`ravel.live_repair.summary.v1` summary. It accepts provider settings from
`--config` or `RAVEL_LLM_*` environment variables, and can override
`--base-url`, `--model`, `--client {auto,openai,urllib}`, and `--proxy-url` for
controlled OpenAI-compatible client and proxy runs.

Result rows use `status="repair_pass"` or `status="repair_failed"` for valid
model attempts, and `status="runner_failed"` only when the provider, compiler
runner, or artifact harness failed. Rows record `repair_iters` for the actual
iterations consumed and `max_iters` for the configured repair budget. The
summary reports `repair_attempts`,
`repair_passes`, `repair_failures`, `repair_pass_rate`,
`mean_repair_iters`, `clients`, `requested_clients`, `proxy_modes`, and
`live_claim_status`. In this schema, `all_ok` means that no row had a
runner/provider failure; it does not mean every repair passed. Repair quality
must be reported from `repair_pass_rate` and the per-row statuses.

## Pi Provider Sidecar Smoke

`scripts/pi_provider_client.py` writes Phase A Pi sidecar contract evidence
without calling a live LLM. It launches `tools/pi_bridge/src/provider_bridge.js`,
sends one `ravel.pi.request.v1` JSONL request, and records `ravel.pi.response.v1`
rows plus a `ravel.pi_provider_client.summary.v1` summary:

```bash
uv run python scripts/pi_provider_client.py
uv run python -m unittest tests.python.test_pi_provider_client -v
```

Default artifacts:

```text
build/evidence/pi_provider_client_smoke.jsonl
build/evidence/pi_provider_client_smoke_summary.json
```

The summary's `claim_status=pi_phase_a_mock_contract_available` means only that
the mock JSONL sidecar contract, usage fields, proxy metadata, and structured
runner-failure rows are working. It is not live LLM benchmark evidence, and it
must not be compared against OpenAI SDK live rows until a later paired
`pi-no-tools` arm exists.

## Live Benchmark Campaign

`scripts/live_benchmark_campaign.py` runs controlled live benchmark arms under
one set of shared controls, then writes raw JSONL rows, per-arm summaries, an
optional arm comparison, and a campaign manifest with schema
`ravel.live_benchmark_campaign.v1`.

Default arms:

| Arm | Runner flags | Purpose |
| --- | --- | --- |
| `ravel_canonical` | `--target ravel --baseline ravel_canonical_profile` | Primary RavelHDL live prompt. |
| `ravel_no_grammar` | `--target ravel --baseline ravel_canonical_profile --ablation no_grammar_constraints` | Prompt ablation for grammar guidance. |
| `direct_systemverilog` | `--target systemverilog --baseline direct_systemverilog` | Direct RTL generation baseline. |

Example:

```bash
uv run --extra live python scripts/live_benchmark_campaign.py \
  --config config/llm_provider.toml \
  --model deepseek-v4-flash \
  --client openai \
  --proxy-url system \
  --suite benchmark_v1 \
  --limit 5 \
  --replicates 1 \
  --repair-rounds 1 \
  --token-budget 4096 \
  --label deepseek_v4_flash_5rows_20260611
```

The command writes artifacts under `build/benchmarks/` by default:

```text
live_<label>_<arm>.jsonl
live_<label>_<arm>_repXX.jsonl       # only when --replicates > 1
live_<label>_<arm>_summary.json
live_<label>_comparison.json
live_<label>_manifest.json
live_<label>_paired_summary.json  # only for --task-view paired_ravel
```

By default, `--task-view native` keeps the benchmark registry's target rows for
each arm. This is useful for smoke runs but does not guarantee that Ravel and
direct-SV arms see the same natural-language task subset. Use
`--task-view paired_ravel` for direct comparison pilots: the campaign selects
the Ravel-target rows once, applies `--limit` once, writes per-arm task-view
CSVs, and rewrites only the `target` field for direct-SV arms. The resulting
rows keep the same `task_id` values across arms, so the raw JSONL and comparison
summary are auditable as a paired task subset. Direct-SV paired rows also keep
`reference_source_path`, allowing live mode to use the same module/port contract
as the Ravel arms without treating the hand-written reference as generated
output. In paired mode the campaign also
writes `ravel.paired_live_benchmark_summary.v1`, which reports matched task
counts, per-arm pass counts, per-task compact outcomes, and pairwise descriptive
deltas such as `candidate_only_pass_count`.

Use `--replicates N` to run the same arm/task view multiple times under fixed
seed control. Replicate `i` uses seed `--seed + i`, writes a raw
`live_<label>_<arm>_repXX.jsonl` file, and is merged into
`live_<label>_<arm>.jsonl` with additive fields:
`campaign_replicate_index`, `campaign_replicate_count`, `campaign_seed`, and
`campaign_replicate_jsonl_path`. The merged arm summary is the source for
`pass_at_1_pct` / `pass_at_5_pct`; the manifest records `replicates` and
`seed_schedule`. This is fixed-seed repetition evidence, not statistical
significance by itself.

The manifest records `shared_controls`, per-arm JSONL/summary paths, command
return codes, runner-failure counts, and `acceptance.all_ok`. In this manifest,
`all_ok` means the campaign executed, produced JSONL/summary artifacts, and did
not hit runner/provider failures. It does not mean every generated design
passed. Quality is reported through `check_pass_rate_pct`, `pass_at_1_pct`,
stage counts, and the descriptive comparison summary.

Live campaign artifacts use `claim_boundary =
"descriptive_live_campaign_pilot_not_completed_multi_model_benchmark"` until a
larger multi-model, full-registry run is completed. Future Pi-assisted arms
should plug into this same campaign layer so that `baseline-openai-sdk`,
`pi-no-tools`, and `pi-check-tools` are compared with identical task subsets,
temperature, repair/tool budget, proxy policy, and prompt hashes.

## Trace Localization

Trace-localization study cases are listed in
`benchmarks/trace_localization.json` (schema `ravel.trace_localization.v1`).
Each case records an injected-error stage, expected signal, ground-truth source
location, optional generated/SV location, trace artifacts, and the metric that a
future study should compute. The registry covers parser, checker, protocol,
simulation, and synthesis/QoR feedback stages; it is a study plan and ground
truth source, not completed human or model-study results.

`scripts/trace_localization_summary.py` can optionally consume raw prediction
JSONL rows with schema `ravel.trace_localization.result.v1`:

```json
{
  "schema": "ravel.trace_localization.result.v1",
  "case_id": "checker_undeclared_rhs",
  "condition": "trace_feedback",
  "predicted_stage": "checker",
  "predicted_locations": [
    {"file": "examples/invalid/undeclared_rhs_symbol.rvl", "line": 4, "column": 1}
  ],
  "repair_ok": true,
  "repair_iters": 1,
  "token_budget": 1024,
  "model": "model-id"
}
```

Without `--results`, the summary reports `attempt_count=0`,
`prediction_count=0`, and null accuracy/MRR fields. With `--results`, it
records `attempt_count` for all raw rows, but computes top-1/top-3 accuracy,
MRR, repair pass rate, and median repair iterations only from scored prediction
rows. Rows with explicit `status="runner_failed"` or other non-scored statuses
must stay in the JSONL for auditability, but they are not prediction evidence
and must not enter the localization denominator.

`scripts/llm_trace_localization_pilot.py` can generate bounded LLM prediction
rows for the same schema from the registry, visible source artifacts, optional
trace artifacts, and optional compiler check JSON. Use
`--exclude-trace-artifacts --condition no_trace_feedback` for a real no-trace
ablation; without that flag, registry trace artifacts are visible in the
localization prompt. It uses OpenAI-compatible
`response_format: {"type": "json_object"}` for structured output and writes an
augmented summary with `row_status_counts` and
`llm_trace_localization_pilot` metadata. The pilot summary also records
`prediction_attempt_count`, `scored_prediction_count`, and
`runner_failed_count`; `all_ok=false` when any attempted row is not
`prediction_scored`. These rows are automation evidence only and must not be
described as a completed trace-localization or repair study without a larger
controlled run.

LLM-generated localization rows record `trace_artifacts_in_prompt` and
`check_json_in_prompt` booleans so raw JSONL evidence proves which feedback
channels were visible to the model. The summary records the corresponding
`include_trace_artifacts` and `include_check_json` controls.

## Human Review Study

Pilot human-review protocol metadata is listed in
`benchmarks/human_review_study.json` (schema
`ravel.human_review_study.v1`). The registry defines the SystemVerilog,
RavelHDL, and structured-IR review arms, participant experience controls,
metrics, seeded bug fixtures, and ground-truth Ravel source locations. Its
status is `protocol_ready_no_participants`, with a target pilot size of 8-12
participants and `completed_participants` set to 0; it is not a completed
review study result.

`scripts/human_review_summary.py` can optionally consume anonymous review-result
JSONL rows with schema `ravel.human_review.result.v1`:

```json
{
  "schema": "ravel.human_review.result.v1",
  "reviewer_type": "human",
  "participant_id": "p01",
  "task_id": "review_ready_valid_backpressure",
  "arm": "ravelhdl",
  "status": "review_scored",
  "review_time_seconds": 120,
  "bug_found": true,
  "confidence_likert_1_5": 4,
  "time_to_first_bug_seconds": 60
}
```

The summary reports distinct completed participants, arm-level bug-finding
accuracy, median review time, median time-to-first-bug, mean confidence, and an
acceptance flag for `completed_participants >= 8`. If fewer than 8 participants
are present, the summary keeps `claim_status` at
`insufficient_participants_for_superiority_claim`. Result summaries also expose
`row_status_counts` so failed runner rows are visible in the top-level artifact.
`result_row_count` records every raw row and `scored_result_row_count` records
rows that can enter review metrics. Rows with explicit `status="runner_failed"`
or other non-scored statuses stay in the raw JSONL and `row_status_counts`, but
do not enter arm-level review time or bug-finding accuracy denominators.

`scripts/llm_review_pilot.py` can produce the same result-row schema with
`reviewer_type: "llm"` plus additive fields such as `model`, `client`,
`requested_client`, `score_method`, `reviewer_reported_bug`, `bug_summary`, and
`matched_keywords`. The pilot asks OpenAI-compatible chat-completions providers
for `response_format: {"type": "json_object"}` and records
`response_format: "json_object"` in its summary when that path is used. These
rows are automation evidence only: they are summarized as
`llm_review_results_available`, increment `completed_llm_reviewers`, keep
`completed_participants` at 0 unless real human rows are also present, and record
`llm_review_pilot_not_human_participant_evidence` as the claim boundary. They
must not be reported as human-review superiority evidence. The pilot summary
also records `review_attempt_count`, `scored_review_count`, and
`runner_failed_count`; it sets `all_ok=false` when any attempted row is not
`review_scored`.

`scripts/llm_review_agreement.py` consumes two or more LLM reviewer JSONL files
and writes merged raw rows plus summary schema `ravel.llm_review_agreement.v1`.
It pairs rows by `(task_id, arm)` across distinct reviewer IDs and reports
`bug_found_agreement_rate`, `reported_bug_agreement_rate`,
`mean_confidence_abs_delta`, per-arm agreement, disagreements, reviewer count,
and runner-failure count. Its claim boundary is
`llm_review_agreement_not_human_participant_evidence`: agreement between LLM
reviewers is useful automation evidence for prompt/model stability, but it does
not satisfy the human-review participant threshold. For the current P6 readiness
gate, the project uses LLM reviewer evidence as a surrogate replacement for the
human-participant study: at least three complete reviewers, zero runner
failures, and pairwise agreement can satisfy the surrogate gate, but the result
must not be reported as human-review superiority.

## Current Runner Modes

### `--mode todo`

Emits placeholder rows:

```json
{"schema": "ravel.benchmark.result.v1", "task_id": "counter_001", "status": "todo"}
```

### `--mode check`

Runs `ravel check --json` on each task's `source_path`. Rows include:
| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `schema` | string | yes | Always `"ravel.benchmark.result.v1"`. |
| `task_id` | string | yes | From seed CSV. |
| `status` | string | yes | `check_pass` / `check_failed` / `runner_failed` / `todo`. |
| `category` | string | yes | From seed CSV. |
| `name` | string | yes | From seed CSV. |
| `target` | string | yes | From seed CSV. |
| `source_path` | string | yes | Path to checked .rvl file. |
| `ok` | boolean | yes | `ok` field from check JSON. |
| `phase` | string or null | yes | `parse` / `check` from diagnostics. |
| `diagnostic_codes` | array | yes | Diagnostic code strings. |
| `diagnostic_count` | integer | yes | Number of diagnostics. |
| `error` | string | on failure | Runner failure reason. |
| `git_commit` | string | yes | Git HEAD commit hash. |
| `compiler_version` | string | yes | Compiler version from Cargo.toml. |

With `--schema v2`, check-mode rows also include per-stage fields used by
paper-table scripts:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `parse_ok` | boolean or null | v2 | Did the source parse into a checkable module. |
| `check_ok` | boolean or null | v2 | Did `ravel check --json` return ok. |
| `emit_ok` | boolean or null | v2 | Did `ravel emit-sv` produce SystemVerilog. |
| `lint_ok` | boolean or null | `--lint` | Did the requested external linter accept emitted SV. `null` means the stage was not run, for example because the linter was unavailable. |
| `lint_tool` | string or null | `--lint` | `verilator` or `iverilog`. |
| `lint_status` | string or null | `--lint` | `pass`, `fail`, `tool_missing`, `not_run_emit_failed`, or null when lint was not requested. |
| `sim_ok` | boolean or null | `--sim` | Did the requested simulation smoke pass. `null` means not run because the row lacked a source, the checker failed, the tool was unavailable, or no matching testbench exists. |
| `sim_tool` | string or null | `--sim` | Currently `icarus`. |
| `sim_status` | string or null | `--sim` | `pass`, `no_testbench`, `tool_missing`, `vvp_missing`, `emit_failed`, `compile_failed`, `assertion_failed`, `run_failed`, `timeout`, or a `not_run_*` reason. |
| `protocol_ok` | boolean or null | v2 | Reserved for protocol monitor/evidence checks. |
| `formal_ok` | boolean or null | v2 | Reserved for bounded formal/formal-smoke checks. |
| `synth_ok` | boolean or null | v2 | Reserved for synthesis/QoR checks. |
| `repair_iters` | integer | v2 | Alias for repair rounds used by paper-table scripts. |
| `token_budget` | integer | v2 | Experiment token budget recorded by `--token-budget`. |
| `wall_time_ms` | integer or null | v2 | Wall-clock time for local processing. |
| `seed` | integer | v2 | Experiment seed recorded by `--seed`. |
| `trace_available` | boolean or null | v2 | Did `ravel trace-json` run successfully for this checked source. |

### `--mode replay`

Reads prior JSONL rows from `--replay-input`, matches them by `task_id`, and
deterministically reruns the recorded `source_path` through the same local
compiler path as check mode. Replay never calls a model. Rows use
`replay_pass`, `replay_failed`, or `replay_missing`, and include
`replay_input` plus `replay_prior_status` when a prior row was found. With
`--schema v2`, replay rows include the same stage fields as check mode.

### `--mode live`

Calls an LLM to generate code from `description`, then checks/lints.
Repair rounds are supported in `ravel` target mode via `--repair-rounds N`.
Provider settings come from `--config` or `RAVEL_LLM_*`; live mode also accepts
`--base-url`, `--model`, `--client {auto,openai,urllib}`, `--proxy-url`,
`--provider-timeout-seconds`, and `--provider-max-retries` so
SDK/client/proxy/model/timeout/retry conditions can be recorded as controlled
experiment arms. When `--output` is used, the output JSONL is overwritten at
the start of the run to avoid stale rows being appended into a new artifact.

Live rows add to the check-mode fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `schema` | string | yes | Always `"ravel.benchmark.result.v1"`. |
| `model` | string | yes | Model identifier from provider config. |
| `client` | string | yes | Resolved client used for the request, such as `openai` or `urllib`. |
| `requested_client` | string | yes | Requested client mode from config or CLI override. |
| `provider_configured` | boolean | yes | Whether base URL, model, and API key were configured for this row. |
| `proxy_mode` | string | yes | `system`, `explicit`, `direct`, or `none`. |
| `proxy_configured` | boolean | yes | Whether a system or explicit proxy was active. |
| `provider_timeout_seconds` | float | yes | Per-request live provider timeout used for this row. |
| `provider_max_retries` | integer | yes | Configured retry budget for transient provider failures such as timeout or HTTP 429/5xx. |
| `provider_request_attempts` | integer | yes | Provider request attempts consumed by this row, including the first attempt and retries. |
| `provider_retry_count` | integer | yes | Retry attempts consumed by this row. |
| `provider_last_error` | string | runner_failed | Last provider error retained on runner-failure rows, useful for timeout/retry audit. |
| `temperature` | float | yes | Sampling temperature requested by `--temperature` (cold-start default `0.0`). |
| `parse_ok` | boolean | yes | Did source parse to AST? |
| `check_ok` | boolean | yes | Did checker return ok? |
| `emit_ok` | boolean | yes | Did emitter produce SV? (ravel target only) |
| `sv_lint_ok` | boolean or null | if --lint | Did external SV linter accept the output? `null` means the requested lint stage was not run. |
| `sv_lint_tool` | string or null | if --lint | verilator / iverilog. |
| `sv_lint_status` | string or null | if --lint | `pass`, `fail`, `tool_missing`, `not_run_emit_failed`, or null when lint was not requested. |
| `repair_iterations` | integer | yes | Number of repair rounds used. |
| `repair_iters` | integer | v2 | Alias used by paper-table scripts for repair rounds used. |
| `protocol_ok` | boolean or null | v2 | Did protocol monitor/evidence checks pass for this row, if run. |
| `formal_ok` | boolean or null | v2 | Did bounded formal/formal-smoke checks pass for this row, if run. |
| `synth_ok` | boolean or null | v2 | Did synthesis/QoR checks pass for this row, if run. |
| `sim_ok` | boolean or null | v2 | Did the requested reference-testbench simulation smoke pass for generated SV or emitted Ravel SV. |
| `sim_tool` | string or null | v2 | Simulation tool name when live-mode simulation is run, currently `icarus`. |
| `sim_status` | string or null | v2 | `pass`, `no_testbench`, `tool_missing`, `vvp_missing`, `not_run_emit_failed`, `emit_failed`, `compile_failed`, `assertion_failed`, `run_failed`, `timeout`, or a `not_run_*` reason. |
| `token_budget` | integer | v2 | Experiment token budget recorded by `--token-budget`. |
| `wall_time_ms` | integer or null | v2 | Wall-clock time for local or live processing. |
| `seed` | integer | v2 | Experiment seed recorded by `--seed`. |
| `diagnostic_codes` | array | yes | From final check. |
| `source_chars` | integer | yes | Generated source character count. |
| `generated_lines` | integer | yes | Generated source line count. |
| `model_calls` | integer | yes | Total LLM API calls (1 + repairs). |
| `elapsed_ms` | integer | yes | Wall-clock time for this task. |
| `source_path` | string | yes | Path to generated source under build/benchmarks/. |
| `error` | string | on failure | Runner failure reason. |
| `prompt_hash` | string | on live | SHA-256 hash of system + user prompt (first 16 hex chars). |
| `prompt_interface_contract_present` | boolean | on live | Whether live mode derived a module/port contract from `source_path` or `reference_source_path`. |
| `prompt_interface_contract_source` | string or null | on live | Reference `.rvl` file used to derive the interface contract. |
| `prompt_interface_contract_hash` | string or null | on live | Hash of the interface contract text included in the prompt. |
| `prompt_interface_contract_module` | string or null | on live | Required module name from the reference AST JSON. |
| `prompt_interface_contract_kind` | string or null | on live | Contract extractor version, currently `ravel_ast_json_interface_v1`. |
| `git_commit` | string | yes | Git HEAD commit hash. |
| `compiler_version` | string | yes | Compiler version from Cargo.toml. |
## Status Values

| Status | Meaning |
| --- | --- |
| `todo` | Placeholder; no evaluation has run. |
| `check_pass` | Compiler check passed. |
| `check_failed` | Parser or checker returned diagnostics. |
| `runner_failed` | File/process/JSON/model error before a result was produced. |
| `unknown` | Analysis fallback for rows without a status field. |

## Analysis

`scripts/analyze_results.py` prints a JSON summary: status counts, target
breakdown, `pass_at_1_pct`, `pass_at_5_pct`, failure taxonomy, v2 stage
counts, `sim_status_counts` when v2 rows record simulation status, and (for
live rows) model statistics including total and mean repair iterations,
`runner_failed_count`, `evaluated_live_row_count`, and a
`live_benchmark_pilot_not_completed_multi_model_benchmark` claim boundary.
`failure_taxonomy` contains primary failure counts, stage failure counts, and
diagnostic-code counts for paper-facing failure breakdowns.

`scripts/compare_benchmark_arms.py` compares one or more already-executed
JSONL arms and writes schema `ravel.benchmark_arm_comparison.v1`. It reports
per-arm row/task counts, pass@1/pass@5 Wilson 95% confidence intervals, row
pass-rate confidence intervals, v2 stage-rate confidence intervals,
lint/simulation status counts, repair statistics, and pairwise descriptive
deltas against the first arm. The pairwise deltas are claim-bounded as
descriptive summaries only; a small smoke run or overlapping confidence
intervals must not be described as a statistically significant benchmark win.

`scripts/live_failure_taxonomy.py` consumes one or more already-executed live
benchmark arms and writes row-level schema
`ravel.live_failure_taxonomy.result.v1` plus summary schema
`ravel.live_failure_taxonomy.summary.v1`. It classifies failures into
actionable debug buckets such as
`ravel_syntax_drift_systemverilog_surface`, `ravel_parse_failure`,
`ravel_expression_width_or_helper_mismatch`,
`ravel_interface_direction_violation`, `simulation_behavior_failure`, or
`runner_or_provider_failure`. The summary reports per-arm bucket counts,
diagnostic-code counts, source-marker counts, repair iterations, and a
`live_failure_taxonomy_is_descriptive_debug_evidence_not_a_benchmark_result`
claim boundary. It is failure-analysis evidence for prompt/repair triage; it
does not replace raw benchmark JSONL, paired summaries, or statistical
evaluation.

`scripts/generate_benchmark_artifacts.py` materializes release-bundle benchmark
artifacts under `build/benchmarks/`: registry todo JSONL, deterministic
no-model check JSONL, replay JSONL, selected offline ablation JSONL, selected
quantitative baseline JSONL, per-file analysis summaries, and
`benchmark_experiment_summary.json` with schema
`ravel.benchmark_experiment_summary.v1`. The experiment summary records
machine-readable acceptance flags such as `has_raw_jsonl`,
`has_baseline_artifacts`, `has_ablation_artifacts`, `has_replay_artifacts`, and
`live_llm_results_present`. Unless `live_llm_results_present` is true, these
artifacts are offline no-model evidence and must not be described as completed
multi-model live LLM benchmark results.

If pre-existing `live_*.jsonl` files are present in the output directory,
`generate_benchmark_artifacts.py` registers them as `mode: "live"` artifacts
and creates the matching `<stem>_summary.json` if it is missing. These live rows
are descriptive evidence for their recorded provider/model/seed/temperature
setup only. They still do not satisfy the full P4 protocol unless the artifact
list covers the required suite, baselines, model set, repetitions, and external
tool gates.

## Suite Entry Points

```bash
uv run python scripts/run_benchmarks.py --suite seed --mode check
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode todo
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode check --schema v2
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode check --schema v2 --sim icarus
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode replay --schema v2 --replay-input build/benchmarks/benchmark_v1_check_v2.jsonl
uv run python scripts/run_benchmarks.py --list-ablations
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode todo --schema v2 --ablation no_trace_feedback
uv run python scripts/run_benchmarks.py --list-baselines
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode todo --schema v2 --baseline ravel_canonical_profile
uv run --extra live python scripts/run_benchmarks.py --suite benchmark_v1 --mode live --schema v2 --target ravel --limit 3 --config config/llm_provider.toml --model deepseek-v4-flash --repair-rounds 1 --output build/benchmarks/live_pilot_ravel_canonical_3rows.jsonl
uv run python scripts/generate_benchmark_artifacts.py --offline-ablations all --baselines quantitative
uv run python scripts/compare_benchmark_arms.py --arm ravel=build/benchmarks/ravel.jsonl --arm direct=build/benchmarks/direct_sv.jsonl --out build/benchmarks/benchmark_arm_comparison_summary.json
uv run python scripts/live_failure_taxonomy.py --arm ravel=build/benchmarks/live_ravel.jsonl --arm direct=build/benchmarks/live_direct.jsonl --out-jsonl build/evidence/live_failure_taxonomy.jsonl --summary build/evidence/live_failure_taxonomy_summary.json
uv run python scripts/llm_review_agreement.py --input a=build/evidence/llm_review_a.jsonl --input b=build/evidence/llm_review_b.jsonl --out-jsonl build/evidence/llm_review_agreement.jsonl --summary build/evidence/llm_review_agreement_summary.json
uv run python scripts/paper_tables.py --out-dir build/paper/tables
```

`--tasks <csv>` can still be used for ad hoc experiments. It is mutually
exclusive with `--suite`.

## Compatibility

- JSONL is UTF-8, one JSON object per non-empty line.
- Consumers should ignore unknown fields.
- `task_id` and `status` are always present once real runner modes are used.
- New status values require tests and this document to be updated together.

## Validation

```bash
uv run python -m unittest discover -s tests/python
cargo test --workspace
```
