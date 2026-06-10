#!/usr/bin/env python3
"""Summarize the human-review pilot registry into a deterministic evidence file.

This validates that the study protocol is internally consistent and packages a
paper-facing summary without claiming completed participant data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "human_review_study.json"
DEFAULT_OUT = ROOT / "build" / "evidence" / "human_review_summary.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_registry(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.human_review_study.v1":
        raise ValueError(f"unexpected human review schema: {payload.get('schema')!r}")
    return payload


def validate_registry(payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    pilot = payload.get("pilot_target")
    if not isinstance(pilot, dict):
        errors.append("missing pilot_target")
    else:
        completed = pilot.get("completed_participants")
        min_participants = pilot.get("participants_min")
        max_participants = pilot.get("participants_max")
        if not isinstance(completed, int) or completed < 0:
            errors.append("pilot_target.completed_participants must be a non-negative integer")
        if not isinstance(min_participants, int) or not isinstance(max_participants, int):
            errors.append("pilot_target participants_min/max must be integers")
        elif min_participants > max_participants:
            errors.append("pilot_target participants_min exceeds participants_max")

    arms = payload.get("arms")
    arm_names: set[str] = set()
    if not isinstance(arms, list) or not arms:
        errors.append("arms must be a non-empty list")
    else:
        names = [arm.get("name") for arm in arms if isinstance(arm, dict)]
        if sorted(names) != sorted({name for name in names if isinstance(name, str)}):
            errors.append("arm names must be unique strings")
        arm_names = {name for name in names if isinstance(name, str)}

    tasks = payload.get("tasks")
    if not isinstance(tasks, list) or not tasks:
        errors.append("tasks must be a non-empty list")
    else:
        for task in tasks:
            if not isinstance(task, dict):
                errors.append("task entry is not an object")
                continue
            task_id = task.get("task_id", "<unknown>")
            for field in (
                "task_id",
                "category",
                "ground_truth_bug",
                "bug_fixture",
                "source_location",
                "representations",
            ):
                if field not in task:
                    errors.append(f"{task_id}: missing {field}")

            bug_fixture = task.get("bug_fixture")
            if isinstance(bug_fixture, str) and not (ROOT / bug_fixture).exists():
                errors.append(f"{task_id}: missing bug_fixture file {bug_fixture}")

            source_location = task.get("source_location")
            if not isinstance(source_location, dict):
                errors.append(f"{task_id}: source_location must be an object")
            else:
                source_file = source_location.get("file")
                if isinstance(source_file, str) and not (ROOT / source_file).exists():
                    errors.append(f"{task_id}: missing source_location file {source_file}")

            representations = task.get("representations")
            if not isinstance(representations, dict):
                errors.append(f"{task_id}: representations must be an object")
            else:
                for arm_name in arm_names:
                    if arm_name not in representations:
                        errors.append(f"{task_id}: missing representation for arm {arm_name}")
                        continue
                    rep_path = representations.get(arm_name)
                    if isinstance(rep_path, str) and not (ROOT / rep_path).exists():
                        errors.append(f"{task_id}: missing representation file {rep_path}")

    metrics = payload.get("metrics")
    if not isinstance(metrics, list) or not metrics:
        errors.append("metrics must be a non-empty list")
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


def numeric_values(rows: list[dict[str, Any]], field: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        value = row.get(field)
        if isinstance(value, (int, float)):
            values.append(float(value))
    return values


def median(values: list[float]) -> float | None:
    ordered = sorted(values)
    if not ordered:
        return None
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return sum(values) / len(values)


def validate_result_rows(
    rows: list[dict[str, Any]],
    arm_names: set[str],
    task_ids: set[str],
) -> list[str]:
    errors: list[str] = []
    for index, row in enumerate(rows, 1):
        participant = row.get("participant_id")
        if not isinstance(participant, str) or not participant:
            errors.append(f"result row {index}: missing participant_id")
        arm = row.get("arm")
        if not isinstance(arm, str) or arm not in arm_names:
            errors.append(f"result row {index}: unknown arm {arm!r}")
        task_id = row.get("task_id")
        if not isinstance(task_id, str) or task_id not in task_ids:
            errors.append(f"result row {index}: unknown task_id {task_id!r}")
        bug_found = row.get("bug_found")
        if not isinstance(bug_found, bool):
            errors.append(f"result row {index}: bug_found must be boolean")
    return errors


def is_scored_review(row: dict[str, Any]) -> bool:
    """Return whether a review row should contribute to review metrics.

    Older hand-written fixtures did not always record a status field. Treat
    those as scored rows for compatibility, but keep explicit runner/provider
    failures out of review-time and bug-finding accuracy denominators.
    """
    status = row.get("status")
    return status is None or status == "review_scored"


def summarize_results(
    rows: list[dict[str, Any]],
    arm_names: set[str],
) -> dict[str, Any]:
    by_arm: dict[str, dict[str, Any]] = {}
    for arm in sorted(arm_names):
        arm_rows = [row for row in rows if row.get("arm") == arm]
        review_times = numeric_values(arm_rows, "review_time_seconds")
        first_bug_times = numeric_values(arm_rows, "time_to_first_bug_seconds")
        confidence = numeric_values(arm_rows, "confidence_likert_1_5")
        bug_rows = [row for row in arm_rows if isinstance(row.get("bug_found"), bool)]
        by_arm[arm] = {
            "row_count": len(arm_rows),
            "participant_count": len(
                {
                    row.get("participant_id")
                    for row in arm_rows
                    if isinstance(row.get("participant_id"), str)
                }
            ),
            "bug_finding_accuracy": (
                sum(1 for row in bug_rows if row.get("bug_found") is True)
                / len(bug_rows)
                if bug_rows
                else None
            ),
            "median_review_time_seconds": median(review_times),
            "median_time_to_first_bug_seconds": median(first_bug_times),
            "mean_confidence_likert_1_5": mean(confidence),
        }
    return by_arm


def reviewer_type(row: dict[str, Any]) -> str:
    value = row.get("reviewer_type", "human")
    return value if isinstance(value, str) and value else "human"


def summarize(
    payload: dict[str, Any],
    result_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    arms = payload.get("arms", []) if isinstance(payload.get("arms"), list) else []
    tasks = payload.get("tasks", []) if isinstance(payload.get("tasks"), list) else []
    pilot = (
        payload.get("pilot_target", {})
        if isinstance(payload.get("pilot_target"), dict)
        else {}
    )
    ethics = payload.get("ethics", {}) if isinstance(payload.get("ethics"), dict) else {}
    errors = validate_registry(payload)
    result_rows = result_rows or []
    arm_names = {
        arm["name"]
        for arm in arms
        if isinstance(arm, dict) and isinstance(arm.get("name"), str)
    }
    task_ids = {
        task["task_id"]
        for task in tasks
        if isinstance(task, dict) and isinstance(task.get("task_id"), str)
    }
    errors.extend(validate_result_rows(result_rows, arm_names, task_ids))

    tasks_by_arm: dict[str, int] = {}
    for arm in arms:
        if isinstance(arm, dict) and isinstance(arm.get("name"), str):
            name = arm["name"]
            tasks_by_arm[name] = sum(
                1
                for task in tasks
                if isinstance(task, dict)
                and isinstance(task.get("representations"), dict)
                and name in task["representations"]
            )
    reviewer_type_counts: dict[str, int] = {}
    row_status_counts: dict[str, int] = {}
    for row in result_rows:
        kind = reviewer_type(row)
        reviewer_type_counts[kind] = reviewer_type_counts.get(kind, 0) + 1
        status_value = row.get("status", "unknown")
        status = status_value if isinstance(status_value, str) and status_value else "unknown"
        row_status_counts[status] = row_status_counts.get(status, 0) + 1

    human_rows = [row for row in result_rows if reviewer_type(row) != "llm"]
    llm_rows = [row for row in result_rows if reviewer_type(row) == "llm"]
    scored_rows = [row for row in result_rows if is_scored_review(row)]
    completed_participants = len(
        {
            row.get("participant_id")
            for row in human_rows
            if is_scored_review(row)
            if isinstance(row.get("participant_id"), str)
        }
    )
    completed_llm_reviewers = len(
        {
            row.get("participant_id")
            for row in llm_rows
            if isinstance(row.get("participant_id"), str)
        }
    )
    pilot_with_results = dict(pilot)
    if human_rows:
        pilot_with_results["completed_participants"] = completed_participants
    if llm_rows and not human_rows:
        claim_status = "llm_review_pilot_not_human_participant_evidence"
        status = "llm_review_results_available"
    elif completed_participants >= 8:
        claim_status = "pilot_results_available"
        status = "pilot_results_available"
    elif result_rows:
        claim_status = "insufficient_participants_for_superiority_claim"
        status = "pilot_results_available"
    else:
        claim_status = "insufficient_participants_for_superiority_claim"
        status = payload.get("status", "unknown")
    return {
        "schema": "ravel.human_review_summary.v1",
        "status": status,
        "pilot_target": pilot_with_results,
        "arm_count": len(tasks_by_arm),
        "task_count": len(tasks),
        "tasks_by_arm": tasks_by_arm,
        "result_row_count": len(result_rows),
        "scored_result_row_count": len(scored_rows),
        "completed_participants": completed_participants,
        "completed_llm_reviewers": completed_llm_reviewers,
        "reviewer_type_counts": dict(sorted(reviewer_type_counts.items())),
        "row_status_counts": dict(sorted(row_status_counts.items())),
        "analysis_by_arm": summarize_results(scored_rows, arm_names) if scored_rows else {},
        "acceptance": {
            "completed_participants_ge_8": completed_participants >= 8,
            "has_anonymous_raw_results": bool(result_rows),
            "claim_status": claim_status,
        },
        "metrics": payload.get("metrics", []),
        "experience_controls": payload.get("experience_controls", []),
        "ethics": {
            "collect_personally_identifying_information": ethics.get(
                "collect_personally_identifying_information"
            ),
            "irb_required": ethics.get("irb_required"),
        },
        "all_ok": not errors,
        "errors": errors,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize human-review pilot registry")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument(
        "--results",
        type=Path,
        help="Optional anonymous JSONL review results.",
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = summarize(load_registry(args.registry), load_result_rows(args.results))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if summary["errors"]:
        print(f"human review summary failed: {len(summary['errors'])} errors", file=sys.stderr)
        return 1
    print(f"human review summary: {summary['task_count']} tasks, output {relative(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
