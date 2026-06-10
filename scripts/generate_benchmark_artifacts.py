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


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "build" / "benchmarks"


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
) -> dict[str, object]:
    suffix = f"check_{ablation}_v2" if ablation else "check_v2"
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
        "mode": "check_ablation" if ablation else "check",
        "schema": "v2",
        "ablation": ablation,
        "jsonl": relative(jsonl_path),
        "summary": relative(summary_path),
        "rows": payload.get("total_tasks"),
        "stage_counts": payload.get("stage_counts", {}),
        "sim_status_counts": payload.get("sim_status_counts", {}),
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
        "jsonl": relative(jsonl_path),
        "summary": relative(summary_path),
        "replay_input": relative(replay_input),
        "rows": payload.get("total_tasks"),
        "stage_counts": payload.get("stage_counts", {}),
    }



def generate(
    out_dir: Path,
    suite: str,
    *,
    sim_tool: str | None,
    check_limit: int,
    offline_ablations: list[str],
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
    manifest = {
        "schema": "ravel.benchmark_artifacts.v1",
        "artifacts": artifacts,
        "note": (
            "Deterministic registry-smoke, no-model check, JSONL replay, and "
            "offline ablation artifacts; not completed live LLM results."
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
            "use 'none' to disable."
        ),
    )
    return parser.parse_args()


def parse_offline_ablations(text: str) -> list[str]:
    if text.strip().lower() == "none":
        return []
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
    )
    print(
        "Benchmark artifacts: "
        f"{len(manifest['artifacts'])} artifact set(s), summary {manifest['summary']}"
    )


if __name__ == "__main__":
    main()
