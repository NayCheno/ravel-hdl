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

The repository Dockerfile pins the Ubuntu base image by digest:
`ubuntu:24.04@sha256:786a8b558f7be160c6c8c4a54f9a57274f3b4fb1491cf65146521ae77ff1dc54`.
This keeps the readable LTS tag while making artifact builds reproducible
against a concrete manifest.

Host commands, Make available:

```bash
make docker-build
make docker-build-yosys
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
- build-essential, pkg-config, curl, git, ca-certificates, make;
- Node.js (`nodejs`) runtime for the optional Pi sidecar contract smoke; default
  validation does not run `npm install` or call a live Pi provider;
- Icarus Verilog 12.0 and Verilator 5 (for optional `make docker-sv-lint`).

The default image intentionally excludes Yosys so day-to-day validation stays
small and fast. Artifact environments that need synthesis-backed QoR smoke can
build the opt-in Yosys layer:

```bash
make docker-build-yosys
docker run --rm -v "${PWD}:/workspace" -w /workspace ravel-hdl-dev:ubuntu24.04-yosys make synthesis-qor-smoke
```

This layer is controlled by `RAVEL_INSTALL_YOSYS=1` in the Dockerfile and
installs the Ubuntu `yosys` package.

Optional Docker formal-smoke entrypoint: `make docker-formal-smoke` runs the
current FIFO, arbiter, ready/valid, and FSM Python bounded formal-smoke summary
flow inside the image.

Optional external formal-readiness entrypoint: `make formal-yosys-smoke` emits
assertion-bearing current gates to SystemVerilog and writes
`build/evidence/formal_yosys_summary.json` with Yosys/SymbiYosys availability,
readiness status, and explicit proof skip status. `make formal-yosys-sat-smoke`
adds depth-limited Yosys SAT rows for those emitted assertions.
`make formal-yosys-mutant-smoke` runs negative-control formal fixtures and
expects Yosys SAT to reject them; without Yosys it writes explicit skip rows.
These are not formal proof claims unless the summary records successful proof
rows with the corresponding claim status. The Docker variants use the opt-in
Yosys image; the default image does not include SymbiYosys, so SBY proof rows
are expected to remain skipped unless an external `sby` installation is
supplied.

Optional Docker synthesis/QoR entrypoint: `make docker-synthesis-qor-smoke`
runs the representative synthesis/QoR smoke summary flow inside the image.
With the default image, the summary records `skipped_no_yosys` rather than
claiming synthesis-derived QoR results. With the opt-in Yosys image, the same
script can run its Yosys smoke path.

Optional Docker artifact entrypoint: `make docker-artifact` runs the full
release gate, paper table/figure generation, and release bundle manifest flow
inside the image, including open-source metadata files used for contribution,
security, citation, and issue reporting.

CIRCT/MLIR and Yosys are intentionally not required for Phase 0 validation.
Yosys is available only through `make docker-build-yosys`. Icarus and Verilator
are installed in the default image but only used as optional SV syntax gates,
never as default CI gates.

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
uv lock --check
uv run python -m unittest discover -s tests/python
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

The Python harness is tracked by `pyproject.toml` and `uv.lock`. It currently
has no required third-party package dependencies for default validation. Live
provider runs can opt into the locked `live` extra, which installs the official
OpenAI Python SDK and its HTTP dependencies.

The repair harness supports two modes:

- **Replay mode** (`--replay`) is deterministic and uses fixture data; it does
  not call any vendor API.
- **Live repair mode** (`--repair`) can call an OpenAI-compatible chat
  completions endpoint when config/env is provided.

Copy `config/llm_provider.example.toml` to `config/llm_provider.toml` and fill
`base_url`, `model`, and `api_key` for live repair. The example also exposes
`client`, `proxy_url`, `timeout_seconds`, and `max_retries`. The real config
file is gitignored and dockerignored; real API calls are not a CI gate.
`base_url` may be either an OpenAI-compatible provider root, a versioned root
ending in `/v1`, or a full chat-completions endpoint. For OpenCode Go, the
documented chat-completions endpoint is:

```toml
[provider]
base_url = "https://opencode.ai/zen/go/v1/chat/completions"
model = "deepseek-v4-flash"
api_key = ""
client = "auto"
proxy_url = "system"
timeout_seconds = 120
max_retries = 0
```

`client` can be `auto`, `openai`, or `urllib`. `auto` uses the official
OpenAI Python SDK when the optional live extra is installed and otherwise falls
back to the stdlib `urllib` client. Use the SDK path for live provider runs:

```bash
uv run --extra live python scripts/live_repair_artifacts.py --config config/llm_provider.toml
```

OpenAI SDK clients append endpoint paths themselves, so the SDK adapter
normalizes a full OpenCode endpoint such as
`https://opencode.ai/zen/go/v1/chat/completions` to
`https://opencode.ai/zen/go/v1` internally.

`proxy_url` is optional. Leave it unset or set it to `system` to use
OS/environment proxy discovery, set it to `direct` to force no proxy, or set it
to a local proxy URL such as `http://127.0.0.1:3067`. The equivalent environment
override is `RAVEL_LLM_PROXY_URL`. `timeout_seconds` sets the per-request
provider timeout, and `max_retries` retries transient provider failures such as
timeouts and HTTP 429/5xx. Live rows record timeout, retry budget, attempts, and
retry count so provider stability is auditable. Public config dumps and evidence
summaries only record proxy mode/configured status, timeout/retry settings, not
API keys.

For TypeScript/Node harnesses, Vercel AI SDK's `@ai-sdk/openai-compatible`
works with the same OpenCode `/v1` base URL, but it is not wired into the
current Python benchmark scripts.

The current stdlib client only calls chat-completions-compatible OpenCode Go
models such as `glm-5.1`, `glm-5`, `kimi-k2.5`, `kimi-k2.6`,
`deepseek-v4-pro`, `deepseek-v4-flash`, `mimo-v2.5`, and `mimo-v2.5-pro`.
Models exposed only through the Anthropic-style `/messages` endpoint need a
separate client adapter before they can be used by these scripts.

```bash
uv run python scripts/llm_repair_loop.py --config config/llm_provider.example.toml --print-config
```

`make validate` exports a platform-specific `UV_PROJECT_ENVIRONMENT` so a
Windows host and the Ubuntu container do not share the same virtual environment
directory on the bind-mounted workspace.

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
