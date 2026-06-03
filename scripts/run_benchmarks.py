#!/usr/bin/env python3
"""Benchmark runner skeleton.

Expected future behavior:
- read benchmarks/seed_tasks.csv;
- generate Verilog/RavelHDL with target prompts;
- run ravelc/verilog tools;
- emit JSONL results.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Emit placeholder JSONL rows for RavelHDL seed benchmark tasks."
    )
    parser.add_argument(
        "--tasks",
        default="benchmarks/seed_tasks.csv",
        help="CSV file containing seed benchmark task definitions.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    tasks = list(csv.DictReader(Path(args.tasks).open(encoding="utf-8")))
    for task in tasks:
        print(json.dumps({"task_id": task["task_id"], "status": "todo"}))


if __name__ == "__main__":
    main()
