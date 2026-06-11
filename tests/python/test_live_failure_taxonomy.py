import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import live_failure_taxonomy


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live_failure_taxonomy.py"


class LiveFailureTaxonomyTest(unittest.TestCase):
    def test_classifies_ravel_syntax_drift_and_expression_failures(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            sv_like = temp / "sv_like.rvl"
            sv_like.write_text(
                "module Bad;\n  input [7:0] a;\n  assign y = a;\nendmodule\n",
                encoding="utf-8",
            )
            width_bad = temp / "width_bad.rvl"
            width_bad.write_text(
                "module WidthBad {\n  input u8 a,\n  output u8 y\n  y = trunc(a);\n}\n",
                encoding="utf-8",
            )
            results = temp / "arm.jsonl"
            rows = [
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "syntax",
                    "status": "check_failed",
                    "target": "ravel",
                    "parse_ok": False,
                    "check_ok": False,
                    "emit_ok": False,
                    "diagnostic_codes": ["RVL0002"],
                    "source_path": str(sv_like),
                    "model": "mock-model",
                    "model_calls": 2,
                    "repair_iters": 1,
                },
                {
                    "schema": "ravel.benchmark.result.v2",
                    "task_id": "width",
                    "status": "check_failed",
                    "target": "ravel",
                    "parse_ok": True,
                    "check_ok": False,
                    "emit_ok": False,
                    "diagnostic_codes": ["RVL0601"],
                    "source_path": str(width_bad),
                    "model": "mock-model",
                    "model_calls": 2,
                    "repair_iters": 1,
                },
            ]
            results.write_text(
                "\n".join(json.dumps(row) for row in rows) + "\n",
                encoding="utf-8",
            )

            taxonomy = live_failure_taxonomy.taxonomy_rows([("ravel", results)])
            summary = live_failure_taxonomy.build_summary(
                taxonomy, [str(results)]
            )

        by_task = {row["task_id"]: row for row in taxonomy}
        self.assertEqual(
            by_task["syntax"]["failure_bucket"],
            "ravel_syntax_drift_systemverilog_surface",
        )
        self.assertIn("sv_assign_keyword", by_task["syntax"]["source_markers"])
        self.assertEqual(
            by_task["width"]["failure_bucket"],
            "ravel_expression_width_or_helper_mismatch",
        )
        self.assertEqual(
            by_task["width"]["primary_diagnostic_family"],
            "expression_width",
        )
        self.assertEqual(summary["schema"], "ravel.live_failure_taxonomy.summary.v1")
        self.assertEqual(summary["failed_row_count"], 2)
        self.assertTrue(summary["acceptance"]["all_rows_classified"])

    def test_ravel_braces_and_semicolons_do_not_imply_sv_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            malformed = temp / "malformed.rvl"
            malformed.write_text(
                "module NativeRavel {\n  input a: u1;\n  output y: u1;\n",
                encoding="utf-8",
            )
            results = temp / "arm.jsonl"
            results.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "native_parse_error",
                        "status": "check_failed",
                        "target": "ravel",
                        "parse_ok": False,
                        "check_ok": False,
                        "emit_ok": False,
                        "diagnostic_codes": ["RVL0002"],
                        "source_path": str(malformed),
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            taxonomy = live_failure_taxonomy.taxonomy_rows([("ravel", results)])

        self.assertEqual(taxonomy[0]["failure_bucket"], "ravel_parse_failure")
        self.assertIn("semicolon_header_or_port", taxonomy[0]["source_markers"])
        self.assertNotIn("sv_assign_keyword", taxonomy[0]["source_markers"])

    def test_ravel_wire_and_comparison_do_not_imply_sv_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            malformed = temp / "wire_cmp.rvl"
            malformed.write_text(
                "module WireCmp {\n"
                "  input a: u8;\n"
                "  input b: u8;\n"
                "  output le: bit;\n"
                "  wire tmp: bit;\n"
                "  comb { tmp = a <= b; }\n",
                encoding="utf-8",
            )
            results = temp / "arm.jsonl"
            results.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "wire_cmp_parse_error",
                        "status": "check_failed",
                        "target": "ravel",
                        "parse_ok": False,
                        "check_ok": False,
                        "emit_ok": False,
                        "diagnostic_codes": ["RVL0002"],
                        "source_path": str(malformed),
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            taxonomy = live_failure_taxonomy.taxonomy_rows([("ravel", results)])

        self.assertEqual(taxonomy[0]["failure_bucket"], "ravel_parse_failure")
        self.assertIn("sv_net_decl", taxonomy[0]["source_markers"])
        self.assertIn("sv_nonblocking_assignment", taxonomy[0]["source_markers"])

    def test_cli_writes_jsonl_and_summary_for_multiple_arms(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            passed = temp / "passed.sv"
            passed.write_text("module ok; endmodule\n", encoding="utf-8")
            failed = temp / "failed.rvl"
            failed.write_text(
                "module Bad { output u1 y y = true ? 1 : 0; }\n",
                encoding="utf-8",
            )
            left = temp / "left.jsonl"
            right = temp / "right.jsonl"
            left.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "a",
                        "status": "check_failed",
                        "target": "ravel",
                        "parse_ok": True,
                        "check_ok": False,
                        "emit_ok": False,
                        "diagnostic_codes": ["RVL0614"],
                        "source_path": str(failed),
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            right.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "a",
                        "status": "check_pass",
                        "target": "systemverilog",
                        "parse_ok": True,
                        "check_ok": True,
                        "emit_ok": True,
                        "sim_ok": False,
                        "sim_status": "assertion_failed",
                        "source_path": str(passed),
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            out_jsonl = temp / "taxonomy.jsonl"
            summary_path = temp / "taxonomy_summary.json"

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--arm",
                    f"ravel={left}",
                    "--arm",
                    f"direct={right}",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(summary_path),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            jsonl_rows = [
                json.loads(line)
                for line in out_jsonl.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            summary = json.loads(summary_path.read_text(encoding="utf-8"))

        self.assertEqual(len(jsonl_rows), 2)
        self.assertEqual(summary["row_count"], 2)
        self.assertEqual(summary["failed_row_count"], 2)
        self.assertEqual(summary["passed_row_count"], 0)
        self.assertEqual(summary["arm_count"], 2)
        self.assertEqual(
            summary["failure_bucket_counts"]["ravel_expression_width_or_helper_mismatch"],
            1,
        )
        self.assertEqual(summary["failure_bucket_counts"]["simulation_behavior_failure"], 1)


if __name__ == "__main__":
    unittest.main()
