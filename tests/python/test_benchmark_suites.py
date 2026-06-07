import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "benchmarks" / "suites.json"
BENCHMARK_V1 = ROOT / "benchmarks" / "benchmark_v1.csv"
ABLATIONS = ROOT / "benchmarks" / "ablations.json"
BASELINES = ROOT / "benchmarks" / "baselines.json"
TRACE_LOCALIZATION = ROOT / "benchmarks" / "trace_localization.json"
HUMAN_REVIEW = ROOT / "benchmarks" / "human_review_study.json"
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
EXPECTED_BASELINES = {
    "direct_systemverilog",
    "ravel_surface_profile",
    "ravel_canonical_profile",
    "structured_json_ir",
    "chisel",
    "raw_mlir_circt",
    "cppl_arch_qualitative",
}
EXPECTED_BASELINE_CONTROLS = {
    "model",
    "temperature",
    "natural_language_spec",
    "prompt_budget",
    "example_budget",
    "repair_budget",
    "timeout",
}
EXPECTED_TRACE_STAGES = {"checker", "parser", "protocol", "simulation", "synthesis"}
EXPECTED_REVIEW_ARMS = {"ravelhdl", "structured_ir", "systemverilog"}
EXPECTED_REVIEW_METRICS = {
    "bug_finding_accuracy",
    "confidence_likert_1_5",
    "review_time_seconds",
    "time_to_first_bug_seconds",
}


