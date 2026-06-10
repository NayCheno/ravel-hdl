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
        self.assertEqual(payload["completed_participants"], 0)
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "insufficient_participants_for_superiority_claim",
        )
        self.assertTrue(payload["all_ok"])
        self.assertGreaterEqual(payload["task_count"], 5)
        self.assertGreaterEqual(payload["arm_count"], 3)
        self.assertEqual(payload["row_status_counts"], {})
        self.assertIn("review_time_seconds", payload["metrics"])

    def test_summary_script_scores_anonymous_result_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            results = temp / "human_review_results.jsonl"
            out = temp / "human_review_summary.json"
            rows = [
                {
                    "schema": "ravel.human_review.result.v1",
                    "participant_id": "p01",
                    "task_id": "review_ready_valid_backpressure",
                    "arm": "ravelhdl",
                    "status": "review_scored",
                    "review_time_seconds": 120,
                    "bug_found": True,
                    "confidence_likert_1_5": 4,
                    "time_to_first_bug_seconds": 60,
                },
                {
                    "schema": "ravel.human_review.result.v1",
                    "participant_id": "p02",
                    "task_id": "review_ready_valid_backpressure",
                    "arm": "systemverilog",
                    "status": "review_scored",
                    "review_time_seconds": 180,
                    "bug_found": False,
                    "confidence_likert_1_5": 3,
                    "time_to_first_bug_seconds": 180,
                },
            ]
            results.write_text(
                "".join(json.dumps(row) + "\n" for row in rows),
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/human_review_summary.py",
                    "--results",
                    str(results),
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["status"], "pilot_results_available")
        self.assertEqual(payload["result_row_count"], 2)
        self.assertEqual(payload["scored_result_row_count"], 2)
        self.assertEqual(payload["completed_participants"], 2)
        self.assertEqual(payload["row_status_counts"], {"review_scored": 2})
        self.assertEqual(payload["pilot_target"]["completed_participants"], 2)
        self.assertEqual(
            payload["analysis_by_arm"]["ravelhdl"]["bug_finding_accuracy"],
            1.0,
        )
        self.assertEqual(
            payload["analysis_by_arm"]["systemverilog"]["bug_finding_accuracy"],
            0.0,
        )
        self.assertEqual(
            payload["analysis_by_arm"]["ravelhdl"]["median_review_time_seconds"],
            120.0,
        )
        self.assertEqual(payload["acceptance"]["completed_participants_ge_8"], False)
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "insufficient_participants_for_superiority_claim",
        )

    def test_summary_keeps_llm_reviewers_out_of_human_participant_count(self) -> None:
        registry = human_review_summary.load_registry(ROOT / "benchmarks" / "human_review_study.json")
        payload = human_review_summary.summarize(
            registry,
            [
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:mock:rep0",
                    "task_id": "review_ready_valid_backpressure",
                    "arm": "ravelhdl",
                    "status": "review_scored",
                    "review_time_seconds": 12.5,
                    "bug_found": True,
                    "confidence_likert_1_5": 4,
                    "time_to_first_bug_seconds": 12.5,
                },
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:mock:rep0",
                    "task_id": "review_ready_valid_backpressure",
                    "arm": "systemverilog",
                    "status": "runner_failed",
                    "review_time_seconds": 10.0,
                    "bug_found": False,
                    "confidence_likert_1_5": 1,
                    "time_to_first_bug_seconds": None,
                }
            ],
        )

        self.assertEqual(payload["status"], "llm_review_results_available")
        self.assertEqual(payload["completed_participants"], 0)
        self.assertEqual(payload["completed_llm_reviewers"], 1)
        self.assertEqual(payload["result_row_count"], 2)
        self.assertEqual(payload["scored_result_row_count"], 1)
        self.assertEqual(payload["reviewer_type_counts"], {"llm": 2})
        self.assertEqual(
            payload["row_status_counts"],
            {"review_scored": 1, "runner_failed": 1},
        )
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "llm_review_pilot_not_human_participant_evidence",
        )
        self.assertEqual(payload["analysis_by_arm"]["ravelhdl"]["row_count"], 1)
        self.assertEqual(payload["analysis_by_arm"]["systemverilog"]["row_count"], 0)
        self.assertIsNone(
            payload["analysis_by_arm"]["systemverilog"]["bug_finding_accuracy"]
        )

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
