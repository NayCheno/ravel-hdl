import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "llm_review_pilot.py"
sys.path.insert(0, str(ROOT / "scripts"))
import llm_review_pilot  # noqa: E402
from llm_repair_loop import ProviderConfig  # noqa: E402


class LlmReviewPilotTest(unittest.TestCase):
    def test_llm_review_pilot_writes_scored_rows_and_summary(self) -> None:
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
                                        "bug_found": True,
                                        "bug_summary": (
                                            "data changes while valid is held under "
                                            "backpressure"
                                        ),
                                        "suspected_location": "drive_out.data",
                                        "confidence_likert_1_5": 4,
                                        "evidence": (
                                            "The ready/valid slice must hold data "
                                            "stable while valid remains asserted."
                                        ),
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
                out_jsonl = temp / "llm_review.jsonl"
                summary = temp / "llm_review_summary.json"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-reviewer\"\n"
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
                        "mock-reviewer-cli",
                        "--task-id",
                        "review_ready_valid_backpressure",
                        "--arm",
                        "ravelhdl",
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
        self.assertEqual(rows[0]["schema"], "ravel.human_review.result.v1")
        self.assertEqual(rows[0]["reviewer_type"], "llm")
        self.assertEqual(rows[0]["status"], "review_scored")
        self.assertEqual(rows[0]["bug_found"], True)
        self.assertEqual(rows[0]["client"], "urllib")
        self.assertEqual(requests[0]["response_format"], {"type": "json_object"})
        prompt = requests[0]["messages"][1]["content"]
        self.assertIn("under 160 characters", prompt)
        self.assertIn("Do not include reasoning outside the JSON object.", prompt)
        self.assertEqual(payload["status"], "llm_review_results_available")
        self.assertEqual(payload["completed_participants"], 0)
        self.assertEqual(payload["completed_llm_reviewers"], 1)
        self.assertEqual(payload["reviewer_type_counts"], {"llm": 1})
        self.assertEqual(
            payload["acceptance"]["claim_status"],
            "llm_review_pilot_not_human_participant_evidence",
        )
        self.assertEqual(payload["llm_review_pilot"]["model"], "mock-reviewer-cli")
        self.assertEqual(payload["llm_review_pilot"]["requested_client"], "urllib")
        self.assertEqual(payload["llm_review_pilot"]["response_format"], "json_object")

    def test_pilot_summary_marks_runner_failures_not_all_ok(self) -> None:
        registry = json.loads((ROOT / "benchmarks" / "human_review_study.json").read_text())
        args = type(
            "Args",
            (),
            {
                "replicates": 1,
                "limit_rows": 1,
                "artifact_char_limit": 12000,
                "temperature": 0.0,
                "max_tokens": 512,
            },
        )()
        provider = ProviderConfig(
            base_url="http://127.0.0.1:1",
            model="mock-reviewer",
            api_key="test-key",
            proxy_url="direct",
            client="urllib",
        )
        rows = [
            {
                "schema": "ravel.human_review.result.v1",
                "reviewer_type": "llm",
                "participant_id": "llm:mock:rep0",
                "task_id": "review_ready_valid_backpressure",
                "arm": "ravelhdl",
                "status": "runner_failed",
                "review_time_seconds": 1.0,
                "bug_found": False,
                "confidence_likert_1_5": 1,
                "time_to_first_bug_seconds": None,
            }
        ]

        payload = llm_review_pilot.build_summary(args, provider, registry, rows)

        self.assertFalse(payload["all_ok"])
        self.assertEqual(payload["review_attempt_count"], 1)
        self.assertEqual(payload["scored_review_count"], 0)
        self.assertEqual(payload["runner_failed_count"], 1)
        self.assertEqual(payload["row_status_counts"], {"runner_failed": 1})


if __name__ == "__main__":
    unittest.main()