class BenchmarkSuiteTest(unittest.TestCase):
    def test_benchmark_v1_registry_is_machine_readable(self) -> None:
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.benchmark.suites.v1")
        suites = {suite["name"]: suite for suite in registry["suites"]}
        self.assertIn("seed", suites)
        self.assertIn("benchmark_v1", suites)
        self.assertEqual(suites["benchmark_v1"]["tasks"], "benchmarks/benchmark_v1.csv")
        self.assertEqual(suites["benchmark_v1"]["task_count"], 80)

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
                10,
                category,
            )

        self.assertGreaterEqual(
            sum(1 for row in rows if row["target"] == "systemverilog"),
            16,
        )
        self.assertTrue(all(row["description"] for row in rows))
        self.assertTrue(all(row["oracle"] for row in rows))
        self.assertTrue(all(row["check_command"] for row in rows))
        self.assertTrue(all(row["generated_artifact_criteria"] for row in rows))
        self.assertTrue(all(row["evidence_command"] for row in rows))
        for row in rows:
            criteria = set(row["generated_artifact_criteria"].split(";"))
            if row["target"] == "ravel" and row["source_path"].strip():
                self.assertTrue(
                    {"check_json", "emit_sv", "trace_json", "sv_trace_json"}.issubset(criteria),
                    row["task_id"],
                )
            if row["requires_qor"] == "true":
                self.assertIn("synthesis_qor_smoke", criteria, row["task_id"])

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


    def test_runner_accepts_benchmark_v1_replay_mode(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            replay = Path(temp_dir) / "prior.jsonl"
            replay.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "comb_001",
                        "status": "check_pass",
                        "source_path": "examples/simple_adder.rvl",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/run_benchmarks.py",
                    "--suite",
                    "benchmark_v1",
                    "--mode",
                    "replay",
                    "--schema",
                    "v2",
                    "--replay-input",
                    str(replay),
                    "--limit",
                    "1",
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
        self.assertEqual(rows[0]["task_id"], "comb_001")
        self.assertEqual(rows[0]["status"], "replay_pass")
        self.assertEqual(rows[0]["source_path"], "examples/simple_adder.rvl")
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

    def test_baseline_registry_opens_strong_prompt_sources(self) -> None:
        registry = json.loads(BASELINES.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.benchmark.baselines.v1")
        self.assertEqual(set(registry["shared_controls"]), EXPECTED_BASELINE_CONTROLS)
        baselines = registry["baselines"]
        self.assertEqual({entry["name"] for entry in baselines}, EXPECTED_BASELINES)
        self.assertEqual(
            {entry["runner_flag"] for entry in baselines},
            {f"--baseline {name}" for name in EXPECTED_BASELINES},
        )

        quantitative = {entry["name"] for entry in baselines if entry["quantitative"]}
        self.assertEqual(
            quantitative,
            {"direct_systemverilog", "ravel_surface_profile", "ravel_canonical_profile"},
        )
        for entry in baselines:
            self.assertTrue(entry["label"])
            self.assertTrue(entry["target"])
            self.assertTrue(entry["expected_output"])
            self.assertTrue(entry["comparison_role"])
            self.assertTrue((ROOT / entry["prompt_path"]).is_file(), entry["prompt_path"])

    def test_runner_lists_and_records_baseline_metadata(self) -> None:
        list_proc = subprocess.run(
            [
                sys.executable,
                "scripts/run_benchmarks.py",
                "--list-baselines",
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        self.assertEqual(list_proc.returncode, 0, list_proc.stderr)
        self.assertEqual(set(list_proc.stdout.splitlines()), EXPECTED_BASELINES)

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
                "--baseline",
                "ravel_canonical_profile",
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
        self.assertEqual(rows[0]["baseline"], "ravel_canonical_profile")
        self.assertEqual(rows[0]["baseline_target"], "ravel")
        self.assertEqual(rows[0]["baseline_runner_flag"], "--baseline ravel_canonical_profile")
        self.assertEqual(
            rows[0]["baseline_prompt_path"],
            "prompts/ravel_generator_system_prompt.md",
        )
        self.assertTrue(rows[0]["baseline_quantitative"])
        self.assertIn("temperature", rows[0]["baseline_shared_controls"])

    def test_trace_localization_registry_records_ground_truth(self) -> None:
        registry = json.loads(TRACE_LOCALIZATION.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.trace_localization.v1")
        self.assertEqual(set(registry["metrics"]), {
            "confusion_matrix",
            "localization_accuracy",
            "repair_iterations_delta",
            "repair_success",
        })
        cases = registry["cases"]
        self.assertGreaterEqual(len(cases), 6)
        self.assertEqual({case["error_stage"] for case in cases}, EXPECTED_TRACE_STAGES)

        for case in cases:
            self.assertTrue(case["case_id"])
            self.assertTrue((ROOT / case["source_path"]).is_file(), case["case_id"])
            if case["injected_artifact"] is not None:
                self.assertTrue((ROOT / case["injected_artifact"]).is_file(), case["case_id"])
            self.assertTrue(case["expected_signal"])
            source = case["ground_truth_source_location"]
            self.assertTrue((ROOT / source["file"]).is_file(), case["case_id"])
            self.assertGreaterEqual(source["line"], 1)
            generated = case["ground_truth_generated_location"]
            if generated is not None:
                self.assertTrue((ROOT / generated["file"]).is_file(), case["case_id"])
                self.assertGreaterEqual(generated["line"], 1)
            for artifact in case["trace_artifacts"]:
                self.assertTrue((ROOT / artifact).is_file(), f"{case['case_id']}: {artifact}")

    def test_human_review_registry_defines_pilot_protocol(self) -> None:
        registry = json.loads(HUMAN_REVIEW.read_text(encoding="utf-8"))
        self.assertEqual(registry["schema"], "ravel.human_review_study.v1")
        self.assertEqual(registry["status"], "protocol_ready_no_participants")
        pilot = registry["pilot_target"]
        self.assertGreaterEqual(pilot["participants_min"], 8)
        self.assertGreaterEqual(pilot["participants_max"], pilot["participants_min"])
        self.assertEqual(pilot["completed_participants"], 0)
        self.assertFalse(registry["ethics"]["collect_personally_identifying_information"])
        self.assertEqual({arm["name"] for arm in registry["arms"]}, EXPECTED_REVIEW_ARMS)
        self.assertEqual(set(registry["metrics"]), EXPECTED_REVIEW_METRICS)
        self.assertGreaterEqual(len(registry["experience_controls"]), 4)

        for task in registry["tasks"]:
            self.assertTrue(task["task_id"])
            self.assertTrue(task["ground_truth_bug"])
            self.assertTrue((ROOT / task["bug_fixture"]).is_file(), task["task_id"])
            location = task["source_location"]
            self.assertTrue((ROOT / location["file"]).is_file(), task["task_id"])
            self.assertGreaterEqual(location["line"], 1)
            self.assertEqual(set(task["representations"]), EXPECTED_REVIEW_ARMS)
            for representation in task["representations"].values():
                self.assertTrue((ROOT / representation).is_file(), f"{task['task_id']}: {representation}")


if __name__ == "__main__":
    unittest.main()
