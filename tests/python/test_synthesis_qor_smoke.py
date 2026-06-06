import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class SynthesisQorSmokeTest(unittest.TestCase):
    def test_synthesis_qor_smoke_generates_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out = temp / "synthesis_qor_summary.json"
            sv_dir = temp / "sv"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/synthesis_qor_smoke.py",
                    "--out",
                    str(out),
                    "--sv-dir",
                    str(sv_dir),
                    "--targets",
                    "examples/simple_adder.rvl",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.synthesis_qor_smoke.v1")
        self.assertEqual(payload["target_count"], 1)
        self.assertIn(payload["qor_claim_status"], {
            "synthesis_smoke_available",
            "not_claimed_without_synthesis",
        })
        row = payload["results"][0]
        self.assertEqual(row["target"], "examples/simple_adder.rvl")
        self.assertTrue(row["emit_ok"])
        self.assertIn(row["synth_status"], {"passed", "failed", "skipped_no_yosys"})
        self.assertIsInstance(row["structural_metrics"]["module_count"], int)
        self.assertGreaterEqual(row["structural_metrics"]["line_count"], 1)

    def test_makefile_exposes_synthesis_qor_targets(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("synthesis-qor-smoke:", makefile)
        self.assertIn("docker-synthesis-qor-smoke:", makefile)
        self.assertIn("scripts/synthesis_qor_smoke.py", makefile)
        release_line = next(
            line for line in makefile.splitlines() if line.startswith("release-check:")
        )
        self.assertIn("synthesis-qor-smoke", release_line)


if __name__ == "__main__":
    unittest.main()
