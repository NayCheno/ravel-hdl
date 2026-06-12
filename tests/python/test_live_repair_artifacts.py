import argparse
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live_repair_artifacts.py"
FIXTURE = ROOT / "tests" / "fixtures" / "repair_missing_drive_replay.json"


class LiveRepairArtifactsTest(unittest.TestCase):
    def test_writes_skipped_jsonl_and_summary_without_provider(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "live_repair.jsonl"
            summary = temp / "live_repair_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--fixture",
                    str(FIXTURE),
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
                env={
                    **os.environ,
                    "RAVEL_LLM_BASE_URL": "",
                    "RAVEL_LLM_MODEL": "",
                    "RAVEL_LLM_API_KEY": "",
                },
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in jsonl.read_text().splitlines()]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["schema"], "ravel.live_repair.result.v1")
        self.assertEqual(rows[0]["mode"], "live_repair")
        self.assertEqual(rows[0]["task_id"], "missing_drive_replay")
        self.assertEqual(rows[0]["status"], "skipped_no_provider_config")
        self.assertEqual(rows[0]["provider_configured"], False)
        self.assertEqual(rows[0]["provider_request_attempts"], 0)
        self.assertEqual(rows[0]["provider_total_tokens"], 0)
        self.assertEqual(rows[0]["client"], None)
        self.assertEqual(rows[0]["proxy_mode"], "none")
        self.assertEqual(rows[0]["proxy_configured"], False)
        self.assertEqual(rows[0]["ok"], None)
        self.assertEqual(rows[0]["max_iters"], 3)
        self.assertEqual(payload["schema"], "ravel.live_repair.summary.v1")
        self.assertEqual(payload["total_tasks"], 1)
        self.assertEqual(payload["repair_attempts"], 0)
        self.assertEqual(payload["repair_passes"], 0)
        self.assertEqual(payload["repair_failures"], 0)
        self.assertEqual(payload["repair_pass_rate"], None)
        self.assertEqual(payload["clients"], [])
        self.assertEqual(payload["requested_clients"], [])
        self.assertEqual(payload["proxy_configured"], False)
        self.assertEqual(payload["proxy_modes"], ["none"])
        self.assertEqual(payload["live_claim_status"], "skipped_no_provider_config")
        self.assertEqual(
            payload["status_counts"],
            {"skipped_no_provider_config": 1},
        )
        self.assertEqual(payload["all_ok"], True)

    def test_summary_distinguishes_provider_failures_from_skips(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from live_repair_artifacts import summarize

        payload = summarize(
            [
                {
                    "status": "runner_failed",
                    "provider_configured": True,
                    "client": "openai",
                    "requested_client": "auto",
                    "proxy_configured": True,
                    "proxy_mode": "explicit",
                    "ok": False,
                    "repair_iters": 0,
                }
            ],
            ROOT / "build" / "evidence" / "live_repair.jsonl",
        )

        self.assertEqual(payload["provider_configured"], True)
        self.assertEqual(payload["clients"], ["openai"])
        self.assertEqual(payload["requested_clients"], ["auto"])
        self.assertEqual(payload["proxy_configured"], True)
        self.assertEqual(payload["proxy_modes"], ["explicit"])
        self.assertEqual(payload["repair_attempts"], 0)
        self.assertEqual(payload["repair_passes"], 0)
        self.assertEqual(payload["repair_failures"], 0)
        self.assertEqual(payload["repair_pass_rate"], None)
        self.assertEqual(payload["live_claim_status"], "provider_or_runner_failed")
        self.assertEqual(payload["all_ok"], False)

    def test_summary_reports_repair_pass_rate_separately_from_runner_health(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from live_repair_artifacts import summarize

        payload = summarize(
            [
                {
                    "status": "repair_pass",
                    "provider_configured": True,
                    "client": "openai",
                    "requested_client": "auto",
                    "proxy_configured": True,
                    "proxy_mode": "system",
                    "ok": True,
                    "repair_iters": 1,
                    "provider_request_attempts": 1,
                    "provider_retry_count": 0,
                    "provider_prompt_tokens": 100,
                    "provider_completion_tokens": 20,
                    "provider_total_tokens": 120,
                    "provider_reasoning_tokens": 5,
                },
                {
                    "status": "repair_failed",
                    "provider_configured": True,
                    "client": "openai",
                    "requested_client": "auto",
                    "proxy_configured": True,
                    "proxy_mode": "system",
                    "ok": False,
                    "repair_iters": 3,
                    "provider_request_attempts": 3,
                    "provider_retry_count": 1,
                    "provider_prompt_tokens": 250,
                    "provider_completion_tokens": 60,
                    "provider_total_tokens": 310,
                    "provider_reasoning_tokens": 12,
                },
            ],
            ROOT / "build" / "evidence" / "live_repair.jsonl",
        )

        self.assertEqual(payload["repair_attempts"], 2)
        self.assertEqual(payload["repair_passes"], 1)
        self.assertEqual(payload["repair_failures"], 1)
        self.assertEqual(payload["repair_pass_rate"], 0.5)
        self.assertEqual(payload["provider_request_attempts_total"], 4)
        self.assertEqual(payload["provider_retry_count_total"], 1)
        self.assertEqual(payload["provider_total_tokens_total"], 430)
        self.assertEqual(payload["mean_repair_iters"], 2.0)
        self.assertEqual(payload["live_claim_status"], "live_results_available")
        self.assertEqual(payload["all_ok"], True)

    def test_provider_overrides_apply_model_client_and_proxy(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from live_repair_artifacts import apply_provider_overrides
        from llm_repair_loop import ProviderConfig

        args = argparse.Namespace(
            base_url="https://provider.example/root",
            model="override-model",
            client="urllib",
            proxy_url="direct",
        )
        provider = apply_provider_overrides(
            ProviderConfig(
                base_url="https://provider.example/v1",
                model="original-model",
                api_key="secret",
                proxy_url="system",
                client="auto",
            ),
            args,
        )

        self.assertEqual(provider.base_url, "https://provider.example/root")
        self.assertEqual(provider.model, "override-model")
        self.assertEqual(provider.client_mode, "urllib")
        self.assertEqual(provider.proxy_mode, "direct")


if __name__ == "__main__":
    unittest.main()
