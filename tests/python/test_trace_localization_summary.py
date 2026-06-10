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
        self.assertEqual(payload["prediction_count"], 0)
        self.assertIsNone(payload["localization_accuracy"])
        self.assertIn("parser", payload["confusion_matrix"])
        self.assertIn("checker", payload["confusion_matrix"])
        self.assertIn("simulation", payload["confusion_matrix"])

    def test_summary_script_scores_prediction_results(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            results = temp / "trace_results.jsonl"
            out = temp / "trace_localization_summary.json"
            results.write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_localization.result.v1",
                        "case_id": "checker_undeclared_rhs",
                        "condition": "trace_feedback",
                        "predicted_stage": "checker",
                        "predicted_locations": [
                            {
                                "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                                "line": 4,
                                "column": 1,
                            }
                        ],
                        "repair_ok": True,
                        "repair_iters": 1,
                        "token_budget": 1024,
                        "model": "mock-model",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_localization_summary.py",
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

        self.assertEqual(payload["status"], "results_available")
        self.assertEqual(payload["prediction_count"], 1)
        self.assertEqual(payload["top1_accuracy"], 1.0)
        self.assertEqual(payload["top3_accuracy"], 1.0)
        self.assertEqual(payload["mean_reciprocal_rank"], 1.0)
        self.assertEqual(payload["repair_pass_rate"], 1.0)
        self.assertEqual(payload["median_repair_iters"], 1.0)
        self.assertEqual(payload["confusion_matrix"]["checker"]["checker"], 1)

    def test_summary_skips_runner_failed_rows_for_prediction_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            results = temp / "trace_results.jsonl"
            out = temp / "trace_localization_summary.json"
            results.write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_localization.result.v1",
                        "case_id": "checker_undeclared_rhs",
                        "status": "runner_failed",
                        "condition": "trace_feedback",
                        "predicted_stage": "unknown",
                        "predicted_locations": [],
                        "error": "provider timed out",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_localization_summary.py",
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

        self.assertEqual(payload["attempt_count"], 1)
        self.assertEqual(payload["prediction_count"], 0)
        self.assertEqual(payload["status"], "registry_smoke_no_repair_experiment")
        self.assertIsNone(payload["top1_accuracy"])
        self.assertEqual(payload["confusion_matrix"]["checker"]["checker"], 0)

    def test_summary_normalizes_known_stage_aliases(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            results = temp / "trace_results.jsonl"
            out = temp / "trace_localization_summary.json"
            results.write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_localization.result.v1",
                        "case_id": "checker_undeclared_rhs",
                        "status": "prediction_scored",
                        "predicted_stage": "check",
                        "predicted_locations": [
                            {
                                "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                                "line": 4,
                                "column": 1,
                            }
                        ],
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_localization_summary.py",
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

        self.assertEqual(payload["confusion_matrix"]["checker"]["checker"], 1)
        self.assertNotIn("check", payload["confusion_matrix"]["checker"])
        row = next(row for row in payload["rows"] if row["case_id"] == "checker_undeclared_rhs")
        self.assertEqual(row["predicted_stage"], "checker")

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
