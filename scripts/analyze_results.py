#!/usr/bin/env python3
"""Analysis for RavelHDL benchmark JSONL outputs.

Reads a JSONL benchmark results file and prints summary statistics:
status counts, target breakdown, pass rates, model statistics.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


REQUIREMENT_FIELDS = (
    "requires_protocol",
    "requires_qor",
    "requires_property",
    "requires_trace",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize RavelHDL benchmark JSONL results."
    )
    parser.add_argument("jsonl", help="Path to a benchmark result JSONL file.")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Print per-task detail.")
    return parser.parse_args()


def row_passed(row: dict[str, Any]) -> bool:
    return row.get("status") == "check_pass" or row.get("check_ok") is True


def diagnostic_codes(row: dict[str, Any]) -> list[str]:
    codes = row.get("diagnostic_codes", [])
    if isinstance(codes, list):
        return [str(code) for code in codes if code]
    if isinstance(codes, str) and codes:
        return [codes]
    return []


def primary_failure(row: dict[str, Any]) -> str:
    if row.get("status") == "todo":
        return "todo"
    if row.get("status") == "runner_failed" or row.get("error"):
        return "runner_failed"

    stage_order = (
        ("parse_ok", "parse_failed"),
        ("check_ok", "check_failed"),
        ("emit_ok", "emit_failed"),
        ("lint_ok", "lint_failed"),
        ("sv_lint_ok", "lint_failed"),
        ("sim_ok", "sim_failed"),
        ("protocol_ok", "protocol_failed"),
        ("formal_ok", "formal_failed"),
        ("synth_ok", "synth_failed"),
    )
    for field, label in stage_order:
        if row.get(field) is False:
            return label

    if row_passed(row):
        return "passed"
    if row.get("status") == "check_failed":
        return "check_failed"
    return "unknown"


def pass_at_k(rows: list[dict[str, Any]], k: int) -> float:
    by_task: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        task_id = str(row.get("task_id", "unknown"))
        by_task.setdefault(task_id, []).append(row)
    if not by_task:
        return 0.0
    passed = sum(1 for task_rows in by_task.values() if any(row_passed(row) for row in task_rows[:k]))
    return round(passed / len(by_task) * 100, 1)


def failure_taxonomy(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    primary: Counter[str] = Counter(primary_failure(row) for row in rows)
    stage_failures: Counter[str] = Counter()
    code_counts: Counter[str] = Counter()
    stage_fields = (
        ("parse_ok", "parse_failed"),
        ("check_ok", "check_failed"),
        ("emit_ok", "emit_failed"),
        ("lint_ok", "lint_failed"),
        ("sv_lint_ok", "lint_failed"),
        ("sim_ok", "sim_failed"),
        ("protocol_ok", "protocol_failed"),
        ("formal_ok", "formal_failed"),
        ("synth_ok", "synth_failed"),
    )
    for row in rows:
        for field, label in stage_fields:
            if row.get(field) is False:
                stage_failures[label] += 1
        code_counts.update(diagnostic_codes(row))
    return {
        "primary_failure_counts": dict(sorted(primary.items())),
        "stage_failure_counts": dict(sorted(stage_failures.items())),
        "diagnostic_code_counts": dict(sorted(code_counts.items())),
    }


def requirement_summary(rows: list[dict[str, Any]]) -> dict[str, dict[str, int]]:
    required: dict[str, int] = {}
    passed: dict[str, int] = {}
    trace_available = 0
    trace_disabled = 0
    for field in REQUIREMENT_FIELDS:
        required[field] = sum(1 for row in rows if row.get(field) is True)
        passed[field] = sum(
            1 for row in rows if row.get(field) is True and row_passed(row)
        )
    for row in rows:
        if row.get("trace_available") is True:
            trace_available += 1
        elif row.get("trace_available") is False:
            trace_disabled += 1
    return {
        "required_counts": required,
        "passed_counts": passed,
        "artifact_counts": {
            "trace_available_true": trace_available,
            "trace_available_false": trace_disabled,
        },
    }


def main(path: str | Path) -> None:
    rows: list[dict[str, Any]] = []
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"Warning: skipping malformed JSON line", file=sys.stderr)

    if not rows:
        print(json.dumps({"error": "no valid rows found"}))
        return

    # Basic counts
    by_status: Counter[str] = Counter(r.get("status", "unknown") for r in rows)
    by_target: Counter[str] = Counter(r.get("target", "unknown") for r in rows)
    by_category: Counter[str] = Counter(r.get("category", "unknown") for r in rows)

    # Pass rates
    evaluated_rows = [
        row
        for row in rows
        if row.get("status") in {"check_pass", "check_failed", "replay_pass", "replay_failed"}
    ]
    pass_count = sum(1 for row in evaluated_rows if row_passed(row))
    pass_rate = (pass_count / len(evaluated_rows) * 100) if evaluated_rows else None

    # Model stats (live mode)
    live_rows = [r for r in rows if r.get("model")]
    if live_rows:
        models = set(r.get("model", "") for r in live_rows)
        total_calls = sum(r.get("model_calls", 1) for r in live_rows)
        runner_failed_count = sum(1 for r in live_rows if r.get("status") == "runner_failed")
        total_repairs = sum(
            r.get("repair_iters", r.get("repair_iterations", 0)) for r in live_rows
        )
        mean_repairs = total_repairs / len(live_rows)
        avg_chars = (
            sum(r.get("source_chars", 0) for r in live_rows) / len(live_rows)
            if live_rows else 0
        )
        sv_lint_ok_count = sum(
            1 for r in live_rows if r.get("lint_ok", r.get("sv_lint_ok")) is True
        )
    else:
        models = set()
        total_calls = 0
        total_repairs = 0
        avg_chars = 0
        mean_repairs = 0
        sv_lint_ok_count = 0

    summary: dict[str, Any] = {
        "total_tasks": len(rows),
        "status_counts": dict(by_status),
        "target_counts": dict(by_target),
        "category_counts": dict(by_category),
        "pass_at_1_pct": pass_at_k(rows, 1),
        "pass_at_5_pct": pass_at_k(rows, 5),
        "failure_taxonomy": failure_taxonomy(rows),
        "requirements": requirement_summary(rows),
    }
    if pass_rate is not None:
        summary["check_pass_rate_pct"] = round(pass_rate, 1)

    if live_rows:
        summary["live_model"] = {
            "models": sorted(models),
            "live_row_count": len(live_rows),
            "runner_failed_count": runner_failed_count,
            "evaluated_live_row_count": len(live_rows) - runner_failed_count,
            "total_model_calls": total_calls,
            "total_repair_iterations": total_repairs,
            "mean_repair_iterations": round(mean_repairs, 2),
            "avg_source_chars": round(avg_chars, 0),
            "sv_lint_ok_count": sv_lint_ok_count,
            "sv_lint_ok_of": len(live_rows),
            "all_ok": runner_failed_count == 0,
            "claim_boundary": "live_benchmark_pilot_not_completed_multi_model_benchmark",
        }

    v2_rows = [r for r in rows if r.get("schema") == "ravel.benchmark.result.v2"]
    if v2_rows:
        summary["stage_counts"] = {
            "parse_ok": sum(1 for r in v2_rows if r.get("parse_ok") is True),
            "check_ok": sum(1 for r in v2_rows if r.get("check_ok") is True),
            "emit_ok": sum(1 for r in v2_rows if r.get("emit_ok") is True),
            "lint_ok": sum(1 for r in v2_rows if r.get("lint_ok") is True),
            "sim_ok": sum(1 for r in v2_rows if r.get("sim_ok") is True),
            "protocol_ok": sum(1 for r in v2_rows if r.get("protocol_ok") is True),
            "formal_ok": sum(1 for r in v2_rows if r.get("formal_ok") is True),
            "synth_ok": sum(1 for r in v2_rows if r.get("synth_ok") is True),
        }
        sim_status_counts = Counter(
            str(r["sim_status"])
            for r in v2_rows
            if r.get("sim_status") is not None
        )
        if sim_status_counts:
            summary["sim_status_counts"] = dict(sorted(sim_status_counts.items()))
        lint_status_counts = Counter(
            str(r.get("lint_status") or r.get("sv_lint_status"))
            for r in v2_rows
            if r.get("lint_status") is not None
            or r.get("sv_lint_status") is not None
        )
        if lint_status_counts:
            summary["lint_status_counts"] = dict(sorted(lint_status_counts.items()))

    print(json.dumps(summary, indent=2, sort_keys=True))

    if "--verbose" in sys.argv or "-v" in sys.argv:
        print("\n## Per-task detail", file=sys.stderr)
        for r in rows:
            task_id = r.get("task_id", "?")
            status = r.get("status", "?")
            target = r.get("target", "?")
            ok = r.get("check_ok", r.get("ok"))
            codes = r.get("diagnostic_codes", [])
            print(f"  {task_id:20s} {status:15s} {target:15s} ok={ok} codes={codes}", file=sys.stderr)


if __name__ == "__main__":
    args = parse_args()
    main(args.jsonl)
