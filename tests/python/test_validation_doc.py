import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MAKEFILE = ROOT / "Makefile"
VALIDATION = ROOT / "VALIDATION.md"


def make_targets() -> dict[str, tuple[list[str], list[str]]]:
    targets: dict[str, tuple[list[str], list[str]]] = {}
    current: str | None = None
    deps: list[str] = []
    commands: list[str] = []

    for line in MAKEFILE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        if not line.startswith(("\t", " ")):
            if current is not None:
                targets[current] = (deps, commands)
            current = None
            if ":" not in line:
                continue
            name, rest = line.split(":", maxsplit=1)
            if name.startswith("."):
                continue
            current = name.strip()
            deps = rest.split()
            commands = []
            continue
        if current is not None and line.startswith("\t"):
            commands.append(line.strip())

    if current is not None:
        targets[current] = (deps, commands)
    return targets


def expanded_make_target_commands(target: str) -> list[str]:
    targets = make_targets()
    seen: set[str] = set()

    def expand(name: str) -> list[str]:
        if name in seen:
            return []
        seen.add(name)
        deps, commands = targets[name]
        expanded: list[str] = []
        for dep in deps:
            if dep in targets:
                expanded.extend(expand(dep))
        expanded.extend(commands)
        return expanded

    return expand(target)


def fenced_block_after(markdown: str, heading: str) -> list[str]:
    pattern = re.compile(
        rf"{re.escape(heading)}\n\n```[^\n]*\n(.*?)\n```",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(markdown)
    if match is None:
        raise AssertionError(f"missing fenced command block after: {heading}")
    return [line.strip() for line in match.group(1).splitlines() if line.strip()]


class ValidationDocTest(unittest.TestCase):
    def test_container_command_block_matches_make_validate(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")
        documented = fenced_block_after(doc, "Container commands executed by `make validate`:")

        self.assertEqual(documented, expanded_make_target_commands("validate"))

    def test_host_docker_commands_are_documented(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")
        host = fenced_block_after(doc, "Host commands validated:")
        make_target = fenced_block_after(doc, "Host Make target validated:")

        self.assertEqual(
            host,
            [
                "docker build -t ravel-hdl-dev:ubuntu24.04 .",
                'docker run --rm -v "${PWD}:/workspace" -w /workspace '
                "ravel-hdl-dev:ubuntu24.04 make validate",
            ],
        )
        self.assertEqual(make_target, ["make docker-validate"])

    def test_future_toolchains_remain_known_gaps_not_gates(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")

        self.assertIn("Latest result: passed in Docker Ubuntu 24.04.", doc)
        self.assertIn("Known validation gaps:", doc)
        self.assertIn("Verilator, Icarus, Yosys, CIRCT, and MLIR", doc)
        self.assertIn("are not required gates", doc)

    def test_latest_validation_record_avoids_self_referential_commit_hash(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")

        self.assertIn("Last Docker validation: 2026-06-04", doc)
        self.assertIn("Last host validation: 2026-06-04", doc)
        self.assertIn("recorded by the validation-status commit", doc)
        self.assertIn("a commit cannot know its final hash before it is created", doc)
        self.assertNotRegex(doc, r"Last Docker validation: .*after commit `")
        self.assertNotRegex(doc, r"Last host validation: .*after commit `")

    def test_observed_latest_run_records_make_docker_validate(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")

        self.assertIn("Observed latest run:", doc)
        self.assertIn("`make docker-validate`: passed.", doc)
        self.assertIn("unittest discovery passed inside the container", doc)
        self.assertIn("Observed latest host run:", doc)
        self.assertIn("unittest discovery passed on the host", doc)

    def test_observed_latest_run_avoids_brittle_test_counts(self) -> None:
        doc = VALIDATION.read_text(encoding="utf-8")

        self.assertNotRegex(doc, r"\b\d+\s+tests passed")


if __name__ == "__main__":
    unittest.main()
