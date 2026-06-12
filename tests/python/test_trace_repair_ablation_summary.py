import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import trace_repair_ablation_summary


ROOT = Path(__file__).resolve().parents[2]


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def registry_payload() -> dict:
    return {
        "schema": "ravel.trace_localization.v1",
        "cases": [
            {
                "case_id": "checker_case",
                "error_stage": "checker",
                "source_path": "examples/invalid/undeclared_rhs_symbol.rvl",
                "expected_signal": ["RVL0501"],
                "ground_truth_source_location": {
                    "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                    "line": 4,
                    "column": 1,
                },
                "ground_truth_generated_location": None,
            },
            {
                "case_id": "sim_case",
                "error_stage": "simulation",
                "source_path": "examples/sync_fifo.rvl",
                "expected_signal": ["assertion_failure"],
                "ground_truth_source_location": {
                    "file": "examples/sync_fifo.rvl",
                    "line": 31,
                    "column": 1,
                },
                "ground_truth_generated_location": {
                    "file": "tests/fixtures/protocol_mutants/fifo_pop_when_empty.sv",
                    "line": 33,
                    "column": 7,
                },
            },
        ],
    }


def trace_prediction_rows() -> list[tuple[str, Path, list[dict]]]:
    trace_prediction = {
        "schema": "ravel.trace_localization.result.v1",
        "case_id": "checker_case",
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
    return [
        ("trace_feedback", ROOT / "trace.jsonl", [trace_prediction]),
        ("no_trace_feedback", ROOT / "no_trace.jsonl", [no_trace_prediction]),
    ]


def scaled_pair_repair_rows() -> list[dict]:
    rows: list[dict] = []
    for index in range(20):
        for condition in (
            "trace_feedback_live_repair",
            "no_trace_feedback_live_repair",
        ):
            rows.append(
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": f"trace-repair-scale-{index:02d}",
                    "condition": condition,
                    "status": "repair_pass",
                    "ok": True,
                    "phase": "check",
                    "repair_iters": 1,
                    "max_iters": 1,
                    "model": "model-a" if index % 2 else "model-b",
                    "client": "openai",
                    "trace_available": condition == "trace_feedback_live_repair",
                    "token_budget": 1024,
                    "provider_total_tokens": 100,
                }
            )
    return rows


