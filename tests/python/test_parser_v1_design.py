import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DESIGN_DOC = ROOT / "docs" / "parser_v1_design_zh.md"


class ParserV1DesignDocTest(unittest.TestCase):
    def setUp(self) -> None:
        self.doc = DESIGN_DOC.read_text(encoding="utf-8")

    def test_design_doc_names_truth_sources(self) -> None:
        for token in (
            "examples/status.json",
            "grammar/ravel_core.ebnf",
            "grammar/canonical_profile.md",
            "docs/v0_4_semantic_boundary_zh.md",
        ):
            self.assertIn(token, self.doc)

    def test_supported_and_reserved_subsets_are_explicit(self) -> None:
        for token in (
            "Supported Grammar Subset",
            "Reserved Grammar",
            "property",
            "qor",
            "tune",
            "pipeline",
            "expression-level memory reads",
            "stable diagnostics",
        ):
            self.assertIn(token, self.doc)

    def test_grammar_to_parser_mapping_is_explicit(self) -> None:
        for token in (
            "Grammar-to-parser test mapping",
            "examples/seq_when_else.rvl",
            "examples/guarded_sync_memory.rvl",
            "examples/ready_valid_pass.rvl",
            "examples/invalid/unsupported_pipeline_block.rvl",
            "tests.python.test_parser_v1_current_gates",
            "make expression-support-matrix",
        ):
            self.assertIn(token, self.doc)

    def test_parser_technology_is_chumsky(self) -> None:
        self.assertIn("Decision: use `chumsky`", self.doc)
        self.assertIn('version = "1.0.0-alpha.8"', self.doc)
        self.assertIn('features = ["std"]', self.doc)
        self.assertIn("parse_module_header_v1", self.doc)
        self.assertIn("parse_expr_v1", self.doc)
        self.assertIn("chumsky tokenization", self.doc)
        self.assertIn("Token { kind, text, span }", self.doc)
        self.assertIn("parse-tree-json", self.doc)
        self.assertIn("ravel.parser_v1_block_tree.v1", self.doc)
        self.assertIn("missing brace", self.doc)
        self.assertIn("unexpected token", self.doc)
        self.assertIn("multiline expression", self.doc)

    def test_differential_and_migration_policy_are_locked(self) -> None:
        for token in (
            "parse_module_legacy",
            "Differential Parser Tests",
            "tests/golden/ast_*.json",
            "AST Schema Migration Policy",
            "schema version bump",
            "migration table",
        ):
            self.assertIn(token, self.doc)


if __name__ == "__main__":
    unittest.main()
