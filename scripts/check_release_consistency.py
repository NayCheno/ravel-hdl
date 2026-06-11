#!/usr/bin/env python3
"""Check release records against repository truth sources.

The release record is intentionally machine-readable so that release notes,
artifact bundle contents, and gate counts do not drift from `examples/status.json`.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STATUS_JSON = ROOT / "examples" / "status.json"
RELEASE_MD = ROOT / "RELEASE.md"
CHANGELOG_MD = ROOT / "CHANGELOG.md"
MAKEFILE = ROOT / "Makefile"

def release_record_re(version: str) -> re.Pattern[str]:
    escaped = re.escape(version)
    return re.compile(
        rf"<!--\s*release-record:{escaped}\s*-->\s*```json\s*(\{{.*?\}})\s*```",
        re.DOTALL,
    )
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")

REQUIRED_BUNDLE_ITEMS = {
    ".github/ISSUE_TEMPLATE/",
    "CITATION.cff",
    "CONTRIBUTING.md",
    "LICENSE",
    "SECURITY.md",
    "benchmarks/ablations.json",
    "benchmarks/baselines.json",
    "benchmarks/benchmark_v1.csv",
    "benchmarks/human_review_study.json",
    "benchmarks/suites.json",
    "benchmarks/trace_localization.json",
    "examples/status.json",
    "PROJECT_MANIFEST.json",
    "tests/golden/",
    "VALIDATION.md",
    "RELEASE.md",
    "CHANGELOG.md",
    "build/evidence/iverilog.jsonl",
    "build/evidence/verilator.jsonl",
    "build/evidence/sim_smoke.jsonl",
    "build/evidence/live_repair.jsonl",
    "build/evidence/summary.json",
    "build/evidence/sim_summary.json",
    "build/evidence/behavior_evidence_summary.json",
    "build/evidence/parser_v1_current_gates.json",
    "build/evidence/protocol_summary.json",
    "build/evidence/protocol/",
    "build/evidence/formal_summary.json",
    "build/evidence/synthesis_qor_summary.json",
    "build/evidence/live_repair_summary.json",
    "build/evidence/trace_repair_ablation_summary.jsonl",
    "build/evidence/trace_repair_ablation_summary.json",
    "build/paper/tables/",
    "build/paper/figures/",
    "build/benchmarks/",
    "build/release_artifacts/MANIFEST.json",
}
REQUIRED_V05_TOKENS = [
    "Parser v1 design freeze",
    "Grammar-to-parser test mapping",
    "AST schema migration policy",
    "typed-ast-json",
    "Expression support matrix",
    "commit hash",
]
REQUIRED_V10_TOKENS = [
    "make protocol-evidence",
    "Formal",
    "Synthesis",
    "make paper-tables",
    "make benchmark-artifacts",
    "make docker-release-check",
    "make docker-artifact",
    "commit hash",
]


def fail(message: str, errors: list[str]) -> None:
    errors.append(message)


def load_status_counts() -> Counter[str]:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    entries = payload.get("examples")
    if not isinstance(entries, list):
        raise ValueError("examples/status.json must contain an examples list")
    return Counter(str(entry.get("status", "")) for entry in entries)


def load_release_record(version: str, errors: list[str]) -> dict[str, Any]:
    if not RELEASE_MD.is_file():
        fail("missing RELEASE.md", errors)
        return {}

    text = RELEASE_MD.read_text(encoding="utf-8")
    match = release_record_re(version).search(text)
    if match is None:
        fail(f"RELEASE.md must contain a {version} release-record JSON block", errors)
        return {}

    try:
        record = json.loads(match.group(1))
    except json.JSONDecodeError as exc:
        fail(f"{version} release record is not valid JSON: {exc}", errors)
        return {}

    if not isinstance(record, dict):
        fail(f"{version} release record must be a JSON object", errors)
        return {}
    return record


def git_commit_exists(commit: str) -> bool:
    if not (ROOT / ".git").exists():
        return True
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{commit}^{{commit}}"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0

def git_tag_points_to(tag: str, commit: str) -> bool:
    if not (ROOT / ".git").exists():
        return True
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{tag}^{{commit}}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return False
    return result.stdout.strip().startswith(commit)


def check_release_tag(
    version: str, record: dict[str, Any], commit: str, errors: list[str]
) -> None:
    tag = record.get("git_tag")
    if not isinstance(tag, str) or not tag:
        fail(f"{version} release record must contain non-empty git_tag", errors)
    elif not git_tag_points_to(tag, commit):
        fail(f"{version} release tag does not resolve to commit {commit}: {tag}", errors)


def check_record_counts(record: dict[str, Any], counts: Counter[str], errors: list[str]) -> None:
    gate_count = record.get("gate_count")
    if not isinstance(gate_count, dict):
        fail("v0.4 release record must contain gate_count object", errors)
        return

    expected = {
        "phase0_mvp_gate": counts["phase0_mvp_gate"],
        "limited_current_gate": counts["limited_current_gate"],
        "advanced_design_target": counts["advanced_design_target"],
        "current_total": counts["phase0_mvp_gate"] + counts["limited_current_gate"],
        "all_examples": sum(counts.values()),
    }
    actual = {key: gate_count.get(key) for key in expected}
    if actual != expected:
        fail(f"v0.4 gate_count mismatch: expected {expected}, found {actual}", errors)

def check_v05_record(record: dict[str, Any], counts: Counter[str], errors: list[str]) -> None:
    check_record_counts(record, counts, errors)
    if record.get("version") != "v0.5":
        fail("v0.5 release record version must be v0.5", errors)
    if record.get("source") != "examples/status.json":
        fail("v0.5 release record source must be examples/status.json", errors)

    commit = record.get("commit_hash")
    if not isinstance(commit, str) or not COMMIT_RE.match(commit):
        fail("v0.5 release record must contain a concrete hex commit_hash", errors)
    elif not git_commit_exists(commit):
        fail(f"v0.5 release record commit_hash does not exist in git: {commit}", errors)
    else:
        check_release_tag("v0.5", record, commit, errors)

    if not isinstance(record.get("known_exceptions"), list):
        fail("v0.5 release record must contain known_exceptions list", errors)

    evidence = record.get("evidence_summary")
    if not isinstance(evidence, dict):
        fail("v0.5 release record must contain evidence_summary object", errors)
    else:
        for key in (
            "validate",
            "artifact_check",
            "parser_v1_current_gates",
            "expression_support_matrix",
            "release_check",
            "typed_ast",
            "artifact_bundle",
        ):
            if key not in evidence:
                fail(f"v0.5 evidence_summary missing {key}", errors)


def check_record_metadata(record: dict[str, Any], errors: list[str]) -> None:
    if record.get("version") != "v0.4":
        fail("v0.4 release record version must be v0.4", errors)
    if record.get("source") != "examples/status.json":
        fail("v0.4 release record source must be examples/status.json", errors)

    commit = record.get("commit_hash")
    if not isinstance(commit, str) or not COMMIT_RE.match(commit):
        fail("v0.4 release record must contain a concrete hex commit_hash", errors)
    elif not git_commit_exists(commit):
        fail(f"v0.4 release record commit_hash does not exist in git: {commit}", errors)
    else:
        check_release_tag("v0.4", record, commit, errors)

    known = record.get("known_exceptions")
    if not isinstance(known, list):
        fail("v0.4 release record must contain known_exceptions list", errors)
    else:
        for index, entry in enumerate(known):
            if not isinstance(entry, dict):
                fail(f"known_exceptions[{index}] must be an object", errors)
                continue
            for key in ("artifact", "gate", "reason"):
                if not isinstance(entry.get(key), str) or not entry.get(key):
                    fail(f"known_exceptions[{index}] missing non-empty {key}", errors)

    evidence = record.get("evidence_summary")
    if not isinstance(evidence, dict):
        fail("v0.4 release record must contain evidence_summary object", errors)
    else:
        for key in (
            "validate",
            "artifact_check",
            "release_check",
            "lint",
            "sim_smoke",
            "protocol_evidence",
            "formal_smoke",
            "synthesis_qor",
            "trace_repair_ablation",
            "claim_check",
            "paper_tables",
            "artifact_bundle",
        ):
            if key not in evidence:
                fail(f"evidence_summary missing {key}", errors)

    bundle = record.get("artifact_bundle")
    if not isinstance(bundle, list) or not all(isinstance(item, str) for item in bundle):
        fail("artifact_bundle must be a list of strings", errors)
    else:
        missing_items = REQUIRED_BUNDLE_ITEMS - set(bundle)
        if missing_items:
            fail(f"artifact_bundle missing required items: {sorted(missing_items)}", errors)
        for item in bundle:
            if item.startswith("build/"):
                continue
            path = ROOT / item.rstrip("/")
            if not path.exists():
                fail(f"artifact_bundle references missing source path: {item}", errors)


def check_release_gate_sections(errors: list[str]) -> None:
    text = RELEASE_MD.read_text(encoding="utf-8")
    for heading in ("## v0.5 Release Gate", "## v1.0 Release Gate"):
        if heading not in text:
            fail(f"RELEASE.md missing {heading}", errors)

    for token in REQUIRED_V05_TOKENS:
        if token not in text:
            fail(f"v0.5 release gate missing token: {token}", errors)
    for token in REQUIRED_V10_TOKENS:
        if token not in text:
            fail(f"v1.0 release gate missing token: {token}", errors)


def check_changelog(record: dict[str, Any], errors: list[str]) -> None:
    if not CHANGELOG_MD.is_file():
        fail("missing CHANGELOG.md", errors)
        return
    text = CHANGELOG_MD.read_text(encoding="utf-8")
    commit = str(record.get("commit_hash", ""))
    gate_count = record.get("gate_count", {})
    current_total = ""
    if isinstance(gate_count, dict):
        current_total = str(gate_count.get("current_total", ""))
    for token in (
        "## v0.4 Artifact Baseline",
        commit,
        f"{current_total} current gates" if current_total else "",
        "examples/status.json",
        "build/evidence/summary.json",
        "build/evidence/sim_summary.json",
    ):
        if token and token not in text:
            fail(f"CHANGELOG.md missing token: {token}", errors)


def check_makefile_hook(errors: list[str]) -> None:
    text = MAKEFILE.read_text(encoding="utf-8")
    release_match = re.search(r"^release-check:.*?(?=^[^\t\s#][^:\n]*:|\Z)", text, re.DOTALL | re.MULTILINE)
    if release_match is None:
        fail("Makefile missing release-check target", errors)
        return
    release_block = release_match.group(0)
    if "scripts/check_release_consistency.py" not in release_block:
        fail("release-check target must run scripts/check_release_consistency.py", errors)
    if "protocol-evidence" not in release_block:
        fail("release-check target must depend on protocol-evidence", errors)
    if "live-repair-summary" not in release_block:
        fail("release-check target must depend on live-repair-summary", errors)
    if "trace-repair-ablation-summary" not in release_block:
        fail("release-check target must depend on trace-repair-ablation-summary", errors)
    for target in (
        "artifact:",
        "paper-tables:",
        "paper-figures:",
        "benchmark-artifacts:",
        "live-repair-summary:",
        "trace-repair-ablation-summary:",
        "synthesis-qor-smoke:",
        "docker-synthesis-qor-smoke:",
        "claim-check:",
        "docker-artifact:",
    ):
        if target not in text:
            fail(f"Makefile missing {target.rstrip(':')} target", errors)


def main() -> int:
    errors: list[str] = []
    counts = load_status_counts()
    v04_record = load_release_record("v0.4", errors)
    if v04_record:
        check_record_counts(v04_record, counts, errors)
        check_record_metadata(v04_record, errors)
        check_changelog(v04_record, errors)
    v05_record = load_release_record("v0.5", errors)
    if v05_record:
        check_v05_record(v05_record, counts, errors)
    if RELEASE_MD.is_file():
        check_release_gate_sections(errors)
    check_makefile_hook(errors)

    if errors:
        print("release consistency failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    current_total = counts["phase0_mvp_gate"] + counts["limited_current_gate"]
    print(
        "release consistency ok: "
        f"{current_total} current gates "
        f"({counts['phase0_mvp_gate']} phase0 + {counts['limited_current_gate']} limited), "
        f"{counts['advanced_design_target']} advanced targets"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
