import json
import importlib.util
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live_benchmark_campaign.py"


def load_campaign_module():
    spec = importlib.util.spec_from_file_location("live_benchmark_campaign", SCRIPT)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class LiveBenchmarkCampaignTest(unittest.TestCase):
    def test_paired_ravel_view_runs_same_task_ids_across_targets(self) -> None:
        requests: list[dict] = []
        ravel_source = (ROOT / "examples" / "simple_adder.rvl").read_text(
            encoding="utf-8"
        )

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(body)
                prompt_text = json.dumps(body.get("messages", []))
                if "RavelHDL" in prompt_text:
                    content = ravel_source
                else:
                    content = (
                        "module PairedSv(input logic a, input logic b, "
                        "output logic [7:0] sum); assign sum = {7'b0, a} + {7'b0, b}; "
                        "endmodule"
                    )
                payload = json.dumps(
                    {"choices": [{"message": {"content": content}}]}
                ).encode("utf-8")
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
                out_dir = temp / "benchmarks"
                tasks = temp / "tasks.csv"
                tasks.write_text(
                    "task_id,category,target,name,description,source_path\n"
                    "paired_001,comb_arithmetic,ravel,paired_adder,"
                    "Build an 8-bit adder.,examples/simple_adder.rvl\n",
                    encoding="utf-8",
                )
                config = temp / "provider.toml"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-paired-model\"\n"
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
                        "--task-view",
                        "paired_ravel",
                        "--arms",
                        "ravel_canonical,direct_systemverilog",
                        "--out-dir",
                        str(out_dir),
                        "--label",
                        "unit_paired",
                        "--config",
                        str(config),
                        "--client",
                        "urllib",
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )

                manifest = json.loads(
                    (out_dir / "live_unit_paired_manifest.json").read_text(
                        encoding="utf-8"
                    )
                )
                paired_summary = json.loads(
                    (out_dir / "live_unit_paired_paired_summary.json").read_text(
                        encoding="utf-8"
                    )
                )
                ravel_rows = [
                    json.loads(line)
                    for line in (
                        out_dir / "live_unit_paired_ravel_canonical.jsonl"
                    ).read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                sv_rows = [
                    json.loads(line)
                    for line in (
                        out_dir / "live_unit_paired_direct_systemverilog.jsonl"
                    ).read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(requests), 2)
        ravel_prompt = json.dumps(requests[0].get("messages", []))
        sv_prompt = json.dumps(requests[1].get("messages", []))
        self.assertIn("Module name: SimpleAdder", ravel_prompt)
        self.assertIn("input a: u8", ravel_prompt)
        self.assertIn("Module name: SimpleAdder", sv_prompt)
        self.assertIn("input logic [7:0] a", sv_prompt)
        self.assertEqual(manifest["shared_controls"]["task_view"], "paired_ravel")
        self.assertEqual(manifest["shared_controls"]["task_count"], 1)
        self.assertEqual(manifest["task_view"]["mode"], "paired_ravel")
        self.assertEqual(manifest["task_view"]["task_count"], 1)
        self.assertEqual(manifest["paired_summary_path"], paired_summary["summary_path"])
        self.assertEqual(manifest["paired_summary_acceptance"]["all_ok"], True)
        self.assertEqual(paired_summary["matched_task_count"], 1)
        self.assertEqual(paired_summary["task_ids_identical"], True)
        self.assertEqual(set(manifest["task_view"]["task_paths"]), {
            "ravel_canonical",
            "direct_systemverilog",
        })
        self.assertTrue(manifest["acceptance"]["all_ok"])

        self.assertEqual(ravel_rows[0]["task_id"], "paired_001")
        self.assertEqual(sv_rows[0]["task_id"], "paired_001")
        self.assertEqual(ravel_rows[0]["target"], "ravel")
        self.assertEqual(sv_rows[0]["target"], "systemverilog")
        self.assertTrue(ravel_rows[0]["prompt_interface_contract_present"])
        self.assertTrue(sv_rows[0]["prompt_interface_contract_present"])
        self.assertEqual(
            sv_rows[0]["prompt_interface_contract_source"],
            "examples/simple_adder.rvl",
        )
        self.assertEqual(ravel_rows[0]["status"], "check_pass")
        self.assertEqual(sv_rows[0]["status"], "check_pass")

    def test_direct_sv_campaign_writes_jsonl_summary_and_manifest(self) -> None:
        requests: list[dict] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(body)
                response = {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    "module CampaignSv(input logic a, output logic y); "
                                    "assign y = a; endmodule"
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
                out_dir = temp / "benchmarks"
                tasks = temp / "tasks.csv"
                tasks.write_text(
                    "task_id,category,target,name,description\n"
                    "sv_campaign,cold_start,systemverilog,sv_campaign,"
                    "Pass input a to output y.\n",
                    encoding="utf-8",
                )
                config = temp / "provider.toml"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-campaign-model\"\n"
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
                        "--arms",
                        "direct_systemverilog",
                        "--out-dir",
                        str(out_dir),
                        "--label",
                        "unit_campaign",
                        "--config",
                        str(config),
                        "--client",
                        "urllib",
                        "--seed",
                        "7",
                        "--token-budget",
                        "128",
                        "--sim",
                        "icarus",
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )

                manifest_path = out_dir / "live_unit_campaign_manifest.json"
                jsonl_path = out_dir / "live_unit_campaign_direct_systemverilog.jsonl"
                summary_path = (
                    out_dir / "live_unit_campaign_direct_systemverilog_summary.json"
                )
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                rows = [
                    json.loads(line)
                    for line in jsonl_path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["model"], "mock-campaign-model")
        self.assertEqual(manifest["schema"], "ravel.live_benchmark_campaign.v1")
        self.assertEqual(manifest["status"], "executed")
        self.assertEqual(manifest["acceptance"]["all_ok"], True)
        self.assertEqual(manifest["acceptance"]["arm_count"], 1)
        self.assertIsNone(manifest["acceptance"]["comparison_present"])
        self.assertEqual(manifest["shared_controls"]["seed"], 7)
        self.assertEqual(manifest["shared_controls"]["token_budget"], 128)
        self.assertEqual(manifest["shared_controls"]["sim"], "icarus")
        self.assertEqual(manifest["arms"][0]["acceptance"]["all_ok"], True)
        self.assertTrue(manifest["arms"][0]["jsonl_path"].endswith(".jsonl"))
        self.assertTrue(manifest["arms"][0]["summary_path"].endswith("_summary.json"))

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["schema"], "ravel.benchmark.result.v2")
        self.assertEqual(rows[0]["status"], "check_pass")
        self.assertEqual(rows[0]["target"], "systemverilog")
        self.assertEqual(rows[0]["baseline"], "direct_systemverilog")
        self.assertEqual(rows[0]["model"], "mock-campaign-model")
        self.assertEqual(rows[0]["client"], "urllib")
        self.assertEqual(rows[0]["sim_tool"], "icarus")
        self.assertIsNone(rows[0]["sim_ok"])
        self.assertEqual(rows[0]["sim_status"], "no_testbench")

        self.assertEqual(summary["total_tasks"], 1)
        self.assertEqual(summary["live_model"]["all_ok"], True)
        self.assertEqual(summary["live_model"]["runner_failed_count"], 0)

    def test_replicated_campaign_merges_rows_and_records_seed_schedule(self) -> None:
        requests: list[dict] = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                requests.append(body)
                response = {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    "module ReplicatedSv(input logic a, output logic y); "
                                    "assign y = a; endmodule"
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
                out_dir = temp / "benchmarks"
                tasks = temp / "tasks.csv"
                tasks.write_text(
                    "task_id,category,target,name,description\n"
                    "sv_repeated,cold_start,systemverilog,sv_repeated,"
                    "Pass input a to output y.\n",
                    encoding="utf-8",
                )
                config = temp / "provider.toml"
                config.write_text(
                    "[provider]\n"
                    f"base_url = \"http://127.0.0.1:{server.server_port}\"\n"
                    "model = \"mock-repeated-model\"\n"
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
                        "--arms",
                        "direct_systemverilog",
                        "--out-dir",
                        str(out_dir),
                        "--label",
                        "unit_repeated",
                        "--config",
                        str(config),
                        "--client",
                        "urllib",
                        "--seed",
                        "7",
                        "--replicates",
                        "2",
                    ],
                    cwd=ROOT,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    check=False,
                )

                manifest_path = out_dir / "live_unit_repeated_manifest.json"
                jsonl_path = out_dir / "live_unit_repeated_direct_systemverilog.jsonl"
                summary_path = (
                    out_dir / "live_unit_repeated_direct_systemverilog_summary.json"
                )
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                rows = [
                    json.loads(line)
                    for line in jsonl_path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                ]
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
        finally:
            server.shutdown()
            thread.join(timeout=5)
            server.server_close()

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(len(requests), 2)
        self.assertEqual(manifest["shared_controls"]["replicates"], 2)
        self.assertEqual(manifest["shared_controls"]["seed_schedule"], [7, 8])
        self.assertEqual(manifest["arms"][0]["replicates"], 2)
        self.assertEqual(manifest["arms"][0]["seed_schedule"], [7, 8])
        self.assertEqual(len(manifest["arms"][0]["replicate_jsonl_paths"]), 2)
        self.assertTrue(manifest["arms"][0]["acceptance"]["replicate_jsonl_present"])
        self.assertEqual(len(manifest["arms"][0]["run_commands"]), 2)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["seed"] for row in rows], [7, 8])
        self.assertEqual([row["campaign_replicate_index"] for row in rows], [1, 2])
        self.assertEqual([row["campaign_seed"] for row in rows], [7, 8])
        self.assertEqual(summary["total_tasks"], 2)
        self.assertEqual(summary["pass_at_1_pct"], 100.0)
        self.assertEqual(summary["pass_at_5_pct"], 100.0)

    def test_rejects_unknown_arm_before_running_provider(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--arms",
                "missing_arm",
                "--out-dir",
                str(ROOT / "build" / "tmp_test_missing_arm"),
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("unknown live benchmark arm", proc.stderr)

    def test_manifest_proxy_value_preserves_system_and_redacts_urls(self) -> None:
        campaign = load_campaign_module()

        self.assertIsNone(campaign.manifest_proxy_value(None))
        self.assertEqual(campaign.manifest_proxy_value("system"), "system")
        self.assertEqual(campaign.manifest_proxy_value("direct"), "direct")
        self.assertEqual(campaign.manifest_proxy_value("none"), "none")
        self.assertEqual(
            campaign.manifest_proxy_value("http://127.0.0.1:3067"),
            "<explicit>",
        )


if __name__ == "__main__":
    unittest.main()
