import unittest
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class OpenSourceMetadataTest(unittest.TestCase):
    def test_required_open_source_metadata_files_exist(self) -> None:
        for rel in (
            "CONTRIBUTING.md",
            "SECURITY.md",
            "CITATION.cff",
            "LICENSE",
            ".github/ISSUE_TEMPLATE/bug_report.yml",
            ".github/ISSUE_TEMPLATE/feature_request.yml",
            ".github/ISSUE_TEMPLATE/artifact_reproduction.yml",
            ".github/ISSUE_TEMPLATE/config.yml",
        ):
            self.assertTrue((ROOT / rel).is_file(), rel)

    def test_contributing_documents_validation_and_file_list(self) -> None:
        text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
        for token in (
            "make docker-validate",
            "make release-check",
            "make artifact",
            "FILE_LIST.json",
            "examples/status.json",
        ):
            self.assertIn(token, text)

    def test_security_policy_documents_secret_handling(self) -> None:
        text = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("GitHub private vulnerability reporting", text)
        self.assertIn("config/llm_provider.toml", text)
        self.assertIn("Do not commit real provider configs", text)

    def test_citation_file_has_repository_and_license(self) -> None:
        text = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn("cff-version: 1.2.0", text)
        self.assertIn('title: "RavelHDL"', text)
        self.assertIn("repository-code", text)
        self.assertIn("NayCheno/ravel-hdl", text)
        self.assertIn('license: "MIT"', text)

    def test_issue_templates_have_required_fields(self) -> None:
        template_dir = ROOT / ".github" / "ISSUE_TEMPLATE"
        for name in ("bug_report.yml", "feature_request.yml", "artifact_reproduction.yml"):
            text = (template_dir / name).read_text(encoding="utf-8")
            self.assertIn("name:", text)
            self.assertIn("description:", text)
            self.assertIn("body:", text)
            self.assertIn("validations:", text)
        artifact = (template_dir / "artifact_reproduction.yml").read_text(encoding="utf-8")
        self.assertIn("make docker-release-check", artifact)
        self.assertIn("MANIFEST.json", artifact)

    def test_release_artifact_manifest_sources_include_metadata(self) -> None:
        builder = (ROOT / "scripts" / "build_release_artifact.py").read_text(encoding="utf-8")
        release = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
        for rel in (
            "CONTRIBUTING.md",
            "SECURITY.md",
            "CITATION.cff",
            "LICENSE",
            ".github/ISSUE_TEMPLATE",
        ):
            self.assertIn(rel, builder)
            self.assertIn(rel.rstrip("/") + ("/" if rel.startswith(".github") else ""), release)

    def test_project_manifest_records_metadata_surface(self) -> None:
        payload = json.loads((ROOT / "PROJECT_MANIFEST.json").read_text(encoding="utf-8"))
        metadata = payload.get("open_source_metadata")
        self.assertIsInstance(metadata, dict)
        assert isinstance(metadata, dict)
        for key in ("contributing", "security", "citation", "issue_templates"):
            self.assertIn(key, metadata)


if __name__ == "__main__":
    unittest.main()
