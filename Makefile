.PHONY: build test fmt clippy check-counter emit-counter smoke

build:
	cargo build

test:
	cargo test

fmt:
	cargo fmt --all

clippy:
	cargo clippy --workspace --all-targets -- -D warnings

check-counter:
	cargo run -p ravel-cli -- check examples/counter.rvl

emit-counter:
	mkdir -p build
	cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv

smoke: build check-counter emit-counter
