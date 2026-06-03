# Diagnostics JSON Contract

Phase 0 `ravel check --json` emits a machine-readable diagnostics payload.
The payload uses the same top-level shape for parser and checker failures:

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

- `ok` is a boolean for the command result.
- `phase` is currently `"parse"` or `"check"`.
- `diagnostics` is always an array.
- `severity` currently serializes as `"Error"`, `"Warning"`, or `"Note"`.
- `span` is either an object with `file`, `start`, `end`, `line`, and `column`,
  or `null` for module-level diagnostics without a precise source span.
- `hint` is a repair hint string when available, otherwise `null`.

Current Phase 0 code taxonomy:

| Code range | Owner | Meaning |
| --- | --- | --- |
| `RVL0001` | parser | source does not start with `module Name {` |
| `RVL0002` | parser | unrecognized or malformed source line |
| `RVL0003` | parser | unterminated `seq` block |
| `RVL0004` | parser | unterminated `module` block |
| `RVL0101`-`RVL0102` | checker | declaration and reset declaration errors |
| `RVL0201`-`RVL0205` | checker | module-scope `drive` and output-drive errors |
| `RVL0301`-`RVL0308` | checker | sequential block clock/reset and `:=` assignment errors |
| `RVL0401`-`RVL0405` | checker | limited `comb` assignment errors |

The parser code range and current checker code taxonomy are covered by CLI JSON
tests. The checker code range is seed-scale and may grow, but existing codes
should not be casually renumbered because repair prompts and tests consume them.

LLM repair prompts should consume this JSON payload instead of raw compiler
logs. A later compact repair-specific schema may be introduced explicitly, but
it should not be assumed by Phase 0 tools.
