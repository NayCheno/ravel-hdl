import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "live_benchmark_multimodel_summary.py"


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def benchmark_row(
    *,
    task_id: str,
    model: str,
    target: str,
    status: str = "check_pass",
) -> dict:
    ok = status == "check_pass"
    return {
        "schema": "ravel.benchmark.result.v2",
        "task_id": task_id,
        "category": "comb_arithmetic",
        "target": target,
        "status": status,
        "model": model,
        "parse_ok": ok,
        "check_ok": ok,
        "emit_ok": ok,
        "model_calls": 1,
        "repair_iters": 0,
    }


def paired_summary(
    path: Path,
    *,
    model: str,
    task_count: int,
    replicates: int = 1,
    all_ok: bool = True,
) -> Path:
    ravel = path.with_name(f"{model}_ravel.jsonl")
    direct = path.with_name(f"{model}_direct.jsonl")
    write_jsonl(
        ravel,
        [
            benchmark_row(task_id=f"task_{index}", model=model, target="ravel")
            for index in range(task_count)
            for _ in range(replicates)
        ],
    )
    write_jsonl(
        direct,
        [
            benchmark_row(
                task_id=f"task_{index}",
                model=model,
                target="systemverilog",
            )
            for index in range(task_count)
            for _ in range(replicates)
        ],
    )
    manifest = path.with_name(f"{model}_manifest.json")
    manifest.write_text(
        json.dumps(
            {
                "schema": "ravel.live_benchmark_campaign.v1",
                "shared_controls": {
                    "replicates": replicates,
                    "seed_schedule": list(range(7, 7 + replicates)),
                },
            }
        ),
        encoding="utf-8",
    )
    payload = {
        "schema": "ravel.paired_live_benchmark_summary.v1",
        "matched_task_count": task_count,
        "task_ids_identical": True,
        "acceptance": {"all_ok": all_ok, "replicate_counts_balanced": True},
        "pass_at_k": replicates,
        "manifest_path": str(manifest),
        "arms": [
            {
                "name": "ravel_canonical",
                "jsonl_path": str(ravel),
                "row_count": task_count * replicates,
                "task_count": task_count,
                "min_attempts_per_task": replicates,
                "max_attempts_per_task": replicates,
            },
            {
                "name": "direct_systemverilog",
                "jsonl_path": str(direct),
                "row_count": task_count * replicates,
                "task_count": task_count,
                "min_attempts_per_task": replicates,
                "max_attempts_per_task": replicates,
            },
        ],
        "pairwise": [],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


class LiveBenchmarkMultimodelSummaryTest(unittest.TestCase):
    def test_two_complete_paired_models_can_satisfy_scaled_gate_for_small_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            first = paired_summary(temp / "first_paired.json", model="model-a", task_count=2)
            second = paired_summary(temp / "second_paired.json", model="model-b", task_count=2)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"a={first}",
                    "--paired",
                    f"b={second}",
                    "--min-models",
                    "2",
                    "--min-matched-tasks",
                    "2",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
            payload = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(len(rows), 2)
        self.assertEqual(payload["complete_paired_models"], ["model-a", "model-b"])
        self.assertTrue(
            payload["acceptance"]["p4_multimodel_paired_acceptance_satisfied"]
        )
        self.assertEqual(
            payload["claim_status"],
            "p4_multimodel_paired_benchmark_results_available",
        )

    def test_partial_and_unpaired_runs_do_not_satisfy_p4(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            paired = paired_summary(temp / "paired.json", model="model-a", task_count=2)
            partial = temp / "partial.jsonl"
            write_jsonl(
                partial,
                [
                    benchmark_row(task_id="task_0", model="model-c", target="ravel"),
                ],
            )
            comparison = temp / "comparison.json"
            comparison.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark_arm_comparison.v1",
                        "arms": [
                            {
                                "name": "direct_systemverilog",
                                "task_count": 2,
                                "path": str(partial),
                                "live_model": {"models": ["model-b"]},
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"a={paired}",
                    "--comparison",
                    f"native={comparison}",
                    "--partial-arm",
                    f"partial={partial}",
                    "--min-models",
                    "2",
                    "--min-matched-tasks",
                    "2",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_summary.read_text(encoding="utf-8"))
            rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]

        self.assertEqual(
            payload["claim_status"],
            "p4_single_paired_model_with_native_or_partial_attempts",
        )
        self.assertFalse(
            payload["acceptance"]["p4_multimodel_paired_acceptance_satisfied"]
        )
        self.assertEqual(payload["native_or_unpaired_models"], ["model-b"])
        self.assertEqual(payload["partial_attempt_models"], ["model-c"])
        self.assertEqual(
            [row["entry_kind"] for row in rows],
            [
                "paired_campaign",
                "native_or_unpaired_comparison",
                "partial_arm_attempt",
            ],
        )

    def test_two_complete_paired_models_below_default_threshold_are_labeled_precisely(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            first = paired_summary(temp / "first_paired.json", model="model-a", task_count=20)
            second = paired_summary(temp / "second_paired.json", model="model-b", task_count=20)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"a={first}",
                    "--paired",
                    f"b={second}",
                    "--min-models",
                    "3",
                    "--min-matched-tasks",
                    "20",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(payload["complete_paired_models"], ["model-a", "model-b"])
        self.assertEqual(
            payload["claim_status"],
            "p4_paired_model_count_below_threshold",
        )
        self.assertFalse(
            payload["acceptance"]["p4_multimodel_paired_acceptance_satisfied"]
        )

    def test_three_complete_paired_models_meet_default_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            first = paired_summary(
                temp / "first_paired.json",
                model="model-a",
                task_count=20,
            )
            second = paired_summary(
                temp / "second_paired.json",
                model="model-b",
                task_count=20,
            )
            third = paired_summary(
                temp / "third_paired.json",
                model="model-c",
                task_count=20,
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"a={first}",
                    "--paired",
                    f"b={second}",
                    "--paired",
                    f"c={third}",
                    "--min-models",
                    "3",
                    "--min-matched-tasks",
                    "20",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            payload = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(
            payload["complete_paired_models"],
            ["model-a", "model-b", "model-c"],
        )
        self.assertEqual(
            payload["claim_status"],
            "p4_multimodel_paired_benchmark_results_available",
        )
        self.assertTrue(
            payload["acceptance"]["p4_multimodel_paired_acceptance_satisfied"]
        )

    def test_replicated_paired_campaign_reports_seed_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            paired = paired_summary(
                temp / "replicated_paired.json",
                model="model-a",
                task_count=20,
                replicates=2,
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"rep={paired}",
                    "--min-models",
                    "1",
                    "--min-matched-tasks",
                    "20",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
            payload = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(payload["replicated_paired_models"], ["model-a"])
        self.assertEqual(payload["acceptance"]["replicated_paired_model_count"], 1)
        self.assertEqual(payload["acceptance"]["replicated_paired_campaign_count"], 1)
        self.assertEqual(rows[0]["replicates"], 2)
        self.assertEqual(rows[0]["seed_schedule"], [7, 8])
        self.assertEqual(rows[0]["pass_at_k"], 2)
        self.assertTrue(
            rows[0]["acceptance"]["replicated_fixed_seed_campaign"]
        )

    def test_incomplete_replicated_paired_campaign_is_not_counted_complete(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            out_jsonl = temp / "summary.jsonl"
            out_summary = temp / "summary.json"
            complete = paired_summary(
                temp / "complete_paired.json",
                model="model-a",
                task_count=20,
                replicates=2,
            )
            incomplete = paired_summary(
                temp / "incomplete_paired.json",
                model="model-b",
                task_count=20,
                replicates=2,
                all_ok=False,
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--paired",
                    f"complete={complete}",
                    "--paired",
                    f"incomplete={incomplete}",
                    "--min-models",
                    "1",
                    "--min-matched-tasks",
                    "20",
                    "--out-jsonl",
                    str(out_jsonl),
                    "--summary",
                    str(out_summary),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            rows = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
            payload = json.loads(out_summary.read_text(encoding="utf-8"))

        self.assertEqual(payload["complete_paired_models"], ["model-a"])
        self.assertEqual(payload["incomplete_paired_models"], ["model-b"])
        self.assertEqual(payload["replicated_paired_models"], ["model-a"])
        self.assertEqual(
            payload["incomplete_replicated_paired_models"],
            ["model-b"],
        )
        self.assertEqual(
            payload["acceptance"]["incomplete_paired_campaign_count"],
            1,
        )
        self.assertEqual(
            payload["acceptance"]["incomplete_replicated_paired_campaign_count"],
            1,
        )
        self.assertFalse(rows[1]["acceptance"]["complete_paired_campaign"])


if __name__ == "__main__":
    unittest.main()
