"""v0.4 A2: Release status consistency check.

Prevents drift between `examples/status.json` (SSOT) and release status docs.
"""

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_STATUS = ROOT / "examples" / "status.json"
V0_3_STATUS = ROOT / "docs" / "v0_3_release_status_zh.md"
V0_4_STATUS = ROOT / "docs" / "v0_4_release_status_zh.md"
MAKEFILE = ROOT / "Makefile"
DOCS = ROOT / "docs"

STALE_STATUS_PHRASES = [
    "本文把当前仍处于 `advanced_design_target` 的四个顶层 examples",
    "`examples/ready_valid_pipeline.rvl` 仍是 `advanced_design_target`",
    "`examples/sync_fifo.rvl` 仍是 `advanced_design_target`",
    "`examples/sync_fifo.rvl` 继续是 `advanced_design_target`",
    "`examples/sync_fifo.rvl` 仍不是 current",
    "advanced `ready_valid_pipeline.rvl` / `sync_fifo.rvl` 仍作为 unsupported",
    "`memory_accumulator.rvl`、`sync_fifo.rvl` 仍作为 unsupported advanced targets",
    "`sync_fifo` 仍是 `advanced_design_target`",
]


def _load_example_entries() -> list[dict]:
    return json.loads(EXAMPLE_STATUS.read_text(encoding="utf-8"))["examples"]


def current_gate_examples() -> set[str]:
    return {
        e["path"].removeprefix("examples/")
        for e in _load_example_entries()
        if e["status"] in ("limited_current_gate", "phase0_mvp_gate")
    }


def advanced_target_examples() -> set[str]:
    return {
        e["path"].removeprefix("examples/")
        for e in _load_example_entries()
        if e["status"] == "advanced_design_target"
    }


def _extract_example_refs(text: str) -> set[str]:
    return set(re.findall(r"\b([A-Za-z0-9_]+\.rvl)", text))


def _lines_between(text: str, start_marker: str, end_marker: str) -> str:
    """Return lines between start_marker and end_marker (first occurrence of each)."""
    lines = text.splitlines()
    result: list[str] = []
    capturing = False
    for line in lines:
        if not capturing and start_marker in line:
            capturing = True
            continue
        if capturing:
            if end_marker in line:
                break
            result.append(line)
    return "\n".join(result)


def make_validate_examples() -> set[str]:
    text = MAKEFILE.read_text(encoding="utf-8")
    return set(re.findall(r"examples/([A-Za-z0-9_]+\.rvl)", text))


