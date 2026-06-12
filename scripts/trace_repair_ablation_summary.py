#!/usr/bin/env python3
"""Aggregate trace-localization and repair-ablation evidence.

This script does not call an LLM. It reads raw JSONL artifacts that were already
produced by live pilots and writes a derived row-level JSONL plus a summary. The
summary is intentionally strict: localization evidence and repair evidence are
reported separately unless the raw rows prove a paired trace/no-trace repair
ablation.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "trace_localization.json"
DEFAULT_EVIDENCE_DIR = ROOT / "build" / "evidence"
DEFAULT_JSONL = DEFAULT_EVIDENCE_DIR / "trace_repair_ablation_summary.jsonl"
DEFAULT_SUMMARY = DEFAULT_EVIDENCE_DIR / "trace_repair_ablation_summary.json"

DEFAULT_TRACE_INPUTS = [
    (
        "trace_feedback_with_check_json",
        DEFAULT_EVIDENCE_DIR
        / "llm_trace_localization_pilot_mimo_v2_5_trace_20260611.jsonl",
    ),
    (
        "no_trace_feedback_with_check_json",
        DEFAULT_EVIDENCE_DIR
        / "llm_trace_localization_pilot_mimo_v2_5_no_trace_20260611.jsonl",
    ),
]
DEFAULT_REPAIR_INPUTS = [
    ("default_release_live_repair", DEFAULT_EVIDENCE_DIR / "live_repair.jsonl"),
    (
        "mimo_v2_5_live_repair_20260611",
        DEFAULT_EVIDENCE_DIR / "live_repair_mimo_v2_5_20260611.jsonl",
    ),
]
DEFAULT_REPAIR_GLOBS = [
    "trace_repair_ablation_pilot*.jsonl",
    "trace_repair_post_validation*.jsonl",
]

STAGE_ALIASES = {"check": "checker"}


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(path)} must contain a JSON object")
    return payload


def load_trace_registry(path: Path) -> dict[str, Any]:
    payload = load_json(path)
    if payload.get("schema") != "ravel.trace_localization.v1":
        raise ValueError(f"unexpected trace localization schema in {relative(path)}")
    cases = payload.get("cases")
    if not isinstance(cases, list):
        raise ValueError(f"{relative(path)} must contain a cases list")
    return payload


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_no}: JSONL row must be an object")
        rows.append(payload)
    return rows


def parse_labeled_path(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("expected LABEL=PATH")
    label, raw_path = value.split("=", 1)
    if not label.strip():
        raise argparse.ArgumentTypeError("LABEL must not be empty")
    if not raw_path.strip():
        raise argparse.ArgumentTypeError("PATH must not be empty")
    return label.strip(), Path(raw_path)


def existing_defaults(defaults: list[tuple[str, Path]]) -> list[tuple[str, Path]]:
    return [(label, path) for label, path in defaults if path.is_file()]


def normalize_stage(value: object, known_stages: set[str]) -> str:
    if not isinstance(value, str):
        return "unknown"
    stage = STAGE_ALIASES.get(value.strip().lower(), value.strip().lower())
    if stage in known_stages:
        return stage
    return "unknown"


def location_matches(predicted: object, ground_truth: object) -> bool:
    if not isinstance(predicted, dict) or not isinstance(ground_truth, dict):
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


def reciprocal_rank(locations: list[dict[str, Any]], ground_truth: object) -> float:
    for index, location in enumerate(locations, 1):
        if location_matches(location, ground_truth):
            return 1.0 / index
    return 0.0


def score_locations(
    locations: list[dict[str, Any]],
    ground_truth: object,
) -> dict[str, object]:
    if not isinstance(ground_truth, dict):
        return {"evaluable": False, "top1": None, "top3": None, "mrr": None}
    top1 = bool(locations and location_matches(locations[0], ground_truth))
    top3 = any(location_matches(location, ground_truth) for location in locations[:3])
    return {
        "evaluable": True,
        "top1": top1,
        "top3": top3,
        "mrr": reciprocal_rank(locations, ground_truth),
    }


def is_scored_prediction(row: dict[str, Any]) -> bool:
    status = row.get("status")
    return status is None or status == "prediction_scored"


def numeric(value: object) -> float | int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return None


def median_number(values: list[object]) -> float | None:
    nums = [float(value) for value in values if numeric(value) is not None]
    if not nums:
        return None
    return float(median(nums))


def mean_number(values: list[object]) -> float | None:
    nums = [float(value) for value in values if numeric(value) is not None]
    if not nums:
        return None
    return round(sum(nums) / len(nums), 4)


def sum_numeric_int(rows: list[dict[str, Any]], key: str) -> int | None:
    nums = [float(value) for row in rows if (value := numeric(row.get(key))) is not None]
    if not nums:
        return None
    return int(sum(nums))


def true_rate(rows: list[dict[str, Any]], key: str) -> float | None:
    usable = [row for row in rows if isinstance(row.get(key), bool)]
    if not usable:
        return None
    return round(sum(1 for row in usable if row[key] is True) / len(usable), 4)


def mrr_mean(rows: list[dict[str, Any]], key: str) -> float | None:
    nums = [float(row[key]) for row in rows if numeric(row.get(key)) is not None]
    if not nums:
        return None
    return round(sum(nums) / len(nums), 4)


def condition_from_row(row: dict[str, Any], fallback: str) -> str:
    condition = row.get("condition")
    return condition if isinstance(condition, str) and condition else fallback


def bool_or_none(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def as_str_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, str)]


def trace_feedback_available(row: dict[str, Any]) -> bool | None:
    for key in ("trace_feedback_available", "trace_available", "has_trace_feedback"):
        value = row.get(key)
        if isinstance(value, bool):
            return value
    return None


def classify_condition(
    condition: str,
    *,
    trace_values: list[object] | None = None,
) -> str:
    lowered = condition.lower()
    if "synthesis" in lowered or "synth" in lowered or "qor" in lowered:
        return "synthesis_feedback"
    if "verification" in lowered or "formal" in lowered or "protocol" in lowered:
        return "verification_feedback"
    if "no_trace" in lowered or "without_trace" in lowered or "trace_disabled" in lowered:
        return "no_trace"
    if trace_values and False in trace_values and True not in trace_values:
        return "no_trace"
    if "trace" in lowered:
        return "trace"
    if trace_values and True in trace_values and False not in trace_values:
        return "trace"
    return "unclassified"


def localization_result_row(
    *,
    input_label: str,
    input_path: Path,
    row: dict[str, Any],
    case: dict[str, Any],
    known_stages: set[str],
) -> dict[str, Any]:
    condition = condition_from_row(row, input_label)
    status = str(row.get("status", "prediction_scored"))
    scored = is_scored_prediction(row)
    locations = ranked_locations(row)
    source_score = score_locations(locations, case.get("ground_truth_source_location"))
    generated_score = score_locations(locations, case.get("ground_truth_generated_location"))
    failure_stage = str(case.get("error_stage", "unknown"))
    predicted_stage = (
        normalize_stage(row.get("predicted_stage", "unknown"), known_stages)
        if scored
        else "unknown"
    )
    token_budget = numeric(row.get("token_budget"))
    return {
        "schema": "ravel.trace_repair_ablation.result.v1",
        "evidence_kind": "trace_localization",
        "source_jsonl": relative(input_path),
        "input_label": input_label,
        "condition": condition,
        "case_id": case.get("case_id"),
        "task_id": None,
        "model": row.get("model") if isinstance(row.get("model"), str) else None,
        "client": row.get("client") if isinstance(row.get("client"), str) else None,
        "requested_client": row.get("requested_client")
        if isinstance(row.get("requested_client"), str)
        else None,
        "status": status,
        "prediction_scored": scored,
        "failure_stage": failure_stage,
        "predicted_stage": predicted_stage,
        "stage_top1": predicted_stage == failure_stage if scored else None,
        "trace_artifacts_in_prompt": bool_or_none(row.get("trace_artifacts_in_prompt")),
        "check_json_in_prompt": bool_or_none(row.get("check_json_in_prompt")),
        "token_budget": token_budget,
        "source_location_evaluable": source_score["evaluable"],
        "source_top1": source_score["top1"] if scored else None,
        "source_top3": source_score["top3"] if scored else None,
        "source_mrr": source_score["mrr"] if scored else None,
        "generated_location_evaluable": generated_score["evaluable"],
        "generated_top1": generated_score["top1"] if scored else None,
        "generated_top3": generated_score["top3"] if scored else None,
        "generated_mrr": generated_score["mrr"] if scored else None,
        "any_location_top1": (
            bool(source_score["top1"] or generated_score["top1"]) if scored else None
        ),
        "repair_ok": row.get("repair_ok") if isinstance(row.get("repair_ok"), bool) else None,
        "repair_iters": row.get("repair_iters")
        if isinstance(row.get("repair_iters"), int)
        else None,
        "diagnostic_codes": [],
    }


def repair_result_row(
    *,
    input_label: str,
    input_path: Path,
    row: dict[str, Any],
) -> dict[str, Any]:
    condition = condition_from_row(row, input_label)
    repair_ok = row.get("ok")
    if not isinstance(repair_ok, bool):
        repair_ok = None
    token_budget = numeric(row.get("token_budget"))
    return {
        "schema": "ravel.trace_repair_ablation.result.v1",
        "evidence_kind": "live_repair",
        "source_jsonl": relative(input_path),
        "input_label": input_label,
        "condition": condition,
        "case_id": row.get("case_id") if isinstance(row.get("case_id"), str) else None,
        "task_id": row.get("task_id") if isinstance(row.get("task_id"), str) else None,
        "model": row.get("model") if isinstance(row.get("model"), str) else None,
        "client": row.get("client") if isinstance(row.get("client"), str) else None,
        "requested_client": row.get("requested_client")
        if isinstance(row.get("requested_client"), str)
        else None,
        "status": str(row.get("status", "unknown")),
        "prediction_scored": None,
        "failure_stage": row.get("phase") if isinstance(row.get("phase"), str) else None,
        "predicted_stage": None,
        "stage_top1": None,
        "trace_artifacts_in_prompt": None,
        "trace_feedback_available": trace_feedback_available(row),
        "verification_feedback_available": bool_or_none(
            row.get("verification_feedback_available")
        ),
        "synthesis_feedback_available": bool_or_none(
            row.get("synthesis_feedback_available")
        ),
        "check_json_in_prompt": None,
        "token_budget": token_budget,
        "provider_prompt_tokens": row.get("provider_prompt_tokens")
        if isinstance(row.get("provider_prompt_tokens"), int)
        else None,
        "provider_completion_tokens": row.get("provider_completion_tokens")
        if isinstance(row.get("provider_completion_tokens"), int)
        else None,
        "provider_total_tokens": row.get("provider_total_tokens")
        if isinstance(row.get("provider_total_tokens"), int)
        else None,
        "provider_reasoning_tokens": row.get("provider_reasoning_tokens")
        if isinstance(row.get("provider_reasoning_tokens"), int)
        else None,
        "provider_request_attempts": row.get("provider_request_attempts")
        if isinstance(row.get("provider_request_attempts"), int)
        else None,
        "provider_retry_count": row.get("provider_retry_count")
        if isinstance(row.get("provider_retry_count"), int)
        else None,
        "post_validation_stage": row.get("post_validation_stage")
        if isinstance(row.get("post_validation_stage"), str)
        else None,
        "post_validation_ok": row.get("post_validation_ok")
        if isinstance(row.get("post_validation_ok"), bool)
        else None,
        "post_validation_artifact": row.get("post_validation_artifact")
        if isinstance(row.get("post_validation_artifact"), str)
        else None,
        "source_location_evaluable": None,
        "source_top1": None,
        "source_top3": None,
        "source_mrr": None,
        "generated_location_evaluable": None,
        "generated_top1": None,
        "generated_top3": None,
        "generated_mrr": None,
        "any_location_top1": None,
        "repair_ok": repair_ok,
        "repair_iters": row.get("repair_iters")
        if isinstance(row.get("repair_iters"), int)
        else None,
        "max_iters": row.get("max_iters") if isinstance(row.get("max_iters"), int) else None,
        "diagnostic_codes": as_str_list(row.get("diagnostic_codes")),
    }


def summarize_localization_condition(
    condition: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    scored = [row for row in rows if row.get("prediction_scored") is True]
    generated = [
        row
        for row in scored
        if row.get("generated_location_evaluable") is True
    ]
    repair_rows = [row for row in scored if row.get("repair_ok") is not None]
    status_counts = Counter(str(row.get("status", "unknown")) for row in rows)
    trace_values = [
        row.get("trace_artifacts_in_prompt")
        for row in rows
        if isinstance(row.get("trace_artifacts_in_prompt"), bool)
    ]
    check_values = [
        row.get("check_json_in_prompt")
        for row in rows
        if isinstance(row.get("check_json_in_prompt"), bool)
    ]
    token_budgets = [row.get("token_budget") for row in scored]
    return {
        "condition": condition,
        "condition_class": classify_condition(condition, trace_values=trace_values),
        "source_jsonl": sorted({str(row.get("source_jsonl")) for row in rows}),
        "models": sorted({str(row.get("model")) for row in rows if row.get("model")}),
        "clients": sorted({str(row.get("client")) for row in rows if row.get("client")}),
        "attempt_count": len(rows),
        "scored_prediction_count": len(scored),
        "runner_failed_count": status_counts.get("runner_failed", 0),
        "status_counts": dict(sorted(status_counts.items())),
        "failure_stage_counts": dict(
            sorted(Counter(str(row.get("failure_stage", "unknown")) for row in rows).items())
        ),
        "stage_top1_accuracy": true_rate(scored, "stage_top1"),
        "source_top1_accuracy": true_rate(scored, "source_top1"),
        "source_top3_accuracy": true_rate(scored, "source_top3"),
        "source_mean_reciprocal_rank": mrr_mean(scored, "source_mrr"),
        "generated_evaluable_count": len(generated),
        "generated_top1_accuracy": true_rate(generated, "generated_top1"),
        "generated_top3_accuracy": true_rate(generated, "generated_top3"),
        "generated_mean_reciprocal_rank": mrr_mean(generated, "generated_mrr"),
        "any_location_top1_accuracy": true_rate(scored, "any_location_top1"),
        "token_budget_total": int(sum(float(value) for value in token_budgets if numeric(value) is not None))
        if any(numeric(value) is not None for value in token_budgets)
        else None,
        "median_token_budget": median_number(token_budgets),
        "trace_artifacts_in_prompt_values": sorted(set(trace_values)),
        "check_json_in_prompt_values": sorted(set(check_values)),
        "repair_row_count": len(repair_rows),
        "repair_pass_rate": true_rate(repair_rows, "repair_ok"),
        "median_repair_iters": median_number([row.get("repair_iters") for row in repair_rows]),
    }


def summarize_repair_condition(
    condition: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    attempts = [
        row
        for row in rows
        if row.get("status") in {"repair_pass", "repair_failed"}
    ]
    status_counts = Counter(str(row.get("status", "unknown")) for row in rows)
    trace_values = [
        row.get("trace_feedback_available")
        for row in rows
        if isinstance(row.get("trace_feedback_available"), bool)
    ]
    token_budgets = [row.get("token_budget") for row in attempts]
    post_validation_rows = [
        row for row in rows if isinstance(row.get("post_validation_ok"), bool)
    ]
    return {
        "condition": condition,
        "condition_class": classify_condition(condition, trace_values=trace_values),
        "source_jsonl": sorted({str(row.get("source_jsonl")) for row in rows}),
        "models": sorted({str(row.get("model")) for row in rows if row.get("model")}),
        "clients": sorted({str(row.get("client")) for row in rows if row.get("client")}),
        "row_count": len(rows),
        "repair_attempts": len(attempts),
        "status_counts": dict(sorted(status_counts.items())),
        "repair_pass_rate": true_rate(attempts, "repair_ok"),
        "repair_passes": sum(1 for row in attempts if row.get("repair_ok") is True),
        "repair_failures": sum(1 for row in attempts if row.get("repair_ok") is False),
        "median_repair_iters": median_number([row.get("repair_iters") for row in attempts]),
        "mean_repair_iters": mean_number([row.get("repair_iters") for row in attempts]),
        "max_iters_values": sorted(
            {int(row["max_iters"]) for row in rows if isinstance(row.get("max_iters"), int)}
        ),
        "token_budget_total": int(sum(float(value) for value in token_budgets if numeric(value) is not None))
        if any(numeric(value) is not None for value in token_budgets)
        else None,
        "median_token_budget": median_number(token_budgets),
        "provider_request_attempts_total": sum_numeric_int(
            attempts, "provider_request_attempts"
        ),
        "provider_retry_count_total": sum_numeric_int(attempts, "provider_retry_count"),
        "provider_prompt_tokens_total": sum_numeric_int(
            attempts, "provider_prompt_tokens"
        ),
        "provider_completion_tokens_total": sum_numeric_int(
            attempts, "provider_completion_tokens"
        ),
        "provider_total_tokens_total": sum_numeric_int(attempts, "provider_total_tokens"),
        "provider_reasoning_tokens_total": sum_numeric_int(
            attempts, "provider_reasoning_tokens"
        ),
        "post_validation_count": len(post_validation_rows),
        "post_validation_passes": sum(
            1 for row in post_validation_rows if row.get("post_validation_ok") is True
        ),
        "post_validation_stages": sorted(
            {
                str(row.get("post_validation_stage"))
                for row in post_validation_rows
                if row.get("post_validation_stage")
            }
        ),
        "trace_feedback_available_values": sorted(set(trace_values)),
        "failure_stage_counts": dict(
            sorted(Counter(str(row.get("failure_stage", "unknown")) for row in rows).items())
        ),
        "diagnostic_code_counts": dict(
            sorted(
                Counter(
                    code
                    for row in rows
                    for code in row.get("diagnostic_codes", [])
                    if isinstance(code, str)
                ).items()
            )
        ),
        "task_ids": sorted(
            {str(row.get("task_id")) for row in attempts if isinstance(row.get("task_id"), str)}
        ),
    }


def paired_trace_no_trace_available(
    summaries: list[dict[str, Any]],
    *,
    id_key: str,
    rows_by_condition: dict[str, list[dict[str, Any]]],
) -> tuple[bool, dict[str, Any] | None]:
    def contributes(row: dict[str, Any]) -> bool:
        if row.get("evidence_kind") == "live_repair":
            return row.get("status") in {"repair_pass", "repair_failed"}
        return row.get("prediction_scored") is True

    trace_conditions = [
        summary
        for summary in summaries
        if summary.get("condition_class") == "trace"
    ]
    no_trace_conditions = [
        summary
        for summary in summaries
        if summary.get("condition_class") == "no_trace"
    ]
    for trace_summary in trace_conditions:
        for no_trace_summary in no_trace_conditions:
            trace_condition = str(trace_summary["condition"])
            no_trace_condition = str(no_trace_summary["condition"])
            trace_ids = {
                str(row.get(id_key))
                for row in rows_by_condition.get(trace_condition, [])
                if row.get(id_key) and contributes(row)
            }
            no_trace_ids = {
                str(row.get(id_key))
                for row in rows_by_condition.get(no_trace_condition, [])
                if row.get(id_key) and contributes(row)
            }
            matched = sorted(trace_ids & no_trace_ids)
            if matched and trace_ids == no_trace_ids:
                return True, {
                    "trace_condition": trace_condition,
                    "no_trace_condition": no_trace_condition,
                    "matched_count": len(matched),
                    "matched_ids": matched,
                }
    return False, None


def metric_delta(
    trace_summary: dict[str, Any],
    no_trace_summary: dict[str, Any],
    key: str,
) -> float | None:
    left = numeric(trace_summary.get(key))
    right = numeric(no_trace_summary.get(key))
    if left is None or right is None:
        return None
    return round(float(left) - float(right), 4)


def localization_deltas(pair: dict[str, Any] | None, summaries: list[dict[str, Any]]) -> dict[str, Any] | None:
    if pair is None:
        return None
    by_condition = {str(summary["condition"]): summary for summary in summaries}
    trace_summary = by_condition[pair["trace_condition"]]
    no_trace_summary = by_condition[pair["no_trace_condition"]]
    return {
        **pair,
        "trace_minus_no_trace": {
            "source_top1_accuracy": metric_delta(
                trace_summary, no_trace_summary, "source_top1_accuracy"
            ),
            "source_top3_accuracy": metric_delta(
                trace_summary, no_trace_summary, "source_top3_accuracy"
            ),
            "source_mean_reciprocal_rank": metric_delta(
                trace_summary, no_trace_summary, "source_mean_reciprocal_rank"
            ),
            "generated_top1_accuracy": metric_delta(
                trace_summary, no_trace_summary, "generated_top1_accuracy"
            ),
            "generated_top3_accuracy": metric_delta(
                trace_summary, no_trace_summary, "generated_top3_accuracy"
            ),
            "generated_mean_reciprocal_rank": metric_delta(
                trace_summary, no_trace_summary, "generated_mean_reciprocal_rank"
            ),
            "any_location_top1_accuracy": metric_delta(
                trace_summary, no_trace_summary, "any_location_top1_accuracy"
            ),
        },
    }


def summarize(
    registry: dict[str, Any],
    trace_inputs: list[tuple[str, Path, list[dict[str, Any]]]],
    repair_inputs: list[tuple[str, Path, list[dict[str, Any]]]],
    *,
    out_jsonl: Path,
    registry_path: Path = DEFAULT_REGISTRY,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cases = [case for case in registry.get("cases", []) if isinstance(case, dict)]
    cases_by_id = {str(case.get("case_id")): case for case in cases}
    known_stages = {str(case.get("error_stage", "unknown")) for case in cases}
    errors: list[str] = []
    result_rows: list[dict[str, Any]] = []

    for label, path, rows in trace_inputs:
        for row_index, row in enumerate(rows, 1):
            case_id = row.get("case_id")
            if not isinstance(case_id, str) or case_id not in cases_by_id:
                errors.append(
                    f"{relative(path)}:{row_index}: unknown trace case_id {case_id!r}"
                )
                continue
            result_rows.append(
                localization_result_row(
                    input_label=label,
                    input_path=path,
                    row=row,
                    case=cases_by_id[case_id],
                    known_stages=known_stages,
                )
            )

    for label, path, rows in repair_inputs:
        for row in rows:
            result_rows.append(
                repair_result_row(input_label=label, input_path=path, row=row)
            )

    localization_rows = [
        row for row in result_rows if row["evidence_kind"] == "trace_localization"
    ]
    repair_rows = [row for row in result_rows if row["evidence_kind"] == "live_repair"]
    loc_by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    repair_by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in localization_rows:
        loc_by_condition[str(row["condition"])].append(row)
    for row in repair_rows:
        repair_by_condition[str(row["condition"])].append(row)

    localization_conditions = [
        summarize_localization_condition(condition, rows)
        for condition, rows in sorted(loc_by_condition.items())
    ]
    repair_conditions = [
        summarize_repair_condition(condition, rows)
        for condition, rows in sorted(repair_by_condition.items())
    ]

    paired_loc, loc_pair = paired_trace_no_trace_available(
        localization_conditions,
        id_key="case_id",
        rows_by_condition=loc_by_condition,
    )
    paired_repair, repair_pair = paired_trace_no_trace_available(
        repair_conditions,
        id_key="task_id",
        rows_by_condition=repair_by_condition,
    )
    repair_condition_classes = sorted(
        {
            str(condition.get("condition_class"))
            for condition in repair_conditions
            if condition.get("condition_class")
        }
    )
    repair_attempt_condition_classes = sorted(
        {
            str(condition.get("condition_class"))
            for condition in repair_conditions
            if condition.get("condition_class") and condition.get("repair_attempts", 0) > 0
        }
    )
    required_p5_repair_condition_classes = [
        "no_trace",
        "trace",
        "verification_feedback",
        "synthesis_feedback",
    ]
    p5_condition_coverage = {
        condition: condition in repair_attempt_condition_classes
        for condition in required_p5_repair_condition_classes
    }
    localization_metrics_available = any(
        condition["scored_prediction_count"] > 0 for condition in localization_conditions
    )
    repair_metrics_available = any(
        condition["repair_attempts"] > 0 for condition in repair_conditions
    )
    token_budget_reported = any(
        condition.get("token_budget_total") is not None
        for condition in [*localization_conditions, *repair_conditions]
    )
    provider_usage_reported = any(
        (
            isinstance(condition.get("provider_total_tokens_total"), (int, float))
            and condition["provider_total_tokens_total"] > 0
        )
        for condition in repair_conditions
    )
    paired_trace_no_trace_core_satisfied = (
        paired_loc
        and paired_repair
        and localization_metrics_available
        and repair_metrics_available
        and token_budget_reported
    )
    p5_scope_complete = all(p5_condition_coverage.values())
    repair_models = sorted(
        {
            str(condition_model)
            for condition in repair_conditions
            for condition_model in condition.get("models", [])
            if condition_model
        }
    )
    matched_repair_task_count = int(repair_pair.get("matched_count", 0)) if repair_pair else 0
    p5_minimum_scale = {
        "matched_repair_task_count": matched_repair_task_count,
        "min_matched_repair_tasks": 20,
        "repair_model_count": len(repair_models),
        "min_repair_models": 2,
    }
    p5_scale_complete = (
        matched_repair_task_count >= p5_minimum_scale["min_matched_repair_tasks"]
        and len(repair_models) >= p5_minimum_scale["min_repair_models"]
    )
    p5_feedback_condition_classes = ("verification_feedback", "synthesis_feedback")
    p5_real_feedback_validation_counts = {
        condition_class: {
            "post_validation_count": sum(
                1
                for row in repair_rows
                if classify_condition(
                    str(row.get("condition", "")),
                    trace_values=[
                        value
                        for value in [row.get("trace_feedback_available")]
                        if isinstance(value, bool)
                    ],
                )
                == condition_class
                and isinstance(row.get("post_validation_ok"), bool)
            ),
            "post_validation_passes": sum(
                1
                for row in repair_rows
                if classify_condition(
                    str(row.get("condition", "")),
                    trace_values=[
                        value
                        for value in [row.get("trace_feedback_available")]
                        if isinstance(value, bool)
                    ],
                )
                == condition_class
                and row.get("post_validation_ok") is True
            ),
        }
        for condition_class in p5_feedback_condition_classes
    }
    p5_real_feedback_validation_coverage = {
        condition_class: counts["post_validation_passes"] > 0
        for condition_class, counts in p5_real_feedback_validation_counts.items()
    }
    p5_real_feedback_validation_complete = all(
        p5_real_feedback_validation_coverage.values()
    )
    p5_satisfied = (
        paired_trace_no_trace_core_satisfied
        and p5_scope_complete
        and p5_scale_complete
        and p5_real_feedback_validation_complete
    )
    if p5_satisfied:
        claim_status = "full_p5_trace_repair_ablation_results_available"
    elif paired_trace_no_trace_core_satisfied and p5_scope_complete and p5_scale_complete:
        claim_status = "p5_scaled_repair_results_available_validation_incomplete"
    elif paired_trace_no_trace_core_satisfied and p5_scope_complete:
        claim_status = "p5_condition_results_available_scale_incomplete"
    elif paired_trace_no_trace_core_satisfied:
        claim_status = "paired_trace_no_trace_repair_results_available_p5_scope_incomplete"
    elif localization_metrics_available and paired_loc:
        claim_status = "localization_ablation_only_repair_ablation_incomplete"
    elif localization_metrics_available or repair_metrics_available:
        claim_status = "partial_trace_or_repair_evidence_available"
    else:
        claim_status = "insufficient_trace_repair_evidence"

    summary = {
        "schema": "ravel.trace_repair_ablation.summary.v1",
        "jsonl": relative(out_jsonl),
        "registry": relative(registry_path),
        "trace_inputs": [
            {"label": label, "path": relative(path), "rows": len(rows)}
            for label, path, rows in trace_inputs
        ],
        "repair_inputs": [
            {"label": label, "path": relative(path), "rows": len(rows)}
            for label, path, rows in repair_inputs
        ],
        "result_row_count": len(result_rows),
        "localization_result_rows": len(localization_rows),
        "repair_result_rows": len(repair_rows),
        "localization_conditions": localization_conditions,
        "repair_conditions": repair_conditions,
        "repair_condition_classes": repair_condition_classes,
        "repair_attempt_condition_classes": repair_attempt_condition_classes,
        "localization_pair": loc_pair,
        "repair_pair": repair_pair,
        "localization_deltas": localization_deltas(loc_pair, localization_conditions),
        "claim_status": claim_status,
        "claim_boundary": (
            "Derived evidence summary; it supports P5 only when raw JSONL proves "
            "both paired trace/no-trace localization and paired trace/no-trace "
            "repair metrics plus real verification/synthesis post-validation rows. "
            "Partial live pilots remain descriptive."
        ),
        "acceptance": {
            "has_derived_jsonl": True,
            "localization_top_metrics_available": localization_metrics_available,
            "paired_trace_no_trace_localization_available": paired_loc,
            "repair_metrics_available": repair_metrics_available,
            "paired_trace_no_trace_repair_available": paired_repair,
            "paired_trace_no_trace_core_satisfied": paired_trace_no_trace_core_satisfied,
            "p5_condition_coverage": p5_condition_coverage,
            "p5_scope_complete": p5_scope_complete,
            "p5_minimum_scale": p5_minimum_scale,
            "p5_scale_complete": p5_scale_complete,
            "p5_real_feedback_validation_coverage": p5_real_feedback_validation_coverage,
            "p5_real_feedback_validation_counts": p5_real_feedback_validation_counts,
            "p5_real_feedback_validation_complete": p5_real_feedback_validation_complete,
            "token_budget_reported": token_budget_reported,
            "provider_usage_reported": provider_usage_reported,
            "failure_stage_breakdown_available": bool(known_stages),
            "p5_acceptance_satisfied": p5_satisfied,
        },
        "required_failure_stages": sorted(known_stages),
        "errors": errors,
        "all_ok": not errors,
    }
    return result_rows, summary


def load_inputs(
    labeled_paths: list[tuple[str, Path]],
    *,
    explicit: bool,
    errors: list[str],
) -> list[tuple[str, Path, list[dict[str, Any]]]]:
    inputs: list[tuple[str, Path, list[dict[str, Any]]]] = []
    for label, path in labeled_paths:
        resolved = path if path.is_absolute() else ROOT / path
        if not resolved.is_file():
            if explicit:
                errors.append(f"input JSONL missing: {label}={relative(resolved)}")
            continue
        try:
            rows = load_jsonl(resolved)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"failed to load {label}={relative(resolved)}: {exc}")
            continue
        inputs.append((label, resolved, rows))
    return inputs


def discovered_repair_inputs(defaults: list[tuple[str, Path]]) -> list[tuple[str, Path]]:
    inputs = list(existing_defaults(defaults))
    seen = {path.resolve() for _, path in inputs}
    for pattern in DEFAULT_REPAIR_GLOBS:
        for path in sorted(DEFAULT_EVIDENCE_DIR.glob(pattern)):
            if not path.is_file() or path.resolve() in seen:
                continue
            inputs.append((path.stem, path))
            seen.add(path.resolve())
    return inputs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aggregate trace-localization and repair-ablation evidence",
    )
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument(
        "--trace-results",
        type=parse_labeled_path,
        action="append",
        help="Trace localization JSONL as CONDITION=PATH. Defaults to known local pilots if present.",
    )
    parser.add_argument(
        "--no-default-trace-results",
        action="store_true",
        help="Do not auto-discover default trace-localization pilot JSONL files.",
    )
    parser.add_argument(
        "--repair-results",
        type=parse_labeled_path,
        action="append",
        help="Live repair JSONL as CONDITION=PATH. Defaults to known local pilots if present.",
    )
    parser.add_argument(
        "--no-default-repair-results",
        action="store_true",
        help="Do not auto-discover default live-repair JSONL files.",
    )
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    errors: list[str] = []
    registry_path = args.registry if args.registry.is_absolute() else ROOT / args.registry
    try:
        registry = load_trace_registry(registry_path)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"trace repair ablation summary failed: {exc}", file=sys.stderr)
        return 1

    trace_paths = args.trace_results or []
    if args.trace_results is None and not args.no_default_trace_results:
        trace_paths = existing_defaults(DEFAULT_TRACE_INPUTS)
    repair_paths = args.repair_results or []
    if args.repair_results is None and not args.no_default_repair_results:
        repair_paths = discovered_repair_inputs(DEFAULT_REPAIR_INPUTS)
    trace_inputs = load_inputs(
        trace_paths,
        explicit=args.trace_results is not None,
        errors=errors,
    )
    repair_inputs = load_inputs(
        repair_paths,
        explicit=args.repair_results is not None,
        errors=errors,
    )

    out_jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl
    rows, summary = summarize(
        registry,
        trace_inputs,
        repair_inputs,
        out_jsonl=out_jsonl,
        registry_path=registry_path,
    )
    summary["errors"].extend(errors)
    summary["all_ok"] = not summary["errors"]

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    summary_path = args.summary if args.summary.is_absolute() else ROOT / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "Trace repair ablation summary: "
        f"{summary['result_row_count']} derived rows, "
        f"claim_status={summary['claim_status']}, "
        f"summary {relative(summary_path)}"
    )
    if summary["errors"]:
        for error in summary["errors"]:
            print(f"- {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
