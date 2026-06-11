#!/usr/bin/env python3
"""Compute pairwise agreement for LLM-as-reviewer pilot rows."""

from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "ravel.llm_review_agreement.v1"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def parse_labeled_path(value: str) -> tuple[str, Path]:
    if "=" not in value:
        path = Path(value)
        return path.stem, path
    label, raw_path = value.split("=", 1)
    label = label.strip()
    if not label:
        raise ValueError(f"empty reviewer label in {value!r}")
    return label, Path(raw_path)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_no}: expected JSON object")
        rows.append(payload)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def bool_value(row: dict[str, Any], field: str) -> bool | None:
    value = row.get(field)
    return value if isinstance(value, bool) else None


def numeric_value(row: dict[str, Any], field: str) -> float | None:
    value = row.get(field)
    return float(value) if isinstance(value, (int, float)) else None


def mean(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def agreement_rate(matches: int, total: int) -> float | None:
    if total <= 0:
        return None
    return round(matches / total, 4)


def reviewer_id(row: dict[str, Any], fallback: str) -> str:
    participant = row.get("participant_id")
    if isinstance(participant, str) and participant:
        return participant
    model = row.get("model")
    if isinstance(model, str) and model:
        return f"llm:{model}"
    return fallback


def pair_stats(
    left_label: str,
    left_rows: dict[tuple[str, str], dict[str, Any]],
    right_label: str,
    right_rows: dict[tuple[str, str], dict[str, Any]],
) -> dict[str, Any]:
    keys = sorted(set(left_rows) & set(right_rows))
    bug_matches = 0
    reported_matches = 0
    bug_total = 0
    reported_total = 0
    confidence_deltas: list[float] = []
    disagreements: list[dict[str, Any]] = []
    by_arm: dict[str, dict[str, Any]] = {}

    for key in keys:
        task_id, arm = key
        left = left_rows[key]
        right = right_rows[key]
        left_bug = bool_value(left, "bug_found")
        right_bug = bool_value(right, "bug_found")
        left_reported = bool_value(left, "reviewer_reported_bug")
        right_reported = bool_value(right, "reviewer_reported_bug")
        left_conf = numeric_value(left, "confidence_likert_1_5")
        right_conf = numeric_value(right, "confidence_likert_1_5")

        arm_stats = by_arm.setdefault(
            arm,
            {
                "matched_item_count": 0,
                "bug_found_agreement_count": 0,
                "bug_found_comparable_count": 0,
                "reported_bug_agreement_count": 0,
                "reported_bug_comparable_count": 0,
                "confidence_abs_deltas": [],
            },
        )
        arm_stats["matched_item_count"] += 1

        if left_bug is not None and right_bug is not None:
            bug_total += 1
            arm_stats["bug_found_comparable_count"] += 1
            if left_bug == right_bug:
                bug_matches += 1
                arm_stats["bug_found_agreement_count"] += 1
            else:
                disagreements.append(
                    {
                        "task_id": task_id,
                        "arm": arm,
                        "field": "bug_found",
                        left_label: left_bug,
                        right_label: right_bug,
                    }
                )
        if left_reported is not None and right_reported is not None:
            reported_total += 1
            arm_stats["reported_bug_comparable_count"] += 1
            if left_reported == right_reported:
                reported_matches += 1
                arm_stats["reported_bug_agreement_count"] += 1
            elif len(disagreements) < 25:
                disagreements.append(
                    {
                        "task_id": task_id,
                        "arm": arm,
                        "field": "reviewer_reported_bug",
                        left_label: left_reported,
                        right_label: right_reported,
                    }
                )
        if left_conf is not None and right_conf is not None:
            delta = abs(left_conf - right_conf)
            confidence_deltas.append(delta)
            arm_stats["confidence_abs_deltas"].append(delta)

    arm_payload: dict[str, Any] = {}
    for arm, payload in sorted(by_arm.items()):
        arm_payload[arm] = {
            "matched_item_count": payload["matched_item_count"],
            "bug_found_agreement_rate": agreement_rate(
                payload["bug_found_agreement_count"],
                payload["bug_found_comparable_count"],
            ),
            "reported_bug_agreement_rate": agreement_rate(
                payload["reported_bug_agreement_count"],
                payload["reported_bug_comparable_count"],
            ),
            "mean_confidence_abs_delta": mean(payload["confidence_abs_deltas"]),
        }

    return {
        "reviewers": [left_label, right_label],
        "matched_item_count": len(keys),
        "bug_found_agreement_count": bug_matches,
        "bug_found_comparable_count": bug_total,
        "bug_found_agreement_rate": agreement_rate(bug_matches, bug_total),
        "reported_bug_agreement_count": reported_matches,
        "reported_bug_comparable_count": reported_total,
        "reported_bug_agreement_rate": agreement_rate(reported_matches, reported_total),
        "mean_confidence_abs_delta": mean(confidence_deltas),
        "by_arm": arm_payload,
        "disagreements": disagreements[:25],
    }


def build_summary(inputs: list[tuple[str, Path, list[dict[str, Any]]]]) -> dict[str, Any]:
    by_reviewer: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
    merged_rows: list[dict[str, Any]] = []
    runner_failed_count = 0
    for label, _path, rows in inputs:
        for index, row in enumerate(rows):
            updated = dict(row)
            updated["reviewer_label"] = label
            updated["agreement_input_index"] = index
            merged_rows.append(updated)
            status = updated.get("status")
            if status == "runner_failed":
                runner_failed_count += 1
            if status not in {None, "review_scored"}:
                continue
            task_id = updated.get("task_id")
            arm = updated.get("arm")
            if not isinstance(task_id, str) or not isinstance(arm, str):
                continue
            key = (task_id, arm)
            reviewer = reviewer_id(updated, label)
            by_reviewer.setdefault(reviewer, {})[key] = updated

    pairwise = [
        pair_stats(left, by_reviewer[left], right, by_reviewer[right])
        for left, right in itertools.combinations(sorted(by_reviewer), 2)
    ]
    matched_counts = [entry["matched_item_count"] for entry in pairwise]
    return {
        "schema": SCHEMA,
        "status": "agreement_results_available" if pairwise else "insufficient_reviewers",
        "input_jsonl": [
            {"label": label, "path": relative(path), "row_count": len(rows)}
            for label, path, rows in inputs
        ],
        "row_count": len(merged_rows),
        "runner_failed_count": runner_failed_count,
        "reviewer_count": len(by_reviewer),
        "reviewers": sorted(by_reviewer),
        "pairwise": pairwise,
        "acceptance": {
            "has_at_least_two_reviewers": len(by_reviewer) >= 2,
            "has_matched_items": any(count > 0 for count in matched_counts),
            "runner_failed_count_zero": runner_failed_count == 0,
            "claim_status": "llm_review_agreement_not_human_participant_evidence",
        },
        "claim_boundary": (
            "LLM reviewer agreement is automation evidence only; it does not "
            "count as completed human-review participants or prove review superiority."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize LLM reviewer agreement")
    parser.add_argument(
        "--input",
        action="append",
        required=True,
        help="Reviewer JSONL input as label=path. Repeat for multiple reviewers.",
    )
    parser.add_argument("--out-jsonl", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    inputs: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for raw in args.input:
        label, path = parse_labeled_path(raw)
        full_path = path if path.is_absolute() else ROOT / path
        inputs.append((label, full_path, read_jsonl(full_path)))

    summary = build_summary(inputs)
    merged_rows: list[dict[str, Any]] = []
    for label, _path, rows in inputs:
        for index, row in enumerate(rows):
            updated = dict(row)
            updated["reviewer_label"] = label
            updated["agreement_input_index"] = index
            merged_rows.append(updated)

    write_jsonl(args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl, merged_rows)
    out_summary = args.summary if args.summary.is_absolute() else ROOT / args.summary
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "LLM review agreement: "
        f"{summary['reviewer_count']} reviewer(s), {len(summary['pairwise'])} pair(s), "
        f"summary {relative(out_summary)}"
    )
    return 0 if summary["acceptance"]["has_at_least_two_reviewers"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
