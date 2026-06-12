#!/usr/bin/env python3
"""RavelHDL cold-start benchmark runner.

- --mode check     Local compiler check on existing source files (no model).
- --mode replay    Deterministically rerun source paths recorded in a prior
                   JSONL result file.
- --mode live      Call an LLM to generate RavelHDL/SystemVerilog from task
                   descriptions, then check and optionally lint.

Targets:
- ravel           Generate RavelHDL, run ravel check + emit-sv, optional SV lint.
- systemverilog   Generate SystemVerilog directly, optional SV lint.

Repair: --repair-rounds N enables up to N repair iterations using compiler
diagnostics feedback in ravel target mode.

Output: JSONL (one object per line) to stdout or --output file.
"""

from __future__ import annotations
from pathlib import Path
import argparse
import csv
import json
import os
import subprocess
import sys
import time
from typing import Any, Callable

from llm_repair_loop import (
    ProviderConfig,
    call_chat_completion,
    chat_completions_url,
    load_provider_config,
    sdk_base_url,
)


ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "prompts"
BUILD = ROOT / "build" / "benchmarks"
SIM_BUILD = ROOT / "build" / "sim"
SIM_TB_DIR = ROOT / "tests" / "sim"
DEFAULT_TASKS = ROOT / "benchmarks" / "seed_tasks.csv"
SUITE_REGISTRY = ROOT / "benchmarks" / "suites.json"
ABLATION_REGISTRY = ROOT / "benchmarks" / "ablations.json"
BASELINE_REGISTRY = ROOT / "benchmarks" / "baselines.json"
TASK_REQUIREMENT_FIELDS = (
    "requires_protocol",
    "requires_qor",
    "requires_property",
    "requires_trace",
)
INTERFACE_CONTRACT_CACHE: dict[str, dict[str, Any] | None] = {}

# ── metadata ────────────────────────────────────────────────────────


def _git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True, cwd=ROOT,
        )
        return result.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def _compiler_version() -> str:
    try:
        cargo_toml = ROOT / "Cargo.toml"
        with open(cargo_toml, encoding="utf-8") as f:
            for line in f:
                if line.startswith("version"):
                    return line.split("=")[1].strip().strip('"')
    except (OSError, IndexError):
        pass
    return "unknown"


def _prompt_hash(prompt_text: str) -> str:
    import hashlib
    return hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:16]


def _metadata_fields() -> dict[str, object]:
    return {
        "git_commit": _git_commit(),
        "compiler_version": _compiler_version(),
    }


