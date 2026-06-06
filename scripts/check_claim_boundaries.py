#!/usr/bin/env python3
"""Check that public claims stay aligned with artifact evidence boundaries."""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_TOKENS = {
    "README.md": [
        "does not claim that a new language automatically improves LLM generation",
        "does not promise better QoR without explicit constraints",
        "skipped_no_yosys",
    ],
    "PROJECT_MANIFEST.json": [
        "non_claims",
        "does not guarantee better QoR",
        "QoR improvement claims remain unsupported without synthesis data",
    ],
    "paper/draft_en.md": [
        "Artifact Boundary and Non-Claims",
        "formal-smoke evidence is not a Yosys/SymbiYosys proof",
        "QoR claims require synthesis data",
        "fixed-depth FIFO and single-stage pipeline gates are not full FIFO",
        "benchmarks/benchmark_v1.csv",
        "benchmarks/baselines.json",
        "benchmarks/ablations.json",
        "benchmarks/trace_localization.json",
        "benchmarks/human_review_study.json",
        "zero completed participants",
        "multi-model LLM results",
        "not be interpreted as completed live LLM",
    ],
    "paper/draft_zh.md": [
        "Artifact Boundary and Non-Claims",
        "formal-smoke evidence 不是 Yosys/SymbiYosys 形式证明",
        "QoR 主张必须有 synthesis data",
        "fixed-depth FIFO 和 single-stage pipeline gate 不是 full FIFO",
        "benchmarks/benchmark_v1.csv",
        "benchmarks/baselines.json",
        "benchmarks/ablations.json",
        "benchmarks/trace_localization.json",
        "benchmarks/human_review_study.json",
        "completed_participants=0",
        "不是已经完成的 multi-model LLM results",
        "不能把它们解释为已经完成的 live LLM",
    ],
    "docs/v0_4_gate_graduation_policy_zh.md": [
        "Fixed-depth FIFO must not be claimed as arbitrary-depth FIFO",
        "SVA smoke assertions must not be claimed as formal proof",
        "Seed benchmark must not be claimed as production QoR result",
    ],
    "docs/05_evaluation_plan_zh.md": [
        "不能只和 weak direct-Verilog prompt 比",
        "QoR 改善必须由 area/Fmax/latency/throughput 数据支持",
    ],
}

FORBIDDEN_PATTERNS = [
    re.compile(r"(?<!does not )\bguarantees?\s+better\s+QoR\b", re.IGNORECASE),
    re.compile(r"\bproves?\s+better\s+QoR\b", re.IGNORECASE),
    re.compile(r"\bformal-smoke\s+is\s+a\s+formal\s+proof\b", re.IGNORECASE),
    re.compile(r"formal-smoke\s+是\s+形式证明"),
    re.compile(r"fixed-depth\s+FIFO\s+is\s+full\s+FIFO", re.IGNORECASE),
    re.compile(r"seed\s+benchmark\s+proves\s+production\s+QoR", re.IGNORECASE),
]


def check_required_tokens(errors: list[str]) -> None:
    for rel, tokens in REQUIRED_TOKENS.items():
        path = ROOT / rel
        if not path.is_file():
            errors.append(f"missing claim source: {rel}")
            continue
        text = path.read_text(encoding="utf-8")
        for token in tokens:
            if token not in text:
                errors.append(f"{rel} missing required claim-boundary token: {token}")


def check_forbidden_patterns(errors: list[str]) -> None:
    for rel in REQUIRED_TOKENS:
        path = ROOT / rel
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PATTERNS:
            if pattern.search(text):
                errors.append(f"{rel} contains forbidden claim pattern: {pattern.pattern}")


def main() -> int:
    errors: list[str] = []
    check_required_tokens(errors)
    check_forbidden_patterns(errors)
    if errors:
        print("claim boundary check failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"claim boundary check ok: {len(REQUIRED_TOKENS)} claim sources")
    return 0


if __name__ == "__main__":
    sys.exit(main())
