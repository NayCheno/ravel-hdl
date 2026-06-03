# Toolchain

Recommended local setup:

```bash
rustup default stable
cargo install cargo-nextest  # optional
cargo build
cargo test
```

Python environment:

```bash
# Use uv for Python scripts, benchmarks, and LLM repair tooling.
uv sync
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

If `pyproject.toml` or `uv.lock` is not present yet, use `uv run python ...`
for ad hoc script execution and add a locked environment when Python
dependencies become non-trivial.

Future hardware tools:

```bash
verilator --version
iverilog -V
yosys -V
firtool --version
circt-opt --version
```

Validate changes with `cargo fmt`, `cargo test`, and `cargo clippy` locally before publishing.
