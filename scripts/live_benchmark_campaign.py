#!/usr/bin/env python3
"""Run a controlled live benchmark campaign and archive arm summaries.

The script is intentionally thin: it orchestrates the existing live runner,
summary script, and arm-comparison script under one set of shared controls.
It does not make statistical claims; generated comparisons are descriptive
pilot evidence unless the caller runs a larger controlled campaign.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from paired_live_summary import write_summary_for_manifest
except ModuleNotFoundError:  # pragma: no cover - used when imported as scripts.*
    from scripts.paired_live_summary import write_summary_for_manifest


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "build" / "benchmarks"
SCHEMA = "ravel.live_benchmark_campaign.v1"
DEFAULT_ARMS = ("ravel_canonical", "ravel_no_grammar", "direct_systemverilog")
SUITE_REGISTRY = ROOT / "benchmarks" / "suites.json"


@dataclass(frozen=True)
class ArmDefinition:
    name: str
    label: str
    target: str
    baseline: str
    ablation: str | None = None
    claim_boundary: str = (
        "descriptive_live_pilot_arm_not_standalone_paper_evidence"
    )


ARM_DEFINITIONS: dict[str, ArmDefinition] = {
    "ravel_canonical": ArmDefinition(
        name="ravel_canonical",
        label="Ravel canonical prompt",
        target="ravel",
        baseline="ravel_canonical_profile",
    ),
    "ravel_no_grammar": ArmDefinition(
        name="ravel_no_grammar",
        label="Ravel canonical prompt without grammar constraints",
        target="ravel",
        baseline="ravel_canonical_profile",
        ablation="no_grammar_constraints",
    ),
    "direct_systemverilog": ArmDefinition(
        name="direct_systemverilog",
        label="Direct SystemVerilog prompt",
        target="systemverilog",
        baseline="direct_systemverilog",
    ),
}


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def safe_label(value: str) -> str:
    label = re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())
    label = label.strip("._-")
    return label or "campaign"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        text = line.strip()
        if not text:
            continue
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{relative(path)}:{line_no}: invalid JSONL row: {exc}") from exc
        if not isinstance(payload, dict):
            raise SystemExit(f"{relative(path)}:{line_no}: expected JSON object row")
        rows.append(payload)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


def selected_arms(raw: str) -> list[ArmDefinition]:
    names = [part.strip() for part in raw.split(",") if part.strip()]
    if not names:
        raise SystemExit("--arms must select at least one arm")
    unknown = [name for name in names if name not in ARM_DEFINITIONS]
    if unknown:
        available = ", ".join(sorted(ARM_DEFINITIONS))
        raise SystemExit(
            f"unknown live benchmark arm(s): {', '.join(unknown)}; available: {available}"
        )
    return [ARM_DEFINITIONS[name] for name in names]


def suite_tasks_path(suite_name: str) -> Path:
    payload = load_json(SUITE_REGISTRY)
    for suite in payload.get("suites", []):
        if suite.get("name") == suite_name:
            return ROOT / str(suite["tasks"])
    available = ", ".join(sorted(str(s.get("name")) for s in payload.get("suites", [])))
    raise SystemExit(f"unknown benchmark suite {suite_name!r}; available suites: {available}")


def read_tasks_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        return fieldnames, list(reader)


def source_tasks_path(args: argparse.Namespace) -> Path:
    if args.tasks:
        return args.tasks if args.tasks.is_absolute() else ROOT / args.tasks
    if args.suite:
        return suite_tasks_path(args.suite)
    raise SystemExit("internal error: campaign has neither --tasks nor --suite")


def write_tasks_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_paired_task_views(
    args: argparse.Namespace,
    arms: list[ArmDefinition],
    out_dir: Path,
    label: str,
) -> dict[str, Any]:
    source_path = source_tasks_path(args)
    fieldnames, rows = read_tasks_csv(source_path)
    if "target" not in fieldnames:
        raise SystemExit(f"paired_ravel task view requires a target column: {source_path}")
    for column in ("source_path", "reference_source_path", "oracle", "check_command"):
        if column not in fieldnames:
            fieldnames.append(column)
    source_rows = [row for row in rows if row.get("target", "ravel") == "ravel"]
    if args.limit > 0:
        source_rows = source_rows[: args.limit]
    if not source_rows:
        raise SystemExit("paired_ravel task view selected zero Ravel-target tasks")

    task_paths: dict[str, str] = {}
    for arm in arms:
        arm_rows: list[dict[str, str]] = []
        for row in source_rows:
            updated = dict(row)
            updated["target"] = arm.target
            updated["reference_source_path"] = row.get("source_path", "")
            if arm.target == "systemverilog":
                updated["source_path"] = ""
                updated["oracle"] = "paired_direct_sv_from_ravel_spec"
                updated["check_command"] = "external SV lint/sim after generation"
            arm_rows.append(updated)
        task_path = out_dir / f"live_{label}_{arm.name}_tasks.csv"
        write_tasks_csv(task_path, fieldnames, arm_rows)
        task_paths[arm.name] = relative(task_path)

    return {
        "mode": "paired_ravel",
        "source_tasks": relative(source_path),
        "source_target": "ravel",
        "task_count": len(source_rows),
        "limit_applied_once": args.limit,
        "task_paths": task_paths,
        "claim_boundary": (
            "paired task view rewrites the same Ravel task specifications for each "
            "arm target; it is descriptive pilot evidence until scaled to the full "
            "benchmark protocol."
        ),
    }


def task_view_for_campaign(
    args: argparse.Namespace,
    arms: list[ArmDefinition],
    out_dir: Path,
    label: str,
) -> dict[str, Any]:
    if args.task_view == "native":
        return {
            "mode": "native",
            "source_tasks": relative(source_tasks_path(args)),
            "task_count": None,
            "task_paths": {},
            "claim_boundary": (
                "native task view uses each arm target's rows from the selected suite or CSV"
            ),
        }
    if args.task_view == "paired_ravel":
        return build_paired_task_views(args, arms, out_dir, label)
    raise SystemExit(f"unsupported task view: {args.task_view}")


def run_command(argv: list[str]) -> dict[str, object]:
    started = time.monotonic()
    proc = subprocess.run(
        argv,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    elapsed_ms = int((time.monotonic() - started) * 1000)
    return {
        "argv": argv,
        "returncode": proc.returncode,
        "elapsed_ms": elapsed_ms,
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-4000:],
    }


def git_commit() -> str | None:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def manifest_proxy_value(proxy_url: str | None) -> str | None:
    if proxy_url is None:
        return None
    value = proxy_url.strip()
    lowered = value.lower()
    if lowered in {"", "system", "direct", "none", "off"}:
        return lowered or None
    return "<explicit>"


def build_run_command(
    args: argparse.Namespace,
    arm: ArmDefinition,
    jsonl_path: Path,
    task_path: Path | None = None,
    seed: int | None = None,
) -> list[str]:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "run_benchmarks.py"),
        "--mode",
        "live",
        "--schema",
        "v2",
        "--target",
        arm.target,
        "--baseline",
        arm.baseline,
        "--repair-rounds",
        str(args.repair_rounds),
        "--seed",
        str(args.seed if seed is None else seed),
        "--token-budget",
        str(args.token_budget),
        "--temperature",
        str(args.temperature),
        "--output",
        str(jsonl_path),
    ]
    if arm.ablation:
        command.extend(["--ablation", arm.ablation])
    if task_path is not None:
        command.extend(["--tasks", str(task_path)])
    elif args.suite:
        command.extend(["--suite", args.suite])
    if task_path is None and args.tasks:
        command.extend(["--tasks", str(args.tasks)])
    if task_path is None and args.limit > 0:
        command.extend(["--limit", str(args.limit)])
    if args.config:
        command.extend(["--config", str(args.config)])
    if args.base_url:
        command.extend(["--base-url", args.base_url])
    if args.model:
        command.extend(["--model", args.model])
    if args.client:
        command.extend(["--client", args.client])
    if args.proxy_url:
        command.extend(["--proxy-url", args.proxy_url])
    if args.provider_timeout_seconds is not None:
        command.extend(
            ["--provider-timeout-seconds", str(args.provider_timeout_seconds)]
        )
    if args.provider_max_retries is not None:
        command.extend(["--provider-max-retries", str(args.provider_max_retries)])
    if args.lint:
        command.extend(["--lint", args.lint])
    if args.sim:
        command.extend(["--sim", args.sim])
    return command


def replicate_seed(args: argparse.Namespace, replicate_index: int) -> int:
    return args.seed + replicate_index


def manifest_path_exists(path_value: str) -> bool:
    path = Path(path_value)
    return path.exists() if path.is_absolute() else (ROOT / path).exists()


def annotate_replicate_rows(
    rows: list[dict[str, Any]],
    *,
    replicate_index: int,
    replicate_count: int,
    seed: int,
    replicate_jsonl_path: Path,
) -> list[dict[str, Any]]:
    annotated: list[dict[str, Any]] = []
    for row in rows:
        updated = dict(row)
        updated["campaign_replicate_index"] = replicate_index + 1
        updated["campaign_replicate_count"] = replicate_count
        updated["campaign_seed"] = seed
        updated["campaign_replicate_jsonl_path"] = relative(replicate_jsonl_path)
        annotated.append(updated)
    return annotated


def build_analyze_command(jsonl_path: Path) -> list[str]:
    return [
        sys.executable,
        str(ROOT / "scripts" / "analyze_results.py"),
        str(jsonl_path),
    ]


def build_compare_command(
    arms: list[dict[str, object]],
    comparison_path: Path,
) -> list[str]:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "compare_benchmark_arms.py"),
    ]
    for arm in arms:
        command.extend(["--arm", f"{arm['name']}={arm['jsonl_path']}"])
    command.extend(["--out", str(comparison_path)])
    return command


def analyze_jsonl(jsonl_path: Path, summary_path: Path) -> dict[str, object]:
    command = build_analyze_command(jsonl_path)
    started = time.monotonic()
    proc = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    result: dict[str, object] = {
        "argv": command,
        "returncode": proc.returncode,
        "elapsed_ms": int((time.monotonic() - started) * 1000),
        "stdout_tail": proc.stdout[-4000:],
        "stderr_tail": proc.stderr[-4000:],
    }
    if proc.returncode == 0:
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            payload = {}
            result["returncode"] = 1
            result["stderr_tail"] = (
                str(result.get("stderr_tail", ""))
                + "\nanalysis stdout was not valid JSON"
            )
        else:
            write_json(summary_path, payload)
    return result


def run_arm(
    args: argparse.Namespace,
    arm: ArmDefinition,
    out_dir: Path,
    label: str,
    task_path: Path | None = None,
) -> dict[str, object]:
    stem = f"live_{label}_{arm.name}"
    jsonl_path = out_dir / f"{stem}.jsonl"
    summary_path = out_dir / f"{stem}_summary.json"
    run_commands: list[dict[str, object]] = []
    replicate_jsonl_paths: list[str] = []
    merged_rows: list[dict[str, Any]] = []

    for replicate_index in range(args.replicates):
        seed = replicate_seed(args, replicate_index)
        if args.replicates == 1:
            replicate_jsonl_path = jsonl_path
        else:
            replicate_jsonl_path = out_dir / f"{stem}_rep{replicate_index + 1:02d}.jsonl"
        replicate_jsonl_paths.append(relative(replicate_jsonl_path))
        run = run_command(
            build_run_command(args, arm, replicate_jsonl_path, task_path, seed=seed)
        )
        run["replicate_index"] = replicate_index + 1
        run["seed"] = seed
        run["jsonl_path"] = relative(replicate_jsonl_path)
        run_commands.append(run)
        if replicate_jsonl_path.exists():
            rows = load_jsonl(replicate_jsonl_path)
            merged_rows.extend(
                annotate_replicate_rows(
                    rows,
                    replicate_index=replicate_index,
                    replicate_count=args.replicates,
                    seed=seed,
                    replicate_jsonl_path=replicate_jsonl_path,
                )
            )

    if args.replicates > 1 and merged_rows:
        write_jsonl(jsonl_path, merged_rows)

    analysis: dict[str, object] | None = None
    summary: dict[str, Any] = {}
    if jsonl_path.exists():
        analysis = analyze_jsonl(jsonl_path, summary_path)
        if summary_path.exists():
            summary = load_json(summary_path)
    live_model = summary.get("live_model", {}) if isinstance(summary, dict) else {}
    runner_failed_count = (
        int(live_model.get("runner_failed_count", 0))
        if isinstance(live_model, dict)
        else 0
    )
    row_count = int(summary.get("total_tasks", 0)) if isinstance(summary, dict) else 0
    analysis_ok = analysis is not None and analysis.get("returncode") == 0
    artifact_ok = jsonl_path.exists() and summary_path.exists()
    runner_ok = runner_failed_count == 0
    command_ok = all(command["returncode"] == 0 for command in run_commands)
    replicate_artifacts_ok = all(manifest_path_exists(path) for path in replicate_jsonl_paths)
    return {
        "name": arm.name,
        "label": arm.label,
        "target": arm.target,
        "baseline": arm.baseline,
        "ablation": arm.ablation,
        "jsonl_path": relative(jsonl_path),
        "replicate_jsonl_paths": replicate_jsonl_paths,
        "summary_path": relative(summary_path),
        "task_view_path": relative(task_path) if task_path else None,
        "row_count": row_count,
        "status_counts": summary.get("status_counts", {}) if isinstance(summary, dict) else {},
        "check_pass_rate_pct": summary.get("check_pass_rate_pct")
        if isinstance(summary, dict)
        else None,
        "live_model": live_model,
        "replicates": args.replicates,
        "seed_schedule": [replicate_seed(args, index) for index in range(args.replicates)],
        "acceptance": {
            "command_succeeded": command_ok,
            "analysis_succeeded": analysis_ok,
            "jsonl_present": jsonl_path.exists(),
            "replicate_jsonl_present": replicate_artifacts_ok,
            "summary_present": summary_path.exists(),
            "runner_failed_count": runner_failed_count,
            "runner_failed_count_zero": runner_ok,
            "all_ok": (
                command_ok
                and analysis_ok
                and artifact_ok
                and runner_ok
                and replicate_artifacts_ok
            ),
        },
        "run_command": run_commands[0] if run_commands else None,
        "run_commands": run_commands,
        "analysis_command": analysis,
        "claim_boundary": arm.claim_boundary,
    }


def campaign_label(args: argparse.Namespace) -> str:
    if args.label:
        return safe_label(args.label)
    model = safe_label(args.model or "configured_model")
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    size = f"{args.limit}rows" if args.limit > 0 else "allrows"
    if args.replicates > 1:
        size = f"{size}_x{args.replicates}rep"
    return safe_label(f"campaign_{model}_{size}_{today}")


def campaign(args: argparse.Namespace) -> dict[str, Any]:
    out_dir = args.out_dir if args.out_dir.is_absolute() else ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    arms = selected_arms(args.arms)
    label = campaign_label(args)
    started = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    task_view = task_view_for_campaign(args, arms, out_dir, label)

    arm_results = []
    for arm in arms:
        task_path_value = task_view.get("task_paths", {}).get(arm.name)
        task_path = ROOT / str(task_path_value) if task_path_value else None
        arm_results.append(run_arm(args, arm, out_dir, label, task_path))

    comparison_path = out_dir / f"live_{label}_comparison.json"
    comparison_command: dict[str, object] | None = None
    if len(arm_results) >= 2:
        comparison_command = run_command(build_compare_command(arm_results, comparison_path))
    comparison_present = comparison_path.exists()

    acceptance = {
        "arm_count": len(arm_results),
        "completed_arm_count": sum(
            1 for arm in arm_results if arm["acceptance"]["summary_present"]
        ),
        "all_arm_jsonl_present": all(
            bool(arm["acceptance"]["jsonl_present"]) for arm in arm_results
        ),
        "all_arm_summaries_present": all(
            bool(arm["acceptance"]["summary_present"]) for arm in arm_results
        ),
        "all_commands_succeeded": all(
            bool(arm["acceptance"]["command_succeeded"]) for arm in arm_results
        )
        and (comparison_command is None or comparison_command["returncode"] == 0),
        "runner_failed_count": sum(
            int(arm["acceptance"]["runner_failed_count"]) for arm in arm_results
        ),
        "comparison_present": comparison_present if len(arm_results) >= 2 else None,
    }
    acceptance["all_ok"] = (
        acceptance["all_arm_jsonl_present"]
        and acceptance["all_arm_summaries_present"]
        and acceptance["all_commands_succeeded"]
        and acceptance["runner_failed_count"] == 0
        and (len(arm_results) < 2 or comparison_present)
    )

    manifest_path = out_dir / f"live_{label}_manifest.json"
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "executed",
        "generated_at_utc": started,
        "git_commit": git_commit(),
        "label": label,
        "shared_controls": {
            "suite": args.suite,
            "tasks": relative(args.tasks) if args.tasks else None,
            "task_view": task_view["mode"],
            "task_count": task_view.get("task_count"),
            "limit": args.limit,
            "schema": "v2",
            "model": args.model or "config",
            "client": args.client or "config",
            "proxy_url": manifest_proxy_value(args.proxy_url),
            "provider_timeout_seconds": args.provider_timeout_seconds,
            "provider_max_retries": args.provider_max_retries,
            "repair_rounds": args.repair_rounds,
            "seed": args.seed,
            "replicates": args.replicates,
            "seed_schedule": [
                replicate_seed(args, index) for index in range(args.replicates)
            ],
            "token_budget": args.token_budget,
            "temperature": args.temperature,
            "lint": args.lint,
            "sim": args.sim,
        },
        "task_view": task_view,
        "arms": arm_results,
        "comparison_path": relative(comparison_path) if comparison_present else None,
        "comparison_command": comparison_command,
        "manifest_path": relative(manifest_path),
        "acceptance": acceptance,
        "claim_boundary": (
            "descriptive_live_campaign_pilot_not_completed_multi_model_benchmark"
        ),
    }
    write_json(manifest_path, payload)
    if task_view["mode"] == "paired_ravel":
        paired_summary = write_summary_for_manifest(manifest_path)
        payload["paired_summary_path"] = paired_summary["summary_path"]
        payload["paired_summary_acceptance"] = paired_summary["acceptance"]
        write_json(manifest_path, payload)
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run controlled live benchmark arms and write JSONL/summary artifacts."
    )
    parser.add_argument(
        "--arms",
        default=",".join(DEFAULT_ARMS),
        help=(
            "Comma-separated arm names. Available: "
            + ", ".join(sorted(ARM_DEFINITIONS))
        ),
    )
    parser.add_argument("--suite", default="benchmark_v1")
    parser.add_argument("--tasks", type=Path, default=None)
    parser.add_argument(
        "--task-view",
        choices=["native", "paired_ravel"],
        default="native",
        help=(
            "native uses each target's own suite rows; paired_ravel rewrites the "
            "same Ravel-target task subset for every selected arm target"
        ),
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--label", default="")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--client", choices=["auto", "openai", "urllib"], default=None)
    parser.add_argument("--proxy-url", default=None)
    parser.add_argument("--provider-timeout-seconds", type=float, default=None)
    parser.add_argument("--provider-max-retries", type=int, default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--repair-rounds", type=int, default=0)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument(
        "--replicates",
        type=int,
        default=1,
        help=(
            "Number of repeated live runs per arm. Replicate seeds are "
            "--seed, --seed+1, ... and rows are merged into the arm JSONL."
        ),
    )
    parser.add_argument("--token-budget", type=int, default=0)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--lint", choices=["verilator", "iverilog"], default=None)
    parser.add_argument("--sim", choices=["icarus"], default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.tasks is not None and args.suite:
        # Mirror run_benchmarks.py while keeping the default suite convenient.
        args.suite = None
    if args.temperature < 0.0 or args.temperature > 2.0:
        print("Error: --temperature must be between 0.0 and 2.0", file=sys.stderr)
        return 1
    if args.replicates < 1:
        print("Error: --replicates must be >= 1", file=sys.stderr)
        return 1
    payload = campaign(args)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0 if payload["acceptance"]["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
