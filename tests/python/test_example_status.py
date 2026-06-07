import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EXAMPLE_STATUS = ROOT / "examples" / "status.json"
MANIFEST = ROOT / "PROJECT_MANIFEST.json"
MAKEFILE = ROOT / "Makefile"
README = ROOT / "README.md"
PROJECT_STATUS = ROOT / "docs" / "project_status_zh.md"
AST_JSON_SCHEMA = ROOT / "docs" / "ast_json_schema.md"
CLI_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "cli.rs"
DIAGNOSTICS_JSON_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "diagnostics_json.rs"
DIAGNOSTICS_MATRIX = ROOT / "docs" / "diagnostics_coverage_zh.md"
FORMAT_LIB = ROOT / "crates" / "ravel-format" / "src" / "lib.rs"
EMIT_SV_LIB = ROOT / "crates" / "ravel-emit-sv" / "src" / "lib.rs"

ALLOWED_STATUSES = {
    "phase0_mvp_gate",
    "limited_current_gate",
    "advanced_design_target",
}
ALLOWED_VALIDATION_COMMANDS = {
    "ast-json",
    "check",
    "emit-sv",
}
PATH_REF = re.compile(r"\b(examples/[A-Za-z0-9_./-]+\.rvl)")
MAKE_VALIDATE_EXAMPLE_COMMAND = re.compile(
    r"^\s*cargo run -p ravel-cli -- (check|ast-json|emit-sv) (examples/[^ ]+\.rvl)$"
)


def status_payload() -> dict[str, object]:
    payload = json.loads(EXAMPLE_STATUS.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssertionError("examples/status.json must contain an object")
    return payload


def example_entries() -> list[dict[str, object]]:
    entries = status_payload().get("examples")
    if not isinstance(entries, list) or not entries:
        raise AssertionError("examples/status.json must contain a non-empty examples list")
    for entry in entries:
        if not isinstance(entry, dict):
            raise AssertionError("each example entry must be an object")
    return entries


def manifest_limited_gate_examples() -> set[str]:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    texts = payload.get("implemented_but_limited")
    if not isinstance(texts, list):
        raise AssertionError("PROJECT_MANIFEST.json implemented_but_limited must be a list")
    gates: set[str] = set()
    for text in texts:
        if isinstance(text, str):
            gates.update(PATH_REF.findall(text))
    return gates


def status_validation_command_pairs() -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for entry in example_entries():
        path = entry["path"]
        commands = entry["validation_commands"]
        assert isinstance(path, str)
        assert isinstance(commands, list)
        for command in commands:
            assert isinstance(command, str)
            pairs.add((command, path))
    return pairs


def make_validate_example_command_pairs() -> set[tuple[str, str]]:
    pairs: set[tuple[str, str]] = set()
    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        match = MAKE_VALIDATE_EXAMPLE_COMMAND.match(line)
        if match is not None:
            pairs.add((match.group(1), match.group(2)))
    return pairs


def format_golden_for(example_path: str) -> str:
    stem = Path(example_path).stem
    return f"tests/golden/format_{stem}.rvl"


def current_gate_format_golden_paths() -> set[str]:
    goldens: set[str] = set()
    for entry in example_entries():
        status = entry.get("status")
        path = entry.get("path")
        if (
            status in {"phase0_mvp_gate", "limited_current_gate"}
            and isinstance(path, str)
        ):
            goldens.add(format_golden_for(path))
    return goldens


def sv_golden_for(example_path: str) -> str:
    stem = Path(example_path).stem
    return f"tests/golden/{stem}.sv"


def current_gate_sv_golden_paths() -> set[str]:
    goldens: set[str] = set()
    for entry in example_entries():
        status = entry.get("status")
        path = entry.get("path")
        if (
            status in {"phase0_mvp_gate", "limited_current_gate"}
            and isinstance(path, str)
        ):
            goldens.add(sv_golden_for(path))
    return goldens


def ast_json_golden_for(example_path: str) -> str:
    stem = Path(example_path).stem
    return f"tests/golden/ast_{stem}.json"


def typed_ast_json_golden_for(example_path: str) -> str:
    stem = Path(example_path).stem
    return f"tests/golden/typed_ast_{stem}.json"


def current_gate_ast_json_golden_paths() -> set[str]:
    goldens: set[str] = set()
    for entry in example_entries():
        status = entry.get("status")
        path = entry.get("path")
        if (
            status in {"phase0_mvp_gate", "limited_current_gate"}
            and isinstance(path, str)
        ):
            goldens.add(ast_json_golden_for(path))
    return goldens


def check_json_golden_for(example_path: str) -> str:
    stem = Path(example_path).stem
    return f"tests/golden/check_{stem}.json"


def checked_in_sv_golden_paths() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "tests" / "golden").glob("*.sv")
        if path.is_file()
    }


