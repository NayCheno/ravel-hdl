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


def summarize(payload: dict[str, Any]) -> dict[str, Any]:
    arms = payload.get("arms", []) if isinstance(payload.get("arms"), list) else []
    tasks = payload.get("tasks", []) if isinstance(payload.get("tasks"), list) else []
    pilot = (
        payload.get("pilot_target", {})
        if isinstance(payload.get("pilot_target"), dict)
        else {}
    )
    ethics = payload.get("ethics", {}) if isinstance(payload.get("ethics"), dict) else {}
    errors = validate_registry(payload)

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
    return {
        "schema": "ravel.human_review_summary.v1",
        "status": payload.get("status", "unknown"),
        "pilot_target": pilot,
        "arm_count": len(tasks_by_arm),
        "task_count": len(tasks),
        "tasks_by_arm": tasks_by_arm,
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
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = summarize(load_registry(args.registry))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if summary["errors"]:
        print(f"human review summary failed: {len(summary['errors'])} errors", file=sys.stderr)
        return 1
    print(f"human review summary: {summary['task_count']} tasks, output {relative(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
