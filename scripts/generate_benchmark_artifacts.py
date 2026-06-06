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


def generate(out_dir: Path, suite: str) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = write_benchmark_todo(out_dir, suite)
    manifest = {
        "schema": "ravel.benchmark_artifacts.v1",
        "artifacts": [artifact],
        "note": "Deterministic registry-smoke artifacts; not completed live LLM results.",
    }
    manifest_path = out_dir / "benchmark_artifacts_summary.json"
    manifest["summary"] = relative(manifest_path)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate benchmark release artifacts")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--suite", default="benchmark_v1")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = generate(args.out_dir, args.suite)
    print(
        "Benchmark artifacts: "
        f"{len(manifest['artifacts'])} artifact set(s), summary {manifest['summary']}"
    )


if __name__ == "__main__":
    main()
