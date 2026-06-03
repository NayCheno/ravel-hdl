# Tests

Suggested test layers:

1. parser unit tests;
2. checker unit tests;
3. golden SystemVerilog snapshot tests;
4. invalid-input diagnostics tests;
5. end-to-end CLI tests;
6. Verilator/Icarus simulation tests;
7. Yosys synthesis smoke tests.

The seed package includes golden output for the counter example and a basic Rust CI workflow.
