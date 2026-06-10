#!/usr/bin/env python3
"""Summarize the trace-localization registry into paper-facing tables.

This is a registry/evidence smoke: it validates that each injected-error case has
ground-truth source coordinates and produces a deterministic confusion-matrix
skeleton. It does not claim completed repair experiments.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "trace_localization.json"
DEFAULT_OUT = ROOT / "build" / "evidence" / "trace_localization_summary.json"
STAGE_ALIASES = {
    "check": "checker",
}


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_registry(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.trace_localization.v1":
        raise ValueError(f"unexpected trace localization schema: {payload.get('schema')!r}")
    return payload


def validate_case(case: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    case_id = str(case.get("case_id", "<unknown>"))
    source = case.get("source_path")
    if not isinstance(source, str) or not source:
        errors.append(f"{case_id}: missing source_path")
    elif not (ROOT / source).exists():
        errors.append(f"{case_id}: source_path does not exist: {source}")

    location = case.get("ground_truth_source_location")
    if not isinstance(location, dict):
        errors.append(f"{case_id}: missing ground_truth_source_location")
    else:
        for field in ("file", "line", "column"):
            if field not in location:
                errors.append(f"{case_id}: ground_truth_source_location missing {field}")
        if isinstance(location.get("file"), str) and location.get("file") != source:
            errors.append(f"{case_id}: ground_truth file does not match source_path")

    signals = case.get("expected_signal")
    if not isinstance(signals, list) or not signals:
        errors.append(f"{case_id}: missing expected_signal")
    return errors


def load_result_rows(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_no}: result row must be an object")
        rows.append(payload)
    return rows


def location_matches(predicted: object, ground_truth: dict[str, Any]) -> bool:
    if not isinstance(predicted, dict):
        return False
    return (
        predicted.get("file") == ground_truth.get("file")
        and predicted.get("line") == ground_truth.get("line")
    )


def ranked_locations(row: dict[str, Any]) -> list[dict[str, Any]]:
    value = row.get("predicted_locations", [])
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def is_scored_prediction(row: dict[str, Any]) -> bool:
    """Return whether a result row should contribute to localization metrics.

    Older hand-written result fixtures did not record a status field. Treat
    those as scored predictions for backwards compatibility, but keep explicit
    runner/provider failures out of accuracy and MRR denominators.
    """
    status = row.get("status")
    return status is None or status == "prediction_scored"


def normalize_predicted_stage(value: object, known_stages: set[str]) -> str:
    if not isinstance(value, str):
        return "unknown"
    stage = STAGE_ALIASES.get(value.strip().lower(), value.strip().lower())
    if stage in known_stages:
        return stage
    return "unknown"


def reciprocal_rank(
    locations: list[dict[str, Any]],
    ground_truth: dict[str, Any],
) -> float:
    for index, location in enumerate(locations, 1):
        if location_matches(location, ground_truth):
            return 1.0 / index
    return 0.0


def summarize(
    registry: dict[str, Any],
    result_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cases = registry.get("cases", [])
    if not isinstance(cases, list):
        raise ValueError("trace localization cases must be a list")
    result_rows = result_rows or []
    result_by_case = {str(row.get("case_id")): row for row in result_rows}
    attempt_count = len(result_rows)

    errors: list[str] = []
    stages = sorted({str(case.get("error_stage", "unknown")) for case in cases if isinstance(case, dict)})
    known_stages = set(stages)
    confusion = {stage: {other: 0 for other in stages} for stage in stages}
    rows: list[dict[str, Any]] = []
    evaluated_rows: list[dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, dict):
            errors.append("case entry is not an object")
            continue
        errors.extend(validate_case(case))
        stage = str(case.get("error_stage", "unknown"))
        result = result_by_case.get(str(case.get("case_id")))
        predicted_stage = None
        locations: list[dict[str, Any]] = []
        top1 = False
        top3 = False
        mrr = 0.0
        result_status = None
        if result is not None:
            result_status = result.get("status")
        if result is not None and is_scored_prediction(result):
            predicted_stage = normalize_predicted_stage(
                result.get("predicted_stage", "unknown"),
                known_stages,
            )
            locations = ranked_locations(result)
            ground_truth = case.get("ground_truth_source_location", {})
            if isinstance(ground_truth, dict):
                top1 = bool(locations and location_matches(locations[0], ground_truth))
                top3 = any(
                    location_matches(location, ground_truth)
                    for location in locations[:3]
                )
                mrr = reciprocal_rank(locations, ground_truth)
            evaluated_rows.append(
                {
                    "case_id": case.get("case_id"),
                    "condition": result.get("condition"),
                    "top1": top1,
                    "top3": top3,
                    "mrr": mrr,
                    "repair_ok": result.get("repair_ok"),
                    "repair_iters": result.get("repair_iters"),
                    "token_budget": result.get("token_budget"),
                    "model": result.get("model"),
                }
            )
        confusion.setdefault(stage, {other: 0 for other in stages})
        if predicted_stage is not None:
            confusion[stage][predicted_stage] = confusion[stage].get(predicted_stage, 0) + 1
        rows.append(
            {
                "case_id": case.get("case_id"),
                "error_stage": stage,
                "predicted_stage": predicted_stage,
                "top1": top1 if result is not None else None,
                "top3": top3 if result is not None else None,
                "reciprocal_rank": mrr if result is not None else None,
                "source_path": case.get("source_path"),
                "expected_signal": case.get("expected_signal"),
                "ground_truth_source_location": case.get("ground_truth_source_location"),
                "trace_artifacts": case.get("trace_artifacts", []),
                "result_status": result_status,
            }
        )
    prediction_count = len(evaluated_rows)
    repair_rows = [row for row in evaluated_rows if row.get("repair_ok") is not None]

    return {
        "schema": "ravel.trace_localization_summary.v1",
        "status": (
            "results_available"
            if prediction_count
            else "registry_smoke_no_repair_experiment"
        ),
        "case_count": len(rows),
        "attempt_count": attempt_count,
        "prediction_count": prediction_count,
        "stages": stages,
        "confusion_matrix": confusion,
        "top1_accuracy": (
            sum(1 for row in evaluated_rows if row["top1"]) / prediction_count
            if prediction_count
            else None
        ),
        "top3_accuracy": (
            sum(1 for row in evaluated_rows if row["top3"]) / prediction_count
            if prediction_count
            else None
        ),
        "mean_reciprocal_rank": (
            sum(float(row["mrr"]) for row in evaluated_rows) / prediction_count
            if prediction_count
            else None
        ),
        "repair_pass_rate": (
            sum(1 for row in repair_rows if row.get("repair_ok") is True) / len(repair_rows)
            if repair_rows
            else None
        ),
        "median_repair_iters": median_int(
            [row.get("repair_iters") for row in repair_rows]
        ),
        "localization_accuracy": (
            sum(1 for row in evaluated_rows if row["top1"]) / prediction_count
            if prediction_count
            else None
        ),
        "rows": rows,
        "errors": errors,
        "all_ok": not errors and bool(rows),
    }


def median_int(values: list[object]) -> float | None:
    nums = sorted(int(value) for value in values if isinstance(value, int))
    if not nums:
        return None
    mid = len(nums) // 2
    if len(nums) % 2:
        return float(nums[mid])
    return (nums[mid - 1] + nums[mid]) / 2


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize trace-localization registry")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument(
        "--results",
        type=Path,
        help="Optional JSONL predictions with case_id and predicted_locations.",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = summarize(load_registry(args.registry), load_result_rows(args.results))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if summary["errors"]:
        print(f"trace localization summary failed: {len(summary['errors'])} errors", file=sys.stderr)
        return 1
    print(f"trace localization summary: {summary['case_count']} cases, output {relative(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
