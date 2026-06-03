#!/usr/bin/env python3
"""Analysis skeleton for JSONL benchmark outputs."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path


def main(path: str) -> None:
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    by_status = Counter(row.get("status", "unknown") for row in rows)
    print(dict(by_status))


if __name__ == "__main__":
    main(sys.argv[1])
