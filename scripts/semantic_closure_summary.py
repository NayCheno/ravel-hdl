#!/usr/bin/env python3
"""Aggregate current-slice semantic-closure evidence.

This gate is intentionally scoped to the current examples/status.json gates.
It does not claim full language semantics; it records whether the supported
current slice has parser-v1 parity, complete goldens, typed-expression coverage,
formatter/emitter artifacts, and trace consistency.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ROW_SCHEMA = "ravel.semantic_closure.result.v1"
SUMMARY_SCHEMA = "ravel.semantic_closure.summary.v1"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "semantic_closure_summary.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "semantic_closure_summary.json"
STATUS_JSON = ROOT / "examples" / "status.json"

CHECKS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "artifact_golden_closure",
        ("uv", "run", "python", "scripts/check_current_gate_artifacts.py"),
    ),
    (
        "parser_v1_current_gates",
        ("uv", "run", "python", "scripts/check_parser_v1_current_gates.py"),
    ),
    (
        "expression_support_matrix",
        ("uv", "run", "python", "scripts/check_expression_support_matrix.py"),
    ),
)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def current_gate_count() -> int:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    examples = payload.get("examples", [])
    if not isinstance(examples, list):
        return 0
    return sum(
        1
        for entry in examples
        if isinstance(entry, dict)
        and entry.get("status") in {"phase0_mvp_gate", "limited_current_gate"}
    )


def run_check(name: str, argv: tuple[str, ...], timeout: int) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        result = subprocess.run(
            list(argv),
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        returncode: int | None = result.returncode
        stdout = result.stdout
        stderr = result.stderr
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        returncode = None
        stdout = (exc.stdout or b"").decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        stderr = (exc.stderr or b"").decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        stderr += f"\nsemantic closure check timed out after {timeout} seconds\n"
        timed_out = True
    duration = round(time.perf_counter() - start, 3)
    return {
        "schema": ROW_SCHEMA,
        "check": name,
        "command": " ".join(argv),
        "status": "timeout" if timed_out else ("passed" if returncode == 0 else "failed"),
        "returncode": returncode,
        "duration_seconds": duration,
        "stdout_tail": stdout[-2000:],
        "stderr_tail": stderr[-2000:],
    }


def acceptance(rows: list[dict[str, Any]]) -> dict[str, bool]:
    by_name = {str(row.get("check")): row for row in rows}
    artifact_ok = by_name.get("artifact_golden_closure", {}).get("status") == "passed"
    parser_ok = by_name.get("parser_v1_current_gates", {}).get("status") == "passed"
    expr_ok = by_name.get("expression_support_matrix", {}).get("status") == "passed"
    return {
        "artifact_golden_closure_passed": artifact_ok,
        "parser_v1_current_gates_passed": parser_ok,
        "expression_support_matrix_passed": expr_ok,
        "formatter_emitter_typed_ast_trace_covered": artifact_ok,
        "current_slice_semantic_closure_satisfied": artifact_ok and parser_ok and expr_ok,
    }


def build_summary(rows: list[dict[str, Any]], *, gate_count: int) -> dict[str, Any]:
    flags = acceptance(rows)
    return {
        "schema": SUMMARY_SCHEMA,
        "generated_at_utc": utc_now(),
        "status_json": relative(STATUS_JSON),
        "current_gate_count": gate_count,
        "check_count": len(rows),
        "passed_check_count": sum(1 for row in rows if row.get("status") == "passed"),
        "failed_check_count": sum(1 for row in rows if row.get("status") == "failed"),
        "timeout_check_count": sum(1 for row in rows if row.get("status") == "timeout"),
        "acceptance": flags,
        "all_ok": flags["current_slice_semantic_closure_satisfied"],
        "claim_boundary": (
            "This summary is semantic-closure evidence for examples marked "
            "phase0_mvp_gate or limited_current_gate in examples/status.json. "
            "It is not a full-language semantic completeness claim."
        ),
        "results": rows,
    }


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize current-slice semantic closure")
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--timeout-seconds", type=int, default=240)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    rows = [run_check(name, argv, args.timeout_seconds) for name, argv in CHECKS]
    summary = build_summary(rows, gate_count=current_gate_count())
    out_jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl
    summary_path = args.summary if args.summary.is_absolute() else ROOT / args.summary
    write_jsonl(out_jsonl, rows)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "Semantic closure summary: "
        f"{summary['passed_check_count']}/{summary['check_count']} checks passed, "
        f"summary {relative(summary_path)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
