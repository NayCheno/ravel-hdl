import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import trace_repair_scale_registry


ROOT = Path(__file__).resolve().parents[2]


class TraceRepairScaleRegistryTest(unittest.TestCase):
    def test_case_from_payload_uses_first_diagnostic_span(self) -> None:
        payload = {
            "ok": False,
            "phase": "check",
            "diagnostics": [
                {
                    "code": "RVL0501",
                    "message": "expression references undeclared symbol `missing`",
                    "span": {
                        "file": "examples/invalid/undeclared_rhs_symbol.rvl",
                        "line": 4,
                        "column": 1,
                    },
                }
            ],
        }

        case = trace_repair_scale_registry.case_from_payload(
            ROOT / "examples" / "invalid" / "undeclared_rhs_symbol.rvl",
            payload,
        )

        self.assertEqual(case["case_id"], "repair_scale_undeclared_rhs_symbol")
        self.assertEqual(case["error_stage"], "checker")
        self.assertEqual(case["expected_signal"], ["RVL0501"])
        self.assertEqual(case["ground_truth_source_location"]["line"], 4)

    def test_summary_requires_min_cases_and_ground_truth(self) -> None:
        registry = {
            "schema": "ravel.trace_localization.v1",
            "cases": [
                {
                    "case_id": "a",
                    "error_stage": "parser",
                    "expected_signal": ["RVL0002"],
                    "ground_truth_source_location": {
                        "file": "examples/invalid/a.rvl",
                        "line": 1,
                        "column": 1,
                    },
                }
            ],
        }

        payload = trace_repair_scale_registry.summarize(
            registry=registry,
            errors=[],
            out=ROOT / "build" / "evidence" / "registry.json",
            jsonl=ROOT / "build" / "evidence" / "registry.jsonl",
            summary=ROOT / "build" / "evidence" / "registry_summary.json",
            min_cases=1,
        )

        self.assertTrue(payload["all_ok"])
        self.assertEqual(payload["stage_counts"], {"parser": 1})
        self.assertEqual(payload["diagnostic_code_counts"], {"RVL0002": 1})

    def test_cli_writes_registry_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out = temp / "registry.json"
            jsonl = temp / "registry.jsonl"
            summary = temp / "summary.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/trace_repair_scale_registry.py",
                    "--case",
                    "examples/invalid/bad_line.rvl",
                    "--case",
                    "examples/invalid/undeclared_rhs_symbol.rvl",
                    "--min-cases",
                    "2",
                    "--out",
                    str(out),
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
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            registry = json.loads(out.read_text(encoding="utf-8"))
            rows = [json.loads(line) for line in jsonl.read_text().splitlines()]
            payload = json.loads(summary.read_text(encoding="utf-8"))

        self.assertEqual(registry["schema"], "ravel.trace_localization.v1")
        self.assertEqual(len(registry["cases"]), 2)
        self.assertEqual(len(rows), 2)
        self.assertTrue(payload["all_ok"])


if __name__ == "__main__":
    unittest.main()
