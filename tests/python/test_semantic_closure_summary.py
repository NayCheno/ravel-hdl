import unittest

from scripts import semantic_closure_summary


class SemanticClosureSummaryTest(unittest.TestCase):
    def test_build_summary_marks_current_slice_met_when_all_checks_pass(self) -> None:
        rows = [
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "artifact_golden_closure",
                "status": "passed",
            },
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "parser_v1_current_gates",
                "status": "passed",
            },
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "expression_support_matrix",
                "status": "passed",
            },
        ]

        payload = semantic_closure_summary.build_summary(rows, gate_count=42)

        self.assertEqual(payload["schema"], semantic_closure_summary.SUMMARY_SCHEMA)
        self.assertTrue(payload["all_ok"])
        self.assertTrue(
            payload["acceptance"]["current_slice_semantic_closure_satisfied"]
        )
        self.assertIn("not a full-language", payload["claim_boundary"])

    def test_build_summary_keeps_failures_visible(self) -> None:
        rows = [
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "artifact_golden_closure",
                "status": "failed",
            },
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "parser_v1_current_gates",
                "status": "passed",
            },
            {
                "schema": semantic_closure_summary.ROW_SCHEMA,
                "check": "expression_support_matrix",
                "status": "passed",
            },
        ]

        payload = semantic_closure_summary.build_summary(rows, gate_count=42)

        self.assertFalse(payload["all_ok"])
        self.assertEqual(payload["failed_check_count"], 1)
        self.assertFalse(payload["acceptance"]["artifact_golden_closure_passed"])


if __name__ == "__main__":
    unittest.main()
