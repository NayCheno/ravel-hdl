import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FormalYosysMutantSmokeTest(unittest.TestCase):
    def test_cli_writes_explicit_skip_rows_when_yosys_is_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "formal_yosys_mutants.jsonl"
            summary_path = temp / "formal_yosys_mutants_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/formal_yosys_mutant_smoke.py",
                    "--yosys",
                    "none",
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary_path),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}",
            )
            rows = [
                json.loads(line)
                for line in jsonl.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            summary = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(summary["schema"], "ravel.formal_yosys_mutant.summary.v1")
        self.assertEqual(summary["claim_status"], "skipped_no_yosys_no_mutant_claim")
        self.assertTrue(summary["all_ok"])
        self.assertEqual(summary["target_count"], len(rows))
        self.assertEqual(summary["read_skipped"], len(rows))
        self.assertEqual(summary["detected_count"], 0)
        self.assertFalse(summary["acceptance"]["mutant_fail_detection_complete"])
        self.assertGreaterEqual(summary["property_class_count"], 3)
        self.assertTrue(all(row["schema"] == "ravel.formal_yosys_mutant.result.v1" for row in rows))
        self.assertTrue(all(row["read_status"] == "skipped_no_yosys" for row in rows))
        self.assertTrue(all(row["proof_status"] == "skipped_no_yosys" for row in rows))
        self.assertTrue(all(row["detected"] is None for row in rows))

    def test_summary_accepts_all_expected_proof_failures(self) -> None:
        from scripts import formal_yosys_mutant_smoke

        rows = [
            {
                "property_class": "ready_valid_hold_safety",
                "read_status": "passed",
                "proof_status": "failed_expected",
                "detected": True,
            },
            {
                "property_class": "fifo_underflow_safety",
                "read_status": "passed",
                "proof_status": "failed_expected",
                "detected": True,
            },
            {
                "property_class": "arbiter_mutual_exclusion_safety",
                "read_status": "passed",
                "proof_status": "failed_expected",
                "detected": True,
            },
        ]
        summary = formal_yosys_mutant_smoke.build_summary(rows, yosys="yosys")

        self.assertEqual(summary["claim_status"], "formal_yosys_mutants_detected")
        self.assertTrue(summary["all_ok"])
        self.assertEqual(summary["target_count"], 3)
        self.assertEqual(summary["detected_count"], 3)
        self.assertTrue(summary["acceptance"]["mutant_fail_detection_complete"])
        self.assertTrue(summary["acceptance"]["has_multiple_property_classes"])

    def test_makefile_exposes_formal_yosys_mutant_target(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("formal-yosys-mutant-smoke:", makefile)
        self.assertIn("docker-formal-yosys-mutant-smoke:", makefile)
        self.assertIn("scripts/formal_yosys_mutant_smoke.py", makefile)
        release_line = next(
            line for line in makefile.splitlines() if line.startswith("release-check:")
        )
        self.assertIn("formal-yosys-mutant-smoke", release_line)


if __name__ == "__main__":
    unittest.main()
