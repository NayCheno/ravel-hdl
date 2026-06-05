#!/usr/bin/env python3
"""Check that all golden/artifact files exist for current gate examples.

Reads examples/status.json to determine current gates, then verifies that
each expected golden file exists under tests/golden/.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUS_JSON = ROOT / "examples" / "status.json"
GOLDEN_DIR = ROOT / "tests" / "golden"


def load_current_gates() -> list[dict]:
    entries = json.loads(STATUS_JSON.read_text(encoding="utf-8"))["examples"]
    return [
        e for e in entries
        if e["status"] in ("limited_current_gate", "phase0_mvp_gate")
    ]


def expected_artifacts(example_path: str) -> list[str]:
    stem = Path(example_path).stem
    artifacts = [
        f"tests/golden/check_{stem}.json",
        f"tests/golden/{stem}.sv",
        f"tests/golden/format_{stem}.rvl",
        f"tests/golden/ast_{stem}.json",
        f"tests/golden/trace_{stem}.json",
        f"tests/golden/sv_trace_{stem}.json",
        f"tests/golden/typed_ast_{stem}.json",
    ]
    return artifacts


def main() -> int:
    gates = load_current_gates()
    missing: list[str] = []
    present = 0
    total = 0

    for gate in gates:
        path = gate["path"]
        for artifact in expected_artifacts(path):
            total += 1
            if (ROOT / artifact).exists():
                present += 1
            else:
                missing.append(artifact)

    print(f"Artifact check: {present}/{total} golden files present")

    if missing:
        print(f"MISSING ({len(missing)}):")
        for m in sorted(missing):
            print(f"  {m}")
        return 1

    print("All golden artifacts present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
