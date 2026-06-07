import json
import subprocess
import sys
import unittest
from pathlib import Path

from scripts import check_parser_v1_current_gates

ROOT = Path(__file__).resolve().parents[2]


class ParserV1CurrentGateTest(unittest.TestCase):
    def test_current_gate_examples_are_discovered_from_status(self) -> None:
        examples = check_parser_v1_current_gates.current_gate_examples()

        self.assertGreaterEqual(len(examples), 42)
        self.assertIn("examples/counter.rvl", examples)
        self.assertIn("examples/saturating_add.rvl", examples)

    def test_parser_v1_module_names_match_legacy_ast_names(self) -> None:
        block_tree = {
            "items": [
                {"kind": "block", "block_kind": "Module", "name": "A", "span": {"line": 1, "column": 1}},
                {"kind": "block", "block_kind": "Module", "name": "B", "span": {"line": 5, "column": 1}},
            ]
        }
        ast_json = {"modules": [{"name": "A"}, {"name": "B"}]}

        self.assertEqual(
            check_parser_v1_current_gates.validate_against_ast(
                "examples/two_module_counter_top.rvl", block_tree, ast_json
            ),
            [],
        )
        mismatch = check_parser_v1_current_gates.validate_against_ast(
            "examples/bad.rvl", block_tree, {"modules": [{"name": "A"}]}
        )
        self.assertIn("do not match legacy AST", mismatch[0])


    def test_summary_payload_records_gate_count_and_errors(self) -> None:
        summary = ROOT / "build" / "test_parser_v1_current_gates" / "summary.json"
        check_parser_v1_current_gates.write_summary(
            summary,
            ["examples/counter.rvl"],
            [],
        )

        payload = json.loads(summary.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "ravel.parser_v1_current_gates.v1")
        self.assertEqual(payload["gate_count"], 1)
        self.assertTrue(payload["all_ok"])
        self.assertTrue(payload["legacy_ast_parity"])
        self.assertEqual(payload["checked_gates"], ["examples/counter.rvl"])
        self.assertEqual(payload["errors"], [])

    def test_validate_payload_rejects_missing_module_root(self) -> None:
        errors = check_parser_v1_current_gates.validate_payload(
            "examples/bad.rvl",
            {
                "schema": "ravel.parser_v1_block_tree.v1",
                "source": "examples/bad.rvl",
                "items": [{"kind": "Statement", "span": {"line": 1, "column": 1}}],
            },
        )

        self.assertIn("examples/bad.rvl: block tree has no module root", errors)

    def test_script_accepts_limited_current_gates(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_parser_v1_current_gates.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )

        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn("parser-v1 current-gate check ok", result.stdout)


if __name__ == "__main__":
    unittest.main()
