#!/usr/bin/env python3
"""RavelHDL LLM repair-loop experiment harness.

Replay mode does not call any vendor API.
Live repair mode can call an OpenAI-compatible chat completions endpoint
when --repair plus config/env is provided.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tomllib
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


API_USER_AGENT = "ravel-hdl/0.1"

RAVELHDL_SYNTAX_CONSTRAINTS = """RavelHDL syntax constraints:
- Use `reg name: type reset literal;`, not `reg<type>` or Verilog declarations.
- Use `when cond { ... }` inside `seq`, not Verilog `if`.
- Use `:=` for sequential register assignment, not `<=`.
- Use module-scope `drive target = expr;` for outputs/stream fields.
- Use Ravel literals such as `1`, `0`, or typed expressions; do not use Verilog literals like `1'b1`.
- Preserve the original module and ports unless the diagnostic requires a declaration change."""


@dataclass
class ProviderConfig:
    base_url: str
    model: str
    api_key: str
    proxy_url: str = ""
    client: str = "auto"
    timeout_seconds: float = 120.0
    max_retries: int = 0
    selected_client: str = ""
    request_attempts: int = 0
    retry_count: int = 0
    last_error: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def chat_completions_url(self) -> str:
        return chat_completions_url(self.base_url)

    @property
    def proxy_mode(self) -> str:
        proxy_url = self.proxy_url.strip()
        if proxy_url.lower() in {"direct", "none", "off"}:
            return "direct"
        if proxy_url and proxy_url.lower() != "system":
            return "explicit"
        return "system" if urllib.request.getproxies() else "none"

    @property
    def proxy_configured(self) -> bool:
        return self.proxy_mode in {"explicit", "system"}

    @property
    def client_mode(self) -> str:
        client = self.client.strip().lower() or "auto"
        if client not in {"auto", "openai", "urllib"}:
            raise ValueError("provider client must be one of: auto, openai, urllib")
        return client

    @property
    def request_timeout_seconds(self) -> float:
        if self.timeout_seconds <= 0:
            raise ValueError("provider timeout_seconds must be positive")
        return float(self.timeout_seconds)

    @property
    def retry_budget(self) -> int:
        if self.max_retries < 0:
            raise ValueError("provider max_retries must be non-negative")
        return int(self.max_retries)

    def public_payload(self) -> dict[str, object]:
        return {
            "base_url": self.base_url,
            "chat_completions_url": self.chat_completions_url,
            "sdk_base_url": sdk_base_url(self.base_url),
            "model": self.model,
            "client": self.client_mode,
            "api_key": "<redacted>" if self.api_key else "",
            "api_key_configured": bool(self.api_key),
            "proxy_mode": self.proxy_mode,
            "proxy_configured": self.proxy_configured,
            "proxy_url": "<configured>"
            if self.proxy_mode == "explicit"
            else self.proxy_url.strip().lower(),
            "timeout_seconds": self.request_timeout_seconds,
            "max_retries": self.retry_budget,
        }


def chat_completions_url(base_url: str) -> str:
    """Normalize OpenAI-compatible provider URLs.

    Accept provider roots, versioned roots, and full chat-completions endpoints.
    This matches OpenCode Go, whose API docs publish the full endpoint.
    """
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if url.endswith("/v1"):
        return f"{url}/chat/completions"
    return f"{url}/v1/chat/completions"


def sdk_base_url(base_url: str) -> str:
    """Normalize a provider URL for OpenAI SDK clients.

    SDK clients append endpoint paths themselves, so a full
    ``/chat/completions`` endpoint must be reduced to its ``/v1`` prefix.
    """
    url = base_url.rstrip("/")
    suffix = "/chat/completions"
    if url.endswith(suffix):
        return url[: -len(suffix)]
    if url.endswith("/v1"):
        return url
    return f"{url}/v1"


def provider_opener(config: ProviderConfig) -> urllib.request.OpenerDirector:
    proxy_url = config.proxy_url.strip()
    if proxy_url.lower() in {"direct", "none", "off"}:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))
    if proxy_url and proxy_url.lower() != "system":
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    return urllib.request.build_opener()


def _openai_http_client(config: ProviderConfig) -> object | None:
    if config.proxy_mode == "explicit":
        import httpx

        return httpx.Client(
            proxy=config.proxy_url.strip(),
            timeout=config.request_timeout_seconds,
        )
    if config.proxy_mode == "direct":
        import httpx

        return httpx.Client(trust_env=False, timeout=config.request_timeout_seconds)
    return None


def _message_content_text(content: object) -> str | None:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        if parts:
            return "".join(parts)
    return None


def _usage_summary(usage: object) -> str:
    payload = _usage_payload(usage)
    if not payload:
        return ""
    fields: list[str] = []
    for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
        value = payload.get(key)
        if value is not None:
            fields.append(f"{key}={value}")
    details = payload.get("completion_tokens_details")
    if isinstance(details, dict) and details.get("reasoning_tokens") is not None:
        fields.append(f"reasoning_tokens={details['reasoning_tokens']}")
    return ", ".join(fields)


def _usage_payload(usage: object) -> dict[str, Any]:
    if usage is None:
        return {}
    if isinstance(usage, dict):
        return usage
    if hasattr(usage, "model_dump"):
        payload = usage.model_dump()  # type: ignore[union-attr]
        return payload if isinstance(payload, dict) else {}
    return {}


def _usage_int(payload: dict[str, Any], key: str) -> int:
    value = payload.get(key)
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return 0


def _nested_usage_payload(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if hasattr(value, "model_dump"):
        payload = value.model_dump()  # type: ignore[union-attr]
        return payload if isinstance(payload, dict) else {}
    return {}


def accumulate_usage(config: ProviderConfig, usage: object) -> None:
    """Accumulate OpenAI-compatible token usage counters when provided."""
    payload = _usage_payload(usage)
    if not payload:
        return
    config.prompt_tokens += _usage_int(payload, "prompt_tokens")
    config.completion_tokens += _usage_int(payload, "completion_tokens")
    config.total_tokens += _usage_int(payload, "total_tokens")
    details = _nested_usage_payload(payload.get("completion_tokens_details"))
    config.reasoning_tokens += _usage_int(details, "reasoning_tokens")


def _response_format_error(
    source: str,
    content: object,
    *,
    finish_reason: object = None,
    usage: object = None,
) -> RuntimeError:
    details = [
        f"content_type={type(content).__name__}",
        f"finish_reason={finish_reason}",
    ]
    usage_text = _usage_summary(usage)
    if usage_text:
        details.append(usage_text)
    return RuntimeError(f"{source} returned unexpected response format ({'; '.join(details)}).")


def _empty_content_error(
    source: str,
    *,
    finish_reason: object = None,
    usage: object = None,
) -> RuntimeError:
    details = [f"finish_reason={finish_reason}"]
    usage_text = _usage_summary(usage)
    if usage_text:
        details.append(usage_text)
    return RuntimeError(f"{source} returned empty message content ({'; '.join(details)}).")


def _call_openai_sdk(
    messages: list[dict[str, str]],
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    response_format_json: bool = False,
) -> str:
    try:
        from openai import OpenAI
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "OpenAI SDK client requested but the `openai` package is not "
            "installed. Run with `uv run --extra live ...` or set "
            "`client = \"urllib\"`."
        ) from exc

    kwargs: dict[str, object] = {
        "api_key": config.api_key,
        "base_url": sdk_base_url(config.base_url),
        "timeout": config.request_timeout_seconds,
        "default_headers": {"User-Agent": API_USER_AGENT},
    }
    http_client = _openai_http_client(config)
    if http_client is not None:
        kwargs["http_client"] = http_client
    client = OpenAI(**kwargs)
    request: dict[str, object] = {
        "model": config.model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens is not None:
        request["max_tokens"] = max_tokens
    if response_format_json:
        request["response_format"] = {"type": "json_object"}
    completion = client.chat.completions.create(**request)  # type: ignore[arg-type]
    usage = getattr(completion, "usage", None)
    accumulate_usage(config, usage)
    choice = completion.choices[0]
    raw_content = choice.message.content
    content = _message_content_text(raw_content)
    if content is None:
        raise _response_format_error(
            "OpenAI SDK",
            raw_content,
            finish_reason=getattr(choice, "finish_reason", None),
            usage=usage,
        )
    if content == "":
        raise _empty_content_error(
            "OpenAI SDK",
            finish_reason=getattr(choice, "finish_reason", None),
            usage=usage,
        )
    return content


def _call_urllib(
    messages: list[dict[str, str]],
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    response_format_json: bool = False,
) -> str:
    import json as _json
    import urllib.error

    request_body: dict[str, object] = {
        "model": config.model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens is not None:
        request_body["max_tokens"] = max_tokens
    if response_format_json:
        request_body["response_format"] = {"type": "json_object"}
    body = _json.dumps(
        request_body
    ).encode("utf-8")

    headers: dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": API_USER_AGENT,
    }
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"

    req = urllib.request.Request(
        config.chat_completions_url,
        data=body,
        headers=headers,
        method="POST",
    )

    try:
        with provider_opener(config).open(
            req,
            timeout=config.request_timeout_seconds,
        ) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")
        finally:
            exc.close()
        raise RuntimeError(
            f"LLM API returned HTTP {exc.code}: {detail[:500]}"
        ) from exc
    except OSError as exc:
        raise RuntimeError(f"LLM API request failed: {exc}") from exc

    payload = _json.loads(raw)
    usage = payload.get("usage")
    accumulate_usage(config, usage)
    choices = payload.get("choices", [])
    if not choices:
        raise RuntimeError("LLM API returned no choices.")

    choice = choices[0]
    raw_content = choice.get("message", {}).get("content", "")
    content = _message_content_text(raw_content)
    if content is None:
        raise _response_format_error(
            "LLM API",
            raw_content,
            finish_reason=choice.get("finish_reason"),
            usage=usage,
        )
    if content == "":
        raise _empty_content_error(
            "LLM API",
            finish_reason=choice.get("finish_reason"),
            usage=usage,
        )

    return content


def _openai_sdk_not_installed(exc: BaseException) -> bool:
    return isinstance(exc, RuntimeError) and "not installed" in str(exc)


def _retryable_provider_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    retry_tokens = (
        "timed out",
        "timeout",
        "temporarily unavailable",
        "connection reset",
        "connection aborted",
        "remote end closed",
        "http 429",
        "http 500",
        "http 502",
        "http 503",
        "http 504",
    )
    return any(token in text for token in retry_tokens)


def _call_provider_with_retry(
    config: ProviderConfig,
    call_once: Callable[[], str],
) -> str:
    max_retries = config.retry_budget
    for attempt_index in range(max_retries + 1):
        if attempt_index > 0:
            config.retry_count += 1
        config.request_attempts += 1
        try:
            config.last_error = ""
            return call_once()
        except Exception as exc:
            config.last_error = str(exc)
            if (
                attempt_index >= max_retries
                or _openai_sdk_not_installed(exc)
                or not _retryable_provider_error(exc)
            ):
                raise
    raise RuntimeError("provider retry loop exhausted without an exception")


def call_chat_completion(
    messages: list[dict[str, str]],
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    response_format_json: bool = False,
) -> str:
    client_mode = config.client_mode
    if client_mode in {"auto", "openai"}:
        try:
            config.selected_client = "openai"
            return _call_provider_with_retry(
                config,
                lambda: _call_openai_sdk(
                    messages,
                    config,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format_json=response_format_json,
                ),
            )
        except RuntimeError as exc:
            if client_mode == "openai" or "not installed" not in str(exc):
                raise
            config.selected_client = ""
    config.selected_client = "urllib"
    return _call_provider_with_retry(
        config,
        lambda: _call_urllib(
            messages,
            config,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format_json=response_format_json,
        ),
    )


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
    phase: str | None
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

def call_model(prompt: str, config: ProviderConfig | None = None) -> str:
    """Call an LLM via OpenAI-compatible chat completions API.

    When `config` is None, falls back to the ``RAVEL_LLM_BASE_URL``,
    ``RAVEL_LLM_MODEL``, and ``RAVEL_LLM_API_KEY`` environment variables.
    """
    if config is None:
        import os

        base_url = os.environ.get("RAVEL_LLM_BASE_URL", "")
        model = os.environ.get("RAVEL_LLM_MODEL", "")
        api_key = os.environ.get("RAVEL_LLM_API_KEY", "")
        if not base_url or not model:
            raise RuntimeError(
                "No provider config and RAVEL_LLM_BASE_URL/RAVEL_LLM_MODEL "
                "environment variables are not set."
            )
    else:
        base_url = config.base_url
        model = config.model
        api_key = config.api_key

    if config is None:
        proxy_url = os.environ.get("RAVEL_LLM_PROXY_URL", "")
        config = ProviderConfig(
            base_url=base_url,
            model=model,
            api_key=api_key,
            proxy_url=proxy_url,
            client=os.environ.get("RAVEL_LLM_CLIENT", "auto"),
        )
    messages = [
        {
            "role": "system",
            "content": (
                "You are a RavelHDL code generator. "
                "Return only valid RavelHDL source code. "
                "Do not include explanations, markdown fences, or commentary."
            ),
        },
        {"role": "user", "content": prompt},
    ]
    content = call_chat_completion(messages, config, temperature=0.0)

    return extract_code_from_response(content)


def extract_code_from_response(response: str) -> str:
    """Extract RavelHDL source code from a model response.

    Handles responses wrapped in markdown code fences (`` ```ravel `` or
    `` ``` ``), and passes through plain-text responses unchanged.
    """
    text = response.strip()

    # Try to find a code fence block
    lines = text.split("\n")
    fence_start: int | None = None
    fence_end: int | None = None

    for i, line in enumerate(lines):
        stripped = line.strip()
        if fence_start is None and stripped.startswith("```"):
            fence_start = i
        elif fence_start is not None and stripped == "```":
            fence_end = i
            break

    if fence_start is not None and fence_end is not None and fence_end > fence_start:
        inner = lines[fence_start + 1 : fence_end]
        return "\n".join(inner).strip()

    # No fence found — return raw text
    return text

def config_string(
    table: dict[str, object], field: str, allow_empty: bool = False
) -> str:
    value = table.get(field)
    if not isinstance(value, str) or (not allow_empty and not value.strip()):
        raise ValueError(f"provider config must include string field `{field}`")
    return value


def config_float(table: dict[str, object], field: str, default: float) -> float:
    value = table.get(field, default)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        result = float(value)
    elif isinstance(value, str) and value.strip():
        result = float(value)
    else:
        raise ValueError(f"provider config field `{field}` must be a number")
    if result <= 0:
        raise ValueError(f"provider config field `{field}` must be positive")
    return result


def config_int(table: dict[str, object], field: str, default: int) -> int:
    value = table.get(field, default)
    if isinstance(value, int) and not isinstance(value, bool):
        result = value
    elif isinstance(value, str) and value.strip():
        result = int(value)
    else:
        raise ValueError(f"provider config field `{field}` must be an integer")
    if result < 0:
        raise ValueError(f"provider config field `{field}` must be non-negative")
    return result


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
        proxy_url=config_string(provider, "proxy_url", allow_empty=True)
        if "proxy_url" in provider
        else os.environ.get("RAVEL_LLM_PROXY_URL", ""),
        client=config_string(provider, "client", allow_empty=True)
        if "client" in provider
        else os.environ.get("RAVEL_LLM_CLIENT", "auto"),
        timeout_seconds=config_float(provider, "timeout_seconds", 120.0),
        max_retries=config_int(provider, "max_retries", 0),
    )


def compact_synthesis_feedback(feedback: object) -> dict[str, object] | None:
    if not isinstance(feedback, dict):
        return None

    metrics = feedback.get("qor_metrics")
    if not isinstance(metrics, dict):
        metrics = {}

    warnings = metrics.get("warnings", [])
    if not isinstance(warnings, list):
        warnings = []
    warnings = [warning for warning in warnings if isinstance(warning, str)][:3]

    diagnostics = feedback.get("diagnostics")
    diagnostics_excerpt = None
    if isinstance(diagnostics, str) and diagnostics.strip():
        diagnostics_excerpt = diagnostics.strip()[-1200:]

    synth_ok = feedback.get("synth_ok")
    if not isinstance(synth_ok, bool):
        synth_ok = None

    return {
        "schema": "ravel.synthesis_feedback_compact.v1",
        "target": feedback.get("target") if isinstance(feedback.get("target"), str) else None,
        "category": feedback.get("category") if isinstance(feedback.get("category"), str) else None,
        "synth_status": (
            feedback.get("synth_status")
            if isinstance(feedback.get("synth_status"), str)
            else None
        ),
        "synth_ok": synth_ok,
        "metrics": {
            "area": metrics.get("area"),
            "lut_count": metrics.get("lut_count"),
            "cell_count": metrics.get("cell_count"),
            "wire_count": metrics.get("wire_count"),
            "wire_bits": metrics.get("wire_bits"),
            "fmax_mhz": metrics.get("fmax_mhz"),
            "latency_cycles": metrics.get("latency_cycles"),
            "throughput": metrics.get("throughput"),
        },
        "warnings": warnings,
        "diagnostics_excerpt": diagnostics_excerpt,
        "repair_guidance": (
            "Use synthesis warnings and QoR metrics as secondary feedback; "
            "preserve functional semantics and fix compiler diagnostics first."
        ),
    }


def compact_trace_feedback(feedback: object) -> dict[str, object] | None:
    if not isinstance(feedback, dict):
        return None

    expected_signal = feedback.get("expected_signal", [])
    if not isinstance(expected_signal, list):
        expected_signal = []
    expected_signal = [signal for signal in expected_signal if isinstance(signal, str)][:5]

    trace_artifacts = feedback.get("trace_artifacts", [])
    if not isinstance(trace_artifacts, list):
        trace_artifacts = []
    trace_artifacts = [
        artifact for artifact in trace_artifacts if isinstance(artifact, str)
    ][:5]

    source_location = feedback.get("ground_truth_source_location")
    if not isinstance(source_location, dict):
        source_location = None

    generated_location = feedback.get("ground_truth_generated_location")
    if not isinstance(generated_location, dict):
        generated_location = None

    return {
        "schema": "ravel.trace_feedback_compact.v1",
        "case_id": feedback.get("case_id")
        if isinstance(feedback.get("case_id"), str)
        else None,
        "error_stage": feedback.get("error_stage")
        if isinstance(feedback.get("error_stage"), str)
        else None,
        "source_path": feedback.get("source_path")
        if isinstance(feedback.get("source_path"), str)
        else None,
        "expected_signal": expected_signal,
        "ground_truth_source_location": source_location,
        "ground_truth_generated_location": generated_location,
        "trace_artifacts": trace_artifacts,
        "metric": feedback.get("metric") if isinstance(feedback.get("metric"), str) else None,
        "repair_guidance": (
            "Use trace-localized source locations to repair the RavelHDL "
            "intent, not the generated SystemVerilog artifact."
        ),
    }


def compact_verification_feedback(feedback: object) -> dict[str, object] | None:
    if not isinstance(feedback, dict):
        return None

    stage = feedback.get("stage")
    if not isinstance(stage, str) or stage not in {
        "lint",
        "simulation",
        "protocol",
        "formal",
    }:
        return None

    status = feedback.get("status")
    if not isinstance(status, str):
        status = None

    ok = feedback.get("ok")
    if not isinstance(ok, bool):
        ok = None

    signals = feedback.get("signals", [])
    if not isinstance(signals, list):
        signals = []
    signals = [signal for signal in signals if isinstance(signal, str)][:5]

    artifacts = feedback.get("artifacts", [])
    if not isinstance(artifacts, list):
        artifacts = []
    artifacts = [artifact for artifact in artifacts if isinstance(artifact, str)][:5]

    diagnostics = feedback.get("diagnostics")
    diagnostics_excerpt = None
    if isinstance(diagnostics, str) and diagnostics.strip():
        diagnostics_excerpt = diagnostics.strip()[-1200:]

    return {
        "schema": "ravel.verification_feedback_compact.v1",
        "stage": stage,
        "tool": feedback.get("tool") if isinstance(feedback.get("tool"), str) else None,
        "status": status,
        "ok": ok,
        "signals": signals,
        "artifacts": artifacts,
        "diagnostics_excerpt": diagnostics_excerpt,
        "repair_guidance": (
            "Use verification failures as secondary repair evidence; keep the "
            "source in RavelHDL and preserve the original hardware intent."
        ),
    }


def compact_diagnostics_feedback(diagnostics_json: dict[str, object]) -> dict[str, object]:
    diagnostics = diagnostics_json.get("diagnostics", [])
    if not isinstance(diagnostics, list):
        diagnostics = []

    phase = diagnostics_json.get("phase")
    if not isinstance(phase, str):
        phase = None

    compact_diagnostics: list[dict[str, object]] = []
    for diagnostic in diagnostics[:5]:
        if not isinstance(diagnostic, dict):
            continue
        message = diagnostic.get("message")
        hint = diagnostic.get("hint")
        compact_diagnostics.append(
            {
                "code": diagnostic.get("code")
                if isinstance(diagnostic.get("code"), str)
                else None,
                "severity": diagnostic.get("severity")
                if isinstance(diagnostic.get("severity"), str)
                else None,
                "message": message[:400] if isinstance(message, str) else None,
                "hint": hint[:400] if isinstance(hint, str) else None,
                "span": diagnostic.get("span")
                if isinstance(diagnostic.get("span"), dict)
                else None,
            }
        )

    return {
        "schema": "ravel.diagnostics_feedback_compact.v1",
        "ok": bool(diagnostics_json.get("ok")),
        "phase": phase,
        "diagnostics_count": len(diagnostics),
        "diagnostic_codes": diagnostic_codes(diagnostics_json),
        "diagnostics": compact_diagnostics,
        "truncated": len(diagnostics) > len(compact_diagnostics),
        "repair_guidance": (
            "Prioritize diagnostics in order, preserve the requested hardware "
            "intent, and return corrected RavelHDL source only."
        ),
    }


def build_repair_prompt(
    spec: str,
    source: str,
    diagnostics_json: dict[str, object],
    trace_feedback: object = None,
    verification_feedback: object = None,
    synthesis_feedback: object = None,
) -> str:
    diagnostics_feedback = compact_diagnostics_feedback(diagnostics_json)
    diagnostics_text = json.dumps(diagnostics_feedback, ensure_ascii=False, indent=2)
    compact_trace = compact_trace_feedback(trace_feedback)
    trace_text = ""
    if compact_trace is not None:
        trace_text = (
            "\nTrace-localized feedback JSON:\n"
            f"{json.dumps(compact_trace, ensure_ascii=False, indent=2)}\n"
        )
    compact_verification = compact_verification_feedback(verification_feedback)
    verification_text = ""
    if compact_verification is not None:
        verification_text = (
            "\nVerification feedback JSON:\n"
            f"{json.dumps(compact_verification, ensure_ascii=False, indent=2)}\n"
        )
    compact_feedback = compact_synthesis_feedback(synthesis_feedback)
    synthesis_text = ""
    if compact_feedback is not None:
        synthesis_text = (
            "\nSynthesis/QoR feedback JSON:\n"
            f"{json.dumps(compact_feedback, ensure_ascii=False, indent=2)}\n"
        )
    return (
        "Original specification:\n"
        f"{spec}\n\n"
        "Current RavelHDL source:\n"
        f"{source}\n\n"
        "Diagnostics feedback JSON:\n"
        f"{diagnostics_text}\n\n"
        f"{trace_text}"
        f"{verification_text}"
        f"{synthesis_text}"
        f"{RAVELHDL_SYNTAX_CONSTRAINTS}\n\n"
        "Return corrected RavelHDL source only."
    )


def repair_loop(
    task_id: str,
    spec: str,
    initial_source: str,
    workdir: Path,
    ravelc: str = "ravelc",
    max_iters: int = 3,
    model_fn: Callable[[str], str] | None = None,
    provider_config: ProviderConfig | None = None,
    trace_feedback: object = None,
    verification_feedback: object = None,
    synthesis_feedback: object = None,
) -> RepairResult:
    """Run the repair loop.

    If `model_fn` is provided, it is used directly. Otherwise, the
    built-in `call_model` is used together with `provider_config`
    (or environment variables when `provider_config` is None).
    """
    if model_fn is None:
        config = provider_config

        def _call(prompt: str) -> str:
            return call_model(prompt, config)

        model_fn = _call

    workdir.mkdir(parents=True, exist_ok=True)
    source = initial_source
    diagnostics: list[dict] = []

    for iteration in range(max_iters + 1):
        source_path = workdir / f"{task_id}.rvl"
        source_path.write_text(source, encoding="utf-8")
        check = run_ravel_check(ravelc, source_path)
        diagnostics = check.diagnostics
        if check.ok:
            return RepairResult(task_id, True, check.phase, iteration, source, diagnostics)
        if iteration == max_iters:
            break
        prompt = build_repair_prompt(
            spec,
            source,
            check.payload(),
            trace_feedback,
            verification_feedback,
            synthesis_feedback,
        )
        source = model_fn(prompt)

    return RepairResult(task_id, False, check.phase, max_iters, source, diagnostics)


def diagnostic_codes(diagnostics_json: dict[str, object]) -> list[str]:
    diagnostics = diagnostics_json.get("diagnostics", [])
    if not isinstance(diagnostics, list):
        return []
    return [
        diagnostic["code"]
        for diagnostic in diagnostics
        if isinstance(diagnostic, dict) and isinstance(diagnostic.get("code"), str)
    ]


def replay_stage_fields(
    diagnostics_json: dict[str, object],
    *,
    iterations: int,
    trace_feedback: dict[str, object] | None = None,
    verification_feedback: dict[str, object] | None = None,
    synthesis_feedback: dict[str, object] | None = None,
) -> dict[str, object]:
    diagnostics = diagnostics_json.get("diagnostics", [])
    if not isinstance(diagnostics, list):
        diagnostics = []
    phase = diagnostics_json.get("phase")
    check_ok = bool(diagnostics_json.get("ok"))
    synth_ok = synthesis_feedback.get("synth_ok") if synthesis_feedback else None
    verification_ok = verification_feedback.get("ok") if verification_feedback else None
    verification_stage = verification_feedback.get("stage") if verification_feedback else None
    return {
        "status": "check_pass" if check_ok else "check_failed",
        "parse_ok": phase == "check" or check_ok,
        "check_ok": check_ok,
        "emit_ok": None,
        "lint_ok": verification_ok if verification_stage == "lint" else None,
        "sim_ok": verification_ok if verification_stage == "simulation" else None,
        "protocol_ok": verification_ok if verification_stage == "protocol" else None,
        "formal_ok": verification_ok if verification_stage == "formal" else None,
        "synth_ok": synth_ok,
        "repair_rounds": iterations,
        "repair_iters": iterations,
        "token_budget": 0,
        "wall_time_ms": 0,
        "model": None,
        "seed": 0,
        "trace_available": trace_feedback is not None,
        "diagnostics_count": len(diagnostics),
    }


def repair_result_stage_fields(result: RepairResult) -> dict[str, object]:
    return {
        "status": "check_pass" if result.ok else "check_failed",
        "parse_ok": result.phase == "check" or result.ok,
        "check_ok": result.ok,
        "emit_ok": None,
        "lint_ok": None,
        "sim_ok": None,
        "protocol_ok": None,
        "formal_ok": None,
        "synth_ok": None,
        "repair_rounds": result.iterations,
        "repair_iters": result.iterations,
        "token_budget": 0,
        "wall_time_ms": None,
        "model": None,
        "seed": 0,
        "trace_available": None,
        "diagnostics_count": len(result.diagnostics),
    }


def required_string(payload: dict[str, object], field: str) -> str:
    value = payload.get(field)
    if not isinstance(value, str) or not value:
        raise ValueError(f"replay fixture must include string field `{field}`")
    return value


def load_replay_fixtures(path: Path) -> list[dict[str, object]]:
    if path.suffix == ".jsonl":
        fixtures: list[dict[str, object]] = []
        for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            payload = json.loads(line)
            if not isinstance(payload, dict):
                raise ValueError(f"replay JSONL line {line_no} must be an object")
            fixtures.append(payload)
        return fixtures

    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("replay fixture must be a JSON object")
    return [payload]


def validate_replay_fixture(payload: dict[str, object]) -> dict[str, object]:
    diagnostics_json = payload.get("diagnostics_json")
    if not isinstance(diagnostics_json, dict):
        raise ValueError("replay fixture must include object field `diagnostics_json`")

    task_id = required_string(payload, "task_id")
    spec = required_string(payload, "spec")
    initial_source = required_string(payload, "initial_source")
    model_response = required_string(payload, "model_response")
    diagnostics_feedback = compact_diagnostics_feedback(diagnostics_json)
    trace_feedback = compact_trace_feedback(payload.get("trace_feedback"))
    verification_feedback = compact_verification_feedback(
        payload.get("verification_feedback")
    )
    synthesis_feedback = compact_synthesis_feedback(payload.get("synthesis_feedback"))
    prompt = build_repair_prompt(
        spec,
        initial_source,
        diagnostics_json,
        trace_feedback,
        verification_feedback,
        synthesis_feedback,
    )

    result = {
        "schema": "ravel.repair_replay.v2",
        "mode": "replay",
        "task_id": task_id,
        "iterations": 1,
        "diagnostic_codes": diagnostic_codes(diagnostics_json),
        "diagnostics_feedback": diagnostics_feedback,
        "prompt": prompt,
        "model_response": model_response,
        "trace_feedback": trace_feedback,
        "has_trace_feedback": trace_feedback is not None,
        "verification_feedback": verification_feedback,
        "has_verification_feedback": verification_feedback is not None,
        "synthesis_feedback": synthesis_feedback,
        "has_synthesis_feedback": synthesis_feedback is not None,
        "has_repair_hint": any(
            isinstance(diagnostic, dict) and bool(diagnostic.get("hint"))
            for diagnostic in diagnostics_json.get("diagnostics", [])
            if isinstance(diagnostics_json.get("diagnostics", []), list)
        ),
        "repeated_diagnostics": [],
        "new_diagnostics_introduced": [],
    }
    result.update(
        replay_stage_fields(
            diagnostics_json,
            iterations=1,
            trace_feedback=trace_feedback,
            verification_feedback=verification_feedback,
            synthesis_feedback=synthesis_feedback,
        )
    )
    return result


def run_replay_fixture(fixture_path: Path) -> dict[str, object]:
    rows = [validate_replay_fixture(payload) for payload in load_replay_fixtures(fixture_path)]
    if len(rows) != 1:
        return replay_batch_summary(fixture_path.parent, rows, fixture_format=fixture_path.suffix)
    return rows[0]


def replay_batch_summary(
    replay_dir: Path, rows: list[dict[str, object]], *, fixture_format: str
) -> dict[str, object]:
    code_counts: dict[str, int] = {}
    for row in rows:
        for code in row.get("diagnostic_codes", []):
            if isinstance(code, str):
                code_counts[code] = code_counts.get(code, 0) + 1
    stage_counts = {
        "parse_ok": sum(1 for row in rows if row.get("parse_ok") is True),
        "check_ok": sum(1 for row in rows if row.get("check_ok") is True),
        "emit_ok": sum(1 for row in rows if row.get("emit_ok") is True),
        "lint_ok": sum(1 for row in rows if row.get("lint_ok") is True),
        "sim_ok": sum(1 for row in rows if row.get("sim_ok") is True),
        "protocol_ok": sum(1 for row in rows if row.get("protocol_ok") is True),
        "formal_ok": sum(1 for row in rows if row.get("formal_ok") is True),
        "synth_ok": sum(1 for row in rows if row.get("synth_ok") is True),
    }
    hint_count = sum(1 for row in rows if row.get("has_repair_hint") is True)
    synthesis_feedback_count = sum(
        1 for row in rows if row.get("has_synthesis_feedback") is True
    )
    trace_feedback_count = sum(
        1 for row in rows if row.get("has_trace_feedback") is True
    )
    verification_feedback_count = sum(
        1 for row in rows if row.get("has_verification_feedback") is True
    )
    return {
        "schema": "ravel.repair_eval.v2",
        "mode": "replay_batch",
        "fixture_dir": str(replay_dir),
        "fixture_format": fixture_format,
        "total_fixtures": len(rows),
        "first_pass_success": 0,
        "repaired_success": None,
        "repaired_success_after_n_rounds": None,
        "repair_hint_count": hint_count,
        "repair_hint_coverage": (hint_count / len(rows)) if rows else 0,
        "synthesis_feedback_count": synthesis_feedback_count,
        "synthesis_feedback_coverage": (
            synthesis_feedback_count / len(rows) if rows else 0
        ),
        "trace_feedback_count": trace_feedback_count,
        "trace_feedback_coverage": trace_feedback_count / len(rows) if rows else 0,
        "verification_feedback_count": verification_feedback_count,
        "verification_feedback_coverage": (
            verification_feedback_count / len(rows) if rows else 0
        ),
        "repeated_diagnostics": sorted(
            code for code, count in code_counts.items() if count > 1
        ),
        "new_diagnostics_introduced": [],
        "stage_counts": stage_counts,
        "diagnostic_code_counts": code_counts,
        "fixtures": [
            {
                "task_id": row["task_id"],
                "iterations": row["iterations"],
                "repair_iters": row["repair_iters"],
                "parse_ok": row["parse_ok"],
                "check_ok": row["check_ok"],
                "emit_ok": row["emit_ok"],
                "lint_ok": row["lint_ok"],
                "sim_ok": row["sim_ok"],
                "protocol_ok": row["protocol_ok"],
                "formal_ok": row["formal_ok"],
                "synth_ok": row["synth_ok"],
                "token_budget": row["token_budget"],
                "wall_time_ms": row["wall_time_ms"],
                "seed": row["seed"],
                "trace_available": row["trace_available"],
                "diagnostics_count": row["diagnostics_count"],
                "diagnostic_codes": row["diagnostic_codes"],
                "has_repair_hint": row["has_repair_hint"],
                "has_trace_feedback": row["has_trace_feedback"],
                "has_verification_feedback": row["has_verification_feedback"],
                "has_synthesis_feedback": row["has_synthesis_feedback"],
                "repeated_diagnostics": row["repeated_diagnostics"],
                "new_diagnostics_introduced": row["new_diagnostics_introduced"],
            }
            for row in rows
        ],
    }


def run_replay_batch(replay_dir: Path) -> dict[str, object]:
    jsonl_fixtures = sorted(replay_dir.glob("*.jsonl"))
    if jsonl_fixtures:
        rows = [
            row
            for fixture_path in jsonl_fixtures
            for row in (validate_replay_fixture(payload) for payload in load_replay_fixtures(fixture_path))
        ]
        return replay_batch_summary(replay_dir, rows, fixture_format="jsonl")

    fixtures = sorted(replay_dir.glob("*.json"))
    rows = [validate_replay_fixture(json.loads(path.read_text(encoding="utf-8"))) for path in fixtures]
    return replay_batch_summary(replay_dir, rows, fixture_format="json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "RavelHDL LLM repair-loop harness. "
            "Supports replay (deterministic, no API) and live repair modes."
        )
    )
    parser.add_argument(
        "--replay",
        type=Path,
        help="Replay one fixed repair fixture without calling a model API.",
    )
    parser.add_argument(
        "--repair",
        type=Path,
        help=(
            "Path to a JSON repair task file with keys: task_id, spec, "
            "initial_source. Runs the live repair loop with the configured "
            "or environment-provided LLM."
        ),
    )
    parser.add_argument(
        "--workdir",
        type=Path,
        default=Path("build/repair"),
        help="Working directory for repair artifacts.  Default: build/repair.",
    )
    parser.add_argument(
        "--max-iters",
        type=int,
        default=3,
        help="Maximum repair iterations.  Default: 3.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Load an LLM provider config TOML.",
    )
    parser.add_argument(
        "--print-config",
        action="store_true",
        help="Validate --config and print redacted provider metadata.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="ravel llm repair harness 0.2.0",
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
            if args.replay.is_dir():
                result = run_replay_batch(args.replay)
            else:
                result = run_replay_fixture(args.replay)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            raise SystemExit(f"error: {exc}") from exc
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
        return
    if args.repair:
        try:
            task_payload = json.loads(args.repair.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"error: cannot read repair task: {exc}") from exc
        if not isinstance(task_payload, dict):
            raise SystemExit("error: repair task must be a JSON object")
        task_id = required_string(task_payload, "task_id")
        spec = required_string(task_payload, "spec")
        initial_source = required_string(task_payload, "initial_source")
        try:
            result = repair_loop(
                task_id=task_id,
                spec=spec,
                initial_source=initial_source,
                workdir=args.workdir,
                ravelc="ravelc",
                max_iters=args.max_iters,
                provider_config=provider_config,
                trace_feedback=task_payload.get("trace_feedback"),
                verification_feedback=task_payload.get("verification_feedback"),
                synthesis_feedback=task_payload.get("synthesis_feedback"),
            )
        except RuntimeError as exc:
            raise SystemExit(f"error: repair failed: {exc}") from exc
        output = {
            "schema": "ravel.repair_result.v2",
            "mode": "repair",
            "task_id": result.task_id,
            "ok": result.ok,
            "phase": result.phase,
            "iterations": result.iterations,
            "diagnostic_codes": [
                d.get("code") for d in result.diagnostics if isinstance(d, dict)
            ],
            "source": result.source,
        }
        output.update(repair_result_stage_fields(result))
        if provider_config is not None:
            output["model"] = provider_config.model
        print(json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True))
        return
    # No mode selected — print a minimal status line for health checks
    config_status = "configured" if provider_config else "unconfigured"
    env_status = ""
    if not provider_config:
        import os
        if os.environ.get("RAVEL_LLM_BASE_URL"):
            env_status = " (env vars set)"
    print(f"ravel-llm-repair: {config_status}{env_status}")


if __name__ == "__main__":
    main()
