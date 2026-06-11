#!/usr/bin/env python3
"""Generate external-formal tool readiness evidence.

This script is deliberately conservative. It emits SystemVerilog for a small
set of assertion-bearing current gates and records whether Yosys/SymbiYosys are
available. When proof tools or an explicit proof run are unavailable, the
summary is a skipped/readiness artifact, not a formal-proof claim. The optional
Yosys SAT path records bounded proof evidence only for the emitted assertions
and configured depth.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "ravel.formal_yosys_smoke.v1"
DEFAULT_OUT = ROOT / "build" / "evidence" / "formal_yosys_summary.json"
DEFAULT_SV_DIR = ROOT / "build" / "evidence" / "formal_yosys" / "sv"
DEFAULT_SBY_DIR = ROOT / "build" / "evidence" / "formal_yosys" / "sby"
DEFAULT_TARGETS = [
    "examples/ready_valid_register_slice.rvl",
    "examples/ready_valid_fifo4_register_seed.rvl",
    "examples/fsm_arbiter.rvl",
    "examples/fsm_round_robin_arbiter_2.rvl",
    "examples/fsm_priority_arbiter_4.rvl",
]

CLOCKED_ASSERT_RE = re.compile(
    r"^(?P<indent>\s*)assert\s+property\s*"
    r"\(@\(posedge\s+(?P<clock>[A-Za-z_$][A-Za-z0-9_$]*)\)\s+"
    r"disable\s+iff\s*\((?P<reset>[^)]+)\)\s+"
    r"\((?P<expr>.*)\)\);\s*$"
)


@dataclass(frozen=True)
class FormalTarget:
    path: str
    top_module: str
    property_class: str


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def module_name(example_path: str) -> str:
    source_path = ROOT / example_path
    if source_path.is_file():
        match = re.search(
            r"^\s*module\s+([A-Za-z_][A-Za-z0-9_]*)\s*\{",
            source_path.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        if match is not None:
            return match.group(1)
    return "".join(part.capitalize() for part in Path(example_path).stem.split("_"))


def property_class(example_path: str) -> str:
    stem = Path(example_path).stem
    if "register_slice" in stem:
        return "ready_valid_hold_safety"
    if "fifo" in stem:
        return "fifo_bounds_safety"
    if "round_robin" in stem:
        return "arbiter_rotation_safety"
    if "arbiter" in stem:
        return "arbiter_mutual_exclusion_safety"
    return "assertion_safety"


def build_targets(paths: list[str]) -> list[FormalTarget]:
    return [
        FormalTarget(path=path, top_module=module_name(path), property_class=property_class(path))
        for path in paths
    ]


def run(command: list[str], timeout: int = 180) -> subprocess.CompletedProcess[str]:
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


def tool_version(tool: str | None, args: list[str]) -> str:
    if tool is None:
        return "unavailable"
    try:
        result = run([tool, *args], timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "unavailable"
    lines = (result.stdout or result.stderr).strip().splitlines()
    return lines[0] if lines else "unavailable"


def emit_sv(target: FormalTarget, sv_dir: Path) -> tuple[Path, subprocess.CompletedProcess[str]]:
    sv_path = sv_dir / f"{Path(target.path).stem}.sv"
    sv_path.parent.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            "cargo",
            "run",
            "-p",
            "ravel-cli",
            "--",
            "emit-sv",
            target.path,
            "-o",
            str(sv_path),
        ],
        timeout=180,
    )
    return sv_path, result


def sv_assertion_metrics(sv_text: str) -> dict[str, int]:
    return {
        "line_count": len(sv_text.splitlines()),
        "module_count": len(re.findall(r"^\s*module\s+", sv_text, re.MULTILINE)),
        "assertion_count": len(re.findall(r"\bassert\b", sv_text)),
        "assert_property_count": len(re.findall(r"\bassert\s+property\b", sv_text)),
        "assume_count": len(re.findall(r"\bassume\b", sv_text)),
        "cover_count": len(re.findall(r"\bcover\b", sv_text)),
    }


def formal_read_view(*, sv_path: Path, sv_text: str) -> tuple[Path, int]:
    """Lower the supported clocked-SVA subset into Yosys-readable assertions."""

    lowered = 0
    output_lines: list[str] = []
    for line in sv_text.splitlines():
        match = CLOCKED_ASSERT_RE.match(line)
        if match is None:
            output_lines.append(line)
            continue
        indent = match.group("indent")
        clock = match.group("clock")
        reset = match.group("reset").strip()
        expr = match.group("expr").strip()
        output_lines.extend(
            [
                f"{indent}always @(posedge {clock}) begin",
                f"{indent}  if (!({reset})) begin",
                f"{indent}    assert ({expr});",
                f"{indent}  end",
                f"{indent}end",
            ]
        )
        lowered += 1

    if lowered == 0:
        return sv_path, 0

    formal_path = sv_path.with_suffix(".formal.sv")
    formal_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")
    return formal_path, lowered


def yosys_read(
    yosys: str,
    sv_path: Path,
    top_module: str,
) -> tuple[bool, str, str, int]:
    start = time.perf_counter()
    script = (
        f"read_verilog -formal -sv {sv_path.as_posix()}; "
        f"hierarchy -check -top {top_module}; proc; opt; check"
    )
    result = run([yosys, "-q", "-p", script], timeout=240)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, script, output[-4000:], elapsed_ms


def run_yosys_sat(
    yosys: str,
    sv_path: Path,
    top_module: str,
    depth: int,
    timeout: int,
) -> tuple[bool, str, str, int]:
    start = time.perf_counter()
    script = (
        f"read_verilog -formal -sv {sv_path.as_posix()}; "
        f"prep -top {top_module}; "
        f"sat -seq {depth} -set-init-zero -prove-asserts -verify"
    )
    result = run([yosys, "-q", "-p", script], timeout=timeout)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, script, output[-4000:], elapsed_ms


def write_sby_file(
    target: FormalTarget,
    sv_path: Path,
    sby_dir: Path,
    depth: int,
) -> Path:
    sby_path = sby_dir / f"{Path(target.path).stem}.sby"
    sby_path.parent.mkdir(parents=True, exist_ok=True)
    content = f"""[options]
