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
        self.assertIn("--repair-rounds", proc.stdout)


if __name__ == "__main__":
    unittest.main()
