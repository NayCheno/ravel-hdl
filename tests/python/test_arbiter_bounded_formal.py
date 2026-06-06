import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "arbiter_bounded_formal.py"


class ArbiterBoundedFormalTest(unittest.TestCase):
    def test_bounded_formal_summary_reports_all_properties_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "arbiter_bounded_formal.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--bound",
                    "8",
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

        self.assertEqual(payload["schema"], "ravel.arbiter_bounded_formal.v1")
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["bound"], 8)

        models = {model["example"]: model for model in payload["models"]}
        self.assertEqual(
            set(models),
            {
                "examples/fsm_arbiter.rvl",
                "examples/fsm_round_robin_arbiter_2.rvl",
            },
        )
        for model in models.values():
            self.assertTrue(model["ok"], model)
            self.assertGreaterEqual(model["reachable_states"], 3)
            self.assertGreaterEqual(model["explored_transitions"], 12)
            for prop in model["properties"]:
                self.assertEqual(prop["status"], "pass", prop)

        priority_props = {
            prop["name"] for prop in models["examples/fsm_arbiter.rvl"]["properties"]
        }
        self.assertIn("priority_req0_over_req1", priority_props)
        self.assertIn("bounded_req1_handoff_after_req0_release", priority_props)

        rr_props = {
            prop["name"]
            for prop in models["examples/fsm_round_robin_arbiter_2.rvl"]["properties"]
        }
        self.assertIn("round_robin_two_contest_rotation", rr_props)
        self.assertIn("round_robin_last_updates_on_release", rr_props)


if __name__ == "__main__":
    unittest.main()
