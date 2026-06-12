#!/usr/bin/env python3
"""Run Yosys SAT mutant-fail smoke evidence.

The fixtures in tests/fixtures/formal_mutants are intentionally invalid
negative controls. A successful row means Yosys read the fixture and the SAT
proof failed as expected by finding a counterexample. This is mutation
detection evidence for the proof harness, not a full proof of Ravel-generated
hardware.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_ROW = "ravel.formal_yosys_mutant.result.v1"
SCHEMA_SUMMARY = "ravel.formal_yosys_mutant.summary.v1"
FIXTURE_SCHEMA = "ravel.formal_yosys_mutant.fixture.v1"
DEFAULT_FIXTURE_DIR = ROOT / "tests" / "fixtures" / "formal_mutants"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "formal_yosys_mutants.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "formal_yosys_mutants_summary.json"


@dataclass(frozen=True)
class FormalMutant:
    case_id: str
    metadata_path: Path
    source_path: Path
    top_module: str
    property_class: str
    expected_status: str
    bounded_depth: int
    claim_boundary: str


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def run(command: list[str], timeout: int) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def resolve_tool(name: str, override: str | None) -> str | None:
    if override == "none":
        return None
    if override:
        return override
    return shutil.which(name)


def tool_version(tool: str | None) -> str:
    if tool is None:
        return "unavailable"
    try:
        result = run([tool, "-V"], timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "unavailable"
    lines = (result.stdout or result.stderr).strip().splitlines()
    return lines[0] if lines else "unavailable"


def quote_yosys_path(path: Path) -> str:
    return '"' + path.as_posix().replace('"', '\\"') + '"'


def load_mutants(fixture_dir: Path) -> list[FormalMutant]:
    mutants: list[FormalMutant] = []
    for metadata_path in sorted(fixture_dir.glob("*.json")):
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        if payload.get("schema") != FIXTURE_SCHEMA:
            raise ValueError(f"{metadata_path} has unsupported schema {payload.get('schema')!r}")
        source_path = ROOT / payload["source_path"]
        if not source_path.is_file():
            raise FileNotFoundError(source_path)
        mutants.append(
            FormalMutant(
                case_id=payload["case_id"],
                metadata_path=metadata_path,
                source_path=source_path,
                top_module=payload["top_module"],
                property_class=payload["property_class"],
                expected_status=payload["expected_status"],
                bounded_depth=int(payload.get("bounded_depth", 1)),
                claim_boundary=payload["claim_boundary"],
            )
        )
    return mutants


def yosys_read(
    *,
    yosys: str,
    source_path: Path,
    top_module: str,
    timeout: int,
) -> dict[str, Any]:
    start = time.perf_counter()
    script = (
        f"read_verilog -formal -sv {quote_yosys_path(source_path)}; "
        f"hierarchy -check -top {top_module}; proc; opt; check"
    )
    result = run([yosys, "-q", "-p", script], timeout=timeout)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "command": script,
        "elapsed_ms": elapsed_ms,
        "diagnostics": output[-4000:],
    }


def yosys_sat(
    *,
    yosys: str,
    source_path: Path,
    top_module: str,
    depth: int,
    timeout: int,
) -> dict[str, Any]:
    start = time.perf_counter()
    script = (
        f"read_verilog -formal -sv {quote_yosys_path(source_path)}; "
        f"prep -top {top_module}; "
        f"sat -seq {depth} -set-init-zero -prove-asserts -verify"
    )
    result = run([yosys, "-q", "-p", script], timeout=timeout)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return {
        "ok": result.returncode == 0,
        "returncode": result.returncode,
        "command": script,
        "elapsed_ms": elapsed_ms,
        "diagnostics": output[-4000:],
    }


def mutant_result(
    mutant: FormalMutant,
    *,
    yosys: str | None,
    timeout: int,
    depth_override: int | None,
) -> dict[str, Any]:
    depth = depth_override if depth_override is not None else mutant.bounded_depth
    row: dict[str, Any] = {
        "schema": SCHEMA_ROW,
        "case_id": mutant.case_id,
        "metadata_path": relative(mutant.metadata_path),
        "source_path": relative(mutant.source_path),
        "top_module": mutant.top_module,
        "property_class": mutant.property_class,
        "expected_status": mutant.expected_status,
        "bounded_depth": depth,
        "claim_boundary": mutant.claim_boundary,
        "yosys_available": yosys is not None,
        "yosys_version": tool_version(yosys),
        "read_status": "not_run",
        "read_ok": None,
        "read_returncode": None,
        "read_elapsed_ms": None,
        "read_command": None,
        "proof_status": "not_run",
        "proof_ok": None,
        "proof_returncode": None,
        "proof_elapsed_ms": None,
        "proof_command": None,
        "detected": None,
        "diagnostics": "",
    }
    if yosys is None:
        row["read_status"] = "skipped_no_yosys"
        row["proof_status"] = "skipped_no_yosys"
        return row

    try:
        read = yosys_read(
            yosys=yosys,
            source_path=mutant.source_path,
            top_module=mutant.top_module,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        row["read_status"] = "timeout"
        row["read_ok"] = False
        row["diagnostics"] = str(exc)[-4000:]
        return row
    row["read_ok"] = read["ok"]
    row["read_status"] = "passed" if read["ok"] else "failed"
    row["read_returncode"] = read["returncode"]
    row["read_elapsed_ms"] = read["elapsed_ms"]
    row["read_command"] = read["command"]
    row["diagnostics"] = read["diagnostics"]
    if not read["ok"]:
        row["proof_status"] = "skipped_yosys_read_failed"
        row["proof_ok"] = None
        row["detected"] = False
        return row

    try:
        proof = yosys_sat(
            yosys=yosys,
            source_path=mutant.source_path,
            top_module=mutant.top_module,
            depth=depth,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        row["proof_status"] = "timeout"
        row["proof_ok"] = False
        row["detected"] = False
        row["diagnostics"] = str(exc)[-4000:]
        return row

    row["proof_ok"] = proof["ok"]
    row["proof_status"] = "passed_unexpected" if proof["ok"] else "failed_expected"
    row["proof_returncode"] = proof["returncode"]
    row["proof_elapsed_ms"] = proof["elapsed_ms"]
    row["proof_command"] = proof["command"]
    row["detected"] = not proof["ok"]
    row["diagnostics"] = proof["diagnostics"]
    return row


def build_summary(rows: list[dict[str, Any]], *, yosys: str | None) -> dict[str, Any]:
    target_count = len(rows)
    detected_count = sum(1 for row in rows if row["detected"] is True)
    read_passed = sum(1 for row in rows if row["read_status"] == "passed")
    read_failed = sum(1 for row in rows if row["read_status"] == "failed")
    read_skipped = sum(1 for row in rows if str(row["read_status"]).startswith("skipped_"))
    proof_failed_expected = sum(1 for row in rows if row["proof_status"] == "failed_expected")
    proof_passed_unexpected = sum(1 for row in rows if row["proof_status"] == "passed_unexpected")
    proof_skipped = sum(
        1
        for row in rows
        if str(row["proof_status"]).startswith("skipped_") or row["proof_status"] == "not_run"
    )
    property_classes = sorted({row["property_class"] for row in rows})
    if target_count > 0 and detected_count == target_count:
        claim_status = "formal_yosys_mutants_detected"
    elif target_count > 0 and read_skipped == target_count:
        claim_status = "skipped_no_yosys_no_mutant_claim"
    else:
        claim_status = "formal_yosys_mutant_detection_incomplete"
    all_ok = (
        (detected_count == target_count and target_count > 0)
        or (read_skipped == target_count and target_count > 0)
    ) and read_failed == 0 and proof_passed_unexpected == 0
    return {
        "schema": SCHEMA_SUMMARY,
        "flow": "external_formal_mutant_fail_smoke",
        "claim_boundary": (
            "Rows are negative-control mutant fixtures. A detected row means "
            "Yosys SAT found an expected counterexample for the fixture. This "
            "does not prove Ravel-generated modules, does not provide induction "
            "or unbounded proof, and does not replace SymbiYosys evidence."
        ),
        "claim_status": claim_status,
        "tools": {
            "yosys_available": yosys is not None,
            "yosys": yosys,
            "yosys_version": tool_version(yosys),
        },
        "target_count": target_count,
        "property_classes": property_classes,
        "property_class_count": len(property_classes),
        "read_passed": read_passed,
        "read_failed": read_failed,
        "read_skipped": read_skipped,
        "proof_failed_expected": proof_failed_expected,
        "proof_passed_unexpected": proof_passed_unexpected,
        "proof_skipped_or_not_run": proof_skipped,
        "detected_count": detected_count,
        "undetected_count": sum(1 for row in rows if row["detected"] is False),
        "acceptance": {
            "all_ok": all_ok,
            "tool_skip_or_detection_is_explicit": claim_status
            in {
                "formal_yosys_mutants_detected",
                "skipped_no_yosys_no_mutant_claim",
                "formal_yosys_mutant_detection_incomplete",
            },
            "mutant_fail_detection_complete": target_count > 0
            and detected_count == target_count,
            "read_failures_zero": read_failed == 0,
            "unexpected_proof_passes_zero": proof_passed_unexpected == 0,
            "has_multiple_property_classes": len(property_classes) >= 3,
        },
        "all_ok": all_ok,
        "results": rows,
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Yosys SAT mutant-fail smoke evidence")
    parser.add_argument("--fixture-dir", type=Path, default=DEFAULT_FIXTURE_DIR)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--yosys", default=None, help="Path to yosys, or 'none' to force skip.")
    parser.add_argument("--depth", type=int, default=None, help="Override fixture bounded depth.")
    parser.add_argument("--timeout", type=int, default=120)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    yosys = resolve_tool("yosys", args.yosys)
    mutants = load_mutants(args.fixture_dir)
    rows = [
        mutant_result(
            mutant,
            yosys=yosys,
            timeout=args.timeout,
            depth_override=args.depth,
        )
        for mutant in mutants
    ]
    summary = build_summary(rows, yosys=yosys)
    write_jsonl(args.out_jsonl, rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        "Formal Yosys mutant smoke: "
        f"{summary['target_count']} fixtures, "
        f"yosys_available={summary['tools']['yosys_available']}, "
        f"detected={summary['detected_count']}, "
        f"claim_status={summary['claim_status']}, "
        f"summary {relative(args.summary)}"
    )
    if not summary["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
