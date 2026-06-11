import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FormalYosysSmokeTest(unittest.TestCase):
    def test_summary_explicitly_skips_when_tools_are_unavailable(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out = temp / "formal_yosys_summary.json"
            sv_dir = temp / "sv"
            sby_dir = temp / "sby"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/formal_yosys_smoke.py",
                    "--out",
                    str(out),
                    "--sv-dir",
                    str(sv_dir),
                    "--sby-dir",
                    str(sby_dir),
                    "--yosys",
                    "none",
                    "--sby",
                    "none",
                    "--targets",
                    "examples/ready_valid_register_slice.rvl",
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
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.formal_yosys_smoke.v1")
        self.assertEqual(payload["flow"], "external_formal_readiness")
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["claim_status"], "skipped_no_yosys_no_formal_claim")
        self.assertFalse(payload["tools"]["yosys_available"])
        self.assertFalse(payload["tools"]["symbiyosys_available"])
        self.assertFalse(payload["run_yosys_sat_proofs"])
        self.assertEqual(payload["target_count"], 1)
        self.assertEqual(payload["property_class_count"], 1)
        self.assertEqual(payload["assertion_bearing_targets"], 1)
        self.assertEqual(payload["yosys_read_skipped"], 1)
        self.assertEqual(payload["proof_skipped_or_not_run"], 1)
        self.assertEqual(payload["yosys_sat_skipped_or_not_run"], 1)
        self.assertTrue(payload["acceptance"]["bounded_sat_passes_when_requested"])
        self.assertTrue(payload["acceptance"]["tool_skip_or_readiness_is_explicit"])
        row = payload["results"][0]
        self.assertTrue(row["emit_ok"])
        self.assertIn("formal_sv_path", row)
        self.assertGreaterEqual(row["formal_view_assertions_lowered"], 1)
        self.assertEqual(row["yosys_read_status"], "skipped_no_yosys")
        self.assertEqual(row["yosys_sat_status"], "not_run")
        self.assertIsNone(row["yosys_sat_ok"])
        self.assertEqual(row["proof_status"], "skipped_no_yosys")
        self.assertGreaterEqual(row["sv_assertion_metrics"]["assertion_count"], 1)

    def test_formal_read_view_lowers_clocked_assert_property(self) -> None:
        from scripts import formal_yosys_smoke

        with tempfile.TemporaryDirectory() as temp_dir:
            sv_path = Path(temp_dir) / "formal_input.sv"
            sv_text = "\n".join(
                [
                    "module FormalInput(input logic clk, input logic rst);",
                    "  logic a;",
                    "  assert property (@(posedge clk) disable iff (rst) ((a == 1)));",
                    "endmodule",
                ]
            ) + "\n"
            sv_path.write_text(sv_text, encoding="utf-8")

            formal_path, lowered = formal_yosys_smoke.formal_read_view(
                sv_path=sv_path,
                sv_text=sv_text,
            )
            formal_text = formal_path.read_text(encoding="utf-8")

        self.assertEqual(lowered, 1)
        self.assertTrue(formal_path.name.endswith(".formal.sv"))
        self.assertNotIn("assert property", formal_text)
        self.assertIn("always @(posedge clk)", formal_text)
        self.assertIn("if (!(rst))", formal_text)
        self.assertIn("assert ((a == 1));", formal_text)

    def test_module_name_uses_ravel_source_name(self) -> None:
        from scripts import formal_yosys_smoke

        self.assertEqual(
            formal_yosys_smoke.module_name("examples/fsm_arbiter.rvl"),
            "Arbiter",
        )

    def test_claim_status_distinguishes_yosys_sat_results(self) -> None:
        from scripts import formal_yosys_smoke

        self.assertEqual(
            formal_yosys_smoke.claim_status(
                yosys="yosys",
                sby=None,
                run_sby_proofs=False,
                run_yosys_sat_proofs=True,
                proof_failures=0,
                proof_passes=2,
            ),
            "bounded_yosys_sat_results_available",
        )
        self.assertEqual(
            formal_yosys_smoke.claim_status(
                yosys="yosys",
                sby=None,
                run_sby_proofs=False,
                run_yosys_sat_proofs=True,
                proof_failures=1,
                proof_passes=1,
            ),
            "bounded_yosys_sat_failed_no_formal_claim",
        )

    def test_makefile_exposes_formal_yosys_targets(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("formal-yosys-smoke:", makefile)
        self.assertIn("docker-formal-yosys-smoke:", makefile)
        self.assertIn("formal-yosys-sat-smoke:", makefile)
        self.assertIn("docker-formal-yosys-sat-smoke:", makefile)
        self.assertIn("scripts/formal_yosys_smoke.py", makefile)
        release_line = next(
            line for line in makefile.splitlines() if line.startswith("release-check:")
        )
        self.assertIn("formal-yosys-smoke", release_line)


if __name__ == "__main__":
    unittest.main()
