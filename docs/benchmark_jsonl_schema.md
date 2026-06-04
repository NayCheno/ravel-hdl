# RavelHDL Benchmark JSONL Schema

Updated: 2026-06-03.

This document defines the seed benchmark JSONL contract used by the Python
harness. It is a Phase 5 no-model contract: it does not imply that a model API,
Verilator/Yosys, CIRCT/MLIR, or advanced examples are wired into the current
gate.

Benchmark JSONL rows are run evidence, not support declarations. Graduation
criteria for advanced tasks are tracked separately in
`docs/benchmark_graduation_criteria_zh.md`.

## Current Seed Output

`scripts/run_benchmarks.py` reads `benchmarks/seed_tasks.csv` and emits one JSON
object per line. The default mode is still placeholder-only:

```json
{"task_id": "counter_001", "status": "todo"}
```

Current fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `task_id` | string | yes | Task id copied from the seed task CSV. |
| `status` | string | yes | Current runner status. Default mode emits `todo`. |

The default runner intentionally does not read source files, call `ravel`, call
an LLM, or run EDA tools.

`benchmarks/seed_tasks.csv` now carries the planned research-task metadata
needed by the revised RavelHDL evaluation plan:

```csv
id,task_id,category,name,description,requires_protocol,requires_qor,requires_property,requires_trace,baseline_sv_allowed,source_path
```

The duplicated `task_id` column is kept for the current runner contract. The
new boolean requirement columns are planning metadata for future protocol,
property, QoR, and traceability evaluation; the Phase 5 no-model runner does
not interpret them yet.

## No-Model Check Mode

`scripts/run_benchmarks.py --mode check` runs local compiler checks only:

```bash
uv run python scripts/run_benchmarks.py --mode check
```

This mode uses each task's `source_path` and invokes:

```bash
cargo run -q -p ravel-cli -- check <source_path> --json
```

It emits rows with additional fields:

| Field | Type | Required in check mode | Meaning |
| --- | --- | --- | --- |
| `category` | string | yes | Task category from the CSV, or empty string if absent. |
| `source_path` | string | yes | RavelHDL source evaluated by local compiler check. |
| `ok` | boolean | yes | `ok` field from `ravel check --json`, or `false` for runner failures. |
| `phase` | string or null | yes | `parse` / `check` from diagnostics JSON, or null for runner failures. |
| `diagnostic_codes` | array of strings | yes | Diagnostic code list extracted from diagnostics JSON. |
| `error` | string | only on runner failure | Local process or JSON decoding error. |

## Current Analysis Behavior

`scripts/analyze_results.py <results.jsonl>` reads JSONL rows and prints a JSON
object mapping each status to a count:

```json
{"todo": 2}
```

If a row omits `status`, analysis counts it as `unknown`. Status values are not
validated yet; they are grouped as strings.

## Status Values

Current status:

| Status | Produced by current runner | Meaning |
| --- | --- | --- |
| `todo` | yes | Placeholder row; no compiler/model/tool evaluation has run. |
| `check_pass` | yes, in check mode | `ravel check --json` succeeded with no diagnostics. |
| `check_failed` | yes, in check mode | Parser/checker returned diagnostics. |
| `runner_failed` | yes, in check mode | Local file/process/JSON error before a compiler result was produced. |
| `unknown` | analysis fallback only | Input row did not include a `status` field. |

Model and EDA statuses should be introduced only when the corresponding runner
exists and has tests. Do not add vendor/model-specific values speculatively.

## Planned Future Fields

Future rows may add fields, but existing `task_id` and `status` should remain
stable:

| Field | Type | Phase | Meaning |
| --- | --- | --- | --- |
| `diagnostics` | array | planned | Full compiler diagnostics JSON payload, if retained. |
| `elapsed_ms` | integer | planned | Local runner wall-clock time for the task. |

LLM-specific fields such as `model`, `prompt_id`, `repair_iteration`, and
`tokens` are out of scope for benchmark JSONL until a benchmark runner actually
emits them. The repair-loop replay fixture uses its own deterministic JSON
output and does not change this benchmark schema.

## Compatibility Rules

- JSONL is UTF-8 text, one JSON object per non-empty line.
- Consumers should ignore unknown fields.
- Producers should keep `task_id` and `status` present once real runner modes
  are added.
- Missing `status` remains `unknown` in analysis.
- New status values require tests and this document to be updated in the same
  change.

## Validation

Current schema behavior is covered by Python unittests:

```bash
uv run python -m unittest discover -s tests/python
```
