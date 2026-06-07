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

        for tool in ["CIRCT/MLIR", "Yosys"]:
            self.assertIn(tool, unsupported)
            self.assertIn(tool, phase0)
            self.assertIn(tool, docker)

        not_gate = validation.split("当前不作为 gate：", maxsplit=1)[1]
        for command in ["yosys -V", "firtool --version"]:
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
        self.assertIn("不调用 EDA 工具", benchmark)
        self.assertIn("no-model local compiler checks", benchmark)
        self.assertIn("live LLM repair", docker)
        self.assertIn("--repair", docker)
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


class DocCodeConsistencyTest(unittest.TestCase):
    """Prevent drift: docs must not claim features are skeleton/future
    when the implementation already provides them."""

    # ── stale-phrase denylist ────────────────────────────────────────

    # Documents that MUST stay up-to-date (canonical status docs).
    CANONICAL_DOCS = [
        "docs/project_status_zh.md",
        "PROJECT_MANIFEST.json",
        "README.md",
    ]

    # Backlog/planning docs that describe historical state — stale phrases
    # in these are acceptable because they capture the plan at the time.
    BACKLOG_DOCS = {
        "docs/issue_backlog_zh.md",
        "docs/phase4_backlog_zh.md",
        "docs/phase6_entry_criteria_zh.md",
        "docs/phase7_control_flow_backlog_zh.md",
        "docs/phase8_protocol_memory_backlog_zh.md",
        "docs/arbiter_fsm_slice_plan_zh.md",
        "docs/ready_valid_fifo_slice_plan_zh.md",
        "docs/memory_method_call_slice_plan_zh.md",
        "docs/seq_control_flow_semantics_zh.md",
        "docs/09_migration_from_python_to_rust_zh.md",
    }

    def _read_canonical_docs(self) -> str:
        texts = []
        for path in self.CANONICAL_DOCS:
            p = ROOT / path
            if p.is_file():
                texts.append(p.read_text(encoding="utf-8"))
        return "\n".join(texts)

    # ── Stale-phrase detection ───────────────────────────────────────

    def test_canonical_docs_do_not_claim_assert_is_comment_skeleton(self) -> None:
        """'assert 只是 parser/comment skeleton' (et al.) is now stale:
        SVA immediate assertion lowering has been implemented."""
        stale_phrases = [
            "assert skeleton exists but the v0.1 SystemVerilog emitter preserves assertions as comments only",  # PROJECT_MANIFEST
            "assert 目前只是 parser/AST skeleton",
            "assert 保持 parser/comment skeleton",
            "assert 是 parser/comment skeleton",
        ]
        text = self._read_canonical_docs()
        for phrase in stale_phrases:
            self.assertNotIn(
                phrase, text,
                f"stale assertion claim in canonical docs: {phrase!r}"
            )

    def test_canonical_docs_do_not_claim_repair_is_no_model_only(self) -> None:
        """Live LLM repair via --repair now exists."""
        stale_phrases = [
            "不调用模型 API",
            "without a model API",
            "harness 只支持解析并脱敏打印，不调用模型 API",
        ]
        text = self._read_canonical_docs()
        for phrase in stale_phrases:
            self.assertNotIn(
                phrase, text,
                f"stale repair claim in canonical docs: {phrase!r}"
            )

    def test_canonical_docs_do_not_claim_ravel_ir_is_placeholder(self) -> None:
        """ravel-ir now has IntentId, TraceMap, and stream flattening."""
        stale_phrases = [
            "desugaring/canonical IR placeholder",
            "ravel-ir/                  desugaring/canonical IR placeholder",
        ]
        text = self._read_canonical_docs()
        for phrase in stale_phrases:
            self.assertNotIn(
                phrase, text,
                f"stale ravel-ir claim in canonical docs: {phrase!r}"
            )

    # ── Positive checks: docs claim X → code has X ────────────────────

    def test_sva_lowering_code_exists_if_docs_claim_it(self) -> None:
        """If docs say SVA lowering exists, ravel-emit-sv must emit it."""
        emit_src = (ROOT / "crates" / "ravel-emit-sv" / "src" / "lib.rs").read_text(encoding="utf-8")
        self.assertIn("assert", emit_src.lower())
        # Verify the SVA emission path exists (not just comment fallback)
        self.assertIn("property_expr", emit_src)

    def test_trace_map_code_exists_if_docs_claim_it(self) -> None:
        """If docs mention TraceMap/IntentId, ravel-ir must have it."""
        ir_src = (ROOT / "crates" / "ravel-ir" / "src" / "lib.rs").read_text(encoding="utf-8")
        self.assertIn("TraceMap", ir_src)
        self.assertIn("IntentId", ir_src)
        self.assertIn("canonicalize", ir_src)

    def test_live_repair_code_exists_if_docs_claim_it(self) -> None:
        """If docs mention --repair, the script must implement it."""
        repair_src = (ROOT / "scripts" / "llm_repair_loop.py").read_text(encoding="utf-8")
        self.assertIn("--repair", repair_src)
        self.assertIn("def call_model", repair_src)
        self.assertIn("chat/completions", repair_src)

    def test_synthesis_feedback_prompt_plumbing_is_documented_and_implemented(self) -> None:
        status = status_doc()
        benchmark_plan = (ROOT / "benchmarks" / "benchmark_plan.md").read_text(encoding="utf-8")
        repair_src = (ROOT / "scripts" / "llm_repair_loop.py").read_text(encoding="utf-8")

        self.assertIn("synthesis_feedback", status)
        self.assertIn("QoR metrics", benchmark_plan)
        self.assertIn("def compact_synthesis_feedback", repair_src)
        self.assertIn("Synthesis/QoR feedback JSON", repair_src)

    def test_diagnostics_feedback_compression_is_documented_and_implemented(self) -> None:
        status = status_doc()
        benchmark_protocol = (ROOT / "docs" / "benchmark_protocol_v1_zh.md").read_text(encoding="utf-8")
        repair_src = (ROOT / "scripts" / "llm_repair_loop.py").read_text(encoding="utf-8")

        self.assertIn(
            "压缩 diagnostics / trace-localized / verification / synthesis feedback",
            status,
        )
        self.assertIn("ravel.diagnostics_feedback_compact.v1", benchmark_protocol)
        self.assertIn("def compact_diagnostics_feedback", repair_src)
        self.assertIn("Diagnostics feedback JSON", repair_src)

    def test_trace_feedback_prompt_plumbing_is_documented_and_implemented(self) -> None:
        status = status_doc()
        benchmark_protocol = (ROOT / "docs" / "benchmark_protocol_v1_zh.md").read_text(encoding="utf-8")
        benchmark_plan = (ROOT / "benchmarks" / "benchmark_plan.md").read_text(encoding="utf-8")
        repair_src = (ROOT / "scripts" / "llm_repair_loop.py").read_text(encoding="utf-8")

        self.assertIn("trace_feedback", status)
        self.assertIn("ravel.trace_feedback_compact.v1", benchmark_protocol)
        self.assertIn("trace-localized repair experiments", benchmark_plan)
        self.assertIn("def compact_trace_feedback", repair_src)
        self.assertIn("Trace-localized feedback JSON", repair_src)

    def test_verification_feedback_prompt_plumbing_is_documented_and_implemented(self) -> None:
        status = status_doc()
        benchmark_protocol = (ROOT / "docs" / "benchmark_protocol_v1_zh.md").read_text(encoding="utf-8")
        benchmark_plan = (ROOT / "benchmarks" / "benchmark_plan.md").read_text(encoding="utf-8")
        repair_src = (ROOT / "scripts" / "llm_repair_loop.py").read_text(encoding="utf-8")

        self.assertIn("verification_feedback", status)
        self.assertIn("ravel.verification_feedback_compact.v1", benchmark_protocol)
        self.assertIn("runner feedback plumbing", benchmark_plan)
        self.assertIn("def compact_verification_feedback", repair_src)
        self.assertIn("Verification feedback JSON", repair_src)

    def test_docker_sv_lint_tools_status_is_consistent(self) -> None:
        """P0-1: docs/project_status_zh.md must not claim Docker lacks Icarus/Verilator."""
        doc = status_doc()
        # Must NOT say Verilator/Icarus are absent from Docker
        self.assertNotIn("容器不包含", doc[doc.find("Icarus"):doc.find("Icarus") + 80]
            if "Icarus" in doc else "")
        # Must mention optional evidence gate
        self.assertIn("可选 evidence gate", doc)
        self.assertIn("make docker-sv-lint", doc)
        # Must not list iverilog/verilator in "当前不作为 gate" alongside yosys/firtool/circt
        not_gate_section = doc[doc.find("当前不作为 gate"):]
        self.assertNotIn("verilator", not_gate_section.lower())
        self.assertNotIn("iverilog", not_gate_section.lower())


