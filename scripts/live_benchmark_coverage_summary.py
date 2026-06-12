#!/usr/bin/env python3
"""Audit live paired benchmark task coverage against benchmark_v1.

This script does not score model quality. It answers a narrower P4 question:
which benchmark_v1 Ravel-target tasks and categories have actually appeared in
completed paired Ravel/direct-SV live campaigns. The summary is intentionally
conservative so repeated runs over the same first-20 shard do not look like
full benchmark coverage.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ROW_SCHEMA = "ravel.live_benchmark_coverage.result.v1"
SUMMARY_SCHEMA = "ravel.live_benchmark_coverage.summary.v1"
DEFAULT_BENCHMARK = ROOT / "benchmarks" / "benchmark_v1.csv"
DEFAULT_SCAN_DIR = ROOT / "build" / "benchmarks"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "live_benchmark_coverage_summary.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "live_benchmark_coverage_summary.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(path)}: expected JSON object")
    return payload


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_no}: expected JSON object row")
        rows.append(payload)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def load_benchmark(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]
    return {row["task_id"]: row for row in rows if row.get("target", "ravel") == "ravel"}


def label_path(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("input must use LABEL=PATH")
    label, raw_path = value.split("=", 1)
    label = label.strip()
    if not label:
        raise argparse.ArgumentTypeError("label must be non-empty")
    return label, resolve(Path(raw_path.strip()))


def scan_paired_summaries(scan_dir: Path) -> list[tuple[str, Path]]:
    if not scan_dir.is_dir():
        return []
    summaries: list[tuple[str, Path]] = []
    for path in sorted(scan_dir.glob("*paired_summary.json")):
        label = path.name.removesuffix("_paired_summary.json")
        summaries.append((label, path))
    return summaries


def row_task_ids(path: Path) -> tuple[set[str], Counter[str], set[str], int]:
    rows = load_jsonl(path)
    task_ids: set[str] = set()
    categories: Counter[str] = Counter()
    models: set[str] = set()
    runner_failed = 0
    for row in rows:
        task_id = str(row.get("task_id") or "")
        if task_id:
            task_ids.add(task_id)
        category = str(row.get("category") or "")
        if task_id and category:
            categories[category] += 1
        model = str(row.get("model") or "")
        if model:
            models.add(model)
        if row.get("status") == "runner_failed":
            runner_failed += 1
    return task_ids, categories, models, runner_failed


def paired_coverage_row(
    label: str,
    path: Path,
    benchmark_rows: dict[str, dict[str, str]],
) -> dict[str, Any]:
    payload = load_json(path)
    if payload.get("schema") != "ravel.paired_live_benchmark_summary.v1":
        raise ValueError(f"{relative(path)}: not a paired live benchmark summary")

    acceptance = payload.get("acceptance")
    if not isinstance(acceptance, dict):
        acceptance = {}
    arms = [arm for arm in payload.get("arms", []) if isinstance(arm, dict)]
    arm_names = {str(arm.get("name")) for arm in arms}
    task_ids_by_arm: dict[str, list[str]] = {}
    models: set[str] = set()
    runner_failed_count = 0
    category_rows: Counter[str] = Counter()

    for arm in arms:
        arm_name = str(arm.get("name") or "unknown")
        jsonl_value = arm.get("jsonl_path")
        if not isinstance(jsonl_value, str):
            continue
        jsonl_path = resolve(Path(jsonl_value))
        if not jsonl_path.is_file():
            continue
        task_ids, categories, arm_models, runner_failed = row_task_ids(jsonl_path)
        task_ids_by_arm[arm_name] = sorted(task_ids)
        models.update(arm_models)
        runner_failed_count += runner_failed
        category_rows.update(categories)

    if task_ids_by_arm:
        common_tasks = set.intersection(*(set(ids) for ids in task_ids_by_arm.values()))
        union_tasks = set.union(*(set(ids) for ids in task_ids_by_arm.values()))
    else:
        common_tasks = set()
        union_tasks = set()
    benchmark_task_ids = set(benchmark_rows)
    covered_benchmark_tasks = sorted(common_tasks & benchmark_task_ids)
    category_counts: Counter[str] = Counter(
        benchmark_rows[task_id].get("category", "") for task_id in covered_benchmark_tasks
    )
    required_arms = {"ravel_canonical", "direct_systemverilog"}
    complete = (
        acceptance.get("all_ok") is True
        and runner_failed_count == 0
        and required_arms.issubset(arm_names)
        and bool(covered_benchmark_tasks)
    )
    return {
        "schema": ROW_SCHEMA,
        "label": label,
        "source_path": relative(path),
        "models": sorted(models),
        "arm_names": sorted(arm_names),
        "matched_task_count": int(payload.get("matched_task_count", 0) or 0),
        "pass_at_k": payload.get("pass_at_k"),
        "union_task_count": len(union_tasks),
        "covered_benchmark_task_count": len(covered_benchmark_tasks),
        "covered_benchmark_task_ids": covered_benchmark_tasks,
        "covered_category_counts": dict(sorted(category_counts.items())),
        "row_category_counts": dict(sorted(category_rows.items())),
        "runner_failed_count": runner_failed_count,
        "acceptance": {
            "paired_summary_all_ok": acceptance.get("all_ok") is True,
            "has_required_arms": required_arms.issubset(arm_names),
            "runner_failed_count_zero": runner_failed_count == 0,
            "counts_toward_coverage": complete,
        },
        "claim_boundary": (
            "Counts toward coverage only if the paired summary is all_ok, has "
            "Ravel canonical and direct SystemVerilog arms, and has no runner failures."
        ),
    }


def build_summary(
    rows: list[dict[str, Any]],
    benchmark_rows: dict[str, dict[str, str]],
    *,
    benchmark_path: Path,
) -> dict[str, Any]:
    covered_by_task: dict[str, set[str]] = defaultdict(set)
    covered_categories: Counter[str] = Counter()
    complete_rows = [row for row in rows if row["acceptance"]["counts_toward_coverage"]]
    for row in complete_rows:
        for task_id in row["covered_benchmark_task_ids"]:
            covered_by_task[task_id].update(row["models"])
    for task_id in covered_by_task:
        covered_categories[benchmark_rows[task_id].get("category", "")] += 1

    total_categories = Counter(row.get("category", "") for row in benchmark_rows.values())
    uncovered_task_ids = sorted(set(benchmark_rows) - set(covered_by_task))
    category_coverage = []
    for category in sorted(total_categories):
        covered = covered_categories.get(category, 0)
        total = total_categories[category]
        category_coverage.append(
            {
                "category": category,
                "covered_tasks": covered,
                "total_tasks": total,
                "covered_pct": round((covered / total) * 100.0, 4) if total else None,
            }
        )

    covered_count = len(covered_by_task)
    total_count = len(benchmark_rows)
    full_coverage = total_count > 0 and covered_count == total_count
    if full_coverage:
        claim_status = "full_benchmark_v1_live_paired_coverage_available"
    elif covered_count > 0:
        claim_status = "partial_benchmark_v1_live_paired_coverage_available"
    else:
        claim_status = "no_live_paired_benchmark_coverage"
    return {
        "schema": SUMMARY_SCHEMA,
        "benchmark": relative(benchmark_path),
        "claim_boundary": (
            "Coverage is based on completed paired live campaign artifacts only. "
            "It does not score correctness superiority, statistical significance, "
            "pass@5 sufficiency, or full benchmark completion unless every "
            "Ravel-target benchmark_v1 task is covered."
        ),
        "claim_status": claim_status,
        "paired_summary_count": len(rows),
        "complete_paired_summary_count": len(complete_rows),
        "benchmark_ravel_task_count": total_count,
        "covered_ravel_task_count": covered_count,
        "covered_pct": round((covered_count / total_count) * 100.0, 4)
        if total_count
        else None,
        "covered_task_ids": sorted(covered_by_task),
        "uncovered_task_count": len(uncovered_task_ids),
        "uncovered_task_ids": uncovered_task_ids,
        "covered_model_count_by_task": {
            task_id: len(models) for task_id, models in sorted(covered_by_task.items())
        },
        "category_coverage": category_coverage,
        "acceptance": {
            "full_benchmark_v1_coverage": full_coverage,
            "has_any_completed_paired_coverage": covered_count > 0,
            "coverage_rows_have_claim_boundaries": all(
                bool(row.get("claim_boundary")) for row in rows
            ),
        },
        "all_ok": True,
        "results": rows,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Audit live paired benchmark coverage against benchmark_v1"
    )
    parser.add_argument("--benchmark", type=Path, default=DEFAULT_BENCHMARK)
    parser.add_argument("--scan-dir", type=Path, default=DEFAULT_SCAN_DIR)
    parser.add_argument("--paired", action="append", type=label_path)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    benchmark_path = resolve(args.benchmark)
    scan_dir = resolve(args.scan_dir)
    paired_inputs = args.paired if args.paired is not None else scan_paired_summaries(scan_dir)
    benchmark_rows = load_benchmark(benchmark_path)
    rows = [
        paired_coverage_row(label, resolve(path), benchmark_rows)
        for label, path in paired_inputs
        if resolve(path).is_file()
    ]
    summary = build_summary(rows, benchmark_rows, benchmark_path=benchmark_path)
    write_jsonl(resolve(args.out_jsonl), rows)
    summary_path = resolve(args.summary)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "live benchmark coverage summary: "
        f"{summary['covered_ravel_task_count']}/{summary['benchmark_ravel_task_count']} "
        f"Ravel-target tasks covered, claim_status={summary['claim_status']}, "
        f"summary {relative(summary_path)}"
    )


if __name__ == "__main__":
    main()
