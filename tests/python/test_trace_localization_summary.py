import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import trace_localization_summary

ROOT = Path(__file__).resolve().parents[2]


class TraceLocalizationSummaryTest(unittest.TestCase):
    def test_summary_script_generates_confusion_matrix(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out = Path(temp_dir) / "trace_localization_summary.json"
            proc = subprocess.run(
                [sys.executable, "scripts/trace_localization_summary.py", "--out", str(out)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.trace_localization_summary.v1")
        self.assertEqual(payload["status"], "registry_smoke_no_repair_experiment")
        self.assertTrue(payload["all_ok"])
        self.assertGreaterEqual(payload["case_count"], 6)
        self.assertIn("parser", payload["confusion_matrix"])
        self.assertIn("checker", payload["confusion_matrix"])
        self.assertIn("simulation", payload["confusion_matrix"])

    def test_validate_case_rejects_missing_ground_truth_location(self) -> None:
        errors = trace_localization_summary.validate_case(
            {
                "case_id": "bad",
                "error_stage": "checker",
                "source_path": "examples/counter.rvl",
                "expected_signal": ["RVL0000"],
            }
        )

        self.assertIn("bad: missing ground_truth_source_location", errors)


if __name__ == "__main__":
    unittest.main()
