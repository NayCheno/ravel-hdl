#!/usr/bin/env python3
"""Check that all golden/artifact files exist for current gate examples.

Reads examples/status.json to determine current gates, then verifies that
each expected golden file exists under tests/golden/.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUS_JSON = ROOT / "examples" / "status.json"
GOLDEN_DIR = ROOT / "tests" / "golden"


def load_current_gates() -> list[dict]:
    entries = json.loads(STATUS_JSON.read_text(encoding="utf-8"))["examples"]
    return [
        e for e in entries
        if e["status"] in ("limited_current_gate", "phase0_mvp_gate")
    ]


def expected_artifacts(example_path: str) -> list[str]:
    stem = Path(example_path).stem
    artifacts = [
        f"tests/golden/check_{stem}.json",
        f"tests/golden/{stem}.sv",
        f"tests/golden/format_{stem}.rvl",
        f"tests/golden/ast_{stem}.json",
        f"tests/golden/trace_{stem}.json",
        f"tests/golden/sv_trace_{stem}.json",
        f"tests/golden/typed_ast_{stem}.json",
    ]
    return artifacts


EXPR_FIELD_SPECS = {
    "assignments": (("rhs_expr", "rhs_expr_kind", True),),
    "drives": (("rhs_expr", "rhs_expr_kind", True),),
    "conditions": (("condition_expr", "condition_expr_kind", True),),
    "match_subjects": (("subject_expr", "subject_expr_kind", True),),
    "memory_reads": (("addr_expr", "addr_expr_kind", True),),
    "memory_writes": (
        ("addr_expr", "addr_expr_kind", True),
        ("data_expr", "data_expr_kind", True),
        ("enable_expr", "enable_expr_kind", False),
    ),
    "assertions": (("property_expr", "property_expr_kind", True),),
}


def typed_ast_path(example_path: str) -> Path:
    return GOLDEN_DIR / f"typed_ast_{Path(example_path).stem}.json"


def typed_ast_module_summaries(payload: object) -> list[dict]:
    if not isinstance(payload, dict):
        return []
    modules = payload.get("modules")
    if isinstance(modules, list):
        return [module for module in modules if isinstance(module, dict)]
    return [payload]


def check_typed_ast_expressions(gates: list[dict]) -> tuple[int, list[str]]:
    checked = 0
    errors: list[str] = []

    for gate in gates:
        example_path = str(gate["path"])
        golden = typed_ast_path(example_path)
        if not golden.exists():
            continue
        payload = json.loads(golden.read_text(encoding="utf-8"))
        summaries = typed_ast_module_summaries(payload)
        if not summaries:
            errors.append(f"{golden.relative_to(ROOT)}: expected typed AST summary object")
            continue

        for summary in summaries:
            module_name = str(summary.get("module", "<unknown>"))
            for section, field_specs in EXPR_FIELD_SPECS.items():
                items = summary.get(section, [])
                if not isinstance(items, list):
                    errors.append(
                        f"{golden.relative_to(ROOT)}: {module_name}.{section} is not a list"
                    )
                    continue
                for index, item in enumerate(items):
                    if not isinstance(item, dict):
                        errors.append(
                            f"{golden.relative_to(ROOT)}: "
                            f"{module_name}.{section}[{index}] is not an object"
                        )
                        continue
                    for expr_field, kind_field, required in field_specs:
                        if expr_field not in item:
                            if required:
                                errors.append(
                                    f"{golden.relative_to(ROOT)}: "
                                    f"{module_name}.{section}[{index}] missing {expr_field}"
                                )
                            continue
                        if not isinstance(item[expr_field], dict):
                            errors.append(
                                f"{golden.relative_to(ROOT)}: "
                                f"{module_name}.{section}[{index}].{expr_field} "
                                "is not a typed expression object"
                            )
                            continue
                        if item.get(kind_field) == "Raw":
                            errors.append(
                                f"{golden.relative_to(ROOT)}: "
                                f"{module_name}.{section}[{index}].{kind_field} is Raw"
                            )
                            continue
                        checked += 1

    return checked, errors


def main() -> int:
    gates = load_current_gates()
    missing: list[str] = []
    present = 0
    total = 0

    for gate in gates:
        path = gate["path"]
        for artifact in expected_artifacts(path):
            total += 1
            if (ROOT / artifact).exists():
                present += 1
            else:
                missing.append(artifact)

    print(f"Artifact check: {present}/{total} golden files present")

    if missing:
        print(f"MISSING ({len(missing)}):")
        for m in sorted(missing):
            print(f"  {m}")
        return 1

    print("All golden artifacts present.")
    checked_exprs, typed_errors = check_typed_ast_expressions(gates)
    print(f"Typed AST expression check: {checked_exprs} expression objects checked")

    if typed_errors:
        print(f"TYPED AST EXPRESSION ERRORS ({len(typed_errors)}):")
        for error in typed_errors:
            print(f"  {error}")
        return 1

    print("All current-gate typed AST expressions are parsed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
