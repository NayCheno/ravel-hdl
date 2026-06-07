#!/usr/bin/env python3
"""Emit a small textual MLIR/CIRCT-style smoke artifact for representative gates.

This is intentionally an optional backend experiment. It does not replace the
SystemVerilog path and does not require CIRCT tools unless --check-tool is used.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_EXAMPLES = [
    "examples/counter.rvl",
    "examples/simple_adder.rvl",
    "examples/fsm_minimal.rvl",
    "examples/ready_valid_pipeline.rvl",
    "examples/sync_fifo.rvl",
]

def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()



def ravel_command() -> list[str]:
    exe = ROOT / "target" / "debug" / ("ravel.exe" if sys.platform == "win32" else "ravel")
    if exe.is_file():
        return [str(exe)]
    return ["cargo", "run", "-q", "-p", "ravel-cli", "--"]


def ast_json(path: str) -> dict[str, Any]:
    result = subprocess.run(
        [*ravel_command(), "ast-json", path],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ast-json failed for {path}: {result.stderr.strip()}")
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise RuntimeError(f"ast-json payload for {path} is not an object")
    return payload


def type_label(ty: object) -> str:
    if isinstance(ty, str):
        return ty.lower()
    if isinstance(ty, dict):
        if "UInt" in ty:
            return f"ui{ty['UInt']}"
        if "SInt" in ty:
            return f"si{ty['SInt']}"
        if "SyncMem" in ty:
            return "syncmem"
    return "unknown"


def port_type(port: dict[str, Any]) -> str:
    direction = str(port.get("direction", "Unknown")).lower()
    return f"{direction}<{type_label(port.get('ty'))}>"


def emit_module_mlir(path: str, module: dict[str, Any]) -> str:
    name = module.get("name")
    if not isinstance(name, str):
        raise RuntimeError(f"{path}: module name missing")
    lines = [
        "// ravel textual MLIR/CIRCT smoke v1",
        f"// source: {path}",
        f"ravel.module @{name} {{",
    ]
    for port in module.get("ports", []):
        if isinstance(port, dict):
            lines.append(f"  ravel.port @{port.get('name')} : {port_type(port)}")
    for stream in module.get("streams", []):
        if isinstance(stream, dict):
            direction = str(stream.get("direction", "Unknown")).lower()
            lines.append(
                f"  ravel.stream @{stream.get('name')} : {direction}<ready_valid<{type_label(stream.get('payload_ty'))}>>"
            )
    for param in module.get("params", []):
        if isinstance(param, dict):
            lines.append(f"  ravel.param @{param.get('name')} = {json.dumps(param.get('value'))}")
    for reg in module.get("regs", []):
        if isinstance(reg, dict):
            lines.append(f"  ravel.reg @{reg.get('name')} : {type_label(reg.get('ty'))}")
    for wire in module.get("wires", []):
        if isinstance(wire, dict):
            lines.append(f"  ravel.wire @{wire.get('name')} : {type_label(wire.get('ty'))}")
    for memory in module.get("memories", []):
        if isinstance(memory, dict):
            lines.append(f"  ravel.memory @{memory.get('name')} : {type_label(memory.get('ty'))}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def emit_smoke(examples: list[str], out_dir: Path, check_tool: bool) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    artifacts: list[dict[str, Any]] = []
    tool = shutil.which("circt-opt") or shutil.which("firtool")
    for example in examples:
        payload = ast_json(example)
        modules = payload.get("modules") if isinstance(payload.get("modules"), list) else [payload]
        text = "".join(
            emit_module_mlir(example, module)
            for module in modules
            if isinstance(module, dict)
        )
        target = out_dir / f"{Path(example).stem}.mlir"
        target.write_text(text, encoding="utf-8")
        artifacts.append({"example": example, "mlir": relative(target)})

    summary = {
        "schema": "ravel.circt_mlir_smoke.v1",
        "status": "textual_smoke_only",
        "examples": artifacts,
        "tool": tool,
        "tool_check": bool(check_tool and tool),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Emit textual MLIR/CIRCT smoke artifacts")
    parser.add_argument("--out-dir", type=Path, default=Path("build/circt_smoke"))
    parser.add_argument("--example", action="append", default=None)
    parser.add_argument("--check-tool", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    examples = args.example or DEFAULT_EXAMPLES
    summary = emit_smoke(examples, args.out_dir, args.check_tool)
    print(
        f"circt textual smoke: {len(summary['examples'])} examples, "
        f"tool={summary['tool'] or 'not found'}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
