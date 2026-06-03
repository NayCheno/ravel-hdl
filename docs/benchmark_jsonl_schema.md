# RavelHDL Benchmark JSONL Schema

Updated: 2026-06-03.

This document defines the seed benchmark JSONL contract used by the Python
harness. It is a Phase 5 no-model contract: it does not imply that a model API,
Verilator/Yosys, CIRCT/MLIR, or advanced examples are wired into the current
gate.

## Current Seed Output

`scripts/run_benchmarks.py` reads `benchmarks/seed_tasks.csv` and emits one JSON
object per line:

```json
{"task_id": "counter_001", "status": "todo"}
```

Current fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `task_id` | string | yes | Task id copied from the seed task CSV. |
| `status` | string | yes | Current runner status. The seed runner only emits `todo`. |

The current runner intentionally does not read source files, call `ravel`, call
an LLM, or run EDA tools.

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
| `unknown` | analysis fallback only | Input row did not include a `status` field. |

Reserved future no-model statuses:

| Status | Planned producer | Meaning |
| --- | --- | --- |
| `check_pass` | local compiler-check runner | `ravel check --json` succeeded with no diagnostics. |
| `check_failed` | local compiler-check runner | Parser/checker returned diagnostics. |
| `runner_failed` | Python harness | Local file/process error before a compiler result was produced. |

Model and EDA statuses should be introduced only when the corresponding runner
exists and has tests. Do not add vendor/model-specific values speculatively.

## Planned Future Fields

Future rows may add fields, but existing `task_id` and `status` should remain
stable:

| Field | Type | Phase | Meaning |
| --- | --- | --- | --- |
| `category` | string | planned | Task category from `benchmarks/seed_tasks.csv`. |
| `source_path` | string | planned | RavelHDL source evaluated by the no-model runner. |
| `ok` | boolean | planned | Whether the compiler accepted the source. |
| `phase` | string or null | planned | `parse` / `check` phase from diagnostics JSON, when available. |
| `diagnostic_codes` | array of strings | planned | Stable diagnostic codes such as `RVL0201`. |
| `diagnostics` | array | planned | Full compiler diagnostics JSON payload, if retained. |
| `elapsed_ms` | integer | planned | Local runner wall-clock time for the task. |

LLM-specific fields such as `model`, `prompt_id`, `repair_iteration`, and
`tokens` are out of scope until a real or replayed repair-loop runner exists.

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
