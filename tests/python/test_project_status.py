import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
STATUS_DOC = ROOT / "docs" / "project_status_zh.md"
DOCS_DIR = ROOT / "docs"
PHASE6_ENTRY = ROOT / "docs" / "phase6_entry_criteria_zh.md"
PROJECT_MANIFEST = ROOT / "PROJECT_MANIFEST.json"
RUST_PLAN = ROOT / "docs" / "04_implementation_plan_rust_zh.md"
EXAMPLE_STATUS = ROOT / "examples" / "status.json"
EXAMPLE_ENTRIES = json.loads(EXAMPLE_STATUS.read_text(encoding="utf-8"))["examples"]

CURRENT_GATE_EXAMPLES = {
    entry["path"]
    for entry in EXAMPLE_ENTRIES
    if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
}

ADVANCED_TARGET_EXAMPLES = {
    entry["path"]
    for entry in EXAMPLE_ENTRIES
    if entry["status"] == "advanced_design_target"
}

CURRENT_FORMAT_GOLDENS = {
    f"tests/golden/format_{Path(example).stem}.rvl" for example in CURRENT_GATE_EXAMPLES
} | {"tests/golden/format_limited_wire_comb_assert.rvl"}


def status_doc() -> str:
    return STATUS_DOC.read_text(encoding="utf-8")


def section(markdown: str, title: str) -> str:
    pattern = re.compile(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)
    match = pattern.search(markdown)
    if match is None:
        raise AssertionError(f"missing section: {title}")
    return match.group(1)


class ProjectStatusDocTest(unittest.TestCase):
    def test_phase0_scope_authorities_are_named(self) -> None:
        doc = status_doc()
        phase0 = section(doc, "Phase 0 / v0.1 MVP 冻结范围")

        self.assertIn("PROJECT_MANIFEST.json", phase0)
        self.assertIn("docs/04_implementation_plan_rust_zh.md", phase0)
        self.assertTrue(PROJECT_MANIFEST.is_file())
        self.assertTrue(RUST_PLAN.is_file())

    def test_current_gate_examples_are_documented(self) -> None:
        doc = status_doc()
        validation = section(doc, "Validation Commands")

        for example in sorted(CURRENT_GATE_EXAMPLES):
            self.assertTrue((ROOT / example).is_file(), example)
            self.assertIn(example, doc)
            if example != "examples/counter.rvl":
                self.assertIn(f"cargo run -p ravel-cli -- check {example}", validation)
                self.assertIn(f"cargo run -p ravel-cli -- emit-sv {example}", validation)

    def test_advanced_examples_remain_unsupported_targets(self) -> None:
        doc = status_doc()
        unsupported = section(doc, "当前不支持能力")
        roadmap = section(doc, "Phase 1-3 近期路线图")
        readiness = section(doc, "Open-Source Readiness Checklist")

        self.assertIn("设计目标", unsupported)
        self.assertIn("不代表", unsupported)
        self.assertIn("不作为当前 pass gate", readiness)

        for example in sorted(ADVANCED_TARGET_EXAMPLES):
            self.assertTrue((ROOT / example).is_file(), example)
            self.assertIn(example, doc)

        self.assertIn("ready/valid pipeline", unsupported)
        self.assertIn("FIFO", unsupported)
        self.assertIn("memory accumulator", unsupported)
        self.assertIn("FSM", unsupported)
        self.assertIn("advanced examples 自动毕业", roadmap)

    def test_docker_windows_baseline_is_documented(self) -> None:
        doc = status_doc()
        docker = section(doc, "Docker Ubuntu 24.04 开发方式")
        windows = section(doc, "Windows 宿主机推荐流程")

        for token in ["Ubuntu 24.04", "Rust stable", "Python 3", "uv", "make validate"]:
            self.assertIn(token, docker)

        self.assertIn("Host commands", docker)
        self.assertIn("Container commands", docker)
        self.assertIn("Docker Desktop", windows)
        self.assertIn("docker run ... make validate", windows)
        self.assertIn("VALIDATION.md", windows)

    def test_phase0_excludes_external_toolchain_gates(self) -> None:
        doc = status_doc()
        unsupported = section(doc, "当前不支持能力")
        phase0 = section(doc, "Phase 0 / v0.1 MVP 冻结范围")
        docker = section(doc, "Docker Ubuntu 24.04 开发方式")
        validation = section(doc, "Validation Commands")

        for tool in ["CIRCT/MLIR", "Verilator", "Yosys"]:
            self.assertIn(tool, unsupported)
            self.assertIn(tool, phase0)
            self.assertIn(tool, docker)

        not_gate = validation.split("当前不作为 gate：", maxsplit=1)[1]
        for command in ["verilator --version", "yosys -V", "firtool --version"]:
            self.assertIn(command, not_gate)

    def test_llm_provider_placeholder_schema_is_documented(self) -> None:
        doc = status_doc()
        docker = section(doc, "Docker Ubuntu 24.04 开发方式")
        benchmark = section(doc, "Benchmark / Evaluation Scale")

        self.assertIn("config/llm_provider.example.toml", docker)
        self.assertIn("config/llm_provider.toml", docker)
        self.assertIn("base_url", docker)
        self.assertIn("model", docker)
        self.assertIn("api_key", docker)
        self.assertIn("脱敏", docker)
        self.assertIn("不调用 EDA 工具或模型 API", benchmark)
        self.assertTrue((ROOT / "config" / "llm_provider.example.toml").is_file())

    def test_formatter_coverage_matches_current_status(self) -> None:
        doc = status_doc()
        current = section(doc, "当前支持能力")
        readiness = section(doc, "Open-Source Readiness Checklist")

        self.assertIn("current limited gate examples", current)
        self.assertIn("stdout preview", current)
        self.assertIn("不写回文件", current)
        self.assertIn("current limited gate stdout goldens", readiness)
        self.assertIn("idempotence round-trip tests", readiness)

        for golden in sorted(CURRENT_FORMAT_GOLDENS):
            self.assertTrue((ROOT / golden).is_file(), golden)
            self.assertIn(golden, readiness)

    def test_docs_use_real_project_status_path(self) -> None:
        for path in sorted(DOCS_DIR.glob("*.md")):
            self.assertNotIn("docs/status", path.read_text(encoding="utf-8"), path)

    def test_phase6_entry_criteria_uses_status_index(self) -> None:
        doc = PHASE6_ENTRY.read_text(encoding="utf-8")

        self.assertIn("docs/project_status_zh.md", doc)
        self.assertIn("examples/status.json", doc)
        self.assertIn("design targets", doc)

        for example in sorted(ADVANCED_TARGET_EXAMPLES):
            self.assertIn(example, doc)


if __name__ == "__main__":
    unittest.main()
