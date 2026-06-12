#!/usr/bin/env python3
"""Generate a repair-scale trace registry from real diagnostics.

This script turns curated invalid RavelHDL examples into a trace-localization
compatible registry for P5 repair-scale pilots. It records the first diagnostic
span from `ravelc check --json` as the ground-truth source location. The output
is an input artifact for live repair experiments, not live repair evidence by
itself.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "build" / "evidence" / "trace_repair_scale_registry.json"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "trace_repair_scale_registry.jsonl"
DEFAULT_SUMMARY = (
    ROOT / "build" / "evidence" / "trace_repair_scale_registry_summary.json"
)
DEFAULT_CASE_PATHS = [
    "examples/invalid/bad_line.rvl",
    "examples/invalid/undeclared_rhs_symbol.rvl",
    "examples/invalid/comb_undeclared_rhs_symbol.rvl",
    "examples/invalid/seq_undeclared_rhs_symbol.rvl",
    "examples/invalid/drive_undeclared.rvl",
    "examples/invalid/bad_reg_assignment.rvl",
    "examples/invalid/bad_width_helper.rvl",
    "examples/invalid/binary_arithmetic_operand_mismatch.rvl",
    "examples/invalid/bitwise_operand_mismatch.rvl",
    "examples/invalid/boolean_binary_operand_mismatch.rvl",
    "examples/invalid/reset_literal_overflow.rvl",
    "examples/invalid/identifier_width_mismatch.rvl",
    "examples/invalid/helper_operand_type_mismatch.rvl",
    "examples/invalid/comparison_operand_mismatch.rvl",
    "examples/invalid/ternary_condition_type_mismatch.rvl",
    "examples/invalid/duplicate_symbol.rvl",
    "examples/invalid/duplicate_drive.rvl",
    "examples/invalid/ready_valid_wrong_direction_drive.rvl",
    "examples/invalid/ready_valid_ready_cycle.rvl",
    "examples/invalid/sync_memory_address_too_narrow.rvl",
    "examples/invalid/sync_memory_write_data_mismatch.rvl",
    "examples/invalid/unsupported_call.rvl",
]


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def ravelc_path() -> Path:
    exe_suffix = ".exe" if os.name == "nt" else ""
    preferred = ROOT / "target" / "debug" / f"ravelc{exe_suffix}"
    if preferred.is_file():
        return preferred
    return ROOT / "target" / "debug" / f"ravel{exe_suffix}"


def ensure_ravelc() -> Path:
    result = subprocess.run(
        ["cargo", "build", "-p", "ravel-cli"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip())
    path = ravelc_path()
    if not path.is_file():
        raise RuntimeError(f"built ravel CLI not found at {relative(path)}")
    return path


def run_check(ravelc: Path, source_path: Path) -> dict[str, Any]:
    result = subprocess.run(
        [str(ravelc), "check", str(source_path), "--json"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{relative(source_path)} did not emit diagnostics JSON: {result.stderr.strip()}"
        ) from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(source_path)} diagnostics payload is not an object")
    if payload.get("ok") is True:
        raise ValueError(f"{relative(source_path)} unexpectedly passed check")
    return payload


def stage_from_diagnostic(phase: object, code: str) -> str:
    if phase == "parse" or code.startswith("RVL000"):
        return "parser"
    if code.startswith("RVL070"):
        return "protocol"
    if code.startswith("RVL080"):
        return "memory"
    return "checker"


def first_diagnostic(payload: dict[str, Any], source_path: Path) -> dict[str, Any]:
    diagnostics = payload.get("diagnostics")
    if not isinstance(diagnostics, list) or not diagnostics:
        raise ValueError(f"{relative(source_path)} has no diagnostics")
    diagnostic = diagnostics[0]
    if not isinstance(diagnostic, dict):
        raise ValueError(f"{relative(source_path)} first diagnostic is not an object")
    span = diagnostic.get("span")
    if not isinstance(span, dict):
        raise ValueError(f"{relative(source_path)} first diagnostic has no span")
    code = diagnostic.get("code")
    if not isinstance(code, str) or not code:
        raise ValueError(f"{relative(source_path)} first diagnostic has no code")
    return diagnostic


def case_id_for(path: Path) -> str:
    return f"repair_scale_{path.stem}"


def normalized_span_file(value: object, source_path: Path) -> str:
    if isinstance(value, str) and value:
        return value.replace("\\", "/")
    return relative(source_path)


def case_from_payload(source_path: Path, payload: dict[str, Any]) -> dict[str, Any]:
    diagnostic = first_diagnostic(payload, source_path)
    span = diagnostic["span"]
    code = str(diagnostic["code"])
    message = diagnostic.get("message")
    return {
        "case_id": case_id_for(source_path),
        "error_stage": stage_from_diagnostic(payload.get("phase"), code),
        "source_path": relative(source_path),
        "injected_artifact": None,
        "expected_signal": [code],
        "ground_truth_source_location": {
            "file": normalized_span_file(span.get("file"), source_path),
            "line": span.get("line") if isinstance(span.get("line"), int) else None,
            "column": span.get("column") if isinstance(span.get("column"), int) else None,
            "intent": message if isinstance(message, str) else code,
        },
        "ground_truth_generated_location": None,
        "trace_artifacts": [],
        "metric": "repair-scale diagnostic localization",
    }


def build_registry(case_paths: list[Path], ravelc: Path) -> tuple[dict[str, Any], list[str]]:
    cases: list[dict[str, Any]] = []
    errors: list[str] = []
    for source_path in case_paths:
        try:
            payload = run_check(ravelc, source_path)
            cases.append(case_from_payload(source_path, payload))
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    return {
        "schema": "ravel.trace_localization.v1",
        "description": (
            "Generated repair-scale trace registry from invalid examples. "
            "Cases are inputs for live trace/no-trace repair pilots, not repair results."
        ),
        "metrics": [
            "repair_success",
            "repair_iterations_delta",
            "token_cost",
            "failure_stage_breakdown",
        ],
        "cases": cases,
    }, errors


def summarize(
    *,
    registry: dict[str, Any],
    errors: list[str],
    out: Path,
    jsonl: Path,
    summary: Path,
    min_cases: int,
) -> dict[str, Any]:
    cases = registry["cases"]
    stage_counts = Counter(str(case.get("error_stage", "unknown")) for case in cases)
    code_counts = Counter(
        str(signal)
        for case in cases
        for signal in case.get("expected_signal", [])
        if isinstance(signal, str)
    )
    all_have_ground_truth = all(
        isinstance(case.get("ground_truth_source_location"), dict)
        and isinstance(case["ground_truth_source_location"].get("line"), int)
        and isinstance(case["ground_truth_source_location"].get("column"), int)
        for case in cases
    )
    return {
        "schema": "ravel.trace_repair_scale_registry.summary.v1",
        "registry": relative(out),
        "jsonl": relative(jsonl),
        "summary": relative(summary),
        "case_count": len(cases),
        "min_cases": min_cases,
        "case_ids": [str(case.get("case_id")) for case in cases],
        "stage_counts": dict(sorted(stage_counts.items())),
        "diagnostic_code_counts": dict(sorted(code_counts.items())),
        "errors": errors,
        "claim_boundary": (
            "This artifact proves only that a 20-case repair-scale registry can be "
            "derived from real compiler diagnostics. It is not a live LLM repair "
            "result and does not satisfy P5 by itself."
        ),
        "acceptance": {
            "min_cases_satisfied": len(cases) >= min_cases,
            "all_cases_have_ground_truth": all_have_ground_truth,
            "errors_zero": not errors,
        },
        "all_ok": len(cases) >= min_cases and all_have_ground_truth and not errors,
    }


def write_outputs(
    *,
    registry: dict[str, Any],
    out: Path,
    jsonl: Path,
    summary_path: Path,
    summary: dict[str, Any],
) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    jsonl.write_text(
        "".join(json.dumps(case, sort_keys=True) + "\n" for case in registry["cases"]),
        encoding="utf-8",
    )
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def resolve_paths(values: list[str]) -> list[Path]:
    paths = []
    for value in values:
        path = Path(value)
        paths.append(path if path.is_absolute() else ROOT / path)
    return paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a 20-case trace-repair scale registry from diagnostics",
    )
    parser.add_argument("--case", action="append", help="Invalid RavelHDL source path")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--ravelc", type=Path, help="Path to ravelc/ravel binary")
    parser.add_argument("--min-cases", type=int, default=20)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    case_values = args.case or DEFAULT_CASE_PATHS
    case_paths = resolve_paths(case_values)
    ravelc = args.ravelc if args.ravelc else ensure_ravelc()
    if not ravelc.is_absolute():
        ravelc = ROOT / ravelc
    registry, errors = build_registry(case_paths, ravelc)
    out = args.out if args.out.is_absolute() else ROOT / args.out
    jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl
    summary_path = args.summary if args.summary.is_absolute() else ROOT / args.summary
    summary = summarize(
        registry=registry,
        errors=errors,
        out=out,
        jsonl=jsonl,
        summary=summary_path,
        min_cases=args.min_cases,
    )
    write_outputs(
        registry=registry,
        out=out,
        jsonl=jsonl,
        summary_path=summary_path,
        summary=summary,
    )
    print(
        "Trace repair scale registry: "
        f"{summary['case_count']} cases, "
        f"all_ok={summary['all_ok']}, "
        f"summary {relative(summary_path)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
