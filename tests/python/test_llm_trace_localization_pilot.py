import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_trace_localization_pilot.py"
sys.path.insert(0, str(ROOT / "scripts"))
import llm_trace_localization_pilot  # noqa: E402
from llm_repair_loop import ProviderConfig  # noqa: E402


class LlmTraceLocalizationPilotTest(unittest.TestCase):
    def test_llm_trace_localization_pilot_scores_prediction_rows(self) -> None:
        requests: list[dict[str, object]] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                requests.append(json.loads(self.rfile.read(length).decode("utf-8")))
                response = {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {
                                        "predicted_stage": "check",
                                        "predicted_locations": [
                                            {
                                                "file": (
                                                    "examples/invalid/"
                                                    "undeclared_rhs_symbol.rvl"
                                                ),
                                                "line": 4,
                                                "column": 1,
                                                "reason": "undeclared RHS drive symbol",
                                            }
                                        ],
                                    }
                                )
                            }
                        }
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
            with tempfile.TemporaryDirectory() as temp_dir:
                temp = Path(temp_dir)
                config = temp / "provider.toml"
                out_jsonl = temp / "trace_predictions.jsonl"
                summary = temp / "trace_summary.json"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-localizer\"\n"
                    "api_key = \"test-key\"\n"
                    "client = \"auto\"\n"
                    "proxy_url = \"direct\"\n",
                    encoding="utf-8",
                )
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--config",
                        str(config),
                        "--client",
                        "urllib",
                        "--model",
                        "mock-localizer-cli",
                        "--case-id",
                        "checker_undeclared_rhs",
                        "--out-jsonl",
                        str(out_jsonl),
                        "--summary",
                        str(summary),
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )
                rows = [
                    json.loads(line)
                    for line in out_jsonl.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                payload = json.loads(summary.read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["schema"], "ravel.trace_localization.result.v1")
        self.assertEqual(rows[0]["status"], "prediction_scored")
        self.assertEqual(rows[0]["predicted_stage"], "checker")
        self.assertEqual(rows[0]["client"], "urllib")
        self.assertEqual(requests[0]["response_format"], {"type": "json_object"})
        self.assertEqual(payload["status"], "results_available")
        self.assertEqual(payload["prediction_count"], 1)
        self.assertEqual(payload["top1_accuracy"], 1.0)
        self.assertEqual(payload["mean_reciprocal_rank"], 1.0)
        self.assertEqual(payload["row_status_counts"], {"prediction_scored": 1})
        self.assertEqual(
            payload["llm_trace_localization_pilot"]["response_format"],
            "json_object",
        )
        self.assertEqual(payload["llm_trace_localization_pilot"]["model"], "mock-localizer-cli")
        self.assertTrue(payload["llm_trace_localization_pilot"]["include_trace_artifacts"])
        self.assertTrue(rows[0]["trace_artifacts_in_prompt"])
        self.assertFalse(rows[0]["check_json_in_prompt"])

    def test_case_context_can_exclude_trace_artifacts_for_ablation(self) -> None:
        registry = json.loads((ROOT / "benchmarks" / "trace_localization.json").read_text())
        case = next(
            item
            for item in registry["cases"]
            if item["case_id"] == "sim_ready_valid_backpressure_data"
        )
        args_with_trace = type(
            "Args",
            (),
            {
                "artifact_char_limit": 2000,
                "trace_char_limit": 2000,
                "include_check_json": False,
                "exclude_trace_artifacts": False,
            },
        )()
        args_without_trace = type(
            "Args",
            (),
            {
                "artifact_char_limit": 2000,
                "trace_char_limit": 2000,
                "include_check_json": False,
                "exclude_trace_artifacts": True,
            },
        )()

        with_trace = llm_trace_localization_pilot.case_context(case, args_with_trace)
        without_trace = llm_trace_localization_pilot.case_context(case, args_without_trace)

        self.assertIn("tests/golden/trace_ready_valid_register_slice.json", with_trace)
        self.assertIn("tests/golden/sv_trace_ready_valid_register_slice.json", with_trace)
        self.assertNotIn("tests/golden/trace_ready_valid_register_slice.json", without_trace)
        self.assertNotIn("tests/golden/sv_trace_ready_valid_register_slice.json", without_trace)
        self.assertIn("examples/ready_valid_register_slice.rvl", without_trace)
        self.assertIn(
            "tests/fixtures/protocol_mutants/ready_valid_data_change_under_backpressure.sv",
            without_trace,
        )

    def test_pilot_summary_marks_runner_failures_not_all_ok(self) -> None:
        registry = json.loads((ROOT / "benchmarks" / "trace_localization.json").read_text())
        args = type(
            "Args",
            (),
            {
                "condition": "llm_json_mode",
                "limit_rows": 1,
                "artifact_char_limit": 4000,
                "trace_char_limit": 2000,
                "include_check_json": True,
                "exclude_trace_artifacts": True,
                "temperature": 0.0,
                "max_tokens": 1024,
            },
        )()
        provider = ProviderConfig(
            base_url="http://127.0.0.1:1",
            model="mock-localizer",
            api_key="test-key",
            proxy_url="direct",
            client="urllib",
        )
        rows = [
            {
                "schema": "ravel.trace_localization.result.v1",
                "case_id": "checker_undeclared_rhs",
                "status": "runner_failed",
                "predicted_stage": "unknown",
                "predicted_locations": [],
            }
        ]

        payload = llm_trace_localization_pilot.build_summary(args, provider, registry, rows)

        self.assertFalse(payload["all_ok"])
        self.assertEqual(payload["prediction_attempt_count"], 1)
        self.assertEqual(payload["prediction_count"], 0)
        self.assertEqual(payload["runner_failed_count"], 1)
        self.assertEqual(payload["row_status_counts"], {"runner_failed": 1})
        self.assertFalse(payload["llm_trace_localization_pilot"]["include_trace_artifacts"])


if __name__ == "__main__":
    unittest.main()