class ReleaseStatusConsistencyTest(unittest.TestCase):
    """v0.4 A2: Cross-reference status.json against release status docs."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.current = current_gate_examples()
        cls.advanced = advanced_target_examples()
        cls.v03_text = V0_3_STATUS.read_text(encoding="utf-8")
        cls.v04_text = ""
        if V0_4_STATUS.exists():
            cls.v04_text = V0_4_STATUS.read_text(encoding="utf-8")
        cls.make_examples = make_validate_examples()

    # ── Helpers ──────────────────────────────────────────────────────

    def _extract_current_gate_refs_in_v03(self) -> set[str]:
        section1 = _lines_between(self.v03_text, "## 1. ", "## 2. ")
        return _extract_example_refs(section1)

    def _extract_advanced_refs_in_v03(self) -> set[str]:
        section2 = _lines_between(self.v03_text, "## 2. ", "## 3. ")
        return _extract_example_refs(section2)

    def _extract_limitations_context(self) -> str:
        section6 = _lines_between(self.v03_text, "## 6. ", "## 7. ")
        if not section6:
            section6 = _lines_between(self.v03_text, "## 6. ", "---")
        return section6

    # ── v0.3 doc checks ──────────────────────────────────────────────

    def test_all_current_gates_in_v03_section1(self) -> None:
        """Every current gate from status.json is referenced in v0.3 section 1."""
        refs_in_s1 = self._extract_current_gate_refs_in_v03()
        missing = self.current - refs_in_s1
        self.assertEqual(
            missing, set(),
            f"Current gates missing from v0.3 section 1: {sorted(missing)}"
        )

    def test_all_advanced_in_v03_section2(self) -> None:
        """Every advanced target from status.json is referenced in v0.3 section 2."""
        refs_in_s2 = self._extract_advanced_refs_in_v03()
        missing = self.advanced - refs_in_s2
        self.assertEqual(
            missing, set(),
            f"Advanced targets missing from v0.3 section 2: {sorted(missing)}"
        )

    def test_no_current_gate_in_v03_section2_as_advanced(self) -> None:
        """No current gate should be listed as an advanced target in v0.3 section 2.

        References with '已升级'/'graduated' language are acceptable (they clarify graduation).
        """
        refs_in_s2 = self._extract_advanced_refs_in_v03()
        wrongly_advanced = self.current & refs_in_s2
        section2 = _lines_between(self.v03_text, "## 2. ", "## 3. ")
        for example in list(wrongly_advanced):
            for line in section2.splitlines():
                if example in line and ("已升级" in line or "graduated" in line.lower()):
                    wrongly_advanced.discard(example)
        self.assertEqual(
            wrongly_advanced, set(),
            f"Current gates wrongly in v0.3 section 2 as advanced: {sorted(wrongly_advanced)}"
        )

    def test_no_advanced_in_v03_section1(self) -> None:
        """No advanced target in v0.3 section 1 (Current Gates)."""
        refs_in_s1 = self._extract_current_gate_refs_in_v03()
        wrongly_current = self.advanced & refs_in_s1
        self.assertEqual(
            wrongly_current, set(),
            f"Advanced targets wrongly in v0.3 section 1: {sorted(wrongly_current)}"
        )

    def test_current_gates_not_called_unimplemented_in_limitations(self) -> None:
        """Current gates must not be described as unimplemented in section 6 limitations."""
        section6 = self._extract_limitations_context()
        for example in sorted(self.current):
            for line in section6.splitlines():
                if example in line:
                    if ("高级目标" in line or "未实现" in line):
                        if f"{example}是高级目标" in line.replace(" ", ""):
                            self.fail(
                                f"Current gate '{example}' described as 高级目标 in section 6: {line.strip()}"
                            )

    # ── Makefile checks ──────────────────────────────────────────────

    def test_advanced_targets_not_in_make_validate(self) -> None:
        """Advanced design targets must not appear in make validate."""
        wrongly_validated = self.advanced & self.make_examples
        self.assertEqual(
            wrongly_validated, set(),
            f"Advanced targets wrongly in make validate: {sorted(wrongly_validated)}"
        )

    def test_release_check_runs_protocol_evidence(self) -> None:
        """Protocol monitor generation is part of the release evidence gate."""
        makefile = MAKEFILE.read_text(encoding="utf-8")
        release_match = re.search(r"^release-check:([^\n]*)", makefile, re.MULTILINE)
        self.assertIsNotNone(release_match, "Makefile missing release-check target")
        assert release_match is not None
        deps = release_match.group(1).split()
        self.assertIn("protocol-evidence", deps)

    # ── v0.4 doc checks (if exists) ──────────────────────────────────

    def test_v04_if_exists_no_advanced_in_section1(self) -> None:
        if not self.v04_text:
            self.skipTest("v0.4 status doc not yet created")
        v04_s1 = _lines_between(self.v04_text, "## 1. ", "## 2. ")
        refs = _extract_example_refs(v04_s1)
        wrongly = self.advanced & refs
        self.assertEqual(wrongly, set(),
                         f"Advanced targets in v0.4 section 1: {sorted(wrongly)}")
    def test_v04_if_exists_no_current_in_section_advanced(self) -> None:
        if not self.v04_text:
            self.skipTest("v0.4 status doc not yet created")
        v04_s2 = _lines_between(self.v04_text, "## 2. ", "## 3. ")
        refs = _extract_example_refs(v04_s2)
        wrongly = self.current & refs
        # Allow graduation notes (已毕业/graduated)
        for example in list(wrongly):
            for line in v04_s2.splitlines():
                if example in line and ("已毕业" in line or "graduated" in line.lower() or "已从" in line):
                    wrongly.discard(example)
        self.assertEqual(wrongly, set(),
                         f"Current gates in v0.4 advanced section: {sorted(wrongly)}")

    def test_v04_docs_do_not_use_stale_lint_gate_count(self) -> None:
        """A1: v0.4 docs must not retain the old 30/31 lint baseline."""
        offenders: list[str] = []
        for path in sorted(DOCS.glob("*.md")):
            if "30/31" in path.read_text(encoding="utf-8"):
                offenders.append(path.relative_to(ROOT).as_posix())

        self.assertEqual(offenders, [], f"stale 30/31 evidence count in {offenders}")

    def test_known_pipeline_fifo_status_phrases_are_not_stale(self) -> None:
        """A1: graduated pipeline/FIFO gates must not be described as current advanced targets."""
        offenders: list[tuple[str, str]] = []
        for path in sorted(DOCS.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            for phrase in STALE_STATUS_PHRASES:
                if phrase in text:
                    offenders.append((path.relative_to(ROOT).as_posix(), phrase))

        self.assertEqual(offenders, [], f"stale gate status phrases: {offenders}")


if __name__ == "__main__":
    unittest.main()
