#!/usr/bin/env python3
"""Run Docker release gates and archive reproducibility evidence.

The script captures stdout/stderr for `make docker-release-check` and
`make docker-artifact` into build/evidence, then writes a machine-readable
summary. It intentionally stays outside the normal release-check dependency
chain because many developer hosts do not have a running Docker daemon.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "build" / "evidence"
DEFAULT_SUMMARY = DEFAULT_OUT_DIR / "docker_release_evidence_summary.json"
DEFAULT_MANIFEST = ROOT / "build" / "release_artifacts" / "MANIFEST.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def first_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[0] if lines else "unavailable"


def run_probe(argv: list[str], timeout_seconds: float = 10.0) -> str:
    try:
        result = subprocess.run(
            argv,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return "unavailable"
    return first_line(result.stdout or result.stderr)


def docker_base_reference() -> str:
    dockerfile = ROOT / "Dockerfile"
    if not dockerfile.is_file():
        return "unknown"
    for line in dockerfile.read_text(encoding="utf-8").splitlines():
        if line.startswith("FROM "):
            return line.split(maxsplit=1)[1]
    return "unknown"


def docker_base_image() -> str:
    return docker_base_reference().split("@", maxsplit=1)[0]


def docker_base_digest() -> str | None:
    reference = docker_base_reference()
    if "@" in reference:
        return reference.split("@", maxsplit=1)[1]
    return os.environ.get("RAVEL_DOCKER_DIGEST") or None


def command_log_paths(out_dir: Path, stem: str) -> tuple[Path, Path]:
    return out_dir / f"{stem}.stdout.log", out_dir / f"{stem}.stderr.log"


def materialized_path(path_text: str) -> Path:
    path = Path(path_text)
    return path if path.is_absolute() else ROOT / path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_manifest_file(src: Path, manifest_dir: Path) -> dict[str, Any]:
    dst = manifest_dir / "build" / "evidence" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {
        "source": relative(src),
        "path": relative(dst),
        "kind": "file",
        "sha256": sha256_file(dst),
        "bytes": dst.stat().st_size,
    }


def sync_docker_evidence_into_manifest(
    *,
    summary_path: Path,
    manifest_path: Path,
    commands: list[dict[str, Any]],
) -> bool:
    if not manifest_path.is_file():
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    if not isinstance(manifest, dict):
        return False

    sources: list[Path] = [summary_path]
    for command in commands:
        sources.append(materialized_path(str(command["stdout_log"])))
        sources.append(materialized_path(str(command["stderr_log"])))
    if not all(source.is_file() for source in sources):
        return False

    new_entries = [
        copy_manifest_file(source, manifest_path.parent) for source in sources
    ]
    replacement_paths = {str(entry["path"]) for entry in new_entries}
    existing_entries = manifest.get("entries")
    if not isinstance(existing_entries, list):
        existing_entries = []
    retained_entries = [
        entry
        for entry in existing_entries
        if isinstance(entry, dict) and str(entry.get("path")) not in replacement_paths
    ]
    manifest["entries"] = retained_entries + new_entries
    manifest["docker_release_evidence"] = relative(summary_path)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return True


def timeout_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run_logged_command(
    *,
    name: str,
    stem: str,
    argv: list[str],
    out_dir: Path,
    timeout_seconds: float | None,
) -> dict[str, Any]:
    stdout_log, stderr_log = command_log_paths(out_dir, stem)
    started = utc_now()
    begin = time.perf_counter()
    stdout = ""
    stderr = ""
    timed_out = False

    try:
        result = subprocess.run(
            argv,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        returncode: int | None = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except FileNotFoundError as exc:
        returncode = 127
        stderr = str(exc)
    except subprocess.TimeoutExpired as exc:
        returncode = None
        timed_out = True
        stdout = timeout_text(exc.stdout)
        stderr = timeout_text(exc.stderr)
        stderr += (
            f"\ncommand timed out after {timeout_seconds} seconds: "
            f"{' '.join(argv)}\n"
        )

    duration = round(time.perf_counter() - begin, 3)
    finished = utc_now()
    write_text(stdout_log, stdout)
    write_text(stderr_log, stderr)

    if timed_out:
        status = "timeout"
    elif returncode == 0:
        status = "pass"
    else:
        status = "fail"

    return {
        "name": name,
        "argv": argv,
        "status": status,
        "returncode": returncode,
        "started_at_utc": started,
        "finished_at_utc": finished,
        "duration_seconds": duration,
        "stdout_log": relative(stdout_log),
        "stderr_log": relative(stderr_log),
        "stdout_bytes": stdout_log.stat().st_size,
        "stderr_bytes": stderr_log.stat().st_size,
    }


def skipped_command(
    *,
    name: str,
    stem: str,
    argv: list[str],
    out_dir: Path,
    reason: str,
) -> dict[str, Any]:
    stdout_log, stderr_log = command_log_paths(out_dir, stem)
    write_text(stdout_log, "")
    write_text(stderr_log, reason + "\n")
    return {
        "name": name,
        "argv": argv,
        "status": "skipped_after_release_failure",
        "returncode": None,
        "started_at_utc": None,
        "finished_at_utc": None,
        "duration_seconds": 0.0,
        "stdout_log": relative(stdout_log),
        "stderr_log": relative(stderr_log),
        "stdout_bytes": stdout_log.stat().st_size,
        "stderr_bytes": stderr_log.stat().st_size,
        "skip_reason": reason,
    }


def build_summary(
    *,
    out_dir: Path,
    summary_path: Path,
    manifest_path: Path,
    make_bin: str,
    release_target: str,
    artifact_target: str,
    timeout_seconds: float | None,
    always_run_artifact: bool,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    release_argv = [make_bin, release_target]
    artifact_argv = [make_bin, artifact_target]

    commands: list[dict[str, Any]] = []
    release_result = run_logged_command(
        name="docker-release-check",
        stem="docker_release_check",
        argv=release_argv,
        out_dir=out_dir,
        timeout_seconds=timeout_seconds,
    )
    commands.append(release_result)

    if release_result["status"] == "pass" or always_run_artifact:
        commands.append(
            run_logged_command(
                name="docker-artifact",
                stem="docker_artifact",
                argv=artifact_argv,
                out_dir=out_dir,
                timeout_seconds=timeout_seconds,
            )
        )
    else:
        commands.append(
            skipped_command(
                name="docker-artifact",
                stem="docker_artifact",
                argv=artifact_argv,
                out_dir=out_dir,
                reason=(
                    "docker-artifact was not run because docker-release-check "
                    f"ended with status={release_result['status']}"
                ),
            )
        )

    status_by_name = {command["name"]: command["status"] for command in commands}
    log_paths = [
        materialized_path(str(command["stdout_log"])) for command in commands
    ] + [
        materialized_path(str(command["stderr_log"])) for command in commands
    ]
    logs_archived = all(path.is_file() for path in log_paths)
    manifest_present = manifest_path.is_file()
    release_passed = status_by_name.get("docker-release-check") == "pass"
    artifact_passed = status_by_name.get("docker-artifact") == "pass"
    base_all_ok = release_passed and artifact_passed and logs_archived and manifest_present

    summary = {
        "schema": "ravel.docker_release_evidence.v1",
        "created_at_utc": utc_now(),
        "claim_boundary": (
            "docker evidence records reproducibility gate outcomes; it is not "
            "a live LLM, human participant, formal proof, or QoR improvement claim"
        ),
        "git_commit": run_probe(["git", "rev-parse", "HEAD"]),
        "tool_versions": {
            "docker": run_probe(["docker", "--version"]),
            "make": run_probe([make_bin, "--version"]),
            "python": run_probe([sys.executable, "--version"]),
            "docker_base_reference": docker_base_reference(),
            "docker_base_image": docker_base_image(),
            "docker_digest": docker_base_digest(),
        },
        "commands": commands,
        "manifest": relative(manifest_path),
        "acceptance": {
            "docker_release_check_passed": release_passed,
            "docker_artifact_passed": artifact_passed,
            "logs_archived": logs_archived,
            "manifest_present": manifest_present,
            "manifest_contains_docker_release_evidence": False,
        },
        "all_ok": False,
    }
    write_text(summary_path, json.dumps(summary, indent=2) + "\n")
    manifest_synced = sync_docker_evidence_into_manifest(
        summary_path=summary_path,
        manifest_path=manifest_path,
        commands=commands,
    )
    summary["acceptance"]["manifest_contains_docker_release_evidence"] = manifest_synced
    summary["all_ok"] = base_all_ok and manifest_synced
    write_text(summary_path, json.dumps(summary, indent=2) + "\n")
    if manifest_synced:
        sync_docker_evidence_into_manifest(
            summary_path=summary_path,
            manifest_path=manifest_path,
            commands=commands,
        )
    return summary


def sync_existing_summary(summary_path: Path, manifest_path: Path) -> dict[str, Any]:
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not isinstance(summary, dict):
        raise ValueError("existing summary must be a JSON object")
    commands = summary.get("commands")
    if not isinstance(commands, list) or not all(isinstance(item, dict) for item in commands):
        raise ValueError("existing summary must contain a commands list")
    acceptance = summary.setdefault("acceptance", {})
    if not isinstance(acceptance, dict):
        raise ValueError("existing summary acceptance must be a JSON object")
    release_ok = acceptance.get("docker_release_check_passed") is True
    artifact_ok = acceptance.get("docker_artifact_passed") is True
    logs_ok = acceptance.get("logs_archived") is True
    manifest_ok = manifest_path.is_file()
    acceptance["manifest_present"] = manifest_ok
    manifest_synced = sync_docker_evidence_into_manifest(
        summary_path=summary_path,
        manifest_path=manifest_path,
        commands=commands,
    )
    acceptance["manifest_contains_docker_release_evidence"] = manifest_synced
    summary["all_ok"] = release_ok and artifact_ok and logs_ok and manifest_ok and manifest_synced
    write_text(summary_path, json.dumps(summary, indent=2) + "\n")
    if manifest_synced:
        sync_docker_evidence_into_manifest(
            summary_path=summary_path,
            manifest_path=manifest_path,
            commands=commands,
        )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Docker release gates and archive stdout/stderr evidence"
    )
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--manifest-path", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--make-bin", default="make")
    parser.add_argument("--release-target", default="docker-release-check")
    parser.add_argument("--artifact-target", default="docker-artifact")
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=0.0,
        help="Per-command timeout. Use 0 for no timeout.",
    )
    parser.add_argument(
        "--always-run-artifact",
        action="store_true",
        help="Run docker-artifact even if docker-release-check fails.",
    )
    parser.add_argument(
        "--sync-existing",
        action="store_true",
        help="Do not run Docker commands; copy existing summary/logs into the manifest.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.sync_existing:
        summary = sync_existing_summary(args.summary, args.manifest_path)
        status = "ok" if summary["all_ok"] else "failed"
        print(f"docker release evidence sync {status}: {relative(args.summary)}")
        return 0 if summary["all_ok"] else 1

    timeout_seconds = args.timeout_seconds if args.timeout_seconds > 0 else None
    summary = build_summary(
        out_dir=args.out_dir,
        summary_path=args.summary,
        manifest_path=args.manifest_path,
        make_bin=args.make_bin,
        release_target=args.release_target,
        artifact_target=args.artifact_target,
        timeout_seconds=timeout_seconds,
        always_run_artifact=args.always_run_artifact,
    )
    status = "ok" if summary["all_ok"] else "failed"
    print(f"docker release evidence {status}: {relative(args.summary)}")
    return 0 if summary["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
