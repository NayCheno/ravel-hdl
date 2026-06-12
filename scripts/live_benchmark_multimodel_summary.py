#!/usr/bin/env python3
"""Summarize live benchmark evidence across models.

This script is deliberately conservative. It aggregates existing raw benchmark
artifacts, distinguishes completed paired campaigns from native comparisons and
partial/provider-stalled attempts, and keeps the P4 multi-model acceptance flag
false unless enough complete paired campaigns are present.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from compare_benchmark_arms import summarize_arm as summarize_rows
except ModuleNotFoundError:  # pragma: no cover - exercised when imported as scripts.*
    from scripts.compare_benchmark_arms import summarize_arm as summarize_rows


ROOT = Path(__file__).resolve().parents[1]
RESULT_SCHEMA = "ravel.live_benchmark_multimodel.result.v1"
SUMMARY_SCHEMA = "ravel.live_benchmark_multimodel.summary.v1"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "live_benchmark_multimodel_summary.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "live_benchmark_multimodel_summary.json"
DEFAULT_PAIRED = (
    (
        "mimo_v2_5_prompt_guard_pair20",
        ROOT
        / "build"
        / "benchmarks"
        / "live_mimo_v2_5_prompt_guard_pair_20rows_20260611_paired_summary.json",
    ),
    (
        "mimo_v2_5_prompt_guard_pair20_2rep_provider_retry",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_mimo_v2_5_prompt_guard_pair_20rows_2rep_provider_retry_20260612_paired_summary.json",
    ),
    (
        "deepseek_v4_flash_prompt_guard_pair20",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_deepseek_v4_flash_prompt_guard_pair_20rows_20260611_paired_summary.json",
    ),
    (
        "deepseek_v4_flash_prompt_guard_pair20_2rep_timeout",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_20260611_paired_summary.json",
    ),
    (
        "deepseek_v4_flash_prompt_guard_pair20_2rep_retry1_timeout",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry1_20260611_paired_summary.json",
    ),
    (
        "deepseek_v4_flash_prompt_guard_pair20_2rep_retry2_provider_retry",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_deepseek_v4_flash_prompt_guard_pair_20rows_2rep_retry2_provider_retry_20260612_paired_summary.json",
    ),
    (
        "kimi_k2_5_prompt_guard_pair20_2rep",
        ROOT
        / "build"
        / "benchmarks"
        / "live_live_kimi_k2_5_prompt_guard_pair_20rows_2rep_20260611_paired_summary.json",
    ),
)
DEFAULT_COMPARISONS = (
    (
        "deepseek_v4_flash_native20",
        ROOT
        / "build"
        / "benchmarks"
        / "live_benchmark_v1_ravel_vs_direct_sv20_opencode_deepseek_v4_flash_20260611_comparison_summary.json",
    ),
)
DEFAULT_PARTIAL_ARMS = (
    (
        "mimo_v2_5_pro_partial_ravel15",
        ROOT
        / "build"
        / "benchmarks"
        / "live_mimo_v2_5_pro_prompt_guard_pair_20rows_20260611_ravel_canonical.jsonl",
    ),
)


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
            raise ValueError(f"{relative(path)}:{line_no}: expected JSON object")
        rows.append(payload)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def label_path(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("input must use LABEL=PATH")
    label, raw_path = value.split("=", 1)
    label = label.strip()
    if not label:
        raise argparse.ArgumentTypeError("label must be non-empty")
    return label, resolve(Path(raw_path.strip()))


def existing_defaults(
    values: list[tuple[str, Path]] | None,
    defaults: tuple[tuple[str, Path], ...],
) -> list[tuple[str, Path]]:
    if values is not None:
        return values
    return [(label, path) for label, path in defaults if path.is_file()]


def arm_models(arm: dict[str, Any]) -> list[str]:
    live_model = arm.get("live_model")
    if isinstance(live_model, dict):
        models = live_model.get("models")
        if isinstance(models, list):
            return sorted({str(model) for model in models if model})
    return []


def compact_arm(arm: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": arm.get("name"),
        "path": arm.get("path") or arm.get("jsonl_path"),
        "row_count": arm.get("row_count"),
        "task_count": arm.get("task_count"),
        "pass_at_1": arm.get("pass_at_1"),
        "pass_at_5": arm.get("pass_at_5"),
        "pass_rate_pct": arm.get("pass_rate_pct"),
        "task_pass_rate_pct": arm.get("task_pass_rate_pct"),
        "status_counts": arm.get("status_counts"),
        "failure_counts": arm.get("failure_counts"),
        "sim_status_counts": arm.get("sim_status_counts"),
        "live_model": arm.get("live_model"),
    }


def summarize_jsonl_arm(label: str, path: Path) -> dict[str, Any]:
    rows = load_jsonl(path)
    return summarize_rows(label, path, rows)


def paired_row(
    label: str,
    path: Path,
    *,
    min_matched_tasks: int,
) -> dict[str, Any]:
    payload = load_json(path)
    if payload.get("schema") != "ravel.paired_live_benchmark_summary.v1":
        raise ValueError(f"{relative(path)}: not a paired live benchmark summary")
    arms = [arm for arm in payload.get("arms", []) if isinstance(arm, dict)]
    arm_details = []
    models: set[str] = set()
    for arm in arms:
        jsonl_path_value = arm.get("jsonl_path")
        if isinstance(jsonl_path_value, str):
            arm_summary = summarize_jsonl_arm(str(arm.get("name", label)), resolve(Path(jsonl_path_value)))
        else:
            arm_summary = arm
        compacted = compact_arm(arm_summary)
        compacted["min_attempts_per_task"] = arm.get("min_attempts_per_task")
        compacted["max_attempts_per_task"] = arm.get("max_attempts_per_task")
        arm_details.append(compacted)
        models.update(arm_models(arm_summary))
    arm_names = {str(arm.get("name")) for arm in arms}
    acceptance = payload.get("acceptance", {})
    matched = int(payload.get("matched_task_count", 0) or 0)
    manifest: dict[str, Any] = {}
    manifest_path_value = payload.get("manifest_path")
    if isinstance(manifest_path_value, str):
        manifest_path = resolve(Path(manifest_path_value))
        if manifest_path.is_file():
            manifest = load_json(manifest_path)
    shared_controls = manifest.get("shared_controls") if isinstance(manifest, dict) else {}
    if not isinstance(shared_controls, dict):
        shared_controls = {}
    pass_at_k = int(payload.get("pass_at_k", 1) or 1)
    replicates = int(shared_controls.get("replicates", pass_at_k) or pass_at_k)
    seed_schedule = shared_controls.get("seed_schedule")
    if not isinstance(seed_schedule, list):
        seed_schedule = []
    complete = (
        isinstance(acceptance, dict)
        and acceptance.get("all_ok") is True
        and matched >= min_matched_tasks
        and {"ravel_canonical", "direct_systemverilog"}.issubset(arm_names)
        and bool(models)
    )
    return {
        "schema": RESULT_SCHEMA,
        "entry_kind": "paired_campaign",
        "label": label,
        "source_path": relative(path),
        "models": sorted(models),
        "matched_task_count": matched,
        "pass_at_k": pass_at_k,
        "replicates": replicates,
        "seed_schedule": seed_schedule,
        "arm_count": len(arms),
        "arms": arm_details,
        "pairwise": payload.get("pairwise", []),
        "acceptance": {
            "paired_summary_all_ok": isinstance(acceptance, dict)
            and acceptance.get("all_ok") is True,
            "replicate_counts_balanced": isinstance(acceptance, dict)
            and acceptance.get("replicate_counts_balanced") is True,
            "replicated_fixed_seed_campaign": replicates > 1,
            "matched_task_threshold_met": matched >= min_matched_tasks,
            "has_required_arms": {"ravel_canonical", "direct_systemverilog"}.issubset(
                arm_names
            ),
            "complete_paired_campaign": complete,
        },
        "claim_boundary": (
            "completed paired campaign only counts toward P4 scale if it has "
            "matched Ravel/direct-SV task ids, no runner failures, and enough tasks."
        ),
    }


def comparison_row(label: str, path: Path) -> dict[str, Any]:
    payload = load_json(path)
    if payload.get("schema") != "ravel.benchmark_arm_comparison.v1":
        raise ValueError(f"{relative(path)}: not a benchmark arm comparison summary")
    arms = [arm for arm in payload.get("arms", []) if isinstance(arm, dict)]
    models = sorted({model for arm in arms for model in arm_models(arm)})
    min_task_count = min(
        [int(arm.get("task_count", 0) or 0) for arm in arms],
        default=0,
    )
    return {
        "schema": RESULT_SCHEMA,
        "entry_kind": "native_or_unpaired_comparison",
        "label": label,
        "source_path": relative(path),
        "models": models,
        "matched_task_count": None,
        "min_arm_task_count": min_task_count,
        "arm_count": len(arms),
        "arms": [compact_arm(arm) for arm in arms],
        "pairwise": payload.get("pairwise", []),
        "acceptance": {
            "complete_paired_campaign": False,
            "excluded_from_paired_p4_acceptance": True,
        },
        "claim_boundary": (
            "Native or otherwise unpaired comparison is useful debugging evidence "
            "but does not satisfy paired Ravel/direct-SV P4 acceptance."
        ),
    }


def partial_arm_row(
    label: str,
    path: Path,
    *,
    min_matched_tasks: int,
) -> dict[str, Any]:
    arm = summarize_jsonl_arm(label, path)
    task_count = int(arm.get("task_count", 0) or 0)
    models = arm_models(arm)
    return {
        "schema": RESULT_SCHEMA,
        "entry_kind": "partial_arm_attempt",
        "label": label,
        "source_path": relative(path),
        "models": models,
        "matched_task_count": None,
        "arm_count": 1,
        "arms": [compact_arm(arm)],
        "acceptance": {
            "complete_paired_campaign": False,
            "task_threshold_met_for_single_arm": task_count >= min_matched_tasks,
            "excluded_from_paired_p4_acceptance": True,
        },
        "claim_boundary": (
            "Partial single-arm live output records provider/runtime progress only; "
            "it is not a completed paired benchmark."
        ),
    }


def build_summary(
    rows: list[dict[str, Any]],
    *,
    min_models: int,
    min_matched_tasks: int,
    errors: list[str],
) -> dict[str, Any]:
    complete_paired = [
        row
        for row in rows
        if row.get("entry_kind") == "paired_campaign"
        and (row.get("acceptance") or {}).get("complete_paired_campaign") is True
    ]
    complete_models = sorted(
        {model for row in complete_paired for model in row.get("models", [])}
    )
    incomplete_paired = [
        row
        for row in rows
        if row.get("entry_kind") == "paired_campaign"
        and (row.get("acceptance") or {}).get("complete_paired_campaign") is not True
    ]
    incomplete_paired_models = sorted(
        {model for row in incomplete_paired for model in row.get("models", [])}
    )
    replicated_paired = [
        row
        for row in complete_paired
        if int(row.get("replicates", 1) or 1) > 1
        and (row.get("acceptance") or {}).get("replicate_counts_balanced") is True
    ]
    replicated_models = sorted(
        {model for row in replicated_paired for model in row.get("models", [])}
    )
    incomplete_replicated_paired = [
        row
        for row in incomplete_paired
        if int(row.get("replicates", 1) or 1) > 1
        and (row.get("acceptance") or {}).get("replicate_counts_balanced") is True
    ]
    incomplete_replicated_models = sorted(
        {
            model
            for row in incomplete_replicated_paired
            for model in row.get("models", [])
        }
    )
    native_models = sorted(
        {
            model
            for row in rows
            if row.get("entry_kind") == "native_or_unpaired_comparison"
            for model in row.get("models", [])
        }
    )
    partial_models = sorted(
        {
            model
            for row in rows
            if row.get("entry_kind") == "partial_arm_attempt"
            for model in row.get("models", [])
        }
    )
    p4_satisfied = len(complete_models) >= min_models
    if p4_satisfied:
        claim_status = "p4_multimodel_paired_benchmark_results_available"
    elif len(complete_models) > 1:
        claim_status = "p4_paired_model_count_below_threshold"
    elif complete_models and (native_models or partial_models):
        claim_status = "p4_single_paired_model_with_native_or_partial_attempts"
    elif complete_models:
        claim_status = "p4_single_paired_model_only"
    elif rows:
        claim_status = "p4_partial_or_unpaired_results_only"
    else:
        claim_status = "p4_no_live_benchmark_results_available"
    return {
        "schema": SUMMARY_SCHEMA,
        "result_row_count": len(rows),
        "entry_kind_counts": {
            kind: sum(1 for row in rows if row.get("entry_kind") == kind)
            for kind in sorted({str(row.get("entry_kind")) for row in rows})
        },
        "complete_paired_models": complete_models,
        "incomplete_paired_models": incomplete_paired_models,
        "replicated_paired_models": replicated_models,
        "incomplete_replicated_paired_models": incomplete_replicated_models,
        "native_or_unpaired_models": native_models,
        "partial_attempt_models": partial_models,
        "acceptance": {
            "min_complete_paired_models": min_models,
            "min_matched_tasks_per_model": min_matched_tasks,
            "complete_paired_model_count": len(complete_models),
            "complete_paired_campaign_count": len(complete_paired),
            "incomplete_paired_campaign_count": len(incomplete_paired),
            "replicated_paired_model_count": len(replicated_models),
            "replicated_paired_campaign_count": len(replicated_paired),
            "incomplete_replicated_paired_campaign_count": len(
                incomplete_replicated_paired
            ),
            "p4_multimodel_paired_acceptance_satisfied": p4_satisfied,
        },
        "claim_status": claim_status,
        "all_ok": not errors,
        "errors": errors,
        "claim_boundary": (
            "This summary is an audit of existing live benchmark artifacts. It "
            "does not upgrade partial, native, or unpaired runs into completed "
            "multi-model paired benchmark evidence."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize multi-model live benchmark evidence")
    parser.add_argument("--paired", action="append", type=label_path)
    parser.add_argument("--comparison", action="append", type=label_path)
    parser.add_argument("--partial-arm", action="append", type=label_path)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--min-models", type=int, default=3)
    parser.add_argument("--min-matched-tasks", type=int, default=20)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    rows: list[dict[str, Any]] = []
    errors: list[str] = []
    use_defaults = (
        args.paired is None and args.comparison is None and args.partial_arm is None
    )
    paired_inputs = existing_defaults(args.paired, DEFAULT_PAIRED) if use_defaults else (args.paired or [])
    comparison_inputs = (
        existing_defaults(args.comparison, DEFAULT_COMPARISONS)
        if use_defaults
        else (args.comparison or [])
    )
    partial_inputs = (
        existing_defaults(args.partial_arm, DEFAULT_PARTIAL_ARMS)
        if use_defaults
        else (args.partial_arm or [])
    )
    for label, path in paired_inputs:
        try:
            rows.append(paired_row(label, path, min_matched_tasks=args.min_matched_tasks))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{label}: {exc}")
    for label, path in comparison_inputs:
        try:
            rows.append(comparison_row(label, path))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{label}: {exc}")
    for label, path in partial_inputs:
        try:
            rows.append(
                partial_arm_row(label, path, min_matched_tasks=args.min_matched_tasks)
            )
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            errors.append(f"{label}: {exc}")

    out_jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl
    out_summary = args.summary if args.summary.is_absolute() else ROOT / args.summary
    write_jsonl(out_jsonl, rows)
    summary = build_summary(
        rows,
        min_models=args.min_models,
        min_matched_tasks=args.min_matched_tasks,
        errors=errors,
    )
    summary["jsonl"] = relative(out_jsonl)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "live benchmark multimodel summary: "
        f"{len(rows)} rows, claim_status={summary['claim_status']}, "
        f"summary {relative(out_summary)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
