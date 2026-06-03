# Open-Source Engineering Distillation

Load this reference when you need to explain or adjust the RavelHDL engineering workflow.

## Source Patterns

- Linux kernel patch process: one logical change per patch, plain-English motivation, user-visible impact, self-contained descriptions, and changes that remain reviewable and bisectable.
- Rust compiler development: reviewability, early discussion for large/cross-cutting work, documentation tied to source behavior, and awareness of performance or compatibility impact.
- Rust API Guidelines: predictable naming, common trait implementations, meaningful error types, crate-level documentation, type safety through explicit types, and future-proof public APIs.
- Rust Clippy CI guidance: run Clippy in CI with `-D warnings` and use the same toolchain family as the build.
- Python Developer's Guide: structured development workflow, issue triage, documentation, testing, and explicit handling of changes with broad compatibility or security implications.
- Python Packaging User Guide: use `pyproject.toml` as the modern tool/package configuration surface, with `[project]`, `[build-system]`, and `[tool.*]` tables.
- uv project/dependency docs: manage Python environments and dependencies through `uv run`, `uv sync`, dependency groups, and lockfiles when the Python harness becomes dependencyful.

## Distilled Rules for RavelHDL

1. Make every implementation change traceable from spec/example to parser/checker/emitter behavior.
2. Keep Rust compiler semantics deterministic and strongly typed; keep Python experimentation outside the trusted compiler core.
3. Couple diagnostics, examples, and prompts with compiler behavior because LLM repairability depends on all three.
4. Prefer narrow validated slices over large speculative rewrites.
5. Keep documentation honest about what is implemented now versus what is a target.

## Reference URLs

- https://kernel.org/doc/html/next/process/submitting-patches.html
- https://rustc-dev-guide.rust-lang.org/contributing.html
- https://rust-lang.github.io/api-guidelines/checklist.html
- https://doc.rust-lang.org/clippy/continuous_integration/index.html
- https://devguide.python.org/developer-workflow/index.html
- https://packaging.python.org/en/latest/guides/writing-pyproject-toml/
- https://docs.astral.sh/uv/concepts/projects/dependencies/
