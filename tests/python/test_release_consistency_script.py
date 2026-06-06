import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ReleaseConsistencyScriptTest(unittest.TestCase):
    def test_release_consistency_script_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_release_consistency.py"],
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
        self.assertIn("release consistency ok", result.stdout)
        self.assertIn("33 current gates", result.stdout)


if __name__ == "__main__":
    unittest.main()
