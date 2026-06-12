#!/usr/bin/env python3
"""Generate live LLM repair-loop evidence artifacts.

When an OpenAI-compatible provider is configured, this script runs the repair
loop against selected fixtures and writes one JSONL row per task. Without a
provider, it still writes explicit skipped rows so release artifacts can prove
that no live LLM result was claimed.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from llm_repair_loop import (
    ProviderConfig,
    load_provider_config,
    repair_loop,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURES = [
    ROOT / "tests" / "fixtures" / "repair_missing_drive_replay.json",
    ROOT / "tests" / "fixtures" / "repair" / "pipeline_missing_ready_drive.json",
    ROOT / "tests" / "fixtures" / "repair" / "fifo_read_target_not_reg.json",
]
DEFAULT_JSONL = ROOT / "build" / "evidence" / "live_repair.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "live_repair_summary.json"
DEFAULT_WORKDIR = ROOT / "build" / "repair" / "live"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def provider_from_env() -> ProviderConfig | None:
    base_url = os.environ.get("RAVEL_LLM_BASE_URL", "")
    model = os.environ.get("RAVEL_LLM_MODEL", "")
    api_key = os.environ.get("RAVEL_LLM_API_KEY", "")
    if not base_url or not model:
        return None
    return ProviderConfig(
        base_url=base_url,
        model=model,
        api_key=api_key,
        proxy_url=os.environ.get("RAVEL_LLM_PROXY_URL", ""),
        client=os.environ.get("RAVEL_LLM_CLIENT", "auto"),
    )


def apply_provider_overrides(
    provider: ProviderConfig, args: argparse.Namespace
) -> ProviderConfig:
    if args.base_url:
        provider.base_url = args.base_url
    if args.model:
        provider.model = args.model
    if args.client:
        provider.client = args.client
        # Validate eagerly so CLI errors happen before expensive repair runs.
        _ = provider.client_mode
    if args.proxy_url is not None:
        provider.proxy_url = args.proxy_url
    return provider


def load_fixture(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(path)} must contain a JSON object")
    for field in ("task_id", "spec", "initial_source"):
        if not isinstance(payload.get(field), str) or not payload[field]:
            raise ValueError(f"{relative(path)} missing string field {field!r}")
    payload["fixture"] = relative(path)
    return payload


def ravelc_path() -> Path:
    exe = "ravelc.exe" if os.name == "nt" else "ravelc"
    return ROOT / "target" / "debug" / exe


def ensure_ravelc() -> Path:
    result = subprocess.run(
        ["cargo", "build", "-p", "ravel-cli"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError((result.stderr or result.stdout).strip())
    path = ravelc_path()
    if not path.is_file():
        raise RuntimeError(f"built ravelc not found at {relative(path)}")
    return path


def diagnostic_codes(diagnostics: list[dict[str, Any]]) -> list[str]:
    return [
        diagnostic["code"]
        for diagnostic in diagnostics
        if isinstance(diagnostic, dict) and isinstance(diagnostic.get("code"), str)
    ]


def skipped_row(
    fixture: dict[str, Any],
    reason: str,
    *,
    max_iters: int | None = None,
) -> dict[str, Any]:
    return {
        "schema": "ravel.live_repair.result.v1",
        "mode": "live_repair",
        "task_id": fixture["task_id"],
        "fixture": fixture["fixture"],
        "status": reason,
        "ok": None,
        "phase": None,
        "repair_iters": 0,
        "max_iters": max_iters,
        "diagnostic_codes": [],
        "diagnostics_count": 0,
        "model": None,
        "client": None,
        "provider_configured": False,
        "provider_request_attempts": 0,
        "provider_retry_count": 0,
        "provider_prompt_tokens": 0,
        "provider_completion_tokens": 0,
        "provider_total_tokens": 0,
        "provider_reasoning_tokens": 0,
        "proxy_mode": "none",
        "proxy_configured": False,
        "source_path": None,
        "error": None,
    }


def live_row(
    fixture: dict[str, Any],
    provider: ProviderConfig,
    *,
    workdir: Path,
    ravelc: Path,
    max_iters: int,
) -> dict[str, Any]:
    task_workdir = workdir / fixture["task_id"]
    provider_attempts_before = provider.request_attempts
    provider_retries_before = provider.retry_count
    prompt_tokens_before = provider.prompt_tokens
    completion_tokens_before = provider.completion_tokens
    total_tokens_before = provider.total_tokens
    reasoning_tokens_before = provider.reasoning_tokens
    try:
        result = repair_loop(
            task_id=fixture["task_id"],
            spec=fixture["spec"],
            initial_source=fixture["initial_source"],
            workdir=task_workdir,
            ravelc=str(ravelc),
            max_iters=max_iters,
            provider_config=provider,
            trace_feedback=fixture.get("trace_feedback"),
            verification_feedback=fixture.get("verification_feedback"),
            synthesis_feedback=fixture.get("synthesis_feedback"),
        )
        return {
            "schema": "ravel.live_repair.result.v1",
            "mode": "live_repair",
            "task_id": result.task_id,
            "fixture": fixture["fixture"],
            "status": "repair_pass" if result.ok else "repair_failed",
            "ok": result.ok,
            "phase": result.phase,
            "repair_iters": result.iterations,
            "max_iters": max_iters,
            "diagnostic_codes": diagnostic_codes(result.diagnostics),
            "diagnostics_count": len(result.diagnostics),
            "model": provider.model,
            "client": provider.selected_client or provider.client_mode,
            "requested_client": provider.client_mode,
            "provider_configured": True,
            "provider_request_attempts": provider.request_attempts - provider_attempts_before,
            "provider_retry_count": provider.retry_count - provider_retries_before,
            "provider_prompt_tokens": provider.prompt_tokens - prompt_tokens_before,
            "provider_completion_tokens": provider.completion_tokens - completion_tokens_before,
            "provider_total_tokens": provider.total_tokens - total_tokens_before,
            "provider_reasoning_tokens": provider.reasoning_tokens - reasoning_tokens_before,
            "proxy_mode": provider.proxy_mode,
            "proxy_configured": provider.proxy_configured,
            "source_path": relative(task_workdir / f"{fixture['task_id']}.rvl"),
            "error": None,
        }
    except RuntimeError as exc:
        return {
            "schema": "ravel.live_repair.result.v1",
            "mode": "live_repair",
            "task_id": fixture["task_id"],
            "fixture": fixture["fixture"],
            "status": "runner_failed",
            "ok": False,
            "phase": None,
            "repair_iters": 0,
            "max_iters": max_iters,
            "diagnostic_codes": [],
            "diagnostics_count": 0,
            "model": provider.model,
            "client": provider.selected_client or provider.client_mode,
            "requested_client": provider.client_mode,
            "provider_configured": True,
            "provider_request_attempts": provider.request_attempts - provider_attempts_before,
            "provider_retry_count": provider.retry_count - provider_retries_before,
            "provider_prompt_tokens": provider.prompt_tokens - prompt_tokens_before,
            "provider_completion_tokens": provider.completion_tokens - completion_tokens_before,
            "provider_total_tokens": provider.total_tokens - total_tokens_before,
            "provider_reasoning_tokens": provider.reasoning_tokens - reasoning_tokens_before,
            "proxy_mode": provider.proxy_mode,
            "proxy_configured": provider.proxy_configured,
            "source_path": None,
            "error": str(exc)[:1000],
        }


def summarize(rows: list[dict[str, Any]], jsonl: Path) -> dict[str, Any]:
    statuses = Counter(str(row.get("status", "unknown")) for row in rows)
    provider_configured = any(row.get("provider_configured") is True for row in rows)
    clients = sorted(
        {
            str(row.get("client"))
            for row in rows
            if isinstance(row.get("client"), str)
        }
    )
    requested_clients = sorted(
        {
            str(row.get("requested_client"))
            for row in rows
            if isinstance(row.get("requested_client"), str)
        }
    )
    proxy_modes = sorted(
        {
            str(row.get("proxy_mode"))
            for row in rows
            if isinstance(row.get("proxy_mode"), str)
        }
    )
    repair_rows = [row for row in rows if row.get("status") in {"repair_pass", "repair_failed"}]
    repair_attempts = len(repair_rows)
    repair_passes = sum(1 for row in repair_rows if row.get("ok") is True)
    runner_failed = any(row.get("status") == "runner_failed" for row in rows)
    if repair_rows:
        live_claim_status = "live_results_available"
    elif provider_configured and runner_failed:
        live_claim_status = "provider_or_runner_failed"
    else:
        live_claim_status = "skipped_no_provider_config"
    return {
        "schema": "ravel.live_repair.summary.v1",
        "mode": "live_repair",
        "jsonl": relative(jsonl),
        "total_tasks": len(rows),
        "provider_configured": provider_configured,
        "clients": clients,
        "requested_clients": requested_clients,
        "proxy_configured": any(row.get("proxy_configured") is True for row in rows),
        "proxy_modes": proxy_modes,
        "status_counts": dict(sorted(statuses.items())),
        "repair_attempts": repair_attempts,
        "repair_passes": repair_passes,
        "repair_failures": repair_attempts - repair_passes,
        "repair_pass_rate": (
            round(repair_passes / repair_attempts, 4) if repair_attempts else None
        ),
        "provider_request_attempts_total": (
            sum(int(row.get("provider_request_attempts", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "provider_retry_count_total": (
            sum(int(row.get("provider_retry_count", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "provider_prompt_tokens_total": (
            sum(int(row.get("provider_prompt_tokens", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "provider_completion_tokens_total": (
            sum(int(row.get("provider_completion_tokens", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "provider_total_tokens_total": (
            sum(int(row.get("provider_total_tokens", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "provider_reasoning_tokens_total": (
            sum(int(row.get("provider_reasoning_tokens", 0)) for row in repair_rows)
            if repair_rows
            else None
        ),
        "mean_repair_iters": (
            round(
                sum(int(row.get("repair_iters", 0)) for row in repair_rows)
                / repair_attempts,
                2,
            )
            if repair_rows
            else None
        ),
        "live_claim_status": live_claim_status,
        "all_ok": not any(row.get("status") == "runner_failed" for row in rows),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate live LLM repair artifacts")
    parser.add_argument("--config", type=Path, help="OpenAI-compatible provider config TOML")
    parser.add_argument("--base-url", help="Override provider base URL")
    parser.add_argument("--model", help="Override provider model")
    parser.add_argument(
        "--client",
        choices=("auto", "openai", "urllib"),
        help="Override provider client",
    )
    parser.add_argument(
        "--proxy-url",
        help="Override proxy URL; use 'direct' to ignore system proxy settings",
    )
    parser.add_argument("--fixture", type=Path, action="append", help="Repair fixture JSON")
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR)
    parser.add_argument("--max-iters", type=int, default=3)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    fixtures = [load_fixture(path) for path in (args.fixture or DEFAULT_FIXTURES)]
    provider = load_provider_config(args.config) if args.config else provider_from_env()
    if provider is not None:
        provider = apply_provider_overrides(provider, args)

    rows: list[dict[str, Any]]
    if provider is None:
        rows = [
            skipped_row(
                fixture,
                "skipped_no_provider_config",
                max_iters=args.max_iters,
            )
            for fixture in fixtures
        ]
    else:
        try:
            ravelc = ensure_ravelc()
        except RuntimeError as exc:
            rows = [
                {
                    **skipped_row(fixture, "runner_failed", max_iters=args.max_iters),
                    "ok": False,
                    "provider_configured": True,
                    "model": provider.model,
                    "client": provider.selected_client or provider.client_mode,
                    "requested_client": provider.client_mode,
                    "proxy_mode": provider.proxy_mode,
                    "proxy_configured": provider.proxy_configured,
                    "error": str(exc)[:1000],
                }
                for fixture in fixtures
            ]
        else:
            rows = [
                live_row(
                    fixture,
                    provider,
                    workdir=args.workdir,
                    ravelc=ravelc,
                    max_iters=args.max_iters,
                )
                for fixture in fixtures
            ]

    args.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    args.out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    summary = summarize(rows, args.out_jsonl)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "Live repair artifacts: "
        f"{summary['total_tasks']} tasks, "
        f"status={summary['live_claim_status']}, "
        f"summary {relative(args.summary)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
