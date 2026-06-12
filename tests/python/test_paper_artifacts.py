import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

def load_release_record(version: str) -> dict:
    import re

    text = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
    match = re.search(
        rf"<!--\s*release-record:{re.escape(version)}\s*-->\s*```json\s*(\{{.*?\}})\s*```",
        text,
        re.DOTALL,
    )
    if not match:
        raise AssertionError(f"missing release record for {version}")
    return json.loads(match.group(1))



class PaperArtifactTest(unittest.TestCase):
    def test_paper_table_and_figure_scripts_generate_summaries(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            benchmarks = temp / "benchmarks"
            evidence.mkdir()
            benchmarks.mkdir()
            (evidence / "formal_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.formal_smoke.summary.v1",
                        "all_ok": True,
                        "gate_count": 3,
                        "property_count": 33,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "synthesis_qor_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.synthesis_qor_smoke.v1",
                        "all_ok": True,
                        "target_count": 5,
                        "synthesis_runs": 0,
                        "synthesis_skipped": 5,
                    }
                ),
                encoding="utf-8",
            )
            (benchmarks / "benchmark_artifacts_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark_artifacts.v1",
                        "artifacts": [
                            {
                                "suite": "benchmark_v1",
                                "mode": "todo",
                                "jsonl": "build/benchmarks/benchmark_v1_todo.jsonl",
                                "summary": "build/benchmarks/benchmark_v1_todo_summary.json",
                                "rows": 80,
                            },
                            {
                                "suite": "benchmark_v1",
                                "mode": "check",
                                "schema": "v2",
                                "jsonl": "build/benchmarks/benchmark_v1_check_v2.jsonl",
                                "summary": (
                                    "build/benchmarks/benchmark_v1_check_v2_summary.json"
                                ),
                                "rows": 80,
                                "stage_counts": {"check_ok": 50, "emit_ok": 50},
                                "sim_status_counts": {"not_run_no_source": 30, "pass": 50},
                            },
                            {
                                "suite": "benchmark_v1",
                                "mode": "replay",
                                "schema": "v2",
                                "jsonl": "build/benchmarks/benchmark_v1_replay_v2.jsonl",
                                "summary": (
                                    "build/benchmarks/benchmark_v1_replay_v2_summary.json"
                                ),
                                "replay_input": (
                                    "build/benchmarks/benchmark_v1_check_v2.jsonl"
                                ),
                                "rows": 80,
                                "stage_counts": {"check_ok": 50, "emit_ok": 50},
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            tables_dir = temp / "tables"
            figures_dir = temp / "figures"
            table_proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/paper_tables.py",
                    "--out-dir",
                    str(tables_dir),
                    "--evidence-dir",
                    str(evidence),
                    "--benchmark-dir",
                    str(benchmarks),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            figure_proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/paper_figures.py",
                    "--out-dir",
                    str(figures_dir),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(table_proc.returncode, 0, table_proc.stderr)
            self.assertEqual(figure_proc.returncode, 0, figure_proc.stderr)
            table_summary = json.loads(
                (tables_dir / "paper_tables_summary.json").read_text(encoding="utf-8")
            )
            benchmark_table = (tables_dir / "benchmark_artifacts.md").read_text(
                encoding="utf-8"
            )
            figure_summary = json.loads(
                (figures_dir / "paper_figures_summary.json").read_text(encoding="utf-8")
            )

        self.assertEqual(table_summary["schema"], "ravel.paper_tables.v1")
        self.assertEqual(len(table_summary["tables"]), 7)
        self.assertEqual(table_summary["ablation_registry"], "benchmarks/ablations.json")
        self.assertEqual(table_summary["baseline_registry"], "benchmarks/baselines.json")
        self.assertEqual(
            table_summary["trace_localization_registry"],
            "benchmarks/trace_localization.json",
        )
        self.assertEqual(
            table_summary["human_review_registry"],
            "benchmarks/human_review_study.json",
        )
        self.assertEqual(len(table_summary["ablations"]), 8)
        self.assertEqual(len(table_summary["baselines"]), 7)
        self.assertEqual(len(table_summary["benchmark_artifacts"]), 3)
        benchmark_artifacts = {
            artifact["mode"]: artifact for artifact in table_summary["benchmark_artifacts"]
        }
        self.assertEqual(benchmark_artifacts["check"]["sim_status_counts"]["pass"], 50)
        self.assertEqual(benchmark_artifacts["replay"]["rows"], 80)
        self.assertGreaterEqual(len(table_summary["trace_localization_cases"]), 6)
        self.assertGreaterEqual(len(table_summary["human_review_tasks"]), 5)
        self.assertEqual(table_summary["human_review_pilot_target"]["completed_participants"], 0)
        self.assertTrue(
            any(table["path"].endswith("ablation_plan.md") for table in table_summary["tables"])
        )
        self.assertTrue(
            any(table["path"].endswith("baseline_plan.md") for table in table_summary["tables"])
        )
        self.assertTrue(
            any(
                table["path"].endswith("benchmark_artifacts.md")
                for table in table_summary["tables"]
            )
        )
        self.assertTrue(
            any(
                table["path"].endswith("trace_localization_plan.md")
                for table in table_summary["tables"]
            )
        )
        self.assertTrue(
            any(table["path"].endswith("human_review_plan.md") for table in table_summary["tables"])
        )
        self.assertIn(
            "no_trace_feedback",
            {entry["name"] for entry in table_summary["ablations"]},
        )
        self.assertIn(
            "direct_systemverilog",
            {entry["name"] for entry in table_summary["baselines"]},
        )
        formal_rows = [
            row
            for row in table_summary["evidence"]
            if row["artifact"].endswith("formal_summary.json")
        ]
        synthesis_rows = [
            row
            for row in table_summary["evidence"]
            if row["artifact"].endswith("synthesis_qor_summary.json")
        ]
        self.assertEqual(formal_rows[0]["status"], "present")
        self.assertIn("property_count=33", formal_rows[0]["metric"])
        self.assertEqual(synthesis_rows[0]["status"], "present")
        self.assertIn("target_count=5", synthesis_rows[0]["metric"])
        self.assertIn("check_ok=50", benchmark_table)
        self.assertIn("pass=50", benchmark_table)
        self.assertEqual(figure_summary["schema"], "ravel.paper_figures.v1")
        self.assertEqual(figure_summary["figures"][0]["format"], "mermaid")

    def test_release_artifact_builder_writes_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            paper = temp / "paper"
            benchmarks = temp / "benchmarks"
            output = temp / "artifact"
            evidence.mkdir()
            paper.mkdir()
            benchmarks.mkdir()
            (evidence / "formal_summary.json").write_text(
                json.dumps({"schema": "ravel.formal_smoke.summary.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "synthesis_qor_summary.json").write_text(
                json.dumps({"schema": "ravel.synthesis_qor_smoke.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "iverilog.jsonl").write_text(
                '{"ok": true, "path": "examples/counter.rvl"}\n',
                encoding="utf-8",
            )
            (evidence / "verilator.jsonl").write_text(
                '{"ok": true, "path": "examples/counter.rvl"}\n',
                encoding="utf-8",
            )
            (evidence / "sim_smoke.jsonl").write_text(
                '{"ok": true, "path": "examples/counter.rvl"}\n',
                encoding="utf-8",
            )
            (evidence / "live_repair.jsonl").write_text(
                '{"schema":"ravel.live_repair.result.v1","status":"skipped_no_provider_config"}\n',
                encoding="utf-8",
            )
            (evidence / "live_repair_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.live_repair.summary.v1",
                        "all_ok": True,
                        "total_tasks": 1,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "trace_repair_ablation_summary.jsonl").write_text(
                '{"schema":"ravel.trace_repair_ablation.result.v1","evidence_kind":"trace_localization"}\n',
                encoding="utf-8",
            )
            (evidence / "trace_repair_ablation_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_repair_ablation.summary.v1",
                        "all_ok": True,
                        "result_row_count": 1,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "trace_repair_scale_registry.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_localization.v1",
                        "cases": [],
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "trace_repair_scale_registry.jsonl").write_text(
                '{"case_id":"case-a"}\n',
                encoding="utf-8",
            )
            (evidence / "trace_repair_scale_registry_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.trace_repair_scale_registry.summary.v1",
                        "all_ok": True,
                        "case_count": 20,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "live_repair_opencode_flash.jsonl").write_text(
                '{"schema":"ravel.live_repair.result.v1","status":"repair_pass"}\n',
                encoding="utf-8",
            )
            (evidence / "live_repair_opencode_flash_summary.json").write_text(
                json.dumps({"schema": "ravel.live_repair.summary.v1", "all_ok": True}),
                encoding="utf-8",
            )
            (evidence / "live_benchmark_multimodel_summary.jsonl").write_text(
                '{"schema":"ravel.live_benchmark_multimodel.result.v1","entry_kind":"paired_campaign"}\n',
                encoding="utf-8",
            )
            (evidence / "live_benchmark_multimodel_summary.json").write_text(
                json.dumps({"schema": "ravel.live_benchmark_multimodel.summary.v1"}),
                encoding="utf-8",
            )
            (evidence / "llm_review_pilot_opencode_3arms.jsonl").write_text(
                '{"schema":"ravel.human_review.result.v1","reviewer_type":"llm"}\n',
                encoding="utf-8",
            )
            (evidence / "llm_review_pilot_opencode_3arms_summary.json").write_text(
                json.dumps({"schema": "ravel.llm_review_pilot.summary.v1"}),
                encoding="utf-8",
            )
            (evidence / "human_review_summary_llm_3reviewers_20260611.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.human_review_summary.v1",
                        "status": "llm_review_results_available",
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "llm_trace_localization_opencode_3cases.jsonl").write_text(
                '{"schema":"ravel.trace_localization.result.v1","status":"prediction_scored"}\n',
                encoding="utf-8",
            )
            (evidence / "llm_trace_localization_opencode_3cases_summary.json").write_text(
                json.dumps({"schema": "ravel.llm_trace_localization_pilot.summary.v1"}),
                encoding="utf-8",
            )
            (evidence / "pi_provider_client_smoke.jsonl").write_text(
                '{"schema":"ravel.pi.response.v1","status":"ok"}\n',
                encoding="utf-8",
            )
            (evidence / "pi_provider_client_smoke_summary.json").write_text(
                json.dumps({"schema": "ravel.pi_provider_client.summary.v1"}),
                encoding="utf-8",
            )
            (evidence / "docker_release_evidence_summary.json").write_text(
                json.dumps(
                    {
                        "schema": "ravel.docker_release_evidence.v1",
                        "all_ok": True,
                    }
                ),
                encoding="utf-8",
            )
            (evidence / "docker_release_check.stdout.log").write_text(
                "release check stdout\n",
                encoding="utf-8",
            )
            (evidence / "docker_release_check.stderr.log").write_text(
                "",
                encoding="utf-8",
            )
            (evidence / "docker_artifact.stdout.log").write_text(
                "artifact stdout\n",
                encoding="utf-8",
            )
            (evidence / "docker_artifact.stderr.log").write_text(
                "",
                encoding="utf-8",
            )
            protocol_dir = evidence / "protocol"
            protocol_dir.mkdir()
            (protocol_dir / "ready_valid_hold_monitor.sv").write_text(
                "module hold_monitor; endmodule\n",
                encoding="utf-8",
            )
            (paper / "table.md").write_text("| A | B |\n", encoding="utf-8")
            (benchmarks / "benchmark_v1_todo.jsonl").write_text(
                '{"schema":"ravel.benchmark.result.v2","task_id":"t","status":"todo"}\n',
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/build_release_artifact.py",
                    "--output-dir",
                    str(output),
                    "--evidence-dir",
                    str(evidence),
                    "--paper-dir",
                    str(paper),
                    "--benchmark-dir",
                    str(benchmarks),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            manifest = json.loads((output / "MANIFEST.json").read_text(encoding="utf-8"))
        for entry in manifest["entries"]:
            if entry["kind"] == "directory":
                self.assertIn("file_count", entry)
                self.assertIn("sha256", entry)
                self.assertRegex(entry["sha256"], r"^[0-9a-f]{64}$")

        self.assertEqual(manifest["schema"], "ravel.release_artifact_manifest.v1")
        self.assertEqual(manifest["release"], "v0.4")
        self.assertEqual(
            manifest["docker_release_evidence"],
            str((evidence / "docker_release_evidence_summary.json").as_posix()),
        )
        copied_paths = {entry["path"] for entry in manifest["entries"]}
        self.assertIn(str((output / "examples" / "status.json").as_posix()), copied_paths)
        self.assertIn(str((output / "benchmarks" / "ablations.json").as_posix()), copied_paths)
        self.assertIn(str((output / "benchmarks" / "baselines.json").as_posix()), copied_paths)
        self.assertIn(
            str((output / "benchmarks" / "trace_localization.json").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "benchmarks" / "human_review_study.json").as_posix()),
            copied_paths,
        )
        self.assertIn(str((output / "benchmarks" / "benchmark_v1.csv").as_posix()), copied_paths)
        self.assertIn(str((output / "benchmarks" / "suites.json").as_posix()), copied_paths)
        self.assertIn(str((output / "CONTRIBUTING.md").as_posix()), copied_paths)
        self.assertIn(str((output / "SECURITY.md").as_posix()), copied_paths)
        self.assertIn(str((output / "CITATION.cff").as_posix()), copied_paths)
        self.assertIn(
            str((output / "build" / "evidence" / "iverilog.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "verilator.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "sim_smoke.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "live_repair.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "live_repair_summary.json").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "trace_repair_ablation_summary.jsonl"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "trace_repair_ablation_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "trace_repair_scale_registry.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "trace_repair_scale_registry.jsonl"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "trace_repair_scale_registry_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "live_repair_opencode_flash.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "live_repair_opencode_flash_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "live_benchmark_multimodel_summary.jsonl"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "live_benchmark_multimodel_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "llm_review_pilot_opencode_3arms.jsonl"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "llm_review_pilot_opencode_3arms_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "human_review_summary_llm_3reviewers_20260611.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "llm_trace_localization_opencode_3cases.jsonl"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "llm_trace_localization_opencode_3cases_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "pi_provider_client_smoke.jsonl").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "pi_provider_client_smoke_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "docker_release_evidence_summary.json"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "docker_release_check.stdout.log"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str(
                (
                    output
                    / "build"
                    / "evidence"
                    / "docker_artifact.stdout.log"
                ).as_posix()
            ),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "protocol").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / "build" / "evidence" / "synthesis_qor_summary.json").as_posix()),
            copied_paths,
        )
        self.assertIn(
            str((output / ".github" / "ISSUE_TEMPLATE").as_posix()),
            copied_paths,
        )
        self.assertIn(str((output / "build" / "paper").as_posix()), copied_paths)
        self.assertIn(str((output / "build" / "benchmarks").as_posix()), copied_paths)
        self.assertIn("git_commit", manifest["tool_versions"])
        self.assertIn("git_tags", manifest["tool_versions"])
        self.assertIsInstance(manifest["tool_versions"]["git_tags"], list)
        self.assertIn("docker_base_image", manifest["tool_versions"])
        self.assertEqual(manifest["tool_versions"]["docker_base_image"], "ubuntu:24.04")
        self.assertRegex(
            manifest["tool_versions"]["docker_digest"],
            r"^sha256:[0-9a-f]{64}$",
        )

    def test_release_record_bundle_items_are_present_in_built_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "artifact"
            prep = subprocess.run(
                [sys.executable, "scripts/live_repair_artifacts.py"],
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
            self.assertEqual(prep.returncode, 0, prep.stderr)
            trace_repair = subprocess.run(
                [sys.executable, "scripts/trace_repair_ablation_summary.py"],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(trace_repair.returncode, 0, trace_repair.stderr)
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/build_release_artifact.py",
                    "--output-dir",
                    str(output),
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            manifest = json.loads((output / "MANIFEST.json").read_text(encoding="utf-8"))

        built_paths = {
            Path(entry["path"]).relative_to(output).as_posix().rstrip("/")
            for entry in manifest["entries"]
        }
        built_paths.add(str(manifest["manifest"]).rstrip("/"))
        record_paths = [
            str(path).rstrip("/")
            for path in load_release_record("v0.4")["artifact_bundle"]
        ]
        missing = []
        for path in record_paths:
            if path == "build/release_artifacts/MANIFEST.json":
                manifest_ref = str(manifest["manifest"]).rstrip("/")
                if not manifest_ref.endswith("MANIFEST.json"):
                    missing.append(path)
                continue
            if path in built_paths or any(path.startswith(f"{built}/") for built in built_paths):
                continue
            missing.append(path)
        self.assertEqual(missing, [])

    def test_makefile_exposes_artifact_targets(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        for target in (
            "artifact:",
            "docker-artifact:",
            "paper-tables:",
            "paper-figures:",
            "benchmark-artifacts:",
            "live-repair-summary:",
            "pi-provider-smoke:",
            "trace-repair-ablation-pilot:",
            "trace-repair-ablation-summary:",
            "docker-release-evidence:",
        ):
            self.assertIn(target, makefile)
        self.assertIn("scripts/build_release_artifact.py", makefile)
        self.assertIn("scripts/paper_tables.py", makefile)
        self.assertIn("scripts/paper_figures.py", makefile)
        self.assertIn("scripts/generate_benchmark_artifacts.py", makefile)
        self.assertIn("scripts/live_repair_artifacts.py", makefile)
        self.assertIn("scripts/pi_provider_client.py", makefile)
        self.assertIn("scripts/trace_repair_ablation_pilot.py", makefile)
        self.assertIn("scripts/trace_repair_ablation_summary.py", makefile)
        self.assertIn("scripts/docker_release_evidence.py", makefile)

    def test_makefile_artifact_target_chains_release_and_derived_outputs(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("artifact: release-check", makefile)
        for command in (
            "uv run python scripts/generate_benchmark_artifacts.py",
            "uv run python scripts/circt_mlir_smoke.py",
            "uv run python scripts/paper_tables.py",
            "uv run python scripts/paper_figures.py",
            "uv run python scripts/build_release_artifact.py",
        ):
            self.assertIn(command, makefile)

    def test_makefile_release_check_lists_full_evidence_profile(self) -> None:
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        required = (
            "release-check: validate docs-consistency artifact-check protocol-evidence fifo-depth-evidence formal-smoke formal-yosys-smoke synthesis-qor-smoke",
            "trace-localization-summary",
            "human-review-summary",
            "live-repair-summary",
            "trace-repair-ablation-summary",
            "benchmark-experiment-plan",
            "behavior-evidence-summary",
            "claim-check",
            "evidence",
            "sim-smoke",
            "scripts/check_release_consistency.py",
        )
        for token in required:
            self.assertIn(token, makefile)

    def test_benchmark_artifact_script_writes_jsonl_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "benchmarks"
            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/generate_benchmark_artifacts.py",
                    "--out-dir",
                    str(output),
                    "--suite",
                    "benchmark_v1",
                    "--check-limit",
                    "1",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            manifest = json.loads(
                (output / "benchmark_artifacts_summary.json").read_text(encoding="utf-8")
            )

            todo_summary = json.loads((output / "benchmark_v1_todo_summary.json").read_text())
            check_summary = json.loads(
                (output / "benchmark_v1_check_v2_summary.json").read_text()
            )
            replay_summary = json.loads(
                (output / "benchmark_v1_replay_v2_summary.json").read_text()
            )
            ablation_summary = json.loads(
                (
                    output / "benchmark_v1_check_ablation_no_trace_feedback_v2_summary.json"
                ).read_text()
            )
            experiment_summary = json.loads(
                (output / "benchmark_experiment_summary.json").read_text()
            )

        self.assertEqual(manifest["schema"], "ravel.benchmark_artifacts.v1")
        self.assertIn("experiment_summary", manifest)
        self.assertEqual(
            manifest["experiment_summary"],
            str((output / "benchmark_experiment_summary.json").as_posix()),
        )
        self.assertEqual(manifest["acceptance"]["has_raw_jsonl"], True)
        self.assertEqual(manifest["acceptance"]["has_baseline_artifacts"], True)
        artifacts = {item["mode"]: item for item in manifest["artifacts"]}
        self.assertEqual(artifacts["todo"]["suite"], "benchmark_v1")
        self.assertEqual(artifacts["todo"]["rows"], 80)
        self.assertEqual(artifacts["check"]["suite"], "benchmark_v1")
        self.assertEqual(artifacts["check"]["schema"], "v2")
        self.assertEqual(artifacts["check"]["rows"], 1)
        self.assertEqual(artifacts["replay"]["suite"], "benchmark_v1")
        self.assertEqual(artifacts["replay"]["schema"], "v2")
        self.assertEqual(artifacts["replay"]["rows"], 1)
        self.assertEqual(
            Path(artifacts["replay"]["replay_input"]).name,
            "benchmark_v1_check_v2.jsonl",
        )
        ablations = {
            item["ablation"]: item
            for item in manifest["artifacts"]
            if item["mode"] == "check_ablation"
        }
        self.assertIn("no_trace_feedback", ablations)
        self.assertEqual(ablations["no_trace_feedback"]["rows"], 1)
        self.assertEqual(
            Path(ablations["no_trace_feedback"]["jsonl"]).name,
            "benchmark_v1_check_ablation_no_trace_feedback_v2.jsonl",
        )
        baselines = {
            item["baseline"]: item
            for item in manifest["artifacts"]
            if item["mode"] == "check_baseline"
        }
        self.assertIn("ravel_canonical_profile", baselines)
        self.assertIn("direct_systemverilog", baselines)
        self.assertEqual(
            Path(baselines["ravel_canonical_profile"]["jsonl"]).name,
            "benchmark_v1_check_baseline_ravel_canonical_profile_v2.jsonl",
        )
        self.assertEqual(experiment_summary["schema"], "ravel.benchmark_experiment_summary.v1")
        self.assertEqual(experiment_summary["live_artifact_count"], 0)
        self.assertEqual(experiment_summary["acceptance"]["has_ablation_artifacts"], True)
        self.assertEqual(experiment_summary["acceptance"]["has_baseline_artifacts"], True)
        self.assertEqual(todo_summary["total_tasks"], 80)
        self.assertEqual(check_summary["total_tasks"], 1)
        self.assertIn("stage_counts", check_summary)
        self.assertEqual(replay_summary["total_tasks"], 1)
        self.assertIn("stage_counts", replay_summary)
        self.assertEqual(ablation_summary["total_tasks"], 1)
        self.assertEqual(
            ablation_summary["requirements"]["artifact_counts"]["trace_available_false"],
            1,
        )
        self.assertIn("failure_taxonomy", todo_summary)

    def test_benchmark_artifact_script_discovers_existing_live_rows(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "benchmarks"
            output.mkdir(parents=True)
            live_jsonl = output / "live_smoke.jsonl"
            live_jsonl.write_text(
                json.dumps(
                    {
                        "schema": "ravel.benchmark.result.v2",
                        "task_id": "comb_001",
                        "target": "ravel",
                        "status": "check_pass",
                        "check_ok": True,
                        "emit_ok": True,
                        "model": "mock-live",
                        "baseline": "ravel_canonical_profile",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            (output / "live_smoke_summary.json").write_text(
                json.dumps({"total_tasks": 1, "status_counts": {"check_pass": 1}}),
                encoding="utf-16",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/generate_benchmark_artifacts.py",
                    "--out-dir",
                    str(output),
                    "--suite",
                    "benchmark_v1",
                    "--check-limit",
                    "1",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            live_summary = output / "live_smoke_summary.json"
            self.assertTrue(live_summary.is_file())
            self.assertFalse(live_summary.read_bytes().startswith(b"\xff\xfe"))
            experiment_summary = json.loads(
                (output / "benchmark_experiment_summary.json").read_text()
            )

        self.assertEqual(experiment_summary["status"], "live_results_available_descriptive")
        self.assertEqual(experiment_summary["live_artifact_count"], 1)
        self.assertTrue(experiment_summary["acceptance"]["live_llm_results_present"])
        live_artifacts = [
            item for item in experiment_summary["artifacts"] if item["mode"] == "live"
        ]
        self.assertEqual(len(live_artifacts), 1)
        self.assertEqual(live_artifacts[0]["rows"], 1)
        self.assertEqual(live_artifacts[0]["target"], "ravel")
        self.assertIn("not a completed multi-model benchmark", live_artifacts[0]["claim_boundary"])


if __name__ == "__main__":
    unittest.main()
