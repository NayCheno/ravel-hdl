import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_repair_loop.py"
FIXTURE = ROOT / "tests" / "fixtures" / "repair_missing_drive_replay.json"
EXAMPLE_CONFIG = ROOT / "config" / "llm_provider.example.toml"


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

    def test_provider_config_prints_redacted_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config = Path(temp_dir) / "llm_provider.toml"
            config.write_text(
                "\n".join(
                    [
                        "[provider]",
                        'base_url = "https://llm.example/v1"',
                        'model = "ravel-test-model"',
                        'api_key = "secret-token"',
                    ]
                ),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--config",
                    str(config),
                    "--print-config",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        provider = payload["provider"]

        self.assertEqual(payload["mode"], "config")
        self.assertEqual(provider["base_url"], "https://llm.example/v1")
        self.assertEqual(provider["model"], "ravel-test-model")
        self.assertEqual(provider["api_key"], "<redacted>")
        self.assertEqual(provider["api_key_configured"], True)

    def test_example_provider_config_prints_without_secret(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--config",
                str(EXAMPLE_CONFIG),
                "--print-config",
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        provider = payload["provider"]

        self.assertEqual(payload["mode"], "config")
        self.assertEqual(provider["base_url"], "https://api.example.com/v1")
        self.assertEqual(provider["model"], "replace-with-model-name")
        self.assertEqual(provider["api_key"], "")
        self.assertEqual(provider["api_key_configured"], False)


if __name__ == "__main__":
    unittest.main()
