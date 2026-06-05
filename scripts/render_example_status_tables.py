#!/usr/bin/env python3
"""Render Markdown status tables from examples/status.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATUS_JSON = ROOT / "examples" / "status.json"

CURRENT_STATUSES = {"phase0_mvp_gate", "limited_current_gate"}
KNOWN_FILTERS = {"all", "current", "advanced"}


def load_entries(status_json: Path = DEFAULT_STATUS_JSON) -> list[dict[str, object]]:
    payload = json.loads(status_json.read_text(encoding="utf-8"))
    entries = payload.get("examples")
    if not isinstance(entries, list):
        raise ValueError(f"{status_json} must contain an examples list")
    return entries


def filtered_entries(
    entries: Iterable[dict[str, object]],
    status_filter: str,
) -> list[dict[str, object]]:
    if status_filter not in KNOWN_FILTERS:
        raise ValueError(f"unknown status filter: {status_filter}")

    selected: list[dict[str, object]] = []
    for entry in entries:
        status = entry.get("status")
        if status_filter == "current" and status not in CURRENT_STATUSES:
            continue
        if status_filter == "advanced" and status != "advanced_design_target":
            continue
        selected.append(entry)
    return selected


def render_table(entries: Iterable[dict[str, object]]) -> str:
    lines = [
        "| Example | Status | Validation | Notes |",
        "|---|---|---|---|",
    ]
    for entry in entries:
        path = _string_field(entry, "path")
        status = _string_field(entry, "status")
        notes = _string_field(entry, "notes")
        commands = entry.get("validation_commands")
        if not isinstance(commands, list):
            raise ValueError(f"{path} validation_commands must be a list")
        rendered_commands = ", ".join(str(command) for command in commands) or "-"
        lines.append(
            f"| `{path}` | `{status}` | {rendered_commands} | {notes} |"
        )
    return "\n".join(lines) + "\n"


def _string_field(entry: dict[str, object], field: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value:
        raise ValueError(f"status entry must contain non-empty {field}")
    return value


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render Markdown gate status tables from examples/status.json"
    )
    parser.add_argument(
        "--status-json",
        type=Path,
        default=DEFAULT_STATUS_JSON,
        help="Path to examples/status.json",
    )
    parser.add_argument(
        "--filter",
        choices=sorted(KNOWN_FILTERS),
        default="all",
        help="Which status subset to render",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    entries = filtered_entries(load_entries(args.status_json), args.filter)
    print(render_table(entries), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
