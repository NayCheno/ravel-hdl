#!/usr/bin/env python3
"""Generate paper-facing Markdown tables from repository evidence.

The output is intentionally simple: small Markdown tables plus a JSON summary
that downstream paper scripts can consume without scraping prose.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
STATUS_JSON = ROOT / "examples" / "status.json"
DEFAULT_EVIDENCE_DIR = ROOT / "build" / "evidence"
DEFAULT_BENCHMARK_DIR = ROOT / "build" / "benchmarks"
DEFAULT_OUT_DIR = ROOT / "build" / "paper" / "tables"
DEFAULT_ABLATION_REGISTRY = ROOT / "benchmarks" / "ablations.json"
DEFAULT_BASELINE_REGISTRY = ROOT / "benchmarks" / "baselines.json"
DEFAULT_TRACE_LOCALIZATION_REGISTRY = ROOT / "benchmarks" / "trace_localization.json"
DEFAULT_HUMAN_REVIEW_REGISTRY = ROOT / "benchmarks" / "human_review_study.json"

EVIDENCE_FILES = [
    "summary.json",
    "sim_summary.json",
    "behavior_evidence_summary.json",
    "parser_v1_current_gates.json",
    "protocol_summary.json",
    "fifo_depth_summary.json",
    "fifo_bounded_formal.json",
    "arbiter_bounded_formal.json",
    "protocol_fsm_bounded_formal.json",
    "formal_summary.json",
    "synthesis_qor_summary.json",
    "trace_localization_summary.json",
    "trace_repair_ablation_summary.json",
    "human_review_summary.json",
    "live_repair_summary.json",
    "benchmark_experiment_plan.json",
]


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_ablations(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.benchmark.ablations.v1":
        raise SystemExit(f"unsupported ablation registry schema in {relative(path)}")
    ablations = payload.get("ablations")
    if not isinstance(ablations, list):
        raise SystemExit(f"ablation registry has no ablations list: {relative(path)}")
    return ablations


def load_baselines(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.benchmark.baselines.v1":
        raise SystemExit(f"unsupported baseline registry schema in {relative(path)}")
    baselines = payload.get("baselines")
    if not isinstance(baselines, list):
        raise SystemExit(f"baseline registry has no baselines list: {relative(path)}")
    return payload


def load_trace_localization(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.trace_localization.v1":
        raise SystemExit(f"unsupported trace localization schema in {relative(path)}")
    cases = payload.get("cases")
    if not isinstance(cases, list):
        raise SystemExit(f"trace localization registry has no cases list: {relative(path)}")
    return payload


def load_human_review(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.human_review_study.v1":
        raise SystemExit(f"unsupported human review schema in {relative(path)}")
    tasks = payload.get("tasks")
    if not isinstance(tasks, list):
        raise SystemExit(f"human review registry has no tasks list: {relative(path)}")
    return payload


def status_counts() -> Counter[str]:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    return Counter(str(entry.get("status", "")) for entry in payload["examples"])


def write_gate_status_table(out_dir: Path, counts: Counter[str]) -> dict[str, object]:
    total_current = counts["phase0_mvp_gate"] + counts["limited_current_gate"]
    rows = [
        ("phase0_mvp_gate", counts["phase0_mvp_gate"]),
        ("limited_current_gate", counts["limited_current_gate"]),
        ("advanced_design_target", counts["advanced_design_target"]),
        ("current_total", total_current),
        ("all_examples", sum(counts.values())),
    ]
    path = out_dir / "gate_status.md"
    lines = [
        "# Gate Status",
        "",
        "| Metric | Count |",
        "|---|---:|",
        *[f"| `{name}` | {count} |" for name, count in rows],
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "path": relative(path),
        "current_total": total_current,
        "all_examples": sum(counts.values()),
    }


def summarize_evidence_file(evidence_dir: Path, name: str) -> dict[str, object]:
    path = evidence_dir / name
    payload = load_json(path)
    if payload is None:
        return {
            "artifact": relative(path),
            "status": "missing",
            "schema": None,
            "all_ok": None,
            "metric": "",
        }

    metric_parts: list[str] = []
    for key in (
        "gate_count",
        "current_gate_count",
        "ready_valid_gate_count",
        "property_count",
        "mutant_fixture_count",
        "monitor_case_count",
        "target_count",
        "synthesis_runs",
        "synthesis_passed",
        "synthesis_skipped",
        "prediction_count",
        "top1_accuracy",
        "top3_accuracy",
        "mean_reciprocal_rank",
        "result_row_count",
        "localization_result_rows",
        "repair_result_rows",
        "claim_status",
        "completed_participants",
    ):
        value = payload.get(key)
        if isinstance(value, (int, float, str)):
            metric_parts.append(f"{key}={value}")
    if "metrics" in payload and isinstance(payload["metrics"], dict):
        metrics = payload["metrics"]
        for key in ("mutant_detection_rate", "monitor_case_pass_rate"):
            if key in metrics:
                metric_parts.append(f"{key}={metrics[key]}")

    return {
        "artifact": relative(path),
        "status": "present",
        "schema": payload.get("schema"),
        "all_ok": payload.get("all_ok"),
        "metric": ", ".join(metric_parts),
    }


def format_count_map(value: object) -> str:
    if not isinstance(value, dict) or not value:
        return ""
    return ", ".join(f"{key}={value[key]}" for key in sorted(value))


def summarize_benchmark_artifacts(benchmark_dir: Path) -> list[dict[str, object]]:
    path = benchmark_dir / "benchmark_artifacts_summary.json"
    payload = load_json(path)
    if payload is None:
        return [
            {
                "artifact": relative(path),
                "summary": None,
                "status": "missing",
                "mode": "missing",
                "schema": None,
                "rows": None,
                "stage_counts": {},
                "sim_status_counts": {},
            }
        ]

    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, list):
        raise SystemExit(f"benchmark artifact summary has no artifacts list: {relative(path)}")

    rows: list[dict[str, object]] = []
    for item in artifacts:
        if not isinstance(item, dict):
            raise SystemExit(f"benchmark artifact entry is not an object: {relative(path)}")
        rows.append(
            {
                "artifact": item.get("jsonl"),
                "summary": item.get("summary"),
                "status": "present",
                "mode": item.get("mode"),
                "schema": item.get("schema"),
                "rows": item.get("rows"),
                "stage_counts": item.get("stage_counts", {}),
                "sim_status_counts": item.get("sim_status_counts", {}),
            }
        )
    return rows


def write_evidence_table(out_dir: Path, evidence_rows: list[dict[str, object]]) -> dict[str, object]:
    path = out_dir / "evidence_summary.md"
    lines = [
        "# Evidence Summary",
        "",
        "| Artifact | Status | Schema | all_ok | Metric |",
        "|---|---|---|---|---|",
    ]
    for row in evidence_rows:
        lines.append(
            "| "
            f"`{row['artifact']}` | "
            f"{row['status']} | "
            f"`{row['schema']}` | "
            f"{row['all_ok']} | "
            f"{row['metric']} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": relative(path), "artifact_count": len(evidence_rows)}


def write_benchmark_artifact_table(
    out_dir: Path,
    benchmark_rows: list[dict[str, object]],
) -> dict[str, object]:
    path = out_dir / "benchmark_artifacts.md"
    lines = [
        "# Benchmark Artifacts",
        "",
        "| Artifact | Mode | Rows | Stage Counts | Sim Status Counts |",
        "|---|---|---:|---|---|",
    ]
    for row in benchmark_rows:
        lines.append(
            "| "
            f"`{row['artifact']}` | "
            f"`{row['mode']}` | "
            f"{row['rows']} | "
            f"{format_count_map(row.get('stage_counts'))} | "
            f"{format_count_map(row.get('sim_status_counts'))} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": relative(path), "artifact_count": len(benchmark_rows)}


def write_ablation_table(out_dir: Path, ablations: list[dict[str, Any]]) -> dict[str, object]:
    path = out_dir / "ablation_plan.md"
    lines = [
        "# Ablation Plan",
        "",
        "| Ablation | Disabled Capability | Runner Flag | Failure Trace Fields | Expected Effect |",
        "|---|---|---|---|---|",
    ]
    for ablation in ablations:
        fields = ", ".join(
            f"`{field}`" for field in ablation.get("failure_trace_fields", [])
        )
        lines.append(
            "| "
            f"`{ablation['name']}` | "
            f"{ablation['disabled_capability']} | "
            f"`{ablation['runner_flag']}` | "
            f"{fields} | "
            f"{ablation['expected_effect']} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": relative(path), "ablation_count": len(ablations)}


def write_baseline_table(out_dir: Path, baseline_payload: dict[str, Any]) -> dict[str, object]:
    path = out_dir / "baseline_plan.md"
    baselines = baseline_payload["baselines"]
    lines = [
        "# Baseline Plan",
        "",
        "| Baseline | Target | Runner Flag | Quantitative | Prompt | Role |",
        "|---|---|---|---|---|---|",
    ]
    for baseline in baselines:
        lines.append(
            "| "
            f"`{baseline['name']}` | "
            f"`{baseline['target']}` | "
            f"`{baseline['runner_flag']}` | "
            f"{baseline['quantitative']} | "
            f"`{baseline['prompt_path']}` | "
            f"{baseline['comparison_role']} |"
        )
    lines.extend(
        [
            "",
            "## Shared Controls",
            "",
            "| Control | Value |",
            "|---|---|",
        ]
    )
    for key, value in baseline_payload.get("shared_controls", {}).items():
        lines.append(f"| `{key}` | {value} |")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": relative(path), "baseline_count": len(baselines)}


def write_trace_localization_table(
    out_dir: Path,
    trace_payload: dict[str, Any],
) -> dict[str, object]:
    path = out_dir / "trace_localization_plan.md"
    cases = trace_payload["cases"]
    lines = [
        "# Trace Localization Plan",
        "",
        "| Case | Stage | Source | Ground Truth | Injected Artifact | Metric |",
        "|---|---|---|---|---|---|",
    ]
    for case in cases:
        source = case["ground_truth_source_location"]
        injected = case.get("injected_artifact") or ""
        lines.append(
            "| "
            f"`{case['case_id']}` | "
            f"`{case['error_stage']}` | "
            f"`{case['source_path']}` | "
            f"`{source['file']}:{source['line']}` | "
            f"`{injected}` | "
            f"{case['metric']} |"
        )
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return {"path": relative(path), "trace_case_count": len(cases)}


def write_human_review_table(out_dir: Path, review_payload: dict[str, Any]) -> dict[str, object]:
    path = out_dir / "human_review_plan.md"
    tasks = review_payload["tasks"]
    lines = [
        "# Human Review Plan",
        "",
        "| Task | Category | Ground Truth Bug | Ravel Location | Bug Fixture |",
        "|---|---|---|---|---|",
    ]
    for task in tasks:
        loc = task["source_location"]
        lines.append(
            "| "
            f"`{task['task_id']}` | "
            f"`{task['category']}` | "
            f"{task['ground_truth_bug']} | "
            f"`{loc['file']}:{loc['line']}` | "
            f"`{task['bug_fixture']}` |"
        )
    lines.extend(
        [
            "",
            "## Metrics",
            "",
            ", ".join(f"`{metric}`" for metric in review_payload.get("metrics", [])),
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "path": relative(path),
        "human_review_task_count": len(tasks),
        "completed_participants": review_payload.get("pilot_target", {}).get(
            "completed_participants"
        ),
    }


def build_tables(
    out_dir: Path,
    evidence_dir: Path,
    benchmark_dir: Path = DEFAULT_BENCHMARK_DIR,
    ablation_registry: Path = DEFAULT_ABLATION_REGISTRY,
    baseline_registry: Path = DEFAULT_BASELINE_REGISTRY,
    trace_localization_registry: Path = DEFAULT_TRACE_LOCALIZATION_REGISTRY,
    human_review_registry: Path = DEFAULT_HUMAN_REVIEW_REGISTRY,
) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = status_counts()
    evidence_rows = [
        summarize_evidence_file(evidence_dir, name) for name in EVIDENCE_FILES
    ]
    benchmark_rows = summarize_benchmark_artifacts(benchmark_dir)
    ablations = load_ablations(ablation_registry)
    baseline_payload = load_baselines(baseline_registry)
    trace_payload = load_trace_localization(trace_localization_registry)
    review_payload = load_human_review(human_review_registry)
    gate_table = write_gate_status_table(out_dir, counts)
    evidence_table = write_evidence_table(out_dir, evidence_rows)
    benchmark_table = write_benchmark_artifact_table(out_dir, benchmark_rows)
    ablation_table = write_ablation_table(out_dir, ablations)
    baseline_table = write_baseline_table(out_dir, baseline_payload)
    trace_table = write_trace_localization_table(out_dir, trace_payload)
    review_table = write_human_review_table(out_dir, review_payload)
    payload = {
        "schema": "ravel.paper_tables.v1",
        "tables": [
            gate_table,
            evidence_table,
            benchmark_table,
            ablation_table,
            baseline_table,
            trace_table,
            review_table,
        ],
        "evidence": evidence_rows,
        "benchmark_artifacts": benchmark_rows,
        "ablations": ablations,
        "baselines": baseline_payload["baselines"],
        "baseline_controls": baseline_payload.get("shared_controls", {}),
        "trace_localization_cases": trace_payload["cases"],
        "trace_localization_metrics": trace_payload.get("metrics", []),
        "human_review_tasks": review_payload["tasks"],
        "human_review_metrics": review_payload.get("metrics", []),
        "human_review_pilot_target": review_payload.get("pilot_target", {}),
        "source": relative(STATUS_JSON),
        "benchmark_artifact_summary": relative(
            benchmark_dir / "benchmark_artifacts_summary.json"
        ),
        "ablation_registry": relative(ablation_registry),
        "baseline_registry": relative(baseline_registry),
        "trace_localization_registry": relative(trace_localization_registry),
        "human_review_registry": relative(human_review_registry),
    }
    summary_path = out_dir / "paper_tables_summary.json"
    payload["summary"] = relative(summary_path)
    summary_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate paper table artifacts")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    parser.add_argument("--benchmark-dir", type=Path, default=DEFAULT_BENCHMARK_DIR)
    parser.add_argument("--ablation-registry", type=Path, default=DEFAULT_ABLATION_REGISTRY)
    parser.add_argument("--baseline-registry", type=Path, default=DEFAULT_BASELINE_REGISTRY)
    parser.add_argument(
        "--trace-localization-registry",
        type=Path,
        default=DEFAULT_TRACE_LOCALIZATION_REGISTRY,
    )
    parser.add_argument(
        "--human-review-registry",
        type=Path,
        default=DEFAULT_HUMAN_REVIEW_REGISTRY,
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_tables(
        args.out_dir,
        args.evidence_dir,
        args.benchmark_dir,
        args.ablation_registry,
        args.baseline_registry,
        args.trace_localization_registry,
        args.human_review_registry,
    )
    print(
        "Paper tables: "
        f"{len(payload['tables'])} tables, "
        f"summary {payload['summary']}"
    )


if __name__ == "__main__":
    main()
