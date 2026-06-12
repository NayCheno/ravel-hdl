#!/usr/bin/env python3
"""Build a reproducible release artifact directory.

This script assembles source truth files, docs, checked goldens, evidence
summaries, paper table/figure outputs, and a machine-readable manifest. It does
not create an archive by itself; reviewers can inspect the directory directly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "build" / "release_artifacts"
DEFAULT_EVIDENCE_DIR = ROOT / "build" / "evidence"
DEFAULT_PAPER_DIR = ROOT / "build" / "paper"
DEFAULT_BENCHMARK_DIR = ROOT / "build" / "benchmarks"
DEFAULT_CIRCT_DIR = ROOT / "build" / "circt_smoke"

SOURCE_FILES = [
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CITATION.cff",
    "TOOLCHAIN.md",
    "VALIDATION.md",
    "RELEASE.md",
    "CHANGELOG.md",
    "PROJECT_MANIFEST.json",
    "FILE_LIST.json",
    "SCHEMA_REGISTRY.json",
    "examples/status.json",
    "benchmarks/seed_tasks.csv",
    "benchmarks/benchmark_v1.csv",
    "benchmarks/suites.json",
    "benchmarks/ablations.json",
    "benchmarks/baselines.json",
    "benchmarks/trace_localization.json",
    "benchmarks/human_review_study.json",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "benchmarks/benchmark_plan.md",
]
SOURCE_DIRS = [
    ".github/ISSUE_TEMPLATE",
    "docs",
    "prompts",
    "tests/fixtures/formal_mutants",
    "tests/golden",
]
EVIDENCE_FILES = [
    "iverilog.jsonl",
    "verilator.jsonl",
    "sim_smoke.jsonl",
    "live_repair.jsonl",
    "summary.json",
    "sim_summary.json",
    "behavior_evidence_summary.json",
    "parser_v1_current_gates.json",
    "semantic_closure_summary.jsonl",
    "semantic_closure_summary.json",
    "protocol_summary.json",
    "fifo_depth_summary.json",
    "fifo_bounded_formal.json",
    "arbiter_bounded_formal.json",
    "protocol_fsm_bounded_formal.json",
    "formal_summary.json",
    "formal_yosys_summary.json",
    "formal_yosys_mutants.jsonl",
    "formal_yosys_mutants_summary.json",
    "synthesis_qor_summary.json",
    "trace_localization_summary.json",
    "trace_repair_ablation_summary.jsonl",
    "trace_repair_ablation_summary.json",
    "human_review_summary.json",
    "live_repair_summary.json",
    "live_benchmark_coverage_summary.jsonl",
    "live_benchmark_coverage_summary.json",
    "benchmark_experiment_plan.json",
    "ccfa_readiness_report.jsonl",
    "ccfa_readiness_report.json",
]
OPTIONAL_EVIDENCE_GLOBS = [
    "live_repair_*.jsonl",
    "live_repair_*_summary.json",
    "live_benchmark_multimodel*.jsonl",
    "live_benchmark_multimodel*_summary.json",
    "live_benchmark_coverage*.jsonl",
    "live_benchmark_coverage*_summary.json",
    "human_review_summary*.json",
    "llm_review_pilot*.jsonl",
    "llm_review_pilot*_summary.json",
    "llm_review_evidence*.jsonl",
    "llm_review_evidence*_summary.json",
    "llm_review_agreement*.jsonl",
    "llm_review_agreement*_summary.json",
    "llm_trace_localization*.jsonl",
    "llm_trace_localization*_summary.json",
    "trace_repair_ablation*.jsonl",
    "trace_repair_ablation*_summary.json",
    "trace_repair_post_validation*.jsonl",
    "trace_repair_post_validation*_summary.json",
    "trace_repair_post_validation*.json",
    "trace_repair_post_validation*.sv",
    "trace_repair_scale_registry*.json",
    "trace_repair_scale_registry*.jsonl",
    "pi_provider_client*.jsonl",
    "pi_provider_client*_summary.json",
    "live_failure_taxonomy*.jsonl",
    "live_failure_taxonomy*_summary.json",
    "docker_release_evidence_summary.json",
    "docker_release_check.*.log",
    "docker_artifact.*.log",
    "docker_build_yosys*.log",
    "docker_formal_yosys*.log",
    "docker_yosys_synthesis_qor*.log",
    "formal_yosys_mutants*.jsonl",
    "formal_yosys_mutants*_summary.json",
    "formal_yosys_*_summary.json",
    "synthesis_qor_*_summary.json",
]


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def run_version(command: list[str]) -> str:
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "unavailable"
    text = (result.stdout or result.stderr).strip().splitlines()
    return text[0] if text else "unavailable"


def git_commit() -> str:
    return run_version(["git", "rev-parse", "HEAD"])


def git_tags() -> list[str]:
    if not (ROOT / ".git").exists():
        return []
    result = subprocess.run(
        ["git", "tag", "--list"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode != 0:
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()



def sha256_dir(path: Path) -> str:
    digest = hashlib.sha256()
    for file_path in sorted(item for item in path.rglob("*") if item.is_file()):
        rel = file_path.relative_to(path).as_posix().encode("utf-8")
        digest.update(rel)
        digest.update(b"\0")
        digest.update(sha256_file(file_path).encode("ascii"))
        digest.update(b"\n")
    return digest.hexdigest()

def file_count(path: Path) -> int:
    return sum(1 for item in path.rglob("*") if item.is_file())


def copy_file(src: Path, dst: Path) -> dict[str, object]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {
        "source": relative(src),
        "path": relative(dst),
        "kind": "file",
        "sha256": sha256_file(dst),
        "bytes": dst.stat().st_size,
    }


def copy_dir(src: Path, dst: Path) -> dict[str, object]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return {
        "source": relative(src),
        "path": relative(dst),
        "kind": "directory",
        "file_count": file_count(dst),
        "sha256": sha256_dir(dst),
    }


def docker_base_reference() -> str:
    dockerfile = ROOT / "Dockerfile"
    if not dockerfile.is_file():
        return "unknown"
    for line in dockerfile.read_text(encoding="utf-8").splitlines():
        if line.startswith("FROM "):
            return line.split(maxsplit=1)[1]
    return "unknown"


def docker_base_image() -> str:
    return docker_base_reference().split("@", maxsplit=1)[0]


def docker_base_digest() -> str | None:
    reference = docker_base_reference()
    if "@" in reference:
        return reference.split("@", maxsplit=1)[1]
    return os.environ.get("RAVEL_DOCKER_DIGEST") or None


def tool_versions() -> dict[str, str | None]:
    return {
        "git_commit": git_commit(),
        "rustc": run_version(["rustc", "--version"]),
        "cargo": run_version(["cargo", "--version"]),
        "git_tags": git_tags(),
        "python": run_version(["python", "--version"]),
        "uv": run_version(["uv", "--version"]),
        "docker": run_version(["docker", "--version"]),
        "docker_base_reference": docker_base_reference(),
        "docker_base_image": docker_base_image(),
        "docker_digest": docker_base_digest(),
    }


def build_artifact(
    output_dir: Path,
    evidence_dir: Path,
    paper_dir: Path,
    benchmark_dir: Path,
    circt_dir: Path,
) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict[str, object]] = []
    missing: list[str] = []

    for rel in SOURCE_FILES:
        src = ROOT / rel
        if src.is_file():
            entries.append(copy_file(src, output_dir / rel))
        else:
            missing.append(rel)

    for rel in SOURCE_DIRS:
        src = ROOT / rel
        if src.is_dir():
            entries.append(copy_dir(src, output_dir / rel))
        else:
            missing.append(rel)

    evidence_out = output_dir / "build" / "evidence"
    copied_evidence_names: set[str] = set()
    for name in EVIDENCE_FILES:
        src = evidence_dir / name
        if src.is_file():
            entries.append(copy_file(src, evidence_out / name))
            copied_evidence_names.add(name)
        else:
            missing.append(relative(src))
    for pattern in OPTIONAL_EVIDENCE_GLOBS:
        for src in sorted(evidence_dir.glob(pattern)):
            if not src.is_file() or src.name in copied_evidence_names:
                continue
            entries.append(copy_file(src, evidence_out / src.name))
            copied_evidence_names.add(src.name)

    if paper_dir.is_dir():
        entries.append(copy_dir(paper_dir, output_dir / "build" / "paper"))
    else:
        missing.append(relative(paper_dir))

    if benchmark_dir.is_dir():
        entries.append(copy_dir(benchmark_dir, output_dir / "build" / "benchmarks"))
    else:
        missing.append(relative(benchmark_dir))

    if circt_dir.is_dir():
        entries.append(copy_dir(circt_dir, output_dir / "build" / "circt_smoke"))
    else:
        missing.append(relative(circt_dir))

    protocol_dir = evidence_dir / "protocol"
    if protocol_dir.is_dir():
        entries.append(copy_dir(protocol_dir, output_dir / "build" / "evidence" / "protocol"))
    else:
        missing.append(relative(protocol_dir))

    manifest = {
        "schema": "ravel.release_artifact_manifest.v1",
        "release": "v0.4",
        "source": "examples/status.json",
        "tool_versions": tool_versions(),
        "entries": entries,
        "missing_optional_inputs": missing,
    }
    if "docker_release_evidence_summary.json" in copied_evidence_names:
        manifest["docker_release_evidence"] = relative(
            evidence_dir / "docker_release_evidence_summary.json"
        )
    manifest_path = output_dir / "MANIFEST.json"
    manifest["manifest"] = relative(manifest_path)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build release artifact directory")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    parser.add_argument("--paper-dir", type=Path, default=DEFAULT_PAPER_DIR)
    parser.add_argument("--benchmark-dir", type=Path, default=DEFAULT_BENCHMARK_DIR)
    parser.add_argument("--circt-dir", type=Path, default=DEFAULT_CIRCT_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest = build_artifact(
        args.output_dir,
        args.evidence_dir,
        args.paper_dir,
        args.benchmark_dir,
        args.circt_dir,
    )
    print(
        "Release artifact: "
        f"{len(manifest['entries'])} copied items, "
        f"{len(manifest['missing_optional_inputs'])} missing optional inputs, "
        f"manifest {manifest['manifest']}"
    )


if __name__ == "__main__":
    main()
