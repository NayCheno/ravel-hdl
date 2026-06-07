import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import benchmark_experiment_plan

ROOT = Path(__file__).resolve().parents[2]


class BenchmarkExperimentPlanTest(unittest.TestCase):
    def test_summary_builds_quantitative_baseline_ablation_matrix(self) -> None:
        baselines = benchmark_experiment_plan.load_json(
            ROOT / "benchmarks" / "baselines.json", "ravel.benchmark.baselines.v1"
        )
        ablations = benchmark_experiment_plan.load_json(
            ROOT / "benchmarks" / "ablations.json", "ravel.benchmark.ablations.v1"
        )

        summary = benchmark_experiment_plan.summarize(baselines, ablations, [0, 1], [0.0, 0.5])

        self.assertEqual(summary["schema"], "ravel.benchmark_experiment_plan.v1")
        self.assertEqual(summary["status"], "plan_only_not_executed")
        self.assertEqual(summary["baseline_count"], 3)
        self.assertEqual(summary["ablation_count"], 8)
        self.assertEqual(summary["matrix_row_count"], 3 * 2 * 2 + 3 * 8 * 2 * 2)
        self.assertIn("direct_systemverilog", summary["quantitative_baselines"])
        self.assertIn("no_trace_feedback", summary["live_ablations"])

    def test_script_writes_default_plan(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            out = Path(temp_dir) / "benchmark_experiment_plan.json"
            proc = subprocess.run(
                [sys.executable, "scripts/benchmark_experiment_plan.py", "--out", str(out)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["seeds"], [0, 1, 2])
        self.assertEqual(payload["temperatures"], [0.0, 0.2, 0.8])
        self.assertGreater(payload["matrix_row_count"], 0)


if __name__ == "__main__":
    unittest.main()
