import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import paired_live_summary


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "paired_live_summary.py"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n",
        encoding="utf-8",
    )


class PairedLiveSummaryTest(unittest.TestCase):
    def test_summarizes_matched_task_outcomes(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            ravel = temp / "ravel.jsonl"
            direct = temp / "direct.jsonl"
            manifest = temp / "manifest.json"
            out = temp / "paired_summary.json"
            write_jsonl(
                ravel,
                [
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "a",
                        "target": "ravel",
                        "status": "check_pass",
                        "check_ok": True,
                        "model_calls": 1,
                    },
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "b",
                        "target": "ravel",
                        "status": "check_failed",
                        "check_ok": False,
                        "diagnostic_codes": ["RVL0201"],
                        "repair_iters": 1,
                        "model_calls": 2,
                    },
                ],
            )
            write_jsonl(
                direct,
                [
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "a",
                        "target": "systemverilog",
                        "status": "check_pass",
                        "check_ok": True,
                        "model_calls": 1,
                    },
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "b",
                        "target": "systemverilog",
                        "status": "check_pass",
                        "check_ok": True,
                        "model_calls": 1,
                    },
                ],
            )
            manifest.write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_benchmark_campaign.v1",
                        "label": "unit",
                        "git_commit": "abc123",
                        "acceptance": {"runner_failed_count": 0},
                        "task_view": {
                            "mode": "paired_ravel",
                            "task_count": 2,
                        },
                        "arms": [
                            {"name": "ravel", "jsonl_path": str(ravel)},
                            {"name": "direct", "jsonl_path": str(direct)},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    str(manifest),
                    "--out",
                    str(out),
                    "--update-manifest",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            payload = json.loads(out.read_text(encoding="utf-8"))
            updated_manifest = json.loads(manifest.read_text(encoding="utf-8"))

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(payload["schema"], "ravel.paired_live_benchmark_summary.v1")
        self.assertEqual(payload["matched_task_count"], 2)
        self.assertEqual(payload["task_ids_identical"], True)
        self.assertEqual(payload["acceptance"]["all_ok"], True)
        self.assertEqual(payload["arms"][0]["pass_count"], 1)
        self.assertEqual(payload["arms"][1]["pass_count"], 2)
        self.assertEqual(payload["pairwise"][0]["candidate_only_pass_count"], 1)
        self.assertEqual(payload["pairwise"][0]["delta_pass_rate_pct"], 50.0)
        self.assertEqual(payload["per_task"][1]["outcomes"]["ravel"]["diagnostic_codes"], ["RVL0201"])
        self.assertEqual(updated_manifest["paired_summary_path"], payload["summary_path"])
        self.assertEqual(updated_manifest["paired_summary_acceptance"]["all_ok"], True)

    def test_mismatched_task_ids_fail_acceptance_without_losing_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            ravel = temp / "ravel.jsonl"
            direct = temp / "direct.jsonl"
            manifest = temp / "manifest.json"
            write_jsonl(ravel, [{"task_id": "a", "status": "check_pass", "check_ok": True}])
            write_jsonl(direct, [{"task_id": "b", "status": "check_pass", "check_ok": True}])
            manifest.write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_benchmark_campaign.v1",
                        "acceptance": {"runner_failed_count": 0},
                        "task_view": {"mode": "paired_ravel"},
                        "arms": [
                            {"name": "ravel", "jsonl_path": str(ravel)},
                            {"name": "direct", "jsonl_path": str(direct)},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            payload = paired_live_summary.write_summary_for_manifest(manifest)

        self.assertEqual(payload["matched_task_count"], 0)
        self.assertEqual(payload["task_ids_identical"], False)
        self.assertEqual(payload["acceptance"]["all_ok"], False)

    def test_repeated_attempts_are_grouped_by_task_for_pass_at_k(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            ravel = temp / "ravel.jsonl"
            direct = temp / "direct.jsonl"
            manifest = temp / "manifest.json"
            write_jsonl(
                ravel,
                [
                    {"task_id": "a", "target": "ravel", "status": "check_failed", "check_ok": False},
                    {"task_id": "a", "target": "ravel", "status": "check_pass", "check_ok": True},
                ],
            )
            write_jsonl(
                direct,
                [
                    {
                        "task_id": "a",
                        "target": "systemverilog",
                        "status": "check_pass",
                        "check_ok": True,
                    },
                    {
                        "task_id": "a",
                        "target": "systemverilog",
                        "status": "check_pass",
                        "check_ok": True,
                    },
                ],
            )
            manifest.write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_benchmark_campaign.v1",
                        "label": "unit_repeated",
                        "acceptance": {"runner_failed_count": 0},
                        "shared_controls": {"replicates": 2},
                        "task_view": {"mode": "paired_ravel"},
                        "arms": [
                            {"name": "ravel", "jsonl_path": str(ravel)},
                            {"name": "direct", "jsonl_path": str(direct)},
                        ],
                    }
                ),
                encoding="utf-8",
            )

            payload = paired_live_summary.write_summary_for_manifest(manifest)

        self.assertEqual(payload["matched_task_count"], 1)
        self.assertEqual(payload["pass_at_k"], 2)
        self.assertEqual(payload["acceptance"]["all_ok"], True)
        self.assertEqual(payload["acceptance"]["replicate_counts_balanced"], True)
        self.assertEqual(payload["arms"][0]["row_count"], 2)
        self.assertEqual(payload["arms"][0]["task_count"], 1)
        self.assertEqual(payload["arms"][0]["task_pass_count"], 1)
        self.assertEqual(payload["pairwise"][0]["both_pass_count"], 1)
        self.assertEqual(len(payload["per_task"][0]["attempts_by_arm"]["ravel"]), 2)


if __name__ == "__main__":
    unittest.main()
