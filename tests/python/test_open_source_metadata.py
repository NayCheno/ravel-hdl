import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class OpenSourceMetadataTest(unittest.TestCase):
    def test_required_open_source_files_exist(self) -> None:
        required = [
            ROOT / "CONTRIBUTING.md",
            ROOT / "SECURITY.md",
            ROOT / "CITATION.cff",
            ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md",
            ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml",
            ROOT / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml",
            ROOT / ".github" / "ISSUE_TEMPLATE" / "artifact_reproduction.yml",
            ROOT / "SCHEMA_REGISTRY.json",
        ]
        missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
        self.assertEqual(missing, [])

    def test_pull_request_template_mentions_validation_and_release_impact(self) -> None:
        text = (ROOT / ".github" / "PULL_REQUEST_TEMPLATE.md").read_text(encoding="utf-8")
        self.assertIn("## Validation", text)
        self.assertIn("## Release / Artifact impact", text)
        self.assertIn("examples/status.json", text)

    def test_schema_registry_is_listed_in_release_bundle(self) -> None:
        release_text = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
        self.assertIn("SCHEMA_REGISTRY.json", release_text)
        self.assertIn(".github/PULL_REQUEST_TEMPLATE.md", release_text)


    def test_ci_workflow_runs_validate_python_consistency_and_artifact_smoke(self) -> None:
        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("run: make validate", ci)
        self.assertIn("uv run python -m unittest discover -s tests/python", ci)
        self.assertIn("run: make docs-consistency", ci)
        self.assertIn("run: make sim-smoke", ci)
        self.assertIn("run: make artifact-check", ci)
    def test_release_contains_v05_candidate_record(self) -> None:
        release_text = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
        self.assertIn("## v0.5 Typed-Hardening Candidate Record", release_text)
        self.assertIn("<!-- release-record:v0.5 -->", release_text)
        self.assertIn("\"version\": \"v0.5\"", release_text)
        self.assertIn("\"typed_ast\":", release_text)

    def test_citation_version_matches_latest_tagged_release_record(self) -> None:
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        self.assertIn('version: "0.5-typed-hardening-candidate"', citation)
        self.assertIn('date-released: "2026-06-07"', citation)
        release_text = (ROOT / "RELEASE.md").read_text(encoding="utf-8")
        self.assertIn('"git_tag": "v0.5-typed-hardening-candidate"', release_text)

    def test_citation_and_security_are_nonempty(self) -> None:
        citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
        security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn("cff-version", citation)
        self.assertIn("Reporting a Vulnerability", security)

    def test_issue_template_config_links_discussions(self) -> None:
        text = (ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text(encoding="utf-8")
        self.assertIn("contact_links", text)
        self.assertIn("blank_issues_enabled: false", text)
        self.assertIn("Artifact evaluation guide", text)
        self.assertIn("security/policy", text)


if __name__ == "__main__":
    unittest.main()
