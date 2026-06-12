#!/usr/bin/env python3
"""Build a CCF-A readiness evidence ledger.

This script does not run live experiments. It reads the artifact directories
that the existing benchmark/evidence scripts produce, writes one JSONL row per
P0-P8 workstream, and emits a compact summary that keeps pilot evidence,
release-smoke evidence, and completed paper evidence separate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "ravel.ccfa_readiness_report.v1"
DEFAULT_EVIDENCE_DIR = ROOT / "build" / "evidence"
DEFAULT_BENCHMARK_DIR = ROOT / "build" / "benchmarks"
DEFAULT_RELEASE_DIR = ROOT / "build" / "release_artifacts"
DEFAULT_JSON = DEFAULT_EVIDENCE_DIR / "ccfa_readiness_report.json"
DEFAULT_JSONL = DEFAULT_EVIDENCE_DIR / "ccfa_readiness_report.jsonl"


@dataclass(frozen=True)
class PhaseSpec:
    phase_id: str
    title: str
    priority: str
    ccf_blocker_level: str
    objective: str
    acceptance_standard: str
    validation_commands: tuple[str, ...]
    required_artifacts: tuple[str, ...]


PHASES: tuple[PhaseSpec, ...] = (
    PhaseSpec(
        "P0",
        "claim-boundary/docs consistency",
        "highest",
        "highest",
        "Freeze paper claims and bind every completed claim to evidence.",
        (
            "make claim-check passes; paper/README/release docs separate plans, "
            "registries, smoke evidence, and completed results."
        ),
        ("make claim-check",),
        ("ccfa_readiness_report.json",),
    ),
    PhaseSpec(
        "P1",
        "clean Docker reproducibility",
        "high",
        "high",
        "Archive clean Docker release-check and artifact logs.",
        (
            "make docker-release-check and make docker-artifact pass in a clean "
            "clone; logs and MANIFEST.json are archived."
        ),
        ("make docker-release-check", "make docker-artifact", "make docker-release-evidence"),
        ("docker_release_evidence_summary.json", "MANIFEST.json"),
    ),
    PhaseSpec(
        "P2",
        "current-gate behavior evidence",
        "high",
        "high",
        "Raise current gates from emit success to lint/sim/monitor evidence.",
        (
            "current gates have lint/sim summaries, protocol monitor evidence, "
            "mutant detection summaries, and category behavior evidence."
        ),
        ("make behavior-evidence-summary", "make evidence", "make protocol-evidence"),
        (
            "behavior_evidence_summary.json",
            "summary.json",
            "sim_summary.json",
            "protocol_summary.json",
        ),
    ),
    PhaseSpec(
        "P3",
        "formal evidence",
        "medium_high",
        "medium_high",
        "Provide bounded external formal evidence without unbounded proof claims.",
        (
            "bounded formal smoke is present; Docker Yosys bounded SAT covers "
            "at least four property classes; negative-control mutants are detected; "
            "unbounded proof claims remain disabled."
        ),
        ("make formal-smoke", "make formal-yosys-smoke", "make formal-yosys-mutant-smoke"),
        (
            "formal_summary.json",
            "formal_yosys_summary.json",
            "formal_yosys_mutants_summary.json",
        ),
    ),
    PhaseSpec(
        "P4",
        "live LLM benchmark and ablation",
        "highest",
        "highest",
        "Run controlled live direct-SV vs Ravel benchmark arms.",
        (
            "full benchmark_v1 paired coverage, multi-model rows, raw JSONL, "
            "summaries, and descriptive/statistical analysis are present."
        ),
        (
            "uv run python scripts/live_benchmark_campaign.py --task-view paired_ravel ...",
            "make live-benchmark-coverage-summary",
            "make live-benchmark-multimodel-summary",
        ),
        (
            "live_benchmark_coverage_summary.json",
            "live_benchmark_multimodel_summary.json",
            "live_*_manifest.json",
        ),
    ),
    PhaseSpec(
        "P5",
        "trace localization and repair ablation",
        "high",
        "high",
        "Measure whether trace/diagnostic feedback improves localization or repair.",
        (
            "top-k/MRR localization and paired trace/no-trace repair metrics are "
            "available from raw JSONL; failure stage taxonomy is explicit."
        ),
        (
            "make trace-localization-summary",
            "make trace-repair-ablation-summary",
            "make trace-repair-ablation-pilot",
        ),
        (
            "trace_localization_summary.json",
            "trace_repair_ablation_summary.json",
            "trace_repair_ablation_pilot_summary.json",
        ),
    ),
    PhaseSpec(
        "P6",
        "LLM-review surrogate evaluation",
        "medium_high",
        "medium_high",
        "Use LLM reviewers as the current surrogate for reviewability evidence.",
        (
            "at least three complete LLM reviewers, zero runner failures, and "
            "pairwise agreement evidence are present; human-review superiority "
            "claims remain disabled unless real participants are later added."
        ),
        (
            "uv run python scripts/llm_review_pilot.py --config ...",
            "make llm-review-evidence-summary",
        ),
        (
            "llm_review_evidence_summary.json",
            "llm_review_evidence_merged.jsonl",
            "human_review_summary_llm_review_evidence.json",
        ),
    ),
    PhaseSpec(
        "P7",
        "semantic closure for current slice",
        "medium",
        "medium",
        "Prefer tight semantics and artifacts over additional unsupported syntax.",
        (
            "artifact-check, parser-v1, typed AST, trace, formatter, and emitter "
            "coverage all pass for supported current gates."
        ),
        ("make artifact-check", "make parser-v1-current-gates", "make expression-support-matrix"),
        (
            "semantic_closure_summary.json",
            "semantic_closure_summary.jsonl",
            "parser_v1_current_gates.json",
        ),
    ),
    PhaseSpec(
        "P8",
        "synthesis and QoR evidence",
        "medium",
        "medium",
        "Disable QoR improvement claims unless synthesis data exists.",
        (
            "synthesis_qor_summary has non-null synthesis-derived metrics from a "
            "pinned toolchain; otherwise QoR claims stay disabled."
        ),
        ("make synthesis-qor-smoke", "make docker-synthesis-qor-smoke"),
        ("synthesis_qor_summary.json",),
    ),
)


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def jsonl_row_count(path: Path) -> int | None:
    if not path.is_file():
        return None
    try:
        return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    except OSError:
        return None


def sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def artifact_record(path: Path) -> dict[str, Any]:
    payload = load_json(path) if path.suffix == ".json" else None
    return {
        "path": relative(path),
        "exists": path.exists(),
        "kind": "directory" if path.is_dir() else "file",
        "schema": payload.get("schema") if payload else None,
        "row_count": jsonl_row_count(path) if path.suffix == ".jsonl" else None,
        "sha256": sha256(path),
    }


def run_command(command: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    return {
        "command": " ".join(command),
        "status": "passed" if proc.returncode == 0 else "failed",
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-2000:],
        "stderr_tail": proc.stderr[-2000:],
    }


def command_records(spec: PhaseSpec, *, run_claim_check: bool) -> list[dict[str, Any]]:
    records = []
    for command in spec.validation_commands:
        if run_claim_check and command == "make claim-check":
            records.append(run_command(["make", "claim-check"]))
        else:
            records.append(
                {
                    "command": command,
                    "status": "not_run",
                    "returncode": None,
                    "reason": "readiness report records command contracts but does not run this gate",
                }
            )
    return records


def artifact_paths_for_phase(
    spec: PhaseSpec,
    *,
    evidence_dir: Path,
    benchmark_dir: Path,
    release_dir: Path,
    out_json: Path,
    out_jsonl: Path,
) -> list[Path]:
    if spec.phase_id == "P0":
        return [
            ROOT / "scripts" / "check_claim_boundaries.py",
            ROOT / "README.md",
            ROOT / "PROJECT_MANIFEST.json",
            ROOT / "paper" / "draft_en.md",
            ROOT / "paper" / "draft_zh.md",
            ROOT / "docs" / "v0_4_gate_graduation_policy_zh.md",
            ROOT / "docs" / "05_evaluation_plan_zh.md",
        ]
    if spec.phase_id == "P1":
        return [
            evidence_dir / "docker_release_evidence_summary.json",
            release_dir / "MANIFEST.json",
        ]
    if spec.phase_id == "P4":
        return [
            evidence_dir / "live_benchmark_coverage_summary.json",
            evidence_dir / "live_benchmark_multimodel_summary.json",
            *sorted(benchmark_dir.glob("live_*_manifest.json")),
        ]
    if spec.phase_id == "P3":
        return [
            evidence_dir / "formal_summary.json",
            evidence_dir / "formal_yosys_summary.json",
            evidence_dir / "formal_yosys_mutants_summary.json",
            *sorted(evidence_dir.glob("formal_yosys_docker_yosys*_summary.json")),
            *sorted(evidence_dir.glob("formal_yosys_mutants_docker_yosys*.jsonl")),
            *sorted(evidence_dir.glob("formal_yosys_mutants_docker_yosys*_summary.json")),
        ]
    if spec.phase_id == "P8":
        return [
            evidence_dir / "synthesis_qor_summary.json",
            *sorted(evidence_dir.glob("synthesis_qor_docker_yosys*_summary.json")),
        ]
    return [evidence_dir / artifact for artifact in spec.required_artifacts]


def truthy_path(payload: dict[str, Any] | None, path: tuple[str, ...]) -> bool:
    value: Any = payload
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return False
        value = value[key]
    return value is True


def int_path(payload: dict[str, Any] | None, path: tuple[str, ...]) -> int | None:
    value: Any = payload
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def any_glob(directory: Path, pattern: str) -> bool:
    return any(path.is_file() for path in directory.glob(pattern))


def json_candidates(evidence_dir: Path, patterns: tuple[str, ...]) -> list[tuple[Path, dict[str, Any]]]:
    seen: set[Path] = set()
    candidates: list[tuple[Path, dict[str, Any]]] = []
    for pattern in patterns:
        if any(char in pattern for char in "*?[]"):
            paths = sorted(evidence_dir.glob(pattern))
        else:
            paths = [evidence_dir / pattern]
        for path in paths:
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            payload = load_json(path)
            if payload is not None:
                candidates.append((path, payload))
    return candidates


def best_json_candidate(
    evidence_dir: Path,
    patterns: tuple[str, ...],
    *,
    score_key,
) -> tuple[Path | None, dict[str, Any] | None]:
    candidates = json_candidates(evidence_dir, patterns)
    if not candidates:
        return None, None

    def sort_key(item: tuple[Path, dict[str, Any]]) -> tuple[int, float, str]:
        path, payload = item
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        return (score_key(payload), mtime, path.as_posix())

    return max(candidates, key=sort_key)


def formal_yosys_score(payload: dict[str, Any]) -> int:
    score = 0
    if truthy_path(payload, ("tools", "yosys_available")):
        score += 3
    if truthy_path(payload, ("acceptance", "all_ok")) or truthy_path(payload, ("all_ok",)):
        score += 3
    if int_path(payload, ("yosys_sat_passed",)) or int_path(payload, ("proof_passed",)):
        score += 3
    if "skipped" in str(payload.get("claim_status", "")):
        score -= 2
    return score


def formal_mutant_score(payload: dict[str, Any]) -> int:
    score = 0
    if truthy_path(payload, ("tools", "yosys_available")) or payload.get("yosys_available") is True:
        score += 2
    if truthy_path(payload, ("acceptance", "all_ok")) or truthy_path(payload, ("all_ok",)):
        score += 3
    if int_path(payload, ("detected",)) or int_path(payload, ("detected_count",)):
        score += 3
    if "detected" in str(payload.get("claim_status", "")):
        score += 2
    if "skipped" in str(payload.get("claim_status", "")):
        score -= 2
    return score


def synthesis_qor_score(payload: dict[str, Any]) -> int:
    score = 0
    if payload.get("yosys_available") is True:
        score += 3
    if truthy_path(payload, ("all_ok",)):
        score += 3
    if int_path(payload, ("synthesis_passed",)):
        score += 3
    if str(payload.get("qor_claim_status", "")) == "synthesis_smoke_metrics_available":
        score += 3
    if "not_claimed" in str(payload.get("qor_claim_status", "")):
        score -= 2
    return score


def evaluate_phase(
    spec: PhaseSpec,
    evidence_dir: Path,
    benchmark_dir: Path,
    release_dir: Path,
    *,
    validation_commands: list[dict[str, Any]] | None = None,
) -> tuple[str, bool, str]:
    if spec.phase_id == "P0":
        claim_check_passed = any(
            command.get("command") == "make claim-check"
            and command.get("status") == "passed"
            for command in validation_commands or []
        )
        if claim_check_passed:
            return (
                "met",
                True,
                "Claim-check passed and claim-boundary docs are represented in this ledger.",
            )
        return (
            "partial",
            False,
            "Claim-check exists, but this report is only a ledger; run make claim-check for validation.",
        )
    if spec.phase_id == "P1":
        docker = load_json(evidence_dir / "docker_release_evidence_summary.json")
        manifest = release_dir / "MANIFEST.json"
        docker_all_ok = truthy_path(docker, ("all_ok",)) or truthy_path(docker, ("acceptance", "all_ok"))
        if docker_all_ok and manifest.is_file():
            return ("met", True, "Docker release evidence and artifact manifest are present.")
        if docker or manifest.is_file():
            return ("partial", False, "Some Docker/artifact evidence exists, but clean gate acceptance is incomplete.")
        return ("unmet", False, "No clean Docker release evidence summary or artifact manifest found.")
    if spec.phase_id == "P2":
        behavior = load_json(evidence_dir / "behavior_evidence_summary.json")
        evidence = load_json(evidence_dir / "summary.json")
        protocol = load_json(evidence_dir / "protocol_summary.json")
        if truthy_path(behavior, ("all_ok",)) and truthy_path(evidence, ("all_ok",)) and protocol:
            return ("met", True, "Behavior, lint/sim, and protocol summaries are present and all_ok where applicable.")
        if behavior or evidence or protocol:
            return ("partial", False, "Behavior evidence is present but not all acceptance flags are complete.")
        return ("unmet", False, "No behavior/lint/protocol evidence summaries found.")
    if spec.phase_id == "P3":
        formal = load_json(evidence_dir / "formal_summary.json")
        yosys_path, yosys = best_json_candidate(
            evidence_dir,
            (
                "formal_yosys_summary.json",
                "formal_yosys_docker_yosys*_summary.json",
            ),
            score_key=formal_yosys_score,
        )
        mutants_path, mutants = best_json_candidate(
            evidence_dir,
            (
                "formal_yosys_mutants_summary.json",
                "formal_yosys_mutants_docker_yosys*_summary.json",
            ),
            score_key=formal_mutant_score,
        )
        if formal and yosys and mutants:
            external_claim = str(yosys.get("claim_status", ""))
            mutant_claim = str(mutants.get("claim_status", ""))
            bounded_external_ok = (
                external_claim
                in {
                    "bounded_yosys_sat_results_available",
                    "bounded_sby_results_available",
                }
                and truthy_path(yosys, ("acceptance", "all_ok"))
                and (int_path(yosys, ("property_class_count",)) or 0) >= 4
                and (int_path(yosys, ("proof_passed",)) or 0) >= 4
            )
            mutant_ok = "detected" in mutant_claim and (
                truthy_path(mutants, ("acceptance", "mutant_fail_detection_complete"))
                or (int_path(mutants, ("detected_count",)) or 0) >= 1
            )
            if bounded_external_ok and mutant_ok:
                return (
                    "met",
                    True,
                    (
                        "Bounded external formal evidence and mutant-fail detection are present; "
                        "this remains depth-limited evidence, not an unbounded proof claim."
                    ),
                )
            if "proof" in external_claim and "detected" in mutant_claim:
                return ("met", True, "External formal proof and mutant-fail evidence are present.")
            if int_path(yosys, ("yosys_sat_passed",)) and "detected" in mutant_claim:
                return (
                    "partial",
                    False,
                    (
                        "Docker Yosys bounded SAT and mutant-fail evidence are present "
                        f"({relative(yosys_path) if yosys_path else 'unknown'}, "
                        f"{relative(mutants_path) if mutants_path else 'unknown'}), but full formal proof is not established."
                    ),
                )
            return ("partial", False, "Bounded/formal-readiness evidence exists; full proof claim is not established.")
        if formal or yosys or mutants:
            return ("partial", False, "Some formal evidence exists, but the full external proof chain is incomplete.")
        return ("unmet", False, "No formal smoke/readiness evidence found.")
    if spec.phase_id == "P4":
        coverage = load_json(evidence_dir / "live_benchmark_coverage_summary.json")
        multimodel = load_json(evidence_dir / "live_benchmark_multimodel_summary.json")
        manifests = sorted(benchmark_dir.glob("live_*_manifest.json"))
        full_coverage = truthy_path(coverage, ("acceptance", "full_benchmark_v1_coverage")) or truthy_path(
            coverage, ("acceptance", "all_benchmark_tasks_covered")
        )
        multi_ok = truthy_path(
            multimodel, ("acceptance", "p4_multimodel_paired_acceptance_satisfied")
        ) or truthy_path(multimodel, ("acceptance", "completed_paired_multimodel_campaign"))
        if full_coverage and multi_ok:
            return ("met", True, "Full benchmark coverage and multi-model campaign evidence are present.")
        if manifests or coverage or multimodel:
            return ("partial", False, "Live benchmark pilot/coverage evidence exists but full P4 acceptance is incomplete.")
        return ("unmet", False, "No live benchmark campaign or coverage evidence found.")
    if spec.phase_id == "P5":
        loc = load_json(evidence_dir / "trace_localization_summary.json")
        ablation = load_json(evidence_dir / "trace_repair_ablation_summary.json")
        pilot = load_json(evidence_dir / "trace_repair_ablation_pilot_summary.json")
        aggregate_ok = truthy_path(ablation, ("acceptance", "p5_acceptance_satisfied"))
        if loc and aggregate_ok:
            return (
                "met",
                True,
                "Trace localization and aggregate paired repair-ablation acceptance are present.",
            )
        paired = truthy_path(pilot, ("acceptance", "paired_trace_no_trace_repair_available"))
        repair_metrics = truthy_path(pilot, ("acceptance", "repair_metrics_available"))
        if loc and ablation and paired and repair_metrics:
            return ("partial", False, "Localization and paired repair pilot evidence exist; scale is still below full P5.")
        if loc or ablation or pilot:
            return ("partial", False, "Trace localization/repair evidence exists but paired live repair is incomplete.")
        return ("unmet", False, "No trace localization or trace-repair ablation evidence found.")
    if spec.phase_id == "P6":
        human = load_json(evidence_dir / "human_review_summary.json")
        llm = load_json(evidence_dir / "llm_review_pilot_summary.json")
        llm_evidence = load_json(evidence_dir / "llm_review_evidence_summary.json")
        llm_surrogate_ok = truthy_path(
            llm_evidence, ("acceptance", "llm_surrogate_review_gate_satisfied")
        ) or (
            truthy_path(llm_evidence, ("acceptance", "has_three_llm_reviewers"))
            and truthy_path(llm_evidence, ("acceptance", "all_selected_reviewers_complete"))
            and truthy_path(llm_evidence, ("acceptance", "runner_failed_count_zero"))
            and truthy_path(llm_evidence, ("acceptance", "has_pairwise_agreement"))
        )
        if llm_surrogate_ok:
            return (
                "met",
                True,
                "LLM-review surrogate gate is met; human-review superiority remains unclaimed.",
            )
        participants = int_path(human, ("completed_participants",)) or int_path(human, ("completed_participant_count",)) or 0
        if participants >= 8:
            return ("met", True, "Human-review participant threshold is met.")
        if human or llm or llm_evidence:
            return (
                "partial",
                False,
                "LLM-review evidence exists, but the surrogate gate is incomplete.",
            )
        return ("unmet", False, "No human-review or LLM-review evidence summary found.")
    if spec.phase_id == "P7":
        semantic = load_json(evidence_dir / "semantic_closure_summary.json")
        if truthy_path(semantic, ("all_ok",)) and truthy_path(
            semantic, ("acceptance", "current_slice_semantic_closure_satisfied")
        ):
            return (
                "met",
                True,
                "Current-slice semantic closure summary is all_ok for parser, artifacts, typed AST, formatter/emitter, trace, and expression support.",
            )
        parser = load_json(evidence_dir / "parser_v1_current_gates.json")
        if parser:
            return ("partial", False, "Current-slice parser/artifact evidence exists; full semantic closure remains broader than this ledger.")
        return ("unmet", False, "No parser-v1/artifact-check evidence summary found.")
    if spec.phase_id == "P8":
        qor_path, qor = best_json_candidate(
            evidence_dir,
            (
                "synthesis_qor_summary.json",
                "synthesis_qor_docker_yosys*_summary.json",
            ),
            score_key=synthesis_qor_score,
        )
        if not qor:
            return ("unmet", False, "No synthesis/QoR summary found.")
        claim_status = str(qor.get("qor_claim_status", qor.get("claim_status", "")))
        if claim_status == "synthesis_smoke_metrics_available":
            return (
                "met",
                True,
                (
                    "Docker Yosys synthesis smoke metrics are available "
                    f"({relative(qor_path) if qor_path else 'unknown'}); this is not an area/Fmax improvement claim."
                ),
            )
        return ("partial", False, "QoR smoke summary exists, but synthesis-derived QoR improvement is not claimed.")
    return ("unmet", False, "Unknown phase.")


def provider_metadata(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    try:
        payload = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {"path": relative(path), "config_readable": False}
    provider = payload.get("provider")
    if not isinstance(provider, dict):
        return {"path": relative(path), "config_readable": True, "provider_table": False}
    base_url = provider.get("base_url")
    model = provider.get("model")
    client = provider.get("client", "auto")
    api_key = provider.get("api_key", "")
    proxy_url = str(provider.get("proxy_url", "")).strip().lower()
    proxy_mode = proxy_url if proxy_url in {"", "system", "direct", "none", "off"} else "<explicit>"
    return {
        "path": relative(path),
        "config_readable": True,
        "provider_table": True,
        "base_url": base_url if isinstance(base_url, str) else None,
        "model": model if isinstance(model, str) else None,
        "client": client if isinstance(client, str) else "auto",
        "api_key_configured": bool(api_key),
        "api_key": "<redacted>" if api_key else "",
        "proxy_mode": proxy_mode or "system",
    }


def review_report_metadata(path: Path | None) -> dict[str, Any] | None:
    if path is None:
        return None
    return {
        "path": relative(path),
        "exists": path.is_file(),
        "sha256": sha256(path),
    }


def critical_gaps(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
    gaps: list[dict[str, str]] = []
    for row in rows:
        if row["acceptance_met"]:
            continue
        if row["priority"] in {"highest", "high"}:
            gaps.append(
                {
                    "phase_id": row["phase_id"],
                    "title": row["title"],
                    "status": row["status"],
                    "gap": row["acceptance_summary"],
                }
            )
    return gaps


def overall_status(rows: list[dict[str, Any]]) -> str:
    highest_unmet = [
        row
        for row in rows
        if row["priority"] == "highest" and not row["acceptance_met"]
    ]
    high_unmet = [
        row
        for row in rows
        if row["priority"] == "high" and not row["acceptance_met"]
    ]
    if highest_unmet:
        return "not_ccfa_ready_highest_priority_gaps"
    if high_unmet:
        return "not_ccfa_ready_high_priority_gaps"
    if all(row["acceptance_met"] for row in rows):
        return "ccfa_readiness_criteria_met"
    return "partial_readiness_remaining_medium_gaps"


def build_report(args: argparse.Namespace) -> dict[str, Any]:
    evidence_dir = args.evidence_dir if args.evidence_dir.is_absolute() else ROOT / args.evidence_dir
    benchmark_dir = args.benchmark_dir if args.benchmark_dir.is_absolute() else ROOT / args.benchmark_dir
    release_dir = args.release_dir if args.release_dir.is_absolute() else ROOT / args.release_dir
    out_json = args.out_json if args.out_json.is_absolute() else ROOT / args.out_json
    out_jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl

    rows: list[dict[str, Any]] = []
    for spec in PHASES:
        paths = artifact_paths_for_phase(
            spec,
            evidence_dir=evidence_dir,
            benchmark_dir=benchmark_dir,
            release_dir=release_dir,
            out_json=out_json,
            out_jsonl=out_jsonl,
        )
        validation_commands = command_records(
            spec,
            run_claim_check=args.run_claim_check,
        )
        status, acceptance_met, acceptance_summary = evaluate_phase(
            spec,
            evidence_dir,
            benchmark_dir,
            release_dir,
            validation_commands=validation_commands,
        )
        rows.append(
            {
                "schema": SCHEMA,
                "phase_id": spec.phase_id,
                "title": spec.title,
                "priority": spec.priority,
                "ccf_blocker_level": spec.ccf_blocker_level,
                "objective": spec.objective,
                "acceptance_standard": spec.acceptance_standard,
                "status": status,
                "acceptance_met": acceptance_met,
                "acceptance_summary": acceptance_summary,
                "validation_commands": validation_commands,
                "artifacts": [artifact_record(path) for path in paths],
            }
        )

    summary = {
        "schema": SCHEMA,
        "generated_at_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "review_report": review_report_metadata(args.review_report),
        "provider_config": provider_metadata(args.provider_config),
        "opencode_reference": {
            "docs_url": "https://opencode.ai/docs/zh-cn/go/#api-%E7%AB%AF%E7%82%B9",
            "chat_completions_models_supported_by_current_python_client": [
                "glm-5.1",
                "glm-5",
                "kimi-k2.5",
                "kimi-k2.6",
                "deepseek-v4-pro",
                "deepseek-v4-flash",
                "mimo-v2.5",
                "mimo-v2.5-pro",
            ],
            "messages_endpoint_models_need_adapter": [
                "minimax-m3",
                "minimax-m2.7",
                "minimax-m2.5",
                "qwen3.7-max",
                "qwen3.7-plus",
                "qwen3.6-plus",
            ],
        },
        "phase_count": len(rows),
        "output_artifacts": {
            "json": relative(out_json),
            "jsonl": relative(out_jsonl),
        },
        "acceptance": {
            "met_count": sum(1 for row in rows if row["acceptance_met"]),
            "partial_count": sum(1 for row in rows if row["status"] == "partial"),
            "unmet_count": sum(1 for row in rows if row["status"] == "unmet"),
            "overall_status": overall_status(rows),
        },
        "critical_gaps": critical_gaps(rows),
        "rows": rows,
        "claim_boundary": (
            "This ledger reports artifact presence and conservative acceptance "
            "status. It is not a substitute for running the listed validation "
            "commands or for full live LLM, human participant, formal proof, or "
            "synthesis-derived QoR studies."
        ),
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a CCF-A readiness evidence ledger")
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    parser.add_argument("--benchmark-dir", type=Path, default=DEFAULT_BENCHMARK_DIR)
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE_DIR)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_JSON)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--review-report", type=Path, default=None)
    parser.add_argument("--provider-config", type=Path, default=None)
    parser.add_argument(
        "--run-claim-check",
        action="store_true",
        help="Run make claim-check while producing the P0 command record.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    summary = build_report(args)
    print(
        "CCF-A readiness report: "
        f"{summary['phase_count']} phases, "
        f"overall={summary['acceptance']['overall_status']}, "
        f"summary {relative(args.out_json if args.out_json.is_absolute() else ROOT / args.out_json)}"
    )
    failed_command = any(
        command.get("status") == "failed"
        for row in summary["rows"]
        for command in row["validation_commands"]
    )
    return 1 if failed_command else 0


if __name__ == "__main__":
    sys.exit(main())