class TraceRepairAblationSummaryTest(unittest.TestCase):
    def test_summary_reports_source_and_generated_localization_separately(self) -> None:
        registry = registry_payload()
        trace_rows = [
            {
                "schema": "ravel.trace_localization.result.v1",
                "case_id": "checker_case",
                "condition": "trace_feedback",
                "status": "prediction_scored",
                "model": "mock",
                "client": "openai",
                "predicted_stage": "checker",
                "predicted_locations": [
                    {
                        "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                        "line": 4,
                        "column": 1,
                    }
                ],
                "trace_artifacts_in_prompt": True,
                "check_json_in_prompt": True,
                "token_budget": 1000,
            },
            {
                "schema": "ravel.trace_localization.result.v1",
                "case_id": "sim_case",
                "condition": "trace_feedback",
                "status": "prediction_scored",
                "model": "mock",
                "client": "openai",
                "predicted_stage": "simulation",
                "predicted_locations": [
                    {
                        "file": "tests/fixtures/protocol_mutants/fifo_pop_when_empty.sv",
                        "line": 33,
                        "column": 7,
                    }
                ],
                "trace_artifacts_in_prompt": True,
                "check_json_in_prompt": True,
                "token_budget": 1000,
            },
        ]
        no_trace_rows = [
            {
                "schema": "ravel.trace_localization.result.v1",
                "case_id": "checker_case",
                "condition": "no_trace_feedback",
                "status": "prediction_scored",
                "model": "mock",
                "client": "openai",
                "predicted_stage": "checker",
                "predicted_locations": [
                    {
                        "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                        "line": 4,
                        "column": 1,
                    }
                ],
                "trace_artifacts_in_prompt": False,
                "check_json_in_prompt": True,
                "token_budget": 1000,
            },
            {
                "schema": "ravel.trace_localization.result.v1",
                "case_id": "sim_case",
                "condition": "no_trace_feedback",
                "status": "prediction_scored",
                "model": "mock",
                "client": "openai",
                "predicted_stage": "protocol",
                "predicted_locations": [
                    {"file": "wrong.sv", "line": 1, "column": 1}
                ],
                "trace_artifacts_in_prompt": False,
                "check_json_in_prompt": True,
                "token_budget": 1000,
            },
        ]

        rows, summary = trace_repair_ablation_summary.summarize(
            registry,
            [
                ("trace_feedback", ROOT / "trace.jsonl", trace_rows),
                ("no_trace_feedback", ROOT / "no_trace.jsonl", no_trace_rows),
            ],
            [],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(summary["schema"], "ravel.trace_repair_ablation.summary.v1")
        self.assertEqual(len(rows), 4)
        self.assertEqual(summary["claim_status"], "localization_ablation_only_repair_ablation_incomplete")
        self.assertTrue(
            summary["acceptance"]["paired_trace_no_trace_localization_available"]
        )
        self.assertFalse(
            summary["acceptance"]["paired_trace_no_trace_repair_available"]
        )
        conditions = {
            item["condition"]: item for item in summary["localization_conditions"]
        }
        self.assertEqual(conditions["trace_feedback"]["source_top1_accuracy"], 0.5)
        self.assertEqual(conditions["trace_feedback"]["generated_top1_accuracy"], 1.0)
        self.assertEqual(conditions["trace_feedback"]["any_location_top1_accuracy"], 1.0)
        self.assertEqual(conditions["no_trace_feedback"]["source_top1_accuracy"], 0.5)
        self.assertEqual(
            summary["localization_deltas"]["trace_minus_no_trace"][
                "generated_top1_accuracy"
            ],
            1.0,
        )

    def test_summary_reports_live_repair_without_marking_p5_complete(self) -> None:
        registry = registry_payload()
        repair_rows = [
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "repair-a",
                "condition": "trace_repair",
                "status": "repair_pass",
                "ok": True,
                "phase": "check",
                "repair_iters": 1,
                "max_iters": 3,
                "model": "mock",
                "client": "openai",
                "diagnostic_codes": [],
                "trace_available": True,
                "token_budget": 1024,
                "provider_request_attempts": 1,
                "provider_retry_count": 0,
                "provider_prompt_tokens": 100,
                "provider_completion_tokens": 20,
                "provider_total_tokens": 120,
                "provider_reasoning_tokens": 5,
            },
            {
                "schema": "ravel.live_repair.result.v1",
                "task_id": "repair-b",
                "condition": "trace_repair",
                "status": "repair_failed",
                "ok": False,
                "phase": "check",
                "repair_iters": 3,
                "max_iters": 3,
                "model": "mock",
                "client": "openai",
                "diagnostic_codes": ["RVL0501"],
                "trace_available": True,
                "token_budget": 1024,
                "provider_request_attempts": 3,
                "provider_retry_count": 1,
                "provider_prompt_tokens": 250,
                "provider_completion_tokens": 60,
                "provider_total_tokens": 310,
                "provider_reasoning_tokens": 12,
            },
        ]

        rows, summary = trace_repair_ablation_summary.summarize(
            registry,
            [],
            [("trace_repair", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(summary["claim_status"], "partial_trace_or_repair_evidence_available")
        self.assertFalse(summary["acceptance"]["p5_acceptance_satisfied"])
        repairs = {item["condition"]: item for item in summary["repair_conditions"]}
        self.assertEqual(repairs["trace_repair"]["repair_attempts"], 2)
        self.assertEqual(repairs["trace_repair"]["repair_pass_rate"], 0.5)
        self.assertEqual(repairs["trace_repair"]["median_repair_iters"], 2.0)
        self.assertEqual(repairs["trace_repair"]["diagnostic_code_counts"], {"RVL0501": 1})
        self.assertEqual(repairs["trace_repair"]["provider_total_tokens_total"], 430)
        self.assertEqual(repairs["trace_repair"]["provider_retry_count_total"], 1)
        self.assertTrue(summary["acceptance"]["provider_usage_reported"])

    def test_repair_condition_ignores_legacy_rows_without_provider_usage(self) -> None:
        payload = trace_repair_ablation_summary.summarize_repair_condition(
            "trace_repair",
            [
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": "legacy-a",
                    "condition": "trace_repair",
                    "status": "repair_pass",
                    "ok": True,
                    "repair_iters": 1,
                    "provider_request_attempts": None,
                    "provider_total_tokens": None,
                },
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": "usage-b",
                    "condition": "trace_repair",
                    "status": "repair_pass",
                    "ok": True,
                    "repair_iters": 1,
                    "provider_request_attempts": 1,
                    "provider_total_tokens": 64,
                },
            ],
        )

        self.assertEqual(payload["repair_attempts"], 2)
        self.assertEqual(payload["provider_request_attempts_total"], 1)
        self.assertEqual(payload["provider_total_tokens_total"], 64)

    def test_scaled_repair_rows_still_require_real_feedback_validation(self) -> None:
        registry = registry_payload()
        repair_rows = scaled_pair_repair_rows()
        for condition in (
            "verification_feedback_live_repair",
            "synthesis_feedback_live_repair",
        ):
            repair_rows.append(
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": f"{condition}-scale",
                    "condition": condition,
                    "status": "repair_pass",
                    "ok": True,
                    "phase": "check",
                    "repair_iters": 1,
                    "max_iters": 1,
                    "model": "model-a",
                    "client": "openai",
                    "token_budget": 1024,
                    "provider_total_tokens": 50,
                }
            )

        _, summary = trace_repair_ablation_summary.summarize(
            registry,
            trace_prediction_rows(),
            [("scaled_repair", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(
            summary["claim_status"],
            "p5_scaled_repair_results_available_validation_incomplete",
        )
        self.assertTrue(summary["acceptance"]["p5_scope_complete"])
        self.assertTrue(summary["acceptance"]["p5_scale_complete"])
        self.assertFalse(
            summary["acceptance"]["p5_real_feedback_validation_complete"]
        )
        self.assertFalse(summary["acceptance"]["p5_acceptance_satisfied"])

    def test_p5_rejects_failed_post_validation_fields(self) -> None:
        registry = registry_payload()
        repair_rows = scaled_pair_repair_rows()
        for condition in (
            "verification_feedback_live_repair",
            "synthesis_feedback_live_repair",
        ):
            repair_rows.append(
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": f"{condition}-scale",
                    "condition": condition,
                    "status": "repair_pass",
                    "ok": True,
                    "phase": "check",
                    "repair_iters": 1,
                    "max_iters": 1,
                    "model": "model-a",
                    "client": "openai",
                    "token_budget": 1024,
                    "provider_total_tokens": 50,
                    "post_validation_stage": "verification"
                    if "verification" in condition
                    else "synthesis",
                    "post_validation_ok": False,
                    "post_validation_artifact": "build/evidence/failed.json",
                }
            )

        _, summary = trace_repair_ablation_summary.summarize(
            registry,
            trace_prediction_rows(),
            [("scaled_repair", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertTrue(summary["acceptance"]["p5_scale_complete"])
        self.assertEqual(
            summary["acceptance"]["p5_real_feedback_validation_coverage"],
            {"verification_feedback": False, "synthesis_feedback": False},
        )
        self.assertEqual(
            summary["acceptance"]["p5_real_feedback_validation_counts"],
            {
                "verification_feedback": {
                    "post_validation_count": 1,
                    "post_validation_passes": 0,
                },
                "synthesis_feedback": {
                    "post_validation_count": 1,
                    "post_validation_passes": 0,
                },
            },
        )
        self.assertFalse(summary["acceptance"]["p5_acceptance_satisfied"])

    def test_p5_accepts_successful_feedback_post_validation(self) -> None:
        registry = registry_payload()
        repair_rows = scaled_pair_repair_rows()
        for condition in (
            "verification_feedback_live_repair",
            "synthesis_feedback_live_repair",
        ):
            repair_rows.append(
                {
                    "schema": "ravel.live_repair.result.v1",
                    "task_id": f"{condition}-scale",
                    "condition": condition,
                    "status": "repair_pass",
                    "ok": True,
                    "phase": "check",
                    "repair_iters": 1,
                    "max_iters": 1,
                    "model": "model-a",
                    "client": "openai",
                    "token_budget": 1024,
                    "provider_total_tokens": 50,
                    "post_validation_stage": "verification"
                    if "verification" in condition
                    else "synthesis",
                    "post_validation_ok": True,
                    "post_validation_artifact": "build/evidence/passed.json",
                }
            )

        _, summary = trace_repair_ablation_summary.summarize(
            registry,
            trace_prediction_rows(),
            [("scaled_repair", ROOT / "repair.jsonl", repair_rows)],
            out_jsonl=ROOT / "build" / "evidence" / "trace_repair_ablation_summary.jsonl",
        )

        self.assertEqual(
            summary["claim_status"],
            "full_p5_trace_repair_ablation_results_available",
        )
        self.assertTrue(
            summary["acceptance"]["p5_real_feedback_validation_complete"]
        )
        self.assertTrue(summary["acceptance"]["p5_acceptance_satisfied"])

    def test_cli_writes_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            registry = temp / "trace_localization.json"
            trace = temp / "trace.jsonl"
            out_jsonl = temp / "derived.jsonl"
            summary = temp / "summary.json"
            write_json(registry, registry_payload())
            write_jsonl(
                trace,
                [
                    {
                        "schema": "ravel.trace_localization.result.v1",
                        "case_id": "checker_case",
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
                ],
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_repair_ablation_summary.py",
                    "--registry",
                    str(registry),
                    "--trace-results",
                    f"trace_feedback={trace}",
                    "--no-default-repair-results",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            derived_rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(len(derived_rows), 1)
        self.assertEqual(derived_rows[0]["schema"], "ravel.trace_repair_ablation.result.v1")
        self.assertEqual(payload["result_row_count"], 1)
        self.assertEqual(payload["acceptance"]["token_budget_reported"], True)


if __name__ == "__main__":
    unittest.main()
