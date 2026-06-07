import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import human_review_summary

ROOT = Path(__file__).resolve().parents[2]


class HumanReviewSummaryTest(unittest.TestCase):
    def test_summary_script_emits_protocol_ready_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out = Path(temp_dir) / "human_review_summary.json"
            proc = subprocess.run(
                [sys.executable, "scripts/human_review_summary.py", "--out", str(out)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.human_review_summary.v1")
        self.assertEqual(payload["status"], "protocol_ready_no_participants")
        self.assertEqual(payload["pilot_target"]["completed_participants"], 0)
        self.assertTrue(payload["all_ok"])
        self.assertGreaterEqual(payload["task_count"], 5)
        self.assertGreaterEqual(payload["arm_count"], 3)
        self.assertIn("review_time_seconds", payload["metrics"])

    def test_validate_registry_rejects_missing_task_source(self) -> None:
        errors = human_review_summary.validate_registry(
            {
                "schema": "ravel.human_review_study.v1",
                "pilot_target": {
                    "participants_min": 1,
                    "participants_max": 2,
                    "completed_participants": 0,
                },
                "arms": [{"name": "systemverilog"}],
                "metrics": ["review_time_seconds"],
                "tasks": [
                    {
                        "task_id": "missing",
                        "category": "ready_valid_protocol",
                        "ground_truth_bug": "bug",
                        "bug_fixture": "tests/fixtures/protocol_mutants/ready_valid_data_change_under_backpressure.json",
                        "source_location": {"file": "examples/does_not_exist.rvl", "line": 1},
                        "representations": {"systemverilog": "tests/golden/ready_valid_pass.sv"},
                    }
                ],
            }
        )

        self.assertIn(
            "missing: missing source_location file examples/does_not_exist.rvl",
            errors,
        )


if __name__ == "__main__":
    unittest.main()
