import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "fifo_bounded_formal.py"


class FifoBoundedFormalTest(unittest.TestCase):
    def test_bounded_formal_summary_reports_all_fifo_properties_pass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "fifo_bounded_formal.json"
            result = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--bound",
                    "20",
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

        self.assertEqual(payload["schema"], "ravel.fifo_bounded_formal.v1")
        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["bound"], 20)

        models = {model["variant"]: model for model in payload["models"]}
        self.assertEqual(set(models), {"fifo_depth_2", "fifo_depth_4", "fifo_depth_16"})
        for model in models.values():
            self.assertTrue(model["ok"], model)
            self.assertTrue(model["reached_full"], model)
            self.assertTrue(model["reached_empty"], model)
            self.assertGreater(model["reachable_states"], model["depth"])
            self.assertGreater(model["explored_transitions"], model["depth"] * 4)

            properties = {prop["name"]: prop for prop in model["properties"]}
            self.assertEqual(
                set(properties),
                {
                    "count_within_bounds",
                    "no_overflow",
                    "no_underflow",
                    "ordering_preserved",
                    "simultaneous_push_pop_count",
                },
            )
            for prop in properties.values():
                self.assertEqual(prop["status"], "pass", prop)
                self.assertGreater(prop["checked"], 0, prop)


if __name__ == "__main__":
    unittest.main()
