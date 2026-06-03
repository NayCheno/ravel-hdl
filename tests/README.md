# Tests

Suggested test layers:

1. parser unit tests;
2. checker unit tests;
3. golden SystemVerilog snapshot tests;
4. invalid-input diagnostics tests;
5. end-to-end CLI tests;
6. Verilator/Icarus simulation tests;
7. Yosys synthesis smoke tests.

The seed package includes golden output for the counter example and a basic
`make validate` CI workflow.

Current automated seed coverage:

- parser unit tests for the counter-class Phase 0 subset, limited `wire` / `comb` / `assert` skeleton syntax, and parse diagnostic mapping;
- checker diagnostics tests for missing drives, invalid seq targets, duplicate symbols, and clock/reset type errors;
- CLI integration tests for `check`, `check --json`, `emit-sv` stdout/file output, invalid `emit-sv`, and `ast-json`;
- AST JSON schema documentation and golden fixture for `examples/counter.rvl`;
- diagnostics JSON contract tests for ok payloads, parse-phase errors, spanless diagnostics, spanned diagnostics, and the current checker code taxonomy;
- diagnostics JSON golden fixtures for ok, checker-error, and parser-error payloads, including current parser code coverage;
- Python unittest coverage for benchmark JSONL harness output and analysis status summaries;
- SystemVerilog golden test for `examples/counter.rvl`.

Current `wire` / `comb` coverage proves only the limited seed surface: declared
wire targets, duplicate-LHS checks, and simple `always_comb` emission. Current
`assert` coverage proves parser/AST acceptance and SV comment preservation only;
it is not formal assertion lowering.
