import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "PROJECT_MANIFEST.json"
CLI_TEST = ROOT / "crates" / "ravel-cli" / "tests" / "cli.rs"
MAKEFILE = ROOT / "Makefile"
PATH_REF = re.compile(r"\b((?:docs|examples)/[A-Za-z0-9_./-]+)")
EXPECTED_LIMITED_GATE_EXAMPLES = {
    "examples/saturating_add.rvl",
    "examples/ready_valid_pass.rvl",
    "examples/ready_valid_fire.rvl",
    "examples/ready_valid_when.rvl",
    "examples/seq_when_else.rvl",
    "examples/seq_when_else_memory.rvl",
    "examples/seq_else_if.rvl",
    "examples/nested_seq_when.rvl",
    "examples/deep_nested_seq_when.rvl",
    "examples/nested_sync_memory.rvl",
    "examples/fsm_minimal.rvl",
    "examples/fsm_memory.rvl",
    "examples/fsm_memory_guarded.rvl",
    "examples/guarded_sync_memory.rvl",
    "examples/single_port_mem.rvl",
    "examples/edge_detect.rvl",
    "examples/pulse_stretch.rvl",
    "examples/simple_adder.rvl",
    "examples/single_port_read.rvl",
    "examples/fsm_3state.rvl",
    "examples/fsm_traffic.rvl",
}


def manifest() -> dict[str, object]:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssertionError("PROJECT_MANIFEST.json must contain an object")
    return payload


def string_list(payload: dict[str, object], field: str) -> list[str]:
    values = payload.get(field)
    if not isinstance(values, list) or not values:
        raise AssertionError(f"{field} must be a non-empty list")
    if not all(isinstance(value, str) and value.strip() for value in values):
        raise AssertionError(f"{field} must contain non-empty strings")
    return values


def all_manifest_strings(payload: object) -> list[str]:
    if isinstance(payload, str):
        return [payload]
    if isinstance(payload, list):
        strings: list[str] = []
        for item in payload:
            strings.extend(all_manifest_strings(item))
        return strings
    if isinstance(payload, dict):
        strings: list[str] = []
        for value in payload.values():
            strings.extend(all_manifest_strings(value))
        return strings
    return []


def manifest_limited_gate_examples() -> set[str]:
    gates: set[str] = set()
    for text in string_list(manifest(), "implemented_but_limited"):
        gates.update(
            path
            for path in PATH_REF.findall(text)
            if path.startswith("examples/") and path.endswith(".rvl")
        )
    return gates


class ProjectManifestTest(unittest.TestCase):
    def test_required_identity_fields_are_stable(self) -> None:
        payload = manifest()

        self.assertEqual(payload.get("project"), "RavelHDL")
        self.assertEqual(payload.get("compiler"), "ravelc")
        self.assertEqual(payload.get("cli"), "ravel")
        self.assertEqual(payload.get("extension"), ".rvl")
        self.assertEqual(payload.get("repo"), "ravel-hdl")

    def test_required_scope_lists_are_present(self) -> None:
        payload = manifest()

        self.assertGreaterEqual(len(string_list(payload, "compiler_mvp")), 5)
        self.assertGreaterEqual(len(string_list(payload, "implemented_but_limited")), 3)
        self.assertGreaterEqual(len(string_list(payload, "important_limitations")), 3)
        self.assertGreaterEqual(len(string_list(payload, "phase0_scope_source")), 2)

    def test_development_baseline_names_docker_validate_gate(self) -> None:
        payload = manifest()
        baseline = payload.get("development_baseline")

        self.assertIsInstance(baseline, dict)
        assert isinstance(baseline, dict)
        self.assertIn("Windows", baseline.get("host", ""))
        self.assertIn("Ubuntu 24.04", baseline.get("container", ""))
        self.assertEqual(baseline.get("phase0_gate"), "make validate")

    def test_phase0_scope_sources_reference_existing_authorities(self) -> None:
        payload = manifest()
        sources = string_list(payload, "phase0_scope_source")

        self.assertTrue(any(source.startswith("PROJECT_MANIFEST.json") for source in sources))
        self.assertTrue(
            any(source.startswith("docs/04_implementation_plan_rust_zh.md") for source in sources)
        )
        for source in sources:
            path = source.split()[0]
            if path.endswith(".json") or path.endswith(".md"):
                self.assertTrue((ROOT / path).is_file(), path)

    def test_manifest_path_references_exist(self) -> None:
        payload = manifest()
        missing: list[str] = []
        for text in all_manifest_strings(payload):
            for path in PATH_REF.findall(text):
                if not (ROOT / path).is_file():
                    missing.append(path)

        self.assertEqual(sorted(set(missing)), [])

    def test_limited_gate_examples_are_present(self) -> None:
        gates = manifest_limited_gate_examples()

        self.assertTrue(EXPECTED_LIMITED_GATE_EXAMPLES.issubset(gates))
        for gate in sorted(gates):
            self.assertTrue((ROOT / gate).is_file(), gate)

    def test_limited_gate_examples_have_cli_sv_golden_tests(self) -> None:
        cli_test_source = CLI_TEST.read_text(encoding="utf-8")

        self.assertIn("emit_sv_current_gate_examples_match_goldens", cli_test_source)
        self.assertIn("sv_golden_path_for", cli_test_source)

        for gate in sorted(manifest_limited_gate_examples()):
            stem = Path(gate).stem
            golden = f"tests/golden/{stem}.sv"

            self.assertTrue((ROOT / golden).is_file(), golden)

    def test_limited_gate_examples_are_in_make_validate(self) -> None:
        makefile = MAKEFILE.read_text(encoding="utf-8")

        for gate in sorted(manifest_limited_gate_examples()):
            self.assertIn(f"cargo run -p ravel-cli -- check {gate}", makefile)
            self.assertIn(f"cargo run -p ravel-cli -- emit-sv {gate}", makefile)

    def test_advanced_targets_remain_limited_by_manifest(self) -> None:
        limitations = "\n".join(string_list(manifest(), "important_limitations"))

        self.assertIn("design targets", limitations)
        self.assertIn("not fully implemented", limitations)
        self.assertIn("CIRCT/MLIR", limitations)


if __name__ == "__main__":
    unittest.main()
