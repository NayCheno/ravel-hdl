import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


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
                "task_id,category,target,source_path\n"
                "counter,cold_start,ravel,examples/counter.rvl\n"
                "missing,cold_start,ravel,examples/invalid/missing_drive.rvl\n",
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

        missing = by_id["missing"]
        self.assertEqual(missing["parse_ok"], True)
        self.assertEqual(missing["check_ok"], False)
        self.assertEqual(missing["emit_ok"], False)
        self.assertEqual(missing["diagnostics_count"], 1)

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
        self.assertEqual(row["sim_ok"], None)
        self.assertEqual(row["sim_status"], "no_testbench")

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
        self.assertIn("--sim", proc.stdout)
        self.assertIn("Icarus", proc.stdout)


if __name__ == "__main__":
    unittest.main()
