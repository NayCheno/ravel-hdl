import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_review_agreement.py"


class LlmReviewAgreementTest(unittest.TestCase):
    def test_agreement_script_writes_merged_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            left = temp / "left.jsonl"
            right = temp / "right.jsonl"
            merged = temp / "merged.jsonl"
            summary = temp / "summary.json"
            left_rows = [
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:left:rep0",
                    "task_id": "task_a",
                    "arm": "ravelhdl",
                    "status": "review_scored",
                    "bug_found": True,
                    "reviewer_reported_bug": True,
                    "confidence_likert_1_5": 5,
                },
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:left:rep0",
                    "task_id": "task_b",
                    "arm": "systemverilog",
                    "status": "review_scored",
                    "bug_found": False,
                    "reviewer_reported_bug": True,
                    "confidence_likert_1_5": 2,
                },
            ]
            right_rows = [
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:right:rep0",
                    "task_id": "task_a",
                    "arm": "ravelhdl",
                    "status": "review_scored",
                    "bug_found": True,
                    "reviewer_reported_bug": True,
                    "confidence_likert_1_5": 4,
                },
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": "llm:right:rep0",
                    "task_id": "task_b",
                    "arm": "systemverilog",
                    "status": "review_scored",
                    "bug_found": True,
                    "reviewer_reported_bug": False,
                    "confidence_likert_1_5": 4,
                },
            ]
            left.write_text(
                "".join(json.dumps(row) + "\n" for row in left_rows),
                encoding="utf-8",
            )
            right.write_text(
                "".join(json.dumps(row) + "\n" for row in right_rows),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    f"left={left}",
                    "--input",
                    f"right={right}",
                    "--out-jsonl",
                    str(merged),
                    "--summary",
                    str(summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            merged_rows = [
                json.loads(line)
                for line in merged.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(merged_rows), 4)
        self.assertEqual({row["reviewer_label"] for row in merged_rows}, {"left", "right"})
        self.assertEqual(payload["schema"], "ravel.llm_review_agreement.v1")
        self.assertEqual(payload["status"], "agreement_results_available")
        self.assertEqual(payload["reviewer_count"], 2)
        self.assertEqual(payload["runner_failed_count"], 0)
        self.assertTrue(payload["acceptance"]["has_at_least_two_reviewers"])
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "llm_review_agreement_not_human_participant_evidence",
        )
        pair = payload["pairwise"][0]
        self.assertEqual(pair["matched_item_count"], 2)
        self.assertEqual(pair["bug_found_agreement_rate"], 0.5)
        self.assertEqual(pair["reported_bug_agreement_rate"], 0.5)
        self.assertEqual(pair["mean_confidence_abs_delta"], 1.5)
        self.assertEqual(pair["by_arm"]["ravelhdl"]["bug_found_agreement_rate"], 1.0)
        self.assertEqual(pair["by_arm"]["systemverilog"]["bug_found_agreement_rate"], 0.0)
        self.assertEqual(pair["disagreements"][0]["field"], "bug_found")


if __name__ == "__main__":
    unittest.main()
