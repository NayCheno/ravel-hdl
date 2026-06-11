#!/usr/bin/env python3
"""Run an LLM trace-localization pilot over the trace registry."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

from llm_repair_loop import ProviderConfig, call_chat_completion, load_provider_config
from trace_localization_summary import (
    load_registry,
    normalize_predicted_stage,
    relative,
    summarize,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "trace_localization.json"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "llm_trace_localization_pilot.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "llm_trace_localization_pilot_summary.json"
KNOWN_STAGES = {"checker", "parser", "protocol", "simulation", "synthesis"}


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


def apply_provider_overrides(provider: ProviderConfig, args: argparse.Namespace) -> None:
    if args.base_url:
        provider.base_url = args.base_url
    if args.model:
        provider.model = args.model
    if args.proxy_url is not None:
        provider.proxy_url = args.proxy_url
    if args.client:
        provider.client = args.client


def bounded_text(path: str, limit: int, *, line_numbers: bool = False) -> str:
    full_path = ROOT / path
    text = full_path.read_text(encoding="utf-8", errors="replace")
    if len(text) <= limit:
        bounded = text
    else:
        bounded = text[:limit] + "\n/* truncated for localization prompt */\n"
    if line_numbers:
        return "\n".join(
            f"{index:4}: {line}" for index, line in enumerate(bounded.splitlines(), 1)
        )
    return bounded


def prompt_hash(*parts: str) -> str:
    hasher = hashlib.sha256()
    for part in parts:
        hasher.update(part.encode("utf-8"))
    return hasher.hexdigest()[:16]


def extract_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("model response did not contain a JSON object")
    payload = json.loads(text[start : end + 1])
    if not isinstance(payload, dict):
        raise ValueError("model response JSON was not an object")
    return payload


def check_json(source_path: str) -> str:
    proc = subprocess.run(
        [
            "cargo",
            "run",
            "-q",
            "-p",
            "ravel-cli",
            "--",
            "check",
            source_path,
            "--json",
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
        timeout=30,
    )
    payload = {
        "returncode": proc.returncode,
        "stdout": proc.stdout[:4000],
        "stderr": proc.stderr[:1000],
    }
    return json.dumps(payload, ensure_ascii=True, sort_keys=True)


def case_context(case: dict[str, Any], args: argparse.Namespace) -> str:
    source_path = str(case["source_path"])
    candidate_files = [source_path]
    injected = case.get("injected_artifact")
    if isinstance(injected, str) and (ROOT / injected).exists():
        candidate_files.append(injected)
    trace_artifacts_enabled = not args.exclude_trace_artifacts
    if trace_artifacts_enabled:
        for trace_path in case.get("trace_artifacts", []):
            if isinstance(trace_path, str) and (ROOT / trace_path).exists():
                candidate_files.append(trace_path)
    sections = [
        f"Case id: {case['case_id']}",
        f"Expected signal: {json.dumps(case.get('expected_signal', []), ensure_ascii=True)}",
        "Candidate files for predicted_locations.file:",
        json.dumps(candidate_files, ensure_ascii=True),
        f"Source artifact path: {source_path}",
        "Use this exact source_path value when the predicted location is in the Ravel source.",
        f"```ravel\n{bounded_text(source_path, args.artifact_char_limit, line_numbers=True)}\n```",
    ]
    if isinstance(injected, str) and (ROOT / injected).exists():
        sections.extend(
            [
                f"Injected/generated artifact path: {injected}",
                f"```\n{bounded_text(injected, args.artifact_char_limit, line_numbers=True)}\n```",
            ]
        )
    if trace_artifacts_enabled:
        for trace_path in case.get("trace_artifacts", []):
            if isinstance(trace_path, str) and (ROOT / trace_path).exists():
                sections.extend(
                    [
                        f"Trace artifact path: {trace_path}",
                        f"```json\n{bounded_text(trace_path, args.trace_char_limit)}\n```",
                    ]
                )
    if args.include_check_json:
        sections.extend(["Compiler check JSON:", f"```json\n{check_json(source_path)}\n```"])
    return "\n".join(sections)


def normalize_locations(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    locations: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        file_value = item.get("file")
        line_value = item.get("line")
        if not isinstance(file_value, str):
            continue
        try:
            line = int(line_value)
        except (TypeError, ValueError):
            continue
        column_value = item.get("column", 1)
        try:
            column = int(column_value)
        except (TypeError, ValueError):
            column = 1
        location = {
            "file": file_value,
            "line": line,
            "column": max(1, column),
        }
        reason = item.get("reason")
        if isinstance(reason, str) and reason:
            location["reason"] = reason[:500]
        locations.append(location)
    return locations[:5]


def predict_one(
    *,
    case: dict[str, Any],
    provider: ProviderConfig,
    args: argparse.Namespace,
) -> dict[str, Any]:
    system_prompt = (
        "You localize RavelHDL compiler, protocol, simulation, or synthesis "
        "failures. Return strict JSON only."
    )
    user_prompt = "\n".join(
        [
            "Predict the most likely source location for the reported failure.",
            "Do not assume hidden ground truth. Use only the visible artifacts.",
            "The file field must be copied exactly from Candidate files.",
            "Return exactly this JSON shape:",
            '{"predicted_stage": "parser|checker|protocol|simulation|synthesis|unknown", '
            '"predicted_locations": [{"file": string, "line": integer, '
            '"column": integer, "reason": string}]}',
            case_context(case, args),
        ]
    )
    started = time.monotonic()
    base_row: dict[str, Any] = {
        "schema": "ravel.trace_localization.result.v1",
        "case_id": case["case_id"],
        "condition": args.condition,
        "model": provider.model,
        "requested_client": provider.client_mode,
        "proxy_mode": provider.proxy_mode,
        "token_budget": args.max_tokens,
        "trace_artifacts_in_prompt": not args.exclude_trace_artifacts,
        "check_json_in_prompt": args.include_check_json,
        "prompt_hash": prompt_hash(system_prompt, user_prompt),
        "repair_ok": None,
        "repair_iters": None,
    }
    content = ""
    try:
        content = call_chat_completion(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            provider,
            temperature=args.temperature,
            max_tokens=args.max_tokens,
            response_format_json=True,
        )
        parsed = extract_json_object(content)
        stage = normalize_predicted_stage(parsed.get("predicted_stage", "unknown"), KNOWN_STAGES)
        locations = normalize_locations(parsed.get("predicted_locations"))
        return {
            **base_row,
            "status": "prediction_scored",
            "client": provider.selected_client or provider.client_mode,
            "prediction_time_seconds": round(time.monotonic() - started, 3),
            "predicted_stage": stage,
            "predicted_locations": locations,
        }
    except Exception as exc:
        return {
            **base_row,
            "status": "runner_failed",
            "client": provider.selected_client or provider.client_mode,
            "prediction_time_seconds": round(time.monotonic() - started, 3),
            "predicted_stage": "unknown",
            "predicted_locations": [],
            "error": str(exc)[:1000],
            "raw_response_excerpt": content[:1000] if content else None,
        }


def selected_cases(payload: dict[str, Any], case_ids: set[str] | None) -> list[dict[str, Any]]:
    cases = payload.get("cases", [])
    if not isinstance(cases, list):
        return []
    if not case_ids:
        return [case for case in cases if isinstance(case, dict)]
    return [
        case
        for case in cases
        if isinstance(case, dict)
        and isinstance(case.get("case_id"), str)
        and case["case_id"] in case_ids
    ]


def load_inputs(args: argparse.Namespace) -> tuple[ProviderConfig, dict[str, Any]]:
    provider = load_provider_config(args.config) if args.config else provider_from_env()
    if provider is None:
        raise RuntimeError("no provider config; pass --config or RAVEL_LLM_* env vars")
    apply_provider_overrides(provider, args)
    return provider, load_registry(args.registry)


def iter_prediction_rows(
    args: argparse.Namespace,
    provider: ProviderConfig,
    payload: dict[str, Any],
):
    case_ids = set(args.case_id or []) or None
    emitted = 0
    for case in selected_cases(payload, case_ids):
        if args.limit_rows is not None and emitted >= args.limit_rows:
            return
        emitted += 1
        yield predict_one(case=case, provider=provider, args=args)


def build_summary(
    args: argparse.Namespace,
    provider: ProviderConfig,
    payload: dict[str, Any],
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    summary = summarize(payload, rows)
    status_counts: dict[str, int] = {}
    for row in rows:
        status = row.get("status", "unknown")
        key = status if isinstance(status, str) and status else "unknown"
        status_counts[key] = status_counts.get(key, 0) + 1
    non_scored_count = sum(
        count for status, count in status_counts.items() if status != "prediction_scored"
    )
    summary["row_status_counts"] = dict(sorted(status_counts.items()))
    summary["prediction_attempt_count"] = len(rows)
    summary["scored_prediction_count"] = summary.get("prediction_count")
    summary["runner_failed_count"] = status_counts.get("runner_failed", 0)
    summary["all_ok"] = bool(summary.get("all_ok")) and non_scored_count == 0
    summary["llm_trace_localization_pilot"] = {
        "schema": "ravel.llm_trace_localization_pilot.summary.v1",
        "model": provider.model,
        "client": provider.selected_client or provider.client_mode,
        "requested_client": provider.client_mode,
        "proxy_mode": provider.proxy_mode,
        "condition": args.condition,
        "limit_rows": args.limit_rows,
        "artifact_char_limit": args.artifact_char_limit,
        "trace_char_limit": args.trace_char_limit,
        "include_check_json": args.include_check_json,
        "include_trace_artifacts": not args.exclude_trace_artifacts,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "response_format": "json_object",
        "claim_boundary": (
            "LLM localization rows are bounded automation evidence and do not "
            "constitute a completed trace-localization study."
        ),
    }
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run an LLM trace-localization pilot")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--config", type=Path, help="Provider config TOML")
    parser.add_argument("--base-url", help="Override the provider base URL or chat endpoint")
    parser.add_argument("--model", help="Override the configured provider model")
    parser.add_argument(
        "--client",
        choices=["auto", "openai", "urllib"],
        help="Override the configured provider client",
    )
    parser.add_argument(
        "--proxy-url",
        help='Override proxy routing, for example "system", "direct", or a proxy URL',
    )
    parser.add_argument("--case-id", action="append", help="Trace-localization case id")
    parser.add_argument("--condition", default="llm_json_mode")
    parser.add_argument("--limit-rows", type=int, help="Stop after this many cases")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--artifact-char-limit", type=int, default=4000)
    parser.add_argument("--trace-char-limit", type=int, default=2000)
    parser.add_argument("--include-check-json", action="store_true")
    parser.add_argument(
        "--exclude-trace-artifacts",
        action="store_true",
        help=(
            "Do not include trace_artifacts from the registry in the prompt; "
            "use with --condition no_trace_feedback for localization ablations."
        ),
    )
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.limit_rows is not None and args.limit_rows < 1:
        raise SystemExit("error: --limit-rows must be at least 1")
    if args.max_tokens < 1:
        raise SystemExit("error: --max-tokens must be at least 1")
    try:
        provider, payload = load_inputs(args)
    except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
        raise SystemExit(f"error: {exc}") from exc
    args.out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    with args.out_jsonl.open("w", encoding="utf-8") as jsonl_file:
        for row in iter_prediction_rows(args, provider, payload):
            rows.append(row)
            jsonl_file.write(json.dumps(row, sort_keys=True) + "\n")
            jsonl_file.flush()
    summary = build_summary(args, provider, payload, rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "LLM trace localization pilot: "
        f"{len(rows)} rows, status={summary['status']}, summary {relative(args.summary)}"
    )
    return 0 if summary.get("all_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
