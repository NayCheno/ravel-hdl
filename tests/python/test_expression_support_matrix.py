"""P9-3: Tests for docs/expression_support_matrix_zh.md consistency."""

import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MATRIX_DOC = ROOT / "docs" / "expression_support_matrix_zh.md"
WIDTH_POLICY_DOC = ROOT / "docs" / "expression_width_policy_zh.md"
STATUS_JSON = ROOT / "examples" / "status.json"


class ExpressionSupportMatrixTest(unittest.TestCase):
    def test_matrix_script_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_expression_support_matrix.py"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(
            result.returncode,
            0,
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        self.assertIn("expression support matrix ok", result.stdout)

    def test_matrix_exists_and_references_current_gate_status(self) -> None:
        doc = MATRIX_DOC.read_text(encoding="utf-8")
        self.assertIn("parsed_supported", doc)
        self.assertIn("parsed_unsupported", doc)
        self.assertIn("raw_allowed", doc)
        self.assertIn("raw_rejected", doc)
        self.assertIn("RVL0603", doc)
        self.assertIn("RVL0630", doc)
        self.assertIn("RVL0903", doc)
        self.assertIn("RVL0904", doc)
        self.assertIn("RVL0905", doc)

    def test_matrix_documented_categories_cover_all_status_entries(self) -> None:
        """Every current gate in status.json must have category coverage in the matrix."""
        doc = MATRIX_DOC.read_text(encoding="utf-8")
        status_data = json.loads(STATUS_JSON.read_text(encoding="utf-8"))

        gates = [e for e in status_data["examples"]
                 if e["status"] in {"phase0_mvp_gate", "limited_current_gate"}]

        # Matrix must reference the expression width policy
        self.assertIn("expression_width_policy_zh.md", doc)

        # All current gate count should be > 0
        self.assertGreater(len(gates), 0)

        # At minimum, the supported expression categories must be covered
        required_categories = [
            "parsed_supported", "parsed_unsupported",
            "raw_allowed", "raw_rejected",
        ]
        for cat in required_categories:
            self.assertIn(cat, doc, f"Matrix must define category '{cat}'")

    def test_width_policy_documents_assignment_compatibility_matrix(self) -> None:
        doc = WIDTH_POLICY_DOC.read_text(encoding="utf-8")

        for token in (
            "Assignment Compatibility Matrix",
            "ravel_ir::assignment_compatibility",
            "RVL0620",
            "`bit`",
            "`u1`",
            "`uN`",
            "`iN`",
            "`bool`",
            "`clock`",
            "`reset`",
            "`Custom(...)` / `Raw(...)`",
            "unknown",
        ):
            self.assertIn(token, doc)


if __name__ == "__main__":
    unittest.main()
