import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CI_WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"


class CiWorkflowTest(unittest.TestCase):
    def test_ci_runs_single_validate_entrypoint(self) -> None:
        workflow = CI_WORKFLOW.read_text(encoding="utf-8")

        self.assertIn("uses: actions/checkout@v4", workflow)
        self.assertIn("uses: dtolnay/rust-toolchain@stable", workflow)
        self.assertIn("curl -LsSf https://astral.sh/uv/install.sh | sh", workflow)
        self.assertIn('echo "$HOME/.local/bin" >> "$GITHUB_PATH"', workflow)
        self.assertIn("run: make validate", workflow)

        self.assertIn("workflow_dispatch:", workflow)
        self.assertIn("schedule:", workflow)
        self.assertIn("run: make docker-release-check", workflow)
        self.assertIn("uses: actions/upload-artifact@v4", workflow)
        self.assertIn("build/evidence/", workflow)
    def test_phase0_ci_does_not_install_future_toolchains(self) -> None:
        workflow = CI_WORKFLOW.read_text(encoding="utf-8").lower()

        for forbidden in ["verilator", "iverilog", "yosys", "firtool", "circt-opt", "mlir"]:
            self.assertNotIn(forbidden, workflow)


if __name__ == "__main__":
    unittest.main()
