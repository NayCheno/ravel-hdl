#!/usr/bin/env python3
"""Post-validate existing trace-repair feedback rows.

This script is intentionally separate from the live LLM runner: the host can run
provider calls with local proxy settings, while Docker or a machine with EDA
tools can later validate the repaired RavelHDL sources with emit-sv plus
verification/synthesis tools.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    from trace_repair_ablation_pilot import (
        DEFAULT_POST_VALIDATION_DIR,
        ROOT,
        ensure_ravelc,
        post_validation_stage,
        relative,
        run_post_validation,
    )
except ModuleNotFoundError:
    from scripts.trace_repair_ablation_pilot import (
        DEFAULT_POST_VALIDATION_DIR,
        ROOT,
        ensure_ravelc,
        post_validation_stage,
        relative,
        run_post_validation,
    )


DEFAULT_INPUT_JSONL = (
    ROOT / "build" / "evidence" / "trace_repair_ablation_pilot.jsonl"
)
DEFAULT_JSONL = ROOT / "build" / "evidence" / "trace_repair_post_validation.jsonl"
DEFAULT_SUMMARY = (
    ROOT / "build" / "evidence" / "trace_repair_post_validation_summary.json"
)


def resolve_path(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_number}: row is not a JSON object")
        rows.append(payload)
    return rows


def eligible_row(row: dict[str, Any], conditions: set[str] | None) -> bool:
    condition = row.get("condition")
    if not isinstance(condition, str):
        return False
    if conditions is not None and condition not in conditions:
        return False
    return (
        row.get("status") == "repair_pass"
        and row.get("ok") is True
        and post_validation_stage(condition) is not None
        and isinstance(row.get("source_path"), str)
    )


def post_validation_row(
    source: dict[str, Any],
    validation: dict[str, Any] | None,
    *,
    input_jsonl: Path,
) -> dict[str, Any]:
    condition = str(source.get("condition", "unknown"))
    stage = post_validation_stage(condition)
    return {
        "schema": "ravel.live_repair.result.v1",
        "mode": "trace_repair_post_validation",
        "input_jsonl": relative(input_jsonl),
        "case_id": source.get("case_id") if isinstance(source.get("case_id"), str) else None,
        "task_id": source.get("task_id") if isinstance(source.get("task_id"), str) else None,
        "condition": condition,
        "fixture": source.get("fixture") if isinstance(source.get("fixture"), str) else None,
        "initial_source_path": source.get("initial_source_path")
        if isinstance(source.get("initial_source_path"), str)
        else None,
        "status": "post_validated" if validation is not None else "post_validation_failed",
        "ok": source.get("ok") if isinstance(source.get("ok"), bool) else None,
        "phase": source.get("phase") if isinstance(source.get("phase"), str) else None,
        "repair_iters": source.get("repair_iters")
        if isinstance(source.get("repair_iters"), int)
        else None,
        "max_iters": source.get("max_iters") if isinstance(source.get("max_iters"), int) else None,
        "per_call_token_budget": source.get("per_call_token_budget")
        if isinstance(source.get("per_call_token_budget"), int)
        else None,
        "token_budget": source.get("token_budget")
        if isinstance(source.get("token_budget"), int)
        else None,
        "model": source.get("model") if isinstance(source.get("model"), str) else None,
        "client": source.get("client") if isinstance(source.get("client"), str) else None,
        "requested_client": source.get("requested_client")
        if isinstance(source.get("requested_client"), str)
        else None,
        "trace_available": source.get("trace_available")
        if isinstance(source.get("trace_available"), bool)
        else None,
        "trace_feedback_available": source.get("trace_feedback_available")
        if isinstance(source.get("trace_feedback_available"), bool)
        else None,
        "verification_feedback_available": source.get("verification_feedback_available")
        if isinstance(source.get("verification_feedback_available"), bool)
        else None,
        "synthesis_feedback_available": source.get("synthesis_feedback_available")
        if isinstance(source.get("synthesis_feedback_available"), bool)
        else None,
        "source_path": source.get("source_path")
        if isinstance(source.get("source_path"), str)
        else None,
        "post_validation_stage": stage,
        "post_validation_ok": validation.get("all_ok") if validation is not None else False,
        "post_validation_artifact": validation.get("artifact_path")
        if validation is not None
        else None,
        "error": None if validation is not None else "post-validation did not run",
    }


def summarize(
    rows: list[dict[str, Any]],
    *,
    input_jsonl: Path,
    out_jsonl: Path,
) -> dict[str, Any]:
    validation_rows = [
        row for row in rows if isinstance(row.get("post_validation_ok"), bool)
    ]
    stage_counts = Counter(
        str(row.get("post_validation_stage", "unknown")) for row in validation_rows
    )
    status_counts = Counter(str(row.get("status", "unknown")) for row in rows)
    tool_missing_count = 0
    emit_failed_count = 0
    for row in validation_rows:
        artifact = row.get("post_validation_artifact")
        if not isinstance(artifact, str):
            continue
        artifact_path = resolve_path(Path(artifact))
        if not artifact_path.is_file():
            continue
        payload = json.loads(artifact_path.read_text(encoding="utf-8"))
        if payload.get("emit", {}).get("ok") is not True:
            emit_failed_count += 1
        if payload.get("tool", {}).get("available") is not True:
            tool_missing_count += 1
    passes = sum(1 for row in validation_rows if row.get("post_validation_ok") is True)
    return {
        "schema": "ravel.trace_repair.post_validation.summary.v1",
        "input_jsonl": relative(input_jsonl),
        "jsonl": relative(out_jsonl),
        "row_count": len(rows),
        "post_validation_count": len(validation_rows),
        "post_validation_passes": passes,
        "post_validation_pass_rate": round(passes / len(validation_rows), 4)
        if validation_rows
        else None,
        "post_validation_stage_counts": dict(sorted(stage_counts.items())),
        "status_counts": dict(sorted(status_counts.items())),
        "emit_failed_count": emit_failed_count,
        "tool_missing_count": tool_missing_count,
        "all_ok": bool(validation_rows) and passes == len(validation_rows),
        "claim_boundary": (
            "Supplemental post-validation only. It reuses existing live repair "
            "outputs and does not perform additional LLM repair calls."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Post-validate existing trace-repair feedback rows"
    )
    parser.add_argument("--input-jsonl", type=Path, default=DEFAULT_INPUT_JSONL)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--artifact-dir", type=Path, default=DEFAULT_POST_VALIDATION_DIR)
    parser.add_argument("--ravelc", type=Path, help="Path to ravelc/ravel binary")
    parser.add_argument(
        "--condition",
        action="append",
        help="Condition to post-validate. Defaults to all feedback conditions.",
    )
    parser.add_argument("--limit", type=int, help="Maximum eligible rows to validate")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    input_jsonl = resolve_path(args.input_jsonl)
    out_jsonl = resolve_path(args.out_jsonl)
    summary_path = resolve_path(args.summary)
    artifact_dir = resolve_path(args.artifact_dir)
    conditions = set(args.condition) if args.condition else None
    ravelc = resolve_path(args.ravelc) if args.ravelc else ensure_ravelc()

    try:
        input_rows = load_jsonl(input_jsonl)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"trace repair post-validation failed: {exc}", file=sys.stderr)
        return 1

    rows: list[dict[str, Any]] = []
    eligible = [row for row in input_rows if eligible_row(row, conditions)]
    if args.limit is not None:
        eligible = eligible[: args.limit]

    for row in eligible:
        source_path = resolve_path(Path(str(row["source_path"])))
        validation = run_post_validation(
            condition=str(row["condition"]),
            case_id=str(row.get("case_id", "unknown")),
            task_id=str(row.get("task_id", "unknown")),
            source_path=source_path,
            ravelc=ravelc,
            artifact_dir=artifact_dir,
            label=out_jsonl.stem,
        )
        rows.append(post_validation_row(row, validation, input_jsonl=input_jsonl))

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    summary = summarize(rows, input_jsonl=input_jsonl, out_jsonl=out_jsonl)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "Trace repair post-validation: "
        f"{summary['post_validation_count']} rows, "
        f"{summary['post_validation_passes']} passed, "
        f"summary {relative(summary_path)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
