#!/usr/bin/env python3
"""Summarize paired live benchmark campaign rows by matched task id."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "ravel.paired_live_benchmark_summary.v1"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def resolve_repo_path(path_value: str) -> Path:
    path = Path(path_value)
    return path if path.is_absolute() else ROOT / path


def load_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit(f"{relative(path)}: expected a JSON object")
    return payload


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{relative(path)}:{line_no}: invalid JSONL row: {exc}") from exc
        if not isinstance(payload, dict):
            raise SystemExit(f"{relative(path)}:{line_no}: expected a JSON object")
        rows.append(payload)
    return rows


def row_passed(row: dict[str, Any]) -> bool:
    return row.get("status") == "check_pass" or row.get("check_ok") is True


def pct(successes: int, total: int) -> float | None:
    if total <= 0:
        return None
    return round(successes / total * 100, 1)


def repair_iters(row: dict[str, Any]) -> int:
    value = row.get("repair_iters", row.get("repair_iterations", 0))
    return int(value or 0)


def diagnostic_codes(row: dict[str, Any]) -> list[str]:
    value = row.get("diagnostic_codes", [])
    if isinstance(value, list):
        return [str(item) for item in value]
    return []


def compact_outcome(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": row.get("status"),
        "passed": row_passed(row),
        "target": row.get("target"),
        "baseline": row.get("baseline"),
        "ablation": row.get("ablation"),
        "parse_ok": row.get("parse_ok"),
        "check_ok": row.get("check_ok"),
        "emit_ok": row.get("emit_ok"),
        "lint_ok": row.get("lint_ok", row.get("sv_lint_ok")),
        "lint_status": row.get("lint_status", row.get("sv_lint_status")),
        "sim_ok": row.get("sim_ok"),
        "diagnostic_codes": diagnostic_codes(row),
        "repair_iters": repair_iters(row),
        "source_path": row.get("source_path"),
    }


def arm_rows_by_task(
    rows: list[dict[str, Any]], arm_name: str
) -> dict[str, list[dict[str, Any]]]:
    by_task: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        task_id = str(row.get("task_id", ""))
        if not task_id:
            raise SystemExit(f"{arm_name}: row missing task_id")
        by_task.setdefault(task_id, []).append(row)
    return by_task


def summarize_arm(name: str, path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    pass_count = sum(1 for row in rows if row_passed(row))
    runner_failed_count = sum(1 for row in rows if row.get("status") == "runner_failed")
    rows_by_task = arm_rows_by_task(rows, name)
    task_pass_count = sum(
        1
        for attempts in rows_by_task.values()
        if any(row_passed(row) for row in attempts)
    )
    attempt_counts = [len(attempts) for attempts in rows_by_task.values()]
    return {
        "name": name,
        "jsonl_path": relative(path),
        "row_count": len(rows),
        "task_count": len(rows_by_task),
        "pass_count": pass_count,
        "pass_rate_pct": pct(pass_count, len(rows)),
        "task_pass_count": task_pass_count,
        "task_pass_rate_pct": pct(task_pass_count, len(rows_by_task)),
        "min_attempts_per_task": min(attempt_counts) if attempt_counts else 0,
        "max_attempts_per_task": max(attempt_counts) if attempt_counts else 0,
        "runner_failed_count": runner_failed_count,
        "status_counts": dict(sorted(Counter(str(row.get("status")) for row in rows).items())),
        "target_counts": dict(
            sorted(Counter(str(row.get("target")) for row in rows).items())
        ),
        "total_model_calls": sum(int(row.get("model_calls", 0) or 0) for row in rows),
        "total_repair_iters": sum(repair_iters(row) for row in rows),
    }


def compare_pair(
    baseline_name: str,
    candidate_name: str,
    task_ids: list[str],
    rows_by_arm: dict[str, dict[str, list[dict[str, Any]]]],
    pass_at_k: int,
) -> dict[str, Any]:
    both_pass = 0
    both_fail = 0
    baseline_only_pass = 0
    candidate_only_pass = 0
    changed_tasks: list[dict[str, Any]] = []
    for task_id in task_ids:
        baseline_pass = any(
            row_passed(row) for row in rows_by_arm[baseline_name][task_id][:pass_at_k]
        )
        candidate_pass = any(
            row_passed(row) for row in rows_by_arm[candidate_name][task_id][:pass_at_k]
        )
        if baseline_pass and candidate_pass:
            both_pass += 1
        elif not baseline_pass and not candidate_pass:
            both_fail += 1
        elif baseline_pass:
            baseline_only_pass += 1
        else:
            candidate_only_pass += 1
        if baseline_pass != candidate_pass:
            changed_tasks.append(
                {
                    "task_id": task_id,
                    baseline_name: baseline_pass,
                    candidate_name: candidate_pass,
                }
            )
    total = len(task_ids)
    baseline_pass_count = both_pass + baseline_only_pass
    candidate_pass_count = both_pass + candidate_only_pass
    return {
        "baseline": baseline_name,
        "candidate": candidate_name,
        "matched_task_count": total,
        "pass_at_k": pass_at_k,
        "baseline_pass_count": baseline_pass_count,
        "candidate_pass_count": candidate_pass_count,
        "baseline_pass_rate_pct": pct(baseline_pass_count, total),
        "candidate_pass_rate_pct": pct(candidate_pass_count, total),
        "delta_pass_rate_pct": (
            None
            if total == 0
            else round((candidate_pass_count - baseline_pass_count) / total * 100, 1)
        ),
        "both_pass_count": both_pass,
        "both_fail_count": both_fail,
        "baseline_only_pass_count": baseline_only_pass,
        "candidate_only_pass_count": candidate_only_pass,
        "changed_tasks": changed_tasks,
        "claim_boundary": "paired_descriptive_delta_only_not_significance_claim",
    }


def summarize_manifest(manifest_path: Path) -> dict[str, Any]:
    manifest = load_json(manifest_path)
    if manifest.get("schema") != "ravel.live_benchmark_campaign.v1":
        raise SystemExit(f"unsupported campaign manifest schema: {manifest.get('schema')}")
    arms = manifest.get("arms", [])
    if not isinstance(arms, list) or not arms:
        raise SystemExit(f"{relative(manifest_path)}: manifest has no arms")

    rows_by_arm: dict[str, dict[str, list[dict[str, Any]]]] = {}
    arm_summaries: list[dict[str, Any]] = []
    task_ids_by_arm: dict[str, list[str]] = {}
    for arm in arms:
        if not isinstance(arm, dict):
            raise SystemExit(f"{relative(manifest_path)}: arm entry is not an object")
        name = str(arm.get("name", ""))
        jsonl_path_value = str(arm.get("jsonl_path", ""))
        if not name or not jsonl_path_value:
            raise SystemExit(f"{relative(manifest_path)}: arm missing name/jsonl_path")
        jsonl_path = resolve_repo_path(jsonl_path_value)
        rows = load_jsonl(jsonl_path)
        rows_by_arm[name] = arm_rows_by_task(rows, name)
        task_ids_by_arm[name] = sorted(rows_by_arm[name])
        arm_summaries.append(summarize_arm(name, jsonl_path, rows))

    first_arm = arm_summaries[0]["name"]
    first_task_ids = task_ids_by_arm[str(first_arm)]
    task_ids_identical = all(ids == first_task_ids for ids in task_ids_by_arm.values())
    matched_task_ids = [
        task_id
        for task_id in first_task_ids
        if all(task_id in rows_by_arm[name] for name in rows_by_arm)
    ]
    shared_controls = manifest.get("shared_controls", {})
    pass_at_k = 1
    if isinstance(shared_controls, dict):
        try:
            pass_at_k = max(1, int(shared_controls.get("replicates", 1) or 1))
        except (TypeError, ValueError):
            pass_at_k = 1
    replicate_counts_balanced = all(
        len({len(rows_by_arm[name][task_id]) for name in rows_by_arm}) == 1
        for task_id in matched_task_ids
    )
    per_task = [
        {
            "task_id": task_id,
            "outcomes": {
                name: compact_outcome(rows_by_arm[name][task_id][0]) for name in rows_by_arm
            },
            "attempts_by_arm": {
                name: [compact_outcome(row) for row in rows_by_arm[name][task_id]]
                for name in rows_by_arm
            },
        }
        for task_id in matched_task_ids
    ]
    pairwise = [
        compare_pair(
            str(first_arm),
            str(arm["name"]),
            matched_task_ids,
            rows_by_arm,
            pass_at_k,
        )
        for arm in arm_summaries[1:]
    ]
    task_view = manifest.get("task_view", {})
    paired_task_view = (
        isinstance(task_view, dict) and task_view.get("mode") == "paired_ravel"
    )
    acceptance = {
        "manifest_schema_ok": True,
        "paired_task_view": paired_task_view,
        "task_ids_identical": task_ids_identical,
        "replicate_counts_balanced": replicate_counts_balanced,
        "matched_task_count_positive": len(matched_task_ids) > 0,
        "all_campaign_runner_failures_zero": (
            int((manifest.get("acceptance") or {}).get("runner_failed_count", 0) or 0) == 0
        ),
    }
    acceptance["all_ok"] = (
        acceptance["paired_task_view"]
        and acceptance["task_ids_identical"]
        and acceptance["replicate_counts_balanced"]
        and acceptance["matched_task_count_positive"]
        and acceptance["all_campaign_runner_failures_zero"]
    )
    return {
        "schema": SCHEMA,
        "manifest_path": relative(manifest_path),
        "campaign_label": manifest.get("label"),
        "git_commit": manifest.get("git_commit"),
        "task_view": task_view,
        "arm_count": len(arm_summaries),
        "matched_task_count": len(matched_task_ids),
        "pass_at_k": pass_at_k,
        "task_ids_identical": task_ids_identical,
        "task_ids_by_arm_count": {
            name: len(ids) for name, ids in sorted(task_ids_by_arm.items())
        },
        "arms": arm_summaries,
        "pairwise": pairwise,
        "per_task": per_task,
        "acceptance": acceptance,
        "claim_boundary": (
            "Paired live summary is descriptive pilot evidence. It does not imply "
            "statistical significance, full benchmark coverage, or functional SV "
            "correctness without lint/sim/protocol evidence."
        ),
    }


def write_summary_for_manifest(manifest_path: Path, out_path: Path | None = None) -> dict[str, Any]:
    summary = summarize_manifest(manifest_path)
    output = out_path or manifest_path.with_name(
        f"{manifest_path.stem.replace('_manifest', '')}_paired_summary.json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    summary["summary_path"] = relative(output)
    output.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Write a matched-task summary for a paired live campaign manifest."
    )
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="Add paired_summary_path and paired_summary_acceptance to the manifest.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    manifest_path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
    out_path = None
    if args.out is not None:
        out_path = args.out if args.out.is_absolute() else ROOT / args.out
    summary = write_summary_for_manifest(manifest_path, out_path)
    if args.update_manifest:
        manifest = load_json(manifest_path)
        manifest["paired_summary_path"] = summary["summary_path"]
        manifest["paired_summary_acceptance"] = summary["acceptance"]
        manifest_path.write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if summary["acceptance"]["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
