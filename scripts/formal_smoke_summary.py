#!/usr/bin/env python3
"""Aggregate bounded formal-smoke evidence summaries.

This combines the current Python bounded state-space checks into one summary
that paper/artifact scripts can consume. It is not a Yosys/SymbiYosys proof
flow.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


SCHEMA = "ravel.formal_smoke.summary.v1"
ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIFO = ROOT / "build" / "evidence" / "fifo_bounded_formal.json"
DEFAULT_ARBITER = ROOT / "build" / "evidence" / "arbiter_bounded_formal.json"
DEFAULT_PROTOCOL_FSM = ROOT / "build" / "evidence" / "protocol_fsm_bounded_formal.json"
DEFAULT_SUMMARY = ROOT / "build" / "evidence" / "formal_summary.json"


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def load_gate(name: str, path: Path, expected_schema: str) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    schema = payload.get("schema")
    if schema != expected_schema:
        raise ValueError(f"{path}: expected schema {expected_schema}, got {schema!r}")
    models = payload.get("models", [])
    if not isinstance(models, list):
        raise ValueError(f"{path}: models must be a list")
    property_count = 0
    for model in models:
        properties = model.get("properties", [])
        if isinstance(properties, list):
            property_count += len(properties)
    return {
        "name": name,
        "summary": relative(path),
        "schema": schema,
        "all_ok": bool(payload.get("all_ok")),
        "bound": payload.get("bound"),
        "model_count": len(models),
        "property_count": property_count,
        "scope": payload.get("scope", ""),
    }


def build_summary(fifo: Path, arbiter: Path, protocol_fsm: Path) -> dict[str, Any]:
    gates = [
        load_gate("fifo_bounded_formal", fifo, "ravel.fifo_bounded_formal.v1"),
        load_gate("arbiter_bounded_formal", arbiter, "ravel.arbiter_bounded_formal.v1"),
        load_gate(
            "protocol_fsm_bounded_formal",
            protocol_fsm,
            "ravel.protocol_fsm_bounded_formal.v1",
        ),
    ]
    return {
        "schema": SCHEMA,
        "flow": "python_bounded_state_space",
        "all_ok": all(gate["all_ok"] for gate in gates),
        "gate_count": len(gates),
        "property_count": sum(int(gate["property_count"]) for gate in gates),
        "gates": gates,
        "scope": (
            "aggregates bounded Python formal-smoke summaries; not a "
            "Yosys/SymbiYosys proof flow"
        ),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aggregate formal-smoke summaries")
    parser.add_argument("--fifo", type=Path, default=DEFAULT_FIFO)
    parser.add_argument("--arbiter", type=Path, default=DEFAULT_ARBITER)
    parser.add_argument("--protocol-fsm", type=Path, default=DEFAULT_PROTOCOL_FSM)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_summary(args.fifo, args.arbiter, args.protocol_fsm)
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(
        "Formal smoke summary: "
        f"{payload['gate_count']} gates, "
        f"{payload['property_count']} properties, "
        f"all_ok={payload['all_ok']}, "
        f"summary {relative(args.summary)}"
    )
    if not payload["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
