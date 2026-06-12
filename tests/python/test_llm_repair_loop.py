import json
import subprocess
import sys
import tempfile
import threading
import unittest
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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
        self.assertIn("Diagnostics feedback JSON:", prompt)
        self.assertEqual(
            payload["diagnostics_feedback"]["schema"],
            "ravel.diagnostics_feedback_compact.v1",
        )
        self.assertEqual(payload["diagnostics_feedback"]["diagnostic_codes"], ["RVL0201"])
        self.assertEqual(payload["diagnostics_feedback"]["diagnostics_count"], 1)
        self.assertIn('"phase": "check"', prompt)
        self.assertIn('"code": "RVL0201"', prompt)
        self.assertIn("RavelHDL syntax constraints:", prompt)
        self.assertIn("when cond", prompt)
        self.assertIn("not `<=`", prompt)
        self.assertIn("do not use Verilog literals", prompt)
        self.assertNotIn("stderr", prompt.lower())
        self.assertIn("drive value = count;", payload["model_response"])

    def test_diagnostics_feedback_is_bounded_for_repair_prompts(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from llm_repair_loop import compact_diagnostics_feedback

        diagnostics_json = {
            "ok": False,
            "phase": "check",
            "diagnostics": [
                {
                    "code": f"RVL{i:04d}",
                    "severity": "Error",
                    "message": "x" * 500,
                    "hint": "h" * 500,
                    "span": {"file": "example.rvl", "line": i, "column": 1},
                }
                for i in range(7)
            ],
        }

        compact = compact_diagnostics_feedback(diagnostics_json)

        self.assertEqual(compact["schema"], "ravel.diagnostics_feedback_compact.v1")
        self.assertEqual(compact["diagnostics_count"], 7)
        self.assertEqual(len(compact["diagnostics"]), 5)
        self.assertEqual(compact["diagnostic_codes"][0], "RVL0000")
        self.assertEqual(compact["truncated"], True)
        first = compact["diagnostics"][0]
        self.assertEqual(len(first["message"]), 400)
        self.assertEqual(len(first["hint"]), 400)
        self.assertEqual(first["span"]["line"], 0)

    def test_replay_fixture_compresses_synthesis_feedback_into_prompt(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["synthesis_feedback"] = {
            "target": "examples/param_fifo_depth.rvl",
            "category": "fifo_depth_tradeoff",
            "synth_status": "failed",
            "synth_ok": False,
            "diagnostics": "warning: inferred wide mux\nerror: hierarchy check failed",
            "qor_metrics": {
                "area": None,
                "lut_count": None,
                "cell_count": 42,
                "wire_count": 17,
                "wire_bits": 128,
                "fmax_mhz": None,
                "latency_cycles": 1,
                "throughput": "1 item/cycle when ready",
                "warnings": ["timing estimate unavailable", "cell count is from Yosys"],
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair_with_synth.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(fixture_path)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        prompt = payload["prompt"]
        feedback = payload["synthesis_feedback"]

        self.assertEqual(payload["synth_ok"], False)
        self.assertEqual(payload["has_synthesis_feedback"], True)
        self.assertEqual(feedback["schema"], "ravel.synthesis_feedback_compact.v1")
        self.assertEqual(feedback["target"], "examples/param_fifo_depth.rvl")
        self.assertEqual(feedback["metrics"]["cell_count"], 42)
        self.assertIn("Synthesis/QoR feedback JSON:", prompt)
        self.assertIn('"synth_status": "failed"', prompt)
        self.assertIn("fix compiler diagnostics first", prompt)
        self.assertIn("hierarchy check failed", feedback["diagnostics_excerpt"])

    def test_replay_fixture_compresses_trace_feedback_into_prompt(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["trace_feedback"] = {
            "case_id": "sim_ready_valid_backpressure_data",
            "error_stage": "simulation",
            "source_path": "examples/ready_valid_register_slice.rvl",
            "expected_signal": [
                "assertion_failure",
                "hold_valid_and_data_under_backpressure",
            ],
            "ground_truth_source_location": {
                "file": "examples/ready_valid_register_slice.rvl",
                "line": 25,
                "column": 1,
                "intent": "drive_out.data",
            },
            "ground_truth_generated_location": {
                "file": "tests/fixtures/protocol_mutants/mutant.sv",
                "line": 30,
                "column": 7,
                "intent": "mutated data under backpressure",
            },
            "trace_artifacts": [
                "tests/golden/trace_ready_valid_register_slice.json",
                "tests/golden/sv_trace_ready_valid_register_slice.json",
            ],
            "metric": "trace-assisted simulation failure localization",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair_with_trace.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(fixture_path)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        prompt = payload["prompt"]
        feedback = payload["trace_feedback"]

        self.assertEqual(payload["trace_available"], True)
        self.assertEqual(payload["has_trace_feedback"], True)
        self.assertEqual(feedback["schema"], "ravel.trace_feedback_compact.v1")
        self.assertEqual(feedback["case_id"], "sim_ready_valid_backpressure_data")
        self.assertEqual(feedback["ground_truth_source_location"]["line"], 25)
        self.assertIn("Trace-localized feedback JSON:", prompt)
        self.assertIn('"error_stage": "simulation"', prompt)
        self.assertIn("repair the RavelHDL", prompt)

    def test_replay_fixture_compresses_verification_feedback_into_prompt(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["verification_feedback"] = {
            "stage": "simulation",
            "tool": "iverilog",
            "status": "failed",
            "ok": False,
            "signals": ["assertion_failure", "hold_valid_and_data_under_backpressure"],
            "artifacts": ["build/evidence/protocol/mutant_ready_valid.log"],
            "diagnostics": "simulation failed\nassertion hold_valid_and_data_under_backpressure fired",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair_with_verification.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(fixture_path)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        prompt = payload["prompt"]
        feedback = payload["verification_feedback"]

        self.assertEqual(payload["sim_ok"], False)
        self.assertEqual(payload["has_verification_feedback"], True)
        self.assertEqual(feedback["schema"], "ravel.verification_feedback_compact.v1")
        self.assertEqual(feedback["stage"], "simulation")
        self.assertEqual(feedback["tool"], "iverilog")
        self.assertIn("Verification feedback JSON:", prompt)
        self.assertIn('"stage": "simulation"', prompt)
        self.assertIn("assertion hold_valid", feedback["diagnostics_excerpt"])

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
                        'client = "openai"',
                        'proxy_url = "http://127.0.0.1:3067"',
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
        self.assertEqual(provider["sdk_base_url"], "https://llm.example/v1")
        self.assertEqual(provider["model"], "ravel-test-model")
        self.assertEqual(provider["client"], "openai")
        self.assertEqual(provider["api_key"], "<redacted>")
        self.assertEqual(provider["api_key_configured"], True)
        self.assertEqual(provider["proxy_mode"], "explicit")
        self.assertEqual(provider["proxy_url"], "<configured>")
        self.assertEqual(provider["proxy_configured"], True)
        self.assertEqual(provider["timeout_seconds"], 120.0)
        self.assertEqual(provider["max_retries"], 0)

    def test_call_model_sends_api_headers(self) -> None:
        requests: list[dict[str, str | dict]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(
                    {
                        "body": body,
                        "accept": self.headers.get("Accept", ""),
                        "user_agent": self.headers.get("User-Agent", ""),
                    }
                )
                response = {
                    "choices": [
                        {"message": {"content": "module HeaderOk {\n}"}}
                    ]
                }
                payload = json.dumps(response).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A003
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            sys.path.insert(0, str(ROOT / "scripts"))
            from llm_repair_loop import ProviderConfig, call_model

            result = call_model(
                "Generate a header test module.",
                ProviderConfig(
                    base_url=f"http://127.0.0.1:{server.server_port}",
                    model="mock-model",
                    api_key="test-key",
                    proxy_url="direct",
                    client="urllib",
                ),
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(result, "module HeaderOk {\n}")
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["accept"], "application/json")
        self.assertTrue(str(requests[0]["user_agent"]).startswith("ravel-hdl/"))

    def test_call_chat_completion_retries_transient_provider_failure(self) -> None:
        requests: list[dict[str, object]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                requests.append({"path": self.path})
                if len(requests) == 1:
                    payload = b"try again"
                    self.send_response(503)
                    self.send_header("Content-Type", "text/plain")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                response = {
                    "choices": [
                        {"message": {"content": "module RetryOk {\n}"}}
                    ],
                    "usage": {
                        "prompt_tokens": 11,
                        "completion_tokens": 7,
                        "total_tokens": 18,
                        "completion_tokens_details": {"reasoning_tokens": 3},
                    },
                }
                payload = json.dumps(response).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A003
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            sys.path.insert(0, str(ROOT / "scripts"))
            from llm_repair_loop import ProviderConfig, call_chat_completion

            config = ProviderConfig(
                base_url=f"http://127.0.0.1:{server.server_port}",
                model="mock-model",
                api_key="test-key",
                proxy_url="direct",
                client="urllib",
                timeout_seconds=5,
                max_retries=1,
            )
            result = call_chat_completion(
                [{"role": "user", "content": "retry once"}],
                config,
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(result, "module RetryOk {\n}")
        self.assertEqual(len(requests), 2)
        self.assertEqual(config.request_attempts, 2)
        self.assertEqual(config.retry_count, 1)
        self.assertEqual(config.prompt_tokens, 11)
        self.assertEqual(config.completion_tokens, 7)
        self.assertEqual(config.total_tokens, 18)
        self.assertEqual(config.reasoning_tokens, 3)

    def test_call_chat_completion_reports_empty_provider_content(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                response = {
                    "choices": [
                        {
                            "finish_reason": "length",
                            "message": {
                                "content": None,
                                "reasoning_content": "reasoning-only response",
                            },
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 28,
                        "completion_tokens": 128,
                        "total_tokens": 156,
                        "completion_tokens_details": {"reasoning_tokens": 127},
                    },
                }
                payload = json.dumps(response).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A003
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            sys.path.insert(0, str(ROOT / "scripts"))
            from llm_repair_loop import ProviderConfig, call_chat_completion

            config = ProviderConfig(
                base_url=f"http://127.0.0.1:{server.server_port}",
                model="mock-model",
                api_key="test-key",
                proxy_url="direct",
                client="urllib",
            )
            with self.assertRaisesRegex(
                RuntimeError,
                r"content_type=NoneType.*finish_reason=length.*reasoning_tokens=127",
            ):
                call_chat_completion(
                    [{"role": "user", "content": "Return JSON."}],
                    config,
                    max_tokens=128,
                )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(config.prompt_tokens, 28)
        self.assertEqual(config.completion_tokens, 128)
        self.assertEqual(config.total_tokens, 156)
        self.assertEqual(config.reasoning_tokens, 127)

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
        self.assertEqual(
            provider["base_url"], "https://opencode.ai/zen/go/v1/chat/completions"
        )
        self.assertEqual(
            provider["chat_completions_url"],
            "https://opencode.ai/zen/go/v1/chat/completions",
        )
        self.assertEqual(provider["sdk_base_url"], "https://opencode.ai/zen/go/v1")
        self.assertEqual(provider["client"], "auto")
        self.assertIn(provider["proxy_mode"], {"system", "none"})
        self.assertEqual(provider["proxy_url"], "system")
        self.assertEqual(provider["timeout_seconds"], 120.0)
        self.assertEqual(provider["max_retries"], 0)

    def test_provider_url_normalization_accepts_roots_and_full_endpoints(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from llm_repair_loop import chat_completions_url, sdk_base_url

        self.assertEqual(
            chat_completions_url("https://api.example.com"),
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(
            chat_completions_url("https://api.example.com/v1"),
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(
            chat_completions_url("https://opencode.ai/zen/go/v1/chat/completions"),
            "https://opencode.ai/zen/go/v1/chat/completions",
        )
        self.assertEqual(
            sdk_base_url("https://opencode.ai/zen/go/v1/chat/completions"),
            "https://opencode.ai/zen/go/v1",
        )
        self.assertEqual(
            sdk_base_url("https://api.example.com"),
            "https://api.example.com/v1",
        )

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
        self.assertEqual(payload["trace_feedback_count"], 0)
        self.assertEqual(payload["trace_feedback_coverage"], 0)
        self.assertEqual(payload["verification_feedback_count"], 0)
        self.assertEqual(payload["verification_feedback_coverage"], 0)
        self.assertEqual(payload["synthesis_feedback_count"], 0)
        self.assertEqual(payload["synthesis_feedback_coverage"], 0)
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
            self.assertEqual(row["trace_available"], False)
            self.assertEqual(row["has_trace_feedback"], False)
            self.assertEqual(row["has_verification_feedback"], False)
            self.assertEqual(row["has_synthesis_feedback"], False)
            self.assertEqual(row["repeated_diagnostics"], [])
            self.assertEqual(row["new_diagnostics_introduced"], [])

    def test_replay_batch_counts_synthesis_feedback(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["synthesis_feedback"] = {
            "target": "examples/ready_valid_pipeline.rvl",
            "category": "pipeline_latency",
            "synth_status": "passed",
            "synth_ok": True,
            "qor_metrics": {
                "cell_count": 8,
                "wire_count": 6,
                "wire_bits": 32,
                "latency_cycles": 1,
                "warnings": [],
            },
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(Path(temp_dir))],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)

        self.assertEqual(payload["mode"], "replay_batch")
        self.assertEqual(payload["synthesis_feedback_count"], 1)
        self.assertEqual(payload["synthesis_feedback_coverage"], 1.0)
        self.assertEqual(payload["stage_counts"]["synth_ok"], 1)
        self.assertEqual(payload["fixtures"][0]["has_synthesis_feedback"], True)
        self.assertEqual(payload["fixtures"][0]["synth_ok"], True)

    def test_replay_batch_counts_trace_feedback(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["trace_feedback"] = {
            "case_id": "checker_undeclared_rhs",
            "error_stage": "checker",
            "source_path": "examples/invalid/undeclared_rhs_symbol.rvl",
            "expected_signal": ["RVL0501"],
            "ground_truth_source_location": {
                "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                "line": 4,
                "column": 1,
                "intent": "drive RHS symbol",
            },
            "trace_artifacts": [],
            "metric": "checker localization accuracy",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(Path(temp_dir))],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)

        self.assertEqual(payload["mode"], "replay_batch")
        self.assertEqual(payload["trace_feedback_count"], 1)
        self.assertEqual(payload["trace_feedback_coverage"], 1.0)
        self.assertEqual(payload["fixtures"][0]["trace_available"], True)
        self.assertEqual(payload["fixtures"][0]["has_trace_feedback"], True)

    def test_replay_batch_counts_formal_verification_feedback(self) -> None:
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        fixture["verification_feedback"] = {
            "stage": "formal",
            "tool": "bounded-model-smoke",
            "status": "passed",
            "ok": True,
            "signals": ["ready_valid_hold"],
            "artifacts": ["build/evidence/formal_summary.json"],
            "diagnostics": "",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            fixture_path = Path(temp_dir) / "repair.json"
            fixture_path.write_text(json.dumps(fixture), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(Path(temp_dir))],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)

        self.assertEqual(payload["mode"], "replay_batch")
        self.assertEqual(payload["verification_feedback_count"], 1)
        self.assertEqual(payload["verification_feedback_coverage"], 1.0)
        self.assertEqual(payload["stage_counts"]["formal_ok"], 1)
        self.assertEqual(payload["fixtures"][0]["formal_ok"], True)
        self.assertEqual(payload["fixtures"][0]["has_verification_feedback"], True)


if __name__ == "__main__":
    unittest.main()
