import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ISSUES = ROOT / ".github" / "ISSUE_TEMPLATE"


class IssueTemplateTest(unittest.TestCase):
    def read(self, name: str) -> str:
        return (ISSUES / name).read_text(encoding="utf-8")

    def test_bug_report_requires_commit_reproduction_and_expected_actual(self) -> None:
        text = self.read("bug_report.yml")
        for token in (
            "id: commit",
            "id: reproduce",
            "id: expected",
            "id: actual",
            "required: true",
        ):
            self.assertIn(token, text)

    def test_feature_request_requires_area_proposal_and_scope_boundary(self) -> None:
        text = self.read("feature_request.yml")
        for token in (
            "id: area",
            "id: proposal",
            "id: risks",
            "expected validation command",
        ):
            self.assertIn(token, text)

    def test_artifact_issue_requires_command_environment_output_and_manifest(self) -> None:
        text = self.read("artifact_reproduction.yml")
        for token in (
            "id: commit",
            "id: command",
            "id: environment",
            "id: output",
            "id: manifest",
            "make docker-release-check",
        ):
            self.assertIn(token, text)


if __name__ == "__main__":
    unittest.main()
