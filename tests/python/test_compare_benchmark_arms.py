import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import compare_benchmark_arms


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "compare_benchmark_arms.py"


class CompareBenchmarkArmsTest(unittest.TestCase):
    def test_summarize_arm_reports_ci_repair_and_lint_status(self) -> None:
        rows = [
            {
                "schema": "ravel.benchmark.result.v2",
                "task_id": "a",
                "status": "check_pass",
                "target": "ravel",
                "category": "comb",
                "check_ok": True,
                "emit_ok": True,
                "model": "test-model",
                "model_calls": 1,
                "repair_iters": 0,
            },
            {
                "schema": "ravel.benchmark.result.v2",
                "task_id": "b",
                "status": "check_failed",
                "target": "ravel",
                "category": "comb",
                "check_ok": False,
                "emit_ok": False,
                "diagnostic_codes": ["RVL0201"],
                "model": "test-model",
                "model_calls": 2,
                "repair_iters": 1,
            },
        ]

        summary = compare_benchmark_arms.summarize_arm(
            "ravel", ROOT / "build" / "fake.jsonl", rows
        )

        self.assertEqual(summary["row_count"], 2)
        self.assertEqual(summary["pass_at_1"]["successes"], 1)
        self.assertEqual(summary["pass_at_1"]["total"], 2)
        self.assertEqual(summary["pass_at_1"]["rate_pct"], 50.0)
        self.assertIsInstance(summary["pass_at_1"]["ci95_low_pct"], float)
        self.assertEqual(summary["stage_rates"]["check_ok"]["successes"], 1)
        self.assertEqual(summary["failure_counts"]["passed"], 1)
        self.assertEqual(summary["failure_counts"]["check_failed"], 1)
        self.assertEqual(summary["diagnostic_code_counts"]["RVL0201"], 1)
        self.assertEqual(summary["live_model"]["total_model_calls"], 3)
        self.assertEqual(summary["live_model"]["median_repair_iterations"], 0.5)
        self.assertEqual(summary["live_model"]["runner_failed_count"], 0)
        self.assertEqual(summary["live_model"]["evaluated_live_row_count"], 2)
        self.assertEqual(summary["live_model"]["all_ok"], True)
        self.assertEqual(
            summary["live_model"]["claim_boundary"],
            "live_benchmark_pilot_not_completed_multi_model_benchmark",
        )

    def test_script_compares_two_executed_arms(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            ravel = temp / "ravel.jsonl"
            direct = temp / "direct.jsonl"
            out = temp / "comparison.json"
            ravel.write_text(
                "\n".join(
                    json.dumps(row)
                    for row in [
                        {"task_id": "a", "status": "check_pass", "check_ok": True},
                        {"task_id": "b", "status": "check_failed", "check_ok": False},
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            direct.write_text(
                "\n".join(
                    json.dumps(row)
                    for row in [
                        {
                            "task_id": "a",
                            "status": "check_pass",
                            "check_ok": True,
                            "lint_ok": None,
                            "lint_status": "tool_missing",
                        },
                        {
                            "task_id": "b",
                            "status": "check_pass",
                            "check_ok": True,
                            "lint_ok": None,
                            "lint_status": "tool_missing",
                        },
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--arm",
                    f"ravel={ravel}",
                    "--arm",
                    f"direct={direct}",
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.benchmark_arm_comparison.v1")
        self.assertEqual(payload["arm_count"], 2)
        self.assertEqual(payload["arms"][1]["lint_status_counts"]["tool_missing"], 2)
        self.assertEqual(payload["pairwise"][0]["baseline"], "ravel")
        self.assertEqual(payload["pairwise"][0]["candidate"], "direct")
        self.assertEqual(payload["pairwise"][0]["delta_pass_at_1_pct"], 50.0)
        self.assertEqual(
            payload["pairwise"][0]["claim_boundary"],
            "descriptive_delta_only_not_significance_claim",
        )


if __name__ == "__main__":
    unittest.main()
