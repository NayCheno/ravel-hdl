#!/usr/bin/env python3
"""Optional SystemVerilog lint gate for RavelHDL current gate examples.

Emits SV for each current gate example and optionally runs an external
SV parser/linter (iverilog, verilator, or yosys) to validate syntax.

Usage:
  uv run python scripts/sv_lint_current_gates.py              # emit only
  uv run python scripts/sv_lint_current_gates.py --lint iverilog
  uv run python scripts/sv_lint_current_gates.py --lint verilator
  uv run python scripts/sv_lint_current_gates.py --lint yosys --jsonl build/sv_lint.jsonl
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = REPO_ROOT / "build" / "sv_lint"
STATUS_JSON = REPO_ROOT / "examples" / "status.json"


@dataclass
class LintResult:
    example_path: str
    sv_path: str
    sv_lint_tool: str | None
    sv_lint_ok: bool
    sv_lint_diagnostics: list[str] = field(default_factory=list)
    emit_ok: bool = False
    elapsed_ms: int = 0

    def payload(self) -> dict[str, object]:
        return {
            "example_path": self.example_path,
            "status": "ok" if (self.emit_ok and self.sv_lint_ok) else "fail",
            "tool": self.sv_lint_tool,
            "ok": self.emit_ok and self.sv_lint_ok,
            "sv_path": self.sv_path,
            "diagnostics": self.sv_lint_diagnostics,
            "elapsed_ms": self.elapsed_ms,
        }


def current_gate_examples() -> list[str]:
    """Return paths of all current gate examples from status.json."""
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    examples = []
    for entry in payload.get("examples", []):
        status = entry.get("status", "")
        if status in ("phase0_mvp_gate", "limited_current_gate"):
            examples.append(entry["path"])
    return examples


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


def lint_with_iverilog(sv_path: Path) -> tuple[bool, list[str]]:
    """Check SV syntax with iverilog -g2012 and supported SVA parsing."""
    result = subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-gsupported-assertions",
            "-t",
            "null",
            "-o",
            os.devnull,
            str(sv_path),
        ],
        capture_output=True,
        text=True,
    )
    diags = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    return result.returncode == 0, diags


def lint_with_verilator(sv_path: Path) -> tuple[bool, list[str]]:
    """Check SV syntax with verilator --lint-only."""
    result = subprocess.run(
        ["verilator", "--lint-only", "-Wno-DECLFILENAME", str(sv_path)],
        capture_output=True,
        text=True,
    )
    diags = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    return result.returncode == 0, diags


def lint_with_yosys(sv_path: Path) -> tuple[bool, list[str]]:
    """Check SV syntax with yosys read_verilog -sv."""
    result = subprocess.run(
        ["yosys", "-p", f"read_verilog -sv {sv_path}"],
        capture_output=True,
        text=True,
    )
    diags = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    return result.returncode == 0, diags


LINTERS = {
    "iverilog": lint_with_iverilog,
    "verilator": lint_with_verilator,
    "yosys": lint_with_yosys,
}


def find_linter(tool: str) -> bool:
    """Check if the external linter tool is available on PATH."""
    import shutil
    return shutil.which(tool) is not None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Optional SV lint gate for RavelHDL current gate examples"
    )
    parser.add_argument(
        "--lint",
        choices=["iverilog", "verilator", "yosys"],
        default=None,
        help="External SV parser/linter to use (default: emit only)",
    )
    parser.add_argument(
        "--jsonl",
        type=Path,
        default=None,
        help="Write results as JSONL (one object per line)",
    )
    args = parser.parse_args()

    if args.lint and not find_linter(args.lint):
        print(f"sv-lint: {args.lint} not found on PATH, skipping lint step", file=sys.stderr)
        args.lint = None

    examples = current_gate_examples()
    if not examples:
        print("sv-lint: no current gate examples found in examples/status.json", file=sys.stderr)
        sys.exit(1)

    results: list[LintResult] = []
    all_ok = True

    for example_path in examples:
        t0 = time.monotonic()
        stem = Path(example_path).stem
        sv_path = BUILD_DIR / f"{stem}.sv"
        emit_ok = emit_sv(example_path, sv_path)

        lint_ok = True
        lint_diags: list[str] = []
        if emit_ok and args.lint:
            lint_fn = LINTERS[args.lint]
            lint_ok, lint_diags = lint_fn(sv_path)

        elapsed_ms = int((time.monotonic() - t0) * 1000)

        result = LintResult(
            example_path=example_path,
            sv_path=str(sv_path),
            sv_lint_tool=args.lint,
            sv_lint_ok=lint_ok,
            sv_lint_diagnostics=lint_diags,
            emit_ok=emit_ok,
            elapsed_ms=elapsed_ms,
        )
        results.append(result)

        ok = emit_ok and lint_ok
        status = "OK" if ok else "FAIL"
        lint_info = f" lint={args.lint}:{'OK' if lint_ok else 'FAIL'}" if args.lint else ""
        msg = f"  [{status}] {example_path} emit={'OK' if emit_ok else 'FAIL'}{lint_info}"
        if args.jsonl:
            print(msg, file=sys.stderr)
        else:
            print(msg)

        if not ok:
            all_ok = False

    if args.jsonl:
        if str(args.jsonl) == "-":
            for r in results:
                print(json.dumps(r.payload()))
        else:
            args.jsonl.parent.mkdir(parents=True, exist_ok=True)
            with open(args.jsonl, "w", encoding="utf-8") as f:
                for r in results:
                    f.write(json.dumps(r.payload()) + "\n")
    if not all_ok:
        sys.exit(1)


if __name__ == "__main__":
    import os
    main()
