import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATUS_JSON = ROOT / "examples" / "status.json"


def current_gate_count() -> int:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    return sum(
        1
        for entry in payload["examples"]
        if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
    )


class ProtocolEvidenceTest(unittest.TestCase):
    def test_protocol_evidence_script_generates_summary_and_skeletons(self) -> None:
        out_dir = ROOT / "build" / "test_protocol_evidence"
        summary = out_dir / "protocol_summary.json"
        result = subprocess.run(
            [
                sys.executable,
                "scripts/protocol_evidence.py",
                "--out-dir",
                str(out_dir),
                "--summary",
                str(summary),
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )

        self.assertEqual(
            result.returncode,
            0,
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        payload = json.loads(summary.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema"], "ravel.protocol_evidence.v1")
        self.assertEqual(payload["current_gate_count"], current_gate_count())
        self.assertGreaterEqual(payload["ready_valid_gate_count"], 7)
        ready_valid_paths = {entry["path"] for entry in payload["ready_valid_gates"]}
        self.assertIn("examples/ready_valid_pass.rvl", ready_valid_paths)
        self.assertIn("examples/sync_fifo.rvl", ready_valid_paths)

        monitor = out_dir / "ready_valid_hold_monitor.sv"
        bindings = out_dir / "ready_valid_monitor_bindings.sv"
        fifo = out_dir / "fifo_property_skeleton.sv"
        pipeline = out_dir / "pipeline_latency_monitor.sv"
        arbiter = out_dir / "arbiter_fairness_monitor.sv"
        memory = out_dir / "memory_latency_monitor.sv"
        self.assertIn("ravel_ready_valid_hold_monitor", monitor.read_text(encoding="utf-8"))
        self.assertIn("hold_valid_and_data_under_backpressure", monitor.read_text(encoding="utf-8"))
        self.assertIn("ravel_pipeline_latency_monitor", pipeline.read_text(encoding="utf-8"))
        self.assertIn("pipeline_latency: data mismatch", pipeline.read_text(encoding="utf-8"))
        self.assertIn("ravel_arbiter_fairness_monitor", arbiter.read_text(encoding="utf-8"))
        self.assertIn("contested grant did not rotate", arbiter.read_text(encoding="utf-8"))
        self.assertIn("ravel_memory_latency_monitor", memory.read_text(encoding="utf-8"))
        self.assertIn("memory_latency: read data mismatch", memory.read_text(encoding="utf-8"))
        bindings_text = bindings.read_text(encoding="utf-8")
        self.assertIn("bind SyncFifo ravel_ready_valid_hold_monitor", bindings_text)
        self.assertIn(".DATA_WIDTH(32)", bindings_text)
        self.assertIn(".valid(in_valid)", bindings_text)
        self.assertIn(".ready(in_ready)", bindings_text)
        self.assertIn(
            "examples/ready_valid_pass.rvl::ReadyValidPass.in: "
            "missing_clock_or_reset",
            bindings_text,
        )
        self.assertIn("ravel_fifo_property_skeleton", fifo.read_text(encoding="utf-8"))
        monitor_skeleton_names = {entry["name"] for entry in payload["monitor_skeletons"]}
        self.assertIn("ravel_ready_valid_hold_monitor", monitor_skeleton_names)
        self.assertIn("ravel_fifo_property_skeleton", monitor_skeleton_names)
        self.assertIn("ravel_pipeline_latency_monitor", monitor_skeleton_names)
        self.assertIn("ravel_arbiter_fairness_monitor", monitor_skeleton_names)
        self.assertIn("ravel_memory_latency_monitor", monitor_skeleton_names)

        monitor_bindings = payload["monitor_bindings"]
        self.assertGreaterEqual(len(monitor_bindings), payload["ready_valid_gate_count"])
        binding_paths = {entry["path"] for entry in monitor_bindings}
        self.assertIn("examples/ready_valid_pass.rvl", binding_paths)
        self.assertIn("examples/sync_fifo.rvl", binding_paths)
        bind_skeletons = [
            entry for entry in monitor_bindings if entry["status"] == "bind_skeleton"
        ]
        self.assertGreaterEqual(len(bind_skeletons), 10)
        self.assertTrue(all("artifact" in entry for entry in bind_skeletons))
        self.assertTrue(all("clock" in entry and "reset" in entry for entry in bind_skeletons))
        self.assertTrue(all(entry["data_width"] == "32" for entry in bind_skeletons))
        missing_clock = [
            entry
            for entry in monitor_bindings
            if entry["status"] == "missing_clock_or_reset"
        ]
        self.assertTrue(missing_clock)

        mutants = payload["mutant_fixtures"]
        self.assertEqual(len(mutants), 6)
        mutant_names = {entry["name"] for entry in mutants}
        self.assertEqual(
            mutant_names,
            {
                "arbiter_fairness_repeat_grant",
                "fifo_pop_when_empty",
                "memory_latency_data_mismatch",
                "pipeline_latency_data_mismatch",
                "ready_valid_data_change_under_backpressure",
                "ready_valid_drop_valid_under_backpressure",
            },
        )
        self.assertEqual(
            {entry["expected_result"] for entry in mutants},
            {"assertion_failure"},
        )
        self.assertEqual(
            {entry["status"] for entry in mutants},
            {"expected_fail_seed"},
        )
        for entry in mutants:
            self.assertTrue((ROOT / entry["manifest"]).exists(), entry["manifest"])
            self.assertTrue((ROOT / entry["source"]).exists(), entry["source"])

        mutant_results = payload["mutant_results"]
        self.assertEqual(len(mutant_results), 6)
        self.assertEqual(
            {entry["name"] for entry in mutant_results},
            mutant_names,
        )
        statuses = {entry["status"] for entry in mutant_results}
        self.assertTrue(
            statuses <= {"detected", "skipped_no_simulator"},
            mutant_results,
        )
        if statuses == {"detected"}:
            self.assertTrue(all(entry["detected"] for entry in mutant_results))
            self.assertTrue(all(entry["compile_ok"] for entry in mutant_results))
            for entry in mutant_results:
                stdout = "\n".join(entry["stdout"])
                self.assertIn("ASSERTION_FAILURE:", stdout)
                self.assertNotIn("UNDETECTED:", stdout)
        else:
            self.assertEqual(statuses, {"skipped_no_simulator"})

        monitor_cases = payload["monitor_cases"]
        self.assertEqual(len(monitor_cases), 5)
        self.assertEqual(
            {entry["name"] for entry in monitor_cases},
            {
                "arbiter_fairness_pass",
                "fifo_property_pass",
                "memory_latency_pass",
                "pipeline_latency_pass",
                "ready_valid_hold_pass",
            },
        )
        self.assertEqual({entry["expected_result"] for entry in monitor_cases}, {"pass"})
        monitor_case_results = payload["monitor_case_results"]
        self.assertEqual(len(monitor_case_results), 5)
        case_statuses = {entry["status"] for entry in monitor_case_results}
        self.assertTrue(case_statuses <= {"passed", "skipped_no_simulator"})
        if case_statuses == {"passed"}:
            self.assertTrue(all(entry["passed"] for entry in monitor_case_results))
            for entry in monitor_case_results:
                stdout = "\n".join(entry["stdout"])
                self.assertIn("PASS_CASE:", stdout)
                self.assertNotIn("ASSERTION_FAILURE:", stdout)
        else:
            self.assertEqual(case_statuses, {"skipped_no_simulator"})

        metrics = payload["metrics"]
        self.assertEqual(metrics["mutant_fixture_count"], 6)
        self.assertEqual(metrics["mutant_result_count"], 6)
        self.assertEqual(metrics["monitor_case_count"], 5)
        self.assertEqual(metrics["monitor_case_result_count"], 5)
        if statuses == {"detected"}:
            self.assertEqual(metrics["mutant_executed_count"], 6)
            self.assertEqual(metrics["mutant_detected_count"], 6)
            self.assertEqual(metrics["mutant_skipped_count"], 0)
            self.assertEqual(metrics["mutant_detection_rate"], 1.0)
        else:
            self.assertEqual(metrics["mutant_executed_count"], 0)
            self.assertEqual(metrics["mutant_detected_count"], 0)
            self.assertEqual(metrics["mutant_skipped_count"], 6)
            self.assertIsNone(metrics["mutant_detection_rate"])
        if case_statuses == {"passed"}:
            self.assertEqual(metrics["monitor_case_executed_count"], 5)
            self.assertEqual(metrics["monitor_case_passed_count"], 5)
            self.assertEqual(metrics["monitor_case_skipped_count"], 0)
            self.assertEqual(metrics["monitor_case_pass_rate"], 1.0)
        else:
            self.assertEqual(metrics["monitor_case_executed_count"], 0)
            self.assertEqual(metrics["monitor_case_passed_count"], 0)
            self.assertEqual(metrics["monitor_case_skipped_count"], 5)
            self.assertIsNone(metrics["monitor_case_pass_rate"])

        checker_fixtures = payload["checker_fixtures"]
        self.assertEqual(len(checker_fixtures), 9)
        self.assertEqual(
            {entry["expected_code"] for entry in checker_fixtures},
            {
                "RVL0701",
                "RVL0702",
                "RVL0703",
                "RVL0704",
                "RVL0705",
                "RVL0706",
                "RVL0707",
                "RVL0708",
            },
        )
        self.assertIn(
            "examples/invalid/ready_valid_ready_cycle.rvl",
            {entry["source"] for entry in checker_fixtures},
        )
        for entry in checker_fixtures:
            self.assertEqual(entry["status"], "checker_error_golden")
            self.assertEqual(entry["expected_result"], "check_error")
            self.assertEqual(entry["observed_code"], entry["expected_code"])
            self.assertTrue((ROOT / entry["source"]).exists(), entry["source"])
            self.assertTrue((ROOT / entry["golden"]).exists(), entry["golden"])

    def test_protocol_mutant_fixture_manifests_are_stable(self) -> None:
        fixture_dir = ROOT / "tests" / "fixtures" / "protocol_mutants"
        manifests = sorted(fixture_dir.glob("*.json"))
        self.assertEqual(len(manifests), 6)

        for manifest in manifests:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], "ravel.protocol_mutant_fixture.v1")
            self.assertEqual(payload["expected_result"], "assertion_failure")
            self.assertEqual(payload["status"], "expected_fail_seed")
            self.assertTrue((ROOT / payload["source"]).exists())

    def test_protocol_monitor_case_manifests_are_stable(self) -> None:
        fixture_dir = ROOT / "tests" / "fixtures" / "protocol_monitor_cases"
        manifests = sorted(fixture_dir.glob("*.json"))
        self.assertEqual(len(manifests), 5)

        for manifest in manifests:
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual(payload["schema"], "ravel.protocol_monitor_case.v1")
            self.assertEqual(payload["expected_result"], "pass")
            self.assertEqual(payload["status"], "expected_pass_seed")
            self.assertTrue((ROOT / payload["source"]).exists())

    def test_each_monitor_family_has_passing_case_and_failing_mutant(self) -> None:
        expected_monitors = {
            "ravel_ready_valid_hold_monitor",
            "ravel_fifo_property_skeleton",
            "ravel_pipeline_latency_monitor",
            "ravel_arbiter_fairness_monitor",
            "ravel_memory_latency_monitor",
        }
        monitor_cases = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "tests" / "fixtures" / "protocol_monitor_cases").glob("*.json"))
        ]
        mutants = [
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted((ROOT / "tests" / "fixtures" / "protocol_mutants").glob("*.json"))
        ]

        passing_monitors = {
            case["expected_monitor"]
            for case in monitor_cases
            if case["expected_result"] == "pass"
        }
        failing_monitors = {
            mutant["expected_monitor"]
            for mutant in mutants
            if mutant["expected_result"] == "assertion_failure"
        }

        self.assertEqual(passing_monitors, expected_monitors)
        self.assertEqual(failing_monitors, expected_monitors)

    def test_makefile_exposes_protocol_evidence_target(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("protocol-evidence:", makefile)
        self.assertIn("scripts/protocol_evidence.py", makefile)


if __name__ == "__main__":
    unittest.main()
