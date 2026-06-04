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

if __name__ == "__main__":
    unittest.main()
