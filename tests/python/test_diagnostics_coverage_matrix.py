import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "docs" / "diagnostics_coverage_zh.md"
PROMPT_CONTRACT = ROOT / "prompts" / "diagnostics_json_contract.md"
EXAMPLE_STATUS = ROOT / "examples" / "status.json"
DIAGNOSTICS_JSON_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "diagnostics_json.rs"
PATH_REF = re.compile(r"`((?:examples|tests/golden)/[^`]+)`")
CODE_ROW = re.compile(r"^\|\s*`(RVL\d{4})`\s*\|")
CODE_RANGE_REF = re.compile(r"`(RVL(\d{4})(?:`-`RVL(\d{4}))?)`")
OWNER_TEST_REF = re.compile(r"`([a-z][a-z0-9_]+)`")
TAXONOMY_CASE = re.compile(
    r'\(\s*"((?:examples|tests/golden)/[^"]+)"\s*,\s*"(RVL\d{4})"\s*,?\s*\)',
    re.MULTILINE,
)
CLI_GOLDEN_CASE = re.compile(
    r'\(\s*"((?:examples|tests/golden)/[^"]+)"\s*,\s*'
    r'include_str!\(\s*"\.\./\.\./\.\./(tests/golden/check_[^"]+\.json)"\s*\)'
    r"\s*,?\s*\)",
    re.MULTILINE,
)


def explicit_paths(cell: str) -> list[str]:
    return [
        path
        for path in PATH_REF.findall(cell)
        if "*" not in path and "..." not in path
    ]


def parse_diagnostic_row(line: str) -> tuple[str, list[str], list[str], list[str]] | None:
    match = CODE_ROW.match(line)
    if not match:
        return None

    cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
    if len(cells) != 5:
        raise AssertionError(f"diagnostics matrix row should have 5 cells: {line}")

    return (
        match.group(1),
        explicit_paths(cells[2]),
        explicit_paths(cells[3]),
        OWNER_TEST_REF.findall(cells[4]),
    )


def diagnostic_rows() -> list[tuple[str, list[str], list[str], list[str]]]:
    rows: list[tuple[str, list[str], list[str], list[str]]] = []
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        row = parse_diagnostic_row(line)
        if row is None:
            continue
        rows.append(row)

    return rows


def diagnostic_rows_in_section(
    section_heading: str,
) -> list[tuple[str, list[str], list[str], list[str]]]:
    rows: list[tuple[str, list[str], list[str], list[str]]] = []
    in_section = False
    for line in MATRIX.read_text(encoding="utf-8").splitlines():
        if line == section_heading:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if not in_section:
            continue

        row = parse_diagnostic_row(line)
        if row is not None:
            rows.append(row)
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


def rust_function_body(source: str, function_name: str) -> str:
    marker = f"fn {function_name}()"
    start = source.find(marker)
    if start == -1:
        raise AssertionError(f"missing Rust test function: {function_name}")

    brace_start = source.find("{", start)
    if brace_start == -1:
        raise AssertionError(f"missing Rust test function body: {function_name}")

    depth = 0
    for index in range(brace_start, len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return source[brace_start : index + 1]

    raise AssertionError(f"unterminated Rust test function body: {function_name}")


def checker_taxonomy_cases() -> list[tuple[str, str]]:
    test_source = DIAGNOSTICS_JSON_TEST.read_text(encoding="utf-8")
    body = rust_function_body(test_source, "checker_json_covers_current_code_taxonomy")
    return TAXONOMY_CASE.findall(body)


def documented_golden_paths() -> set[str]:
    paths: set[str] = set()
    for _, _, golden_paths, _ in diagnostic_rows():
        paths.update(golden_paths)
    for _, golden_paths, _ in non_error_rows():
        paths.update(golden_paths)
    return paths


def diagnostic_section_golden_paths(section_heading: str) -> set[str]:
    paths: set[str] = set()
    for _, _, golden_paths, _ in diagnostic_rows_in_section(section_heading):
        paths.update(golden_paths)
    return paths


def matrix_golden_path_occurrences() -> dict[str, list[str]]:
    occurrences: dict[str, list[str]] = {}

    for section in ["## Parser Diagnostics", "## Checker Diagnostics"]:
        for _, _, golden_paths, _ in diagnostic_rows_in_section(section):
            for path in golden_paths:
                occurrences.setdefault(path, []).append(section)

    for _, golden_paths, _ in non_error_rows():
        for path in golden_paths:
            occurrences.setdefault(path, []).append("## Non-Error Payloads")

    return occurrences


def checked_in_check_golden_paths() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "tests" / "golden").glob("check_*.json")
    }


