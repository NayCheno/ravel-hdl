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
        self.assertIn(
            "pipelined_arithmetic",
            payload["qor_task_categories"],
        )
        self.assertEqual(payload["qor_result_schema"]["latency_cycles"], "integer|null")
        row = payload["results"][0]
        self.assertEqual(row["target"], "examples/simple_adder.rvl")
        self.assertTrue(row["emit_ok"])
        self.assertIn(row["synth_status"], {"passed", "failed", "skipped_no_yosys"})
        self.assertIn("synthesis_sv_path", row)
        self.assertEqual(row["synthesis_view_assertions_stripped"], 0)
        self.assertIsInstance(row["structural_metrics"]["module_count"], int)
        self.assertGreaterEqual(row["structural_metrics"]["line_count"], 1)
        metrics = row["qor_metrics"]
        for field in (
            "area",
            "lut_count",
            "cell_count",
            "fmax_mhz",
            "latency_cycles",
            "throughput",
            "warnings",
            "structural_proxy",
        ):
            self.assertIn(field, metrics)
        self.assertEqual(metrics["latency_cycles"], 0)
        self.assertIsInstance(metrics["warnings"], list)

    def test_yosys_metric_parser_extracts_stat_counts(self) -> None:
        from scripts import synthesis_qor_smoke

        metrics = synthesis_qor_smoke.parse_yosys_metrics(
            "Number of wires: 12\nNumber of wire bits: 34\nNumber of cells: 56\n"
        )

        self.assertEqual(metrics["wire_count"], 12)
        self.assertEqual(metrics["wire_bits"], 34)
        self.assertEqual(metrics["cell_count"], 56)

    def test_synthesis_view_strips_inline_assert_properties(self) -> None:
        from scripts import synthesis_qor_smoke

        with tempfile.TemporaryDirectory() as temp_dir:
            sv_path = Path(temp_dir) / "with_asserts.sv"
            sv_path.write_text(
                "\n".join(
                    [
                        "module WithAsserts(input logic clk);",
                        "  logic a;",
                        "  assert property (@(posedge clk) a);",
                        "endmodule",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            synth_path, stripped = synthesis_qor_smoke.synthesis_view(
                sv_path=sv_path,
                sv_text=sv_path.read_text(encoding="utf-8"),
            )
            synth_text = synth_path.read_text(encoding="utf-8")

            self.assertEqual(stripped, 1)
            self.assertTrue(synth_path.name.endswith(".synth.sv"))
            self.assertNotIn("assert property", synth_text)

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
