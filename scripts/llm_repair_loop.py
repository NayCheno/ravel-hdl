#!/usr/bin/env python3
"""Skeleton for RavelHDL LLM repair-loop experiments.

This file intentionally does not call any vendor API. Plug in your preferred model
client where `call_model` is defined. The replay mode is deterministic and uses
fixture data instead of a live model.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class ProviderConfig:
    base_url: str
    model: str
    api_key: str

    def public_payload(self) -> dict[str, object]:
        return {
            "base_url": self.base_url,
            "model": self.model,
            "api_key": "<redacted>" if self.api_key else "",
            "api_key_configured": bool(self.api_key),
        }


@dataclass
class CheckResult:
    ok: bool
    phase: str | None
    diagnostics: list[dict]

    def payload(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "phase": self.phase,
            "diagnostics": self.diagnostics,
        }


@dataclass
class RepairResult:
    task_id: str
    ok: bool
    iterations: int
    source: str
    diagnostics: list[dict]


def run_ravel_check(ravelc: str, source_path: Path) -> CheckResult:
    proc = subprocess.run(
        [ravelc, "check", str(source_path), "--json"],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    try:
        payload = json.loads(proc.stdout)
        if not isinstance(payload, dict):
            return CheckResult(
                False,
                None,
                [{"code": "HARNESS0001", "message": "diagnostics JSON is not an object"}],
            )
        phase = payload.get("phase")
        diagnostics = payload.get("diagnostics", [])
        if not isinstance(phase, str):
            phase = None
        if not isinstance(diagnostics, list):
            diagnostics = []
        return CheckResult(bool(payload.get("ok")), phase, diagnostics)
    except json.JSONDecodeError:
        return CheckResult(
            False,
            None,
            [{"code": "HARNESS0001", "message": proc.stderr or proc.stdout}],
        )


def call_model(prompt: str) -> str:
    raise NotImplementedError("Connect your model client here.")


def config_string(
    table: dict[str, object], field: str, allow_empty: bool = False
) -> str:
    value = table.get(field)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError(f"provider config must include string field `{field}`")
    return value


def load_provider_config(config_path: Path) -> ProviderConfig:
    with config_path.open("rb") as config_file:
        payload = tomllib.load(config_file)
    provider = payload.get("provider")
    if not isinstance(provider, dict):
        raise ValueError("provider config must include a [provider] table")
    return ProviderConfig(
        base_url=config_string(provider, "base_url"),
        model=config_string(provider, "model"),
        api_key=config_string(provider, "api_key", allow_empty=True),
    )


def build_repair_prompt(
    spec: str, source: str, diagnostics_json: dict[str, object]
) -> str:
    diagnostics_text = json.dumps(diagnostics_json, ensure_ascii=False, indent=2)
    return (
        "Original specification:\n"
        f"{spec}\n\n"
        "Current RavelHDL source:\n"
        f"{source}\n\n"
        "Diagnostics JSON:\n"
        f"{diagnostics_text}\n\n"
        "Return corrected RavelHDL source only."
    )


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
        check = run_ravel_check(ravelc, source_path)
        diagnostics = check.diagnostics
        if check.ok:
            return RepairResult(task_id, True, iteration, source, diagnostics)
        if iteration == max_iters:
            break
        prompt = build_repair_prompt(spec, source, check.payload())
        source = model_fn(prompt)

    return RepairResult(task_id, False, max_iters, source, diagnostics)


def diagnostic_codes(diagnostics_json: dict[str, object]) -> list[str]:
    diagnostics = diagnostics_json.get("diagnostics", [])
    if not isinstance(diagnostics, list):
        return []
    return [
        diagnostic["code"]
        for diagnostic in diagnostics
        if isinstance(diagnostic, dict) and isinstance(diagnostic.get("code"), str)
    ]


def required_string(payload: dict[str, object], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value:
        raise ValueError(f"replay fixture must include string field `{field}`")
    return value


def run_replay_fixture(fixture_path: Path) -> dict[str, object]:
    payload = json.loads(fixture_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("replay fixture must be a JSON object")

    diagnostics_json = payload.get("diagnostics_json")
    if not isinstance(diagnostics_json, dict):
        raise ValueError("replay fixture must include object field `diagnostics_json`")

    task_id = required_string(payload, "task_id")
    spec = required_string(payload, "spec")
    initial_source = required_string(payload, "initial_source")
    model_response = required_string(payload, "model_response")
    prompt = build_repair_prompt(spec, initial_source, diagnostics_json)

    return {
        "mode": "replay",
        "task_id": task_id,
        "iterations": 1,
        "diagnostic_codes": diagnostic_codes(diagnostics_json),
        "prompt": prompt,
        "model_response": model_response,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "RavelHDL LLM repair-loop harness skeleton. "
            "Replay mode is deterministic and does not call a model API."
        )
    )
    parser.add_argument(
        "--replay",
        type=Path,
        help="Replay one fixed repair fixture without calling a model API.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help=(
            "Load an LLM provider config TOML for future model-client "
            "integration. Current modes still do not call a model API."
        ),
    )
    parser.add_argument(
        "--print-config",
        action="store_true",
        help="Validate --config and print redacted provider metadata.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="ravel llm repair harness 0.1.0",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    provider_config = None
    if args.config:
        try:
            provider_config = load_provider_config(args.config)
        except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
            raise SystemExit(f"error: {exc}") from exc
    if args.print_config:
        if provider_config is None:
            raise SystemExit("error: --print-config requires --config")
        print(
            json.dumps(
                {
                    "mode": "config",
                    "provider": provider_config.public_payload(),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        )
        return
    if args.replay:
        try:
            result = run_replay_fixture(args.replay)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise SystemExit(f"error: {exc}") from exc
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
