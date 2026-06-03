# Validation Status

Generated package date: 2026-06-03.

Last validated: 2026-06-03.

Validated commands:

```bash
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli --bin ravelc -- check examples/counter.rvl
cargo run -p ravel-cli -- check examples/invalid/missing_drive.rvl --json
cargo run -p ravel-cli -- emit-sv examples/counter.rvl
```

Validate with:

```bash
cargo check --workspace
cargo test --workspace
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv
cargo run -p ravel-cli -- ast-json examples/counter.rvl
```

Current compiler skeleton supports the small MVP subset in `examples/counter.rvl`. More advanced examples are included as language-design targets.
