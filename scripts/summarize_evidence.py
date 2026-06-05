#!/usr/bin/env python3
"""Summarize RavelHDL lint and simulation evidence artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            payload = json.loads(line)
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def lint_summary(iverilog: list[dict[str, Any]], verilator: list[dict[str, Any]]) -> dict[str, Any]:
    total = max(len(iverilog), len(verilator))
    return {
        "total_gates": total,
        "iverilog_ok": sum(1 for row in iverilog if row.get("ok") is True),
        "verilator_ok": sum(1 for row in verilator if row.get("ok") is True),
        "all_ok": bool(iverilog)
        and bool(verilator)
        and all(row.get("ok") is True for row in iverilog)
        and all(row.get("ok") is True for row in verilator),
    }


def sim_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tested = [
        row
        for row in rows
        if row.get("status") != "no_testbench"
        and (row.get("compile_ok") or row.get("run_ok") or row.get("failed_assertions", 0) > 0)
    ]
    passed = [
        row
        for row in tested
        if row.get("compile_ok") is True
        and row.get("run_ok") is True
        and row.get("failed_assertions", 0) == 0
    ]
    skipped = [row for row in rows if row.get("status") == "no_testbench"]
    return {
        "total_gates": len(rows),
        "total_testbenches": len(tested),
        "ok": len(passed),
        "failed": len(tested) - len(passed),
        "skipped_gates": len(skipped),
        "all_ok": bool(tested) and len(passed) == len(tested),
    }


def known_exceptions(
    iverilog: list[dict[str, Any]],
    verilator: list[dict[str, Any]],
    sim_rows: list[dict[str, Any]],
) -> list[dict[str, str]]:
    exceptions: list[dict[str, str]] = []
    for tool, rows in [("iverilog", iverilog), ("verilator", verilator)]:
        for row in rows:
            if row.get("ok") is False:
                exceptions.append(
                    {
                        "kind": "lint",
                        "tool": tool,
                        "gate": str(row.get("example_path", "")),
                        "status": str(row.get("status", "fail")),
                    }
                )
    for row in sim_rows:
        if row.get("status") == "no_testbench":
            continue
        if not (
            row.get("compile_ok") is True
            and row.get("run_ok") is True
            and row.get("failed_assertions", 0) == 0
        ):
            exceptions.append(
                {
                    "kind": "sim",
                    "tool": str(row.get("simulator", "")),
                    "gate": str(row.get("gate", "")),
                    "status": "fail",
                }
            )
    return exceptions


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize RavelHDL evidence JSONL files")
    parser.add_argument("--iverilog", type=Path, default=Path("build/evidence/iverilog.jsonl"))
    parser.add_argument("--verilator", type=Path, default=Path("build/evidence/verilator.jsonl"))
    parser.add_argument("--sim", type=Path, default=Path("build/evidence/sim_smoke.jsonl"))
    parser.add_argument("--summary", type=Path, default=Path("build/evidence/summary.json"))
    parser.add_argument("--sim-summary", type=Path, default=Path("build/evidence/sim_summary.json"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    iverilog_rows = read_jsonl(args.iverilog)
    verilator_rows = read_jsonl(args.verilator)
    sim_rows = read_jsonl(args.sim)

    lint = lint_summary(iverilog_rows, verilator_rows)
    sim = sim_summary(sim_rows)
    exceptions = known_exceptions(iverilog_rows, verilator_rows, sim_rows)
    summary = {
        "schema": "ravel.evidence.summary.v2",
        "lint": lint,
        "sim": sim,
        "known_exceptions": exceptions,
        "all_ok": lint["all_ok"] and sim["all_ok"],
    }

    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    args.sim_summary.write_text(
        json.dumps({"schema": "ravel.sim_smoke.summary.v1", **sim}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        "Evidence summary: "
        f"lint iverilog {lint['iverilog_ok']}/{lint['total_gates']}, "
        f"verilator {lint['verilator_ok']}/{lint['total_gates']}; "
        f"sim {sim['ok']}/{sim['total_testbenches']} "
        f"({sim['skipped_gates']} skipped)"
    )


if __name__ == "__main__":
    main()
