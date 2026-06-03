import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs" / "diagnostics_coverage_zh.md"
DIAGNOSTICS_JSON_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "diagnostics_json.rs"
PATH_REF = re.compile(r"`((?:examples|tests/golden)/[^`]+)`")
CODE_ROW = re.compile(r"^\|\s*`(RVL\d{4})`\s*\|")


def explicit_paths(cell: str) -> list[str]:
    return [
        path
        for path in PATH_REF.findall(cell)
        if "*" not in path and "..." not in path
    ]


def diagnostic_rows() -> list[tuple[str, list[str], list[str]]]:
    rows: list[tuple[str, list[str], list[str]]] = []
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        match = CODE_ROW.match(line)
        if not match:
            continue

        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5:
            raise AssertionError(f"diagnostics matrix row should have 5 cells: {line}")

        rows.append((match.group(1), explicit_paths(cells[2]), explicit_paths(cells[3])))
    return rows


class DiagnosticsCoverageMatrixTest(unittest.TestCase):
    def test_explicit_matrix_paths_exist(self) -> None:
        missing: list[str] = []
        for _, fixture_paths, golden_paths in diagnostic_rows():
            for path in fixture_paths + golden_paths:
                if not (ROOT / path).is_file():
                    missing.append(path)

        self.assertEqual(missing, [])

    def test_explicit_golden_payloads_match_documented_code(self) -> None:
        mismatches: list[str] = []
        for code, _, golden_paths in diagnostic_rows():
            for path in golden_paths:
                payload = json.loads((ROOT / path).read_text(encoding="utf-8"))
                diagnostics = payload.get("diagnostics", [])
                actual = diagnostics[0].get("code") if diagnostics else None
                if actual != code:
                    mismatches.append(f"{path}: expected {code}, got {actual}")

        self.assertEqual(mismatches, [])

    def test_explicit_golden_payloads_are_registered_in_cli_golden_table(self) -> None:
        test_source = DIAGNOSTICS_JSON_TEST.read_text(encoding="utf-8")
        missing: list[str] = []
        for _, _, golden_paths in diagnostic_rows():
            for path in golden_paths:
                if path not in test_source:
                    missing.append(path)

        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
