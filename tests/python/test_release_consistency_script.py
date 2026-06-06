import subprocess
import sys
import unittest
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATUS_JSON = ROOT / "examples" / "status.json"


def current_gate_count() -> int:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    return sum(
        1
        for entry in payload["examples"]
        if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
    )


class ReleaseConsistencyScriptTest(unittest.TestCase):
    def test_release_consistency_script_passes(self) -> None:
        result = subprocess.run(
            [sys.executable, "scripts/check_release_consistency.py"],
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
        self.assertIn("release consistency ok", result.stdout)
        self.assertIn(f"{current_gate_count()} current gates", result.stdout)


if __name__ == "__main__":
    unittest.main()
