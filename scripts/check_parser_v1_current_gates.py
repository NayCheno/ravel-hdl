#!/usr/bin/env python3
"""Check Parser v1 block-tree coverage for current gates.

This is a B1 rollout gate: the grammar-driven token/block parser must accept
all current gates while the legacy semantic parser remains the public AST path.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
STATUS_JSON = ROOT / "examples" / "status.json"


def current_gate_examples() -> list[str]:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    return [
        entry["path"]
        for entry in payload["examples"]
        if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
    ]


def ravel_command() -> list[str]:
    exe = ROOT / "target" / "debug" / ("ravel.exe" if sys.platform == "win32" else "ravel")
    if exe.is_file():
        return [str(exe)]
    return ["cargo", "run", "-q", "-p", "ravel-cli", "--"]


def run_parse_tree(path: str) -> dict[str, Any]:
    command = [*ravel_command(), "parse-tree-json", path]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"{path}: parse-tree-json failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def block_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("payload items must be a list")
    return [item for item in items if isinstance(item, dict)]


def validate_payload(path: str, payload: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if payload.get("schema") != "ravel.parser_v1_block_tree.v1":
        errors.append(f"{path}: unexpected schema {payload.get('schema')!r}")
    if payload.get("source") != path:
        errors.append(f"{path}: source mismatch {payload.get('source')!r}")

    items = block_items(payload)
    if not items:
        errors.append(f"{path}: block tree has no root items")
        return errors

    module_count = sum(
        1
        for item in items
        if item.get("kind") == "block" and item.get("block_kind") == "Module"
    )
    if module_count == 0:
        errors.append(f"{path}: block tree has no module root")

    for item in items:
        span = item.get("span")
        if not isinstance(span, dict) or "line" not in span or "column" not in span:
            errors.append(f"{path}: root item missing source span")
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check parser-v1 block trees for current gates")
    parser.add_argument("--limit", type=int, default=None, help="debug limit for local development")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    examples = current_gate_examples()
    if args.limit is not None:
        examples = examples[: args.limit]

    errors: list[str] = []
    for path in examples:
        try:
            payload = run_parse_tree(path)
            errors.extend(validate_payload(path, payload))
        except Exception as exc:  # noqa: BLE001 - report all gate failures together.
            errors.append(f"{path}: {exc}")

    if errors:
        print("parser-v1 current-gate check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"parser-v1 current-gate check ok: {len(examples)} gates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
