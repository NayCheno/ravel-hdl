import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_repair_loop.py"
FIXTURE = ROOT / "tests" / "fixtures" / "repair_missing_drive_replay.json"


class LlmRepairLoopTest(unittest.TestCase):
    def test_replay_fixture_assembles_prompt_from_diagnostics_json(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--replay", str(FIXTURE)],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        prompt = payload["prompt"]

        self.assertEqual(payload["mode"], "replay")
        self.assertEqual(payload["task_id"], "missing_drive_replay")
        self.assertEqual(payload["iterations"], 1)
        self.assertEqual(payload["diagnostic_codes"], ["RVL0201"])
        self.assertIn("Diagnostics JSON:", prompt)
        self.assertIn('"phase": "check"', prompt)
        self.assertIn('"code": "RVL0201"', prompt)
        self.assertNotIn("stderr", prompt.lower())
        self.assertIn("drive value = count;", payload["model_response"])


if __name__ == "__main__":
    unittest.main()
