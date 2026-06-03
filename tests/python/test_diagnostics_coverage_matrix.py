import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs" / "diagnostics_coverage_zh.md"
PROMPT_CONTRACT = ROOT / "prompts" / "diagnostics_json_contract.md"
DIAGNOSTICS_JSON_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "diagnostics_json.rs"
PATH_REF = re.compile(r"`((?:examples|tests/golden)/[^`]+)`")
CODE_ROW = re.compile(r"^\|\s*`(RVL\d{4})`\s*\|")
CODE_RANGE_REF = re.compile(r"`(RVL(\d{4})(?:`-`RVL(\d{4}))?)`")
OWNER_TEST_REF = re.compile(r"`([a-z][a-z0-9_]+)`")


def explicit_paths(cell: str) -> list[str]:
    return [
        path
        for path in PATH_REF.findall(cell)
        if "*" not in path and "..." not in path
    ]


def diagnostic_rows() -> list[tuple[str, list[str], list[str], list[str]]]:
    rows: list[tuple[str, list[str], list[str], list[str]]] = []
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        match = CODE_ROW.match(line)
        if not match:
            continue

        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5:
            raise AssertionError(f"diagnostics matrix row should have 5 cells: {line}")

        rows.append(
            (
                match.group(1),
                explicit_paths(cells[2]),
                explicit_paths(cells[3]),
                OWNER_TEST_REF.findall(cells[4]),
            )
        )
    return rows


def non_error_rows() -> list[tuple[list[str], list[str], list[str]]]:
    rows: list[tuple[list[str], list[str], list[str]]] = []
    in_non_error_table = False
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        if line == "## Non-Error Payloads":
            in_non_error_table = True
            continue
        if in_non_error_table and line.startswith("## "):
            break
        if not in_non_error_table or not line.startswith("|"):
            continue
        if line.startswith("| Payload ") or line.startswith("| ---"):
            continue

        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 4:
            raise AssertionError(f"non-error matrix row should have 4 cells: {line}")

        rows.append(
            (
                explicit_paths(cells[1]),
                explicit_paths(cells[2]),
                OWNER_TEST_REF.findall(cells[3]),
            )
        )
    return rows


def diagnostic_codes() -> set[str]:
    return {code for code, _, _, _ in diagnostic_rows()}


def prompt_contract_codes() -> set[str]:
    codes: set[str] = set()
    for match in CODE_RANGE_REF.finditer(PROMPT_CONTRACT.read_text(encoding="utf-8")):
        start_code = match.group(1)[:3]
        start = int(match.group(2))
        end = int(match.group(3) or match.group(2))
        for number in range(start, end + 1):
            codes.add(f"{start_code}{number:04d}")
    return codes


class DiagnosticsCoverageMatrixTest(unittest.TestCase):
    def test_explicit_matrix_paths_exist(self) -> None:
        missing: list[str] = []
        for _, fixture_paths, golden_paths, _ in diagnostic_rows():
            for path in fixture_paths + golden_paths:
                if not (ROOT / path).is_file():
                    missing.append(path)
        for fixture_paths, golden_paths, _ in non_error_rows():
            for path in fixture_paths + golden_paths:
                if not (ROOT / path).is_file():
                    missing.append(path)

        self.assertEqual(missing, [])

    def test_explicit_golden_payloads_match_documented_code(self) -> None:
        mismatches: list[str] = []
        for code, _, golden_paths, _ in diagnostic_rows():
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
        for _, _, golden_paths, _ in diagnostic_rows():
            for path in golden_paths:
                if path not in test_source:
                    missing.append(path)
        for _, golden_paths, _ in non_error_rows():
            for path in golden_paths:
                if path not in test_source:
                    missing.append(path)

        self.assertEqual(missing, [])

    def test_matrix_codes_are_documented_in_prompt_contract(self) -> None:
        missing = sorted(diagnostic_codes() - prompt_contract_codes())

        self.assertEqual(missing, [])

    def test_backticked_owner_tests_exist_in_cli_diagnostics_suite(self) -> None:
        test_source = DIAGNOSTICS_JSON_TEST.read_text(encoding="utf-8")
        missing: list[str] = []
        for code, _, _, owner_tests in diagnostic_rows():
            for owner in owner_tests:
                if f"fn {owner}(" not in test_source:
                    missing.append(f"{code}: {owner}")
        for _, _, owner_tests in non_error_rows():
            for owner in owner_tests:
                if f"fn {owner}(" not in test_source:
                    missing.append(owner)

        self.assertEqual(missing, [])

    def test_non_error_golden_payloads_are_ok_with_empty_diagnostics(self) -> None:
        mismatches: list[str] = []
        for _, golden_paths, _ in non_error_rows():
            for path in golden_paths:
                payload = json.loads((ROOT / path).read_text(encoding="utf-8"))
                if payload.get("ok") is not True:
                    mismatches.append(f"{path}: ok is not true")
                if payload.get("phase") != "check":
                    mismatches.append(f"{path}: phase is not check")
                if payload.get("diagnostics") != []:
                    mismatches.append(f"{path}: diagnostics is not empty")

        self.assertEqual(mismatches, [])


if __name__ == "__main__":
    unittest.main()
