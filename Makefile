.PHONY: fmt test lint validate sv-lint docker-sv-lint docker-build docker-validate evidence docker-evidence sim-smoke docker-sim-smoke artifact-check release-check docker-release-check

DOCKER_IMAGE ?= ravel-hdl-dev:ubuntu24.04
HOST_WORKDIR ?= $(shell pwd -W 2>/dev/null || pwd)
UV_ENV_PLATFORM ?= $(shell uname -s 2>/dev/null || echo local)
UV_PROJECT_ENVIRONMENT ?= .venv-$(UV_ENV_PLATFORM)
export UV_PROJECT_ENVIRONMENT

fmt:
	cargo fmt --all --check

test:
	cargo test --workspace

lint:
	cargo clippy --workspace --all-targets -- -D warnings

validate: fmt test lint
	cargo run -p ravel-cli -- check examples/counter.rvl
	cargo run -p ravel-cli -- ast-json examples/counter.rvl
	cargo run -p ravel-cli -- emit-sv examples/counter.rvl
	cargo run -p ravel-cli -- check examples/saturating_add.rvl
	cargo run -p ravel-cli -- emit-sv examples/saturating_add.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_pass.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_pass.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_fire.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_fire.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_when.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_when.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_register_slice.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_register_slice.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_two_slot_buffer.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_two_slot_buffer.rvl
	cargo run -p ravel-cli -- check examples/seq_when_else.rvl
	cargo run -p ravel-cli -- emit-sv examples/seq_when_else.rvl
	cargo run -p ravel-cli -- check examples/seq_when_else_memory.rvl
	cargo run -p ravel-cli -- emit-sv examples/seq_when_else_memory.rvl
	cargo run -p ravel-cli -- check examples/seq_else_if.rvl
	cargo run -p ravel-cli -- emit-sv examples/seq_else_if.rvl
	cargo run -p ravel-cli -- check examples/nested_seq_when.rvl
	cargo run -p ravel-cli -- emit-sv examples/nested_seq_when.rvl
	cargo run -p ravel-cli -- check examples/deep_nested_seq_when.rvl
	cargo run -p ravel-cli -- emit-sv examples/deep_nested_seq_when.rvl
	cargo run -p ravel-cli -- check examples/nested_sync_memory.rvl
	cargo run -p ravel-cli -- emit-sv examples/nested_sync_memory.rvl
	cargo run -p ravel-cli -- check examples/fsm_minimal.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_minimal.rvl
	cargo run -p ravel-cli -- check examples/fsm_memory.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_memory.rvl
	cargo run -p ravel-cli -- check examples/fsm_memory_guarded.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_memory_guarded.rvl
	cargo run -p ravel-cli -- check examples/guarded_sync_memory.rvl
	cargo run -p ravel-cli -- emit-sv examples/guarded_sync_memory.rvl
	cargo run -p ravel-cli -- check examples/single_port_mem.rvl
	cargo run -p ravel-cli -- emit-sv examples/single_port_mem.rvl
	cargo run -p ravel-cli -- check examples/dual_port_mem.rvl
	cargo run -p ravel-cli -- emit-sv examples/dual_port_mem.rvl
	cargo run -p ravel-cli -- check examples/edge_detect.rvl
	cargo run -p ravel-cli -- emit-sv examples/edge_detect.rvl
	cargo run -p ravel-cli -- check examples/pulse_stretch.rvl
	cargo run -p ravel-cli -- emit-sv examples/pulse_stretch.rvl
	cargo run -p ravel-cli -- check examples/simple_adder.rvl
	cargo run -p ravel-cli -- emit-sv examples/simple_adder.rvl
	cargo run -p ravel-cli -- check examples/single_port_read.rvl
	cargo run -p ravel-cli -- emit-sv examples/single_port_read.rvl
	cargo run -p ravel-cli -- check examples/fsm_3state.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_3state.rvl
	cargo run -p ravel-cli -- check examples/fsm_traffic.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_traffic.rvl
	cargo run -p ravel-cli -- check examples/fsm_arbiter_match_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter_match_seed.rvl
	cargo run -p ravel-cli -- check examples/read_method_sugar.rvl
	cargo run -p ravel-cli -- emit-sv examples/read_method_sugar.rvl
	cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_2.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_2.rvl
	cargo run -p ravel-cli -- check examples/fsm_round_robin_arbiter_2.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_round_robin_arbiter_2.rvl
	cargo run -p ravel-cli -- check examples/memory_accumulator_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/memory_accumulator_seed.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_fifo4_register_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_fifo4_register_seed.rvl
	cargo run -p ravel-cli -- check examples/sync_fifo.rvl
	cargo run -p ravel-cli -- emit-sv examples/sync_fifo.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_pipeline.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_pipeline.rvl
	uv lock --check
	uv run python -m unittest discover -s tests/python
	uv run python scripts/run_benchmarks.py --help
	uv run python scripts/analyze_results.py --help
	uv run python scripts/llm_repair_loop.py --help
sv-lint:
	cargo build -p ravel-cli
	uv run python scripts/sv_lint_current_gates.py $(SV_LINT_ARGS)

docker-sv-lint: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make sv-lint SV_LINT_ARGS="$(SV_LINT_ARGS)"

docker-build:
	docker build -t $(DOCKER_IMAGE) .

docker-validate: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make validate

evidence: validate
	cargo build -p ravel-cli
	uv run python scripts/sv_lint_current_gates.py --lint iverilog --jsonl build/evidence/iverilog.jsonl
	uv run python scripts/sv_lint_current_gates.py --lint verilator --jsonl build/evidence/verilator.jsonl
	uv run python -c "import json; from pathlib import Path; iver = [json.loads(l) for l in Path('build/evidence/iverilog.jsonl').read_text().splitlines() if l.strip()]; ver = [json.loads(l) for l in Path('build/evidence/verilator.jsonl').read_text().splitlines() if l.strip()]; s = {'schema': 'ravel.evidence.summary.v1', 'total_gates': len(iver), 'iverilog_ok': sum(1 for r in iver if r.get('ok')), 'verilator_ok': sum(1 for r in ver if r.get('ok')), 'all_ok': all(r.get('ok') for r in iver) and all(r.get('ok') for r in ver)}; Path('build/evidence/summary.json').write_text(json.dumps(s, indent=2)); print(f'Evidence: {len(iver)} gates, iverilog {s[\"iverilog_ok\"]}/{len(iver)}, verilator {s[\"verilator_ok\"]}/{len(iver)}')"

docker-evidence: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make evidence

sim-smoke: build
	uv run python scripts/sv_sim_current_gates.py --jsonl build/evidence/sim_smoke.jsonl
	uv run python -c "import json; from pathlib import Path; p = Path('build/evidence/sim_smoke.jsonl'); results = [json.loads(l) for l in p.read_text().splitlines() if l.strip()]; ok = sum(1 for r in results if r.get('run_ok')); total = len(results); print(f'sim-smoke: {ok}/{total} passed')"

docker-sim-smoke: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make sim-smoke

artifact-check: build
	uv run python scripts/check_current_gate_artifacts.py

release-check: validate artifact-check evidence sim-smoke
	uv run python -m unittest tests.python.test_release_status tests.python.test_project_status tests.python.test_example_status tests.python.test_validation_doc -v

docker-release-check: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make release-check
