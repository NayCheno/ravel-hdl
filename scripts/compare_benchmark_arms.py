#!/usr/bin/env python3
"""Compare benchmark JSONL arms with confidence intervals.

This script summarizes executed benchmark result files. It does not run models
or tools, and it does not turn small smoke runs into paper-level evidence.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    from analyze_results import diagnostic_codes, primary_failure, row_passed
except ModuleNotFoundError:  # pragma: no cover - exercised when imported as scripts.*
    from scripts.analyze_results import diagnostic_codes, primary_failure, row_passed


ROOT = Path(__file__).resolve().parents[1]
STAGE_FIELDS = (
    "parse_ok",
    "check_ok",
    "emit_ok",
    "lint_ok",
    "sim_ok",
    "protocol_ok",
    "formal_ok",
    "synth_ok",
)


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{relative(path)}:{line_no}: invalid JSONL row: {exc}") from exc
        if not isinstance(payload, dict):
            raise SystemExit(f"{relative(path)}:{line_no}: row must be a JSON object")
        rows.append(payload)
    return rows


def wilson(successes: int, total: int, z: float = 1.96) -> dict[str, object]:
    if total <= 0:
        return {
            "successes": successes,
            "total": total,
            "rate_pct": None,
            "ci95_low_pct": None,
            "ci95_high_pct": None,
        }
    phat = successes / total
    z2 = z * z
    denom = 1 + z2 / total
    center = (phat + z2 / (2 * total)) / denom
    margin = z * ((phat * (1 - phat) + z2 / (4 * total)) / total) ** 0.5 / denom
    return {
        "successes": successes,
        "total": total,
        "rate_pct": round(phat * 100, 1),
        "ci95_low_pct": round(max(0.0, center - margin) * 100, 1),
        "ci95_high_pct": round(min(1.0, center + margin) * 100, 1),
    }


def task_pass_count(rows: list[dict[str, Any]], k: int) -> tuple[int, int]:
    by_task: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_task.setdefault(str(row.get("task_id", "unknown")), []).append(row)
    passed = sum(
        1 for task_rows in by_task.values() if any(row_passed(row) for row in task_rows[:k])
    )
    return passed, len(by_task)


def stage_rates(rows: list[dict[str, Any]]) -> dict[str, dict[str, object]]:
    rates: dict[str, dict[str, object]] = {}
    for field in STAGE_FIELDS:
        observed = [row for row in rows if row.get(field) is not None]
        successes = sum(1 for row in observed if row.get(field) is True)
        rates[field] = wilson(successes, len(observed))
    return rates


def live_stats(rows: list[dict[str, Any]]) -> dict[str, object]:
    live_rows = [row for row in rows if row.get("model")]
    repairs = [
        int(row.get("repair_iters", row.get("repair_iterations", 0)) or 0)
        for row in live_rows
    ]
    calls = [int(row.get("model_calls", 0) or 0) for row in live_rows]
    runner_failed_count = sum(1 for row in live_rows if row.get("status") == "runner_failed")
    if not live_rows:
        return {
            "models": [],
            "live_row_count": 0,
            "runner_failed_count": 0,
            "evaluated_live_row_count": 0,
            "all_ok": True,
            "total_model_calls": 0,
            "mean_repair_iterations": None,
            "median_repair_iterations": None,
            "claim_boundary": "no_live_rows",
        }
    return {
        "models": sorted({str(row.get("model")) for row in live_rows}),
        "live_row_count": len(live_rows),
        "runner_failed_count": runner_failed_count,
        "evaluated_live_row_count": len(live_rows) - runner_failed_count,
        "all_ok": runner_failed_count == 0,
        "total_model_calls": sum(calls),
        "mean_repair_iterations": round(sum(repairs) / len(repairs), 2),
        "median_repair_iterations": statistics.median(repairs),
        "claim_boundary": "live_benchmark_pilot_not_completed_multi_model_benchmark",
    }


def status_counts(rows: list[dict[str, Any]], field: str) -> dict[str, int]:
    counts = Counter(str(row[field]) for row in rows if row.get(field) is not None)
    return dict(sorted(counts.items()))


def summarize_arm(name: str, path: Path, rows: list[dict[str, Any]]) -> dict[str, object]:
    pass1_successes, pass1_total = task_pass_count(rows, 1)
    pass5_successes, pass5_total = task_pass_count(rows, 5)
    row_successes = sum(1 for row in rows if row_passed(row))
    failures = Counter(primary_failure(row) for row in rows)
    codes: Counter[str] = Counter()
    for row in rows:
        codes.update(diagnostic_codes(row))
    return {
        "name": name,
        "path": relative(path),
        "row_count": len(rows),
        "task_count": pass1_total,
        "target_counts": status_counts(rows, "target"),
        "category_counts": status_counts(rows, "category"),
        "status_counts": status_counts(rows, "status"),
        "row_pass_rate": wilson(row_successes, len(rows)),
        "pass_at_1": wilson(pass1_successes, pass1_total),
        "pass_at_5": wilson(pass5_successes, pass5_total),
        "stage_rates": stage_rates(rows),
        "failure_counts": dict(sorted(failures.items())),
        "diagnostic_code_counts": dict(sorted(codes.items())),
        "lint_status_counts": status_counts(rows, "lint_status")
        or status_counts(rows, "sv_lint_status"),
        "sim_status_counts": status_counts(rows, "sim_status"),
        "live_model": live_stats(rows),
    }


def rate_delta(left: dict[str, object], right: dict[str, object], key: str) -> float | None:
    left_rate = (left.get(key) or {}).get("rate_pct") if isinstance(left.get(key), dict) else None
    right_rate = (right.get(key) or {}).get("rate_pct") if isinstance(right.get(key), dict) else None
    if not isinstance(left_rate, (int, float)) or not isinstance(right_rate, (int, float)):
        return None
    return round(float(right_rate) - float(left_rate), 1)


def compare_pairs(arms: list[dict[str, object]]) -> list[dict[str, object]]:
    if len(arms) < 2:
        return []
    baseline = arms[0]
    pairs: list[dict[str, object]] = []
    for arm in arms[1:]:
        pairs.append(
            {
                "baseline": baseline["name"],
                "candidate": arm["name"],
                "delta_row_pass_rate_pct": rate_delta(baseline, arm, "row_pass_rate"),
                "delta_pass_at_1_pct": rate_delta(baseline, arm, "pass_at_1"),
                "delta_pass_at_5_pct": rate_delta(baseline, arm, "pass_at_5"),
                "claim_boundary": "descriptive_delta_only_not_significance_claim",
            }
        )
    return pairs


def parse_arm(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("--arm must use NAME=PATH")
    name, raw_path = value.split("=", 1)
    name = name.strip()
    if not name:
        raise argparse.ArgumentTypeError("arm name must be non-empty")
    path = Path(raw_path.strip())
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"arm path does not exist: {raw_path}")
    return name, path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare executed benchmark JSONL arms with Wilson confidence intervals"
    )
    parser.add_argument(
        "--arm",
        action="append",
        type=parse_arm,
        required=True,
        help="Arm descriptor NAME=PATH. Repeat for multiple arms; the first arm is the pairwise baseline.",
    )
    parser.add_argument("--out", type=Path, help="Optional JSON output path.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    arm_summaries = [
        summarize_arm(name, path, load_jsonl(path)) for name, path in args.arm
    ]
    summary = {
        "schema": "ravel.benchmark_arm_comparison.v1",
        "status": "executed_rows_descriptive_summary",
        "arm_count": len(arm_summaries),
        "arms": arm_summaries,
        "pairwise": compare_pairs(arm_summaries),
    }
    text = json.dumps(summary, indent=2, sort_keys=True) + "\n"
    if args.out:
        out = args.out if args.out.is_absolute() else ROOT / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"benchmark arm comparison: wrote {relative(out)}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
