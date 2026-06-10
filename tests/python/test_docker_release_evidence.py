import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class DockerReleaseEvidenceTest(unittest.TestCase):
    def test_script_records_successful_docker_release_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            manifest = temp / "artifact" / "MANIFEST.json"
            release_script = temp / "release_ok.py"
            artifact_script = temp / "artifact_ok.py"
            summary_path = evidence / "docker_release_evidence_summary.json"

            release_script.write_text(
                "print('release ok')\n",
                encoding="utf-8",
            )
            artifact_script.write_text(
                "from pathlib import Path\n"
                f"path = Path({str(manifest)!r})\n"
                "path.parent.mkdir(parents=True, exist_ok=True)\n"
                "path.write_text('{\"schema\":\"ravel.release_artifact_manifest.v1\"}\\n')\n"
                "print('artifact ok')\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/docker_release_evidence.py",
                    "--out-dir",
                    str(evidence),
                    "--summary",
                    str(summary_path),
                    "--manifest-path",
                    str(manifest),
                    "--make-bin",
                    sys.executable,
                    "--release-target",
                    str(release_script),
                    "--artifact-target",
                    str(artifact_script),
                    "--timeout-seconds",
                    "10",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 0, proc.stderr)
            sync_proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/docker_release_evidence.py",
                    "--summary",
                    str(summary_path),
                    "--manifest-path",
                    str(manifest),
                    "--sync-existing",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )
            self.assertEqual(sync_proc.returncode, 0, sync_proc.stderr)
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            commands = {entry["name"]: entry for entry in summary["commands"]}
            release_stdout = Path(commands["docker-release-check"]["stdout_log"])
            artifact_stdout = Path(commands["docker-artifact"]["stdout_log"])
            self.assertTrue(release_stdout.is_file())
            self.assertTrue(artifact_stdout.is_file())
            release_stdout_text = release_stdout.read_text(encoding="utf-8")
            artifact_stdout_text = artifact_stdout.read_text(encoding="utf-8")
            manifest_payload = json.loads(manifest.read_text(encoding="utf-8"))
            manifest_names = {
                Path(entry["path"]).name
                for entry in manifest_payload["entries"]
                if isinstance(entry, dict)
            }

        self.assertEqual(summary["schema"], "ravel.docker_release_evidence.v1")
        self.assertTrue(summary["all_ok"])
        self.assertEqual(
            summary["claim_boundary"],
            "docker evidence records reproducibility gate outcomes; it is not "
            "a live LLM, human participant, formal proof, or QoR improvement claim",
        )
        self.assertEqual(summary["acceptance"]["docker_release_check_passed"], True)
        self.assertEqual(summary["acceptance"]["docker_artifact_passed"], True)
        self.assertEqual(summary["acceptance"]["logs_archived"], True)
        self.assertEqual(summary["acceptance"]["manifest_present"], True)
        self.assertEqual(
            summary["acceptance"]["manifest_contains_docker_release_evidence"],
            True,
        )
        self.assertIn("docker_release_evidence_summary.json", manifest_names)
        self.assertIn("docker_release_check.stdout.log", manifest_names)
        self.assertIn("docker_artifact.stdout.log", manifest_names)
        commands = {entry["name"]: entry for entry in summary["commands"]}
        self.assertEqual(commands["docker-release-check"]["status"], "pass")
        self.assertEqual(commands["docker-artifact"]["status"], "pass")
        self.assertIn("release ok", release_stdout_text)
        self.assertIn("artifact ok", artifact_stdout_text)

    def test_script_marks_artifact_skipped_after_release_failure(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            evidence = temp / "evidence"
            manifest = temp / "artifact" / "MANIFEST.json"
            marker = temp / "artifact_ran.txt"
            release_script = temp / "release_fail.py"
            artifact_script = temp / "artifact_should_not_run.py"
            summary_path = evidence / "docker_release_evidence_summary.json"

            release_script.write_text(
                "import sys\n"
                "print('release failed', file=sys.stderr)\n"
                "sys.exit(3)\n",
                encoding="utf-8",
            )
            artifact_script.write_text(
                "from pathlib import Path\n"
                f"Path({str(marker)!r}).write_text('ran')\n",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [
                    sys.executable,
                    "scripts/docker_release_evidence.py",
                    "--out-dir",
                    str(evidence),
                    "--summary",
                    str(summary_path),
                    "--manifest-path",
                    str(manifest),
                    "--make-bin",
                    sys.executable,
                    "--release-target",
                    str(release_script),
                    "--artifact-target",
                    str(artifact_script),
                    "--timeout-seconds",
                    "10",
                ],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=False,
            )

            self.assertEqual(proc.returncode, 1)
            self.assertFalse(marker.exists())
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
            commands = {entry["name"]: entry for entry in summary["commands"]}
            artifact_stderr = Path(commands["docker-artifact"]["stderr_log"])
            artifact_stderr_text = artifact_stderr.read_text(encoding="utf-8")

        self.assertFalse(summary["all_ok"])
        self.assertEqual(summary["acceptance"]["docker_release_check_passed"], False)
        self.assertEqual(summary["acceptance"]["docker_artifact_passed"], False)
        self.assertEqual(summary["acceptance"]["manifest_present"], False)
        self.assertEqual(
            summary["acceptance"]["manifest_contains_docker_release_evidence"],
            False,
        )
        commands = {entry["name"]: entry for entry in summary["commands"]}
        self.assertEqual(commands["docker-release-check"]["status"], "fail")
        self.assertEqual(
            commands["docker-artifact"]["status"],
            "skipped_after_release_failure",
        )
        self.assertIn(
            "docker-artifact was not run",
            artifact_stderr_text,
        )


if __name__ == "__main__":
    unittest.main()
