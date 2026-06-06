import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "protocol_fsm_bounded_formal.py"


class ProtocolFsmBoundedFormalTest(unittest.TestCase):
    def test_bounded_formal_summary_reports_protocol_and_fsm_properties(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "protocol_fsm_bounded_formal.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--bound",
                    "6",
                    "--json",
                    str(output),
                ],
                cwd=ROOT,
                check=False,
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            payload = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.protocol_fsm_bounded_formal.v1")
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["bound"], 6)

        models = {model["name"]: model for model in payload["models"]}
        self.assertEqual(
            set(models),
            {"fsm_3state_reachability", "ready_valid_register_slice_hold"},
        )

        ready_valid = models["ready_valid_register_slice_hold"]
        self.assertEqual(
            ready_valid["example"],
            "examples/ready_valid_register_slice.rvl",
        )
        self.assertEqual(ready_valid["kind"], "ready_valid_hold")
        self.assertTrue(ready_valid["ok"], ready_valid)
        self.assertTrue(ready_valid["coverage"]["reached_empty"])
        self.assertTrue(ready_valid["coverage"]["reached_full"])
        self.assertGreaterEqual(ready_valid["coverage"]["max_token"], 2)
        rv_props = {prop["name"]: prop for prop in ready_valid["properties"]}
        self.assertEqual(
            set(rv_props),
            {
                "accepted_output_matches_stored_data",
                "no_spurious_consume_when_empty",
                "ready_blocks_push_when_full_and_stalled",
                "ready_valid_holds_data_under_backpressure",
                "ready_valid_holds_valid_under_backpressure",
                "simultaneous_push_pop_keeps_valid",
            },
        )
        for prop in rv_props.values():
            self.assertEqual(prop["status"], "pass", prop)
            self.assertGreater(prop["checked"], 0, prop)

        fsm = models["fsm_3state_reachability"]
        self.assertEqual(fsm["example"], "examples/fsm_3state.rvl")
        self.assertEqual(fsm["kind"], "simple_fsm_reachability")
        self.assertTrue(fsm["ok"], fsm)
        self.assertEqual(
            fsm["coverage"]["reached_states"],
            ["Busy", "Done", "Idle"],
        )
        fsm_props = {prop["name"]: prop for prop in fsm["properties"]}
        self.assertEqual(
            set(fsm_props),
            {
                "all_fsm_states_reachable",
                "busy_reaches_done",
                "done_returns_idle",
                "idle_pulse_reaches_busy",
                "idle_without_pulse_stays_idle",
                "no_invalid_fsm_state",
            },
        )
        for prop in fsm_props.values():
            self.assertEqual(prop["status"], "pass", prop)
            self.assertGreater(prop["checked"], 0, prop)


if __name__ == "__main__":
    unittest.main()
