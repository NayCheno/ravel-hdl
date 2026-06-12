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


if __name__ == "__main__":
    unittest.main()
