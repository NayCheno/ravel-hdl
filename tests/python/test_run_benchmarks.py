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
                "task_id,title\ncounter,Counter\npipeline,Pipeline\n",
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
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual(
            rows,
            [
                {"task_id": "counter", "status": "todo"},
                {"task_id": "pipeline", "status": "todo"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
