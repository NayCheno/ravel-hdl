import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


class BehaviorEvidenceSummaryTest(unittest.TestCase):
    def test_summary_aggregates_category_behavior_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            out = temp / "behavior_evidence_summary.json"
            evidence.mkdir(parents=True)

            (evidence / "sim_smoke.jsonl").write_text(
                "\n".join(json.dumps({"gate": f"g{i}", "run_ok": True}) for i in range(42))
                + "\n",
                encoding="utf-8",
            )
            write_json(
                evidence / "sim_summary.json",
                {
                    "schema": "ravel.sim_smoke.summary.v1",
                    "total_gates": 42,
                    "total_testbenches": 42,
                    "ok": 42,
                    "failed": 0,
                    "skipped_gates": 0,
                    "all_ok": True,
                },
            )
            write_json(
                evidence / "summary.json",
                {
                    "schema": "ravel.evidence.summary.v2",
                    "lint": {"all_ok": True, "iverilog_ok": 42, "verilator_ok": 42},
                    "sim": {"all_ok": True},
                    "all_ok": True,
                },
            )
            categories = [
                ("ready_valid", "ravel_ready_valid_hold_monitor"),
                ("fifo", "ravel_fifo_property_skeleton"),
                ("pipeline_latency", "ravel_pipeline_latency_monitor"),
                ("arbiter_fairness", "ravel_arbiter_fairness_monitor"),
                ("memory_latency", "ravel_memory_latency_monitor"),
            ]
            monitor_cases = [
                {
                    "name": f"{category}_pass",
                    "category": category,
                    "gate_family": category,
                    "expected_monitor": monitor,
                }
                for category, monitor in categories
            ]
            monitor_case_results = [
                {"name": row["name"], "status": "passed", "passed": True}
                for row in monitor_cases
            ]
            mutant_fixtures = [
                {
                    "name": f"{category}_mutant",
                    "category": category,
                    "gate_family": category,
                    "expected_monitor": monitor,
                }
                for category, monitor in categories
            ]
            mutant_results = [
                {"name": row["name"], "status": "detected", "detected": True}
                for row in mutant_fixtures
            ]
            write_json(
                evidence / "protocol_summary.json",
                {
                    "schema": "ravel.protocol_evidence.v1",
                    "monitor_cases": monitor_cases,
                    "monitor_case_results": monitor_case_results,
                    "mutant_fixtures": mutant_fixtures,
                    "mutant_results": mutant_results,
                    "metrics": {
                        "mutant_fixture_count": 6,
                        "mutant_executed_count": 6,
                        "mutant_detected_count": 6,
                        "mutant_detection_rate": 1.0,
                        "monitor_case_count": 5,
                        "monitor_case_executed_count": 5,
                        "monitor_case_passed_count": 5,
                        "monitor_case_pass_rate": 1.0,
                    },
                    "all_ok": True,
                },
            )
            write_json(
                evidence / "fifo_depth_summary.json",
                {
                    "schema": "ravel.fifo_depth_evidence.v1",
                    "variant_depths": [2, 4, 16],
                    "variants": [{}, {}, {}],
                    "all_ok": True,
                },
            )
            write_json(
                evidence / "formal_summary.json",
                {
                    "schema": "ravel.formal_smoke.summary.v1",
                    "gate_count": 3,
                    "property_count": 33,
                    "scope": "bounded smoke",
                    "all_ok": True,
                },
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/behavior_evidence_summary.py",
                    "--evidence-dir",
                    str(evidence),
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(
                proc.returncode,
                0,
                f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}",
            )
            payload = json.loads(out.read_text(encoding="utf-8"))

        self.assertEqual(payload["schema"], "ravel.behavior_evidence.summary.v1")
        self.assertEqual(
            payload["claim_status"], "limited_current_gate_behavior_evidence_available"
        )
        self.assertTrue(payload["all_ok"])
        self.assertTrue(payload["acceptance"]["sim_42_of_42"])
        self.assertTrue(payload["acceptance"]["protocol_mutants_detected"])
        self.assertTrue(payload["acceptance"]["category_positive_and_negative_cases"])
        self.assertEqual(len(payload["category_rows"]), 5)
        for row in payload["category_rows"]:
            self.assertEqual(row["status"], "passed")
            self.assertEqual(row["positive_case_count"], 1)
            self.assertEqual(row["mutant_count"], 1)

    def test_makefile_exposes_behavior_evidence_target(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("behavior-evidence-summary:", makefile)
        self.assertIn("scripts/behavior_evidence_summary.py", makefile)


if __name__ == "__main__":
    unittest.main()