def row_payload_pairs(
    label: str,
    fixture_paths: list[str],
    golden_paths: list[str],
) -> list[tuple[str, str]]:
    if len(fixture_paths) != len(golden_paths):
        raise AssertionError(
            f"{label}: fixture/golden count mismatch "
            f"({len(fixture_paths)} fixtures, {len(golden_paths)} goldens)"
        )
    return list(zip(fixture_paths, golden_paths))


def documented_payload_pairs() -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for code, fixture_paths, golden_paths, _ in diagnostic_rows():
        pairs.update(row_payload_pairs(code, fixture_paths, golden_paths))
    for fixture_paths, golden_paths, _ in non_error_rows():
        pairs.update(row_payload_pairs(", ".join(golden_paths), fixture_paths, golden_paths))
    return pairs


def current_gate_check_json_pairs() -> set[tuple[str, str]]:
    payload = json.loads(EXAMPLE_STATUS.read_text(encoding="utf-8"))
    pairs: set[tuple[str, str]] = set()

    for entry in payload.get("examples", []):
        if entry.get("status") not in {"phase0_mvp_gate", "limited_current_gate"}:
            continue
        commands = entry.get("validation_commands", [])
        path = entry.get("path")
        if isinstance(path, str) and "check" in commands:
            pairs.add((path, f"tests/golden/check_{Path(path).stem}.json"))

    return pairs


def cli_golden_test_pairs() -> set[tuple[str, str]]:
    test_source = DIAGNOSTICS_JSON_TEST.read_text(encoding="utf-8")
    body = rust_function_body(test_source, "check_json_matches_golden_payloads")
    pairs = set(CLI_GOLDEN_CASE.findall(body))

    if (
        'current_gate_examples_with_command("check")' in body
        and "check_json_golden_path_for" in body
    ):
        pairs.update(current_gate_check_json_pairs())

    return pairs


