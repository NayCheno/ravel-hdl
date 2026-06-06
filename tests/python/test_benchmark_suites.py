import csv
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "benchmarks" / "suites.json"
BENCHMARK_V1 = ROOT / "benchmarks" / "benchmark_v1.csv"
ABLATIONS = ROOT / "benchmarks" / "ablations.json"
EXPECTED_ABLATIONS = {
    "no_canonical_profile",
    "no_grammar_constraints",
    "no_typed_width_checker",
    "no_protocol_primitive",
    "no_property_monitor",
    "no_trace_feedback",
    "no_formatter",
    "no_qor_feedback",
}


class BenchmarkSuiteTest(unittest.TestCase):
    def test_benchmark_v1_registry_is_machine_readable(self) -> None:
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.benchmark.suites.v1")
        suites = {suite["name"]: suite for suite in registry["suites"]}
        self.assertIn("seed", suites)
        self.assertIn("benchmark_v1", suites)
        self.assertEqual(suites["benchmark_v1"]["tasks"], "benchmarks/benchmark_v1.csv")
        self.assertEqual(suites["benchmark_v1"]["task_count"], 64)

    def test_benchmark_v1_tasks_cover_required_families(self) -> None:
        with BENCHMARK_V1.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))

        self.assertGreaterEqual(len(rows), 60)
        self.assertEqual(len({row["task_id"] for row in rows}), len(rows))
        self.assertEqual({row["difficulty"] for row in rows}, {"easy", "hard", "medium"})

        categories = {row["category"] for row in rows}
        self.assertEqual(
            categories,
            {
                "arbiter_fairness",
                "comb_arithmetic",
                "fifo_buffer",
                "memory_accumulator",
                "pipeline_latency",
                "qor_constrained",
                "ready_valid_protocol",
                "sequential_control",
            },
        )
        for category in categories:
            self.assertGreaterEqual(
                sum(1 for row in rows if row["category"] == category),
                8,
                category,
            )

        self.assertGreaterEqual(
            sum(1 for row in rows if row["target"] == "systemverilog"),
            16,
        )
        self.assertTrue(all(row["description"] for row in rows))
        self.assertTrue(all(row["oracle"] for row in rows))
        self.assertTrue(all(row["check_command"] for row in rows))

        for row in rows:
            source = row["source_path"].strip()
            if source:
                self.assertTrue((ROOT / source).is_file(), source)

    def test_runner_accepts_named_suite(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                "scripts/run_benchmarks.py",
                "--suite",
                "benchmark_v1",
                "--mode",
                "todo",
                "--limit",
                "2",
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rows = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["schema"], "ravel.benchmark.result.v1")
        self.assertEqual(rows[0]["task_id"], "comb_001")
        self.assertEqual(rows[0]["status"], "todo")

    def test_ablation_registry_covers_roadmap_conditions(self) -> None:
        registry = json.loads(ABLATIONS.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.benchmark.ablations.v1")
        ablations = registry["ablations"]
        self.assertEqual({entry["name"] for entry in ablations}, EXPECTED_ABLATIONS)
        self.assertEqual(
            {entry["runner_flag"] for entry in ablations},
            {f"--ablation {name}" for name in EXPECTED_ABLATIONS},
        )

        for entry in ablations:
            self.assertTrue(entry["label"])
            self.assertTrue(entry["disabled_capability"])
            self.assertTrue(entry["expected_effect"])
            self.assertEqual(set(entry["applies_to"]), {"check", "live", "todo"})
            self.assertIsInstance(entry["failure_trace_fields"], list)
            self.assertGreaterEqual(len(entry["failure_trace_fields"]), 4)

    def test_runner_lists_and_records_ablation_metadata(self) -> None:
        list_proc = subprocess.run(
            [
                sys.executable,
                "scripts/run_benchmarks.py",
                "--list-ablations",
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(list_proc.returncode, 0, list_proc.stderr)
        self.assertEqual(set(list_proc.stdout.splitlines()), EXPECTED_ABLATIONS)

        todo_proc = subprocess.run(
            [
                sys.executable,
                "scripts/run_benchmarks.py",
                "--suite",
                "benchmark_v1",
                "--mode",
                "todo",
                "--schema",
                "v2",
                "--ablation",
                "no_trace_feedback",
                "--limit",
                "1",
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(todo_proc.returncode, 0, todo_proc.stderr)
        rows = [json.loads(line) for line in todo_proc.stdout.splitlines() if line.strip()]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["schema"], "ravel.benchmark.result.v2")
        self.assertEqual(rows[0]["ablation"], "no_trace_feedback")
        self.assertEqual(rows[0]["ablation_runner_flag"], "--ablation no_trace_feedback")
        self.assertEqual(
            rows[0]["ablation_disabled_capability"],
            "trace-localized feedback in experiment reporting",
        )
        self.assertIn("trace_available", rows[0]["ablation_failure_trace_fields"])


if __name__ == "__main__":
    unittest.main()
