#!/usr/bin/env python3
"""Aggregate current-gate behavior evidence into a category-level summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "ravel.behavior_evidence.summary.v1"
DEFAULT_OUT = ROOT / "build" / "evidence" / "behavior_evidence_summary.json"
DEFAULT_EVIDENCE_DIR = ROOT / "build" / "evidence"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(path)}: expected JSON object")
    return payload


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        payload = json.loads(line)
        if not isinstance(payload, dict):
            raise ValueError(f"{relative(path)}:{line_no}: expected JSON object")
        rows.append(payload)
    return rows


def artifact_status(path: Path, payload: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "path": relative(path),
        "present": payload is not None,
        "schema": payload.get("schema") if payload is not None else None,
        "all_ok": payload.get("all_ok") if payload is not None else None,
    }


def rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator / denominator


def protocol_category_rows(protocol: dict[str, Any] | None) -> list[dict[str, Any]]:
    if protocol is None:
        return []

    monitor_cases = [
        row for row in protocol.get("monitor_cases", []) if isinstance(row, dict)
    ]
    monitor_results = {
        str(row.get("name")): row
        for row in protocol.get("monitor_case_results", [])
        if isinstance(row, dict)
    }
    mutants = [
        row for row in protocol.get("mutant_fixtures", []) if isinstance(row, dict)
    ]
    mutant_results = {
        str(row.get("name")): row
        for row in protocol.get("mutant_results", [])
        if isinstance(row, dict)
    }

    categories = sorted(
        {
            str(row.get("category"))
            for row in [*monitor_cases, *mutants]
            if row.get("category")
        }
    )
    rows: list[dict[str, Any]] = []
    for category in categories:
        positive = [row for row in monitor_cases if row.get("category") == category]
        negative = [row for row in mutants if row.get("category") == category]
        positive_results = [
            monitor_results.get(str(row.get("name")), {}) for row in positive
        ]
        negative_results = [
            mutant_results.get(str(row.get("name")), {}) for row in negative
        ]
        positive_passed = sum(1 for row in positive_results if row.get("status") == "passed")
        positive_skipped = sum(
            1 for row in positive_results if str(row.get("status", "")).startswith("skipped_")
        )
        mutant_detected = sum(1 for row in negative_results if row.get("status") == "detected")
        mutant_skipped = sum(
            1 for row in negative_results if str(row.get("status", "")).startswith("skipped_")
        )

        has_positive = len(positive) > 0
        has_negative = len(negative) > 0
        all_positive_passed = has_positive and positive_passed == len(positive)
        all_mutants_detected = has_negative and mutant_detected == len(negative)
        if all_positive_passed and all_mutants_detected:
            status = "passed"
        elif positive_skipped == len(positive_results) and mutant_skipped == len(negative_results):
            status = "skipped"
        else:
            status = "partial_or_failed"

        rows.append(
            {
                "category": category,
                "gate_families": sorted(
                    {
                        str(row.get("gate_family"))
                        for row in [*positive, *negative]
                        if row.get("gate_family")
                    }
                ),
                "monitors": sorted(
                    {
                        str(row.get("expected_monitor"))
                        for row in [*positive, *negative]
                        if row.get("expected_monitor")
                    }
                ),
                "positive_case_count": len(positive),
                "positive_case_passed": positive_passed,
                "positive_case_skipped": positive_skipped,
                "positive_pass_rate": rate(positive_passed, len(positive)),
                "mutant_count": len(negative),
                "mutant_detected": mutant_detected,
                "mutant_skipped": mutant_skipped,
                "mutant_detection_rate": rate(mutant_detected, len(negative)),
                "status": status,
            }
        )
    return rows


def build_summary(
    *,
    evidence_dir: Path,
    sim_jsonl: Path,
    sim_summary_path: Path,
    evidence_summary_path: Path,
    protocol_path: Path,
    fifo_depth_path: Path,
    formal_path: Path,
) -> dict[str, Any]:
    sim_rows = load_jsonl(sim_jsonl)
    sim_summary = load_json(sim_summary_path)
    evidence_summary = load_json(evidence_summary_path)
    protocol = load_json(protocol_path)
    fifo_depth = load_json(fifo_depth_path)
    formal = load_json(formal_path)

    protocol_metrics = protocol.get("metrics", {}) if protocol is not None else {}
    category_rows = protocol_category_rows(protocol)
    required_category_count = 5
    categories_with_positive_and_negative = sum(
        1
        for row in category_rows
        if row["positive_case_count"] > 0 and row["mutant_count"] > 0
    )
    categories_all_passed = all(row["status"] == "passed" for row in category_rows)
    artifacts = {
        "sim_jsonl": {
            "path": relative(sim_jsonl),
            "present": sim_jsonl.is_file(),
            "row_count": len(sim_rows),
        },
        "sim_summary": artifact_status(sim_summary_path, sim_summary),
        "evidence_summary": artifact_status(evidence_summary_path, evidence_summary),
        "protocol_summary": artifact_status(protocol_path, protocol),
        "fifo_depth_summary": artifact_status(fifo_depth_path, fifo_depth),
        "formal_summary": artifact_status(formal_path, formal),
    }

    sim_all_ok = (
        sim_summary is not None
        and sim_summary.get("schema") == "ravel.sim_smoke.summary.v1"
        and sim_summary.get("all_ok") is True
        and int(sim_summary.get("total_gates", 0)) == 42
        and int(sim_summary.get("total_testbenches", 0)) == 42
        and int(sim_summary.get("ok", 0)) == 42
        and int(sim_summary.get("failed", -1)) == 0
        and int(sim_summary.get("skipped_gates", -1)) == 0
    )
    lint_all_ok = (
        evidence_summary is not None
        and evidence_summary.get("schema") == "ravel.evidence.summary.v2"
        and evidence_summary.get("lint", {}).get("all_ok") is True
    )
    protocol_mutants_detected = (
        protocol is not None
        and protocol.get("schema") == "ravel.protocol_evidence.v1"
        and protocol_metrics.get("mutant_fixture_count") == 6
        and protocol_metrics.get("mutant_executed_count") == 6
        and protocol_metrics.get("mutant_detected_count") == 6
        and protocol_metrics.get("mutant_detection_rate") == 1.0
    )
    monitor_cases_passed = (
        protocol is not None
        and protocol_metrics.get("monitor_case_count") == 5
        and protocol_metrics.get("monitor_case_executed_count") == 5
        and protocol_metrics.get("monitor_case_passed_count") == 5
        and protocol_metrics.get("monitor_case_pass_rate") == 1.0
    )
    fifo_depth_all_ok = (
        fifo_depth is not None
        and fifo_depth.get("schema") == "ravel.fifo_depth_evidence.v1"
        and fifo_depth.get("all_ok") is True
        and len(fifo_depth.get("variants", [])) >= 3
    )
    bounded_formal_all_ok = (
        formal is not None
        and formal.get("schema") == "ravel.formal_smoke.summary.v1"
        and formal.get("all_ok") is True
    )
    category_coverage_ok = (
        len(category_rows) >= required_category_count
        and categories_with_positive_and_negative >= required_category_count
        and categories_all_passed
    )
    all_ok = all(
        [
            sim_all_ok,
            lint_all_ok,
            protocol_mutants_detected,
            monitor_cases_passed,
            fifo_depth_all_ok,
            bounded_formal_all_ok,
            category_coverage_ok,
        ]
    )

    return {
        "schema": SCHEMA,
        "flow": "current_gate_behavior_evidence",
        "claim_boundary": (
            "This summary aggregates lint, simulation, protocol monitor, mutant, "
            "FIFO depth, and bounded Python formal-smoke evidence for the current "
            "limited gates. It does not claim full HDL semantic correctness, "
            "coverage closure, unbounded formal proof, or general FIFO/pipeline/"
            "arbiter support."
        ),
        "claim_status": (
            "limited_current_gate_behavior_evidence_available"
            if all_ok
            else "partial_or_missing_behavior_evidence"
        ),
        "evidence_dir": relative(evidence_dir),
        "artifacts": artifacts,
        "sim": sim_summary or {},
        "lint": evidence_summary.get("lint", {}) if evidence_summary is not None else {},
        "protocol_metrics": protocol_metrics,
        "category_rows": category_rows,
        "fifo_depth": {
            "all_ok": fifo_depth.get("all_ok") if fifo_depth is not None else None,
            "variant_count": len(fifo_depth.get("variants", [])) if fifo_depth is not None else 0,
            "variant_depths": fifo_depth.get("variant_depths", []) if fifo_depth is not None else [],
        },
        "bounded_formal": {
            "all_ok": formal.get("all_ok") if formal is not None else None,
            "gate_count": formal.get("gate_count") if formal is not None else None,
            "property_count": formal.get("property_count") if formal is not None else None,
            "scope": formal.get("scope") if formal is not None else None,
        },
        "acceptance": {
            "all_ok": all_ok,
            "lint_all_ok": lint_all_ok,
            "sim_42_of_42": sim_all_ok,
            "protocol_mutants_detected": protocol_mutants_detected,
            "protocol_monitor_cases_passed": monitor_cases_passed,
            "category_positive_and_negative_cases": category_coverage_ok,
            "fifo_depth_variants_passed": fifo_depth_all_ok,
            "bounded_formal_smoke_passed": bounded_formal_all_ok,
            "claim_boundary_explicit": True,
        },
        "all_ok": all_ok,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Aggregate current-gate behavior evidence into one summary"
    )
    parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    evidence_dir = args.evidence_dir
    payload = build_summary(
        evidence_dir=evidence_dir,
        sim_jsonl=evidence_dir / "sim_smoke.jsonl",
        sim_summary_path=evidence_dir / "sim_summary.json",
        evidence_summary_path=evidence_dir / "summary.json",
        protocol_path=evidence_dir / "protocol_summary.json",
        fifo_depth_path=evidence_dir / "fifo_depth_summary.json",
        formal_path=evidence_dir / "formal_summary.json",
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(
        "Behavior evidence summary: "
        f"claim_status={payload['claim_status']}, "
        f"categories={len(payload['category_rows'])}, "
        f"all_ok={payload['all_ok']}, "
        f"summary {relative(args.out)}"
    )
    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
