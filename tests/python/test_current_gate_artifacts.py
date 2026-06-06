import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class CurrentGateArtifactCheckTest(unittest.TestCase):
    def test_current_gate_artifact_script_checks_typed_ast_expressions(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_current_gate_artifacts.py"],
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
        self.assertIn("All golden artifacts present.", result.stdout)
        self.assertIn("Typed AST expression check:", result.stdout)
        self.assertIn(
            "All current-gate typed AST expressions are parsed.",
            result.stdout,
        )


if __name__ == "__main__":
    unittest.main()
