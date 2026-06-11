#!/usr/bin/env python3
"""Generate synthesis/QoR smoke evidence for representative current gates.

The script always emits deterministic structural proxy metrics from generated
SystemVerilog. If Yosys is available on PATH, it also runs a small synthesis
smoke pass. When Yosys is unavailable, the summary is explicit about the skip
and marks QoR claims as unsupported by synthesis data.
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
DEFAULT_OUT = ROOT / "build" / "evidence" / "synthesis_qor_summary.json"
DEFAULT_SV_DIR = ROOT / "build" / "evidence" / "synthesis_qor" / "sv"
DEFAULT_TARGETS = [
    "examples/simple_adder.rvl",
    "examples/ready_valid_pipeline.rvl",
    "examples/param_fifo_depth.rvl",
    "examples/fsm_priority_arbiter_8.rvl",
    "examples/memory_accumulator.rvl",
]


@dataclass(frozen=True)
class Target:
    path: str
    category: str
    top_module: str


def module_name(example_path: str) -> str:
    return "".join(part.capitalize() for part in Path(example_path).stem.split("_"))


def target_category(example_path: str) -> str:
    stem = Path(example_path).stem
    if "pipeline" in stem:
        return "pipeline_latency"
    if "fifo" in stem:
        return "fifo_depth_tradeoff"
    if "arbiter" in stem:
        return "arbiter_area_scaling"
    if "memory" in stem:
        return "memory_area_tradeoff"
    return "pipelined_arithmetic"


def build_targets(paths: list[str]) -> list[Target]:
    return [
        Target(path=path, category=target_category(path), top_module=module_name(path))
        for path in paths
    ]


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def run(command: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def emit_sv(target: Target, sv_dir: Path) -> tuple[Path, subprocess.CompletedProcess[str]]:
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


def structural_metrics(sv_text: str) -> dict[str, int]:
    lines = sv_text.splitlines()
    return {
        "line_count": len(lines),
        "nonempty_line_count": sum(1 for line in lines if line.strip()),
        "module_count": len(re.findall(r"^\s*module\s+", sv_text, re.MULTILINE)),
        "always_ff_count": len(re.findall(r"\balways_ff\b", sv_text)),
        "always_comb_count": len(re.findall(r"\balways_comb\b", sv_text)),
        "assign_count": len(re.findall(r"^\s*assign\s+", sv_text, re.MULTILINE)),
        "localparam_count": len(re.findall(r"^\s*localparam\b", sv_text, re.MULTILINE)),
        "assertion_count": len(re.findall(r"\bassert\b", sv_text)),
    }


def latency_cycles(category: str) -> int | None:
    if category == "pipelined_arithmetic":
        return 0
    if category == "pipeline_latency":
        return 1
    if category in {"fifo_depth_tradeoff", "memory_area_tradeoff"}:
        return 1
    if category == "arbiter_area_scaling":
        return 1
    return None


def throughput_per_cycle(category: str) -> str | None:
    if category in {"pipelined_arithmetic", "pipeline_latency", "fifo_depth_tradeoff"}:
        return "1 item/cycle when ready"
    if category == "memory_area_tradeoff":
        return "1 memory operation/cycle in the supported slice"
    if category == "arbiter_area_scaling":
        return "1 grant/cycle in the supported slice"
    return None


def parse_yosys_metrics(output: str) -> dict[str, int | None]:
    cells = re.search(r"Number of cells:\s+(\d+)", output)
    wires = re.search(r"Number of wires:\s+(\d+)", output)
    bits = re.search(r"Number of wire bits:\s+(\d+)", output)
    return {
        "cell_count": int(cells.group(1)) if cells else None,
        "wire_count": int(wires.group(1)) if wires else None,
        "wire_bits": int(bits.group(1)) if bits else None,
    }


def synthesis_view(
    *,
    sv_path: Path,
    sv_text: str,
) -> tuple[Path, int]:
    """Create a synthesis-only SV view when inline SVA blocks Yosys read."""

    kept_lines: list[str] = []
    stripped = 0
    for line in sv_text.splitlines():
        if line.strip().startswith("assert property"):
            stripped += 1
            continue
        kept_lines.append(line)
    if stripped == 0:
        return sv_path, 0

    synth_path = sv_path.with_suffix(".synth.sv")
    synth_path.write_text("\n".join(kept_lines) + "\n", encoding="utf-8")
    return synth_path, stripped


def qor_metrics(
    category: str,
    structural: dict[str, int],
    *,
    synth_output: str = "",
    yosys_available: bool = False,
    extra_warnings: list[str] | None = None,
) -> dict[str, Any]:
    parsed = parse_yosys_metrics(synth_output) if synth_output else {
        "cell_count": None,
        "wire_count": None,
        "wire_bits": None,
    }
    warnings: list[str] = []
    if not yosys_available:
        warnings.append("Yosys unavailable; area/fmax metrics are null and QoR claims are disabled.")
    if extra_warnings:
        warnings.extend(extra_warnings)
    return {
        "area": None,
        "lut_count": None,
        "cell_count": parsed["cell_count"],
        "wire_count": parsed["wire_count"],
        "wire_bits": parsed["wire_bits"],
        "fmax_mhz": None,
        "latency_cycles": latency_cycles(category),
        "throughput": throughput_per_cycle(category),
        "warnings": warnings,
        "structural_proxy": structural,
    }


def run_yosys(yosys: str, sv_path: Path, top_module: str) -> tuple[bool, str, str, int]:
    start = time.perf_counter()
    command = [
        yosys,
        "-p",
        f"read_verilog -sv {sv_path.as_posix()}; hierarchy -check -top {top_module}; synth -top {top_module}; stat",
    ]
    result = run(command, timeout=240)
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    output = "\n".join(part for part in (result.stdout, result.stderr) if part.strip())
    return result.returncode == 0, output[-4000:], result.args[-1], elapsed_ms


def target_result(target: Target, sv_dir: Path, yosys: str | None) -> dict[str, Any]:
    sv_path, emit_result = emit_sv(target, sv_dir)
    row: dict[str, Any] = {
        "target": target.path,
        "category": target.category,
        "top_module": target.top_module,
        "sv_path": relative(sv_path),
        "synthesis_sv_path": None,
        "synthesis_view_assertions_stripped": 0,
        "synthesis_view_claim_boundary": (
            "QoR smoke may strip assertion-only SVA lines from the synthesis view; "
            "formal proof/read claims must use formal_yosys_summary.json."
        ),
        "emit_ok": emit_result.returncode == 0,
        "synth_status": "not_run",
        "synth_ok": None,
        "elapsed_ms": None,
        "structural_metrics": {},
        "yosys_command": None,
        "qor_metrics": {},
        "diagnostics": "",
    }
    if emit_result.returncode != 0:
        row["synth_status"] = "emit_failed"
        row["synth_ok"] = False
        row["diagnostics"] = (emit_result.stderr or emit_result.stdout)[-4000:]
        return row

    sv_text = sv_path.read_text(encoding="utf-8")
    row["structural_metrics"] = structural_metrics(sv_text)
    synth_sv_path, stripped_assertions = synthesis_view(sv_path=sv_path, sv_text=sv_text)
    row["synthesis_sv_path"] = relative(synth_sv_path)
    row["synthesis_view_assertions_stripped"] = stripped_assertions
    warnings: list[str] = []
    if stripped_assertions:
        warnings.append(
            "SVA assertion lines were stripped for synthesis-only QoR smoke; "
            "this row is not formal proof evidence."
        )
    if yosys is None:
        row["qor_metrics"] = qor_metrics(
            target.category,
            row["structural_metrics"],
            yosys_available=False,
            extra_warnings=warnings,
        )
        row["synth_status"] = "skipped_no_yosys"
        return row

    ok, output, command, elapsed_ms = run_yosys(yosys, synth_sv_path, target.top_module)
    row["synth_status"] = "passed" if ok else "failed"
    row["synth_ok"] = ok
    row["elapsed_ms"] = elapsed_ms
    row["yosys_command"] = command
    row["diagnostics"] = output
    row["qor_metrics"] = qor_metrics(
        target.category,
        row["structural_metrics"],
        synth_output=output,
        yosys_available=True,
        extra_warnings=warnings,
    )
    return row


def build_summary(targets: list[Target], sv_dir: Path) -> dict[str, Any]:
    yosys = shutil.which("yosys")
    rows = [target_result(target, sv_dir, yosys) for target in targets]
    categories = sorted({row["category"] for row in rows})
    synthesis_runs = sum(1 for row in rows if row["synth_status"] in {"passed", "failed"})
    synthesis_passed = sum(1 for row in rows if row["synth_status"] == "passed")
    synthesis_failed = sum(1 for row in rows if row["synth_status"] == "failed")
    synthesis_skipped = sum(1 for row in rows if row["synth_status"] == "skipped_no_yosys")
    all_emit_ok = all(row["emit_ok"] is True for row in rows)
    metric_rows = [row for row in rows if row["synth_status"] == "passed"]
    metrics_available = bool(metric_rows) and all(
        row["qor_metrics"].get("cell_count") is not None
        and row["qor_metrics"].get("wire_count") is not None
        and row["qor_metrics"].get("wire_bits") is not None
        for row in metric_rows
    )
    tool_skip_explicit = synthesis_skipped == len(rows) and synthesis_runs == 0
    synthesis_views_with_stripped_assertions = sum(
        1 for row in rows if int(row["synthesis_view_assertions_stripped"]) > 0
    )
    return {
        "schema": "ravel.synthesis_qor_smoke.v1",
        "target_count": len(rows),
        "yosys_available": yosys is not None,
        "synthesis_runs": synthesis_runs,
        "synthesis_passed": synthesis_passed,
        "synthesis_failed": synthesis_failed,
        "synthesis_skipped": synthesis_skipped,
        "synthesis_views_with_stripped_assertions": synthesis_views_with_stripped_assertions,
        "qor_task_categories": categories,
        "qor_result_schema": {
            "area": "number|null",
            "lut_count": "integer|null",
            "cell_count": "integer|null",
            "fmax_mhz": "number|null",
            "latency_cycles": "integer|null",
            "throughput": "string|null",
            "warnings": "string[]",
        },
        "qor_claim_status": (
            "synthesis_smoke_metrics_available"
            if synthesis_runs and synthesis_failed == 0 and metrics_available
            else "not_claimed_without_synthesis"
        ),
        "all_ok": all_emit_ok
        and synthesis_failed == 0
        and (metrics_available or tool_skip_explicit),
        "results": rows,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate synthesis/QoR smoke evidence")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--sv-dir", type=Path, default=DEFAULT_SV_DIR)
    parser.add_argument("--targets", nargs="*", default=DEFAULT_TARGETS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = build_summary(build_targets(args.targets), args.sv_dir)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        "Synthesis/QoR smoke: "
        f"{summary['target_count']} targets, "
        f"yosys_available={summary['yosys_available']}, "
        f"passed={summary['synthesis_passed']}, "
        f"skipped={summary['synthesis_skipped']}, "
        f"summary {args.out}"
    )


if __name__ == "__main__":
    main()
