#!/usr/bin/env python3
"""Generate a controlled benchmark experiment matrix.

This is a planning artifact for roadmap-controlled live runs. It records the
quantitative baselines, selected ablations, and seed/temperature sweeps without
claiming that the runs have already been executed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASELINES = ROOT / "benchmarks" / "baselines.json"
DEFAULT_ABLATIONS = ROOT / "benchmarks" / "ablations.json"

def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()

DEFAULT_OUT = ROOT / "build" / "evidence" / "benchmark_experiment_plan.json"
DEFAULT_SEEDS = [0, 1, 2]
DEFAULT_TEMPS = [0.0, 0.2, 0.8]


def load_json(path: Path, expected_schema: str) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") != expected_schema:
        raise ValueError(f"unexpected schema in {path}: {payload.get('schema')!r}")
    return payload


def quantitative_baselines(payload: dict[str, Any]) -> list[dict[str, Any]]:
    baselines = payload.get("baselines", [])
    if not isinstance(baselines, list):
        raise ValueError("baselines must be a list")
    return [entry for entry in baselines if isinstance(entry, dict) and entry.get("quantitative")]


def live_ablations(payload: dict[str, Any]) -> list[dict[str, Any]]:
    ablations = payload.get("ablations", [])
    if not isinstance(ablations, list):
        raise ValueError("ablations must be a list")
    return [
        entry
        for entry in ablations
        if isinstance(entry, dict) and "live" in entry.get("applies_to", [])
    ]


def summarize(
    baseline_payload: dict[str, Any],
    ablation_payload: dict[str, Any],
    seeds: list[int],
    temperatures: list[float],
) -> dict[str, Any]:
    baselines = quantitative_baselines(baseline_payload)
    ablations = live_ablations(ablation_payload)
    plan_rows: list[dict[str, Any]] = []

    for baseline in baselines:
        for seed in seeds:
            for temperature in temperatures:
                plan_rows.append(
                    {
                        "kind": "baseline",
                        "name": baseline["name"],
                        "target": baseline["target"],
                        "runner_flag": baseline["runner_flag"],
                        "seed": seed,
                        "temperature": temperature,
                    }
                )
        for ablation in ablations:
            for seed in seeds:
                for temperature in temperatures:
                    plan_rows.append(
                        {
                            "kind": "ablation",
                            "baseline": baseline["name"],
                            "name": ablation["name"],
                            "target": baseline["target"],
                            "runner_flag": f"{baseline['runner_flag']} {ablation['runner_flag']}",
                            "seed": seed,
                            "temperature": temperature,
                        }
                    )

    return {
        "schema": "ravel.benchmark_experiment_plan.v1",
        "status": "plan_only_not_executed",
        "shared_controls": baseline_payload.get("shared_controls", {}),
        "seeds": seeds,
        "temperatures": temperatures,
        "quantitative_baselines": [baseline["name"] for baseline in baselines],
        "live_ablations": [ablation["name"] for ablation in ablations],
        "baseline_count": len(baselines),
        "ablation_count": len(ablations),
        "matrix_row_count": len(plan_rows),
        "rows": plan_rows,
    }


def parse_csv_ints(text: str) -> list[int]:
    return [int(part.strip()) for part in text.split(",") if part.strip()]


def parse_csv_floats(text: str) -> list[float]:
    return [float(part.strip()) for part in text.split(",") if part.strip()]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate benchmark experiment plan matrix")
    parser.add_argument("--baselines", type=Path, default=DEFAULT_BASELINES)
    parser.add_argument("--ablations", type=Path, default=DEFAULT_ABLATIONS)
    parser.add_argument("--seeds", default=",".join(str(seed) for seed in DEFAULT_SEEDS))
    parser.add_argument(
        "--temperatures", default=",".join(str(temp) for temp in DEFAULT_TEMPS)
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    seeds = parse_csv_ints(args.seeds)
    temperatures = parse_csv_floats(args.temperatures)
    if not seeds:
        print("benchmark experiment plan failed: seeds must be non-empty", file=sys.stderr)
        return 1
    if not temperatures:
        print("benchmark experiment plan failed: temperatures must be non-empty", file=sys.stderr)
        return 1
    plan = summarize(
        load_json(args.baselines, "ravel.benchmark.baselines.v1"),
        load_json(args.ablations, "ravel.benchmark.ablations.v1"),
        seeds,
        temperatures,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    print(
        f"benchmark experiment plan: {plan['matrix_row_count']} rows, output {relative(args.out)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
