import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import circt_mlir_smoke

ROOT = Path(__file__).resolve().parents[2]


class CirctMlirSmokeTest(unittest.TestCase):
    def test_type_label_maps_seed_types(self) -> None:
        self.assertEqual(circt_mlir_smoke.type_label("Clock"), "clock")
        self.assertEqual(circt_mlir_smoke.type_label({"UInt": 8}), "ui8")
        self.assertEqual(circt_mlir_smoke.type_label({"SInt": 4}), "si4")

    def test_smoke_script_emits_representative_mlir_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out_dir = Path(temp_dir) / "mlir"
            proc = subprocess.run(
                [sys.executable, "scripts/circt_mlir_smoke.py", "--out-dir", str(out_dir)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual(summary["schema"], "ravel.circt_mlir_smoke.v1")
            self.assertEqual(summary["status"], "textual_smoke_only")
            emitted = {Path(item["mlir"]).name for item in summary["examples"]}
            self.assertEqual(
                emitted,
                {
                    "counter.mlir",
                    "simple_adder.mlir",
                    "fsm_minimal.mlir",
                    "ready_valid_pipeline.mlir",
                    "sync_fifo.mlir",
                },
            )
            counter_text = (out_dir / "counter.mlir").read_text(encoding="utf-8")
            self.assertIn("ravel.module @Counter", counter_text)
            self.assertIn("ravel.port @clk : input<clock>", counter_text)


if __name__ == "__main__":
    unittest.main()
