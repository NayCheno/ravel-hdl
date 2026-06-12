import argparse
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "run_benchmarks.py"


class RunBenchmarksTest(unittest.TestCase):
    def test_emits_todo_jsonl_for_task_ids(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = Path(temp_dir) / "tasks.csv"
            tasks.write_text(
                "task_id,category,target\ncounter,cold_start,ravel\npipeline,protocol,ravel\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--tasks", str(tasks)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(rows[0]["task_id"], "counter")
        self.assertEqual(rows[0]["status"], "todo")
        self.assertEqual(rows[1]["task_id"], "pipeline")
        self.assertEqual(rows[1]["status"], "todo")

    def test_check_mode_emits_compiler_status_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = Path(temp_dir) / "tasks.csv"
            tasks.write_text(
                "task_id,category,target,source_path\n"
                "counter,cold_start,ravel,examples/counter.rvl\n"
                "missing,cold_start,ravel,examples/invalid/missing_drive.rvl\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--tasks", str(tasks), "--mode", "check"],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_id = {row["task_id"]: row for row in rows}

        self.assertEqual(by_id["counter"]["status"], "check_pass")
        self.assertEqual(by_id["counter"]["ok"], True)
        self.assertEqual(by_id["counter"]["phase"], "check")
        self.assertEqual(by_id["counter"]["diagnostic_codes"], [])
        self.assertEqual(by_id["counter"]["source_path"], "examples/counter.rvl")

        self.assertEqual(by_id["missing"]["status"], "check_failed")
        self.assertEqual(by_id["missing"]["ok"], False)
        self.assertEqual(by_id["missing"]["phase"], "check")
        self.assertEqual(by_id["missing"]["diagnostic_codes"], ["RVL0201"])
        self.assertEqual(
            by_id["missing"]["source_path"], "examples/invalid/missing_drive.rvl"
        )

    def test_check_mode_schema_v2_emits_stage_fields(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = Path(temp_dir) / "tasks.csv"
            tasks.write_text(
                "task_id,category,target,source_path,requires_protocol,requires_qor,requires_property,requires_trace\n"
                "counter,cold_start,ravel,examples/counter.rvl,false,false,false,true\n"
                "missing,cold_start,ravel,examples/invalid/missing_drive.rvl,false,false,false,true\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--tasks",
                    str(tasks),
                    "--mode",
                    "check",
                    "--schema",
                    "v2",
                    "--seed",
                    "42",
                    "--token-budget",
                    "4096",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_id = {row["task_id"]: row for row in rows}

        counter = by_id["counter"]
        self.assertEqual(counter["schema"], "ravel.benchmark.result.v2")
        self.assertEqual(counter["parse_ok"], True)
        self.assertEqual(counter["check_ok"], True)
        self.assertEqual(counter["emit_ok"], True)
        self.assertEqual(counter["lint_ok"], None)
        self.assertEqual(counter["sim_ok"], None)
        self.assertEqual(counter["sim_status"], None)
        self.assertEqual(counter["protocol_ok"], None)
        self.assertEqual(counter["formal_ok"], None)
        self.assertEqual(counter["synth_ok"], None)
        self.assertEqual(counter["diagnostics_count"], 0)
        self.assertEqual(counter["repair_rounds"], 0)
        self.assertEqual(counter["repair_iters"], 0)
        self.assertEqual(counter["seed"], 42)
        self.assertEqual(counter["token_budget"], 4096)
        self.assertIsInstance(counter["wall_time_ms"], int)
        self.assertEqual(counter["model"], None)
        self.assertEqual(counter["trace_available"], True)
        self.assertEqual(counter["requires_trace"], True)
        self.assertEqual(counter["requires_protocol"], False)

        missing = by_id["missing"]
        self.assertEqual(missing["parse_ok"], True)
        self.assertEqual(missing["check_ok"], False)
        self.assertEqual(missing["emit_ok"], False)
        self.assertEqual(missing["diagnostics_count"], 1)

    def test_no_trace_feedback_ablation_disables_trace_artifact_field(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = Path(temp_dir) / "tasks.csv"
            tasks.write_text(
                "task_id,category,target,source_path,requires_trace\n"
                "counter,cold_start,ravel,examples/counter.rvl,true\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--tasks",
                    str(tasks),
                    "--mode",
                    "check",
                    "--schema",
                    "v2",
                    "--ablation",
                    "no_trace_feedback",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ablation"], "no_trace_feedback")
        self.assertEqual(rows[0]["check_ok"], True)
        self.assertEqual(rows[0]["trace_available"], False)
        self.assertEqual(rows[0]["requires_trace"], True)

    def test_check_mode_schema_v2_records_requested_sim_status(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tasks = Path(temp_dir) / "tasks.csv"
            tasks.write_text(
                "task_id,category,target,source_path\n"
                "counter,cold_start,ravel,examples/counter.rvl\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--tasks",
                    str(tasks),
                    "--mode",
                    "check",
                    "--schema",
                    "v2",
                    "--sim",
                    "icarus",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["task_id"], "counter")
        self.assertEqual(row["check_ok"], True)
        self.assertEqual(row["emit_ok"], True)
        self.assertEqual(row["sim_tool"], "icarus")
        self.assertEqual(row["sim_ok"], True)
        self.assertEqual(row["sim_status"], "pass")

    def test_replay_mode_reruns_prior_source_paths(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            tasks = temp / "tasks.csv"
            tasks.write_text(
                "task_id,category,target,source_path\n"
                "counter,cold_start,ravel,\n"
                "missing,cold_start,ravel,examples/invalid/missing_drive.rvl\n",
                encoding="utf-8",
            )
            replay = temp / "prior.jsonl"
            replay.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "counter",
                        "status": "check_pass",
                        "source_path": "examples/counter.rvl",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--tasks",
                    str(tasks),
                    "--mode",
                    "replay",
                    "--schema",
                    "v2",
                    "--replay-input",
                    str(replay),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        by_id = {row["task_id"]: row for row in rows}
        self.assertEqual(by_id["counter"]["status"], "replay_pass")
        self.assertEqual(by_id["counter"]["source_path"], "examples/counter.rvl")
        self.assertEqual(by_id["counter"]["replay_prior_status"], "check_pass")
        self.assertEqual(by_id["counter"]["check_ok"], True)
        self.assertEqual(by_id["missing"]["status"], "replay_missing")
        self.assertEqual(by_id["missing"]["check_ok"], None)


    def test_live_mode_uses_requested_temperature(self) -> None:
        requests: list[dict] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(
                    {
                        "body": body,
                        "accept": self.headers.get("Accept"),
                        "user_agent": self.headers.get("User-Agent"),
                    }
                )
                if len(requests) == 1:
                    payload = b"temporary provider failure"
                    self.send_response(503)
                    self.send_header("Content-Type", "text/plain")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                    return
                response = {
                    "choices": [
                        {
                            "message": {
                                "content": "module TempSv(input logic a, output logic y); assign y = a; endmodule"
                            }
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 21,
                        "completion_tokens": 9,
                        "total_tokens": 30,
                        "completion_tokens_details": {"reasoning_tokens": 4},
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
            with tempfile.TemporaryDirectory() as temp_dir:
                temp = Path(temp_dir)
                tasks = temp / "tasks.csv"
                tasks.write_text(
                    "task_id,category,target,name,description\n"
                    "sv_temp,cold_start,systemverilog,sv_temp,Pass through input to output.\n",
                    encoding="utf-8",
                )
                config = temp / "provider.toml"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-model\"\n"
                    "api_key = \"test-key\"\n"
                    "client = \"urllib\"\n"
                    "proxy_url = \"direct\"\n",
                    encoding="utf-8",
                )

                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--tasks",
                        str(tasks),
                        "--mode",
                        "live",
                        "--config",
                        str(config),
                        "--temperature",
                        "0.7",
                        "--provider-timeout-seconds",
                        "5",
                        "--provider-max-retries",
                        "1",
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "check_pass")
        self.assertEqual(rows[0]["temperature"], 0.7)
        self.assertEqual(rows[0]["model"], "mock-model")
        self.assertEqual(rows[0]["client"], "urllib")
        self.assertEqual(rows[0]["requested_client"], "urllib")
        self.assertEqual(rows[0]["provider_configured"], True)
        self.assertEqual(rows[0]["proxy_mode"], "direct")
        self.assertEqual(rows[0]["proxy_configured"], False)
        self.assertEqual(rows[0]["provider_timeout_seconds"], 5.0)
        self.assertEqual(rows[0]["provider_max_retries"], 1)
        self.assertEqual(rows[0]["provider_request_attempts"], 2)
        self.assertEqual(rows[0]["provider_retry_count"], 1)
        self.assertEqual(rows[0]["provider_prompt_tokens"], 21)
        self.assertEqual(rows[0]["provider_completion_tokens"], 9)
        self.assertEqual(rows[0]["provider_total_tokens"], 30)
        self.assertEqual(rows[0]["provider_reasoning_tokens"], 4)
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1]["body"]["temperature"], 0.7)
        self.assertEqual(requests[1]["accept"], "application/json")
        self.assertTrue(requests[1]["user_agent"].startswith("ravel-hdl/"))

    def test_live_mode_runner_failure_keeps_v2_stage_fields(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                payload = b"provider rejected request"
                self.send_response(403)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A003
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                temp = Path(temp_dir)
                tasks = temp / "tasks.csv"
                tasks.write_text(
                    "task_id,category,target,name,description\n"
                    "ravel_fail,cold_start,ravel,ravel_fail,Pass through input.\n",
                    encoding="utf-8",
                )
                config = temp / "provider.toml"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}/v1/chat/completions\"\n"
                    "model = \"mock-model\"\n"
                    "api_key = \"test-key\"\n"
                    "client = \"urllib\"\n"
                    "proxy_url = \"direct\"\n",
                    encoding="utf-8",
                )

                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--tasks",
                        str(tasks),
                        "--mode",
                        "live",
                        "--schema",
                        "v2",
                        "--config",
                        str(config),
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["status"], "runner_failed")
        self.assertEqual(row["parse_ok"], False)
        self.assertEqual(row["check_ok"], False)
        self.assertEqual(row["emit_ok"], False)
        self.assertEqual(row["sim_status"], "not_run_runner_failed")
        self.assertEqual(row["diagnostics_count"], 0)
        self.assertEqual(row["model"], "mock-model")
        self.assertEqual(row["client"], "urllib")
        self.assertEqual(row["requested_client"], "urllib")
        self.assertEqual(row["provider_configured"], True)
        self.assertEqual(row["proxy_mode"], "direct")
        self.assertEqual(row["proxy_configured"], False)
        self.assertEqual(row["provider_timeout_seconds"], 120.0)
        self.assertEqual(row["provider_max_retries"], 0)
        self.assertEqual(row["provider_request_attempts"], 1)
        self.assertEqual(row["provider_retry_count"], 0)
        self.assertIn("HTTP 403", row["error"])
        self.assertIn("provider rejected request", row["error"])

    def test_provider_overrides_apply_live_model_client_and_proxy(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        args = argparse.Namespace(
            base_url="https://provider.example/root",
            model="override-model",
            client="urllib",
            proxy_url="direct",
            provider_timeout_seconds=7.5,
            provider_max_retries=2,
        )
        provider = run_benchmarks.apply_provider_overrides(
            run_benchmarks.ProviderConfig(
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
        self.assertEqual(provider.request_timeout_seconds, 7.5)
        self.assertEqual(provider.retry_budget, 2)

    def test_no_grammar_ablation_uses_weakened_system_prompt(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        prompt = run_benchmarks._ablation_system_prompt(
            "ravel", {"name": "no_grammar_constraints"}
        )

        self.assertIsNotNone(prompt)
        assert prompt is not None
        self.assertIn("RavelHDL hardware intent", prompt)
        self.assertIn("do not use the canonical grammar checklist", prompt)
        self.assertNotIn("seq on rising", prompt)
        self.assertNotIn("Use `:=`", prompt)

    def test_canonical_ravel_prompt_has_live_failure_guardrails(self) -> None:
        prompt = (ROOT / "prompts" / "ravel_generator_system_prompt.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("input name: type", prompt)
        self.assertIn("output name: type", prompt)
        self.assertIn("Never use SystemVerilog port forms", prompt)
        self.assertIn("input [7:0] a", prompt)
        self.assertIn("endmodule", prompt)
        self.assertIn("assign", prompt)
        self.assertIn("wire tmp: type", prompt)
        self.assertIn("comb { ... }", prompt)
        self.assertIn("Never use `if`", prompt)
        self.assertIn("else if cond", prompt)
        self.assertIn("Do not put `drive` statements inside `comb`", prompt)
        self.assertIn("tmp = cond ? a : b", prompt)
        self.assertIn("use that stream declaration exactly", prompt)
        self.assertIn("Input ports are read-only", prompt)
        self.assertIn("When an interface contract is provided", prompt)
        self.assertIn("zext(expr, width)", prompt)
        self.assertIn("trunc(expr, width)", prompt)
        self.assertIn("Do not invent C/SystemVerilog casts", prompt)

    def test_live_repair_prompt_has_ravel_syntax_and_width_rules(self) -> None:
        prompt = (ROOT / "prompts" / "ravel_repair_prompt_template.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("RavelHDL syntax constraints for repair", prompt)
        self.assertIn("not SystemVerilog", prompt)
        self.assertIn("input name: type", prompt)
        self.assertIn("Never use `endmodule`", prompt)
        self.assertIn("Ravel wires are valid", prompt)
        self.assertIn("wire tmp: type", prompt)
        self.assertIn("Do not initialize wires inline", prompt)
        self.assertIn("Replace `if`, `elif`, `else when`", prompt)
        self.assertIn("Do not put `drive` statements inside `comb`", prompt)
        self.assertIn("Canonical seq repair example", prompt)
        self.assertIn("Canonical comb repair example", prompt)
        self.assertIn("Do not assign to input", prompt)
        self.assertIn("For RVL06xx width diagnostics", prompt)
        self.assertIn("zext(expr, width)", prompt)
        self.assertIn("Do not use Verilog casts", prompt)

    def test_interface_contract_formats_reference_ports_for_direct_sv(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        contract, metadata = run_benchmarks._interface_contract(
            {
                "task_id": "paired_001",
                "target": "systemverilog",
                "reference_source_path": "examples/simple_adder.rvl",
            },
            "systemverilog",
        )

        self.assertTrue(metadata["prompt_interface_contract_present"])
        self.assertEqual(metadata["prompt_interface_contract_module"], "SimpleAdder")
        self.assertEqual(
            metadata["prompt_interface_contract_source"],
            "examples/simple_adder.rvl",
        )
        self.assertIn("Module name: SimpleAdder", contract)
        self.assertIn("input logic [7:0] a", contract)
        self.assertIn("input logic [7:0] b", contract)
        self.assertIn("output logic [7:0] sum", contract)

    def test_live_mode_injects_reference_interface_contract(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        captured_prompts: list[str] = []

        def fake_call(system_prompt: str, user_prompt: str, config: object, **kwargs: object) -> str:
            captured_prompts.append(user_prompt)
            return (
                "module SimpleAdder(input logic [7:0] a, input logic [7:0] b, "
                "output logic [7:0] sum); assign sum = a + b; endmodule"
            )

        config = run_benchmarks.ProviderConfig(
            base_url="http://127.0.0.1:9",
            model="mock-model",
            api_key="test-key",
            proxy_url="direct",
            client="urllib",
        )
        task = {
            "task_id": "paired_001",
            "category": "comb_arithmetic",
            "target": "systemverilog",
            "name": "simple_adder",
            "description": "Build an 8-bit adder.",
            "reference_source_path": "examples/simple_adder.rvl",
        }

        with mock.patch.object(run_benchmarks, "_call_model", side_effect=fake_call):
            row = run_benchmarks._live_generate_and_check(
                task,
                config,
                schema="v2",
            )

        self.assertEqual(row["status"], "check_pass")
        self.assertTrue(row["prompt_interface_contract_present"])
        self.assertEqual(row["prompt_interface_contract_module"], "SimpleAdder")
        self.assertEqual(
            row["prompt_interface_contract_source"],
            "examples/simple_adder.rvl",
        )
        self.assertEqual(len(captured_prompts), 1)
        self.assertIn("Module name: SimpleAdder", captured_prompts[0])
        self.assertIn("input logic [7:0] a", captured_prompts[0])
        self.assertIn("output logic [7:0] sum", captured_prompts[0])

    def test_output_file_is_overwritten_for_repeat_runs(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            tasks = temp / "tasks.csv"
            tasks.write_text(
                "task_id,category,target\ncounter,cold_start,ravel\n",
                encoding="utf-8",
            )
            output = temp / "results.jsonl"
            output.write_text('{"status":"stale"}\n', encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--tasks",
                    str(tasks),
                    "--mode",
                    "todo",
                    "--output",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in output.read_text().splitlines()]

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "todo")

    def test_live_mode_marks_requested_lint_tool_missing(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        config = run_benchmarks.ProviderConfig(
            base_url="http://127.0.0.1:9",
            model="mock-model",
            api_key="test-key",
            proxy_url="direct",
            client="urllib",
        )
        task = {
            "task_id": "sv_lint_missing",
            "category": "cold_start",
            "target": "systemverilog",
            "name": "sv_lint_missing",
            "description": "Pass through input to output.",
        }
        source = "module SvLintMissing(input logic a, output logic y); assign y = a; endmodule"

        with (
            mock.patch.object(run_benchmarks, "_call_model", return_value=source),
            mock.patch.object(run_benchmarks, "_find_linter", return_value=False),
        ):
            row = run_benchmarks._live_generate_and_check(
                task,
                config,
                lint_sv=True,
                lint_tool="verilator",
                schema="v2",
            )

        self.assertEqual(row["status"], "check_pass")
        self.assertEqual(row["sv_lint_tool"], "verilator")
        self.assertIsNone(row["sv_lint_ok"])
        self.assertEqual(row["sv_lint_status"], "tool_missing")
        self.assertEqual(row["lint_tool"], "verilator")
        self.assertIsNone(row["lint_ok"])
        self.assertEqual(row["lint_status"], "tool_missing")

    def test_live_mode_records_requested_sim_tool_missing(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        config = run_benchmarks.ProviderConfig(
            base_url="http://127.0.0.1:9",
            model="mock-model",
            api_key="test-key",
            proxy_url="direct",
            client="urllib",
        )
        task = {
            "task_id": "sv_sim_missing",
            "category": "comb_arithmetic",
            "target": "systemverilog",
            "name": "simple_adder",
            "description": "Build an 8-bit adder.",
            "reference_source_path": "examples/simple_adder.rvl",
        }
        source = (
            "module SimpleAdder(input logic [7:0] a, input logic [7:0] b, "
            "output logic [7:0] sum); assign sum = a + b; endmodule"
        )

        with (
            mock.patch.object(run_benchmarks, "_call_model", return_value=source),
            mock.patch.object(run_benchmarks, "_find_iverilog", return_value=None),
        ):
            row = run_benchmarks._live_generate_and_check(
                task,
                config,
                sim_tool="icarus",
                schema="v2",
            )

        self.assertEqual(row["status"], "check_pass")
        self.assertEqual(row["sim_tool"], "icarus")
        self.assertIsNone(row["sim_ok"])
        self.assertEqual(row["sim_status"], "tool_missing")

    def test_live_sim_uses_reference_testbench_for_direct_sv(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        import run_benchmarks

        source_text = (
            "module SimpleAdder(input logic [7:0] a, input logic [7:0] b, "
            "output logic [7:0] sum); assign sum = a + b; endmodule"
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            source_path = Path(temp_dir) / "generated.sv"
            source_path.write_text(source_text, encoding="utf-8")
            completed = subprocess.CompletedProcess(
                args=["mock"],
                returncode=0,
                stdout="PASS: simple_adder\n",
                stderr="",
            )
            with (
                mock.patch.object(run_benchmarks, "_find_iverilog", return_value="iverilog"),
                mock.patch.object(run_benchmarks, "_vvp_for", return_value="vvp"),
                mock.patch.object(run_benchmarks.subprocess, "run", return_value=completed) as run_mock,
            ):
                sim_ok, sim_status = run_benchmarks._live_sim_icarus(
                    {
                        "task_id": "comb_001",
                        "reference_source_path": "examples/simple_adder.rvl",
                    },
                    target="systemverilog",
                    source_path=str(source_path),
                    emit_ok=True,
                )

        copied = ROOT / "build" / "sim" / "simple_adder.sv"
        self.assertEqual(sim_ok, True)
        self.assertEqual(sim_status, "pass")
        self.assertEqual(copied.read_text(encoding="utf-8"), source_text)
        compile_argv = run_mock.call_args_list[0].args[0]
        self.assertIn(str(ROOT / "tests" / "sim" / "simple_adder_tb.sv"), compile_argv)

    def test_rejects_temperature_outside_openai_range(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--temperature", "2.5"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--temperature must be between 0.0 and 2.0", proc.stderr)

    def test_provider_url_normalization_accepts_full_opencode_endpoint(self) -> None:
        sys.path.insert(0, str(ROOT / "scripts"))
        from run_benchmarks import chat_completions_url, sdk_base_url

        self.assertEqual(
            chat_completions_url("https://opencode.ai/zen/go/v1/chat/completions"),
            "https://opencode.ai/zen/go/v1/chat/completions",
        )
        self.assertEqual(
            chat_completions_url("https://api.example.com/v1"),
            "https://api.example.com/v1/chat/completions",
        )
        self.assertEqual(
            sdk_base_url("https://opencode.ai/zen/go/v1/chat/completions"),
            "https://opencode.ai/zen/go/v1",
        )

    def test_help_includes_modes(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--mode", proc.stdout)
        self.assertIn("--target", proc.stdout)
        self.assertIn("--suite", proc.stdout)
        self.assertIn("--repair-rounds", proc.stdout)
        self.assertIn("--seed", proc.stdout)
        self.assertIn("replay", proc.stdout)
        self.assertIn("--replay-input", proc.stdout)
        self.assertIn("--token-budget", proc.stdout)
        self.assertIn("--schema", proc.stdout)
        self.assertIn("--temperature", proc.stdout)
        self.assertIn("--sim", proc.stdout)
        self.assertIn("Icarus", proc.stdout)
        self.assertIn("--base-url", proc.stdout)
        self.assertIn("--model", proc.stdout)
        self.assertIn("--client", proc.stdout)
        self.assertIn("--proxy-url", proc.stdout)


if __name__ == "__main__":
    unittest.main()
