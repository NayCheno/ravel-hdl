#!/usr/bin/env python3
"""Aggregate completed LLM-as-reviewer pilot evidence.

The human-review protocol remains the source of truth for real participant
claims. This script packages LLM reviewer rows as the current P6 surrogate
review gate: useful for prompt/model stability and automated review scoring,
but not evidence for human-review superiority.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    from human_review_summary import load_registry, summarize as summarize_human_review
    from llm_review_agreement import build_summary as build_agreement_summary
    from llm_review_agreement import parse_labeled_path, read_jsonl
except ModuleNotFoundError:
    from scripts.human_review_summary import (
        load_registry,
        summarize as summarize_human_review,
    )
    from scripts.llm_review_agreement import (
        build_summary as build_agreement_summary,
        parse_labeled_path,
        read_jsonl,
    )


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "human_review_study.json"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "llm_review_evidence_merged.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "llm_review_evidence_summary.json"
DEFAULT_HUMAN_SUMMARY = (
    ROOT / "build" / "evidence" / "human_review_summary_llm_review_evidence.json"
)
DEFAULT_INPUTS = [
    "mimo=build/evidence/llm_review_pilot_mimo_v2_5_20260611_1024.jsonl",
    "kimi=build/evidence/llm_review_pilot_kimi_k2_5_20260611.jsonl",
    "mimo_pro=build/evidence/llm_review_pilot_mimo_v2_5_pro_20260611.jsonl",
]


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def resolve(path: Path) -> Path:
    return path if path.is_absolute() else ROOT / path


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def expected_item_count(registry: dict[str, Any]) -> int:
    arms = registry.get("arms", [])
    tasks = registry.get("tasks", [])
    return (
        len(arms) * len(tasks)
        if isinstance(arms, list) and isinstance(tasks, list)
        else 0
    )


def reviewer_label_from_row(row: dict[str, Any], fallback: str) -> str:
    participant = row.get("participant_id")
    if isinstance(participant, str) and participant:
        return participant
    model = row.get("model")
    if isinstance(model, str) and model:
        return f"llm:{model}"
    return fallback


def status_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(
        sorted(
            Counter(
                str(row.get("status", "unknown")) if row.get("status") else "unknown"
                for row in rows
            ).items()
        )
    )


def input_summary(
    label: str,
    path: Path,
    rows: list[dict[str, Any]],
    *,
    expected_items: int,
) -> dict[str, Any]:
    scored_rows = [row for row in rows if row.get("status") in {None, "review_scored"}]
    runner_failed = [row for row in rows if row.get("status") == "runner_failed"]
    reviewers = sorted({reviewer_label_from_row(row, label) for row in scored_rows})
    arms = sorted(
        {
            str(row.get("arm"))
            for row in scored_rows
            if isinstance(row.get("arm"), str)
        }
    )
    task_ids = sorted(
        {
            str(row.get("task_id"))
            for row in scored_rows
            if isinstance(row.get("task_id"), str)
        }
    )
    return {
        "label": label,
        "path": relative(path),
        "row_count": len(rows),
        "scored_row_count": len(scored_rows),
        "runner_failed_count": len(runner_failed),
        "reviewers": reviewers,
        "arm_count": len(arms),
        "task_count": len(task_ids),
        "status_counts": status_counts(rows),
        "complete_for_protocol": expected_items > 0
        and len(scored_rows) == expected_items
        and len(runner_failed) == 0,
    }


def build_summary(
    *,
    registry: dict[str, Any],
    registry_path: Path,
    inputs: list[tuple[str, Path, list[dict[str, Any]]]],
    merged_rows: list[dict[str, Any]],
    out_jsonl: Path,
    human_summary: dict[str, Any],
) -> dict[str, Any]:
    expected_items = expected_item_count(registry)
    input_summaries = [
        input_summary(label, path, rows, expected_items=expected_items)
        for label, path, rows in inputs
    ]
    complete_inputs = [
        item for item in input_summaries if item["complete_for_protocol"] is True
    ]
    agreement = build_agreement_summary(inputs) if len(inputs) >= 2 else None
    reviewer_count = (
        agreement.get("reviewer_count", 0)
        if isinstance(agreement, dict)
        else len(
            {
                reviewer_label_from_row(row, "unknown")
                for row in merged_rows
                if row.get("status") in {None, "review_scored"}
            }
        )
    )
    runner_failed_count = sum(
        int(item["runner_failed_count"]) for item in input_summaries
    )
    all_selected_complete = bool(inputs) and len(complete_inputs) == len(inputs)
    return {
        "schema": "ravel.llm_review_evidence.summary.v1",
        "status": "llm_review_evidence_available" if inputs else "skipped_no_inputs",
        "jsonl": relative(out_jsonl),
        "registry": relative(registry_path),
        "expected_items_per_reviewer": expected_items,
        "input_count": len(inputs),
        "inputs": input_summaries,
        "row_count": len(merged_rows),
        "scored_row_count": sum(
            1 for row in merged_rows if row.get("status") in {None, "review_scored"}
        ),
        "runner_failed_count": runner_failed_count,
        "reviewer_count": reviewer_count,
        "completed_llm_reviewers": len(complete_inputs),
        "completed_participants": human_summary.get("completed_participants", 0),
        "reviewer_type_counts": human_summary.get("reviewer_type_counts", {}),
        "analysis_by_arm": human_summary.get("analysis_by_arm", {}),
        "agreement": agreement,
        "acceptance": {
            "has_three_llm_reviewers": reviewer_count >= 3,
            "all_selected_reviewers_complete": all_selected_complete,
            "runner_failed_count_zero": runner_failed_count == 0,
            "has_pairwise_agreement": bool(
                agreement
                and agreement.get("acceptance", {}).get("has_at_least_two_reviewers")
            ),
            "human_participant_claim_disabled": human_summary.get(
                "completed_participants", 0
            )
            == 0,
            "llm_surrogate_review_gate_satisfied": reviewer_count >= 3
            and all_selected_complete
            and runner_failed_count == 0
            and bool(
                agreement
                and agreement.get("acceptance", {}).get("has_at_least_two_reviewers")
            ),
            "claim_status": "llm_review_surrogate_gate_satisfied",
        },
        "claim_boundary": (
            "LLM reviewer rows are the current P6 surrogate review evidence "
            "for reviewer-prompt stability and automated review scoring. They "
            "do not count as human participants and must not be used to claim "
            "human-review superiority."
        ),
        "all_ok": bool(inputs)
        and all_selected_complete
        and runner_failed_count == 0
        and bool(agreement),
    }


def load_inputs(raw_inputs: list[str]) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    inputs: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for raw in raw_inputs:
        label, raw_path = parse_labeled_path(raw)
        path = resolve(raw_path)
        if not path.is_file():
            continue
        inputs.append((label, path, read_jsonl(path)))
    return inputs


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aggregate LLM reviewer evidence")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument(
        "--input",
        action="append",
        help=(
            "Reviewer JSONL input as label=path. Repeat for multiple reviewers. "
            "Defaults to the three completed 2026-06-11 reviewer pilots when present."
        ),
    )
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--human-summary", type=Path, default=DEFAULT_HUMAN_SUMMARY)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    registry_path = resolve(args.registry)
    out_jsonl = resolve(args.out_jsonl)
    summary_path = resolve(args.summary)
    human_summary_path = resolve(args.human_summary)
    registry = load_registry(registry_path)
    inputs = load_inputs(args.input or DEFAULT_INPUTS)

    merged_rows: list[dict[str, Any]] = []
    for label, _path, rows in inputs:
        for index, row in enumerate(rows):
            updated = dict(row)
            updated["reviewer_label"] = label
            updated["evidence_input_index"] = index
            merged_rows.append(updated)

    write_jsonl(out_jsonl, merged_rows)
    human_summary = summarize_human_review(registry, merged_rows)
    human_summary_path.parent.mkdir(parents=True, exist_ok=True)
    human_summary_path.write_text(
        json.dumps(human_summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    summary = build_summary(
        registry=registry,
        registry_path=registry_path,
        inputs=inputs,
        merged_rows=merged_rows,
        out_jsonl=out_jsonl,
        human_summary=human_summary,
    )
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "LLM review evidence summary: "
        f"{summary['reviewer_count']} reviewer(s), "
        f"{summary['scored_row_count']} scored rows, "
        f"summary {relative(summary_path)}"
    )
    return 0


def main_with_args_for_test(argv: list[str]) -> int:
    return main(argv)


if __name__ == "__main__":
    sys.exit(main())
