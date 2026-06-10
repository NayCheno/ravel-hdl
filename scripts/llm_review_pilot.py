#!/usr/bin/env python3
"""Run an LLM-as-reviewer pilot over the human-review study registry."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import tomllib
from pathlib import Path
from typing import Any

from human_review_summary import load_registry, relative, summarize
from llm_repair_loop import ProviderConfig, call_chat_completion, load_provider_config


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "human_review_study.json"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "llm_review_pilot.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "llm_review_pilot_summary.json"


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


def artifact_text(path: str, limit: int) -> str:
    full_path = ROOT / path
    text = full_path.read_text(encoding="utf-8", errors="replace")
    if len(text) <= limit:
        return text
    return text[:limit] + "\n/* truncated for review prompt */\n"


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


def keyword_tokens(task: dict[str, Any]) -> set[str]:
    text = " ".join(
        str(task.get(field, ""))
        for field in ("ground_truth_bug", "expected_property", "category")
    )
    source_location = task.get("source_location")
    if isinstance(source_location, dict):
        text += " " + " ".join(str(value) for value in source_location.values())
    return {
        token
        for token in re.findall(r"[a-zA-Z0-9]+", text.lower())
        if len(token) >= 4
        and token
        not in {
            "review",
            "source",
            "line",
            "file",
            "with",
            "while",
            "under",
            "wrong",
            "cycle",
        }
    }


def score_bug(task: dict[str, Any], response: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    reported = response.get("bug_found")
    summary = " ".join(
        str(response.get(field, ""))
        for field in ("bug_summary", "suspected_location", "evidence")
    ).lower()
    tokens = sorted(keyword_tokens(task))
    matched = [token for token in tokens if token in summary]
    expected_property = str(task.get("expected_property", "")).replace("_", " ").lower()
    property_hits = [
        token for token in expected_property.split() if len(token) >= 4 and token in summary
    ]
    correct = reported is True and (len(matched) >= 2 or len(property_hits) >= 2)
    return correct, {
        "score_method": "keyword_overlap_v1",
        "matched_keywords": matched[:12],
        "required_keywords": tokens[:20],
        "property_hits": property_hits,
    }


def confidence(value: object) -> int:
    if isinstance(value, (int, float)):
        return max(1, min(5, int(round(value))))
    return 1


def review_one(
    *,
    task: dict[str, Any],
    arm: str,
    provider: ProviderConfig,
    reviewer_id: str,
    artifact_char_limit: int,
    temperature: float,
    max_tokens: int,
) -> dict[str, Any]:
    representations = task.get("representations", {})
    artifact_path = representations[arm]
    artifact = artifact_text(artifact_path, artifact_char_limit)
    system_prompt = (
        "You are a hardware design reviewer. Inspect the given artifact for "
        "functional, protocol, latency, or control bugs. Return strict JSON only."
    )
    user_prompt = "\n".join(
        [
            f"Task id: {task['task_id']}",
            f"Category: {task.get('category', '')}",
            f"Representation arm: {arm}",
            "Return exactly this JSON shape:",
            '{"bug_found": boolean, "bug_summary": string, '
            '"suspected_location": string, "confidence_likert_1_5": integer, '
            '"evidence": string}',
            "Keep bug_summary, suspected_location, and evidence each under 160 characters.",
            "Do not include reasoning outside the JSON object.",
            "Artifact:",
            "```",
            artifact,
            "```",
        ]
    )
    started = time.monotonic()
    base_row: dict[str, Any] = {
        "schema": "ravel.human_review.result.v1",
        "reviewer_type": "llm",
        "participant_id": reviewer_id,
        "task_id": task["task_id"],
        "arm": arm,
        "artifact_path": artifact_path,
        "model": provider.model,
        "requested_client": provider.client_mode,
        "proxy_mode": provider.proxy_mode,
        "prompt_hash": prompt_hash(system_prompt, user_prompt),
    }
    content = ""
    try:
        content = call_chat_completion(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            provider,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format_json=True,
        )
        review_time = round(time.monotonic() - started, 3)
        parsed = extract_json_object(content)
        correct, score = score_bug(task, parsed)
        return {
            **base_row,
            "status": "review_scored",
            "client": provider.selected_client or provider.client_mode,
            "review_time_seconds": review_time,
            "bug_found": correct,
            "reviewer_reported_bug": parsed.get("bug_found") is True,
            "confidence_likert_1_5": confidence(parsed.get("confidence_likert_1_5")),
            "time_to_first_bug_seconds": review_time if correct else None,
            "bug_summary": str(parsed.get("bug_summary", ""))[:1000],
            "suspected_location": str(parsed.get("suspected_location", ""))[:500],
            "evidence": str(parsed.get("evidence", ""))[:1000],
            **score,
        }
    except Exception as exc:
        return {
            **base_row,
            "status": "runner_failed",
            "client": provider.selected_client or provider.client_mode,
            "review_time_seconds": round(time.monotonic() - started, 3),
            "bug_found": False,
            "reviewer_reported_bug": None,
            "confidence_likert_1_5": 1,
            "time_to_first_bug_seconds": None,
            "error": str(exc)[:1000],
            "raw_response_excerpt": content[:1000] if content else None,
        }


def selected_tasks(payload: dict[str, Any], task_ids: set[str] | None) -> list[dict[str, Any]]:
    tasks = payload.get("tasks", [])
    if not isinstance(tasks, list):
        return []
    if not task_ids:
        return [task for task in tasks if isinstance(task, dict)]
    return [
        task
        for task in tasks
        if isinstance(task, dict) and isinstance(task.get("task_id"), str)
        and task["task_id"] in task_ids
    ]


def selected_arms(payload: dict[str, Any], arms: set[str] | None) -> list[str]:
    registry_arms = payload.get("arms", [])
    names = [
        arm["name"]
        for arm in registry_arms
        if isinstance(arm, dict) and isinstance(arm.get("name"), str)
    ]
    return [name for name in names if not arms or name in arms]


def load_inputs(args: argparse.Namespace) -> tuple[ProviderConfig, dict[str, Any]]:
    provider = load_provider_config(args.config) if args.config else provider_from_env()
    if provider is None:
        raise RuntimeError("no provider config; pass --config or RAVEL_LLM_* env vars")
    if args.base_url:
        provider.base_url = args.base_url
    if args.model:
        provider.model = args.model
    if args.proxy_url is not None:
        provider.proxy_url = args.proxy_url
    if args.client:
        provider.client = args.client
    payload = load_registry(args.registry)
    return provider, payload


def iter_review_rows(
    args: argparse.Namespace,
    provider: ProviderConfig,
    payload: dict[str, Any],
):
    task_ids = set(args.task_id or []) or None
    arms = set(args.arm or []) or None
    emitted = 0
    for replicate in range(args.replicates):
        reviewer_id = f"llm:{provider.model}:rep{replicate}"
        for task in selected_tasks(payload, task_ids):
            for arm in selected_arms(payload, arms):
                if arm not in task.get("representations", {}):
                    continue
                if args.limit_rows is not None and emitted >= args.limit_rows:
                    return
                emitted += 1
                yield review_one(
                    task=task,
                    arm=arm,
                    provider=provider,
                    reviewer_id=reviewer_id,
                    artifact_char_limit=args.artifact_char_limit,
                    temperature=args.temperature,
                    max_tokens=args.max_tokens,
                )


def build_summary(
    args: argparse.Namespace,
    provider: ProviderConfig,
    payload: dict[str, Any],
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    summary = summarize(payload, rows)
    row_status_counts = summary.get("row_status_counts", {})
    if not isinstance(row_status_counts, dict):
        row_status_counts = {}
    non_scored_count = sum(
        count
        for status, count in row_status_counts.items()
        if status != "review_scored" and isinstance(count, int)
    )
    summary["review_attempt_count"] = len(rows)
    summary["scored_review_count"] = summary.get("scored_result_row_count")
    summary["runner_failed_count"] = row_status_counts.get("runner_failed", 0)
    summary["all_ok"] = bool(summary.get("all_ok")) and non_scored_count == 0
    summary["llm_review_pilot"] = {
        "schema": "ravel.llm_review_pilot.summary.v1",
        "model": provider.model,
        "client": provider.selected_client or provider.client_mode,
        "requested_client": provider.client_mode,
        "proxy_mode": provider.proxy_mode,
        "replicates": args.replicates,
        "limit_rows": args.limit_rows,
        "artifact_char_limit": args.artifact_char_limit,
        "temperature": args.temperature,
        "max_tokens": args.max_tokens,
        "response_format": "json_object",
        "claim_boundary": (
            "LLM reviewer rows are automation evidence and do not count as "
            "human participant evidence."
        ),
    }
    return summary


def run(args: argparse.Namespace) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    provider, payload = load_inputs(args)
    rows = list(iter_review_rows(args, provider, payload))
    return rows, build_summary(args, provider, payload, rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run an LLM reviewer pilot")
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
    parser.add_argument("--task-id", action="append", help="Task id to review")
    parser.add_argument("--arm", action="append", help="Review arm to include")
    parser.add_argument("--replicates", type=int, default=1)
    parser.add_argument("--limit-rows", type=int, help="Stop after this many rows")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--max-tokens", type=int, default=512)
    parser.add_argument("--artifact-char-limit", type=int, default=12000)
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.replicates < 1:
        raise SystemExit("error: --replicates must be at least 1")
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
        for row in iter_review_rows(args, provider, payload):
            rows.append(row)
            jsonl_file.write(json.dumps(row, sort_keys=True) + "\n")
            jsonl_file.flush()
    summary = build_summary(args, provider, payload, rows)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "LLM review pilot: "
        f"{len(rows)} rows, status={summary['status']}, summary {relative(args.summary)}"
    )
    return 0 if summary.get("all_ok") else 1


if __name__ == "__main__":
    sys.exit(main())
