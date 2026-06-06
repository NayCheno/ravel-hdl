#!/usr/bin/env python3
"""Generate paper-facing figure sources.

The current artifact emits Mermaid source rather than raster images so the
paper build can render it with the toolchain chosen by the authors/reviewers.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT_DIR = ROOT / "build" / "paper" / "figures"

PIPELINE_MERMAID = """flowchart LR
  spec["Natural-language hardware task"] --> ravel["RavelHDL intent layer"]
  ravel --> check["Parser + checker + typed artifacts"]
  check --> emit["Deterministic SystemVerilog emission"]
  emit --> evidence["Lint, sim, monitor, and bounded formal-smoke evidence"]
  evidence --> paper["Paper tables and artifact bundle"]
  check --> repair["Trace-localized repair feedback"]
  repair --> ravel
"""


def relative(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def build_figures(out_dir: Path) -> dict[str, object]:
    out_dir.mkdir(parents=True, exist_ok=True)
    figure_path = out_dir / "pipeline_overview.mmd"
    figure_path.write_text(PIPELINE_MERMAID, encoding="utf-8")
    payload = {
        "schema": "ravel.paper_figures.v1",
        "figures": [
            {
                "name": "pipeline_overview",
                "path": relative(figure_path),
                "format": "mermaid",
                "caption": "RavelHDL intent-to-evidence artifact pipeline.",
            }
        ],
    }
    summary_path = out_dir / "paper_figures_summary.json"
    payload["summary"] = relative(summary_path)
    summary_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate paper figure sources")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_figures(args.out_dir)
    print(
        "Paper figures: "
        f"{len(payload['figures'])} figures, "
        f"summary {payload['summary']}"
    )


if __name__ == "__main__":
    main()
