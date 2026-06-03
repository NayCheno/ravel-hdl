#!/usr/bin/env python3
"""Analysis skeleton for JSONL benchmark outputs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Summarize status counts from a RavelHDL benchmark JSONL file."
    )
    parser.add_argument("jsonl", help="Path to a benchmark result JSONL file.")
    return parser.parse_args()


def main(path: str | Path) -> None:
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    by_status = Counter(row.get("status", "unknown") for row in rows)
    print(json.dumps(dict(by_status), sort_keys=True))


if __name__ == "__main__":
    args = parse_args()
    main(args.jsonl)
