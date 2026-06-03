---
name: git-commit
description: Create clean, reviewable git commits from an existing worktree. Use when Codex is asked to commit changes, write or improve commit messages, split staged or unstaged changes into logical commits, amend or reword a commit, audit a dirty git worktree before committing, or prepare a repository history for review.
---

# Git Commit

## Core Rules

Treat the commit as a review artifact, not a save point.

- Preserve user work. Inspect the worktree before staging, and do not revert, overwrite, or stage unrelated changes unless explicitly asked.
- Put one logical change in one commit. If the diff mixes independent concerns, split it or explain why it cannot be split cleanly.
- Prefer explicit path staging over broad staging. Use `git add -- <path>` or `git add -p`; avoid `git add .` unless every changed file is intentionally part of the commit.
- Make every commit bisectable when practical. After each commit, the repository should build and the relevant tests should pass.
- Keep the message self-contained. The reader should understand what changed and why without needing the chat transcript.

For the open-source patterns behind these rules, load `references/open-source-patterns.md` only when useful.

## Workflow

1. Inspect repository state:

```bash
git status --short --branch
git diff --stat
git diff --cached --stat
git log --oneline -n 12
```

2. Review the actual diff before deciding what to commit:

```bash
git diff -- <path>
git diff --cached -- <path>
```

3. Decide the commit boundary:

- If all changed files belong to one concern, prepare one commit.
- If changes are separable, stage only the first logical group and commit it before staging the next.
- If user changes are mixed with agent changes in the same file, use `git add -p` or a temporary patch workflow; do not discard hunks.

4. Run validation before committing. For this repository, prefer:

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
```

Add targeted checks when touched paths justify them:

```bash
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv
cargo run -p ravel-cli -- ast-json examples/counter.rvl
```

For Python scripts, benchmark harnesses, or LLM repair tooling, use `uv` to
manage and run the Python environment:

```bash
uv sync
uv run python scripts/run_benchmarks.py --help
uv run python scripts/analyze_results.py --help
uv run python scripts/llm_repair_loop.py --help
```

If the repository has no `pyproject.toml`/`uv.lock` yet, still prefer
`uv run python ...` for ad hoc script checks and report that no locked Python
environment exists.

For docs-only, paper-only, prompt-only, or benchmark-plan changes, cargo validation may be unnecessary; state what was skipped and why.

5. Stage precisely:

```bash
git add -- <path> [<path>...]
git diff --cached --stat
git diff --cached
```

6. Commit with an explicit message. Use `git commit -F <message-file>` for a multiline message so shell quoting does not corrupt it. Remove the temporary message file after committing.

7. Verify the result:

```bash
git status --short --branch
git show --stat --oneline --decorate -1
```

Report the commit hash, subject, validation commands, and any remaining uncommitted files.

## Message Format

Use a Conventional-Commits-style header:

```text
<type>(<scope>): <imperative summary>
```

Rules:

- Use present-tense imperative mood: `add`, `fix`, `document`, `split`, `avoid`.
- Keep the summary lowercase except for proper nouns, and do not end it with a period.
- Use a body when the reason, impact, trade-off, migration, or validation is not obvious from the diff.
- Wrap body text around 72 columns when convenient.
- Use footers for machine-readable metadata only when needed: `BREAKING CHANGE:`, `Fixes #123`, `Closes #123`, `Co-authored-by:`, `Signed-off-by:`.

Recommended types:

- `feat`: user-visible behavior, compiler capability, CLI feature, language feature
- `fix`: bug fix or incorrect behavior
- `docs`: documentation, paper text, examples used as documentation
- `test`: tests, fixtures, golden cases, benchmark validation data
- `refactor`: behavior-preserving code restructuring
- `perf`: performance improvement with no semantic feature change
- `build`: Cargo, dependencies, packaging, generated lockfile changes
- `ci`: GitHub Actions or other automation
- `chore`: repository maintenance that does not fit the above

Preferred scopes for this repository:

```text
workspace, span, ast, parser, check, ir, emit-sv, diagnostics, cli,
grammar, examples, docs, paper, prompts, scripts, benchmarks, tests, ci
```

Omit the scope for tiny cross-cutting changes when one scope would mislead the reader.

## Templates

Short commit:

```text
docs(grammar): clarify canonical profile limits
```

Commit with body:

```text
feat(parser): parse sequential reset blocks

Accept the MVP `seq on rising(clk) reset rst` form and preserve the
reset signal in the AST so later checks can validate register assignment
rules.

Validated with `cargo test --workspace`.
```

Breaking change:

```text
feat(grammar)!: rename drive syntax

Use `drive value = expr` as the canonical output assignment form.

BREAKING CHANGE: old `output value <- expr` examples no longer parse.
```

Revert:

```text
revert: feat(parser): parse sequential reset blocks

This reverts commit <sha>.

The parser change accepted invalid nested reset blocks, which breaks the
diagnostic contract for repair prompts.
```
