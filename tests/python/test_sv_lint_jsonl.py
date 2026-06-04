"""P9-1: Tests for scripts/sv_lint_current_gates.py JSONL schema."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "sv_lint_current_gates.py"

REQUIRED_JSONL_FIELDS = {
    "example_path",
    "status",
    "tool",
    "ok",
    "sv_path",
    "diagnostics",
    "elapsed_ms",
}

VALID_STATUSES = {"ok", "fail"}


class SvLintJsonlTest(unittest.TestCase):
    def test_script_emits_jsonl_with_required_fields(self) -> None:
        """P9-1: JSONL output must contain all required fields per schema."""
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--jsonl", "-"],
            cwd=ROOT, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        self.assertGreater(len(lines), 0, "should emit at least one row")

        for line in lines:
            row = json.loads(line)
            missing = REQUIRED_JSONL_FIELDS - set(row.keys())
            self.assertEqual(missing, set(),
                f"missing required fields: {missing} in row: {row}")
            self.assertIn(row["status"], VALID_STATUSES,
                f"invalid status '{row['status']}'")
            self.assertIsInstance(row["ok"], bool)
            self.assertIsInstance(row["diagnostics"], list)
            self.assertIsInstance(row["elapsed_ms"], int)

    def test_gate_count_matches_status_json(self) -> None:
        """P9-1: Number of linted examples matches current gates in status.json."""
        status_json = json.loads(
            (ROOT / "examples" / "status.json").read_text(encoding="utf-8")
        )
        gate_count = sum(
            1 for e in status_json["examples"]
            if e["status"] in {"phase0_mvp_gate", "limited_current_gate"}
        )

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--jsonl", "-"],
            cwd=ROOT, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False,
        )
        lines = [line for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), gate_count,
            f"expected {gate_count} rows, got {len(lines)}")


if __name__ == "__main__":
    unittest.main()
