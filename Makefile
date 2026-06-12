.PHONY: fmt test lint validate docs-consistency sv-lint docker-sv-lint docker-build docker-build-yosys docker-validate evidence docker-evidence sim-smoke docker-sim-smoke protocol-evidence fifo-depth-evidence fifo-formal-smoke arbiter-formal-smoke protocol-fsm-formal-smoke formal-smoke docker-formal-smoke formal-yosys-smoke docker-formal-yosys-smoke formal-yosys-sat-smoke docker-formal-yosys-sat-smoke formal-yosys-mutant-smoke docker-formal-yosys-mutant-smoke synthesis-qor-smoke docker-synthesis-qor-smoke behavior-evidence-summary trace-localization-summary trace-repair-ablation-pilot trace-repair-post-validation trace-repair-scale-registry trace-repair-ablation-summary human-review-summary llm-review-evidence-summary live-repair-summary live-benchmark-multimodel-summary live-benchmark-coverage-summary pi-provider-smoke benchmark-experiment-plan ccf-a-readiness-report circt-smoke expression-support-matrix parser-v1-current-gates semantic-closure-summary claim-check paper-tables paper-figures benchmark-artifacts artifact docker-artifact build artifact-check release-check docker-release-check docker-release-evidence

DOCKER_IMAGE ?= ravel-hdl-dev:ubuntu24.04
DOCKER_YOSYS_IMAGE ?= ravel-hdl-dev:ubuntu24.04-yosys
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


docs-consistency:
	uv run python -m unittest tests.python.test_readme_status tests.python.test_release_status tests.python.test_project_status tests.python.test_example_status tests.python.test_validation_doc tests.python.test_open_source_metadata tests.python.test_schema_registry -v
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
	cargo run -p ravel-cli -- check examples/fsm_arbiter.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter.rvl
	cargo run -p ravel-cli -- check examples/fsm_arbiter_match_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_arbiter_match_seed.rvl
	cargo run -p ravel-cli -- check examples/read_method_sugar.rvl
	cargo run -p ravel-cli -- emit-sv examples/read_method_sugar.rvl
	cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_2.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_2.rvl
	cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_4.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_4.rvl
	cargo run -p ravel-cli -- check examples/fsm_priority_arbiter_8.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_priority_arbiter_8.rvl
	cargo run -p ravel-cli -- check examples/fsm_round_robin_arbiter_2.rvl
	cargo run -p ravel-cli -- emit-sv examples/fsm_round_robin_arbiter_2.rvl
	cargo run -p ravel-cli -- check examples/memory_accumulator.rvl
	cargo run -p ravel-cli -- emit-sv examples/memory_accumulator.rvl
	cargo run -p ravel-cli -- check examples/memory_accumulator_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/memory_accumulator_seed.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_fifo4_register_seed.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_fifo4_register_seed.rvl
	cargo run -p ravel-cli -- check examples/sync_fifo.rvl
	cargo run -p ravel-cli -- emit-sv examples/sync_fifo.rvl
	cargo run -p ravel-cli -- check examples/param_fifo_depth.rvl
	cargo run -p ravel-cli -- emit-sv examples/param_fifo_depth.rvl
	cargo run -p ravel-cli -- check examples/ready_valid_pipeline.rvl
	cargo run -p ravel-cli -- emit-sv examples/ready_valid_pipeline.rvl
	cargo run -p ravel-cli -- check examples/two_module_counter_top.rvl
	cargo run -p ravel-cli -- emit-sv examples/two_module_counter_top.rvl
	cargo run -p ravel-cli -- check examples/rv_pipeline_two_stage_by_instance.rvl
	cargo run -p ravel-cli -- emit-sv examples/rv_pipeline_two_stage_by_instance.rvl
	cargo run -p ravel-cli -- check examples/fifo_wrapper.rvl
	cargo run -p ravel-cli -- emit-sv examples/fifo_wrapper.rvl
	cargo run -p ravel-cli -- check examples/param_instance_override.rvl
	cargo run -p ravel-cli -- emit-sv examples/param_instance_override.rvl
	uv lock --check
	uv run python -m unittest discover -s tests/python
	uv run python scripts/run_benchmarks.py --help
	uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode todo --limit 1
	uv run python scripts/analyze_results.py --help
	uv run python scripts/llm_repair_loop.py --help
sv-lint:
	cargo build -p ravel-cli
	uv run python scripts/sv_lint_current_gates.py $(SV_LINT_ARGS)

docker-sv-lint: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make sv-lint SV_LINT_ARGS="$(SV_LINT_ARGS)"

docker-build:
	docker build -t $(DOCKER_IMAGE) .

docker-build-yosys:
	docker build --build-arg RAVEL_INSTALL_YOSYS=1 -t $(DOCKER_YOSYS_IMAGE) .

docker-validate: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make validate

evidence: validate
	cargo build -p ravel-cli
	uv run python scripts/sv_lint_current_gates.py --lint iverilog --jsonl build/evidence/iverilog.jsonl
	uv run python scripts/sv_lint_current_gates.py --lint verilator --jsonl build/evidence/verilator.jsonl
	uv run python scripts/sv_sim_current_gates.py --jsonl build/evidence/sim_smoke.jsonl
	uv run python scripts/summarize_evidence.py

docker-evidence: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make evidence

sim-smoke:
	cargo build -p ravel-cli
	uv run python scripts/sv_sim_current_gates.py --jsonl build/evidence/sim_smoke.jsonl
	uv run python scripts/summarize_evidence.py

docker-sim-smoke: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make sim-smoke

protocol-evidence:
	uv run python scripts/protocol_evidence.py

fifo-depth-evidence:
	uv run python scripts/fifo_depth_evidence.py

