import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "Dockerfile"
DOCKERIGNORE = ROOT / ".dockerignore"

REQUIRED_APT_PACKAGES = {
    "build-essential",
    "ca-certificates",
    "curl",
    "git",
    "make",
    "pkg-config",
    "python-is-python3",
    "python3",
    "python3-venv",
}
FORBIDDEN_PHASE0_TOOLCHAINS = {
    "verilator",
    "iverilog",
    "yosys",
    "firtool",
    "circt",
    "mlir",
}


class DockerBaselineTest(unittest.TestCase):
    def test_dockerfile_uses_ubuntu_2404_and_stable_rust(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")

        self.assertIn("FROM ubuntu:24.04", dockerfile)
        self.assertIn('/root/.cargo/bin:/root/.local/bin:${PATH}', dockerfile)
        self.assertIn("https://sh.rustup.rs", dockerfile)
        self.assertIn("--default-toolchain stable", dockerfile)
        self.assertIn("rustup component add rustfmt clippy", dockerfile)

    def test_dockerfile_installs_phase0_package_baseline(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")

        self.assertIn("apt-get install -y --no-install-recommends", dockerfile)
        for package in sorted(REQUIRED_APT_PACKAGES):
            self.assertIn(package, dockerfile)
        self.assertIn("rm -rf /var/lib/apt/lists/*", dockerfile)

    def test_dockerfile_installs_uv_without_model_or_eda_toolchains(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        lower = dockerfile.lower()

        self.assertIn("curl -LsSf https://astral.sh/uv/install.sh | sh", dockerfile)
        for forbidden in sorted(FORBIDDEN_PHASE0_TOOLCHAINS):
            self.assertNotIn(forbidden, lower)

    def test_dockerignore_excludes_host_artifacts_and_provider_secret(self) -> None:
        ignore = DOCKERIGNORE.read_text(encoding="utf-8").splitlines()

        for pattern in [
            ".git/",
            "target/",
            "build/",
            ".venv*/",
            "*.jsonl",
            "*.vcd",
            "*.fst",
            "config/llm_provider.toml",
        ]:
            self.assertIn(pattern, ignore)

        self.assertIn("*.sv", ignore)
        self.assertIn("!tests/golden/", ignore)
        self.assertIn("!tests/golden/*.sv", ignore)


if __name__ == "__main__":
    unittest.main()
