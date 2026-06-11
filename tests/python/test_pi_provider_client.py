import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "pi_provider_client.py"
BRIDGE = ROOT / "tools" / "pi_bridge" / "src" / "provider_bridge.js"


class PiProviderClientTest(unittest.TestCase):
    def test_node_bridge_accepts_jsonl_request(self) -> None:
        request = {
            "schema": "ravel.pi.request.v1",
            "session_id": "unit-bridge",
            "provider": "mock-pi",
            "model": "mock-model",
            "messages": [{"role": "user", "content": "hello"}],
            "tools": ["ravel_check"],
            "temperature": 0.0,
            "max_tool_rounds": 1,
            "timeout_seconds": 10,
        }
        proc = subprocess.run(
            ["node", str(BRIDGE)],
            cwd=ROOT,
            input=json.dumps(request) + "\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = json.loads(proc.stdout)
        self.assertEqual(row["schema"], "ravel.pi.response.v1")
        self.assertEqual(row["status"], "ok")
        self.assertEqual(row["session_id"], "unit-bridge")
        self.assertEqual(row["tool_calls"][0]["name"], "ravel_check")
        self.assertEqual(row["usage"]["accounting"], "mock_pseudo_tokens")
        self.assertIn("Phase A mock sidecar", row["claim_boundary"])

    def test_cli_writes_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "pi_smoke.jsonl"
            summary = temp / "pi_smoke_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary),
                    "--prompt",
                    "repair a counter",
                    "--tool",
                    "trace_json",
                    "--proxy-url",
                    "direct",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [
                json.loads(line)
                for line in jsonl.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["schema"], "ravel.pi.response.v1")
        self.assertEqual(rows[0]["status"], "ok")
        self.assertEqual(rows[0]["wrapper"]["client"], "pi")
        self.assertEqual(rows[0]["wrapper"]["proxy_mode"], "direct")
        self.assertEqual(payload["schema"], "ravel.pi_provider_client.summary.v1")
        self.assertEqual(payload["status_counts"], {"ok": 1})
        self.assertTrue(payload["acceptance"]["mock_contract_satisfied"])
        self.assertFalse(payload["acceptance"]["live_llm_results_present"])
        self.assertEqual(payload["claim_status"], "pi_phase_a_mock_contract_available")

    def test_cli_records_missing_bridge_as_runner_failed(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "pi_smoke.jsonl"
            summary = temp / "pi_smoke_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--bridge",
                    str(temp / "missing_bridge.js"),
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            row = json.loads(jsonl.read_text(encoding="utf-8"))
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(row["schema"], "ravel.pi.response.v1")
        self.assertEqual(row["status"], "runner_failed")
        self.assertEqual(payload["status_counts"], {"runner_failed": 1})
        self.assertFalse(payload["acceptance"]["mock_contract_satisfied"])
        self.assertEqual(payload["claim_status"], "pi_phase_a_mock_contract_failed")

    def test_proxy_env_direct_removes_proxy_vars(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import pi_provider_client
        finally:
            sys.path.pop(0)
        env = pi_provider_client.proxy_env(
            "direct",
            {
                "HTTP_PROXY": "http://proxy",
                "HTTPS_PROXY": "http://proxy",
                "NO_PROXY": "localhost",
            },
        )
        self.assertNotIn("HTTP_PROXY", env)
        self.assertNotIn("HTTPS_PROXY", env)
        self.assertEqual(env["NO_PROXY"], "localhost")


if __name__ == "__main__":
    unittest.main()