def checked_in_format_golden_paths() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "tests" / "golden").glob("format_*.rvl")
        if path.is_file()
    }


def checked_in_ast_json_golden_paths() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "tests" / "golden").glob("ast_*.json")
        if path.is_file()
    }


def current_gate_entries() -> list[dict[str, object]]:
    return [
        entry
        for entry in example_entries()
        if entry.get("status") in {"phase0_mvp_gate", "limited_current_gate"}
    ]


def typed_ast_module_summaries(payload: dict[str, object]) -> list[dict[str, object]]:
    schema = payload.get("schema")
    if schema == "ravel.typed_ast_summary.v1":
        return [payload]
    if schema == "ravel.typed_ast_compile_unit_summary.v1":
        modules = payload.get("modules")
        if not isinstance(modules, list) or not all(isinstance(item, dict) for item in modules):
            raise AssertionError("compile-unit typed AST golden must contain module summaries")
        return modules
    raise AssertionError(f"unexpected typed AST schema: {schema!r}")


def assert_typed_expr_tree_has_metadata(
    test: unittest.TestCase,
    expr: object,
    context: tuple[object, ...],
) -> None:
    typed_expr_fields = {"kind", "type", "width", "signedness", "constant"}
    test.assertIsInstance(expr, dict, context)
    assert isinstance(expr, dict)
    test.assertTrue(typed_expr_fields.issubset(expr), context)
    children = expr.get("children", [])
    test.assertIsInstance(children, list, context)
    assert isinstance(children, list)
    for child_index, child in enumerate(children):
        assert_typed_expr_tree_has_metadata(test, child, (*context, "children", child_index))


