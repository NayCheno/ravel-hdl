#!/usr/bin/env python3
"""Check expression support matrix coverage against current artifacts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX_DOC = ROOT / "docs" / "expression_support_matrix_zh.md"
STATUS_JSON = ROOT / "examples" / "status.json"

REQUIRED_DOC_TOKENS = {
    "parsed_supported",
    "parsed_unsupported",
    "raw_allowed",
    "raw_rejected",
    "expression_width_policy_zh.md",
    "`+`, `-`",
    "`*`, `/`, `%`",
    "`<<`, `>>`",
    "`&`, `\\|`, `^`",
    "`~x`",
    "`==`, `!=`, `<`, `<=`, `>`, `>=`",
    "`&&`, `\\|\\|`",
    "`?:`",
    "`zext(x, 8)`",
    "`sext(x, 8)`",
    "`trunc(x, 8)`",
    "`.fire` RHS helper",
    "`RVL0603`",
    "`RVL0604`",
    "`RVL0605`",
    "`RVL0617`",
    "`RVL0618`",
    "`RVL0630`",
    "`RVL0902`",
    "`RVL0903`",
    "`RVL0904`",
    "`RVL0905`",
}

TYPED_EXPR_FIELDS = {"kind", "type", "width", "signedness", "constant"}
REQUIRED_BINARY_OPS = {
    "+",
    "-",
    "*",
    "/",
    "%",
    "<<",
    ">>",
    "&",
    "|",
    "^",
    "==",
    "!=",
    "<",
    "<=",
    ">",
    ">=",
    "&&",
    "||",
}
REQUIRED_UNARY_OPS = {"!", "~"}


def collect_expr_shape_coverage(
    node: object,
    seen_binary_ops: set[str],
    seen_unary_ops: set[str],
    seen_calls: set[str],
    seen_fields: set[str],
) -> None:
    if not isinstance(node, dict):
        return

    kind = node.get("kind")
    if kind == "Binary" and isinstance(node.get("op"), str):
        seen_binary_ops.add(node["op"])
    elif kind == "Unary" and isinstance(node.get("op"), str):
        seen_unary_ops.add(node["op"])
    elif kind == "Call" and isinstance(node.get("callee"), str):
        seen_calls.add(node["callee"])
    elif kind == "FieldAccess" and isinstance(node.get("field"), str):
        seen_fields.add(node["field"])

    for child in node.get("children", []):
        collect_expr_shape_coverage(child, seen_binary_ops, seen_unary_ops, seen_calls, seen_fields)


def check_kind_specific_metadata(node: dict[str, object], context: str, errors: list[str]) -> None:
    kind = node.get("kind")
    required: tuple[str, ...] = ()
    if kind == "Ident":
        required = ("name",)
    elif kind in {"IntLiteral", "BoolLiteral"}:
        required = ("literal",)
    elif kind in {"Unary", "Binary"}:
        required = ("op",)
    elif kind == "FieldAccess":
        required = ("field",)
    elif kind == "MethodCall":
        required = ("method",)
    elif kind == "Call":
        required = ("callee",)

    for field in required:
        if field not in node:
            errors.append(f"{context}: {kind} expression missing `{field}` metadata")




def current_gate_examples() -> list[str]:
    payload = json.loads(STATUS_JSON.read_text(encoding="utf-8"))
    return [
        entry["path"]
        for entry in payload["examples"]
        if entry["status"] in {"phase0_mvp_gate", "limited_current_gate"}
    ]


def typed_ast_path(example_path: str) -> Path:
    stem = Path(example_path).stem
    return ROOT / "tests" / "golden" / f"typed_ast_{stem}.json"


def check_typed_node(
    node: object,
    context: str,
    errors: list[str],
    *,
    allow_raw: bool = False,
) -> None:
    if not isinstance(node, dict):
        errors.append(f"{context}: typed expression node must be an object")
        return
    missing = TYPED_EXPR_FIELDS - set(node)
    if missing:
        errors.append(f"{context}: typed expression node missing {sorted(missing)}")
    if node.get("kind") == "Raw" and not allow_raw:
        errors.append(f"{context}: current gate expression must not use Raw fallback")

    check_kind_specific_metadata(node, context, errors)
    children = node.get("children", [])
    if not isinstance(children, list):
        errors.append(f"{context}: children must be a list when present")
        return
    for child_index, child in enumerate(children):
        check_typed_node(
            child,
            f"{context}.children[{child_index}]",
            errors,
            allow_raw=allow_raw,
        )

def check_typed_ast_golden(
    example_path: str,
    errors: list[str],
    seen_binary_ops: set[str],
    seen_unary_ops: set[str],
    seen_calls: set[str],
    seen_fields: set[str],
) -> None:
    path = typed_ast_path(example_path)
    if not path.is_file():
        errors.append(f"missing typed AST golden: {path.relative_to(ROOT).as_posix()}")
        return

    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schema") == "ravel.typed_ast_summary.v1":
        summaries = [payload]
    elif payload.get("schema") == "ravel.typed_ast_compile_unit_summary.v1":
        modules = payload.get("modules")
        if not isinstance(modules, list) or not all(isinstance(item, dict) for item in modules):
            errors.append(f"{example_path}: compile-unit typed AST must contain modules")
            return
        summaries = modules
    else:
        errors.append(
            f"{example_path}: typed AST schema must be ravel.typed_ast_summary.v1 "
            "or ravel.typed_ast_compile_unit_summary.v1"
        )
        return

    for summary in summaries:
        for section in ("assignments", "drives"):
            for index, item in enumerate(summary.get(section, [])):
                if "assignment_policy" not in item:
                    errors.append(f"{example_path}:{section}[{index}] missing assignment_policy")
                check_typed_node(
                    item.get("rhs_expr"),
                    f"{example_path}:{section}[{index}].rhs",
                    errors,
                )
                collect_expr_shape_coverage(
                    item.get("rhs_expr"),
                    seen_binary_ops,
                    seen_unary_ops,
                    seen_calls,
                    seen_fields,
                )

        for section, fields in {
            "memory_writes": ("addr_expr", "data_expr", "enable_expr"),
            "memory_reads": ("addr_expr",),
            "conditions": ("condition_expr",),
            "match_subjects": ("subject_expr",),
            "assertions": ("property_expr",),
        }.items():
            for index, item in enumerate(summary.get(section, [])):
                for field in fields:
                    if field in item:
                        check_typed_node(
                            item[field],
                            f"{example_path}:{section}[{index}].{field}",
                            errors,
                            allow_raw=section == "assertions",
                        )
                        collect_expr_shape_coverage(
                            item[field],
                            seen_binary_ops,
                            seen_unary_ops,
                            seen_calls,
                            seen_fields,
                        )


def main() -> int:
    errors: list[str] = []
    seen_binary_ops: set[str] = set()
    seen_unary_ops: set[str] = set()
    seen_calls: set[str] = set()
    seen_fields: set[str] = set()
    doc = MATRIX_DOC.read_text(encoding="utf-8")

    for token in sorted(REQUIRED_DOC_TOKENS):
        if token not in doc:
            errors.append(f"expression support matrix missing token: {token}")

    gates = current_gate_examples()
    if len(gates) < 33:
        errors.append(f"expected at least 33 current gates, found {len(gates)}")
    for example in gates:
        check_typed_ast_golden(
            example,
            errors,
            seen_binary_ops,
            seen_unary_ops,
            seen_calls,
            seen_fields,
        )

    missing_binary_ops = REQUIRED_BINARY_OPS - seen_binary_ops
    if missing_binary_ops:
        errors.append(f"typed AST current gates missing binary ops: {sorted(missing_binary_ops)}")
    missing_unary_ops = REQUIRED_UNARY_OPS - seen_unary_ops
    if missing_unary_ops:
        errors.append(f"typed AST current gates missing unary ops: {sorted(missing_unary_ops)}")
    for helper in ("zext", "sext", "trunc"):
        if helper not in seen_calls:
            errors.append(f"typed AST current gates missing width helper call: {helper}")
    for field in ("valid", "ready", "data", "fire"):
        if field not in seen_fields:
            errors.append(f"typed AST current gates missing ready/valid field: {field}")

    if errors:
        print("expression support matrix check failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"expression support matrix ok: {len(gates)} current gates checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
