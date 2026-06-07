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

Future repair-oriented compact schemas should preserve the current information
and may add intent-level fields:

- `source_span`: normalized file/line/column/range form derived from `span`.
- `intent_id`: stable source intent identifier when traceability exists.
- `related_intents`: nearby protocol/property/QoR intents involved in the diagnostic.
- `suggested_fix`: human-facing repair action.
- `repair_hint_for_llm`: compact, model-facing repair instruction.

Do not remove the Phase 0 `code`, `severity`, `message`, `span`, or `hint`
fields without updating CLI tests, golden JSON, repair prompts, and this
contract together.

Current Phase 0 code taxonomy:

| Code range | Owner | Meaning |
| --- | --- | --- |
| `RVL0001` | parser | source does not start with `module Name {` |
| `RVL0002` | parser | unrecognized or malformed source line |
| `RVL0003` | parser | unterminated `seq` block |
| `RVL0004` | parser | unterminated `module` block |
| `RVL0005` | parser | pipeline/stage scheduling block is an unsupported advanced target |
| `RVL0006` | parser | dangling or malformed sequential `else` form |
| `RVL0007` | parser | malformed or unsupported sequential `match` syntax |
| `RVL0008` | parser | top-level enum declarations are unsupported; module-scope enums are only supported inside the current limited compiler surface |
| `RVL0009` | parser | unterminated enum block |
| `RVL0010` | parser | statement-level memory method-call syntax outside supported `.write(addr, data)` sugar is unsupported |
| `RVL0011` | parser | parameter constant expression is unsupported, including forward, unknown, overflow, divide-by-zero, bad width, and self/circular references |
| `RVL0012` | parser | reserved `property` block syntax is unsupported outside current immediate / clocked assertion statements |
| `RVL0013` | parser | reserved `qor` block syntax is unsupported until QoR lowering and synthesis feedback are implemented |
| `RVL0014` | parser | reserved `stage` block syntax is unsupported outside future pipeline scheduling |
| `RVL0015` | parser | reserved `tune` block syntax is unsupported outside future QoR directives |
| `RVL0101`-`RVL0105` | checker | declaration, reset declaration, and enum/state declaration or assignment errors |
| `RVL0201`-`RVL0205` | checker | module-scope `drive` and output-drive errors |
| `RVL0301`-`RVL0309` | checker | sequential block clock/reset, single-domain, and `:=` assignment errors |
| `RVL0310` | checker | sequential `when` / `else if` condition is not bool or one-bit |
| `RVL0311`-`RVL0314` | checker | parsed sequential `match` subject, case-label, and coverage diagnostics for the minimal enum-state FSM gate |
| `RVL0401`-`RVL0408` | checker | limited `comb` assignment errors, including direct/indirect dependency cycles, latch/partial-driver coverage, and cross-driver checks |
| `RVL0501` | checker | RHS undeclared symbol reference; parsed RHS refs are used when available, with raw scanner fallback |
| `RVL0601` | checker | parsed width helper call shape errors for `zext` / `sext` / `trunc` |
| `RVL0602` | checker | parsed width helper operand type errors |
| `RVL0603` | checker | parsed non-stream field access is unsupported until field-level symbols and lowering exist |
| `RVL0604` | checker | parsed non-stream field assignment targets are unsupported until field-level symbols and ownership checks exist |
| `RVL0605` | checker | parsed RHS method calls are unsupported until expression-level memory semantics and lowering exist |
| `RVL0606` | checker | parsed RHS calls outside `zext` / `sext` / `trunc` are unsupported; arbitrary casts are not part of the current profile |
| `RVL0610` | checker | integer literal does not fit assignment/comparison/ternary `bit` / `uN` context width, or decimal reset `bit` / `uN` / `iN` context width |
| `RVL0611` | checker | width helper direction does not match widening/narrowing semantics |
| `RVL0612` | checker | binary arithmetic operands do not have matching integer types |
| `RVL0613` | checker | comparison operands do not have matching integer types or enum comparison operands are not variants/signals of the same enum |
| `RVL0614` | checker | ternary condition is not bool or one-bit |
| `RVL0615` | checker | ternary branches do not have matching scalar or enum types |
| `RVL0616` | checker | boolean operator operands are not bool or one-bit |
| `RVL0617` | checker | bitwise operator operands are not matching integer signal types |
| `RVL0618` | checker | shift lhs is not integer-like or shift amount is not unsigned integer-like |
| `RVL0620` | checker | identifier, helper-result, binary arithmetic result, comparison result, ternary result, or boolean result assignment type or width incompatibility |
| `RVL0630` | checker | non-trivial RHS did not parse and would require raw fallback |
| `RVL0632` | checker | assertion property did not parse and is rejected before emission |
| `RVL0701` | checker | ready/valid stream field name is unknown |
| `RVL0702` | checker | ready/valid stream field is driven from the wrong direction or assignment surface |
| `RVL0703` | checker | module-owned ready/valid stream field is missing a drive |
| `RVL0704` | checker | bare ready/valid stream is used where a scalar field is required |
| `RVL0705` | checker | ready/valid stream field is driven more than once |
| `RVL0706` | checker | ready/valid `.fire` helper is used as an assignment target or other unsupported context |
| `RVL0707` | checker | registered ready/valid output field lacks an explicit self-hold branch |
| `RVL0708` | checker | ready/valid `.ready` dependency graph has a combinational cycle |
| `RVL0801` | checker | sync memory declaration parameter or element type is outside the first supported slice |
| `RVL0802` | checker | memory operation target is missing, not a memory, or used as a scalar expression |
| `RVL0803` | checker | sync memory address expression is not unsigned or too narrow for depth |
| `RVL0804` | checker | sync memory write data type does not match element type |
| `RVL0805` | checker | sync memory write enable is not bool or one-bit |
| `RVL0806` | checker | sync memory read target is not a matching register |
| `RVL0807` | checker | sync memory has duplicate read or write operation in one seq block, including guarded or nested branches |
| `RVL0810` | checker | fixed-depth FIFO structural policy is violated |
| `RVL0901` | checker | duplicate module declaration in a compile unit |
| `RVL0902` | checker/emitter | hierarchy unknown child module, or emitter unsupported binary operator |
| `RVL0903` | checker/emitter | hierarchy instance missing a required child endpoint connection, or emitter unsupported call |
| `RVL0904` | checker/emitter | hierarchy unknown child endpoint, or emitter unsupported method call |
| `RVL0905` | checker/emitter | hierarchy unknown parent signal, or emitter raw expression fallback rejection |
| `RVL0906` | checker | hierarchy instance connection has incompatible child/parent directions |
| `RVL0907` | checker | hierarchy instance connection shape or type mismatches |
| `RVL0908` | checker | hierarchy parameter override names an unknown child parameter |
| `RVL0909` | checker | hierarchy parameter override value is not compatible with the child parameter type |
| `RVL0910` | checker | hierarchy instance overrides the same parameter more than once |
| `RVL0911` | checker | hierarchy instance connects the same child endpoint more than once |
| `RVL0912` | checker | duplicate or shadowing instance name |
| `RVL0913` | emitter | parameter override cannot be emitted because it affects structural width or memory depth |
Code stability policy:

