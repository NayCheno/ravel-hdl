import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class ProtocolEvidenceTest(unittest.TestCase):
    def test_protocol_evidence_script_generates_summary_and_skeletons(self) -> None:
        out_dir = ROOT / "build" / "test_protocol_evidence"
        summary = out_dir / "protocol_summary.json"
        result = subprocess.run(
            [
                sys.executable,
                "scripts/protocol_evidence.py",
                "--out-dir",
                str(out_dir),
                "--summary",
                str(summary),
            ],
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
        payload = json.loads(summary.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "ravel.protocol_evidence.v1")
        self.assertEqual(payload["current_gate_count"], 33)
        self.assertGreaterEqual(payload["ready_valid_gate_count"], 7)
        ready_valid_paths = {entry["path"] for entry in payload["ready_valid_gates"]}
        self.assertIn("examples/ready_valid_pass.rvl", ready_valid_paths)
        self.assertIn("examples/sync_fifo.rvl", ready_valid_paths)

        monitor = out_dir / "ready_valid_hold_monitor.sv"
        fifo = out_dir / "fifo_property_skeleton.sv"
        self.assertIn("ravel_ready_valid_hold_monitor", monitor.read_text(encoding="utf-8"))
        self.assertIn("hold_valid_and_data_under_backpressure", monitor.read_text(encoding="utf-8"))
        self.assertIn("ravel_fifo_property_skeleton", fifo.read_text(encoding="utf-8"))

    def test_makefile_exposes_protocol_evidence_target(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("protocol-evidence:", makefile)
        self.assertIn("scripts/protocol_evidence.py", makefile)


if __name__ == "__main__":
    unittest.main()
