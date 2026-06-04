import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BACKLOG = ROOT / "docs" / "issue_backlog_zh.md"
BACKLOG_DOCS = [
    BACKLOG,
    ROOT / "docs" / "phase4_backlog_zh.md",
    ROOT / "docs" / "phase6_entry_criteria_zh.md",
    ROOT / "docs" / "phase7_control_flow_backlog_zh.md",
    ROOT / "docs" / "phase8_protocol_memory_backlog_zh.md",
]
ISSUE_BACKLOG_DOCS = [
    BACKLOG,
    ROOT / "docs" / "phase4_backlog_zh.md",
    ROOT / "docs" / "phase7_control_flow_backlog_zh.md",
    ROOT / "docs" / "phase8_protocol_memory_backlog_zh.md",
]
ENTRY_HEADING = re.compile(r"^###\s+((?:G|P\d[A-Z]?)-\d{2})\s+(.+)$", re.MULTILINE)
BASH_BLOCK = re.compile(r"```bash\n(.*?)\n```", re.DOTALL)
PATH_REF = re.compile(r"`((?:docs|examples|tests/golden)/[^`]+)`")


def issue_entries(backlog: Path = BACKLOG) -> list[tuple[Path, str, str, str]]:
    text = backlog.read_text(encoding="utf-8")
    matches = list(ENTRY_HEADING.finditer(text))
    entries: list[tuple[Path, str, str, str]] = []

    for index, match in enumerate(matches):
        body_start = match.end()
        body_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[body_start:body_end]
        entries.append((backlog, match.group(1), match.group(2), body))

    return entries


def all_issue_entries() -> list[tuple[Path, str, str, str]]:
    entries: list[tuple[Path, str, str, str]] = []
    for backlog in ISSUE_BACKLOG_DOCS:
        entries.extend(issue_entries(backlog))
    return entries


def command_lines(block: str) -> list[str]:
    return [
        line.strip()
        for line in block.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def explicit_path_refs(markdown: str) -> list[str]:
    paths: list[str] = []
    for path in PATH_REF.findall(markdown):
        if "*" in path or "..." in path or "<" in path or ">" in path:
            continue
        if Path(path).suffix not in {".csv", ".json", ".md", ".rvl", ".sv", ".toml"}:
            continue
        paths.append(path)
    return paths


class IssueBacklogTest(unittest.TestCase):
    def test_issue_entries_have_unique_ids(self) -> None:
        ids = [issue_id for _, issue_id, _, _ in all_issue_entries()]

        self.assertGreater(len(ids), 0)
        self.assertEqual(len(ids), len(set(ids)))

    def test_issue_entries_keep_reviewable_shape(self) -> None:
        required_sections = ["范围：", "验收：", "验证："]

        for backlog, issue_id, title, body in all_issue_entries():
            for section in required_sections:
                self.assertIn(section, body, f"{backlog}: {issue_id} {title} missing {section}")

    def test_completed_issue_entries_have_validation_commands(self) -> None:
        for backlog, issue_id, title, body in all_issue_entries():
            if "（已完成）" not in title:
                continue

            validation = body.split("验证：", maxsplit=1)[1]
            blocks = BASH_BLOCK.findall(validation)
            self.assertGreater(len(blocks), 0, f"{backlog}: {issue_id} {title} has no bash block")

            commands = [line for block in blocks for line in command_lines(block)]
            self.assertGreater(len(commands), 0, f"{backlog}: {issue_id} {title} has no commands")

    def test_validation_commands_do_not_promote_future_toolchains(self) -> None:
        future_tools = ["verilator", "yosys", "firtool", "circt", "mlir"]

        for backlog, issue_id, title, body in all_issue_entries():
            validation = body.split("验证：", maxsplit=1)[1].lower()
            blocks = BASH_BLOCK.findall(validation)
            commands = "\n".join(blocks)

            for tool in future_tools:
                self.assertNotIn(tool, commands, f"{backlog}: {issue_id} {title} promotes {tool}")

    def test_backlog_path_references_exist(self) -> None:
        for backlog in BACKLOG_DOCS:
            self.assertTrue(backlog.is_file(), backlog)
            for path in explicit_path_refs(backlog.read_text(encoding="utf-8")):
                self.assertTrue((ROOT / path).is_file(), f"{backlog}: missing {path}")


if __name__ == "__main__":
    unittest.main()
