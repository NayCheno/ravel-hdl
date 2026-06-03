# Diagnostics JSON Contract

Future `ravelc check --json` should emit:

```json
{
  "ok": false,
  "phase": "check",
  "diagnostics": [
    {
      "code": "RVL0201",
      "severity": "error",
      "message": "output `value` is not driven",
      "file": "examples/counter.rvl",
      "line": 4,
      "column": 10,
      "hint": "Add `drive value = <expr>;` at module scope."
    }
  ]
}
```

LLM repair prompts should receive this compact JSON, not raw compiler logs.
