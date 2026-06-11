import re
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
    "nodejs",
    "pkg-config",
    "python-is-python3",
    "python3",
    "python3-venv",
}
FORBIDDEN_PHASE0_TOOLCHAINS = {
    "firtool",
    "circt",
    "mlir",
}


class DockerBaselineTest(unittest.TestCase):
    def test_dockerfile_uses_ubuntu_2404_and_stable_rust(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")

        self.assertRegex(
            dockerfile,
            r"FROM ubuntu:24\.04@sha256:[0-9a-f]{64}",
        )
        self.assertIn('/root/.cargo/bin:/root/.local/bin:${PATH}', dockerfile)
        self.assertIn("ARG APT_RETRIES=3", dockerfile)
        self.assertIn("Acquire::Retries=${APT_RETRIES}", dockerfile)
        self.assertIn("https://sh.rustup.rs", dockerfile)
        self.assertIn("--default-toolchain stable", dockerfile)
        self.assertIn("rustup component add rustfmt clippy", dockerfile)

    def test_dockerfile_base_digest_is_recorded_in_docs(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        match = re.search(r"ubuntu:24\.04@(sha256:[0-9a-f]{64})", dockerfile)
        self.assertIsNotNone(match)
        assert match is not None
        digest = match.group(1)

        for rel in ("README.md", "TOOLCHAIN.md", "PROJECT_MANIFEST.json"):
            self.assertIn(digest, (ROOT / rel).read_text(encoding="utf-8"))

    def test_dockerfile_installs_phase0_package_baseline(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")

        self.assertIn(
            "apt-get -o Acquire::Retries=${APT_RETRIES} install -y --no-install-recommends",
            dockerfile,
        )
        for package in sorted(REQUIRED_APT_PACKAGES):
            self.assertIn(package, dockerfile)
        self.assertIn("rm -rf /var/lib/apt/lists/*", dockerfile)

    def test_dockerfile_installs_uv_without_model_or_circt_toolchains(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        lower = dockerfile.lower()

        self.assertIn("curl -LsSf https://astral.sh/uv/install.sh | sh", dockerfile)
        for forbidden in sorted(FORBIDDEN_PHASE0_TOOLCHAINS):
            self.assertNotIn(forbidden, lower)

    def test_dockerfile_exposes_opt_in_yosys_layer(self) -> None:
        dockerfile = DOCKERFILE.read_text(encoding="utf-8")
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        toolchain = (ROOT / "TOOLCHAIN.md").read_text(encoding="utf-8")

        self.assertIn("ARG RAVEL_INSTALL_YOSYS=0", dockerfile)
        self.assertIn('${RAVEL_INSTALL_YOSYS}" = "1"', dockerfile)
        self.assertIn("install -y --no-install-recommends yosys", dockerfile)
        self.assertIn("docker-build-yosys:", makefile)
        self.assertIn("--build-arg RAVEL_INSTALL_YOSYS=1", makefile)
        self.assertIn("DOCKER_YOSYS_IMAGE", makefile)
        self.assertIn("make docker-build-yosys", toolchain)
        self.assertIn("ravel-hdl-dev:ubuntu24.04-yosys", toolchain)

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