def _load_ablation_registry() -> list[dict[str, Any]]:
    payload = json.loads(ABLATION_REGISTRY.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.benchmark.ablations.v1":
        raise SystemExit(f"unsupported ablation registry schema in {ABLATION_REGISTRY}")
    ablations = payload.get("ablations", [])
    if not isinstance(ablations, list):
        raise SystemExit("ablation registry must contain an ablations list")
    return ablations


def _ablation_by_name(name: str | None) -> dict[str, Any] | None:
    if name is None:
        return None
    ablations = {str(entry.get("name")): entry for entry in _load_ablation_registry()}
    if name not in ablations:
        available = ", ".join(sorted(ablations))
        raise SystemExit(f"unknown ablation {name!r}; available ablations: {available}")
    return ablations[name]


def _ablation_fields(ablation: dict[str, Any] | None) -> dict[str, object]:
    if ablation is None:
        return {
            "ablation": None,
            "ablation_label": None,
            "ablation_disabled_capability": None,
            "ablation_runner_flag": None,
            "ablation_expected_effect": None,
            "ablation_failure_trace_fields": None,
        }
    return {
        "ablation": ablation["name"],
        "ablation_label": ablation["label"],
        "ablation_disabled_capability": ablation["disabled_capability"],
        "ablation_runner_flag": ablation["runner_flag"],
        "ablation_expected_effect": ablation["expected_effect"],
        "ablation_failure_trace_fields": ablation["failure_trace_fields"],
    }


def _ablation_prompt_note(ablation: dict[str, Any] | None) -> str:
    if ablation is None:
        return ""
    return (
        "\n\nAblation condition: "
        f"{ablation['label']}. Do not rely on "
        f"{ablation['disabled_capability']}."
    )


def _ablation_system_prompt(target: str, ablation: dict[str, Any] | None) -> str | None:
    if target != "ravel" or ablation is None:
        return None
    name = ablation.get("name")
    if name == "no_grammar_constraints":
        return (
            "You generate RavelHDL hardware intent source.\n\n"
            "Return only source code. Do not include Markdown fences or explanations.\n"
            "Use readable hardware intent structure for the requested module, but do not "
            "use the canonical grammar checklist or in-context grammar constraints."
        )
    if name == "no_canonical_profile":
        return _load_prompt_path("prompts/baselines/ravel_surface_profile_system.md")
    return None


def _load_baseline_registry() -> dict[str, Any]:
    payload = json.loads(BASELINE_REGISTRY.read_text(encoding="utf-8"))
    if payload.get("schema") != "ravel.benchmark.baselines.v1":
        raise SystemExit(f"unsupported baseline registry schema in {BASELINE_REGISTRY}")
    baselines = payload.get("baselines", [])
    if not isinstance(baselines, list):
        raise SystemExit("baseline registry must contain a baselines list")
    return payload


def _baseline_by_name(name: str | None) -> dict[str, Any] | None:
    if name is None:
        return None
    payload = _load_baseline_registry()
    baselines = {str(entry.get("name")): entry for entry in payload["baselines"]}
    if name not in baselines:
        available = ", ".join(sorted(baselines))
        raise SystemExit(f"unknown baseline {name!r}; available baselines: {available}")
    baseline = dict(baselines[name])
    baseline["shared_controls"] = payload.get("shared_controls", {})
    return baseline


def _baseline_fields(baseline: dict[str, Any] | None) -> dict[str, object]:
    if baseline is None:
        return {
            "baseline": None,
            "baseline_label": None,
            "baseline_target": None,
            "baseline_prompt_path": None,
            "baseline_runner_flag": None,
            "baseline_quantitative": None,
            "baseline_expected_output": None,
            "baseline_comparison_role": None,
            "baseline_shared_controls": None,
        }
    return {
        "baseline": baseline["name"],
        "baseline_label": baseline["label"],
        "baseline_target": baseline["target"],
        "baseline_prompt_path": baseline["prompt_path"],
        "baseline_runner_flag": baseline["runner_flag"],
        "baseline_quantitative": baseline["quantitative"],
        "baseline_expected_output": baseline["expected_output"],
        "baseline_comparison_role": baseline["comparison_role"],
        "baseline_shared_controls": baseline.get("shared_controls", {}),
    }

# ── configuration ──────────────────────────────────────────────────


def _provider_from_env_or_config(config_path: str | None = None) -> ProviderConfig:
    if config_path:
        return load_provider_config(Path(config_path))
    return ProviderConfig(
        base_url=os.environ.get("RAVEL_LLM_BASE_URL", ""),
        model=os.environ.get("RAVEL_LLM_MODEL", ""),
        api_key=os.environ.get("RAVEL_LLM_API_KEY", ""),
        proxy_url=os.environ.get("RAVEL_LLM_PROXY_URL", ""),
        client=os.environ.get("RAVEL_LLM_CLIENT", "auto"),
        timeout_seconds=float(os.environ.get("RAVEL_LLM_TIMEOUT_SECONDS", "120") or 120),
        max_retries=int(os.environ.get("RAVEL_LLM_MAX_RETRIES", "0") or 0),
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
        # Validate before starting a live run so bad CLI values fail cheaply.
        _ = provider.client_mode
    if args.proxy_url is not None:
        provider.proxy_url = args.proxy_url
    if getattr(args, "provider_timeout_seconds", None) is not None:
        provider.timeout_seconds = args.provider_timeout_seconds
        _ = provider.request_timeout_seconds
    if getattr(args, "provider_max_retries", None) is not None:
        provider.max_retries = args.provider_max_retries
        _ = provider.retry_budget
    return provider


def _provider_configured(config: ProviderConfig) -> bool:
    return bool(config.base_url and config.model and config.api_key)


# ── model caller ───────────────────────────────────────────────────


def _call_model(
    system_prompt: str,
    user_prompt: str,
    config: ProviderConfig,
    *,
    temperature: float = 0.0,
) -> str:
    return call_chat_completion(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        config,
        temperature=temperature,
    )


def _load_prompt(name: str) -> str:
    return (PROMPTS / name).read_text(encoding="utf-8")


def _load_prompt_path(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _ravel_ast_json(source_path: str) -> dict[str, Any] | None:
    if source_path in INTERFACE_CONTRACT_CACHE:
        return INTERFACE_CONTRACT_CACHE[source_path]
    try:
        proc = subprocess.run(
            [
                "cargo",
                "run",
                "-q",
                "-p",
                "ravel-cli",
                "--",
                "ast-json",
                source_path,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        INTERFACE_CONTRACT_CACHE[source_path] = None
        return None
    if proc.returncode != 0:
        INTERFACE_CONTRACT_CACHE[source_path] = None
        return None
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        INTERFACE_CONTRACT_CACHE[source_path] = None
        return None
    if not isinstance(payload, dict):
        INTERFACE_CONTRACT_CACHE[source_path] = None
        return None
    INTERFACE_CONTRACT_CACHE[source_path] = payload
    return payload


def _ravel_type_name(ty: Any) -> str:
    if ty == "Clock":
        return "clock"
    if ty == "Reset":
        return "reset"
    if ty == "Bit":
        return "bit"
    if ty == "Bool":
        return "bool"
    if isinstance(ty, dict):
        if "UInt" in ty:
            return f"u{ty['UInt']}"
        if "Int" in ty:
            return f"i{ty['Int']}"
    return str(ty)


def _sv_type_name(ty: Any) -> str:
    if isinstance(ty, str) and ty in {"Clock", "Reset", "Bit", "Bool"}:
        return "logic"
    if isinstance(ty, dict):
        if "UInt" in ty:
            width = int(ty["UInt"])
            return "logic" if width <= 1 else f"logic [{width - 1}:0]"
        if "Int" in ty:
            width = int(ty["Int"])
            return "logic signed" if width <= 1 else f"logic signed [{width - 1}:0]"
    return "logic"


def _direction_name(direction: str) -> str:
    return "input" if direction == "Input" else "output"


def _stream_fields(stream: dict[str, Any]) -> list[tuple[str, str, Any]]:
    name = str(stream.get("name", "stream"))
    payload_ty = stream.get("payload_ty", "Bit")
    if stream.get("direction") == "Input":
        return [
            (f"{name}_valid", "input", "Bit"),
            (f"{name}_ready", "output", "Bit"),
            (f"{name}_data", "input", payload_ty),
        ]
    return [
        (f"{name}_valid", "output", "Bit"),
        (f"{name}_ready", "input", "Bit"),
        (f"{name}_data", "output", payload_ty),
    ]


def _reference_source_path(task: dict[str, str]) -> str:
    return (
        task.get("reference_source_path", "").strip()
        or task.get("source_path", "").strip()
    )


def _interface_contract(task: dict[str, str], target: str) -> tuple[str, dict[str, object]]:
    reference_source = _reference_source_path(task)
    metadata: dict[str, object] = {
        "prompt_interface_contract_present": False,
        "prompt_interface_contract_source": reference_source or None,
        "prompt_interface_contract_hash": None,
        "prompt_interface_contract_module": None,
        "prompt_interface_contract_kind": None,
    }
    if not reference_source or not reference_source.endswith(".rvl"):
        return "", metadata

    ast = _ravel_ast_json(reference_source)
    if ast is None:
        return "", metadata
    module_name = str(ast.get("name", "")).strip()
    if not module_name:
        return "", metadata

    lines = [
        "Interface contract from the reference task source:",
        f"- Reference source: {reference_source}",
        f"- Module name: {module_name}",
        "- Use exactly this module name and do not rename ports.",
    ]
    ports = ast.get("ports", [])
    streams = ast.get("streams", [])
    if target == "systemverilog":
        if ports:
            lines.append("- Scalar ports:")
            for port in ports:
                direction = _direction_name(str(port.get("direction", "Input")))
                ty = _sv_type_name(port.get("ty"))
                lines.append(f"  - {direction} {ty} {port.get('name')}")
        if streams:
            lines.append("- Ready/valid streams use these flattened SystemVerilog ports:")
            for stream in streams:
                for field_name, direction, field_ty in _stream_fields(stream):
                    lines.append(f"  - {direction} {_sv_type_name(field_ty)} {field_name}")
    else:
        if ports:
            lines.append("- Scalar ports:")
            for port in ports:
                direction = _direction_name(str(port.get("direction", "Input")))
                lines.append(
                    f"  - {direction} {port.get('name')}: "
                    f"{_ravel_type_name(port.get('ty'))}"
                )
        if streams:
            lines.append("- Ready/valid stream ports:")
            for stream in streams:
                direction = _direction_name(str(stream.get("direction", "Input")))
                payload = _ravel_type_name(stream.get("payload_ty"))
                lines.append(
                    f"  - stream {stream.get('name')}: "
                    f"{direction} ready_valid<{payload}>"
                )
    text = "\n".join(lines)
    metadata.update(
        {
            "prompt_interface_contract_present": True,
            "prompt_interface_contract_hash": _prompt_hash(text),
            "prompt_interface_contract_module": module_name,
            "prompt_interface_contract_kind": "ravel_ast_json_interface_v1",
        }
    )
    return text, metadata


# ── source helpers ─────────────────────────────────────────────────


def _extract_code(text: str) -> str:
    """Extract the first fenced code block from text, or return the text as-is."""
    lines = text.splitlines()
    in_fence = False
    fence_lines: list[str] = []
    for line in lines:
        if line.strip().startswith("```") and not in_fence:
            in_fence = True
            continue
        if line.strip().startswith("```") and in_fence:
            break
        if in_fence:
            fence_lines.append(line)
    if fence_lines:
        return "\n".join(fence_lines)
    return text.strip()


def _char_count(text: str) -> int:
    return len(text)


def _line_count(text: str) -> int:
    return max(1, len(text.splitlines()))


def _task_bool(task: dict[str, str], field: str) -> bool | None:
    value = task.get(field, "").strip().lower()
    if value == "true":
        return True
    if value == "false":
        return False
    return None


def _trace_feedback_disabled(ablation: dict[str, Any] | None) -> bool:
    return ablation is not None and ablation.get("name") == "no_trace_feedback"


# ── compiler helpers ───────────────────────────────────────────────


def _ravel_check(source_path: str) -> dict[str, Any]:
    """Run 'ravel check --json' and return parsed payload."""
    proc = subprocess.run(
        ["cargo", "run", "-q", "-p", "ravel-cli", "--", "check", "--json", source_path],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if proc.returncode != 0:
        try:
            return json.loads(proc.stdout)
        except json.JSONDecodeError:
            return {"ok": False, "phase": "runner_failed", "diagnostics": []}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "phase": "runner_failed", "diagnostics": []}


def _ravel_emit_sv(source_path: str, output_path: Path) -> bool:
    """Run 'ravel emit-sv -o <path>' and return success."""
    proc = subprocess.run(
        [
            "cargo", "run", "-q", "-p", "ravel-cli", "--",
            "emit-sv", source_path, "-o", str(output_path),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return proc.returncode == 0


def _ravel_trace_available(source_path: str) -> bool:
    """Return whether trace-json can be produced for a checked Ravel source."""
    proc = subprocess.run(
        ["cargo", "run", "-q", "-p", "ravel-cli", "--", "trace-json", source_path],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return proc.returncode == 0


def _sv_lint(sv_path: Path, tool: str = "verilator") -> tuple[bool, list[str]]:
    """Lint generated SV with verilator or iverilog."""
    if tool == "verilator":
        proc = subprocess.run(
            ["verilator", "--lint-only", "-Wno-DECLFILENAME", str(sv_path)],
            capture_output=True, text=True, timeout=60,
        )
    elif tool == "iverilog":
        proc = subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-gsupported-assertions",
                "-t",
                "null",
                "-o",
                os.devnull,
                str(sv_path),
            ],
            capture_output=True, text=True, timeout=60,
        )
    else:
        return False, [f"unknown lint tool: {tool}"]
    diags = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
    return proc.returncode == 0, diags


def _find_linter(tool: str) -> bool:
    import shutil
    return shutil.which(tool) is not None


def _find_iverilog() -> str | None:
    import shutil

    found = shutil.which("iverilog")
    if found:
        return found
    for candidate in (
        Path(r"C:\iverilog\bin\iverilog.exe"),
        Path(r"C:\iverilog\bin\iverilog"),
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def _vvp_for(iverilog: str) -> str | None:
    import shutil

    iverilog_path = Path(iverilog)
    sibling = iverilog_path.parent / ("vvp.exe" if iverilog_path.suffix == ".exe" else "vvp")
    if sibling.is_file():
        return str(sibling)
    return shutil.which("vvp")


def _run_icarus_testbench(
    gate: str,
    prepare_sv: Callable[[Path], bool],
) -> tuple[bool | None, str]:
    """Run a checked-in Icarus testbench after materializing build/sim/<gate>.sv."""
    testbench = SIM_TB_DIR / f"{gate}_tb.sv"
    if not testbench.is_file():
        return None, "no_testbench"

    iverilog = _find_iverilog()
    if iverilog is None:
        return None, "tool_missing"
    vvp = _vvp_for(iverilog)
    if vvp is None:
        return None, "vvp_missing"

    SIM_BUILD.mkdir(parents=True, exist_ok=True)
    sv_path = SIM_BUILD / f"{gate}.sv"
    vvp_path = SIM_BUILD / f"{gate}.vvp"
    if not prepare_sv(sv_path):
        return False, "emit_failed"

    try:
        compile_proc = subprocess.run(
            [
                iverilog,
                "-g2012",
                "-gno-assertions",
                "-I",
                str(ROOT),
                "-o",
                str(vvp_path),
                str(testbench),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if compile_proc.returncode != 0:
            return False, "compile_failed"

        run_proc = subprocess.run(
            [vvp, str(vvp_path)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return False, "timeout"

    if "FAIL:" in run_proc.stdout:
        return False, "assertion_failed"
    if run_proc.returncode != 0:
        return False, "run_failed"
    return True, "pass"


def _ravel_sim_icarus(source_path: str) -> tuple[bool | None, str]:
    """Run the checked-in Icarus testbench for a Ravel source if one exists."""
    gate = Path(source_path).stem
    return _run_icarus_testbench(
        gate,
        lambda sv_path: _ravel_emit_sv(source_path, sv_path),
    )


def _materialized_path(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def _copy_sv_for_sim(source_path: str, output_path: Path) -> bool:
    source = _materialized_path(source_path)
    if not source.is_file():
        return False
    try:
        output_path.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    except OSError:
        return False
    return True


def _live_sim_gate(task: dict[str, str], generated_source_path: str) -> str:
    reference_source = _reference_source_path(task)
    if reference_source.endswith(".rvl"):
        return Path(reference_source).stem
    return Path(generated_source_path).stem


def _live_sim_icarus(
    task: dict[str, str],
    *,
    target: str,
    source_path: str,
    emit_ok: bool,
) -> tuple[bool | None, str]:
    """Run live generated Ravel/SV through the reference testbench when available."""
    if not emit_ok:
        return None, "not_run_emit_failed"
    gate = _live_sim_gate(task, source_path)
    if target == "ravel":
        return _run_icarus_testbench(
            gate,
            lambda sv_path: _ravel_emit_sv(source_path, sv_path),
        )
    return _run_icarus_testbench(
        gate,
        lambda sv_path: _copy_sv_for_sim(source_path, sv_path),
    )


# ── benchmark row builders ─────────────────────────────────────────


def _base_row(
    task: dict[str, str],
    schema: str = "v1",
    ablation: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
) -> dict[str, object]:
    schema_ver = "ravel.benchmark.result.v2" if schema == "v2" else "ravel.benchmark.result.v1"
    row = {
        "schema": schema_ver,
        "task_id": task["task_id"],
        "category": task.get("category", ""),
        "name": task.get("name", ""),
        "target": task.get("target", "ravel"),
        "difficulty": task.get("difficulty", ""),
        "oracle": task.get("oracle", ""),
        "source_path": task.get("source_path", ""),
    }
    for field in TASK_REQUIREMENT_FIELDS:
        row[field] = _task_bool(task, field)
    row.update(_ablation_fields(ablation))
    row.update(_baseline_fields(baseline))
    return row


def _todo_row(
    task: dict[str, str],
    schema: str = "v1",
    ablation: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
) -> dict[str, object]:
    row = _base_row(task, schema, ablation, baseline)
    row["status"] = "todo"
    return row

def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            text = line.strip()
            if not text:
                continue
            try:
                row = json.loads(text)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{path}:{line_no}: invalid JSONL row: {exc}") from exc
            if not isinstance(row, dict):
                raise SystemExit(f"{path}:{line_no}: replay row must be an object")
            rows.append(row)
    return rows


def _replay_rows(
    tasks: list[dict[str, str]],
    replay_input: Path,
    schema: str,
    *,
    ablation: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    lint_tool: str | None = None,
    sim_tool: str | None = None,
    seed: int = 0,
    token_budget: int = 0,
) -> list[dict[str, object]]:
    prior_by_task = {str(row.get("task_id")): row for row in _load_jsonl(replay_input)}
    rows: list[dict[str, object]] = []
    for task in tasks:
        prior = prior_by_task.get(task["task_id"])
        replay_task = dict(task)
        if prior is None:
            row = _base_row(replay_task, schema, ablation, baseline)
            row.update(
                {
                    "status": "replay_missing",
                    "replay_input": str(replay_input),
                    "source_path": replay_task.get("source_path", ""),
                }
            )
            if schema == "v2":
                row.update(_v2_stage_fields(seed=seed, token_budget=token_budget))
            rows.append(row)
            continue

        source_path = str(prior.get("source_path") or replay_task.get("source_path") or "")
        replay_task["source_path"] = source_path
        row = _check_row(
            replay_task,
            schema,
            ablation=ablation,
            baseline=baseline,
            lint_tool=lint_tool,
            sim_tool=sim_tool,
            seed=seed,
            token_budget=token_budget,
        )
        row["replay_input"] = str(replay_input)
        row["replay_prior_status"] = prior.get("status")
        if row.get("status") == "check_pass":
            row["status"] = "replay_pass"
        elif row.get("status") == "check_failed":
            row["status"] = "replay_failed"
        rows.append(row)
    return rows


def _check_row(
    task: dict[str, str],
    schema: str = "v1",
    *,
    ablation: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    lint_tool: str | None = None,
    sim_tool: str | None = None,
    seed: int = 0,
    token_budget: int = 0,
) -> dict[str, object]:
    t0 = time.monotonic()
    row = _base_row(task, schema, ablation, baseline)
    source_path = task.get("source_path", "").strip()

    if not source_path:
        row.update({"status": "todo", "source_path": ""})
        if schema == "v2":
            row.update(
                _v2_stage_fields(
                    sim_tool=sim_tool,
                    sim_status="not_run_no_source" if sim_tool else None,
                    seed=seed,
                    token_budget=token_budget,
                    wall_time_ms=int((time.monotonic() - t0) * 1000),
                )
            )
        return row

    full_path = ROOT / source_path
    if not full_path.exists():
        row.update({"status": "runner_failed", "source_path": source_path, "error": "file not found"})
        if schema == "v2":
            row.update(
                _v2_stage_fields(
                    parse_ok=False,
                    check_ok=False,
                    emit_ok=False,
                    sim_tool=sim_tool,
                    sim_status="not_run_missing_source" if sim_tool else None,
                    seed=seed,
                    token_budget=token_budget,
                    wall_time_ms=int((time.monotonic() - t0) * 1000),
                )
            )
        return row

    payload = _ravel_check(source_path)
    ok = bool(payload.get("ok", False))
    diagnostics = payload.get("diagnostics", [])
    diagnostic_codes = [d.get("code", "") for d in diagnostics if d.get("code")]
    parse_ok = payload.get("phase") == "check"
    emit_ok = False
    lint_ok: bool | None = None
    lint_name: str | None = None
    lint_status: str | None = None
    sim_ok: bool | None = None
    sim_status: str | None = "not_run_check_failed" if sim_tool else None
    trace_available = False

    if ok:
        BUILD.mkdir(parents=True, exist_ok=True)
        sv_path = BUILD / f"{task['task_id']}.sv"
        emit_ok = _ravel_emit_sv(source_path, sv_path)
        trace_available = (
            False
            if _trace_feedback_disabled(ablation)
            else _ravel_trace_available(source_path)
        )
        if lint_tool is not None:
            lint_name = lint_tool
            if not emit_ok:
                lint_status = "not_run_emit_failed"
            elif _find_linter(lint_tool):
                lint_ok = _sv_lint(sv_path, lint_tool)[0]
                lint_status = "pass" if lint_ok else "fail"
            else:
                lint_status = "tool_missing"
        if sim_tool is not None:
            if sim_tool == "icarus" and emit_ok:
                sim_ok, sim_status = _ravel_sim_icarus(source_path)
            else:
                sim_status = "not_run_emit_failed"

    row.update({
        "status": "check_pass" if ok else "check_failed",
        "source_path": source_path,
        "ok": ok,
        "phase": payload.get("phase"),
        "diagnostic_codes": diagnostic_codes,
        "diagnostic_count": len(diagnostics),
    })
    if schema == "v2":
        row.update(
            _v2_stage_fields(
                parse_ok=parse_ok,
                check_ok=ok,
                emit_ok=emit_ok,
                lint_ok=lint_ok,
                lint_tool=lint_name,
                lint_status=lint_status,
                sim_ok=sim_ok,
                sim_tool=sim_tool,
                sim_status=sim_status,
                diagnostics_count=len(diagnostics),
                repair_rounds=0,
                seed=seed,
                token_budget=token_budget,
                wall_time_ms=int((time.monotonic() - t0) * 1000),
                trace_available=trace_available,
            )
        )
    return row


def _v2_stage_fields(
    *,
    parse_ok: bool | None = None,
    check_ok: bool | None = None,
    emit_ok: bool | None = None,
    lint_ok: bool | None = None,
    lint_tool: str | None = None,
    lint_status: str | None = None,
    sim_ok: bool | None = None,
    sim_tool: str | None = None,
    sim_status: str | None = None,
    protocol_ok: bool | None = None,
    formal_ok: bool | None = None,
    synth_ok: bool | None = None,
    diagnostics_count: int = 0,
    repair_rounds: int = 0,
    seed: int = 0,
    token_budget: int = 0,
    wall_time_ms: int | None = None,
    model: str | None = None,
    trace_available: bool | None = None,
) -> dict[str, object]:
    return {
        "parse_ok": parse_ok,
        "check_ok": check_ok,
        "emit_ok": emit_ok,
        "lint_ok": lint_ok,
        "lint_tool": lint_tool,
        "lint_status": lint_status,
        "sim_ok": sim_ok,
        "sim_tool": sim_tool,
        "sim_status": sim_status,
        "protocol_ok": protocol_ok,
        "formal_ok": formal_ok,
        "synth_ok": synth_ok,
        "diagnostics_count": diagnostics_count,
        "repair_rounds": repair_rounds,
        "repair_iters": repair_rounds,
        "token_budget": token_budget,
        "wall_time_ms": wall_time_ms,
        "model": model,
        "seed": seed,
        "trace_available": trace_available,
    }


# ── live mode ──────────────────────────────────────────────────────


def _live_generate_and_check(
    task: dict[str, str],
    config: ProviderConfig,
    *,
    ablation: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    repair_rounds: int = 0,
    lint_sv: bool = False,
    lint_tool: str = "verilator",
    sim_tool: str | None = None,
    schema: str = "v1",
    seed: int = 0,
    token_budget: int = 0,
    temperature: float = 0.0,
) -> dict[str, object]:
    row = _base_row(task, schema, ablation, baseline)
    target = task.get("target", "ravel")
    description = task.get("description", task.get("name", ""))
    t0 = time.monotonic()
    provider_attempts_before = config.request_attempts
    provider_retries_before = config.retry_count
    prompt_tokens_before = config.prompt_tokens
    completion_tokens_before = config.completion_tokens
    total_tokens_before = config.total_tokens
    reasoning_tokens_before = config.reasoning_tokens

    BUILD.mkdir(parents=True, exist_ok=True)

    try:
        if baseline is not None:
            system_prompt = _load_prompt_path(str(baseline["prompt_path"]))
        elif target == "ravel":
            system_prompt = _load_prompt("ravel_generator_system_prompt.md")
        else:
            system_prompt = (
                "You are a SystemVerilog RTL designer. "
                "Return only valid synthesizable SystemVerilog code. "
                "Use 'module'/'endmodule'. Do not include explanations or markdown fences."
            )
        system_prompt = _ablation_system_prompt(target, ablation) or system_prompt

        interface_contract, interface_fields = _interface_contract(task, target)
        interface_section = (
            f"\n\n{interface_contract}" if interface_contract else ""
        )
        user_prompt = (
            f"Task: {description}\n\n"
            f"Generate {'RavelHDL' if target == 'ravel' else 'SystemVerilog'} code for this task."
            f"{interface_section}"
        ) + _ablation_prompt_note(ablation)

        generated = _call_model(system_prompt, user_prompt, config, temperature=temperature)
        source = _extract_code(generated)
        generated_chars = _char_count(source)
        generated_lines = _line_count(source)
        total_calls = 1

        ext = ".rvl" if target == "ravel" else ".sv"
        temp_source = BUILD / f"{task['task_id']}{ext}"
        temp_source.write_text(source, encoding="utf-8")
        source_path = temp_source.relative_to(ROOT).as_posix()

        parse_ok = False
        check_ok = False
        emit_ok = False
        diagnostic_codes: list[str] = []
        last_source = source
        repair_iterations = 0

        if target == "ravel":
            payload = _ravel_check(source_path)
            parse_ok = payload.get("phase") == "check"
            check_ok = bool(payload.get("ok", False))
            diagnostics = payload.get("diagnostics", [])
            diagnostic_codes = [d.get("code", "") for d in diagnostics if d.get("code")]

            repair_prompt_template = _load_prompt("ravel_repair_prompt_template.md")
            while repair_rounds > 0 and not check_ok:
                repair_rounds -= 1
                repair_iterations += 1

                repair_user = (
                    repair_prompt_template
                    .replace("{{SPEC}}", description)
                    .replace("{{SOURCE}}", last_source)
                    .replace("{{DIAGNOSTICS_JSON}}", json.dumps(diagnostics, indent=2))
                )

                repaired = _call_model(system_prompt, repair_user, config, temperature=temperature)
                last_source = _extract_code(repaired)
                total_calls += 1

                temp_source.write_text(last_source, encoding="utf-8")

                payload = _ravel_check(source_path)
                parse_ok = payload.get("phase") == "check"
                check_ok = bool(payload.get("ok", False))
                diagnostics = payload.get("diagnostics", [])
                diagnostic_codes = [d.get("code", "") for d in diagnostics if d.get("code")]

            if check_ok:
                sv_path = BUILD / f"{task['task_id']}.sv"
                emit_ok = _ravel_emit_sv(source_path, sv_path)
        else:
            parse_ok = True
            check_ok = True
            emit_ok = True

        sv_lint_ok: bool | None = None
        sv_lint_status: str | None = None
        if lint_sv and not emit_ok:
            sv_lint_status = "not_run_emit_failed"
        elif lint_sv and _find_linter(lint_tool):
            sv_path = BUILD / f"{task['task_id']}.sv"
            if not sv_path.exists() and target == "systemverilog":
                sv_path = temp_source
            sv_lint_ok, _ = _sv_lint(sv_path, lint_tool)
            sv_lint_status = "pass" if sv_lint_ok else "fail"
        elif lint_sv:
            sv_lint_status = "tool_missing"

        sim_ok: bool | None = None
        sim_status: str | None = None
        if sim_tool is not None:
            if sim_tool == "icarus":
                sim_ok, sim_status = _live_sim_icarus(
                    task,
                    target=target,
                    source_path=source_path,
                    emit_ok=emit_ok,
                )
            else:
                sim_status = "not_run_unsupported_tool"

        elapsed_ms = int((time.monotonic() - t0) * 1000)

        row.update({
            "status": "check_pass" if (check_ok and parse_ok) else "check_failed",
            "target": target,
            "model": config.model,
            "client": config.selected_client or config.client_mode,
            "requested_client": config.client_mode,
            "provider_configured": _provider_configured(config),
            "proxy_mode": config.proxy_mode,
            "proxy_configured": config.proxy_configured,
            "provider_timeout_seconds": config.request_timeout_seconds,
            "provider_max_retries": config.retry_budget,
            "provider_request_attempts": config.request_attempts - provider_attempts_before,
            "provider_retry_count": config.retry_count - provider_retries_before,
            "provider_prompt_tokens": config.prompt_tokens - prompt_tokens_before,
            "provider_completion_tokens": config.completion_tokens - completion_tokens_before,
            "provider_total_tokens": config.total_tokens - total_tokens_before,
            "provider_reasoning_tokens": config.reasoning_tokens - reasoning_tokens_before,
            "temperature": temperature,
            "parse_ok": parse_ok,
            "check_ok": check_ok,
            "emit_ok": emit_ok,
            "sv_lint_ok": sv_lint_ok if lint_sv else None,
            "sv_lint_tool": lint_tool if lint_sv else None,
            "sv_lint_status": sv_lint_status if lint_sv else None,
            "repair_iterations": repair_iterations,
            "diagnostic_codes": diagnostic_codes,
            "source_chars": generated_chars,
            "generated_lines": generated_lines,
            "model_calls": total_calls,
            "elapsed_ms": elapsed_ms,
            "source_path": source_path,
            "prompt_hash": _prompt_hash(system_prompt + user_prompt),
        })
        row.update(interface_fields)
        if schema == "v2":
            row.update(
                _v2_stage_fields(
                    parse_ok=parse_ok,
                    check_ok=check_ok,
                    emit_ok=emit_ok,
                    lint_ok=sv_lint_ok if lint_sv else None,
                    lint_tool=lint_tool if lint_sv else None,
                    lint_status=sv_lint_status if lint_sv else None,
                    sim_ok=sim_ok,
                    sim_tool=sim_tool,
                    sim_status=sim_status,
                    diagnostics_count=len(diagnostic_codes),
                    repair_rounds=repair_iterations,
                    seed=seed,
                    token_budget=token_budget,
                    wall_time_ms=elapsed_ms,
                    model=config.model,
                    trace_available=_ravel_trace_available(source_path)
                    if target == "ravel" and check_ok
                    else None,
                )
            )
        row.update(_metadata_fields())
    except Exception as exc:
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        row.update({
            "status": "runner_failed",
            "target": target,
            "model": config.model,
            "client": config.selected_client or config.client_mode,
            "requested_client": config.client_mode,
            "provider_configured": _provider_configured(config),
            "proxy_mode": config.proxy_mode,
            "proxy_configured": config.proxy_configured,
            "provider_timeout_seconds": config.request_timeout_seconds,
            "provider_max_retries": config.retry_budget,
            "provider_request_attempts": config.request_attempts - provider_attempts_before,
            "provider_retry_count": config.retry_count - provider_retries_before,
            "provider_prompt_tokens": config.prompt_tokens - prompt_tokens_before,
            "provider_completion_tokens": config.completion_tokens - completion_tokens_before,
            "provider_total_tokens": config.total_tokens - total_tokens_before,
            "provider_reasoning_tokens": config.reasoning_tokens - reasoning_tokens_before,
            "provider_last_error": config.last_error or str(exc),
            "temperature": temperature,
            "error": str(exc),
            "elapsed_ms": elapsed_ms,
        })
        _, interface_fields = _interface_contract(task, target)
        row.update(interface_fields)
        if schema == "v2":
            row.update(
                _v2_stage_fields(
                    parse_ok=False,
                    check_ok=False,
                    emit_ok=False,
                    lint_ok=None,
                    lint_tool=lint_tool if lint_sv else None,
                    sim_ok=None,
                    sim_tool=sim_tool,
                    sim_status="not_run_runner_failed",
                    diagnostics_count=0,
                    repair_rounds=0,
                    seed=seed,
                    token_budget=token_budget,
                    wall_time_ms=elapsed_ms,
                    model=config.model,
                    trace_available=None,
                )
            )
        row.update(_metadata_fields())

    return row


# ── main ───────────────────────────────────────────────────────────


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="RavelHDL cold-start benchmark runner")
    p.add_argument("--mode", choices=["todo", "check", "replay", "live"], default="todo")
    p.add_argument("--schema", choices=["v1", "v2"], default="v1",
                   help="Benchmark schema version (v2 adds parse/emit/lint/sim fields)")
    p.add_argument("--target", choices=["ravel", "systemverilog"], default=None)
    p.add_argument("--suite", default=None,
                   help="Named suite from benchmarks/suites.json, such as seed or benchmark_v1")
    p.add_argument("--ablation", default=None,
                   help="Named ablation from benchmarks/ablations.json, such as no_trace_feedback")
    p.add_argument("--list-ablations", action="store_true",
                   help="List available ablation names and exit")
    p.add_argument("--baseline", default=None,
                   help="Named baseline from benchmarks/baselines.json, such as direct_systemverilog")
    p.add_argument("--list-baselines", action="store_true",
                   help="List available baseline names and exit")
    p.add_argument("--tasks", type=Path, default=None,
                   help="Path to custom tasks CSV (default: benchmarks/seed_tasks.csv)")
    p.add_argument("--config", type=str, default=None,
                   help="Path to TOML provider config (default: RAVEL_LLM_* env vars)")
    p.add_argument("--base-url", default=None,
                   help="Override provider base URL for live mode")
    p.add_argument("--model", default=None,
                   help="Override provider model for live mode")
    p.add_argument("--client", choices=["auto", "openai", "urllib"], default=None,
                   help="Override provider client for live mode")
    p.add_argument("--proxy-url", default=None,
                   help="Override proxy URL for live mode; use 'direct' to ignore system proxy settings")
    p.add_argument("--provider-timeout-seconds", type=float, default=None,
                   help="Override per-request provider timeout for live mode")
    p.add_argument("--provider-max-retries", type=int, default=None,
                   help="Retry transient provider failures this many times in live mode")
    p.add_argument("--repair-rounds", type=int, default=0,
                   help="Max repair iterations in live ravel mode")
    p.add_argument("--seed", type=int, default=0,
                   help="Experiment seed recorded in schema v2 rows")
    p.add_argument("--token-budget", type=int, default=0,
                   help="Token budget recorded in schema v2 rows")
    p.add_argument("--temperature", type=float, default=0.0,
                   help="Sampling temperature for live mode model calls")
    p.add_argument("--lint", choices=["verilator", "iverilog"], default=None,
                   help="Optional SV lint tool (requires tool on PATH)")
    p.add_argument("--sim", choices=["icarus"], default=None,
                   help="Run Icarus simulation smoke evidence when a matching testbench exists")
    p.add_argument("--output", type=Path, default=None,
                   help="Write JSONL to file instead of stdout")
    p.add_argument("--replay-input", type=Path, default=None,
                   help="Prior JSONL results used by --mode replay")
    p.add_argument("--limit", type=int, default=0,
                   help="Limit to first N tasks (0 = all)")
    return p.parse_args()


def _load_tasks(csv_path: Path) -> list[dict[str, str]]:
    with open(csv_path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _suite_tasks_path(suite_name: str) -> Path:
    payload = json.loads(SUITE_REGISTRY.read_text(encoding="utf-8"))
    for suite in payload.get("suites", []):
        if suite.get("name") == suite_name:
            return ROOT / str(suite["tasks"])
    available = ", ".join(sorted(str(s.get("name")) for s in payload.get("suites", [])))
    raise SystemExit(f"unknown benchmark suite {suite_name!r}; available suites: {available}")


def main() -> None:
    args = _parse_args()
    if args.temperature < 0.0 or args.temperature > 2.0:
        print("Error: --temperature must be between 0.0 and 2.0", file=sys.stderr)
        sys.exit(1)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text("", encoding="utf-8")
    if args.list_ablations:
        for entry in _load_ablation_registry():
            print(entry["name"])
        return
    if args.list_baselines:
        for entry in _load_baseline_registry()["baselines"]:
            print(entry["name"])
        return
    ablation = _ablation_by_name(args.ablation)
    baseline = _baseline_by_name(args.baseline)
    if args.tasks is not None and args.suite is not None:
        print("Error: use either --tasks or --suite, not both", file=sys.stderr)
        sys.exit(1)
    tasks_path = args.tasks or (_suite_tasks_path(args.suite) if args.suite else DEFAULT_TASKS)
    if not tasks_path.exists():
        print(f"Error: tasks CSV not found: {tasks_path}", file=sys.stderr)
        sys.exit(1)
    tasks = _load_tasks(tasks_path)

    if args.target:
        tasks = [t for t in tasks if t.get("target", "ravel") == args.target]

    if args.limit > 0:
        tasks = tasks[: args.limit]

    rows: list[dict[str, object]] = []

    if args.mode == "todo":
        rows = [_todo_row(t, args.schema, ablation, baseline) for t in tasks]
        if args.schema == "v2":
            for row in rows:
                row.update(
                    _v2_stage_fields(
                        seed=args.seed,
                        token_budget=args.token_budget,
                    )
                )
    elif args.mode == "check":
        rows = [
            _check_row(
                t,
                args.schema,
                ablation=ablation,
                baseline=baseline,
                lint_tool=args.lint,
                sim_tool=args.sim,
                seed=args.seed,
                token_budget=args.token_budget,
            )
            for t in tasks
        ]
    elif args.mode == "replay":
        if args.replay_input is None:
            print("Error: --mode replay requires --replay-input", file=sys.stderr)
            sys.exit(1)
        if not args.replay_input.exists():
            print(f"Error: replay input not found: {args.replay_input}", file=sys.stderr)
            sys.exit(1)
        rows = _replay_rows(
            tasks,
            args.replay_input,
            args.schema,
            ablation=ablation,
            baseline=baseline,
            lint_tool=args.lint,
            sim_tool=args.sim,
            seed=args.seed,
            token_budget=args.token_budget,
        )
    elif args.mode == "live":
        config = apply_provider_overrides(_provider_from_env_or_config(args.config), args)
        if not _provider_configured(config):
            print("Error: no valid provider config (set --config or RAVEL_LLM_* env vars)", file=sys.stderr)
            sys.exit(1)
        for task in tasks:
            row = _live_generate_and_check(
                task, config,
                ablation=ablation,
                baseline=baseline,
                repair_rounds=args.repair_rounds,
                lint_sv=args.lint is not None,
                lint_tool=args.lint or "verilator",
                sim_tool=args.sim,
                schema=args.schema,
                seed=args.seed,
                token_budget=args.token_budget,
                temperature=args.temperature,
            )
            rows.append(row)
            line = json.dumps(row, sort_keys=True)
            if args.output:
                with open(args.output, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            else:
                print(line, flush=True)
        return

    # Compute metadata once for all rows
    meta = _metadata_fields()
    for row in rows:
        row.update(meta)

    for row in rows:
        line = json.dumps(row, sort_keys=True)
        if args.output:
            with open(args.output, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        else:
            print(line, flush=True)

if __name__ == "__main__":
    main()
