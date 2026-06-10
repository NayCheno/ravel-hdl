import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
MANIFEST = ROOT / "PROJECT_MANIFEST.json"
EXAMPLE_STATUS = ROOT / "examples" / "status.json"
EXAMPLE_ENTRIES = json.loads(EXAMPLE_STATUS.read_text(encoding="utf-8"))["examples"]

LIMITED_GATE_EXAMPLES = {
    entry["path"]
    for entry in EXAMPLE_ENTRIES
    if entry["status"] == "limited_current_gate"
}

ADVANCED_TARGETS = {
    Path(entry["path"]).name
    for entry in EXAMPLE_ENTRIES
    if entry["status"] == "advanced_design_target"
}


def readme() -> str:
    return README.read_text(encoding="utf-8")


def manifest() -> dict[str, object]:
    payload = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise AssertionError("PROJECT_MANIFEST.json must contain an object")
    return payload


class ReadmeStatusTest(unittest.TestCase):
    def test_identity_block_matches_manifest(self) -> None:
        doc = readme()
        payload = manifest()

        self.assertIn(f"Project:   {payload['project']}", doc)
        self.assertIn(f"Compiler:  {payload['compiler']}", doc)
        self.assertIn(f"CLI:       {payload['cli']}", doc)
        self.assertIn(f"Extension: {payload['extension']}", doc)
        self.assertIn(f"Repo:      {payload['repo']}", doc)

    def test_quick_start_uses_phase0_entrypoints(self) -> None:
        doc = readme()

        self.assertIn("cargo run -p ravel-cli -- check examples/counter.rvl", doc)
        self.assertIn("cargo run -p ravel-cli -- emit-sv examples/counter.rvl", doc)
        self.assertIn("cargo run -p ravel-cli -- ast-json examples/counter.rvl", doc)
        self.assertIn("cargo run -p ravel-cli -- format examples/counter.rvl", doc)
        self.assertIn("cargo run -p ravel-cli --bin ravel -- check examples/counter.rvl", doc)
        self.assertIn("cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl", doc)

    def test_windows_docker_baseline_is_the_recommended_path(self) -> None:
        doc = readme()

        self.assertIn("Docker Desktop", doc)
        self.assertIn("Ubuntu 24.04", doc)
        self.assertIn("docker build -t ravel-hdl-dev:ubuntu24.04 .", doc)
        self.assertIn(
            'docker run --rm -v "${PWD}:/workspace" -w /workspace '
            "ravel-hdl-dev:ubuntu24.04 make validate",
            doc,
        )

    def test_limited_gates_and_advanced_targets_are_distinguished(self) -> None:
        doc = readme()

        self.assertIn("examples/counter.rvl", doc)
        for example in sorted(LIMITED_GATE_EXAMPLES):
            self.assertTrue((ROOT / example).is_file(), example)
            self.assertIn(example, doc)

        for target in sorted(ADVANCED_TARGETS):
            self.assertIn(target, doc)

        self.assertIn("limited ready/valid passthrough gate", doc)
        self.assertIn(".fire` RHS helper only", doc)
        self.assertIn("nested sequential `when` ordinary register assignment", doc)
        self.assertIn("core-style sync memory read/write", doc)
        self.assertIn("limited single-port sync memory gate", doc)
        self.assertIn("minimal enum-state FSM gate", doc)
        self.assertIn("operations inside match branches", doc)
        self.assertIn("language-design targets", doc)
        self.assertIn("not yet fully", doc)

    def test_current_status_links_to_authoritative_docs(self) -> None:
        doc = readme()

        self.assertIn("PROJECT_MANIFEST.json", doc)
        self.assertIn("docs/04_implementation_plan_rust_zh.md", doc)
        self.assertIn("docs/project_status_zh.md", doc)
        self.assertIn("make validate", doc)
        self.assertIn("CIRCT/MLIR = staged backend target, not a day-one blocker", doc)

    def test_artifact_evaluation_guide_names_outputs_and_limits(self) -> None:
        doc = readme()

        self.assertIn("## Artifact Evaluation", doc)
        self.assertIn("make docker-release-check", doc)
        self.assertIn("make docker-artifact", doc)
        self.assertIn("make docker-release-evidence", doc)
        self.assertIn("build/release_artifacts/MANIFEST.json", doc)
        self.assertIn("build/evidence/docker_release_evidence_summary.json", doc)
        self.assertIn("pinned Docker base digest", doc)
        self.assertIn("make paper-tables", doc)
        self.assertIn("make paper-figures", doc)
        self.assertIn("make benchmark-artifacts", doc)
        self.assertIn("build/evidence/iverilog.jsonl", doc)
        self.assertIn("build/evidence/verilator.jsonl", doc)
        self.assertIn("build/evidence/sim_smoke.jsonl", doc)
        self.assertIn("build/evidence/protocol/", doc)
        self.assertIn("build/paper/", doc)
        self.assertIn("build/benchmarks/", doc)
        self.assertIn("substitute for completed live LLM", doc)


if __name__ == "__main__":
    unittest.main()
