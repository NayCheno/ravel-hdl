#!/usr/bin/env python3
"""Generate deterministic benchmark artifacts for release bundles.

The default output materializes the paper-facing benchmark registry as JSONL and
summarizes it. This is a reproducible artifact smoke, not a completed live-model
experiment.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "build" / "benchmarks"
ABLATION_REGISTRY = ROOT / "benchmarks" / "ablations.json"
BASELINE_REGISTRY = ROOT / "benchmarks" / "baselines.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def run_capture(command: list[str]) -> str:
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(
            f"command failed ({result.returncode}): {' '.join(command)}\n{result.stderr}"
        )
    return result.stdout


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_ablation_names() -> list[str]:
    payload = load_json(ABLATION_REGISTRY)
    if payload.get("schema") != "ravel.benchmark.ablations.v1":
        raise SystemExit(
            f"unsupported ablation registry schema in {relative(ABLATION_REGISTRY)}"
        )
    return [
        str(entry["name"])
        for entry in payload.get("ablations", [])
        if isinstance(entry, dict) and isinstance(entry.get("name"), str)
    ]


def load_quantitative_baselines() -> list[dict[str, Any]]:
    payload = load_json(BASELINE_REGISTRY)
    if payload.get("schema") != "ravel.benchmark.baselines.v1":
        raise SystemExit(
            f"unsupported baseline registry schema in {relative(BASELINE_REGISTRY)}"
        )
    return [
        entry
        for entry in payload.get("baselines", [])
        if isinstance(entry, dict) and entry.get("quantitative") is True
    ]


def write_benchmark_todo(out_dir: Path, suite: str) -> dict[str, object]:
    jsonl_path = out_dir / f"{suite}_todo.jsonl"
    summary_path = out_dir / f"{suite}_todo_summary.json"
    rows = run_capture(
        [
            sys.executable,
            "scripts/run_benchmarks.py",
            "--suite",
            suite,
            "--mode",
            "todo",
            "--schema",
            "v2",
        ]
    )
    jsonl_path.write_text(rows, encoding="utf-8")
    summary = run_capture([sys.executable, "scripts/analyze_results.py", str(jsonl_path)])
    summary_path.write_text(summary, encoding="utf-8")
    payload = json.loads(summary)
    return {
        "suite": suite,
        "mode": "todo",
        "jsonl": relative(jsonl_path),
        "summary": relative(summary_path),
        "rows": payload.get("total_tasks"),
    }


def write_benchmark_check(
    out_dir: Path,
    suite: str,
    *,
    sim_tool: str | None,
    limit: int,
    ablation: str | None = None,
    baseline: str | None = None,
    target: str | None = None,
) -> dict[str, object]:
    suffix_parts = ["check"]
    if baseline:
        suffix_parts.extend(["baseline", baseline])
    if ablation:
        suffix_parts.extend(["ablation", ablation])
    suffix_parts.append("v2")
    suffix = "_".join(suffix_parts)
    jsonl_path = out_dir / f"{suite}_{suffix}.jsonl"
    summary_path = out_dir / f"{suite}_{suffix}_summary.json"
    command = [
        sys.executable,
        "scripts/run_benchmarks.py",
        "--suite",
        suite,
        "--mode",
        "check",
        "--schema",
        "v2",
    ]
    if ablation is not None:
        command.extend(["--ablation", ablation])
    if baseline is not None:
        command.extend(["--baseline", baseline])
    if target is not None:
        command.extend(["--target", target])
    if sim_tool is not None:
        command.extend(["--sim", sim_tool])
    if limit > 0:
        command.extend(["--limit", str(limit)])
    rows = run_capture(command)
    jsonl_path.write_text(rows, encoding="utf-8")
    summary = run_capture([sys.executable, "scripts/analyze_results.py", str(jsonl_path)])
    summary_path.write_text(summary, encoding="utf-8")
    payload = json.loads(summary)
    return {
        "suite": suite,
        "mode": (
            "check_baseline_ablation"
            if baseline and ablation
            else "check_baseline"
            if baseline
            else "check_ablation"
            if ablation
            else "check"
        ),
        "schema": "v2",
        "ablation": ablation,
        "baseline": baseline,
        "target": target,
        "jsonl": relative(jsonl_path),
        "summary": relative(summary_path),
        "rows": payload.get("total_tasks"),
        "status_counts": payload.get("status_counts", {}),
        "pass_at_1_pct": payload.get("pass_at_1_pct"),
        "pass_at_5_pct": payload.get("pass_at_5_pct"),
        "stage_counts": payload.get("stage_counts", {}),
        "sim_status_counts": payload.get("sim_status_counts", {}),
        "failure_taxonomy": payload.get("failure_taxonomy", {}),
        "requirements": payload.get("requirements", {}),
    }

def write_benchmark_replay(
    out_dir: Path,
    suite: str,
    *,
    replay_input: Path,
    limit: int,
) -> dict[str, object]:
    jsonl_path = out_dir / f"{suite}_replay_v2.jsonl"
    summary_path = out_dir / f"{suite}_replay_v2_summary.json"
    command = [
        sys.executable,
        "scripts/run_benchmarks.py",
        "--suite",
        suite,
        "--mode",
        "replay",
        "--schema",
        "v2",
        "--replay-input",
        str(replay_input),
    ]
    if limit > 0:
        command.extend(["--limit", str(limit)])
    rows = run_capture(command)
    jsonl_path.write_text(rows, encoding="utf-8")
    summary = run_capture([sys.executable, "scripts/analyze_results.py", str(jsonl_path)])
    summary_path.write_text(summary, encoding="utf-8")
    payload = json.loads(summary)
    return {
        "suite": suite,
        "mode": "replay",
        "schema": "v2",
        "baseline": None,
        "ablation": None,
        "jsonl": relative(jsonl_path),
        "summary": relative(summary_path),
        "replay_input": relative(replay_input),
        "rows": payload.get("total_tasks"),
        "status_counts": payload.get("status_counts", {}),
        "pass_at_1_pct": payload.get("pass_at_1_pct"),
        "pass_at_5_pct": payload.get("pass_at_5_pct"),
        "stage_counts": payload.get("stage_counts", {}),
    }


def write_baseline_artifacts(
    out_dir: Path,
    suite: str,
    *,
    sim_tool: str | None,
    limit: int,
    baselines: list[str],
) -> list[dict[str, object]]:
    by_name = {str(entry["name"]): entry for entry in load_quantitative_baselines()}
    artifacts: list[dict[str, object]] = []
    for baseline in baselines:
        if baseline not in by_name:
            available = ", ".join(sorted(by_name))
            raise SystemExit(
                f"unknown quantitative baseline {baseline!r}; available: {available}"
            )
        target = str(by_name[baseline]["target"])
        artifacts.append(
            write_benchmark_check(
                out_dir,
                suite,
                sim_tool=sim_tool,
                limit=limit,
                baseline=baseline,
                target=target if target in {"ravel", "systemverilog"} else None,
            )
        )
    return artifacts


def write_experiment_summary(
    out_dir: Path,
    suite: str,
    artifacts: list[dict[str, object]],
) -> dict[str, object]:
    check_artifacts = [item for item in artifacts if item.get("mode") == "check"]
    baseline_artifacts = [
        item for item in artifacts if str(item.get("mode", "")).startswith("check_baseline")
    ]
    ablation_artifacts = [
        item for item in artifacts if str(item.get("mode", "")).endswith("ablation")
    ]
    replay_artifacts = [item for item in artifacts if item.get("mode") == "replay"]
    live_artifacts = [
        item for item in artifacts if str(item.get("mode", "")).startswith("live")
    ]

    status_counts: dict[str, int] = {}
    for item in artifacts:
        counts = item.get("status_counts", {})
        if not isinstance(counts, dict):
            continue
        for status, count in counts.items():
            if isinstance(count, int):
                status_counts[str(status)] = status_counts.get(str(status), 0) + count

    summary = {
        "schema": "ravel.benchmark_experiment_summary.v1",
        "suite": suite,
        "status": "offline_no_model_results_available",
        "artifact_count": len(artifacts),
        "check_artifact_count": len(check_artifacts),
        "baseline_artifact_count": len(baseline_artifacts),
        "ablation_artifact_count": len(ablation_artifacts),
        "replay_artifact_count": len(replay_artifacts),
        "live_artifact_count": len(live_artifacts),
        "aggregated_status_counts": dict(sorted(status_counts.items())),
        "claim_boundary": (
            "This summary contains deterministic no-model check/replay/baseline "
            "metadata unless live_artifact_count is nonzero; it is not a completed "
            "multi-model live LLM benchmark."
        ),
        "acceptance": {
            "has_raw_jsonl": all(isinstance(item.get("jsonl"), str) for item in artifacts),
            "has_summary_json": all(isinstance(item.get("summary"), str) for item in artifacts),
            "has_baseline_artifacts": bool(baseline_artifacts),
            "has_ablation_artifacts": bool(ablation_artifacts),
            "has_replay_artifacts": bool(replay_artifacts),
            "live_llm_results_present": bool(live_artifacts),
        },
        "artifacts": artifacts,
    }
    path = out_dir / "benchmark_experiment_summary.json"
    summary["summary"] = relative(path)
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary



def generate(
    out_dir: Path,
    suite: str,
    *,
    sim_tool: str | None,
    check_limit: int,
    offline_ablations: list[str],
    baselines: list[str],
) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    check_artifact = write_benchmark_check(out_dir, suite, sim_tool=sim_tool, limit=check_limit)
    artifacts = [
        write_benchmark_todo(out_dir, suite),
        check_artifact,
        write_benchmark_replay(
            out_dir,
            suite,
            replay_input=Path(str(check_artifact["jsonl"])),
            limit=check_limit,
        ),
    ]
    for ablation in offline_ablations:
        artifacts.append(
            write_benchmark_check(
                out_dir,
                suite,
                sim_tool=sim_tool,
                limit=check_limit,
                ablation=ablation,
            )
        )
    artifacts.extend(
        write_baseline_artifacts(
            out_dir,
            suite,
            sim_tool=sim_tool,
            limit=check_limit,
            baselines=baselines,
        )
    )
    experiment_summary = write_experiment_summary(out_dir, suite, artifacts)
    manifest = {
        "schema": "ravel.benchmark_artifacts.v1",
        "artifacts": artifacts,
        "experiment_summary": experiment_summary["summary"],
        "acceptance": experiment_summary["acceptance"],
        "note": (
            "Deterministic registry-smoke, no-model check, JSONL replay, and "
            "offline ablation/baseline artifacts; not completed live LLM results."
        ),
    }
    manifest_path = out_dir / "benchmark_artifacts_summary.json"
    manifest["summary"] = relative(manifest_path)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate benchmark release artifacts")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--suite", default="benchmark_v1")
    parser.add_argument(
        "--sim",
        choices=["icarus", "none"],
        default="icarus",
        help="Simulation smoke tool for check-mode v2 rows, or none to disable",
    )
    parser.add_argument(
        "--check-limit",
        type=int,
        default=0,
        help="Limit check-mode rows only (0 = all); useful for tests",
    )
    parser.add_argument(
        "--offline-ablations",
        default="no_trace_feedback",
        help=(
            "Comma-separated ablations to materialize through no-model check mode; "
            "use 'all' for every registry ablation or 'none' to disable."
        ),
    )
    parser.add_argument(
        "--baselines",
        default="ravel_canonical_profile,direct_systemverilog",
        help=(
            "Comma-separated quantitative baselines to materialize through no-model "
            "check mode; use 'quantitative' for all quantitative baselines or 'none' "
            "to disable."
        ),
    )
    return parser.parse_args()


def parse_offline_ablations(text: str) -> list[str]:
    if text.strip().lower() == "none":
        return []
    if text.strip().lower() == "all":
        return load_ablation_names()
    return [part.strip() for part in text.split(",") if part.strip()]


def parse_baselines(text: str) -> list[str]:
    lowered = text.strip().lower()
    if lowered == "none":
        return []
    if lowered == "quantitative":
        return [str(entry["name"]) for entry in load_quantitative_baselines()]
    return [part.strip() for part in text.split(",") if part.strip()]


def main() -> None:
    args = parse_args()
    sim_tool = None if args.sim == "none" else args.sim
    manifest = generate(
        args.out_dir,
        args.suite,
        sim_tool=sim_tool,
        check_limit=args.check_limit,
        offline_ablations=parse_offline_ablations(args.offline_ablations),
        baselines=parse_baselines(args.baselines),
    )
    print(
        "Benchmark artifacts: "
        f"{len(manifest['artifacts'])} artifact set(s), "
        f"experiment {manifest['experiment_summary']}, "
        f"summary {manifest['summary']}"
    )


if __name__ == "__main__":
    main()
