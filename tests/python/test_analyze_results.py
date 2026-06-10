import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "analyze_results.py"


class AnalyzeResultsTest(unittest.TestCase):
    def test_emits_json_status_counts(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = Path(temp_dir) / "results.jsonl"
            rows = [
                {"task_id": "counter", "status": "todo"},
                {"task_id": "pipeline", "status": "failed"},
                {"task_id": "fifo", "status": "todo"},
                {"task_id": "memory"},
            ]
            results.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), str(results)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["total_tasks"], 4)
        self.assertEqual(result["status_counts"]["todo"], 2)
        self.assertIn("failed", result["status_counts"])
        self.assertIn("unknown", result["status_counts"])
        self.assertEqual(result["pass_at_1_pct"], 0.0)
        self.assertEqual(result["pass_at_5_pct"], 0.0)

    def test_emits_pass_at_and_stage_counts_for_v2_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = Path(temp_dir) / "results.jsonl"
            rows = [
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "counter",
                    "status": "check_failed",
                    "parse_ok": True,
                    "check_ok": False,
                    "emit_ok": False,
                    "protocol_ok": None,
                    "formal_ok": None,
                    "synth_ok": None,
                    "requires_trace": True,
                    "trace_available": False,
                    "diagnostic_codes": ["RVL0201"],
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "counter",
                    "status": "check_pass",
                    "parse_ok": True,
                    "check_ok": True,
                    "emit_ok": True,
                    "protocol_ok": True,
                    "formal_ok": True,
                    "synth_ok": None,
                    "lint_ok": True,
                    "lint_status": "pass",
                    "sim_ok": True,
                    "sim_status": "pass",
                    "requires_trace": True,
                    "requires_protocol": True,
                    "trace_available": True,
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "fifo",
                    "status": "check_pass",
                    "parse_ok": True,
                    "check_ok": True,
                    "emit_ok": True,
                    "protocol_ok": None,
                    "formal_ok": None,
                    "synth_ok": None,
                    "sim_ok": None,
                    "sim_status": "no_testbench",
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "pipeline",
                    "status": "check_failed",
                    "parse_ok": False,
                    "check_ok": False,
                    "emit_ok": False,
                    "protocol_ok": False,
                    "formal_ok": None,
                    "synth_ok": None,
                    "lint_ok": None,
                    "lint_status": "tool_missing",
                    "sim_ok": None,
                    "sim_status": "tool_missing",
                    "diagnostic_codes": ["RVL0010"],
                },
            ]
            results.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), str(results)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["pass_at_1_pct"], 33.3)
        self.assertEqual(result["pass_at_5_pct"], 66.7)
        self.assertEqual(result["stage_counts"]["parse_ok"], 3)
        self.assertEqual(result["stage_counts"]["check_ok"], 2)
        self.assertEqual(result["stage_counts"]["emit_ok"], 2)
        self.assertEqual(result["stage_counts"]["protocol_ok"], 1)
        self.assertEqual(result["stage_counts"]["formal_ok"], 1)
        self.assertEqual(result["stage_counts"]["synth_ok"], 0)
        self.assertEqual(result["stage_counts"]["lint_ok"], 1)
        self.assertEqual(result["lint_status_counts"]["pass"], 1)
        self.assertEqual(result["lint_status_counts"]["tool_missing"], 1)
        self.assertEqual(result["stage_counts"]["sim_ok"], 1)
        self.assertEqual(result["sim_status_counts"]["pass"], 1)
        self.assertEqual(result["sim_status_counts"]["no_testbench"], 1)
        self.assertEqual(result["sim_status_counts"]["tool_missing"], 1)
        taxonomy = result["failure_taxonomy"]
        self.assertEqual(taxonomy["primary_failure_counts"]["check_failed"], 1)
        self.assertEqual(taxonomy["primary_failure_counts"]["parse_failed"], 1)
        self.assertEqual(taxonomy["primary_failure_counts"]["passed"], 2)
        self.assertEqual(taxonomy["stage_failure_counts"]["check_failed"], 2)
        self.assertEqual(taxonomy["stage_failure_counts"]["emit_failed"], 2)
        self.assertEqual(taxonomy["stage_failure_counts"]["protocol_failed"], 1)
        self.assertEqual(taxonomy["diagnostic_code_counts"]["RVL0010"], 1)
        self.assertEqual(taxonomy["diagnostic_code_counts"]["RVL0201"], 1)
        requirements = result["requirements"]
        self.assertEqual(requirements["required_counts"]["requires_trace"], 2)
        self.assertEqual(requirements["passed_counts"]["requires_trace"], 1)
        self.assertEqual(requirements["required_counts"]["requires_protocol"], 1)
        self.assertEqual(requirements["passed_counts"]["requires_protocol"], 1)
        self.assertEqual(requirements["artifact_counts"]["trace_available_true"], 1)
        self.assertEqual(requirements["artifact_counts"]["trace_available_false"], 1)

    def test_live_model_summary_reports_mean_repair_iterations(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = Path(temp_dir) / "live.jsonl"
            rows = [
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "a",
                    "status": "check_pass",
                    "model": "test-model",
                    "model_calls": 2,
                    "repair_iters": 1,
                    "source_chars": 100,
                    "lint_ok": True,
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "b",
                    "status": "check_failed",
                    "model": "test-model",
                    "model_calls": 3,
                    "repair_iters": 3,
                    "source_chars": 200,
                    "lint_ok": False,
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "c",
                    "status": "runner_failed",
                    "model": "test-model",
                    "model_calls": 1,
                    "repair_iters": 0,
                    "source_chars": 0,
                    "lint_ok": None,
                },
            ]
            results.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), str(results)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        live = json.loads(proc.stdout)["live_model"]
        self.assertEqual(live["total_repair_iterations"], 4)
        self.assertEqual(live["mean_repair_iterations"], 1.33)
        self.assertEqual(live["total_model_calls"], 6)
        self.assertEqual(live["live_row_count"], 3)
        self.assertEqual(live["runner_failed_count"], 1)
        self.assertEqual(live["evaluated_live_row_count"], 2)
        self.assertEqual(live["all_ok"], False)
        self.assertEqual(
            live["claim_boundary"],
            "live_benchmark_pilot_not_completed_multi_model_benchmark",
        )


    def test_replay_rows_contribute_to_pass_rate_and_taxonomy(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            results = Path(temp_dir) / "replay.jsonl"
            rows = [
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "counter",
                    "status": "replay_pass",
                    "parse_ok": True,
                    "check_ok": True,
                    "emit_ok": True,
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "missing",
                    "status": "replay_failed",
                    "parse_ok": True,
                    "check_ok": False,
                    "emit_ok": False,
                    "diagnostic_codes": ["RVL0201"],
                },
            ]
            results.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [sys.executable, str(SCRIPT), str(results)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual(result["check_pass_rate_pct"], 50.0)
        self.assertEqual(result["pass_at_1_pct"], 50.0)
        taxonomy = result["failure_taxonomy"]
        self.assertEqual(taxonomy["primary_failure_counts"]["passed"], 1)
        self.assertEqual(taxonomy["primary_failure_counts"]["check_failed"], 1)
        self.assertEqual(taxonomy["diagnostic_code_counts"]["RVL0201"], 1)

if __name__ == "__main__":
    unittest.main()
