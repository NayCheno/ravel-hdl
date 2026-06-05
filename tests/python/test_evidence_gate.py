"""S0: Evidence gate tests for make evidence JSONL output."""

import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_DIR = ROOT / "build" / "evidence"

REQUIRED_FIELDS = {"example_path", "status", "tool", "ok", "sv_path", "diagnostics", "elapsed_ms"}


class EvidenceGateTest(unittest.TestCase):
    def test_iversilog_evidence_jsonl_schema_stable(self) -> None:
        path = EVIDENCE_DIR / "iverilog.jsonl"
        if not path.exists():
            self.skipTest(f"{path} not found; run 'make evidence' first")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            missing = REQUIRED_FIELDS - set(row.keys())
            self.assertEqual(missing, set(), f"missing fields: {missing}")

    def test_verilator_evidence_jsonl_schema_stable(self) -> None:
        path = EVIDENCE_DIR / "verilator.jsonl"
        if not path.exists():
            self.skipTest(f"{path} not found; run 'make evidence' first")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            missing = REQUIRED_FIELDS - set(row.keys())
            self.assertEqual(missing, set(), f"missing fields: {missing}")

    def test_summary_json_consistent_with_jsonl(self) -> None:
        summary_path = EVIDENCE_DIR / "summary.json"
        iver_path = EVIDENCE_DIR / "iverilog.jsonl"
        if not summary_path.exists() or not iver_path.exists():
            self.skipTest("evidence not yet generated")
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        iver_rows = [json.loads(l) for l in iver_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if summary.get("schema") == "ravel.evidence.summary.v1":
            self.skipTest("stale v1 evidence summary; rerun make evidence")
        self.assertEqual(summary.get("schema"), "ravel.evidence.summary.v2",
            "summary.json must have schema field")
        self.assertEqual(summary["lint"]["total_gates"], len(iver_rows))
        self.assertIsInstance(summary["all_ok"], bool)
        self.assertGreaterEqual(summary["lint"]["iverilog_ok"], 0)
        self.assertGreaterEqual(summary["lint"]["verilator_ok"], 0)
        self.assertIn("sim", summary)
        self.assertIn("known_exceptions", summary)

    def test_makefile_uses_v2_summary_script(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("scripts/summarize_evidence.py", makefile)
        self.assertNotIn("ravel.evidence.summary.v1", makefile)


if __name__ == "__main__":
    unittest.main()