class ToolchainStatusDriftTest(unittest.TestCase):
    """P0-1: Cross-document toolchain status consistency tests."""

    def test_all_docs_agree_iverilog_verilator_are_optional(self) -> None:
        """Dockerfile, TOOLCHAIN.md, VALIDATION.md, project_status_zh.md all agree."""
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8").lower()
        toolchain = (ROOT / "TOOLCHAIN.md").read_text(encoding="utf-8").lower()
        validation = (ROOT / "VALIDATION.md").read_text(encoding="utf-8").lower()
        status = status_doc().lower()

        # All must reference iverilog or verilator as available
        for name, doc in [("Dockerfile", dockerfile), ("TOOLCHAIN.md", toolchain),
                          ("VALIDATION.md", validation), ("project_status_zh.md", status)]:
            self.assertTrue("iverilog" in doc or "verilator" in doc,
                f"{name} should reference iverilog or verilator")

        # project_status_zh.md must not put verilator/iverilog in "容器不包含"
        if "容器不包含" in status:
            after_header = status[status.find("容器不包含"):status.find("容器不包含") + 300]
            self.assertNotIn("verilator", after_header,
                "project_status_zh.md: verilator should not be in '容器不包含'")
            self.assertNotIn("iverilog", after_header,
                "project_status_zh.md: iverilog should not be in '容器不包含'")


if __name__ == "__main__":
    unittest.main()