def golden_payload(path: str) -> dict[str, object]:
    payload = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssertionError(f"{path}: JSON payload must be an object")
    return payload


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

    def test_explicit_golden_payloads_are_registered_in_cli_golden_test(self) -> None:
        registered_goldens = {golden for _, golden in cli_golden_test_pairs()}
        missing: list[str] = []
        for _, _, golden_paths, _ in diagnostic_rows():
            for path in golden_paths:
                if path not in registered_goldens:
                    missing.append(path)
        for _, golden_paths, _ in non_error_rows():
            for path in golden_paths:
                if path not in registered_goldens:
                    missing.append(path)

        self.assertEqual(missing, [])

    def test_checked_in_check_golden_payloads_are_documented_in_matrix(self) -> None:
        missing = sorted(checked_in_check_golden_paths() - documented_golden_paths())

        self.assertEqual(missing, [])

    def test_matrix_fixture_golden_pairs_are_registered_in_cli_golden_test(self) -> None:
        missing = sorted(documented_payload_pairs() - cli_golden_test_pairs())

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

    def test_matrix_rows_have_machine_checkable_owner_tests(self) -> None:
        missing: list[str] = []
        for code, _, _, owner_tests in diagnostic_rows():
            if not owner_tests:
                missing.append(code)
        for _, golden_paths, owner_tests in non_error_rows():
            if not owner_tests:
                label = ", ".join(golden_paths) or "non-error row"
                missing.append(label)

        self.assertEqual(missing, [])

    def test_non_error_golden_payloads_are_ok_with_empty_diagnostics(self) -> None:
        mismatches: list[str] = []
        for _, golden_paths, _ in non_error_rows():
            for path in golden_paths:
                payload = golden_payload(path)
                if payload.get("ok") is not True:
                    mismatches.append(f"{path}: ok is not true")
                if payload.get("phase") != "check":
                    mismatches.append(f"{path}: phase is not check")
                if payload.get("diagnostics") != []:
                    mismatches.append(f"{path}: diagnostics is not empty")

        self.assertEqual(mismatches, [])

    def test_check_golden_payloads_match_matrix_section_phases(self) -> None:
        parser_rows = diagnostic_rows_in_section("## Parser Diagnostics")
        checker_rows = diagnostic_rows_in_section("## Checker Diagnostics")
        parser_goldens = {path for _, _, golden_paths, _ in parser_rows for path in golden_paths}
        checker_goldens = {path for _, _, golden_paths, _ in checker_rows for path in golden_paths}
        parser_codes = {code for code, _, _, _ in parser_rows}
        non_error_goldens = {
            path for _, golden_paths, _ in non_error_rows() for path in golden_paths
        }
        mismatches: list[str] = []

        for path in sorted(checked_in_check_golden_paths()):
            payload = golden_payload(path)
            diagnostics = payload.get("diagnostics")
            if not isinstance(diagnostics, list):
                mismatches.append(f"{path}: diagnostics is not an array")
                continue

            if payload.get("ok") is True:
                if path not in non_error_goldens:
                    mismatches.append(f"{path}: ok payload is not in Non-Error Payloads")
                if payload.get("phase") != "check":
                    mismatches.append(f"{path}: ok payload phase is not check")
                if diagnostics != []:
                    mismatches.append(f"{path}: ok payload diagnostics is not empty")
                continue

            if not diagnostics:
                mismatches.append(f"{path}: error payload has no diagnostics")
                continue

            first = diagnostics[0]
            if not isinstance(first, dict):
                mismatches.append(f"{path}: first diagnostic is not an object")
                continue

            code = first.get("code")
            phase = payload.get("phase")
            if phase == "parse":
                if not isinstance(code, str) or code not in parser_codes:
                    mismatches.append(f"{path}: parse payload code is not documented as parser")
                if path not in parser_goldens:
                    mismatches.append(f"{path}: parse payload is not in Parser Diagnostics")
            elif phase == "check":
                if isinstance(code, str) and code.startswith("RVL000"):
                    mismatches.append(f"{path}: checker payload uses parser code {code}")
                if path not in checker_goldens:
                    mismatches.append(f"{path}: checker payload is not in Checker Diagnostics")
            else:
                mismatches.append(f"{path}: unsupported phase {phase!r}")

        self.assertEqual(mismatches, [])

    def test_check_golden_error_suffix_matches_payload_phase(self) -> None:
        mismatches: list[str] = []

        for path in sorted(checked_in_check_golden_paths()):
            payload = golden_payload(path)
            name = Path(path).name

            if name.endswith("_parse_error.json"):
                if payload.get("phase") != "parse":
                    mismatches.append(f"{path}: parse-error filename has non-parse phase")
                if payload.get("ok") is not False:
                    mismatches.append(f"{path}: parse-error filename is not an error payload")
            elif name.endswith("_check_error.json"):
                if payload.get("phase") != "check":
                    mismatches.append(f"{path}: check-error filename has non-check phase")
                if payload.get("ok") is not False:
                    mismatches.append(f"{path}: check-error filename is not an error payload")

        self.assertEqual(mismatches, [])

    def test_check_golden_payloads_are_registered_in_only_one_matrix_group(self) -> None:
        duplicates = {
            path: sections
            for path, sections in matrix_golden_path_occurrences().items()
            if path.startswith("tests/golden/check_") and len(sections) > 1
        }

        self.assertEqual(duplicates, {})

    def test_checker_taxonomy_smoke_covers_checker_matrix_codes(self) -> None:
        matrix_codes = {
            code for code, _, _, _ in diagnostic_rows_in_section("## Checker Diagnostics")
        }
        taxonomy_codes = {code for _, code in checker_taxonomy_cases()}

        self.assertEqual(sorted(matrix_codes - taxonomy_codes), [])
        self.assertEqual(sorted(taxonomy_codes - matrix_codes), [])

    def test_checker_taxonomy_smoke_uses_fixed_invalid_fixtures(self) -> None:
        non_invalid_paths: list[str] = []
        missing_paths: list[str] = []
        for path, code in checker_taxonomy_cases():
            if not path.startswith("examples/invalid/"):
                non_invalid_paths.append(f"{code}: {path}")
            if not (ROOT / path).is_file():
                missing_paths.append(f"{code}: {path}")

        self.assertEqual(non_invalid_paths, [])
        self.assertEqual(missing_paths, [])


if __name__ == "__main__":
    unittest.main()
