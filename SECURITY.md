# Security Policy

RavelHDL is a research compiler and artifact harness. It is not intended to
process untrusted inputs in a production service, but security issues still
matter for contributors and artifact reviewers.

## Supported Versions

Security fixes are accepted on the main development branch. Tagged research
artifact releases should document whether a fix affects their reproducibility.

## Reporting a Vulnerability

Use GitHub private vulnerability reporting if it is enabled for the repository.
If private reporting is unavailable, contact the repository owner through the
repository's listed maintainer channels before publishing details.

Please include:

- affected commit or tag;
- exact command line and input file;
- expected and observed behavior;
- whether the issue can expose secrets, execute code, corrupt generated
  artifacts, or misrepresent validation results.

## Secrets

Do not commit real provider configs, API keys, model tokens, private benchmark
data, or generated artifacts containing secrets. `config/llm_provider.toml` is
intentionally ignored; use `config/llm_provider.example.toml` for documentation
and tests.
