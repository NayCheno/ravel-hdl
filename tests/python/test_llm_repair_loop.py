import json
import subprocess
import sys
import tempfile
import unittest
import os

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_repair_loop.py"
FIXTURE = ROOT / "tests" / "fixtures" / "repair_missing_drive_replay.json"
REPAIR_FIXTURE_DIR = ROOT / "tests" / "fixtures" / "repair"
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
        self.assertEqual(payload["schema"], "ravel.repair_replay.v2")
        self.assertEqual(payload["task_id"], "missing_drive_replay")
        self.assertEqual(payload["iterations"], 1)
        self.assertEqual(payload["repair_iters"], 1)
        self.assertEqual(payload["parse_ok"], True)
        self.assertEqual(payload["check_ok"], False)
        self.assertEqual(payload["emit_ok"], None)
        self.assertEqual(payload["protocol_ok"], None)
        self.assertEqual(payload["formal_ok"], None)
        self.assertEqual(payload["synth_ok"], None)
        self.assertEqual(payload["token_budget"], 0)
        self.assertEqual(payload["diagnostics_count"], 1)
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

    def test_status_line_when_no_mode_selected(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            env={**os.environ, "RAVEL_LLM_BASE_URL": "", "RAVEL_LLM_MODEL": "", "RAVEL_LLM_API_KEY": ""},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ravel-llm-repair: unconfigured", proc.stdout)

    def test_extract_code_from_plain_response(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from llm_repair_loop import extract_code_from_response

        result = extract_code_from_response("module Foo { }")
        self.assertEqual(result, "module Foo { }")

    def test_extract_code_from_fenced_response(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from llm_repair_loop import extract_code_from_response

        response = "Here is the code:\n\n```\nmodule Foo {\n  input clk: clock;\n}\n```\n\nDone."
        result = extract_code_from_response(response)
        self.assertIn("module Foo {", result)
        self.assertNotIn("```", result)
        self.assertNotIn("Here is the code", result)

    def test_extract_code_from_ravel_fenced_response(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from llm_repair_loop import extract_code_from_response

        response = "```ravel\nmodule Bar {\n  reg x: u8 reset 0;\n}\n```"
        result = extract_code_from_response(response)
        self.assertEqual(result, "module Bar {\n  reg x: u8 reset 0;\n}")

    def test_help_includes_repair_and_live_modes(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--repair", proc.stdout)
        self.assertIn("--replay", proc.stdout)
        self.assertIn("--config", proc.stdout)

    def test_replay_directory_summarizes_protocol_and_fifo_fixtures(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--replay", str(REPAIR_FIXTURE_DIR)],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)

        self.assertEqual(payload["schema"], "ravel.repair_eval.v2")
        self.assertEqual(payload["mode"], "replay_batch")
        self.assertEqual(payload["total_fixtures"], 2)
        self.assertEqual(payload["fixture_format"], "jsonl")
        self.assertEqual(payload["first_pass_success"], 0)
        self.assertEqual(payload["stage_counts"]["parse_ok"], 2)
        self.assertEqual(payload["stage_counts"]["check_ok"], 0)
        self.assertEqual(payload["stage_counts"]["emit_ok"], 0)
        self.assertEqual(payload["diagnostic_code_counts"]["RVL0703"], 1)
        self.assertEqual(payload["diagnostic_code_counts"]["RVL0806"], 1)
        self.assertEqual(payload["repair_hint_count"], 2)
        self.assertEqual(payload["repair_hint_coverage"], 1.0)
        self.assertEqual(payload["repeated_diagnostics"], [])
        self.assertEqual(payload["new_diagnostics_introduced"], [])

        task_ids = {row["task_id"] for row in payload["fixtures"]}
        self.assertEqual(
            task_ids,
            {
                "repair-pipeline-missing-ready-drive",
                "repair-fifo-read-target-not-reg",
            },
        )
        for row in payload["fixtures"]:
            self.assertEqual(row["repair_iters"], 1)
            self.assertEqual(row["parse_ok"], True)
            self.assertEqual(row["check_ok"], False)
            self.assertEqual(row["emit_ok"], None)
            self.assertEqual(row["lint_ok"], None)
            self.assertEqual(row["sim_ok"], None)
            self.assertEqual(row["diagnostics_count"], 1)
            self.assertEqual(row["token_budget"], 0)
            self.assertEqual(row["wall_time_ms"], 0)
            self.assertEqual(row["seed"], 0)
            self.assertEqual(row["has_repair_hint"], True)
            self.assertEqual(row["repeated_diagnostics"], [])
            self.assertEqual(row["new_diagnostics_introduced"], [])


if __name__ == "__main__":
    unittest.main()