mode bmc
depth {depth}

[engines]
smtbmc

[script]
read -formal -sv {relative(sv_path)}
prep -top {target.top_module}

[files]
{relative(sv_path)}
"""
    sby_path.write_text(content, encoding="utf-8")
    return sby_path


def run_sby(
    sby: str,
    sby_path: Path,
    timeout: int,
) -> tuple[bool, str, int]:
    start = time.perf_counter()
    result = run([sby, "-f", str(sby_path)], timeout=timeout)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, output[-4000:], elapsed_ms


def target_result(
    target: FormalTarget,
    sv_dir: Path,
    sby_dir: Path,
    *,
    yosys: str | None,
    sby: str | None,
    run_sby_proofs: bool,
    run_yosys_sat_proofs: bool,
    yosys_sat_depth: int,
    yosys_sat_timeout: int,
    sby_depth: int,
    sby_timeout: int,
) -> dict[str, Any]:
    sv_path, emit_result = emit_sv(target, sv_dir)
    row: dict[str, Any] = {
        "target": target.path,
        "top_module": target.top_module,
        "property_class": target.property_class,
        "sv_path": relative(sv_path),
        "formal_sv_path": None,
        "formal_view_assertions_lowered": 0,
        "formal_view_claim_boundary": (
            "For Yosys read readiness, the supported clocked-SVA subset may be "
            "lowered into clocked immediate assertions. Formal proof claims "
            "still require successful proof rows."
        ),
        "emit_ok": emit_result.returncode == 0,
        "sv_assertion_metrics": {},
        "yosys_read_status": "not_run",
        "yosys_read_ok": None,
        "yosys_elapsed_ms": None,
        "yosys_command": None,
        "sby_path": None,
        "yosys_sat_status": "not_run",
        "yosys_sat_ok": None,
        "yosys_sat_depth": None,
        "yosys_sat_elapsed_ms": None,
        "yosys_sat_command": None,
        "proof_status": "not_run",
        "proof_ok": None,
        "proof_elapsed_ms": None,
        "diagnostics": "",
    }
    if emit_result.returncode != 0:
        row["yosys_read_status"] = "skipped_emit_failed"
        row["proof_status"] = "skipped_emit_failed"
        row["diagnostics"] = (emit_result.stderr or emit_result.stdout)[-4000:]
        return row

    sv_text = sv_path.read_text(encoding="utf-8")
    row["sv_assertion_metrics"] = sv_assertion_metrics(sv_text)
    formal_sv_path, lowered_assertions = formal_read_view(sv_path=sv_path, sv_text=sv_text)
    row["formal_sv_path"] = relative(formal_sv_path)
    row["formal_view_assertions_lowered"] = lowered_assertions

    if yosys is None:
        row["yosys_read_status"] = "skipped_no_yosys"
        row["proof_status"] = "skipped_no_yosys"
        return row

    read_ok, script, diagnostics, elapsed_ms = yosys_read(
        yosys, formal_sv_path, target.top_module
    )
    row["yosys_read_ok"] = read_ok
    row["yosys_read_status"] = "passed" if read_ok else "failed"
    row["yosys_elapsed_ms"] = elapsed_ms
    row["yosys_command"] = script
    row["diagnostics"] = diagnostics
    if not read_ok:
        row["proof_status"] = "skipped_yosys_read_failed"
        return row

    sby_path = write_sby_file(target, formal_sv_path, sby_dir, sby_depth)
    row["sby_path"] = relative(sby_path)
    if run_yosys_sat_proofs:
        proof_ok, sat_script, proof_diagnostics, proof_elapsed_ms = run_yosys_sat(
            yosys,
            formal_sv_path,
            target.top_module,
            yosys_sat_depth,
            yosys_sat_timeout,
        )
        row["yosys_sat_ok"] = proof_ok
        row["yosys_sat_status"] = "passed" if proof_ok else "failed"
        row["yosys_sat_depth"] = yosys_sat_depth
        row["yosys_sat_elapsed_ms"] = proof_elapsed_ms
        row["yosys_sat_command"] = sat_script
        row["proof_ok"] = proof_ok
        row["proof_status"] = "passed" if proof_ok else "failed"
        row["proof_elapsed_ms"] = proof_elapsed_ms
        row["diagnostics"] = proof_diagnostics
        return row

    if sby is None:
        row["proof_status"] = "skipped_no_symbiyosys"
        return row
    if not run_sby_proofs:
        row["proof_status"] = "not_run_requires_run_sby"
        return row

    proof_ok, proof_diagnostics, proof_elapsed_ms = run_sby(sby, sby_path, sby_timeout)
    row["proof_ok"] = proof_ok
    row["proof_status"] = "passed" if proof_ok else "failed"
    row["proof_elapsed_ms"] = proof_elapsed_ms
    row["diagnostics"] = proof_diagnostics
    return row


def claim_status(
    *,
    yosys: str | None,
    sby: str | None,
    run_sby_proofs: bool,
    run_yosys_sat_proofs: bool,
    proof_failures: int,
    proof_passes: int,
) -> str:
    if yosys is None:
        return "skipped_no_yosys_no_formal_claim"
    if run_yosys_sat_proofs:
        if proof_failures:
            return "bounded_yosys_sat_failed_no_formal_claim"
        if proof_passes:
            return "bounded_yosys_sat_results_available"
        return "bounded_yosys_sat_not_run_no_formal_claim"
    if sby is None:
        return "readiness_only_no_symbiyosys_no_formal_claim"
    if not run_sby_proofs:
        return "readiness_only_sby_not_run_no_formal_claim"
    if proof_failures:
        return "bounded_sby_attempts_failed_no_formal_claim"
    if proof_passes:
        return "bounded_sby_results_available"
    return "no_formal_proof_claim"


def build_summary(
    targets: list[FormalTarget],
    sv_dir: Path,
    sby_dir: Path,
    *,
    yosys: str | None,
    sby: str | None,
    run_sby_proofs: bool,
    run_yosys_sat_proofs: bool,
    yosys_sat_depth: int,
    yosys_sat_timeout: int,
    sby_depth: int,
    sby_timeout: int,
) -> dict[str, Any]:
    rows = [
        target_result(
            target,
            sv_dir,
            sby_dir,
            yosys=yosys,
            sby=sby,
            run_sby_proofs=run_sby_proofs,
            run_yosys_sat_proofs=run_yosys_sat_proofs,
            yosys_sat_depth=yosys_sat_depth,
            yosys_sat_timeout=yosys_sat_timeout,
            sby_depth=sby_depth,
            sby_timeout=sby_timeout,
        )
        for target in targets
    ]
    emit_failures = sum(1 for row in rows if row["emit_ok"] is not True)
    yosys_read_failures = sum(1 for row in rows if row["yosys_read_status"] == "failed")
    proof_failures = sum(1 for row in rows if row["proof_status"] == "failed")
    proof_passes = sum(1 for row in rows if row["proof_status"] == "passed")
    assertion_bearing_targets = sum(
        1 for row in rows if row["sv_assertion_metrics"].get("assertion_count", 0) > 0
    )
    formal_view_assertions_lowered = sum(
        int(row.get("formal_view_assertions_lowered", 0)) for row in rows
    )
    classes = sorted({target.property_class for target in targets})
    status = claim_status(
        yosys=yosys,
        sby=sby,
        run_sby_proofs=run_sby_proofs,
        run_yosys_sat_proofs=run_yosys_sat_proofs,
        proof_failures=proof_failures,
        proof_passes=proof_passes,
    )
    all_ok = emit_failures == 0 and yosys_read_failures == 0 and proof_failures == 0
    return {
        "schema": SCHEMA,
        "flow": "external_formal_readiness",
        "claim_boundary": (
            "This summary records Yosys/SymbiYosys readiness, optional bounded "
            "Yosys SAT attempts, and optional bounded SBY attempts. Skipped or "
            "readiness-only rows are not formal proof evidence. Bounded SAT/SBY "
            "passes are depth-limited evidence for the emitted assertions, not "
            "unbounded proof or equivalence evidence."
        ),
        "claim_status": status,
        "tools": {
            "yosys_available": yosys is not None,
            "symbiyosys_available": sby is not None,
            "yosys": yosys,
            "symbiyosys": sby,
            "yosys_version": tool_version(yosys, ["-V"]),
            "symbiyosys_version": tool_version(sby, ["--version"]),
        },
        "run_sby_proofs": run_sby_proofs,
        "sby_depth": sby_depth,
        "run_yosys_sat_proofs": run_yosys_sat_proofs,
        "yosys_sat_depth": yosys_sat_depth,
        "target_count": len(rows),
        "property_classes": classes,
        "property_class_count": len(classes),
        "assertion_bearing_targets": assertion_bearing_targets,
        "formal_view_assertions_lowered": formal_view_assertions_lowered,
        "yosys_read_passed": sum(1 for row in rows if row["yosys_read_status"] == "passed"),
        "yosys_read_failed": yosys_read_failures,
        "yosys_read_skipped": sum(
            1 for row in rows if str(row["yosys_read_status"]).startswith("skipped_")
        ),
        "proof_passed": proof_passes,
        "proof_failed": proof_failures,
        "proof_skipped_or_not_run": sum(
            1 for row in rows if row["proof_status"] != "passed" and row["proof_status"] != "failed"
        ),
        "yosys_sat_passed": sum(1 for row in rows if row["yosys_sat_status"] == "passed"),
        "yosys_sat_failed": sum(1 for row in rows if row["yosys_sat_status"] == "failed"),
        "yosys_sat_skipped_or_not_run": sum(
            1 for row in rows if row["yosys_sat_status"] != "passed" and row["yosys_sat_status"] != "failed"
        ),
        "acceptance": {
            "all_ok": all_ok,
            "emit_failures_zero": emit_failures == 0,
            "yosys_read_failures_zero": yosys_read_failures == 0,
            "proof_failures_zero": proof_failures == 0,
            "tool_skip_or_readiness_is_explicit": status.endswith("no_formal_claim")
            or status == "bounded_sby_results_available"
            or status == "bounded_yosys_sat_results_available",
            "bounded_sat_passes_when_requested": (
                not run_yosys_sat_proofs
                or (proof_failures == 0 and proof_passes == len(rows) and len(rows) > 0)
            ),
            "has_assertion_bearing_targets": assertion_bearing_targets > 0,
            "formal_view_lowered_assertions": formal_view_assertions_lowered > 0,
        },
        "all_ok": all_ok,
        "results": rows,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Yosys/SymbiYosys formal-readiness smoke evidence"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sv-dir", type=Path, default=DEFAULT_SV_DIR)
    parser.add_argument("--sby-dir", type=Path, default=DEFAULT_SBY_DIR)
    parser.add_argument("--targets", nargs="*", default=DEFAULT_TARGETS)
    parser.add_argument(
        "--yosys",
        default=None,
        help="Path to yosys, or 'none' to force unavailable for tests.",
    )
    parser.add_argument(
        "--sby",
        default=None,
        help="Path to SymbiYosys sby, or 'none' to force unavailable for tests.",
    )
    parser.add_argument(
        "--run-sby",
        action="store_true",
        help="Run generated SBY files when sby is available. Default records readiness only.",
    )
    parser.add_argument(
        "--run-yosys-sat",
        action="store_true",
        help=(
            "Run Yosys built-in bounded SAT with -prove-asserts after formal-read "
            "succeeds. This records depth-limited evidence, not unbounded proof."
        ),
    )
    parser.add_argument("--yosys-sat-depth", type=int, default=6)
    parser.add_argument("--yosys-sat-timeout", type=int, default=240)
    parser.add_argument("--sby-depth", type=int, default=6)
    parser.add_argument("--sby-timeout", type=int, default=240)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    yosys = resolve_tool("yosys", args.yosys)
    sby = resolve_tool("sby", args.sby)
    payload = build_summary(
        build_targets(args.targets),
        args.sv_dir,
        args.sby_dir,
        yosys=yosys,
        sby=sby,
        run_sby_proofs=args.run_sby,
        run_yosys_sat_proofs=args.run_yosys_sat,
        yosys_sat_depth=args.yosys_sat_depth,
        yosys_sat_timeout=args.yosys_sat_timeout,
        sby_depth=args.sby_depth,
        sby_timeout=args.sby_timeout,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(
        "Formal Yosys smoke: "
        f"{payload['target_count']} targets, "
        f"yosys_available={payload['tools']['yosys_available']}, "
        f"symbiyosys_available={payload['tools']['symbiyosys_available']}, "
        f"run_yosys_sat={payload['run_yosys_sat_proofs']}, "
        f"claim_status={payload['claim_status']}, "
        f"summary {relative(args.out)}"
    )
    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