class ExampleStatusTest(unittest.TestCase):
    def test_schema_and_status_vocabulary_are_stable(self) -> None:
        payload = status_payload()

        self.assertEqual(payload.get("schema"), "ravel.examples.status.v1")
        self.assertIn("Top-level examples/*.rvl only", payload.get("scope", ""))
        self.assertIn("examples/invalid/*.rvl", payload.get("scope", ""))
        self.assertEqual(set(payload.get("statuses", {})), ALLOWED_STATUSES)

    def test_validation_command_vocabulary_is_stable(self) -> None:
        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            commands = entry["validation_commands"]
            assert isinstance(path, str)
            assert isinstance(status, str)
            assert isinstance(commands, list)

            self.assertEqual(len(commands), len(set(commands)), path)
            self.assertTrue(set(commands) <= ALLOWED_VALIDATION_COMMANDS, path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertIn("check", commands, path)
            elif status == "advanced_design_target":
                self.assertEqual(commands, [], path)

    def test_all_top_level_examples_are_classified_once(self) -> None:
        expected = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "examples").glob("*.rvl")
            if path.is_file()
        }
        entries = example_entries()
        actual = [entry.get("path") for entry in entries]

        self.assertEqual(len(actual), len(set(actual)))
        self.assertEqual(set(actual), expected)

        for entry in entries:
            path = entry.get("path")
            status = entry.get("status")
            commands = entry.get("validation_commands")

            self.assertIsInstance(path, str)
            assert isinstance(path, str)
            self.assertTrue((ROOT / path).is_file(), path)
            self.assertIn(status, ALLOWED_STATUSES)
            self.assertIsInstance(commands, list)
            self.assertTrue(all(isinstance(command, str) for command in commands))

    def test_limited_gate_status_matches_manifest(self) -> None:
        limited = {
            entry["path"]
            for entry in example_entries()
            if entry.get("status") == "limited_current_gate"
        }

        self.assertEqual(limited, manifest_limited_gate_examples())

    def test_validation_commands_match_make_validate(self) -> None:
        self.assertEqual(
            make_validate_example_command_pairs(),
            status_validation_command_pairs(),
        )

    def test_current_gates_have_non_empty_notes(self) -> None:
        for entry in example_entries():
            notes = entry.get("notes")
            self.assertIsInstance(notes, str)
            assert isinstance(notes, str)
            self.assertTrue(notes.strip())

    def test_status_index_is_discoverable_from_entry_docs(self) -> None:
        for doc_path in [README, PROJECT_STATUS]:
            doc = doc_path.read_text(encoding="utf-8")
            self.assertIn("examples/status.json", doc, doc_path.as_posix())
            self.assertIn("examples/invalid/", doc, doc_path.as_posix())

    def test_current_gates_have_format_golden_coverage(self) -> None:
        cli_test = CLI_TEST.read_text(encoding="utf-8")
        format_lib = FORMAT_LIB.read_text(encoding="utf-8")

        self.assertIn("format_current_gate_examples_match_goldens", cli_test)
        self.assertIn("format_golden_path_for", cli_test)
        self.assertIn("formats_current_gate_examples_from_status", format_lib)
        self.assertIn("format_golden_path_for", format_lib)

        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            assert isinstance(path, str)
            golden = format_golden_for(path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertTrue((ROOT / golden).is_file(), golden)
            elif status == "advanced_design_target":
                self.assertFalse((ROOT / golden).exists(), golden)
                self.assertNotIn(f'include_str!("../../../{golden}")', cli_test)

    def test_checked_in_format_goldens_are_referenced_and_documented(self) -> None:
        format_lib = FORMAT_LIB.read_text(encoding="utf-8")
        tests_readme = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
        dynamic_goldens = current_gate_format_golden_paths()
        has_dynamic_format_test = (
            "formats_current_gate_examples_from_status" in format_lib
            and "format_golden_path_for" in format_lib
        )

        for golden in sorted(checked_in_format_golden_paths()):
            include = f'include_str!("../../../{golden}")'
            self.assertTrue(
                (golden in dynamic_goldens and has_dynamic_format_test)
                or include in format_lib,
                f"{golden} must be referenced by a ravel-format golden test",
            )
            self.assertIn(golden, tests_readme, f"{golden} must be documented")

    def test_current_gates_have_sv_golden_coverage(self) -> None:
        cli_test = CLI_TEST.read_text(encoding="utf-8")

        self.assertIn("emit_sv_current_gate_examples_match_goldens", cli_test)
        self.assertIn("sv_golden_path_for", cli_test)

        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            assert isinstance(path, str)
            golden = sv_golden_for(path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertTrue((ROOT / golden).is_file(), golden)
            elif status == "advanced_design_target":
                self.assertFalse((ROOT / golden).exists(), golden)
                self.assertNotIn(f'include_str!("../../../{golden}")', cli_test)

    def test_current_gates_have_emit_sv_crate_golden_coverage(self) -> None:
        emit_sv_lib = EMIT_SV_LIB.read_text(encoding="utf-8")

        self.assertIn("emits_current_gate_examples_from_status", emit_sv_lib)
        self.assertIn("sv_golden_path_for", emit_sv_lib)

        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            assert isinstance(path, str)
            golden = sv_golden_for(path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertTrue((ROOT / golden).is_file(), golden)
            elif status == "advanced_design_target":
                self.assertNotIn(f'include_str!("../../../{path}")', emit_sv_lib)
                self.assertNotIn(f'include_str!("../../../{golden}")', emit_sv_lib)

    def test_checked_in_sv_goldens_are_referenced_and_documented(self) -> None:
        cli_test = CLI_TEST.read_text(encoding="utf-8")
        emit_sv_lib = EMIT_SV_LIB.read_text(encoding="utf-8")
        tests_readme = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
        dynamic_goldens = current_gate_sv_golden_paths()
        has_dynamic_emit_sv_test = (
            "emits_current_gate_examples_from_status" in emit_sv_lib
            and "sv_golden_path_for" in emit_sv_lib
        )

        for golden in sorted(checked_in_sv_golden_paths()):
            include = f'include_str!("../../../{golden}")'
            self.assertTrue(
                (golden in dynamic_goldens and has_dynamic_emit_sv_test)
                or include in cli_test
                or include in emit_sv_lib,
                f"{golden} must be referenced by a Rust golden test",
            )
            self.assertIn(golden, tests_readme, f"{golden} must be documented")

    def test_current_gates_have_ast_json_golden_coverage(self) -> None:
        cli_test = CLI_TEST.read_text(encoding="utf-8")

        self.assertIn("current_gate_examples()", cli_test)
        self.assertIn("ast_json_golden_path_for", cli_test)

        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            assert isinstance(path, str)
            golden = ast_json_golden_for(path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertTrue((ROOT / golden).is_file(), golden)
            elif status == "advanced_design_target":
                self.assertFalse((ROOT / golden).exists(), golden)
                self.assertNotIn(f'include_str!("../../../{golden}")', cli_test)

    def test_checked_in_ast_json_goldens_are_referenced_and_documented(self) -> None:
        cli_test = CLI_TEST.read_text(encoding="utf-8")
        schema_doc = AST_JSON_SCHEMA.read_text(encoding="utf-8")
        dynamic_goldens = current_gate_ast_json_golden_paths()
        has_dynamic_ast_json_test = (
            "current_gate_examples()" in cli_test
            and "ast_json_golden_path_for" in cli_test
        )

        for golden in sorted(checked_in_ast_json_golden_paths()):
            include_path = re.escape(f"../../../{golden}")
            is_dynamic_current_gate_golden = (
                golden in dynamic_goldens and has_dynamic_ast_json_test
            )
            is_explicitly_included = re.search(
                rf'include_str!\(\s*"{include_path}"\s*\)', cli_test
            )
            self.assertTrue(
                is_dynamic_current_gate_golden or is_explicitly_included,
                f"{golden} must be referenced by a CLI ast-json golden test",
            )
            self.assertIn(golden, schema_doc, f"{golden} must be documented")

    def test_current_gates_have_check_json_ok_golden_coverage(self) -> None:
        diagnostics_test = DIAGNOSTICS_JSON_TEST.read_text(encoding="utf-8")
        matrix = DIAGNOSTICS_MATRIX.read_text(encoding="utf-8")

        self.assertIn('current_gate_examples_with_command("check")', diagnostics_test)
        self.assertIn("check_json_golden_path_for", diagnostics_test)

        for entry in example_entries():
            path = entry["path"]
            status = entry["status"]
            assert isinstance(path, str)
            golden = check_json_golden_for(path)

            if status in {"phase0_mvp_gate", "limited_current_gate"}:
                self.assertTrue((ROOT / golden).is_file(), golden)
                self.assertIn(f"`{path}`", matrix)
                self.assertIn(f"`{golden}`", matrix)
            elif status == "advanced_design_target":
                self.assertFalse((ROOT / golden).exists(), golden)

    def test_current_gate_typed_ast_assignment_exprs_do_not_use_raw_fallback(self) -> None:
        expression_sections = {
            "assignments": ("rhs_expr_kind",),
            "drives": ("lhs_expr_kind", "rhs_expr_kind"),
            "memory_reads": ("addr_expr_kind",),
            "memory_writes": ("addr_expr_kind", "data_expr_kind"),
        }

        for entry in current_gate_entries():
            path = entry["path"]
            assert isinstance(path, str)
            golden = ROOT / typed_ast_json_golden_for(path)
            self.assertTrue(golden.is_file(), golden.as_posix())
            payload = json.loads(golden.read_text(encoding="utf-8"))

            for summary in typed_ast_module_summaries(payload):
                for section, kind_fields in expression_sections.items():
                    items = summary.get(section, [])
                    self.assertIsInstance(items, list, (path, section))
                    for index, item in enumerate(items):
                        self.assertIsInstance(item, dict, (path, section, index))
                        for field in kind_fields:
                            self.assertIn(field, item, (path, section, index, field))
                            value = item[field]
                            self.assertIsInstance(value, str, (path, section, index, field))
                            self.assertNotEqual(value, "Raw", (path, section, index, field))

    def test_current_gate_typed_ast_nodes_include_type_metadata(self) -> None:
        for entry in current_gate_entries():
            path = entry["path"]
            assert isinstance(path, str)
            golden = ROOT / typed_ast_json_golden_for(path)
            payload = json.loads(golden.read_text(encoding="utf-8"))

            for summary in typed_ast_module_summaries(payload):
                self.assertEqual(summary["schema"], "ravel.typed_ast_summary.v1", path)

                for section in ("assignments", "drives"):
                    for index, item in enumerate(summary.get(section, [])):
                        self.assertIn("lhs_type", item, (path, section, index))
                        self.assertIn("rhs_type", item, (path, section, index))
                        self.assertIn("assignment_compatibility", item, (path, section, index))
                        self.assertIn("assignment_policy", item, (path, section, index))
                        self.assertIn(
                            item["assignment_compatibility"],
                            {"compatible", "incompatible", "unknown"},
                            (path, section, index),
                        )
                        assert_typed_expr_tree_has_metadata(
                            self,
                            item["rhs_expr"],
                            (path, section, index, "rhs_expr"),
                        )
                        self.assertIn("span", item, (path, section, index))
                        self.assertIsInstance(item["span"], dict, (path, section, index))
                        for field in ("file", "start", "end", "line", "column"):
                            self.assertIn(field, item["span"], (path, section, index, field))

                for section, expr_fields in {
                    "memory_writes": ("addr_expr", "data_expr", "enable_expr"),
                    "memory_reads": ("addr_expr",),
                    "conditions": ("condition_expr",),
                    "match_subjects": ("subject_expr",),
                    "assertions": ("property_expr",),
                }.items():
                    for index, item in enumerate(summary.get(section, [])):
                        self.assertIn("span", item, (path, section, index))
                        self.assertIsInstance(item["span"], dict, (path, section, index))
                        for span_field in ("file", "start", "end", "line", "column"):
                            self.assertIn(
                                span_field, item["span"], (path, section, index, span_field)
                            )
                        for field in expr_fields:
                            if field in item:
                                assert_typed_expr_tree_has_metadata(
                                    self,
                                    item[field],
                                    (path, section, index, field),
                                )

                param_dependencies = summary.get("param_dependencies", [])
                self.assertIsInstance(param_dependencies, list, path)
                for index, item in enumerate(param_dependencies):
                    self.assertIsInstance(item, dict, (path, index))
                    for field in ("name", "type", "value", "const_value", "depends_on"):
                        self.assertIn(field, item, (path, index, field))
                    self.assertIsInstance(item["depends_on"], list, (path, index))

    def test_sync_fifo_typed_ast_records_param_dependency_graph(self) -> None:
        golden = ROOT / typed_ast_json_golden_for("examples/sync_fifo.rvl")
        payload = json.loads(golden.read_text(encoding="utf-8"))
        summary = typed_ast_module_summaries(payload)[0]

        params = {
            item["name"]: item
            for item in summary.get("param_dependencies", [])
            if isinstance(item, dict)
        }

        self.assertEqual(params["BASE_DEPTH"]["depends_on"], [])
        self.assertEqual(params["BASE_DEPTH"]["const_value"], 4)
        self.assertEqual(params["DEPTH"]["depends_on"], ["BASE_DEPTH"])
        self.assertEqual(params["DEPTH"]["const_value"], 4)

    def test_param_fifo_depth_typed_ast_records_param_dependency_graph(self) -> None:
        golden = ROOT / typed_ast_json_golden_for("examples/param_fifo_depth.rvl")
        payload = json.loads(golden.read_text(encoding="utf-8"))
        summary = typed_ast_module_summaries(payload)[0]

        params = {
            item["name"]: item
            for item in summary.get("param_dependencies", [])
            if isinstance(item, dict)
        }

        self.assertEqual(params["DATA_W"]["depends_on"], [])
        self.assertEqual(params["DATA_W"]["const_value"], 32)
        self.assertEqual(params["BASE_DEPTH"]["depends_on"], [])
        self.assertEqual(params["BASE_DEPTH"]["const_value"], 4)
        self.assertEqual(params["DEPTH"]["depends_on"], ["BASE_DEPTH"])
        self.assertEqual(params["DEPTH"]["const_value"], 4)
        self.assertEqual(params["ADDR_W"]["depends_on"], ["DEPTH"])
        self.assertEqual(params["ADDR_W"]["const_value"], 2)
        self.assertEqual(params["COUNT_W"]["depends_on"], ["ADDR_W"])
        self.assertEqual(params["COUNT_W"]["const_value"], 3)


if __name__ == "__main__":
    unittest.main()