- Treat existing codes in this table as append-only Phase 0 repair contracts.
  Do not renumber or reuse a code for a different repair meaning just to improve
  grouping.
- Add a new code only when the compiler reports a distinct user action or a
  distinct source location class. Prefer extending the relevant owner/range
  rather than overloading a generic code.
- Message and hint text may be improved, but the code must continue to imply the
  same repair action unless the change is intentionally documented with updated
  tests and prompts.
- Parser codes stay in the documented parser range. Checker codes use the existing
  topic ranges while they fit; introduce a new documented checker range when a
  new checker topic does not belong to declarations, drives, seq blocks,
  limited comb assignments, or raw RHS symbol references.

Diagnostics change checklist:

- Update the parser/checker unit test that owns the behavior.
- Update `crates/ravel-cli/tests/diagnostics_json.rs` when the JSON payload,
  code taxonomy, span shape, or golden fixture contract changes.
- Update `tests/golden/check_*.json` when user-visible JSON payloads change.
- Update this file and any repair prompt text that depends on the code.
- Keep stderr text and JSON diagnostics consistent enough that humans and repair
  harnesses see the same code, severity, message, and hint intent.

The parser code range and current checker code taxonomy are covered by CLI JSON
tests. The checker code range is seed-scale and may grow, but existing codes
should not be casually renumbered because repair prompts and tests consume them.

LLM repair prompts should consume this JSON payload instead of raw compiler
logs. A later compact repair-specific schema may be introduced explicitly, but
it should not be assumed by Phase 0 tools.
