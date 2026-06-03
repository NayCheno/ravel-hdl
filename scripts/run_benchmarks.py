#!/usr/bin/env python3
"""Benchmark runner skeleton with a no-model compiler-check mode.

Expected future behavior:
- read benchmarks/seed_tasks.csv;
- generate Verilog/RavelHDL with target prompts;
- run optional model and EDA tools;
- emit JSONL results.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Emit JSONL rows for RavelHDL seed benchmark tasks."
    )
    parser.add_argument(
        "--tasks",
        default="benchmarks/seed_tasks.csv",
        help="CSV file containing seed benchmark task definitions.",
    )
    parser.add_argument(
        "--mode",
        choices=("todo", "check"),
        default="todo",
        help="Evaluation mode. `todo` emits placeholders; `check` runs local ravel check --json.",
    )
    return parser.parse_args()


def todo_row(task: dict[str, str]) -> dict[str, str]:
    return {"task_id": task["task_id"], "status": "todo"}


def check_row(task: dict[str, str]) -> dict[str, object]:
    source_path = task.get("source_path", "").strip()
    row: dict[str, object] = {
        "task_id": task["task_id"],
        "category": task.get("category", ""),
        "source_path": source_path,
    }

    if not source_path:
        row.update(
            {
                "status": "runner_failed",
                "ok": False,
                "phase": None,
                "diagnostic_codes": [],
                "error": "missing source_path",
            }
        )
        return row

    proc = subprocess.run(
        [
            "cargo",
            "run",
            "-q",
            "-p",
            "ravel-cli",
            "--",
            "check",
            source_path,
            "--json",
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        row.update(
            {
                "status": "runner_failed",
                "ok": False,
                "phase": None,
                "diagnostic_codes": [],
                "error": proc.stderr.strip() or "ravel check failed without stderr",
            }
        )
        return row

    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        row.update(
            {
                "status": "runner_failed",
                "ok": False,
                "phase": None,
                "diagnostic_codes": [],
                "error": f"invalid diagnostics JSON: {exc}",
            }
        )
        return row

    diagnostics = payload.get("diagnostics", [])
    diagnostic_codes = [
        diagnostic["code"]
        for diagnostic in diagnostics
        if isinstance(diagnostic, dict) and isinstance(diagnostic.get("code"), str)
    ]
    ok = bool(payload.get("ok", False))
    row.update(
        {
            "status": "check_pass" if ok else "check_failed",
            "ok": ok,
            "phase": payload.get("phase"),
            "diagnostic_codes": diagnostic_codes,
        }
    )
    return row


def main() -> None:
    args = parse_args()
    tasks = list(csv.DictReader(Path(args.tasks).open(encoding="utf-8")))
    for task in tasks:
        row = todo_row(task) if args.mode == "todo" else check_row(task)
        print(json.dumps(row, sort_keys=True))


if __name__ == "__main__":
    main()
