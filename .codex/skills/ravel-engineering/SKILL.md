---
name: ravel-engineering
description: Project-specific engineering workflow for RavelHDL, a Rust compiler core with Python benchmark and LLM repair tooling. Use when Codex is asked to implement code, add or change RavelHDL language/compiler behavior, refactor crates, update Python scripts, manage benchmarks/prompts/docs, plan engineering work, triage implementation risks, or keep validation and project documentation in sync.
---

# Ravel Engineering

## Operating Model

Treat RavelHDL as a small compiler/research system:

- Rust is the trusted compiler core.
- Python is the benchmark, analysis, and LLM repair harness.
- CIRCT/MLIR is staged backend work, not a day-one dependency.
- Advanced examples are design targets unless the parser/checker actually supports them.

Before making a non-trivial change, read the smallest relevant set:

```text
README.md
PROJECT_MANIFEST.json
VALIDATION.md
TOOLCHAIN.md
docs/architecture.mmd
grammar/ravel_core.ebnf
grammar/canonical_profile.md
tests/README.md
```

For the source material behind this workflow, load
`references/open-source-engineering.md` only when explanation or adaptation is useful.

## Change Workflow

1. Classify the task:

- Language syntax or semantics: update grammar/docs, examples, AST/parser/checker, emitter, CLI behavior, and tests together.
- Compiler implementation: preserve crate boundaries and add focused unit or CLI tests.
- Diagnostics or repairability: update `ravel-diagnostics`, checker/parser output, JSON contracts, and repair prompts together.
- Python harness: use `uv`, keep scripts deterministic, and prefer structured CSV/JSON/JSONL data.
- Documentation or paper: keep claims aligned with implemented behavior and explicitly mark future targets.
- Tooling or CI: update `.github/workflows`, `TOOLCHAIN.md`, and `VALIDATION.md` together.

2. Build the smallest complete slice:

- Define the externally visible behavior first.
- Add or update an example/test that exposes the behavior.
- Implement the narrowest code path.
- Run the relevant validation.
- Update docs only where the behavior or workflow changed.

3. Keep progress reviewable:

- Avoid unrelated refactors.
- Avoid hidden behavior changes behind docs-only edits.
- Do not promote a language-design target to supported behavior unless tests and CLI behavior prove it.
- Record skipped validation with a concrete reason.

## Rust Rules

Respect the crate layering:

```text
ravel-span         source locations
ravel-ast          syntax tree and hardware types
ravel-parser       source -> AST with spans
ravel-check        semantic checks and diagnostics
ravel-ir           canonical IR/desugaring placeholder
ravel-emit-sv      SystemVerilog emission
ravel-diagnostics  diagnostic data model
ravel-cli          command-line orchestration
```

Prefer compiler-grade code:

- Model hardware concepts with explicit enums, structs, and newtypes instead of booleans or strings.
- Preserve spans through parsing and checking so diagnostics stay repairable.
- Return structured diagnostics for user input errors; avoid panics in library crates.
- Keep public APIs small and predictable; derive common traits for value types where appropriate.
- Add tests near the crate that owns the behavior, plus CLI/golden tests when user-visible behavior changes.
- Use `cargo fmt`, `cargo test`, and `cargo clippy -- -D warnings` as the default quality gate.

## Python Rules

Use `uv` for Python scripts, benchmarks, and LLM repair tooling:

```bash
uv sync
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

If no `pyproject.toml` or `uv.lock` exists yet, still prefer
`uv run python ...` for script execution and note that the environment is not locked.

Keep Python harness code:

- deterministic by default;
- explicit about input/output paths;
- structured around CSV/JSON/JSONL rather than ad hoc text parsing;
- separated from trusted compiler semantics;
- easy to run in CI once dependencies are locked.

## Validation Matrix

Use the smallest validation set that covers the touched behavior.

Rust workspace:

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
```

Compiler CLI behavior:

```bash
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl
cargo run -p ravel-cli -- check examples/invalid/missing_drive.rvl --json
cargo run -p ravel-cli -- emit-sv examples/counter.rvl
cargo run -p ravel-cli -- ast-json examples/counter.rvl
```

Python harness:

```bash
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

Docs/paper/prompts only:

- Check links and code snippets manually.
- Cross-check claims against `README.md`, `PROJECT_MANIFEST.json`, and the current compiler behavior.
- Skip cargo only when no code, grammar, examples, or CLI behavior changed.

## Engineering Discipline

Keep project interfaces small and durable:

- Prefer stable workflow entries such as `make fmt`, `make test`, `make lint`, `make validate`, `make docker-build`, and `make docker-validate`.
- Do not turn README, Makefile, Docker, or scripts into collections of temporary debugging commands.
- Keep Docker focused on a reproducible Ubuntu 24.04 development and validation environment; do not use it to hide project architecture decisions.
- Separate Windows host commands from container commands in docs.
- Treat each language/compiler/tooling feature as an atomic change set with matching docs and validation; consider a commit after each complete slice.

## Engineering Management

For planning and triage:

- Convert broad requests into milestones that each produce a runnable compiler or harness state.
- Track dependencies explicitly: grammar before parser, parser before checker, checker before emitter, emitter before end-to-end examples.
- Treat diagnostics, examples, and prompts as part of the product surface, not auxiliary files.
- Separate research claims from implemented behavior.
- Prefer issue-sized tasks that can be committed independently and validated locally.

Before committing, use `$git-commit` if available.
