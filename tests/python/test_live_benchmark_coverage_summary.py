import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live_benchmark_coverage_summary.py"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


class LiveBenchmarkCoverageSummaryTest(unittest.TestCase):
    def test_coverage_counts_only_completed_paired_campaigns(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            benchmark = temp / "benchmark.csv"
            with benchmark.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=["task_id", "category", "target", "name"],
                    lineterminator="\n",
                )
                writer.writeheader()
                writer.writerows(
                    [
                        {"task_id": "comb_001", "category": "comb", "target": "ravel", "name": "a"},
                        {"task_id": "seq_001", "category": "seq", "target": "ravel", "name": "b"},
                        {"task_id": "sv_001", "category": "comb", "target": "systemverilog", "name": "c"},
                    ]
                )
            ravel_jsonl = temp / "ravel.jsonl"
            direct_jsonl = temp / "direct.jsonl"
            write_jsonl(
                ravel_jsonl,
                [
                    {"task_id": "comb_001", "category": "comb", "model": "model-a", "status": "check_pass"},
                    {"task_id": "seq_001", "category": "seq", "model": "model-a", "status": "check_pass"},
                ],
            )
            write_jsonl(
                direct_jsonl,
                [
                    {"task_id": "comb_001", "category": "comb", "model": "model-a", "status": "check_pass"},
                    {"task_id": "seq_001", "category": "seq", "model": "model-a", "status": "check_pass"},
                ],
            )
            paired = temp / "paired_summary.json"
            paired.write_text(
                json.dumps(
                    {
                        "schema": "ravel.paired_live_benchmark_summary.v1",
                        "matched_task_count": 2,
                        "pass_at_k": 1,
                        "acceptance": {"all_ok": True},
                        "arms": [
                            {"name": "ravel_canonical", "jsonl_path": str(ravel_jsonl)},
                            {"name": "direct_systemverilog", "jsonl_path": str(direct_jsonl)},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out_jsonl = temp / "coverage.jsonl"
            out_summary = temp / "coverage.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--benchmark",
                    str(benchmark),
                    "--paired",
                    f"complete={paired}",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
            summary = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["acceptance"]["counts_toward_coverage"])
        self.assertEqual(summary["benchmark_ravel_task_count"], 2)
        self.assertEqual(summary["covered_ravel_task_count"], 2)
        self.assertTrue(summary["acceptance"]["full_benchmark_v1_coverage"])
        self.assertEqual(
            summary["claim_status"],
            "full_benchmark_v1_live_paired_coverage_available",
        )

    def test_runner_failed_campaign_is_reported_but_not_counted(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            benchmark = temp / "benchmark.csv"
            benchmark.write_text(
                "task_id,category,target,name\ncomb_001,comb,ravel,a\n",
                encoding="utf-8",
            )
            ravel_jsonl = temp / "ravel.jsonl"
            direct_jsonl = temp / "direct.jsonl"
            write_jsonl(
                ravel_jsonl,
                [{"task_id": "comb_001", "category": "comb", "model": "model-a", "status": "runner_failed"}],
            )
            write_jsonl(
                direct_jsonl,
                [{"task_id": "comb_001", "category": "comb", "model": "model-a", "status": "check_pass"}],
            )
            paired = temp / "paired_summary.json"
            paired.write_text(
                json.dumps(
                    {
                        "schema": "ravel.paired_live_benchmark_summary.v1",
                        "matched_task_count": 1,
                        "acceptance": {"all_ok": False},
                        "arms": [
                            {"name": "ravel_canonical", "jsonl_path": str(ravel_jsonl)},
                            {"name": "direct_systemverilog", "jsonl_path": str(direct_jsonl)},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            out_summary = temp / "coverage.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--benchmark",
                    str(benchmark),
                    "--paired",
                    f"failed={paired}",
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(summary["covered_ravel_task_count"], 0)
        self.assertEqual(summary["uncovered_task_ids"], ["comb_001"])
        self.assertEqual(summary["claim_status"], "no_live_paired_benchmark_coverage")

    def test_makefile_exposes_coverage_summary_target(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("live-benchmark-coverage-summary:", makefile)
        self.assertIn("scripts/live_benchmark_coverage_summary.py", makefile)


if __name__ == "__main__":
    unittest.main()
