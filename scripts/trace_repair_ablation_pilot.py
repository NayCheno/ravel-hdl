#!/usr/bin/env python3
"""Run a paired trace/no-trace live repair pilot.

The default mode is artifact-safe: without a provider config or environment
provider variables, it writes explicit skipped rows for both arms. With a
provider, it runs the existing repair loop on selected trace-localization
registry cases and records one row per case/condition.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
from typing import Any

try:
    from llm_repair_loop import (
        ProviderConfig,
        call_chat_completion,
        extract_code_from_response,
        load_provider_config,
        repair_loop,
    )
except ModuleNotFoundError:
    from scripts.llm_repair_loop import (
        ProviderConfig,
        call_chat_completion,
        extract_code_from_response,
        load_provider_config,
        repair_loop,
    )


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY = ROOT / "benchmarks" / "trace_localization.json"
DEFAULT_JSONL = ROOT / "build" / "evidence" / "trace_repair_ablation_pilot.jsonl"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "trace_repair_ablation_pilot_summary.json"
DEFAULT_WORKDIR = ROOT / "build" / "repair" / "trace_repair_ablation_pilot"
DEFAULT_POST_VALIDATION_DIR = ROOT / "build" / "evidence"
MAX_POST_VALIDATION_OUTPUT_CHARS = 4000
DEFAULT_CASE_IDS = [
    "parser_bad_line",
    "checker_undeclared_rhs",
    "protocol_ready_cycle",
    "memory_address_width",
]
DEFAULT_CONDITIONS = ("trace_feedback_live_repair", "no_trace_feedback_live_repair")
CONDITIONS = (
    "trace_feedback_live_repair",
    "no_trace_feedback_live_repair",
    "verification_feedback_live_repair",
    "synthesis_feedback_live_repair",
)
POST_VALIDATION_STAGES = {
    "verification_feedback_live_repair": "verification",
    "synthesis_feedback_live_repair": "synthesis",
}
REPAIR_SPEC_OVERRIDES = {
    "parser_bad_line": (
        "Repair the module so it is valid RavelHDL and drives output y with a "
        "constant zero value. Preserve the module name and port list."
    ),
    "checker_undeclared_rhs": (
        "Repair the module so output y is driven by a declared value or a "
        "literal constant. Preserve the module name and port list."
    ),
    "protocol_ready_cycle": (
        "Repair the ready/valid wiring by removing the ready dependency cycle. "
        "Preserve streams a, b, and out, and keep out driven from stream a."
    ),
    "memory_address_width": (
        "Repair the sync memory access so the address width is wide enough for "
        "the declared memory depth. Preserve module behavior otherwise."
    ),
}


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("._-")
    return slug or "unknown"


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
    provider: ProviderConfig,
    args: argparse.Namespace,
) -> ProviderConfig:
    if args.base_url:
        provider.base_url = args.base_url
    if args.model:
        provider.model = args.model
    if args.client:
        provider.client = args.client
        _ = provider.client_mode
    if args.proxy_url is not None:
        provider.proxy_url = args.proxy_url
    return provider


def load_registry(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{relative(path)} must contain a JSON object")
    if payload.get("schema") != "ravel.trace_localization.v1":
        raise ValueError(f"unexpected trace localization schema in {relative(path)}")
    cases = payload.get("cases")
    if not isinstance(cases, list):
        raise ValueError(f"{relative(path)} must contain a cases list")
    return payload


def selected_cases(registry: dict[str, Any], case_ids: list[str]) -> list[dict[str, Any]]:
    cases = {
        str(case.get("case_id")): case
        for case in registry.get("cases", [])
        if isinstance(case, dict)
    }
    selected: list[dict[str, Any]] = []
    missing: list[str] = []
    for case_id in case_ids:
        case = cases.get(case_id)
        if case is None:
            missing.append(case_id)
            continue
        source_path = case.get("source_path")
        if not isinstance(source_path, str) or not (ROOT / source_path).is_file():
            missing.append(case_id)
            continue
        selected.append(case)
    if missing:
        raise ValueError(f"missing or invalid trace repair cases: {', '.join(missing)}")
    return selected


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


def repair_spec(case: dict[str, Any]) -> str:
    case_id = str(case["case_id"])
    if case_id in REPAIR_SPEC_OVERRIDES:
        return REPAIR_SPEC_OVERRIDES[case_id]
    expected = case.get("expected_signal", [])
    if not isinstance(expected, list):
        expected = []
    return (
        "Repair the RavelHDL source so `ravel check` passes while preserving "
        f"the intended module interface. Expected failure signal: {expected}."
    )


def trace_feedback(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "case_id": case.get("case_id"),
        "error_stage": case.get("error_stage"),
        "source_path": case.get("source_path"),
        "expected_signal": case.get("expected_signal", []),
        "ground_truth_source_location": case.get("ground_truth_source_location"),
        "ground_truth_generated_location": case.get("ground_truth_generated_location"),
        "trace_artifacts": case.get("trace_artifacts", []),
        "metric": case.get("metric"),
    }


def verification_feedback(case: dict[str, Any]) -> dict[str, Any]:
    stage = str(case.get("error_stage", "protocol"))
    if stage not in {"lint", "simulation", "protocol", "formal"}:
        stage = "protocol"
    expected = case.get("expected_signal", [])
    if not isinstance(expected, list):
        expected = []
    artifacts = case.get("trace_artifacts", [])
    if not isinstance(artifacts, list):
        artifacts = []
    injected = case.get("injected_artifact")
    if isinstance(injected, str):
        artifacts = [*artifacts, injected]
    return {
        "stage": stage,
        "tool": "trace_repair_ablation_pilot",
        "status": "injected_feedback",
        "ok": False,
        "signals": [str(signal) for signal in expected if isinstance(signal, str)],
        "artifacts": [str(artifact) for artifact in artifacts if isinstance(artifact, str)],
        "diagnostics": (
            f"Injected {case.get('error_stage')} feedback for case {case.get('case_id')}; "
            f"expected signals: {expected}."
        ),
    }


def synthesis_feedback(case: dict[str, Any]) -> dict[str, Any]:
    expected = case.get("expected_signal", [])
    if not isinstance(expected, list):
        expected = []
    return {
        "target": str(case.get("case_id", "trace_repair_case")),
        "category": str(case.get("error_stage", "synthesis")),
        "synth_status": "injected_feedback",
        "synth_ok": False,
        "qor_metrics": {
            "area": None,
            "lut_count": None,
            "cell_count": None,
            "wire_count": None,
            "wire_bits": None,
            "fmax_mhz": None,
            "latency_cycles": None,
            "throughput": None,
            "warnings": [f"expected signals: {', '.join(map(str, expected))}"],
        },
        "diagnostics": (
            f"Injected synthesis/QoR feedback for case {case.get('case_id')}; "
            "preserve functional semantics and repair compiler diagnostics first."
        ),
    }


def condition_feedback(case: dict[str, Any], condition: str) -> dict[str, Any]:
    return {
        "trace_feedback": trace_feedback(case)
        if condition == "trace_feedback_live_repair"
        else None,
        "verification_feedback": verification_feedback(case)
        if condition == "verification_feedback_live_repair"
        else None,
        "synthesis_feedback": synthesis_feedback(case)
        if condition == "synthesis_feedback_live_repair"
        else None,
    }


def post_validation_stage(condition: str) -> str | None:
    return POST_VALIDATION_STAGES.get(condition)


def clipped_text(text: str | None) -> str:
    if not text:
        return ""
    if len(text) <= MAX_POST_VALIDATION_OUTPUT_CHARS:
        return text
    return "[truncated]\n" + text[-MAX_POST_VALIDATION_OUTPUT_CHARS:]


def command_payload(
    command: list[str],
    *,
    result: subprocess.CompletedProcess[str] | None = None,
    timed_out: bool = False,
    missing: bool = False,
) -> dict[str, Any]:
    return {
        "command": command,
        "returncode": result.returncode if result is not None else None,
        "stdout": clipped_text(result.stdout if result is not None else ""),
        "stderr": clipped_text(result.stderr if result is not None else ""),
        "timed_out": timed_out,
        "missing": missing,
    }


def run_command(command: list[str], *, timeout_seconds: int) -> dict[str, Any]:
    try:
        result = subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except FileNotFoundError:
        return command_payload(command, missing=True)
    except subprocess.TimeoutExpired as exc:
        return {
            "command": command,
            "returncode": None,
            "stdout": clipped_text(exc.stdout if isinstance(exc.stdout, str) else ""),
            "stderr": clipped_text(exc.stderr if isinstance(exc.stderr, str) else ""),
            "timed_out": True,
            "missing": False,
        }
    return command_payload(command, result=result)


def structural_metrics(sv_text: str) -> dict[str, int]:
    lines = sv_text.splitlines()
    return {
        "line_count": len(lines),
        "nonempty_line_count": sum(1 for line in lines if line.strip()),
        "module_count": len(re.findall(r"^\s*module\s+", sv_text, re.MULTILINE)),
        "always_ff_count": len(re.findall(r"\balways_ff\b", sv_text)),
        "always_comb_count": len(re.findall(r"\balways_comb\b", sv_text)),
        "assign_count": len(re.findall(r"^\s*assign\s+", sv_text, re.MULTILINE)),
        "assertion_count": len(re.findall(r"\bassert\b", sv_text)),
    }


def first_module_name(sv_text: str) -> str | None:
    match = re.search(r"^\s*module\s+([A-Za-z_][A-Za-z0-9_$]*)", sv_text, re.MULTILINE)
    return match.group(1) if match else None


def verification_tool_command(sv_path: Path) -> tuple[str, list[str]] | None:
    iverilog = shutil.which("iverilog")
    if iverilog:
        return (
            "iverilog",
            [iverilog, "-g2012", "-gsupported-assertions", "-tnull", str(sv_path)],
        )
    verilator = shutil.which("verilator")
    if verilator:
        return (
            "verilator",
            [verilator, "--lint-only", "-Wno-DECLFILENAME", str(sv_path)],
        )
    return None


def yosys_command(sv_path: Path, top_module: str) -> tuple[str, list[str]] | None:
    yosys = shutil.which("yosys")
    if not yosys:
        return None
    sv_arg = str(sv_path).replace("\\", "/").replace('"', '\\"')
    script = (
        f'read_verilog -sv "{sv_arg}"; '
        f"hierarchy -check -top {top_module}; proc; opt; stat"
    )
    return ("yosys", [yosys, "-q", "-p", script])


def post_validation_artifact_stem(
    *,
    label: str,
    condition: str,
    case_id: str,
) -> str:
    return (
        "trace_repair_post_validation_"
        f"{safe_slug(label)}_{safe_slug(condition)}_{safe_slug(case_id)}"
    )


def run_post_validation(
    *,
    condition: str,
    case_id: str,
    task_id: str,
    source_path: Path,
    ravelc: Path,
    artifact_dir: Path,
    label: str,
) -> dict[str, Any] | None:
    stage = post_validation_stage(condition)
    if stage is None:
        return None

    artifact_dir.mkdir(parents=True, exist_ok=True)
    stem = post_validation_artifact_stem(
        label=label,
        condition=condition,
        case_id=case_id,
    )
    sv_path = artifact_dir / f"{stem}.sv"
    artifact_path = artifact_dir / f"{stem}.json"
    emit_command = [str(ravelc), "emit-sv", str(source_path), "-o", str(sv_path)]
    emit = run_command(emit_command, timeout_seconds=180)
    emit_ok = emit["returncode"] == 0 and sv_path.is_file()
    sv_text = sv_path.read_text(encoding="utf-8") if emit_ok else ""

    payload: dict[str, Any] = {
        "schema": "ravel.trace_repair.post_validation.v1",
        "case_id": case_id,
        "task_id": task_id,
        "condition": condition,
        "stage": stage,
        "source_path": relative(source_path),
        "sv_path": relative(sv_path),
        "emit": {**emit, "ok": emit_ok},
        "structural_metrics": structural_metrics(sv_text) if emit_ok else None,
        "tool": {
            "name": None,
            "available": False,
            "ok": False,
            "command": None,
            "returncode": None,
            "stdout": "",
            "stderr": "",
            "timed_out": False,
            "missing": True,
        },
        "all_ok": False,
    }

    if emit_ok and stage == "verification":
        tool = verification_tool_command(sv_path)
        if tool is not None:
            name, command = tool
            result = run_command(command, timeout_seconds=180)
            payload["tool"] = {
                "name": name,
                "available": True,
                **result,
                "ok": result["returncode"] == 0,
            }
    elif emit_ok and stage == "synthesis":
        top_module = first_module_name(sv_text)
        payload["top_module"] = top_module
        if top_module:
            tool = yosys_command(sv_path, top_module)
            if tool is not None:
                name, command = tool
                result = run_command(command, timeout_seconds=240)
                payload["tool"] = {
                    "name": name,
                    "available": True,
                    **result,
                    "ok": result["returncode"] == 0,
                }

    tool_payload = payload.get("tool", {})
    payload["all_ok"] = bool(emit_ok and tool_payload.get("ok") is True)
    payload["artifact_path"] = relative(artifact_path)
    artifact_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return payload


def repair_model_fn(
    provider: ProviderConfig,
    *,
    temperature: float,
    token_budget: int,
):
    def _call(prompt: str) -> str:
        content = call_chat_completion(
            [
                {
                    "role": "system",
                    "content": (
                        "You are a RavelHDL code generator. Return only valid "
                        "RavelHDL source code. Do not include explanations, "
                        "markdown fences, or commentary."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            provider,
            temperature=temperature,
            max_tokens=token_budget,
        )
        return extract_code_from_response(content)

    return _call


def skipped_row(
    *,
    case: dict[str, Any],
    condition: str,
    registry: Path = DEFAULT_REGISTRY,
    reason: str,
    max_iters: int,
    token_budget: int,
) -> dict[str, Any]:
    source_path = str(case["source_path"])
    return {
        "schema": "ravel.live_repair.result.v1",
        "mode": "trace_repair_ablation_pilot",
        "case_id": case["case_id"],
        "task_id": f"trace-repair-{case['case_id']}",
        "condition": condition,
        "fixture": relative(registry),
        "initial_source_path": source_path,
        "status": reason,
        "ok": None,
        "phase": None,
        "repair_iters": 0,
        "max_iters": max_iters,
        "per_call_token_budget": token_budget,
        "token_budget": token_budget * max_iters,
        "temperature": None,
        "diagnostic_codes": [],
        "diagnostics_count": 0,
        "model": None,
        "client": None,
        "requested_client": None,
        "provider_configured": False,
        "provider_request_attempts": 0,
        "provider_retry_count": 0,
        "provider_prompt_tokens": 0,
        "provider_completion_tokens": 0,
        "provider_total_tokens": 0,
        "provider_reasoning_tokens": 0,
        "proxy_mode": "none",
        "proxy_configured": False,
        "trace_available": condition == "trace_feedback_live_repair",
        "trace_feedback_available": condition == "trace_feedback_live_repair",
        "verification_feedback_available": condition == "verification_feedback_live_repair",
        "synthesis_feedback_available": condition == "synthesis_feedback_live_repair",
        "source_path": None,
        "error": None,
    }


def live_row(
    *,
    case: dict[str, Any],
    condition: str,
    registry: Path = DEFAULT_REGISTRY,
    provider: ProviderConfig,
    ravelc: Path,
    workdir: Path,
    post_validation_dir: Path,
    post_validation_label: str,
    max_iters: int,
    token_budget: int,
    temperature: float,
) -> dict[str, Any]:
    case_id = str(case["case_id"])
    source_path = str(case["source_path"])
    task_id = f"trace-repair-{case_id}"
    task_workdir = workdir / condition / task_id
    initial_source = (ROOT / source_path).read_text(encoding="utf-8")
    feedback = condition_feedback(case, condition)
    provider_attempts_before = provider.request_attempts
    provider_retries_before = provider.retry_count
    prompt_tokens_before = provider.prompt_tokens
    completion_tokens_before = provider.completion_tokens
    total_tokens_before = provider.total_tokens
    reasoning_tokens_before = provider.reasoning_tokens
    try:
        result = repair_loop(
            task_id=task_id,
            spec=repair_spec(case),
            initial_source=initial_source,
            workdir=task_workdir,
            ravelc=str(ravelc),
            max_iters=max_iters,
            model_fn=repair_model_fn(
                provider,
                temperature=temperature,
                token_budget=token_budget,
            ),
            trace_feedback=feedback["trace_feedback"],
            verification_feedback=feedback["verification_feedback"],
            synthesis_feedback=feedback["synthesis_feedback"],
        )
        row: dict[str, Any] = {
            "schema": "ravel.live_repair.result.v1",
            "mode": "trace_repair_ablation_pilot",
            "case_id": case_id,
            "task_id": task_id,
            "condition": condition,
            "fixture": relative(registry),
            "initial_source_path": source_path,
            "status": "repair_pass" if result.ok else "repair_failed",
            "ok": result.ok,
            "phase": result.phase,
            "repair_iters": result.iterations,
            "max_iters": max_iters,
            "per_call_token_budget": token_budget,
            "token_budget": token_budget * max_iters,
            "temperature": temperature,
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
            "trace_available": feedback["trace_feedback"] is not None,
            "trace_feedback_available": feedback["trace_feedback"] is not None,
            "verification_feedback_available": feedback["verification_feedback"] is not None,
            "synthesis_feedback_available": feedback["synthesis_feedback"] is not None,
            "source_path": relative(task_workdir / f"{task_id}.rvl"),
            "error": None,
        }
        if result.ok:
            validation = run_post_validation(
                condition=condition,
                case_id=case_id,
                task_id=task_id,
                source_path=task_workdir / f"{task_id}.rvl",
                ravelc=ravelc,
                artifact_dir=post_validation_dir,
                label=post_validation_label,
            )
            if validation is not None:
                row["post_validation_stage"] = validation["stage"]
                row["post_validation_ok"] = validation["all_ok"]
                row["post_validation_artifact"] = validation["artifact_path"]
        return row
    except RuntimeError as exc:
        return {
            **skipped_row(
                case=case,
                condition=condition,
                registry=registry,
                reason="runner_failed",
                max_iters=max_iters,
                token_budget=token_budget,
            ),
            "ok": False,
            "provider_configured": True,
            "provider_request_attempts": provider.request_attempts - provider_attempts_before,
            "provider_retry_count": provider.retry_count - provider_retries_before,
            "provider_prompt_tokens": provider.prompt_tokens - prompt_tokens_before,
            "provider_completion_tokens": provider.completion_tokens - completion_tokens_before,
            "provider_total_tokens": provider.total_tokens - total_tokens_before,
            "provider_reasoning_tokens": provider.reasoning_tokens - reasoning_tokens_before,
            "model": provider.model,
            "client": provider.selected_client or provider.client_mode,
            "requested_client": provider.client_mode,
            "proxy_mode": provider.proxy_mode,
            "proxy_configured": provider.proxy_configured,
            "temperature": temperature,
            "error": str(exc)[:1000],
        }


def median_number(values: list[object]) -> float | None:
    nums = sorted(float(value) for value in values if isinstance(value, (int, float)))
    if not nums:
        return None
    return float(median(nums))


def true_rate(rows: list[dict[str, Any]], key: str) -> float | None:
    usable = [row for row in rows if isinstance(row.get(key), bool)]
    if not usable:
        return None
    return round(sum(1 for row in usable if row[key] is True) / len(usable), 4)


def summarize_condition(condition: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    attempts = [row for row in rows if row.get("status") in {"repair_pass", "repair_failed"}]
    statuses = Counter(str(row.get("status", "unknown")) for row in rows)
    post_validation_rows = [
        row for row in attempts if isinstance(row.get("post_validation_ok"), bool)
    ]
    provider_total_tokens = [
        int(row.get("provider_total_tokens", 0))
        for row in attempts
        if isinstance(row.get("provider_total_tokens"), int)
    ]
    return {
        "condition": condition,
        "row_count": len(rows),
        "repair_attempts": len(attempts),
        "repair_passes": sum(1 for row in attempts if row.get("ok") is True),
        "repair_failures": sum(1 for row in attempts if row.get("ok") is False),
        "repair_pass_rate": true_rate(attempts, "ok"),
        "median_repair_iters": median_number([row.get("repair_iters") for row in attempts]),
        "mean_repair_iters": (
            round(
                sum(float(row.get("repair_iters", 0)) for row in attempts)
                / len(attempts),
                4,
            )
            if attempts
            else None
        ),
        "status_counts": dict(sorted(statuses.items())),
        "trace_feedback_available_values": sorted(
            {
                row.get("trace_feedback_available")
                for row in rows
                if isinstance(row.get("trace_feedback_available"), bool)
            }
        ),
        "verification_feedback_available_values": sorted(
            {
                row.get("verification_feedback_available")
                for row in rows
                if isinstance(row.get("verification_feedback_available"), bool)
            }
        ),
        "synthesis_feedback_available_values": sorted(
            {
                row.get("synthesis_feedback_available")
                for row in rows
                if isinstance(row.get("synthesis_feedback_available"), bool)
            }
        ),
        "token_budget_total": (
            sum(int(row.get("token_budget", 0)) for row in attempts)
            if attempts
            else None
        ),
        "provider_request_attempts_total": (
            sum(int(row.get("provider_request_attempts", 0)) for row in attempts)
            if attempts
            else None
        ),
        "provider_retry_count_total": (
            sum(int(row.get("provider_retry_count", 0)) for row in attempts)
            if attempts
            else None
        ),
        "provider_prompt_tokens_total": (
            sum(int(row.get("provider_prompt_tokens", 0)) for row in attempts)
            if attempts
            else None
        ),
        "provider_completion_tokens_total": (
            sum(int(row.get("provider_completion_tokens", 0)) for row in attempts)
            if attempts
            else None
        ),
        "provider_total_tokens_total": (
            sum(provider_total_tokens) if provider_total_tokens else None
        ),
        "provider_reasoning_tokens_total": (
            sum(int(row.get("provider_reasoning_tokens", 0)) for row in attempts)
            if attempts
            else None
        ),
        "post_validation_count": len(post_validation_rows),
        "post_validation_passes": sum(
            1 for row in post_validation_rows if row.get("post_validation_ok") is True
        ),
        "post_validation_pass_rate": true_rate(post_validation_rows, "post_validation_ok"),
        "post_validation_stages": sorted(
            {
                str(row.get("post_validation_stage"))
                for row in post_validation_rows
                if isinstance(row.get("post_validation_stage"), str)
            }
        ),
        "diagnostic_code_counts": dict(
            sorted(
                Counter(
                    code
                    for row in rows
                    for code in row.get("diagnostic_codes", [])
                    if isinstance(code, str)
                ).items()
            )
        ),
    }


def summarize(rows: list[dict[str, Any]], jsonl: Path, *, registry: Path) -> dict[str, Any]:
    rows_by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        rows_by_condition[str(row.get("condition", "unknown"))].append(row)
    conditions = [
        summarize_condition(condition, rows_by_condition[condition])
        for condition in sorted(rows_by_condition)
    ]
    trace_ids = {
        str(row.get("task_id"))
        for row in rows_by_condition.get("trace_feedback_live_repair", [])
        if row.get("status") in {"repair_pass", "repair_failed"}
    }
    no_trace_ids = {
        str(row.get("task_id"))
        for row in rows_by_condition.get("no_trace_feedback_live_repair", [])
        if row.get("status") in {"repair_pass", "repair_failed"}
    }
    matched = sorted(trace_ids & no_trace_ids)
    runner_failed_count = sum(1 for row in rows if row.get("status") == "runner_failed")
    repair_attempts = sum(
        1 for row in rows if row.get("status") in {"repair_pass", "repair_failed"}
    )
    paired = bool(matched) and trace_ids == no_trace_ids
    provider_configured = any(row.get("provider_configured") is True for row in rows)
    if repair_attempts:
        claim_status = "paired_trace_no_trace_repair_results_available" if paired else "live_repair_results_unpaired"
    elif provider_configured and runner_failed_count:
        claim_status = "provider_or_runner_failed"
    else:
        claim_status = "skipped_no_provider_config"
    return {
        "schema": "ravel.trace_repair_ablation_pilot.summary.v1",
        "mode": "trace_repair_ablation_pilot",
        "jsonl": relative(jsonl),
        "registry": relative(registry),
        "row_count": len(rows),
        "repair_attempts": repair_attempts,
        "condition_summaries": conditions,
        "matched_task_count": len(matched),
        "matched_task_ids": matched,
        "runner_failed_count": runner_failed_count,
        "provider_configured": provider_configured,
        "models": sorted({str(row.get("model")) for row in rows if row.get("model")}),
        "clients": sorted({str(row.get("client")) for row in rows if row.get("client")}),
        "proxy_modes": sorted(
            {str(row.get("proxy_mode")) for row in rows if row.get("proxy_mode")}
        ),
        "claim_status": claim_status,
        "claim_boundary": (
            "This is a small paired live repair pilot over selected trace-localization "
            "registry cases. It reports provider usage when the OpenAI-compatible "
            "endpoint returns usage fields; zero usage means the provider omitted "
            "usage, not that the run was free. It is not a full P5 study by itself."
        ),
        "acceptance": {
            "paired_trace_no_trace_repair_available": paired,
            "repair_metrics_available": repair_attempts > 0,
            "token_budget_reported": any(
                isinstance(row.get("token_budget"), int) for row in rows
            ),
            "provider_usage_reported": any(
                isinstance(row.get("provider_total_tokens"), int)
                and row["provider_total_tokens"] > 0
                for row in rows
            ),
            "runner_health_ok": runner_failed_count == 0,
        },
        "all_ok": runner_failed_count == 0,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run paired trace/no-trace live repair")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--case-id", action="append", help="Trace localization case_id")
    parser.add_argument(
        "--condition",
        action="append",
        choices=CONDITIONS,
        help=(
            "Repair condition to run. Defaults to paired trace/no-trace. "
            "Repeat for verification or synthesis feedback arms."
        ),
    )
    parser.add_argument("--config", type=Path, help="OpenAI-compatible provider config TOML")
    parser.add_argument("--base-url", help="Override provider base URL")
    parser.add_argument("--model", help="Override provider model")
    parser.add_argument("--client", choices=("auto", "openai", "urllib"), help="Override provider client")
    parser.add_argument("--proxy-url", help="Override proxy URL; use 'direct' to ignore proxies")
    parser.add_argument("--out-jsonl", type=Path, default=DEFAULT_JSONL)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--workdir", type=Path, default=DEFAULT_WORKDIR)
    parser.add_argument(
        "--post-validation-dir",
        type=Path,
        default=DEFAULT_POST_VALIDATION_DIR,
        help=(
            "Directory for verification/synthesis post-validation JSON and SV "
            "artifacts. Defaults to build/evidence."
        ),
    )
    parser.add_argument("--max-iters", type=int, default=3)
    parser.add_argument("--token-budget", type=int, default=1024)
    parser.add_argument("--temperature", type=float, default=0.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    registry_path = args.registry if args.registry.is_absolute() else ROOT / args.registry
    out_jsonl = args.out_jsonl if args.out_jsonl.is_absolute() else ROOT / args.out_jsonl
    post_validation_dir = (
        args.post_validation_dir
        if args.post_validation_dir.is_absolute()
        else ROOT / args.post_validation_dir
    )
    try:
        registry = load_registry(registry_path)
        cases = selected_cases(registry, args.case_id or DEFAULT_CASE_IDS)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"trace repair ablation pilot failed: {exc}", file=sys.stderr)
        return 1

    provider = load_provider_config(args.config) if args.config else provider_from_env()
    if provider is not None:
        provider = apply_provider_overrides(provider, args)

    rows: list[dict[str, Any]] = []
    if provider is None:
        for case in cases:
            for condition in args.condition or DEFAULT_CONDITIONS:
                rows.append(
                    skipped_row(
                        case=case,
                        condition=condition,
                        registry=registry_path,
                        reason="skipped_no_provider_config",
                        max_iters=args.max_iters,
                        token_budget=args.token_budget,
                    )
                )
    else:
        try:
            ravelc = ensure_ravelc()
        except RuntimeError as exc:
            for case in cases:
                for condition in args.condition or DEFAULT_CONDITIONS:
                    rows.append(
                        {
                            **skipped_row(
                                case=case,
                                condition=condition,
                                registry=registry_path,
                                reason="runner_failed",
                                max_iters=args.max_iters,
                                token_budget=args.token_budget,
                            ),
                            "ok": False,
                            "provider_configured": True,
                            "model": provider.model,
                            "client": provider.selected_client or provider.client_mode,
                            "requested_client": provider.client_mode,
                            "proxy_mode": provider.proxy_mode,
                            "proxy_configured": provider.proxy_configured,
                            "temperature": args.temperature,
                            "error": str(exc)[:1000],
                        }
                    )
        else:
            for case in cases:
                for condition in args.condition or DEFAULT_CONDITIONS:
                    rows.append(
                        live_row(
                            case=case,
                            condition=condition,
                            registry=registry_path,
                            provider=provider,
                            ravelc=ravelc,
                            workdir=args.workdir,
                            post_validation_dir=post_validation_dir,
                            post_validation_label=out_jsonl.stem,
                            max_iters=args.max_iters,
                            token_budget=args.token_budget,
                            temperature=args.temperature,
                        )
                    )

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    out_jsonl.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    summary = summarize(rows, out_jsonl, registry=registry_path)
    summary_path = args.summary if args.summary.is_absolute() else ROOT / args.summary
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "Trace repair ablation pilot: "
        f"{summary['row_count']} rows, "
        f"claim_status={summary['claim_status']}, "
        f"summary {relative(summary_path)}"
    )
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
