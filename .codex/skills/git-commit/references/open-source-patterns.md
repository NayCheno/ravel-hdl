# Open-Source Commit Patterns

Load this reference when you need to explain or adapt the `git-commit` workflow.

## Sources Distilled

- Conventional Commits v1.0.0: use typed commit prefixes such as `feat` and `fix`, optional scopes, optional bodies, and structured footers for breaking changes and trailers.
- Angular: require a structured header, prefer imperative present tense, keep summaries uncapitalized with no trailing period, and rely on commit metadata for generated release notes.
- Linux kernel: make each patch solve one problem, describe the underlying problem and user-visible impact, explain the implementation in plain English, and keep the description self-contained.
- Rust compiler project: keep contributions reviewable, surface large or cross-cutting changes early, and consider performance impact when compiler behavior may change.
- GitHub Docs: treat commits as small meaningful groups of changed files with a brief message; use trailers such as co-authors when appropriate.

## Practical Distillation

1. First choose the semantic boundary, then write the message.
2. The subject says what command the codebase is receiving.
3. The body says why the change is needed, what impact it has, and how it was validated.
4. Structured prefixes help changelogs and reviewers, but do not replace clear prose.
5. A good commit can be reviewed, reverted, cherry-picked, and bisected independently.

## Reference URLs

- https://www.conventionalcommits.org/en/v1.0.0/
- https://github.com/angular/angular/blob/main/contributing-docs/commit-message-guidelines.md
- https://kernel.org/doc/html/next/process/submitting-patches.html
- https://rustc-dev-guide.rust-lang.org/contributing.html
- https://docs.github.com/en/pull-requests/committing-changes-to-your-project/creating-and-editing-commits/about-commits
