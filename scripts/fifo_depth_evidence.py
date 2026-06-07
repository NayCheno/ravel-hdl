#!/usr/bin/env python3
"""Generate and simulate compile-time FIFO depth variants.

This is D2 evidence for the current limited FIFO slice.  It intentionally
generates depth-specific source files from one template under build/ instead
of registering them as current gates: the current compiler supports a scalar
same-file parameter override slice, but not full FIFO semantics or structural
parameter recomputation for this FIFO template.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
COMMON_TB = ROOT / "tests" / "sim" / "fifo_randomized_tb.sv"
DEFAULT_OUT_DIR = ROOT / "build" / "evidence" / "fifo_depth"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "fifo_depth_summary.json"


@dataclass(frozen=True)
class FifoVariant:
    name: str
    module: str
    depth: int
    seed: int


VARIANTS = [
    FifoVariant("fifo_depth_2", "FifoDepth2", 2, 0x102),
    FifoVariant("fifo_depth_4", "FifoDepth4", 4, 0x104),
    FifoVariant("fifo_depth_16", "FifoDepth16", 16, 0x110),
]


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def render_fifo_source(variant: FifoVariant) -> str:
    return f"""\
// Generated D2 compile-time FIFO depth evidence fixture.
// Source template is shared across depth variants; only module name and
// BASE_DEPTH differ. This is not SV parameter override lowering.
module {variant.module} {{
  input clk: clock;
  input rst: reset;

  param DATA_W: u32 = 32;
  param BASE_DEPTH: u32 = {variant.depth};
  param DEPTH: u32 = BASE_DEPTH;
  param ADDR_W: u32 = log2ceil(DEPTH);
  param COUNT_W: u32 = ADDR_W + 1;

  stream in: input ready_valid<uDATA_W>;
  stream out: output ready_valid<uDATA_W>;

  memory data: sync_mem<uDATA_W, depth=DEPTH, read_latency=1, ports=2>;
  reg rptr: uADDR_W reset 0;
  reg wptr: uADDR_W reset 0;
  reg count: uCOUNT_W reset 0;
  reg read_data_reg: uDATA_W reset 0;

  drive in.ready = count < DEPTH ? 1 : 0;
  drive out.valid = count != 0 ? 1 : 0;
  drive out.data = read_data_reg;

  seq on rising(clk) reset rst {{
    when in.fire {{
      data.write(wptr, in.data);
      wptr := wptr + 1;
    }}

    when out.fire {{
      rptr := rptr + 1;
    }}

    count := count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0);

    read data[rptr] -> read_data_reg;
  }}
}}
"""


def render_tb_wrapper(variant: FifoVariant, sv_path: Path) -> str:
    return f"""\
`define FIFO_MODULE {variant.module}
`define FIFO_DEPTH {variant.depth}
`define FIFO_NAME "{variant.name}"
`define FIFO_SEED 32'h{variant.seed:08x}
`include "{relative(sv_path)}"
`include "{relative(COMMON_TB)}"
"""


def find_iverilog() -> str | None:
    found = shutil.which("iverilog")
    if found:
        return found

    for candidate in [
        Path(r"C:\iverilog\bin\iverilog.exe"),
        Path(r"C:\iverilog\bin\iverilog"),
    ]:
        if candidate.is_file():
            return str(candidate)
    return None


def vvp_for(iverilog: str) -> str:
    path = Path(iverilog)
    return str(path.parent / ("vvp.exe" if path.suffix == ".exe" else "vvp"))


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )


def run_variant(variant: FifoVariant, out_dir: Path, iverilog: str) -> dict[str, Any]:
    rvl_path = out_dir / f"{variant.name}.rvl"
    sv_path = out_dir / f"{variant.name}.sv"
    tb_path = out_dir / f"{variant.name}_tb.sv"
    vvp_path = out_dir / f"{variant.name}.vvp"

    rvl_path.write_text(render_fifo_source(variant), encoding="utf-8")
    tb_path.write_text(render_tb_wrapper(variant, sv_path), encoding="utf-8")

    result: dict[str, Any] = {
        "name": variant.name,
        "module": variant.module,
        "depth": variant.depth,
        "source": relative(rvl_path),
        "sv": relative(sv_path),
        "testbench": relative(tb_path),
        "common_testbench": relative(COMMON_TB),
        "simulator": "iverilog",
    }

    emit = run_command(
        [
            "cargo",
            "run",
            "-p",
            "ravel-cli",
            "--",
            "emit-sv",
            str(rvl_path),
            "-o",
            str(sv_path),
        ]
    )
    result["emit_ok"] = emit.returncode == 0
    if emit.returncode != 0:
        result.update(
            {
                "status": "emit_failed",
                "stderr": emit.stderr.strip().splitlines()[:8],
            }
        )
        return result

    compile_result = run_command(
        [
            iverilog,
            "-g2012",
            "-gno-assertions",
            "-I",
            str(ROOT),
            "-o",
            str(vvp_path),
            str(tb_path),
        ]
    )
    result["compile_ok"] = compile_result.returncode == 0
    if compile_result.returncode != 0:
        result.update(
            {
                "status": "compile_failed",
                "stderr": compile_result.stderr.strip().splitlines()[:8],
            }
        )
        return result

    run = run_command([vvp_for(iverilog), str(vvp_path)])
    stdout_lines = run.stdout.strip().splitlines()
    passed = any(line.strip() == f"PASS: {variant.name}" for line in stdout_lines)
    failed = any(line.startswith("FAIL:") for line in stdout_lines)
    result.update(
        {
            "run_ok": run.returncode == 0 and passed and not failed,
            "run_exit_code": run.returncode,
            "status": "passed" if run.returncode == 0 and passed and not failed else "failed",
            "stdout": stdout_lines[-16:],
            "stderr": run.stderr.strip().splitlines()[:8],
        }
    )
    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate FIFO depth simulation evidence")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    iverilog = find_iverilog()
    if iverilog is None:
        summary = {
            "schema": "ravel.fifo_depth_evidence.v1",
            "status": "skipped_no_simulator",
            "reason": "iverilog not found on PATH or in C:\\iverilog\\bin",
            "variants": [
                {
                    "name": variant.name,
                    "module": variant.module,
                    "depth": variant.depth,
                    "status": "skipped_no_simulator",
                }
                for variant in VARIANTS
            ],
        }
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print("FIFO depth evidence skipped: iverilog not found", file=sys.stderr)
        return 1

    results = [run_variant(variant, out_dir, iverilog) for variant in VARIANTS]
    passed = sum(1 for result in results if result.get("status") == "passed")
    summary = {
        "schema": "ravel.fifo_depth_evidence.v1",
        "source_template": "scripts/fifo_depth_evidence.py:render_fifo_source",
        "common_testbench": relative(COMMON_TB),
        "variant_depths": [variant.depth for variant in VARIANTS],
        "variants": results,
        "all_ok": passed == len(results),
    }
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        "FIFO depth evidence: "
        f"{passed}/{len(results)} variants passed, summary {relative(args.summary)}"
    )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
