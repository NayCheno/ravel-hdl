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
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "parser_v1_current_gates.json"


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


def run_ravel_json(path: str, subcommand: str) -> dict[str, Any]:
    command = [*ravel_command(), subcommand, path]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(f"{path}: {subcommand} failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def run_parse_tree(path: str) -> dict[str, Any]:
    return run_ravel_json(path, "parse-tree-json")


def block_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("payload items must be a list")
    return [item for item in items if isinstance(item, dict)]

def module_names_from_block_tree(payload: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for item in block_items(payload):
        if item.get("kind") == "block" and item.get("block_kind") == "Module":
            name = item.get("name")
            if isinstance(name, str):
                names.append(name)
    return names


def module_names_from_ast(payload: dict[str, Any]) -> list[str]:
    if isinstance(payload.get("name"), str):
        return [payload["name"]]
    modules = payload.get("modules", [])
    if not isinstance(modules, list):
        raise ValueError("ast-json payload modules must be a list")
    names: list[str] = []
    for module in modules:
        if isinstance(module, dict) and isinstance(module.get("name"), str):
            names.append(module["name"])
    return names

def validate_against_ast(
    path: str, block_tree: dict[str, Any], ast_json: dict[str, Any]
) -> list[str]:
    block_names = module_names_from_block_tree(block_tree)
    ast_names = module_names_from_ast(ast_json)
    if block_names != ast_names:
        return [
            f"{path}: Parser v1 module names {block_names!r} do not match legacy AST {ast_names!r}"
        ]
    return []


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

def write_summary(path: Path, examples: list[str], errors: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "ravel.parser_v1_current_gates.v1",
        "gate_count": len(examples),
        "all_ok": not errors,
        "legacy_ast_parity": not errors,
        "checked_gates": examples,
        "errors": errors,
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check parser-v1 block trees for current gates")
    parser.add_argument("--limit", type=int, default=None, help="debug limit for local development")
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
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
            ast_json = run_ravel_json(path, "ast-json")
            errors.extend(validate_against_ast(path, payload, ast_json))
        except Exception as exc:  # noqa: BLE001 - report all gate failures together.
            errors.append(f"{path}: {exc}")

    write_summary(args.summary, examples, errors)

    if errors:
        print("parser-v1 current-gate check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"parser-v1 current-gate check ok: {len(examples)} gates, "
        f"summary {args.summary.relative_to(ROOT).as_posix()}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
