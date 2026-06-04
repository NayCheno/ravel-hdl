# RavelHDL Benchmark JSONL Schema

Updated: 2026-06-04.

This document defines the benchmark JSONL contract used by the Python harness.
Live model mode calls an OpenAI-compatible API and produces per-task rows with
compiler, lint, and model metrics.

## Seed Tasks

`benchmarks/seed_tasks.csv` columns:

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

### `--mode live`

Calls an LLM to generate code from `description`, then checks/lints.
Repair rounds are supported in `ravel` target mode via `--repair-rounds N`.

Live rows add to the check-mode fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `schema` | string | yes | Always `"ravel.benchmark.result.v1"`. |
| `model` | string | yes | Model identifier from provider config. |
| `temperature` | float | yes | Sampling temperature (0.0 for cold-start). |
| `parse_ok` | boolean | yes | Did source parse to AST? |
| `check_ok` | boolean | yes | Did checker return ok? |
| `emit_ok` | boolean | yes | Did emitter produce SV? (ravel target only) |
| `sv_lint_ok` | boolean or null | if --lint | Did external SV linter accept the output? |
| `sv_lint_tool` | string or null | if --lint | verilator / iverilog. |
| `repair_iterations` | integer | yes | Number of repair rounds used. |
| `diagnostic_codes` | array | yes | From final check. |
| `source_chars` | integer | yes | Generated source character count. |
| `generated_lines` | integer | yes | Generated source line count. |
| `model_calls` | integer | yes | Total LLM API calls (1 + repairs). |
| `elapsed_ms` | integer | yes | Wall-clock time for this task. |
| `source_path` | string | yes | Path to generated source under build/benchmarks/. |
| `error` | string | on failure | Runner failure reason. |
| `prompt_hash` | string | on live | SHA-256 hash of system + user prompt (first 16 hex chars). |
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
breakdown, pass rates, and (for live rows) model statistics.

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
