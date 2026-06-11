#!/usr/bin/env python3
"""Run the optional Pi sidecar provider contract smoke.

This Phase A runner is intentionally mock-only by default. It verifies the
JSONL request/response contract that future live Pi runs will use, and writes
raw JSONL plus a summary artifact without calling a real LLM.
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


ROOT = Path(__file__).resolve().parents[1]
REQUEST_SCHEMA = "ravel.pi.request.v1"
RESPONSE_SCHEMA = "ravel.pi.response.v1"
SUMMARY_SCHEMA = "ravel.pi_provider_client.summary.v1"
DEFAULT_BRIDGE = ROOT / "tools" / "pi_bridge" / "src" / "provider_bridge.js"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "pi_provider_client_smoke.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "pi_provider_client_smoke_summary.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def proxy_env(proxy_url: str, base: dict[str, str] | None = None) -> dict[str, str]:
    env = dict(os.environ if base is None else base)
    proxy = proxy_url.strip()
    if proxy.lower() in {"direct", "none", "off"}:
        for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            env.pop(key, None)
        env.setdefault("NO_PROXY", "localhost,127.0.0.1")
        return env
    if proxy and proxy.lower() != "system":
        env["HTTP_PROXY"] = proxy
        env["HTTPS_PROXY"] = proxy
        env.setdefault("NO_PROXY", "localhost,127.0.0.1")
    return env


def proxy_mode(proxy_url: str) -> str:
    proxy = proxy_url.strip()
    if proxy.lower() in {"direct", "none", "off"}:
        return "direct"
    if proxy and proxy.lower() != "system":
        return "explicit"
    return "system" if os.environ.get("HTTP_PROXY") or os.environ.get("HTTPS_PROXY") else "none"


def build_request(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "schema": REQUEST_SCHEMA,
        "session_id": args.session_id,
        "provider": args.provider,
        "model": args.model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a RavelHDL provider-sidecar smoke test. "
                    "Return concise text only."
                ),
            },
            {"role": "user", "content": args.prompt},
        ],
        "tools": args.tool,
        "temperature": args.temperature,
        "max_tool_rounds": args.max_tool_rounds,
        "timeout_seconds": args.timeout_seconds,
        "metadata": {
            "mode": "pi_provider_smoke",
            "client": "pi",
            "proxy_mode": proxy_mode(args.proxy_url),
            "requested_proxy_url": "<configured>"
            if proxy_mode(args.proxy_url) == "explicit"
            else args.proxy_url,
        },
    }


def runner_failed_response(
    *,
    session_id: str,
    provider: str,
    model: str,
    error: str,
    bridge: Path,
) -> dict[str, Any]:
    return {
        "schema": RESPONSE_SCHEMA,
        "session_id": session_id,
        "status": "runner_failed",
        "provider": provider,
        "model": model,
        "stop_reason": "error",
        "content": "",
        "tool_calls": [],
        "usage": {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "cost_total_usd": 0,
            "accounting": "unavailable",
        },
        "latency_ms": None,
        "bridge": {
            "path": relative(bridge),
            "mode": "mock",
            "protocol": "jsonl-stdin-stdout",
        },
        "error": error,
        "claim_boundary": (
            "Phase A sidecar runner failure only; no live LLM quality or "
            "Pi tool-feedback effect is claimed."
        ),
    }


def call_bridge(
    bridge: Path,
    request: dict[str, Any],
    *,
    timeout_seconds: float,
    proxy_url: str,
) -> tuple[list[dict[str, Any]], int]:
    command = ["node", str(bridge)]
    try:
        proc = subprocess.run(
            command,
            cwd=ROOT,
            input=json.dumps(request) + "\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=timeout_seconds,
            env=proxy_env(proxy_url),
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return [
            runner_failed_response(
                session_id=str(request["session_id"]),
                provider=str(request["provider"]),
                model=str(request["model"]),
                bridge=bridge,
                error=str(exc),
            )
        ], 1

    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(proc.stdout.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            rows.append(
                runner_failed_response(
                    session_id=str(request["session_id"]),
                    provider=str(request["provider"]),
                    model=str(request["model"]),
                    bridge=bridge,
                    error=f"invalid bridge JSON on line {line_no}: {exc}",
                )
            )
            continue
        if isinstance(payload, dict):
            payload.setdefault("wrapper", {})
            if isinstance(payload["wrapper"], dict):
                payload["wrapper"].update(
                    {
                        "schema": "ravel.pi_provider_client.wrapper.v1",
                        "client": "pi",
                        "bridge_path": relative(bridge),
                        "proxy_mode": proxy_mode(proxy_url),
                    }
                )
            rows.append(payload)
    if not rows:
        error = (proc.stderr or "bridge produced no JSONL responses").strip()
        rows.append(
            runner_failed_response(
                session_id=str(request["session_id"]),
                provider=str(request["provider"]),
                model=str(request["model"]),
                bridge=bridge,
                error=error,
            )
        )
    return rows, proc.returncode


def summarize(
    rows: list[dict[str, Any]],
    *,
    jsonl_path: Path,
    bridge: Path,
    provider: str,
    model: str,
    proxy_url: str,
    returncode: int,
) -> dict[str, Any]:
    status_counts = Counter(str(row.get("status", "unknown")) for row in rows)
    schema_counts = Counter(str(row.get("schema", "unknown")) for row in rows)
    total_tokens = sum(
        int(row.get("usage", {}).get("total_tokens", 0))
        for row in rows
        if isinstance(row.get("usage"), dict)
    )
    all_ok = bool(rows) and all(row.get("status") == "ok" for row in rows)
    return {
        "schema": SUMMARY_SCHEMA,
        "mode": "pi_provider_smoke",
        "bridge": relative(bridge),
        "jsonl": relative(jsonl_path),
        "provider": provider,
        "model": model,
        "client": "pi",
        "proxy_mode": proxy_mode(proxy_url),
        "returncode": returncode,
        "row_count": len(rows),
        "status_counts": dict(sorted(status_counts.items())),
        "schema_counts": dict(sorted(schema_counts.items())),
        "total_tokens": total_tokens,
        "all_ok": all_ok,
        "acceptance": {
            "has_raw_jsonl": jsonl_path.is_file(),
            "response_schema_ok": schema_counts.get(RESPONSE_SCHEMA, 0) == len(rows),
            "mock_contract_satisfied": all_ok,
            "live_llm_results_present": False,
        },
        "claim_status": (
            "pi_phase_a_mock_contract_available"
            if all_ok
            else "pi_phase_a_mock_contract_failed"
        ),
        "claim_boundary": (
            "Mock/faux provider sidecar contract only. This artifact proves "
            "JSONL plumbing, usage fields, proxy metadata, and structured "
            "runner failure handling; it is not live LLM benchmark evidence."
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run Pi provider sidecar smoke")
    parser.add_argument("--bridge", type=Path, default=DEFAULT_BRIDGE)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--provider", default="mock-pi")
    parser.add_argument("--model", default="mock-model")
    parser.add_argument("--session-id", default="pi-provider-smoke")
    parser.add_argument("--prompt", default="Generate a one-line RavelHDL smoke response.")
    parser.add_argument("--tool", action="append", default=["ravel_check"])
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tool-rounds", type=int, default=1)
    parser.add_argument("--timeout-seconds", type=float, default=30.0)
    parser.add_argument("--proxy-url", default=os.environ.get("RAVEL_LLM_PROXY_URL", "system"))
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    request = build_request(args)
    rows, returncode = call_bridge(
        args.bridge,
        request,
        timeout_seconds=args.timeout_seconds,
        proxy_url=args.proxy_url,
    )
    args.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with args.out_jsonl.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            handle.flush()
    summary = summarize(
        rows,
        jsonl_path=args.out_jsonl,
        bridge=args.bridge,
        provider=args.provider,
        model=args.model,
        proxy_url=args.proxy_url,
        returncode=returncode,
    )
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
