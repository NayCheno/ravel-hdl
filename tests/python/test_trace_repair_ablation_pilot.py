import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import trace_repair_ablation_pilot
from scripts import trace_repair_ablation_summary


ROOT = Path(__file__).resolve().parents[2]


class TraceRepairAblationPilotTest(unittest.TestCase):
    def test_cli_writes_skipped_paired_rows_without_provider(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "pilot.jsonl"
            summary = temp / "pilot_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_repair_ablation_pilot.py",
                    "--case-id",
                    "checker_undeclared_rhs",
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary),
                    "--max-iters",
                    "2",
                    "--token-budget",
                    "512",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                env={
                    **os.environ,
                    "RAVEL_LLM_BASE_URL": "",
                    "RAVEL_LLM_MODEL": "",
                    "RAVEL_LLM_API_KEY": "",
                },
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in jsonl.read_text().splitlines()]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 2)
        self.assertEqual(
            {row["condition"] for row in rows},
            {
                "trace_feedback_live_repair",
                "no_trace_feedback_live_repair",
            },
        )
        self.assertEqual({row["status"] for row in rows}, {"skipped_no_provider_config"})
        self.assertEqual({row["token_budget"] for row in rows}, {1024})
        self.assertEqual(payload["schema"], "ravel.trace_repair_ablation_pilot.summary.v1")
        self.assertEqual(payload["claim_status"], "skipped_no_provider_config")
        self.assertFalse(payload["acceptance"]["paired_trace_no_trace_repair_available"])
        self.assertFalse(payload["acceptance"]["provider_usage_reported"])
        self.assertEqual(payload["repair_attempts"], 0)
        self.assertTrue(payload["all_ok"])

    def test_cli_can_emit_feedback_condition_rows_without_provider(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            jsonl = temp / "pilot.jsonl"
            summary = temp / "pilot_summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_repair_ablation_pilot.py",
                    "--case-id",
                    "checker_undeclared_rhs",
                    "--condition",
                    "verification_feedback_live_repair",
                    "--condition",
                    "synthesis_feedback_live_repair",
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                env={
                    **os.environ,
                    "RAVEL_LLM_BASE_URL": "",
                    "RAVEL_LLM_MODEL": "",
                    "RAVEL_LLM_API_KEY": "",
                },
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in jsonl.read_text().splitlines()]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(
            {row["condition"] for row in rows},
            {
                "verification_feedback_live_repair",
                "synthesis_feedback_live_repair",
            },
        )
        self.assertEqual({row["status"] for row in rows}, {"skipped_no_provider_config"})
        by_condition = {row["condition"]: row for row in rows}
        self.assertTrue(
            by_condition["verification_feedback_live_repair"][
                "verification_feedback_available"
            ]
        )
        self.assertTrue(
            by_condition["synthesis_feedback_live_repair"][
                "synthesis_feedback_available"
            ]
        )
        self.assertEqual(payload["claim_status"], "skipped_no_provider_config")
        self.assertEqual(payload["repair_attempts"], 0)

    def test_cli_rows_record_custom_registry_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            registry = temp / "custom_trace_registry.json"
            jsonl = temp / "pilot.jsonl"
            summary = temp / "pilot_summary.json"
            registry.write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_localization.v1",
                        "cases": [
                            {
                                "case_id": "custom_registry_case",
                                "error_stage": "checker",
                                "source_path": "examples/invalid/undeclared_rhs_symbol.rvl",
                                "expected_signal": ["RVL0501"],
                                "ground_truth_source_location": {
                                    "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                                    "line": 4,
                                    "column": 1,
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_repair_ablation_pilot.py",
                    "--registry",
                    str(registry),
                    "--case-id",
                    "custom_registry_case",
                    "--out-jsonl",
                    str(jsonl),
                    "--summary",
                    str(summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
                env={
                    **os.environ,
                    "RAVEL_LLM_BASE_URL": "",
                    "RAVEL_LLM_MODEL": "",
                    "RAVEL_LLM_API_KEY": "",
                },
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in jsonl.read_text().splitlines()]

        self.assertEqual({row["fixture"] for row in rows}, {registry.as_posix()})

    def test_summary_reports_paired_trace_and_no_trace_repair(self) -> None:
        rows = [
            {
                "condition": "trace_feedback_live_repair",
                "status": "repair_pass",
                "ok": True,
                "task_id": "trace-repair-a",
                "trace_feedback_available": True,
                "repair_iters": 1,
                "token_budget": 1024,
                "provider_request_attempts": 1,
                "provider_retry_count": 0,
                "provider_prompt_tokens": 100,
                "provider_completion_tokens": 20,
                "provider_total_tokens": 120,
                "provider_reasoning_tokens": 5,
            },
            {
                "condition": "no_trace_feedback_live_repair",
                "status": "repair_failed",
                "ok": False,
                "task_id": "trace-repair-a",
                "trace_feedback_available": False,
                "repair_iters": 2,
                "token_budget": 1024,
                "provider_request_attempts": 2,
                "provider_retry_count": 1,
                "provider_prompt_tokens": 150,
                "provider_completion_tokens": 30,
                "provider_total_tokens": 180,
                "provider_reasoning_tokens": 7,
                "diagnostic_codes": ["RVL0501"],
            },
        ]

        payload = trace_repair_ablation_pilot.summarize(
            rows,
            ROOT / "build" / "evidence" / "trace_repair_ablation_pilot.jsonl",
            registry=ROOT / "benchmarks" / "trace_localization.json",
        )

        self.assertEqual(
            payload["claim_status"],
            "paired_trace_no_trace_repair_results_available",
        )
        self.assertTrue(payload["acceptance"]["paired_trace_no_trace_repair_available"])
        self.assertEqual(payload["matched_task_count"], 1)
        conditions = {item["condition"]: item for item in payload["condition_summaries"]}
        self.assertEqual(conditions["trace_feedback_live_repair"]["repair_pass_rate"], 1.0)
        self.assertEqual(conditions["no_trace_feedback_live_repair"]["repair_pass_rate"], 0.0)
        self.assertEqual(
            conditions["trace_feedback_live_repair"]["provider_total_tokens_total"],
            120,
        )
        self.assertEqual(
            conditions["no_trace_feedback_live_repair"]["provider_retry_count_total"],
            1,
        )
        self.assertTrue(payload["acceptance"]["provider_usage_reported"])

    def test_summary_reports_post_validation_counts(self) -> None:
        rows = [
            {
                "condition": "verification_feedback_live_repair",
                "status": "repair_pass",
                "ok": True,
                "task_id": "trace-repair-a",
                "repair_iters": 1,
                "post_validation_stage": "verification",
                "post_validation_ok": True,
            },
            {
                "condition": "verification_feedback_live_repair",
                "status": "repair_pass",
                "ok": True,
                "task_id": "trace-repair-b",
                "repair_iters": 1,
                "post_validation_stage": "verification",
                "post_validation_ok": False,
            },
        ]

        payload = trace_repair_ablation_pilot.summarize_condition(
            "verification_feedback_live_repair",
            rows,
        )

        self.assertEqual(payload["post_validation_count"], 2)
        self.assertEqual(payload["post_validation_passes"], 1)
        self.assertEqual(payload["post_validation_pass_rate"], 0.5)
        self.assertEqual(payload["post_validation_stages"], ["verification"])

    def test_post_validation_writes_artifact_for_verification_tool_success(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            source = temp / "repaired.rvl"
            source.write_text("module repaired() { }\n", encoding="utf-8")

            def fake_run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
                if "emit-sv" in command:
                    sv_path = Path(command[-1])
                    sv_path.write_text(
                        "module repaired;\nendmodule\n",
                        encoding="utf-8",
                    )
                return subprocess.CompletedProcess(command, 0, "ok", "")

            with mock.patch(
                "scripts.trace_repair_ablation_pilot.shutil.which",
                side_effect=lambda tool: f"/usr/bin/{tool}" if tool == "iverilog" else None,
            ), mock.patch(
                "scripts.trace_repair_ablation_pilot.subprocess.run",
                side_effect=fake_run,
            ):
                payload = trace_repair_ablation_pilot.run_post_validation(
                    condition="verification_feedback_live_repair",
                    case_id="case-a",
                    task_id="trace-repair-case-a",
                    source_path=source,
                    ravelc=Path("ravelc"),
                    artifact_dir=temp,
                    label="unit",
                )

            self.assertIsNotNone(payload)
            assert payload is not None
            self.assertTrue(payload["all_ok"])
            self.assertEqual(payload["stage"], "verification")
            self.assertEqual(payload["tool"]["name"], "iverilog")
            artifact_path = ROOT / payload["artifact_path"]
            if not artifact_path.is_file():
                artifact_path = temp / Path(payload["artifact_path"]).name
            self.assertTrue(artifact_path.is_file())

    def test_derived_summary_does_not_count_runner_failed_as_repair_attempt(self) -> None:
        rows = [
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "trace-repair-a",
                "condition": "trace_feedback_live_repair",
                "status": "runner_failed",
                "ok": False,
                "trace_available": True,
                "repair_iters": 0,
                "token_budget": 1024,
            }
        ]

        summary_rows = [
            trace_repair_ablation_summary.repair_result_row(
                input_label="pilot",
                input_path=ROOT / "build" / "evidence" / "pilot.jsonl",
                row=row,
            )
            for row in rows
        ]
        condition = trace_repair_ablation_summary.summarize_repair_condition(
            "trace_feedback_live_repair",
            summary_rows,
        )

        self.assertEqual(condition["repair_attempts"], 0)
        self.assertIsNone(condition["repair_pass_rate"])

    def test_derived_summary_keeps_full_p5_false_for_trace_only_repair_pair(self) -> None:
        registry = {
            "schema": "ravel.trace_localization.v1",
            "cases": [
                {
                    "case_id": "case-a",
                    "error_stage": "checker",
                    "source_path": "examples/invalid/undeclared_rhs_symbol.rvl",
                    "expected_signal": ["RVL0501"],
                    "ground_truth_source_location": {
                        "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                        "line": 4,
                        "column": 1,
                    },
                    "ground_truth_generated_location": None,
                }
            ],
        }
        trace_prediction = {
            "schema": "ravel.trace_localization.result.v1",
            "case_id": "case-a",
            "condition": "trace_feedback",
            "status": "prediction_scored",
            "predicted_stage": "checker",
            "predicted_locations": [
                {
                    "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                    "line": 4,
                    "column": 1,
                }
            ],
            "trace_artifacts_in_prompt": True,
            "token_budget": 512,
        }
        no_trace_prediction = {
            **trace_prediction,
            "condition": "no_trace_feedback",
            "trace_artifacts_in_prompt": False,
        }
        repair_rows = [
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "trace-repair-case-a",
                "condition": "trace_feedback_live_repair",
                "status": "repair_pass",
                "ok": True,
                "trace_available": True,
                "repair_iters": 1,
                "token_budget": 1024,
            },
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "trace-repair-case-a",
                "condition": "no_trace_feedback_live_repair",
                "status": "repair_pass",
                "ok": True,
                "trace_available": False,
                "repair_iters": 1,
                "token_budget": 1024,
            },
        ]

        _, payload = trace_repair_ablation_summary.summarize(
            registry,
            [
                ("trace_feedback", ROOT / "trace.jsonl", [trace_prediction]),
                ("no_trace_feedback", ROOT / "no_trace.jsonl", [no_trace_prediction]),
            ],
            [("paired_repair", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(
            payload["claim_status"],
            "paired_trace_no_trace_repair_results_available_p5_scope_incomplete",
        )
        self.assertTrue(payload["acceptance"]["paired_trace_no_trace_core_satisfied"])
        self.assertFalse(payload["acceptance"]["p5_scope_complete"])
        self.assertFalse(payload["acceptance"]["p5_acceptance_satisfied"])
        self.assertEqual(
            payload["acceptance"]["p5_condition_coverage"],
            {
                "no_trace": True,
                "trace": True,
                "verification_feedback": False,
                "synthesis_feedback": False,
            },
        )

    def test_derived_summary_requires_scale_beyond_condition_coverage(self) -> None:
        registry = {
            "schema": "ravel.trace_localization.v1",
            "cases": [
                {
                    "case_id": "case-a",
                    "error_stage": "checker",
                    "source_path": "examples/invalid/undeclared_rhs_symbol.rvl",
                    "expected_signal": ["RVL0501"],
                    "ground_truth_source_location": {
                        "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                        "line": 4,
                        "column": 1,
                    },
                    "ground_truth_generated_location": None,
                }
            ],
        }
        trace_prediction = {
            "schema": "ravel.trace_localization.result.v1",
            "case_id": "case-a",
            "condition": "trace_feedback",
            "status": "prediction_scored",
            "predicted_stage": "checker",
            "predicted_locations": [
                {
                    "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                    "line": 4,
                    "column": 1,
                }
            ],
            "trace_artifacts_in_prompt": True,
            "token_budget": 512,
        }
        no_trace_prediction = {
            **trace_prediction,
            "condition": "no_trace_feedback",
            "trace_artifacts_in_prompt": False,
        }
        repair_rows = [
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "trace-repair-case-a",
                "condition": condition,
                "status": "repair_pass",
                "ok": True,
                "trace_available": condition == "trace_feedback_live_repair",
                "repair_iters": 1,
                "token_budget": 1024,
                "model": "single-model",
            }
            for condition in [
                "trace_feedback_live_repair",
                "no_trace_feedback_live_repair",
                "verification_feedback_live_repair",
                "synthesis_feedback_live_repair",
            ]
        ]

        _, payload = trace_repair_ablation_summary.summarize(
            registry,
            [
                ("trace_feedback", ROOT / "trace.jsonl", [trace_prediction]),
                ("no_trace_feedback", ROOT / "no_trace.jsonl", [no_trace_prediction]),
            ],
            [("all_feedback", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(
            payload["claim_status"],
            "p5_condition_results_available_scale_incomplete",
        )
        self.assertTrue(payload["acceptance"]["paired_trace_no_trace_core_satisfied"])
        self.assertTrue(payload["acceptance"]["p5_scope_complete"])
        self.assertFalse(payload["acceptance"]["p5_scale_complete"])
        self.assertFalse(payload["acceptance"]["p5_acceptance_satisfied"])
        self.assertEqual(
            payload["acceptance"]["p5_condition_coverage"],
            {
                "no_trace": True,
                "trace": True,
                "verification_feedback": True,
                "synthesis_feedback": True,
            },
        )
        self.assertEqual(
            payload["acceptance"]["p5_minimum_scale"]["matched_repair_task_count"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
