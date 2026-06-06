import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ClaimBoundaryTest(unittest.TestCase):
    def test_claim_boundary_script_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_claim_boundaries.py"],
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
        self.assertIn("claim boundary check ok", result.stdout)

    def test_makefile_exposes_claim_check(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("claim-check:", makefile)
        self.assertIn("scripts/check_claim_boundaries.py", makefile)
        release_line = next(
            line for line in makefile.splitlines() if line.startswith("release-check:")
        )
        self.assertIn("claim-check", release_line)


if __name__ == "__main__":
    unittest.main()
