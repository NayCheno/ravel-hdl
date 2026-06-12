import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "ccfa_readiness_report.py"


class CcfaReadinessReportTest(unittest.TestCase):
    def run_report(self, temp: Path, *extra_args: str) -> tuple[subprocess.CompletedProcess[str], dict, list[dict]]:
        evidence = temp / "evidence"
        benchmarks = temp / "benchmarks"
        release = temp / "release_artifacts"
        out_json = temp / "ccfa_readiness_report.json"
        out_jsonl = temp / "ccfa_readiness_report.jsonl"
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--evidence-dir",
                str(evidence),
                "--benchmark-dir",
                str(benchmarks),
                "--release-dir",
                str(release),
                "--out-json",
                str(out_json),
                "--out-jsonl",
                str(out_jsonl),
                *extra_args,
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        summary = json.loads(out_json.read_text(encoding="utf-8"))
        rows = [
            json.loads(line)
            for line in out_jsonl.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        return proc, summary, rows

    def test_report_writes_p0_to_p8_and_redacts_provider_config(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            provider = temp / "provider.toml"
            provider.write_text(
                "[provider]\n"
                "base_url = \"https://opencode.ai/zen/go/v1/chat/completions\"\n"
                "model = \"deepseek-v4-flash\"\n"
                "api_key = \"secret-test-key\"\n"
                "client = \"urllib\"\n"
                "proxy_url = \"direct\"\n",
                encoding="utf-8",
            )
            review = temp / "review.md"
            review.write_text("next steps", encoding="utf-8")

            proc, summary, rows = self.run_report(
                temp,
                "--provider-config",
                str(provider),
                "--review-report",
                str(review),
            )

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(summary["schema"], "ravel.ccfa_readiness_report.v1")
        self.assertEqual(summary["phase_count"], 9)
        self.assertEqual([row["phase_id"] for row in rows], [f"P{i}" for i in range(9)])
        self.assertEqual(summary["provider_config"]["api_key"], "<redacted>")
        self.assertTrue(summary["provider_config"]["api_key_configured"])
        self.assertEqual(summary["provider_config"]["model"], "deepseek-v4-flash")
        self.assertNotIn("secret-test-key", json.dumps(summary))
        self.assertEqual(summary["acceptance"]["overall_status"], "not_ccfa_ready_highest_priority_gaps")
        self.assertTrue(summary["critical_gaps"])
        self.assertTrue(all(row["validation_commands"] for row in rows))
        self.assertTrue(
            any(command["status"] == "not_run" for command in rows[0]["validation_commands"])
        )

    def test_existing_release_and_behavior_artifacts_can_mark_phases_met(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            release = temp / "release_artifacts"
            evidence.mkdir(parents=True)
            release.mkdir(parents=True)
            (evidence / "docker_release_evidence_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.docker_release_evidence.v1",
                        "acceptance": {"all_ok": True},
                    }
                ),
                encoding="utf-8",
            )
            (release / "MANIFEST.json").write_text(
                json.dumps({"schema": "ravel.release_artifact_manifest.v1"}),
                encoding="utf-8",
            )
            (evidence / "behavior_evidence_summary.json").write_text(
                json.dumps({"schema": "ravel.behavior_evidence.summary.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "summary.json").write_text(
                json.dumps({"schema": "ravel.evidence.summary.v2", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "protocol_summary.json").write_text(
                json.dumps({"schema": "ravel.protocol_evidence.v1"}),
                encoding="utf-8",
            )

            proc, _summary, rows = self.run_report(temp)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        by_phase = {row["phase_id"]: row for row in rows}
        self.assertEqual(by_phase["P1"]["status"], "met")
        self.assertTrue(by_phase["P1"]["acceptance_met"])
        self.assertEqual(by_phase["P2"]["status"], "met")
        self.assertTrue(by_phase["P2"]["acceptance_met"])

    def test_docker_yosys_tagged_artifacts_are_preferred_over_host_skips(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            evidence.mkdir(parents=True)
            (evidence / "formal_summary.json").write_text(
                json.dumps({"schema": "ravel.formal_summary.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "formal_yosys_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.formal_yosys_smoke.v1",
                        "claim_status": "skipped_no_yosys_no_formal_claim",
                        "tools": {"yosys_available": False},
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "formal_yosys_docker_yosys_ccfa_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.formal_yosys_smoke.v1",
                        "claim_status": "bounded_yosys_sat_results_available",
                        "tools": {"yosys_available": True},
                        "property_class_count": 4,
                        "proof_passed": 5,
                        "yosys_sat_passed": 5,
                        "acceptance": {"all_ok": True},
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "formal_yosys_mutants_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.formal_yosys_mutant.summary.v1",
                        "claim_status": "skipped_no_yosys_no_mutant_claim",
                        "yosys_available": False,
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "formal_yosys_mutants_docker_yosys_ccfa_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.formal_yosys_mutant.summary.v1",
                        "claim_status": "formal_yosys_mutants_detected",
                        "yosys_available": True,
                        "detected_count": 3,
                        "acceptance": {"mutant_fail_detection_complete": True},
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "synthesis_qor_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.synthesis_qor_smoke.v1",
                        "yosys_available": False,
                        "qor_claim_status": "not_claimed_without_synthesis",
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "synthesis_qor_docker_yosys_ccfa_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.synthesis_qor_smoke.v1",
                        "yosys_available": True,
                        "synthesis_passed": 5,
                        "qor_claim_status": "synthesis_smoke_metrics_available",
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )

            proc, _summary, rows = self.run_report(temp)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        by_phase = {row["phase_id"]: row for row in rows}
        self.assertEqual(by_phase["P3"]["status"], "met")
        self.assertTrue(by_phase["P3"]["acceptance_met"])
        self.assertIn("not an unbounded proof claim", by_phase["P3"]["acceptance_summary"])
        self.assertTrue(
            any(
                artifact["path"].endswith("formal_yosys_docker_yosys_ccfa_summary.json")
                for artifact in by_phase["P3"]["artifacts"]
            )
        )
        self.assertEqual(by_phase["P8"]["status"], "met")
        self.assertTrue(by_phase["P8"]["acceptance_met"])
        self.assertIn("not an area/Fmax improvement claim", by_phase["P8"]["acceptance_summary"])

    def test_completed_live_benchmark_and_trace_summaries_mark_p4_p5_met(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            benchmarks = temp / "benchmarks"
            evidence.mkdir(parents=True)
            benchmarks.mkdir(parents=True)
            (evidence / "live_benchmark_coverage_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_benchmark_coverage.summary.v1",
                        "acceptance": {"full_benchmark_v1_coverage": True},
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "live_benchmark_multimodel_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_benchmark_multimodel.summary.v1",
                        "acceptance": {"p4_multimodel_paired_acceptance_satisfied": True},
                    }
                ),
                encoding="utf-8",
            )
            (benchmarks / "live_example_manifest.json").write_text(
                json.dumps({"schema": "ravel.live_benchmark_campaign.v1"}),
                encoding="utf-8",
            )
            (evidence / "trace_localization_summary.json").write_text(
                json.dumps({"schema": "ravel.trace_localization_summary.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "trace_repair_ablation_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_repair_ablation.summary.v1",
                        "acceptance": {"p5_acceptance_satisfied": True},
                    }
                ),
                encoding="utf-8",
            )

            proc, _summary, rows = self.run_report(temp)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        by_phase = {row["phase_id"]: row for row in rows}
        self.assertEqual(by_phase["P4"]["status"], "met")
        self.assertTrue(by_phase["P4"]["acceptance_met"])
        self.assertEqual(by_phase["P5"]["status"], "met")
        self.assertTrue(by_phase["P5"]["acceptance_met"])

    def test_llm_review_surrogate_summary_marks_p6_met(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            evidence.mkdir(parents=True)
            (evidence / "llm_review_evidence_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.llm_review_evidence.summary.v1",
                        "all_ok": True,
                        "reviewer_count": 3,
                        "completed_llm_reviewers": 3,
                        "completed_participants": 0,
                        "acceptance": {
                            "has_three_llm_reviewers": True,
                            "all_selected_reviewers_complete": True,
                            "runner_failed_count_zero": True,
                            "has_pairwise_agreement": True,
                            "llm_surrogate_review_gate_satisfied": True,
                            "human_participant_claim_disabled": True,
                        },
                    }
                ),
                encoding="utf-8",
            )

            proc, _summary, rows = self.run_report(temp)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        by_phase = {row["phase_id"]: row for row in rows}
        self.assertEqual(by_phase["P6"]["status"], "met")
        self.assertTrue(by_phase["P6"]["acceptance_met"])
        self.assertIn("human-review superiority remains unclaimed", by_phase["P6"]["acceptance_summary"])

    def test_semantic_closure_summary_marks_p7_met(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            evidence.mkdir(parents=True)
            (evidence / "semantic_closure_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.semantic_closure.summary.v1",
                        "all_ok": True,
                        "acceptance": {
                            "artifact_golden_closure_passed": True,
                            "parser_v1_current_gates_passed": True,
                            "expression_support_matrix_passed": True,
                            "formatter_emitter_typed_ast_trace_covered": True,
                            "current_slice_semantic_closure_satisfied": True,
                        },
                    }
                ),
                encoding="utf-8",
            )

            proc, _summary, rows = self.run_report(temp)

        self.assertEqual(proc.returncode, 0, proc.stderr)
        by_phase = {row["phase_id"]: row for row in rows}
        self.assertEqual(by_phase["P7"]["status"], "met")
        self.assertTrue(by_phase["P7"]["acceptance_met"])


if __name__ == "__main__":
    unittest.main()
