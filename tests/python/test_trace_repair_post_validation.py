import json
import tempfile
import unittest
from pathlib import Path

from scripts import trace_repair_ablation_summary
from scripts import trace_repair_post_validation


ROOT = Path(__file__).resolve().parents[2]


class TraceRepairPostValidationTest(unittest.TestCase):
    def test_eligible_row_requires_successful_feedback_repair(self) -> None:
        row = {
            "condition": "verification_feedback_live_repair",
            "status": "repair_pass",
            "ok": True,
            "source_path": "build/repair/case.rvl",
        }

        self.assertTrue(trace_repair_post_validation.eligible_row(row, None))
        self.assertFalse(
            trace_repair_post_validation.eligible_row(
                {**row, "condition": "trace_feedback_live_repair"},
                None,
            )
        )
        self.assertFalse(
            trace_repair_post_validation.eligible_row(
                {**row, "status": "repair_failed", "ok": False},
                None,
            )
        )

    def test_supplemental_row_does_not_add_repair_attempt(self) -> None:
        source = {
            "case_id": "case-a",
            "task_id": "trace-repair-case-a",
            "condition": "verification_feedback_live_repair",
            "fixture": "benchmarks/trace_localization.json",
            "status": "repair_pass",
            "ok": True,
            "phase": "check",
            "repair_iters": 1,
            "model": "model-a",
            "client": "openai",
            "source_path": "build/repair/case-a.rvl",
            "verification_feedback_available": True,
            "synthesis_feedback_available": False,
            "trace_feedback_available": False,
        }
        validation = {
            "stage": "verification",
            "all_ok": True,
            "artifact_path": "build/evidence/post_validation.json",
        }

        row = trace_repair_post_validation.post_validation_row(
            source,
            validation,
            input_jsonl=ROOT / "build" / "evidence" / "repair.jsonl",
        )
        derived = trace_repair_ablation_summary.repair_result_row(
            input_label="post_validation",
            input_path=ROOT / "build" / "evidence" / "post_validation.jsonl",
            row=row,
        )
        condition = trace_repair_ablation_summary.summarize_repair_condition(
            "verification_feedback_live_repair",
            [derived],
        )

        self.assertEqual(row["status"], "post_validated")
        self.assertEqual(condition["repair_attempts"], 0)
        self.assertEqual(condition["post_validation_count"], 1)
        self.assertEqual(condition["post_validation_passes"], 1)

    def test_summary_counts_missing_tools_from_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            artifact = temp / "post_validation.json"
            artifact.write_text(
                json.dumps(
                    {
                        "emit": {"ok": True},
                        "tool": {"available": False},
                    }
                ),
                encoding="utf-8",
            )
            rows = [
                {
                    "status": "post_validated",
                    "post_validation_stage": "synthesis",
                    "post_validation_ok": False,
                    "post_validation_artifact": artifact.as_posix(),
                }
            ]

            summary = trace_repair_post_validation.summarize(
                rows,
                input_jsonl=temp / "repair.jsonl",
                out_jsonl=temp / "post_validation.jsonl",
            )

        self.assertEqual(summary["post_validation_count"], 1)
        self.assertEqual(summary["post_validation_passes"], 0)
        self.assertEqual(summary["tool_missing_count"], 1)
        self.assertFalse(summary["all_ok"])


if __name__ == "__main__":
    unittest.main()
