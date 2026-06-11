#!/usr/bin/env python3
"""Classify live benchmark failures into actionable taxonomy rows."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

try:
    from analyze_results import diagnostic_codes, primary_failure
except ModuleNotFoundError:  # pragma: no cover - exercised when imported as scripts.*
    from scripts.analyze_results import diagnostic_codes, primary_failure


ROOT = Path(__file__).resolve().parents[1]

SCHEMA_ROW = "ravel.live_failure_taxonomy.result.v1"
SCHEMA_SUMMARY = "ravel.live_failure_taxonomy.summary.v1"
CLAIM_BOUNDARY = (
    "live_failure_taxonomy_is_descriptive_debug_evidence_not_a_benchmark_result"
)

DIAGNOSTIC_FAMILIES = {
    "RVL00": "parser",
    "RVL01": "declaration_reset_enum",
    "RVL02": "drive",
    "RVL03": "seq_control",
    "RVL04": "comb",
    "RVL05": "rhs_symbol",
    "RVL06": "expression_width",
    "RVL07": "ready_valid",
    "RVL08": "sync_memory",
    "RVL09": "hierarchy_instance",
}

SV_MARKERS = {
    "assign ": "sv_assign_keyword",
    "always @": "sv_always_block",
    "parameter ": "sv_parameter",
    "wire ": "sv_net_decl",
    "logic ": "sv_logic_decl",
    "endmodule": "sv_endmodule",
    "input [": "sv_packed_port",
    "output [": "sv_packed_port",
    "<=": "sv_nonblocking_assignment",
}
STRONG_SV_MARKERS = frozenset(
    {
        "sv_assign_keyword",
        "sv_always_block",
        "sv_parameter",
        "sv_logic_decl",
        "sv_endmodule",
        "sv_packed_port",
    }
)


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{relative(path)}:{line_no}: invalid JSONL row: {exc}") from exc
        if not isinstance(payload, dict):
            raise SystemExit(f"{relative(path)}:{line_no}: row must be a JSON object")
        rows.append(payload)
    return rows


def read_source(row: dict[str, Any]) -> str:
    raw = row.get("source_path")
    if not isinstance(raw, str) or not raw.strip():
        return ""
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT / path
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def source_markers(source: str) -> list[str]:
    lower = source.lower()
    markers = {label for pattern, label in SV_MARKERS.items() if pattern in lower}
    stripped = [line.strip() for line in source.splitlines() if line.strip()]
    if any(line.endswith(";") for line in stripped[:8]):
        markers.add("semicolon_header_or_port")
    if "{" in source and "}" in source:
        markers.add("brace_delimited_module")
    return sorted(markers)


def has_strong_sv_marker(markers: list[str]) -> bool:
    return any(marker in STRONG_SV_MARKERS for marker in markers)


def diagnostic_family(code: str | None) -> str | None:
    if not code:
        return None
    return DIAGNOSTIC_FAMILIES.get(code[:5], "unknown")


def classify_failure(
    row: dict[str, Any],
    codes: list[str],
    failure: str,
    markers: list[str],
) -> tuple[str, str]:
    if failure == "passed":
        return "passed", "No action needed for this row."
    if failure == "runner_failed":
        return (
            "runner_or_provider_failure",
            "Inspect provider/proxy/runner logs before using this row for quality metrics.",
        )
    if failure == "sim_failed":
        return (
            "simulation_behavior_failure",
            "Keep generated source for functional debugging; check pass alone is insufficient.",
        )
    if row.get("target") == "ravel" and has_strong_sv_marker(markers) and (
        failure == "parse_failed" or "RVL0002" in codes
    ):
        return (
            "ravel_syntax_drift_systemverilog_surface",
            "Strengthen prompt constraints against SystemVerilog syntax and add repair examples for canonical Ravel ports/drives.",
        )
    if failure == "parse_failed":
        return (
            "ravel_parse_failure",
            "Add prompt examples or repair rules for malformed Ravel surface syntax.",
        )
    if any(code in {"RVL0601", "RVL0614", "RVL0620"} for code in codes):
        return (
            "ravel_expression_width_or_helper_mismatch",
            "Add compact expression-width guidance and repair examples for helper calls, ternary conditions, and assignment compatibility.",
        )
    if any(code == "RVL0202" for code in codes):
        return (
            "ravel_interface_direction_violation",
            "Reinforce that input ports are read-only and ready/valid direction rules must follow the interface contract.",
        )
    if any(code in {"RVL0305", "RVL0306"} for code in codes):
        return (
            "ravel_seq_assignment_ownership",
            "Add repair feedback for duplicate sequential assignment ownership and mutually-exclusive branch limits.",
        )
    if failure == "check_failed":
        return (
            "ravel_check_failure_other",
            "Inspect diagnostics and add targeted repair examples before scaling this arm.",
        )
    if failure == "emit_failed":
        return (
            "emit_failure_after_check",
            "Treat as compiler/backend boundary evidence and inspect emitter diagnostics.",
        )
    return "unknown_failure", "Inspect raw row and generated source before using as paper evidence."


def taxonomy_rows(arms: list[tuple[str, Path]]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for arm_name, path in arms:
        for index, row in enumerate(load_jsonl(path), 1):
            source = read_source(row)
            markers = source_markers(source)
            codes = diagnostic_codes(row)
            failure = primary_failure(row)
            bucket, action = classify_failure(row, codes, failure, markers)
            primary_code = codes[0] if codes else None
            results.append(
                {
                    "schema": SCHEMA_ROW,
                    "arm": arm_name,
                    "row_index": index,
                    "task_id": str(row.get("task_id", "unknown")),
                    "category": row.get("category"),
                    "name": row.get("name"),
                    "target": row.get("target"),
                    "status": row.get("status", "unknown"),
                    "passed": failure == "passed",
                    "primary_failure": failure,
                    "failure_bucket": bucket,
                    "likely_action": action,
                    "diagnostic_codes": codes,
                    "primary_diagnostic_code": primary_code,
                    "primary_diagnostic_family": diagnostic_family(primary_code),
                    "source_markers": markers,
                    "source_path": row.get("source_path"),
                    "sim_status": row.get("sim_status"),
                    "repair_iters": int(row.get("repair_iters", row.get("repair_iterations", 0)) or 0),
                    "model_calls": int(row.get("model_calls", 0) or 0),
                    "model": row.get("model"),
                    "prompt_hash": row.get("prompt_hash"),
                    "prompt_interface_contract_hash": row.get("prompt_interface_contract_hash"),
                    "prompt_interface_contract_module": row.get("prompt_interface_contract_module"),
                    "claim_boundary": CLAIM_BOUNDARY,
                }
            )
    return results


def count_by(rows: list[dict[str, Any]], key: str) -> dict[str, int]:
    return dict(sorted(Counter(str(row[key]) for row in rows if row.get(key) is not None).items()))


def nested_arm_summary(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    by_arm: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        by_arm.setdefault(str(row["arm"]), []).append(row)
    summary: dict[str, dict[str, Any]] = {}
    for arm, arm_rows in sorted(by_arm.items()):
        code_counts: Counter[str] = Counter()
        marker_counts: Counter[str] = Counter()
        for row in arm_rows:
            code_counts.update(row.get("diagnostic_codes", []))
            marker_counts.update(row.get("source_markers", []))
        summary[arm] = {
            "row_count": len(arm_rows),
            "passed_count": sum(1 for row in arm_rows if row.get("passed") is True),
            "failed_count": sum(1 for row in arm_rows if row.get("passed") is not True),
            "runner_failed_count": sum(1 for row in arm_rows if row.get("primary_failure") == "runner_failed"),
            "failure_bucket_counts": count_by(arm_rows, "failure_bucket"),
            "primary_failure_counts": count_by(arm_rows, "primary_failure"),
            "diagnostic_code_counts": dict(sorted(code_counts.items())),
            "source_marker_counts": dict(sorted(marker_counts.items())),
            "total_repair_iters": sum(int(row.get("repair_iters", 0)) for row in arm_rows),
            "total_model_calls": sum(int(row.get("model_calls", 0)) for row in arm_rows),
        }
    return summary


def build_summary(rows: list[dict[str, Any]], inputs: list[str]) -> dict[str, Any]:
    code_counts: Counter[str] = Counter()
    marker_counts: Counter[str] = Counter()
    for row in rows:
        code_counts.update(row.get("diagnostic_codes", []))
        marker_counts.update(row.get("source_markers", []))
    failed = [row for row in rows if row.get("passed") is not True]
    return {
        "schema": SCHEMA_SUMMARY,
        "status": "taxonomy_available" if rows else "no_rows",
        "input_jsonl": inputs,
        "row_count": len(rows),
        "failed_row_count": len(failed),
        "passed_row_count": len(rows) - len(failed),
        "runner_failed_count": sum(1 for row in rows if row.get("primary_failure") == "runner_failed"),
        "arm_count": len({row.get("arm") for row in rows}),
        "failure_bucket_counts": count_by(rows, "failure_bucket"),
        "primary_failure_counts": count_by(rows, "primary_failure"),
        "diagnostic_code_counts": dict(sorted(code_counts.items())),
        "source_marker_counts": dict(sorted(marker_counts.items())),
        "arms": nested_arm_summary(rows),
        "acceptance": {
            "row_count_positive": bool(rows),
            "has_failure_rows": bool(failed),
            "all_rows_classified": all(row.get("failure_bucket") for row in rows),
            "runner_failed_count_zero": all(row.get("primary_failure") != "runner_failed" for row in rows),
        },
        "claim_boundary": CLAIM_BOUNDARY,
    }


def parse_arm(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("--arm must use NAME=PATH")
    name, raw_path = value.split("=", 1)
    name = name.strip()
    if not name:
        raise argparse.ArgumentTypeError("arm name must be non-empty")
    path = Path(raw_path.strip())
    if not path.is_absolute():
        path = ROOT / path
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"arm path does not exist: {raw_path}")
    return name, path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Classify live benchmark failures into actionable JSONL taxonomy rows."
    )
    parser.add_argument(
        "--arm",
        action="append",
        type=parse_arm,
        required=True,
        help="Arm descriptor NAME=PATH. Repeat for multiple live benchmark arms.",
    )
    parser.add_argument("--out-jsonl", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    return parser.parse_args()


def write_outputs(rows: list[dict[str, Any]], summary: dict[str, Any], out_jsonl: Path, summary_path: Path) -> None:
    out_jsonl = out_jsonl if out_jsonl.is_absolute() else ROOT / out_jsonl
    summary_path = summary_path if summary_path.is_absolute() else ROOT / summary_path
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    rows = taxonomy_rows(args.arm)
    summary = build_summary(rows, [relative(path) for _, path in args.arm])
    write_outputs(rows, summary, args.out_jsonl, args.summary)
    print(
        "live failure taxonomy: "
        f"{len(rows)} row(s), {summary['failed_row_count']} failure row(s), "
        f"wrote {relative(args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
