import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATUS_JSON = ROOT / "examples" / "status.json"
SIM_DIR = ROOT / "tests" / "sim"


class SimCoverageTest(unittest.TestCase):
    def test_every_current_gate_has_sim_testbench(self) -> None:
        entries = json.loads(STATUS_JSON.read_text(encoding="utf-8"))["examples"]
        current_gates = [
            Path(entry["path"]).stem
            for entry in entries
            if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
        ]

        self.assertGreaterEqual(len(current_gates), 42)
        missing = [
            gate for gate in sorted(current_gates) if not (SIM_DIR / f"{gate}_tb.sv").is_file()
        ]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
