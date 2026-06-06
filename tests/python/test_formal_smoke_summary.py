import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class FormalSmokeSummaryTest(unittest.TestCase):
    def test_formal_smoke_summary_aggregates_bounded_results(self) -> None:
        out_dir = ROOT / "build" / "test_formal_smoke_summary"
        fifo = out_dir / "fifo.json"
        arbiter = out_dir / "arbiter.json"
        protocol_fsm = out_dir / "protocol_fsm.json"
        summary = out_dir / "formal_summary.json"

        subprocess.run(
            [sys.executable, "scripts/fifo_bounded_formal.py", "--json", str(fifo)],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        subprocess.run(
            [
                sys.executable,
                "scripts/arbiter_bounded_formal.py",
                "--json",
                str(arbiter),
            ],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        subprocess.run(
            [
                sys.executable,
                "scripts/protocol_fsm_bounded_formal.py",
                "--json",
                str(protocol_fsm),
            ],
            cwd=ROOT,
            check=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        result = subprocess.run(
            [
                sys.executable,
                "scripts/formal_smoke_summary.py",
                "--fifo",
                str(fifo),
                "--arbiter",
                str(arbiter),
                "--protocol-fsm",
                str(protocol_fsm),
                "--summary",
                str(summary),
            ],
            cwd=ROOT,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )

        payload = json.loads(summary.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "ravel.formal_smoke.summary.v1")
        self.assertEqual(payload["flow"], "python_bounded_state_space")
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["gate_count"], 3)
        self.assertGreaterEqual(payload["property_count"], 20)
        gates = {entry["name"]: entry for entry in payload["gates"]}
        self.assertEqual(
            set(gates),
            {
                "arbiter_bounded_formal",
                "fifo_bounded_formal",
                "protocol_fsm_bounded_formal",
            },
        )
        self.assertTrue(gates["fifo_bounded_formal"]["all_ok"])
        self.assertTrue(gates["arbiter_bounded_formal"]["all_ok"])
        self.assertTrue(gates["protocol_fsm_bounded_formal"]["all_ok"])
        self.assertEqual(
            gates["fifo_bounded_formal"]["schema"],
            "ravel.fifo_bounded_formal.v1",
        )
        self.assertEqual(
            gates["arbiter_bounded_formal"]["schema"],
            "ravel.arbiter_bounded_formal.v1",
        )
        self.assertEqual(
            gates["protocol_fsm_bounded_formal"]["schema"],
            "ravel.protocol_fsm_bounded_formal.v1",
        )

    def test_makefile_exposes_unified_formal_targets(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("formal-smoke:", makefile)
        self.assertIn("docker-formal-smoke:", makefile)
        self.assertIn("scripts/formal_smoke_summary.py", makefile)
        self.assertIn("protocol-fsm-formal-smoke:", makefile)
        self.assertIn("scripts/protocol_fsm_bounded_formal.py", makefile)
        release_line = next(
            line for line in makefile.splitlines() if line.startswith("release-check:")
        )
        self.assertIn("formal-smoke", release_line)


if __name__ == "__main__":
    unittest.main()
