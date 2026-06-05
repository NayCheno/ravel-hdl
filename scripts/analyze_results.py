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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize RavelHDL benchmark JSONL results."
    )
    parser.add_argument("jsonl", help="Path to a benchmark result JSONL file.")
    parser.add_argument("--verbose", "-v", action="store_true",
                        help="Print per-task detail.")
    return parser.parse_args()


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
    check_pass = by_status.get("check_pass", 0)
    check_fail = by_status.get("check_failed", 0)
    total = check_pass + check_fail
    pass_rate = (check_pass / total * 100) if total > 0 else None

    # Model stats (live mode)
    live_rows = [r for r in rows if "model" in r]
    if live_rows:
        models = set(r.get("model", "") for r in live_rows)
        total_calls = sum(r.get("model_calls", 1) for r in live_rows)
        total_repairs = sum(r.get("repair_iterations", 0) for r in live_rows)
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
        sv_lint_ok_count = 0

    summary: dict[str, Any] = {
        "total_tasks": len(rows),
        "status_counts": dict(by_status),
        "target_counts": dict(by_target),
        "category_counts": dict(by_category),
    }
    if pass_rate is not None:
        summary["check_pass_rate_pct"] = round(pass_rate, 1)

    if live_rows:
        summary["live_model"] = {
            "models": sorted(models),
            "total_model_calls": total_calls,
            "total_repair_iterations": total_repairs,
            "avg_source_chars": round(avg_chars, 0),
            "sv_lint_ok_count": sv_lint_ok_count,
            "sv_lint_ok_of": len(live_rows),
        }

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
