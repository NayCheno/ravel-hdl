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


def summarize(registry: dict[str, Any]) -> dict[str, Any]:
    cases = registry.get("cases", [])
    if not isinstance(cases, list):
        raise ValueError("trace localization cases must be a list")

    errors: list[str] = []
    stages = sorted({str(case.get("error_stage", "unknown")) for case in cases if isinstance(case, dict)})
    confusion = {stage: {other: 0 for other in stages} for stage in stages}
    rows: list[dict[str, Any]] = []
    for case in cases:
        if not isinstance(case, dict):
            errors.append("case entry is not an object")
            continue
        errors.extend(validate_case(case))
        stage = str(case.get("error_stage", "unknown"))
        # Registry smoke has ground truth but no model predictions; predicted stage
        # is set to the injected stage to make the table shape deterministic.
        predicted_stage = stage
        confusion.setdefault(stage, {other: 0 for other in stages})
        confusion[stage][predicted_stage] = confusion[stage].get(predicted_stage, 0) + 1
        rows.append(
            {
                "case_id": case.get("case_id"),
                "error_stage": stage,
                "predicted_stage": predicted_stage,
                "source_path": case.get("source_path"),
                "expected_signal": case.get("expected_signal"),
                "ground_truth_source_location": case.get("ground_truth_source_location"),
                "trace_artifacts": case.get("trace_artifacts", []),
            }
        )

    return {
        "schema": "ravel.trace_localization_summary.v1",
        "status": "registry_smoke_no_repair_experiment",
        "case_count": len(rows),
        "stages": stages,
        "confusion_matrix": confusion,
        "localization_accuracy": 1.0 if rows and not errors else None,
        "rows": rows,
        "errors": errors,
        "all_ok": not errors and bool(rows),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize trace-localization registry")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = summarize(load_registry(args.registry))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if summary["errors"]:
        print(f"trace localization summary failed: {len(summary['errors'])} errors", file=sys.stderr)
        return 1
    print(f"trace localization summary: {summary['case_count']} cases, output {relative(args.out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
