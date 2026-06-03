#!/usr/bin/env python3
"""Skeleton for RavelHDL LLM repair-loop experiments.

This file intentionally does not call any vendor API. Plug in your preferred model
client where `call_model` is defined.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class RepairResult:
    task_id: str
    ok: bool
    iterations: int
    source: str
    diagnostics: list[dict]


def run_ravel_check(ravelc: str, source_path: Path) -> tuple[bool, list[dict]]:
    proc = subprocess.run(
        [ravelc, "check", str(source_path), "--json"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout)
        return bool(payload.get("ok")), payload.get("diagnostics", [])
    except json.JSONDecodeError:
        return False, [{"code": "HARNESS0001", "message": proc.stderr or proc.stdout}]


def call_model(prompt: str) -> str:
    raise NotImplementedError("Connect your model client here.")


def repair_loop(
    task_id: str,
    spec: str,
    initial_source: str,
    workdir: Path,
    ravelc: str = "ravelc",
    max_iters: int = 3,
    model_fn: Callable[[str], str] = call_model,
) -> RepairResult:
    workdir.mkdir(parents=True, exist_ok=True)
    source = initial_source
    diagnostics: list[dict] = []

    for iteration in range(max_iters + 1):
        source_path = workdir / f"{task_id}.rvl"
        source_path.write_text(source, encoding="utf-8")
        ok, diagnostics = run_ravel_check(ravelc, source_path)
        if ok:
            return RepairResult(task_id, True, iteration, source, diagnostics)
        if iteration == max_iters:
            break
        prompt = f"""Original specification:\n{spec}\n\nCurrent RavelHDL source:\n{source}\n\nDiagnostics JSON:\n{json.dumps(diagnostics, ensure_ascii=False, indent=2)}\n\nReturn corrected RavelHDL source only."""
        source = model_fn(prompt)

    return RepairResult(task_id, False, max_iters, source, diagnostics)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "RavelHDL LLM repair-loop harness skeleton. "
            "This Phase 0 entrypoint exposes help only and does not call a model API."
        )
    )
    parser.add_argument(
        "--version",
        action="version",
        version="ravel llm repair harness 0.1.0",
    )
    return parser.parse_args()


def main() -> None:
    parse_args()


if __name__ == "__main__":
    main()
