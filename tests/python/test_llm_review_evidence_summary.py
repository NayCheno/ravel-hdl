import json
import tempfile
import unittest
from pathlib import Path

from scripts import human_review_summary
from scripts import llm_review_evidence_summary


ROOT = Path(__file__).resolve().parents[2]


def reviewer_rows(model: str, *, bug_found: bool = True) -> list[dict]:
    rows: list[dict] = []
    registry = human_review_summary.load_registry(
        ROOT / "benchmarks" / "human_review_study.json"
    )
    for task in registry["tasks"]:
        for arm in registry["arms"]:
            rows.append(
                {
                    "schema": "ravel.human_review.result.v1",
                    "reviewer_type": "llm",
                    "participant_id": f"llm:{model}:rep0",
                    "model": model,
                    "task_id": task["task_id"],
                    "arm": arm["name"],
                    "status": "review_scored",
                    "bug_found": bug_found,
                    "reviewer_reported_bug": bug_found,
                    "confidence_likert_1_5": 4,
                    "review_time_seconds": 10,
                    "time_to_first_bug_seconds": 8,
                }
            )
    return rows


class LlmReviewEvidenceSummaryTest(unittest.TestCase):
    def test_build_summary_keeps_llm_reviewers_out_of_human_count(self) -> None:
        registry = human_review_summary.load_registry(
            ROOT / "benchmarks" / "human_review_study.json"
        )
        inputs = [
            ("a", ROOT / "a.jsonl", reviewer_rows("a")),
            ("b", ROOT / "b.jsonl", reviewer_rows("b")),
            ("c", ROOT / "c.jsonl", reviewer_rows("c", bug_found=False)),
        ]
        merged = []
        for label, _path, rows in inputs:
            for index, row in enumerate(rows):
                merged.append(
                    {
                        **row,
                        "reviewer_label": label,
                        "evidence_input_index": index,
                    }
                )
        human_summary = human_review_summary.summarize(registry, merged)

        payload = llm_review_evidence_summary.build_summary(
            registry=registry,
            registry_path=ROOT / "benchmarks" / "human_review_study.json",
            inputs=inputs,
            merged_rows=merged,
            out_jsonl=ROOT / "build" / "evidence" / "llm_review_evidence_merged.jsonl",
            human_summary=human_summary,
        )

        self.assertEqual(payload["schema"], "ravel.llm_review_evidence.summary.v1")
        self.assertEqual(payload["reviewer_count"], 3)
        self.assertEqual(payload["completed_llm_reviewers"], 3)
        self.assertEqual(payload["completed_participants"], 0)
        self.assertTrue(payload["acceptance"]["has_three_llm_reviewers"])
        self.assertTrue(payload["acceptance"]["human_participant_claim_disabled"])
        self.assertTrue(payload["acceptance"]["has_pairwise_agreement"])
        self.assertTrue(payload["acceptance"]["llm_surrogate_review_gate_satisfied"])
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "llm_review_surrogate_gate_satisfied",
        )
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["agreement"]["reviewer_count"], 3)

    def test_load_inputs_skips_missing_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            missing = Path(temp_dir) / "missing.jsonl"
            inputs = llm_review_evidence_summary.load_inputs(
                [f"missing={missing.as_posix()}"]
            )

        self.assertEqual(inputs, [])

    def test_cli_writes_merged_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            a = temp / "a.jsonl"
            b = temp / "b.jsonl"
            a.write_text(
                "".join(json.dumps(row) + "\n" for row in reviewer_rows("a")),
                encoding="utf-8",
            )
            b.write_text(
                "".join(json.dumps(row) + "\n" for row in reviewer_rows("b")),
                encoding="utf-8",
            )
            out_jsonl = temp / "merged.jsonl"
            summary = temp / "summary.json"
            human_summary = temp / "human_summary.json"

            rc = llm_review_evidence_summary.main_with_args_for_test(
                [
                    "--input",
                    f"a={a.as_posix()}",
                    "--input",
                    f"b={b.as_posix()}",
                    "--out-jsonl",
                    out_jsonl.as_posix(),
                    "--summary",
                    summary.as_posix(),
                    "--human-summary",
                    human_summary.as_posix(),
                ]
            )

            self.assertEqual(rc, 0)
            self.assertTrue(out_jsonl.is_file())
            self.assertTrue(summary.is_file())
            self.assertTrue(human_summary.is_file())
            payload = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(payload["reviewer_count"], 2)
            self.assertTrue(payload["acceptance"]["has_pairwise_agreement"])


if __name__ == "__main__":
    unittest.main()
