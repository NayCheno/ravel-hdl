import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TOOLCHAIN = ROOT / "TOOLCHAIN.md"
DOCKERFILE = ROOT / "Dockerfile"
MAKEFILE = ROOT / "Makefile"
GITIGNORE = ROOT / ".gitignore"
DOCKERIGNORE = ROOT / ".dockerignore"
PROVIDER_EXAMPLE = ROOT / "config" / "llm_provider.example.toml"

REQUIRED_DOCKER_PACKAGES = {
    "build-essential",
    "pkg-config",
    "curl",
    "git",
    "ca-certificates",
    "make",
    "nodejs",
}
OPTIONAL_FUTURE_COMMANDS = {
    "verilator --version",
    "iverilog -V",
    "yosys -V",
    "firtool --version",
    "circt-opt --version",
}


def toolchain_doc() -> str:
    return TOOLCHAIN.read_text(encoding="utf-8")


def fenced_block_after(markdown: str, heading: str) -> list[str]:
    pattern = re.compile(
        rf"{re.escape(heading)}\n\n```[^\n]*\n(.*?)\n```",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(markdown)
    if match is None:
        raise AssertionError(f"missing fenced block after: {heading}")
    return [line.strip() for line in match.group(1).splitlines() if line.strip()]


class ToolchainDocTest(unittest.TestCase):
    def test_docker_host_and_container_commands_match_stable_entrypoints(self) -> None:
        doc = toolchain_doc()

        self.assertEqual(
            fenced_block_after(doc, "Host commands, Windows PowerShell:"),
            [
                "docker build -t ravel-hdl-dev:ubuntu24.04 .",
                'docker run --rm -v "${PWD}:/workspace" -w /workspace '
                "ravel-hdl-dev:ubuntu24.04 make validate",
            ],
        )
        self.assertEqual(
            fenced_block_after(doc, "Host commands, Make available:"),
            ["make docker-build", "make docker-build-yosys", "make docker-validate"],
        )
        self.assertEqual(fenced_block_after(doc, "Container commands:"), ["make validate"])

        makefile = MAKEFILE.read_text(encoding="utf-8")
        self.assertIn("docker-build:", makefile)
        self.assertIn("docker-build-yosys:", makefile)
        self.assertIn("docker-validate:", makefile)
        self.assertIn("make validate", makefile)
        self.assertNotRegex(
            makefile,
            r"docker-validate:.*docker-build-yosys",
            "default docker validation must not depend on the optional Yosys image",
        )

    def test_docker_install_baseline_matches_dockerfile(self) -> None:
        doc = toolchain_doc()
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")

        self.assertIn("Ubuntu 24.04", doc)
        self.assertRegex(dockerfile, r"FROM ubuntu:24\.04@sha256:[0-9a-f]{64}")
        self.assertRegex(doc, r"ubuntu:24\.04@sha256:[0-9a-f]{64}")
        self.assertIn("Rust stable, cargo, rustfmt, clippy", doc)
        self.assertIn("--default-toolchain stable", dockerfile)
        self.assertIn("rustup component add rustfmt clippy", dockerfile)
        self.assertIn("Python 3 and uv", doc)
        self.assertIn("astral.sh/uv/install.sh", dockerfile)

        for package in sorted(REQUIRED_DOCKER_PACKAGES):
            self.assertIn(package, doc)
            self.assertIn(package, dockerfile)

    def test_python_and_provider_config_guidance_matches_tracked_files(self) -> None:
        doc = toolchain_doc()
        provider = PROVIDER_EXAMPLE.read_text(encoding="utf-8")
        gitignore = GITIGNORE.read_text(encoding="utf-8")
        dockerignore = DOCKERIGNORE.read_text(encoding="utf-8")

        for command in [
            "uv lock --check",
            "uv run python -m unittest discover -s tests/python",
            "uv run python scripts/run_benchmarks.py --help",
            "uv run python scripts/analyze_results.py --help",
            "uv run python scripts/llm_repair_loop.py --help",
            "uv run python scripts/llm_repair_loop.py --config "
            "config/llm_provider.example.toml --print-config",
        ]:
            self.assertIn(command, doc)

        for field in ["base_url", "model", "api_key", "client", "proxy_url"]:
            self.assertIn(field, doc)
            self.assertIn(field, provider)

        self.assertIn("config/llm_provider.toml", doc)
        self.assertIn("/config/llm_provider.toml", gitignore)
        self.assertIn("config/llm_provider.toml", dockerignore)
        self.assertIn("real API calls are not a CI gate", doc)

    def test_optional_future_hardware_tools_are_not_phase0_gates(self) -> None:
        doc = toolchain_doc()

        self.assertIn("Optional Future Hardware Tools", doc)
        self.assertIn("not Phase 0 gates", doc)
        for command in sorted(OPTIONAL_FUTURE_COMMANDS):
            self.assertIn(command, doc)


if __name__ == "__main__":
    unittest.main()
