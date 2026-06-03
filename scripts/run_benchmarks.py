#!/usr/bin/env python3
"""Benchmark runner skeleton.

Expected future behavior:
- read benchmarks/seed_tasks.csv;
- generate Verilog/RavelHDL with target prompts;
- run ravelc/verilog tools;
- emit JSONL results.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path


def main() -> None:
    tasks = list(csv.DictReader(Path("benchmarks/seed_tasks.csv").open(encoding="utf-8")))
    for task in tasks:
        print(json.dumps({"task_id": task["task_id"], "status": "todo"}))


if __name__ == "__main__":
    main()
