# Diagnostics JSON Contract

Phase 0 `ravel check --json` emits a machine-readable check payload:

```json
{
  "ok": false,
  "phase": "check",
  "diagnostics": [
    {
      "code": "RVL0303",
      "severity": "Error",
      "message": "`:=` target `y` is not a register",
      "span": {
        "file": "examples/invalid/bad_reg_assignment.rvl",
        "start": 0,
        "end": 0,
        "line": 9,
        "column": 1
      },
      "hint": "Use `drive` for outputs/wires, and `:=` only for declared registers."
    }
  ]
}
```

Contract notes:

- `ok` is a boolean for the check result.
- `phase` is currently `"check"`.
- `diagnostics` is always an array.
- `severity` currently serializes as `"Error"`, `"Warning"`, or `"Note"`.
- `span` is either an object with `file`, `start`, `end`, `line`, and `column`,
  or `null` for module-level diagnostics without a precise source span.
- `hint` is a repair hint string when available, otherwise `null`.

LLM repair prompts should consume this JSON payload instead of raw compiler
logs. A later compact repair-specific schema may be introduced explicitly, but
it should not be assumed by Phase 0 tools.
