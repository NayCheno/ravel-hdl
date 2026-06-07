# Contributing to RavelHDL

RavelHDL is a research compiler artifact. Contributions should keep the
compiler surface, generated artifacts, and paper claims aligned.

## Development Setup

Use the repository Docker image for reproducible validation, especially on
Windows hosts:

```bash
make docker-validate
```

For local development:

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
uv run python -m unittest discover -s tests/python
```

The default GitHub CI runs `make validate`, Python consistency tests, and
`make artifact-check`. Changes touching release evidence should still run the
broader release/profile checks locally before review.

Pull requests should use `.github/PULL_REQUEST_TEMPLATE.md` and list the exact
validation commands they ran, especially when a change affects artifact
evidence, release metadata, or current-gate behavior.

## Change Discipline

- Keep changes scoped to one feature, fix, or evidence artifact.
- Update docs when support boundaries, claims, examples, or validation commands
  change.
- Do not claim full HDL, formal, synthesis, QoR, or LLM evaluation support
  unless the corresponding script output exists and is validated.
- When adding tracked files, refresh `FILE_LIST.json`.

## Validation

Before submitting a change, run the most relevant local checks. For release or
artifact-facing changes, run:

```bash
make release-check
```

For paper artifact work, also run:

```bash
make artifact
```

## Examples and Gates

`examples/status.json` is the source of truth for current gates and design
targets. A gate graduation must include parser/checker coverage, typed AST,
format, SystemVerilog, trace artifacts, docs, and any protocol/formal/sim
evidence required by the feature.