fifo-formal-smoke:
	uv run python scripts/fifo_bounded_formal.py

arbiter-formal-smoke:
	uv run python scripts/arbiter_bounded_formal.py

protocol-fsm-formal-smoke:
	uv run python scripts/protocol_fsm_bounded_formal.py

formal-smoke: fifo-formal-smoke arbiter-formal-smoke protocol-fsm-formal-smoke
	uv run python scripts/formal_smoke_summary.py

docker-formal-smoke: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make formal-smoke

formal-yosys-smoke:
	uv run python scripts/formal_yosys_smoke.py

docker-formal-yosys-smoke: docker-build-yosys
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_YOSYS_IMAGE) make formal-yosys-smoke

formal-yosys-sat-smoke:
	uv run python scripts/formal_yosys_smoke.py --run-yosys-sat

docker-formal-yosys-sat-smoke: docker-build-yosys
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_YOSYS_IMAGE) make formal-yosys-sat-smoke

formal-yosys-mutant-smoke:
	uv run python scripts/formal_yosys_mutant_smoke.py

docker-formal-yosys-mutant-smoke: docker-build-yosys
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_YOSYS_IMAGE) make formal-yosys-mutant-smoke

synthesis-qor-smoke:
	uv run python scripts/synthesis_qor_smoke.py

docker-synthesis-qor-smoke: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make synthesis-qor-smoke

behavior-evidence-summary:
	uv run python scripts/behavior_evidence_summary.py

trace-localization-summary:
	uv run python scripts/trace_localization_summary.py
	uv run python -m unittest tests.python.test_trace_localization_summary -v

trace-repair-ablation-summary:
	uv run python scripts/trace_repair_ablation_summary.py
	uv run python -m unittest tests.python.test_trace_repair_ablation_summary -v

trace-repair-ablation-pilot:
	uv run python scripts/trace_repair_ablation_pilot.py
	uv run python -m unittest tests.python.test_trace_repair_ablation_pilot -v

trace-repair-post-validation:
	uv run python scripts/trace_repair_post_validation.py
	uv run python -m unittest tests.python.test_trace_repair_post_validation -v

trace-repair-scale-registry:
	uv run python scripts/trace_repair_scale_registry.py
	uv run python -m unittest tests.python.test_trace_repair_scale_registry -v

human-review-summary:
	uv run python scripts/human_review_summary.py
	uv run python -m unittest tests.python.test_human_review_summary -v

llm-review-evidence-summary:
	uv run python scripts/llm_review_evidence_summary.py
	uv run python -m unittest tests.python.test_llm_review_evidence_summary -v

live-repair-summary:
	uv run python scripts/live_repair_artifacts.py

live-benchmark-multimodel-summary:
	uv run python scripts/live_benchmark_multimodel_summary.py
	uv run python -m unittest tests.python.test_live_benchmark_multimodel_summary -v

live-benchmark-coverage-summary:
	uv run python scripts/live_benchmark_coverage_summary.py
	uv run python -m unittest tests.python.test_live_benchmark_coverage_summary -v

pi-provider-smoke:
	uv run python scripts/pi_provider_client.py
	uv run python -m unittest tests.python.test_pi_provider_client -v

benchmark-experiment-plan:
	uv run python scripts/benchmark_experiment_plan.py
	uv run python -m unittest tests.python.test_benchmark_experiment_plan -v

ccf-a-readiness-report:
	uv run python scripts/ccfa_readiness_report.py --run-claim-check
	uv run python -m unittest tests.python.test_ccfa_readiness_report -v

circt-smoke: build
	uv run python scripts/circt_mlir_smoke.py
	uv run python -m unittest tests.python.test_circt_mlir_smoke -v


expression-support-matrix:
	uv run python scripts/check_expression_support_matrix.py
	uv run python -m unittest tests.python.test_expression_support_matrix -v

parser-v1-current-gates: build
	uv run python scripts/check_parser_v1_current_gates.py
	uv run python -m unittest tests.python.test_parser_v1_current_gates -v

semantic-closure-summary: build
	uv run python scripts/semantic_closure_summary.py
	uv run python -m unittest tests.python.test_semantic_closure_summary -v

claim-check:
	uv run python scripts/check_claim_boundaries.py

paper-tables:
	uv run python scripts/paper_tables.py

paper-figures:
	uv run python scripts/paper_figures.py

benchmark-artifacts:
	uv run python scripts/generate_benchmark_artifacts.py

artifact: release-check
	uv run python scripts/generate_benchmark_artifacts.py
	uv run python scripts/circt_mlir_smoke.py
	uv run python scripts/paper_tables.py
	uv run python scripts/paper_figures.py
	uv run python scripts/build_release_artifact.py

docker-artifact: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make artifact

build:
	cargo build -p ravel-cli

artifact-check: build parser-v1-current-gates expression-support-matrix
	uv run python scripts/check_current_gate_artifacts.py
release-check: validate docs-consistency artifact-check protocol-evidence fifo-depth-evidence formal-smoke formal-yosys-smoke synthesis-qor-smoke formal-yosys-mutant-smoke trace-localization-summary human-review-summary llm-review-evidence-summary live-repair-summary live-benchmark-coverage-summary trace-repair-scale-registry trace-repair-ablation-summary benchmark-experiment-plan claim-check evidence sim-smoke behavior-evidence-summary semantic-closure-summary ccf-a-readiness-report
	uv run python scripts/check_release_consistency.py

docker-release-check: docker-build
	MSYS_NO_PATHCONV=1 docker run --rm --mount type=bind,source="$(HOST_WORKDIR)",target=//workspace -w //workspace $(DOCKER_IMAGE) make release-check

docker-release-evidence:
	uv run python scripts/docker_release_evidence.py
