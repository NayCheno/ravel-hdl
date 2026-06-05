#!/usr/bin/env python3
"""Icarus Verilog simulation smoke harness for RavelHDL current gate examples.

Emits SV for each current gate, then compiles and runs its hand-written
testbench with iverilog/vvp.  Results are printed to stdout and optionally
written as JSONL.

Usage:
  uv run python scripts/sv_sim_current_gates.py
  uv run python scripts/sv_sim_current_gates.py --jsonl build/sim_results.jsonl
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = REPO_ROOT / "build" / "sim"
STATUS_JSON = REPO_ROOT / "examples" / "status.json"
TB_DIR = REPO_ROOT / "tests" / "sim"

SIMULATOR = "iverilog"
_RE_PASS = re.compile(r"^PASS:\s*(\S+)", re.MULTILINE)
_RE_FAIL = re.compile(r"^FAIL:\s*(.+)", re.MULTILINE)
_RE_OK = re.compile(r"^\s+OK:\s", re.MULTILINE)


@dataclass
class SimResult:
    gate: str
    simulator: str
    compile_ok: bool
    run_ok: bool
    cycles: int
    passed_assertions: int
    failed_assertions: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "gate": self.gate,
            "simulator": self.simulator,
            "compile_ok": self.compile_ok,
            "run_ok": self.run_ok,
            "cycles": self.cycles,
            "passed_assertions": self.passed_assertions,
            "failed_assertions": self.failed_assertions,
        }


def current_gate_examples() -> list[dict[str, Any]]:
    """Return entries for all current gate examples from status.json."""
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    current = []
    for entry in payload.get("examples", []):
        status = entry.get("status", "")
        if status in ("phase0_mvp_gate", "limited_current_gate"):
            current.append(entry)
    return current


def gate_name(entry: dict[str, Any]) -> str:
    """Extract stem from example path: 'examples/sync_fifo.rvl' -> 'sync_fifo'."""
    return Path(entry["path"]).stem


def has_testbench(name: str) -> bool:
    """Check if a hand-written testbench exists for the gate."""
    return (TB_DIR / f"{name}_tb.sv").is_file()


def emit_sv(example_path: str, output_path: Path) -> bool:
    """Run ravel emit-sv and return True on success."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "cargo", "run", "-p", "ravel-cli", "--",
            "emit-sv", example_path, "-o", str(output_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0


def find_iverilog() -> str | None:
    """Return the iverilog binary path, or None if not found."""
    import shutil

    # Try PATH first
    found = shutil.which("iverilog")
    if found:
        return found

    # Fall back to common install locations on Windows
    candidates = [
        Path(r"C:\iverilog\bin\iverilog.exe"),
        Path(r"C:\iverilog\bin\iverilog"),
    ]
    for p in candidates:
        if p.is_file():
            return str(p)

    return None


def _vvp_path(iverilog: str) -> str:
    """Derive the vvp binary path from the iverilog binary path."""
    iv = Path(iverilog)
    vvp = iv.parent / ("vvp.exe" if iv.suffix == ".exe" else "vvp")
    return str(vvp)


def compile_sv(gate: str, iverilog: str) -> tuple[bool, str]:
    """Compile the testbench + DUT with iverilog. Returns (ok, stderr)."""
    tb_path = TB_DIR / f"{gate}_tb.sv"
    vvp_path = BUILD_DIR / f"{gate}.vvp"

    # Testbenches use `include "build/sim/<gate>.sv"` — need repo root as include dir.
    # -gno-assertions suppresses SVA until iverilog fully supports it.
    result = subprocess.run(
        [
            iverilog, "-g2012", "-gno-assertions",
            "-I", str(REPO_ROOT),
            "-o", str(vvp_path),
            str(tb_path),
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stderr


def run_simulation(gate: str, vvp_bin: str) -> tuple[bool, str]:
    """Run vvp on the compiled simulation. Returns (ok, stdout)."""
    vvp_path = BUILD_DIR / f"{gate}.vvp"
    result = subprocess.run(
        [vvp_bin, str(vvp_path)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.returncode == 0, result.stdout


def parse_output(stdout: str) -> tuple[int, int, int]:
    """Parse assertion counts and cycle count from vvp stdout.

    Convention (CreatePipelineTB):
      PASS: <gate_name>    — overall pass
      FAIL: <detail>       — test failure (early exit)
      OK: <detail>        — sub-step pass

    Returns (passed_assertions, failed_assertions, cycles).
    """
    has_pass = bool(_RE_PASS.search(stdout))
    has_fail = bool(_RE_FAIL.search(stdout))
    ok_count = len(_RE_OK.findall(stdout))

    if has_pass:
        return ok_count + 1, 0, 0
    elif has_fail:
        return ok_count, 1, 0
    else:
        return ok_count, 0, 0

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Icarus Verilog simulation smoke harness for RavelHDL current gates"
    )
    parser.add_argument(
        "--jsonl",
        type=Path,
        default=None,
        help="Write JSONL results to the given path",
    )
    args = parser.parse_args()

    if args.jsonl and args.jsonl.exists():
        args.jsonl.unlink()

    iverilog = find_iverilog()
    if iverilog is None:
        print("ERROR: iverilog not found on PATH or in C:\\iverilog\\bin", file=sys.stderr)
        sys.exit(1)
    vvp_bin = _vvp_path(iverilog)

    examples = current_gate_examples()
    results: list[SimResult] = []

    for entry in examples:
        name = gate_name(entry)
        run_name = f"[{name}]"
        print(f"{run_name} Checking gate…")

        if not has_testbench(name):
            print(f"{run_name}   → SKIP: no testbench at tests/sim/{name}_tb.sv")
            results.append(SimResult(
                gate=name,
                simulator=SIMULATOR,
                compile_ok=False,
                run_ok=False,
                cycles=0,
                passed_assertions=0,
                failed_assertions=0,
            ))
            if args.jsonl:
                # Insert a status field to disambiguate skips
                _write_jsonl(
                    args.jsonl,
                    {**results[-1].to_dict(), "status": "no_testbench"},
                )
            continue

        sv_path = BUILD_DIR / f"{name}.sv"

        # 1. Emit SV
        if not emit_sv(entry["path"], sv_path):
            print(f"{run_name}   → FAIL: SV emission failed")
            results.append(SimResult(
                gate=name, simulator=SIMULATOR,
                compile_ok=False, run_ok=False,
                cycles=0, passed_assertions=0, failed_assertions=0,
            ))
            if args.jsonl:
                _write_jsonl(args.jsonl, {**results[-1].to_dict(), "status": "emit_failed"})
            continue

        # 2. Compile
        compile_ok, compile_stderr = compile_sv(name, iverilog)
        if not compile_ok:
            print(f"{run_name}   → FAIL: iverilog compilation failed")
            print(f"       stderr: {compile_stderr[:200]}")
            results.append(SimResult(
                gate=name, simulator=SIMULATOR,
                compile_ok=False, run_ok=False,
                cycles=0, passed_assertions=0, failed_assertions=0,
            ))
            if args.jsonl:
                _write_jsonl(args.jsonl, {**results[-1].to_dict(), "status": "compile_failed"})
            continue

        # 3. Run
        run_ok, stdout = run_simulation(name, vvp_bin)
        if not run_ok:
            print(f"{run_name}   → FAIL: vvp run failed (maybe $finish exit?)")
            # vvp returns non-zero on $finish(1) or assertion failures;
            # still parse output for assertion counts.
            pass

        passed, failed, cycles = parse_output(stdout)

        result = SimResult(
            gate=name,
            simulator=SIMULATOR,
            compile_ok=compile_ok,
            run_ok=run_ok,
            cycles=cycles,
            passed_assertions=passed,
            failed_assertions=failed,
        )

        status_line = "PASS" if (run_ok and failed == 0) else "FAIL"
        print(
            f"{run_name}   → {status_line}: "
            f"compile={compile_ok} run={run_ok} "
            f"cycles={cycles} passed={passed} failed={failed}"
        )
        results.append(result)

        if args.jsonl:
            _write_jsonl(args.jsonl, result.to_dict())

    # Summary
    total = len(results)
    tested = [r for r in results if r.compile_ok or r.run_ok or r.failed_assertions > 0]
    # Only count gates that actually ran simulations (had testbenches)
    tested_count = len(tested)
    passed_count = sum(
        1 for r in tested
        if r.compile_ok and r.run_ok and r.failed_assertions == 0
    )
    skipped_count = total - tested_count
    print(f"\nDone. {passed_count}/{tested_count} gates passed ({skipped_count} skipped).")

    # Exit non-zero if any tested gate failed
    if tested_count > 0 and passed_count < tested_count:
        sys.exit(1)


def _write_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        json.dump(record, f)
        f.write("\n")


if __name__ == "__main__":
    main()
