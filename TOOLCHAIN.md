# Toolchain

RavelHDL uses Rust for the trusted compiler core and Python for benchmark,
analysis, and LLM repair harness work. The recommended development baseline is
the Docker Ubuntu 24.04 image in this repository, especially on Windows hosts.

## Docker Ubuntu 24.04

Host commands, Windows PowerShell:

```powershell
docker build -t ravel-hdl-dev:ubuntu24.04 .
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04 make validate
```

Host commands, Make available:

```bash
make docker-build
make docker-validate
```

Container commands:

```bash
make validate
```

The image installs:

- Ubuntu 24.04;
- Rust stable, cargo, rustfmt, clippy;
- Python 3 and uv;
- build-essential, pkg-config, curl, git, ca-certificates, make.

CIRCT/MLIR, Verilator, Icarus, and Yosys are intentionally not required for
Phase 0 validation.

## Local Host Setup

Local host toolchains are optional. They are useful for fast edit/test loops,
but Docker remains the reproducible baseline.

```bash
rustup default stable
cargo build
```

Python environment:

```bash
# Use uv for Python scripts, benchmarks, and LLM repair tooling.
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

If no `pyproject.toml` or `uv.lock` exists yet, use `uv run python ...` for
script execution and add a locked environment when Python dependencies become
non-trivial.

## Optional Future Hardware Tools

These tools are useful for later simulation, synthesis, and CIRCT backend work,
but they are not Phase 0 gates:

```bash
verilator --version
iverilog -V
yosys -V
firtool --version
circt-opt --version
```
