use std::path::Path;
use std::process::{Command, Output};

use serde_json::Value;

mod support;

use support::{current_gate_examples_with_command, workspace_path, workspace_root};

fn run_check_json(path: &Path) -> Output {
    Command::new(env!("CARGO_BIN_EXE_ravel"))
        .args(["check", path.to_str().unwrap(), "--json"])
        .output()
        .expect("ravel check --json should launch")
}

fn run_check_json_relative(path: &str) -> Output {
    Command::new(env!("CARGO_BIN_EXE_ravel"))
        .current_dir(workspace_root())
        .args(["check", path, "--json"])
        .output()
        .expect("ravel check --json should launch")
}

fn payload_for(path: impl AsRef<Path>) -> Value {
    let output = run_check_json(path.as_ref());
    assert!(
        output.status.success(),
        "check --json should report diagnostics in JSON without failing the process"
    );
    serde_json::from_slice(&output.stdout).expect("stdout should be JSON")
}

fn payload_for_relative(path: &str) -> Value {
    let output = run_check_json_relative(path);
    assert!(
        output.status.success(),
        "check --json should report diagnostics in JSON without failing the process"
    );
    serde_json::from_slice(&output.stdout).expect("stdout should be JSON")
}

fn assert_check_payload_contract(payload: &Value, expected_ok: bool) {
    assert_payload_contract(payload, expected_ok, "check");
}

fn assert_parse_payload_contract(payload: &Value) {
    assert_payload_contract(payload, false, "parse");
}

fn assert_payload_contract(payload: &Value, expected_ok: bool, expected_phase: &str) {
    assert_eq!(payload["ok"], expected_ok);
    assert_eq!(payload["phase"], expected_phase);

    let diagnostics = payload["diagnostics"]
        .as_array()
        .expect("diagnostics should be an array");
    for diagnostic in diagnostics {
        assert_nonempty_string(&diagnostic["code"], "diagnostic.code");
        assert_nonempty_string(&diagnostic["severity"], "diagnostic.severity");
        assert_nonempty_string(&diagnostic["message"], "diagnostic.message");
        assert!(
            diagnostic["hint"].is_string() || diagnostic["hint"].is_null(),
            "diagnostic.hint should be a string or null"
        );
        assert_span_contract(&diagnostic["span"]);
    }
}

fn assert_nonempty_string(value: &Value, field: &str) {
    assert!(
        value.as_str().is_some_and(|text| !text.is_empty()),
        "{field} should be a non-empty string"
    );
}

fn assert_span_contract(span: &Value) {
    if span.is_null() {
        return;
    }

    let span = span.as_object().expect("span should be an object or null");
    assert_nonempty_string(span.get("file").unwrap_or(&Value::Null), "span.file");
    assert_u64_field(span.get("start").unwrap_or(&Value::Null), "span.start");
    assert_u64_field(span.get("end").unwrap_or(&Value::Null), "span.end");
    assert_u64_field(span.get("line").unwrap_or(&Value::Null), "span.line");
    assert_u64_field(span.get("column").unwrap_or(&Value::Null), "span.column");
}

fn assert_u64_field(value: &Value, field: &str) {
    assert!(value.as_u64().is_some(), "{field} should be an integer");
}

fn normalized_path(value: &Value) -> String {
    value.as_str().unwrap_or_default().replace('\\', "/")
}

fn diagnostic_codes(payload: &Value) -> Vec<String> {
    payload["diagnostics"]
        .as_array()
        .expect("diagnostics should be an array")
        .iter()
        .map(|diagnostic| {
            diagnostic["code"]
                .as_str()
                .expect("diagnostic code should be a string")
                .to_string()
        })
        .collect()
}

fn check_json_golden_path_for(example_path: &str) -> std::path::PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/check_{stem}.json"))
}

fn assert_check_json_matches_golden(path: &str, golden: &str) {
    let actual = payload_for_relative(path);
    let expected: Value = serde_json::from_str(golden).expect("golden JSON should parse");
    assert_eq!(actual, expected, "golden mismatch for {path}");
}

fn assert_check_json_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let golden =
        std::fs::read_to_string(golden_path.as_ref()).expect("golden JSON file should be readable");
    assert_check_json_matches_golden(path, &golden);
}

#[test]
fn current_gate_check_json_ok_payloads_have_empty_diagnostics() {
    for path in current_gate_examples_with_command("check") {
        let payload = payload_for_relative(path.as_str());

        assert_check_payload_contract(&payload, true);
        assert_eq!(
            payload["diagnostics"].as_array().unwrap().len(),
            0,
            "fixture: {path}"
        );
    }
}

#[test]
fn check_json_parse_errors_write_json_to_stdout_only() {
    let output = run_check_json_relative("examples/invalid/unsupported_seq_match.rvl");

    assert!(
        output.status.success(),
        "check --json should report parse diagnostics in JSON without failing"
    );
    assert_eq!(
        String::from_utf8(output.stderr.clone()).expect("stderr should be UTF-8"),
        ""
    );

    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_parse_payload_contract(&payload);
    assert_eq!(diagnostic_codes(&payload), ["RVL0007"]);
}

#[test]
fn unsupported_pipeline_block_reports_parse_diagnostic() {
    let suffix = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .expect("system clock should be after Unix epoch")
        .as_nanos();
    let path = std::env::temp_dir().join(format!("ravel-unsupported-pipeline-{suffix}.rvl"));
    std::fs::write(
        &path,
        r#"module UnsupportedPipeline {
  input clk: clock;
  input rst: reset;
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  pipeline latency 2 initiation 1 {
    stage s0 when in.fire { x0 = in.data; }
  }
}
"#,
    )
    .expect("unsupported pipeline fixture should be writable");

    let payload = payload_for(&path);
    let _ = std::fs::remove_file(&path);

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0005");
    assert_eq!(diagnostic["severity"], "Error");
    assert!(diagnostic["message"]
        .as_str()
        .is_some_and(|message| message.contains("pipeline blocks are not supported")));
}

#[test]
fn check_json_checker_errors_write_json_to_stdout_only() {
    let output = run_check_json_relative("examples/invalid/missing_drive.rvl");

    assert!(
        output.status.success(),
        "check --json should report checker diagnostics in JSON without failing"
    );
    assert_eq!(
        String::from_utf8(output.stderr.clone()).expect("stderr should be UTF-8"),
        ""
    );

    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_check_payload_contract(&payload, false);
    assert_eq!(diagnostic_codes(&payload), ["RVL0201"]);
}

#[test]
fn check_json_matches_golden_payloads() {
    for path in current_gate_examples_with_command("check") {
        let golden_path = check_json_golden_path_for(&path);
        assert_check_json_matches_golden_file(&path, golden_path);
    }

    let cases = [
        (
            "examples/invalid/duplicate_symbol.rvl",
            include_str!("../../../tests/golden/check_duplicate_symbol.json"),
        ),
        (
            "examples/invalid/missing_drive.rvl",
            include_str!("../../../tests/golden/check_missing_drive.json"),
        ),
        (
            "examples/invalid/drive_input.rvl",
            include_str!("../../../tests/golden/check_drive_input.json"),
        ),
        (
            "examples/invalid/duplicate_drive.rvl",
            include_str!("../../../tests/golden/check_duplicate_drive.json"),
        ),
        (
            "examples/invalid/drive_register.rvl",
            include_str!("../../../tests/golden/check_drive_register.json"),
        ),
        (
            "examples/invalid/drive_param.rvl",
            include_str!("../../../tests/golden/check_drive_param.json"),
        ),
        (
            "examples/invalid/drive_undeclared.rvl",
            include_str!("../../../tests/golden/check_drive_undeclared.json"),
        ),
        (
            "examples/invalid/empty_reset.rvl",
            include_str!("../../../tests/golden/check_empty_reset.json"),
        ),
        (
            "examples/invalid/bad_width_helper.rvl",
            include_str!("../../../tests/golden/check_bad_width_helper.json"),
        ),
        (
            "examples/invalid/bad_clock_type.rvl",
            include_str!("../../../tests/golden/check_bad_clock_type.json"),
        ),
        (
            "examples/invalid/bad_clock_domain.rvl",
            include_str!("../../../tests/golden/check_bad_clock_domain.json"),
        ),
        (
            "examples/invalid/missing_clock.rvl",
            include_str!("../../../tests/golden/check_missing_clock.json"),
        ),
        (
            "examples/invalid/bad_reg_assignment.rvl",
            include_str!("../../../tests/golden/check_bad_reg_assignment.json"),
        ),
        (
            "examples/invalid/seq_param_assignment.rvl",
            include_str!("../../../tests/golden/check_seq_param_assignment.json"),
        ),
        (
            "examples/invalid/seq_undeclared_target.rvl",
            include_str!("../../../tests/golden/check_seq_undeclared_target.json"),
        ),
        (
            "examples/invalid/duplicate_seq_assignment.rvl",
            include_str!("../../../tests/golden/check_duplicate_seq_assignment.json"),
        ),
        (
            "examples/invalid/seq_when_else_duplicate_assignment.rvl",
            include_str!("../../../tests/golden/check_seq_when_else_duplicate_assignment.json"),
        ),
        (
            "examples/invalid/nested_seq_when_duplicate_assignment.rvl",
            include_str!("../../../tests/golden/check_nested_seq_when_duplicate_assignment.json"),
        ),
        (
            "examples/invalid/multi_seq_assignment.rvl",
            include_str!("../../../tests/golden/check_multi_seq_assignment.json"),
        ),
        (
            "examples/invalid/bad_reset_type.rvl",
            include_str!("../../../tests/golden/check_bad_reset_type.json"),
        ),
        (
            "examples/invalid/missing_reset.rvl",
            include_str!("../../../tests/golden/check_missing_reset.json"),
        ),
        (
            "examples/invalid/comb_output_target.rvl",
            include_str!("../../../tests/golden/check_comb_output_target.json"),
        ),
        (
            "examples/invalid/comb_register_target.rvl",
            include_str!("../../../tests/golden/check_comb_register_target.json"),
        ),
        (
            "examples/invalid/comb_param_target.rvl",
            include_str!("../../../tests/golden/check_comb_param_target.json"),
        ),
        (
            "examples/invalid/comb_partial_assignment.rvl",
            include_str!("../../../tests/golden/check_comb_partial_assignment.json"),
        ),
        (
            "examples/invalid/comb_latch_inference.rvl",
            include_str!("../../../tests/golden/check_comb_latch_inference.json"),
        ),
        (
            "examples/invalid/comb_input_target.rvl",
            include_str!("../../../tests/golden/check_comb_input_target.json"),
        ),
        (
            "examples/invalid/comb_multi_driver.rvl",
            include_str!("../../../tests/golden/check_comb_multi_driver.json"),
        ),
        (
            "examples/invalid/comb_undeclared_target.rvl",
            include_str!("../../../tests/golden/check_comb_undeclared_target.json"),
        ),
        (
            "examples/invalid/comb_duplicate_wire_target.rvl",
            include_str!("../../../tests/golden/check_comb_duplicate_wire_target.json"),
        ),
        (
            "examples/invalid/comb_self_dependency.rvl",
            include_str!("../../../tests/golden/check_comb_self_dependency.json"),
        ),
        (
            "examples/invalid/comb_indirect_dependency_cycle.rvl",
            include_str!("../../../tests/golden/check_comb_indirect_dependency_cycle.json"),
        ),
        (
            "examples/invalid/undeclared_rhs_symbol.rvl",
            include_str!("../../../tests/golden/check_undeclared_rhs_symbol.json"),
        ),
        (
            "examples/invalid/comb_undeclared_rhs_symbol.rvl",
            include_str!("../../../tests/golden/check_comb_undeclared_rhs_symbol.json"),
        ),
        (
            "examples/invalid/seq_undeclared_rhs_symbol.rvl",
            include_str!("../../../tests/golden/check_seq_undeclared_rhs_symbol.json"),
        ),
        (
            "examples/invalid/bad_sync_memory.rvl",
            include_str!("../../../tests/golden/check_bad_sync_memory.json"),
        ),
        (
            "examples/invalid/unknown_sync_memory.rvl",
            include_str!("../../../tests/golden/check_unknown_sync_memory.json"),
        ),
        (
            "examples/invalid/sync_memory_address_too_narrow.rvl",
            include_str!("../../../tests/golden/check_sync_memory_address_too_narrow.json"),
        ),
        (
            "examples/invalid/sync_memory_write_data_mismatch.rvl",
            include_str!("../../../tests/golden/check_sync_memory_write_data_mismatch.json"),
        ),
        (
            "examples/invalid/sync_memory_write_enable_mismatch.rvl",
            include_str!("../../../tests/golden/check_sync_memory_write_enable_mismatch.json"),
        ),
        (
            "examples/invalid/sync_memory_read_target_error.rvl",
            include_str!("../../../tests/golden/check_sync_memory_read_target_error.json"),
        ),
        (
            "examples/invalid/duplicate_sync_memory_operation.rvl",
            include_str!("../../../tests/golden/check_duplicate_sync_memory_operation.json"),
        ),
        (
            "examples/invalid/fifo_read_target_not_reg.rvl",
            include_str!("../../../tests/golden/check_fifo_read_target_not_reg.json"),
        ),
        (
            "examples/invalid/fifo_bad_sync_mem_depth.rvl",
            include_str!("../../../tests/golden/check_fifo_bad_sync_mem_depth.json"),
        ),
        (
            "examples/invalid/fifo_bad_sync_mem_ports.rvl",
            include_str!("../../../tests/golden/check_fifo_bad_sync_mem_ports.json"),
        ),
        (
            "examples/invalid/fifo_bad_full_condition.rvl",
            include_str!("../../../tests/golden/check_fifo_bad_full_condition.json"),
        ),
        (
            "examples/invalid/fifo_bad_empty_condition.rvl",
            include_str!("../../../tests/golden/check_fifo_bad_empty_condition.json"),
        ),
        (
            "examples/invalid/fifo_push_missing_memory_write.rvl",
            include_str!("../../../tests/golden/check_fifo_push_missing_memory_write.json"),
        ),
        (
            "examples/invalid/fifo_pop_missing_rptr_advance.rvl",
            include_str!("../../../tests/golden/check_fifo_pop_missing_rptr_advance.json"),
        ),
        (
            "examples/invalid/duplicate_enum_decl.rvl",
            include_str!("../../../tests/golden/check_duplicate_enum_decl.json"),
        ),
        (
            "examples/invalid/duplicate_enum_variant.rvl",
            include_str!("../../../tests/golden/check_duplicate_enum_variant.json"),
        ),
        (
            "examples/invalid/bad_seq_when_condition.rvl",
            include_str!("../../../tests/golden/check_bad_seq_when_condition.json"),
        ),
        (
            "examples/invalid/bad_seq_else_if_condition.rvl",
            include_str!("../../../tests/golden/check_bad_seq_else_if_condition.json"),
        ),
        (
            "examples/invalid/bad_seq_match_when_condition.rvl",
            include_str!("../../../tests/golden/check_bad_seq_match_when_condition.json"),
        ),
        (
            "examples/invalid/bad_enum_reset_variant.rvl",
            include_str!("../../../tests/golden/check_bad_enum_reset_variant.json"),
        ),
        (
            "examples/invalid/bad_enum_assignment_variant.rvl",
            include_str!("../../../tests/golden/check_bad_enum_assignment_variant.json"),
        ),
        (
            "examples/invalid/unsupported_seq_match_bad_enum_assignment.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_match_bad_enum_assignment.json"
            ),
        ),
        (
            "examples/invalid/unsupported_enum_decl.rvl",
            include_str!("../../../tests/golden/check_unsupported_enum_decl_parse_error.json"),
        ),
        (
            "examples/invalid/forward_param_reference.rvl",
            include_str!("../../../tests/golden/check_forward_param_reference_parse_error.json"),
        ),
        (
            "examples/invalid/circular_param_reference.rvl",
            include_str!("../../../tests/golden/check_circular_param_reference_parse_error.json"),
        ),
        (
            "examples/invalid/unknown_param_memory_depth.rvl",
            include_str!(
                "../../../tests/golden/check_unknown_param_memory_depth_parse_error.json"
            ),
        ),
        (
            "examples/invalid/param_expression_overflow.rvl",
            include_str!("../../../tests/golden/check_param_expression_overflow_parse_error.json"),
        ),
        (
            "examples/invalid/param_divide_by_zero.rvl",
            include_str!("../../../tests/golden/check_param_divide_by_zero_parse_error.json"),
        ),
        (
            "examples/invalid/param_bad_vector_width.rvl",
            include_str!("../../../tests/golden/check_param_bad_vector_width_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_field_access.rvl",
            include_str!("../../../tests/golden/check_unsupported_field_access.json"),
        ),
        (
            "examples/invalid/unsupported_field_target.rvl",
            include_str!("../../../tests/golden/check_unsupported_field_target.json"),
        ),
        (
            "examples/invalid/unsupported_call.rvl",
            include_str!("../../../tests/golden/check_unsupported_call.json"),
        ),
        (
            "examples/invalid/unsupported_method_call.rvl",
            include_str!("../../../tests/golden/check_unsupported_method_call.json"),
        ),
        (
            "examples/invalid/unsupported_assert_property.rvl",
            include_str!("../../../tests/golden/check_unsupported_assert_property.json"),
        ),
        (
            "examples/invalid/raw_rhs_operator_fallback.rvl",
            include_str!("../../../tests/golden/check_raw_rhs_operator_fallback.json"),
        ),
        (
            "examples/invalid/unsupported_seq_match.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_closing_else_if_missing_condition_parse_error.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_else_if_missing_condition.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_else_if_missing_condition_parse_error.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match_missing_brace.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_match_missing_brace_parse_error.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match_bad_subject.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_bad_subject.json"),
        ),
        (
            "examples/invalid/unsupported_seq_match_unknown_label.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_unknown_label.json"),
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_label.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_duplicate_label.json"),
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_assignment.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_match_duplicate_assignment.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match_memory_write_data_mismatch.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_match_memory_write_data_mismatch.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_unknown.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_memory_unknown.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_address.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_memory_address.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_write_data.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_memory_write_data.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_enable.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_memory_enable.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_read_target.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_memory_read_target.json"
            ),
        ),
        (
            "examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl",
            include_str!(
                "../../../tests/golden/check_bad_seq_match_guarded_duplicate_memory_write.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_memory_write.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_seq_match_duplicate_memory_write.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match_non_exhaustive.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_non_exhaustive.json"),
        ),
        (
            "examples/invalid/unsupported_seq_when_else.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_when_else_parse_error.json"),
        ),
        (
            "examples/invalid/int_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_int_literal_overflow.json"),
        ),
        (
            "examples/invalid/signed_int_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_signed_int_literal_overflow.json"),
        ),
        (
            "examples/invalid/reset_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_reset_literal_overflow.json"),
        ),
        (
            "examples/invalid/signed_reset_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_signed_reset_literal_overflow.json"),
        ),
        (
            "examples/invalid/identifier_width_mismatch.rvl",
            include_str!("../../../tests/golden/check_identifier_width_mismatch.json"),
        ),
        (
            "examples/invalid/helper_operand_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_helper_operand_type_mismatch.json"),
        ),
        (
            "examples/invalid/helper_result_width_mismatch.rvl",
            include_str!("../../../tests/golden/check_helper_result_width_mismatch.json"),
        ),
        (
            "examples/invalid/helper_width_direction_mismatch.rvl",
            include_str!("../../../tests/golden/check_helper_width_direction_mismatch.json"),
        ),
        (
            "examples/invalid/binary_arithmetic_operand_mismatch.rvl",
            include_str!("../../../tests/golden/check_binary_arithmetic_operand_mismatch.json"),
        ),
        (
            "examples/invalid/bitwise_operand_mismatch.rvl",
            include_str!("../../../tests/golden/check_bitwise_operand_mismatch.json"),
        ),
        (
            "examples/invalid/shift_amount_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_shift_amount_type_mismatch.json"),
        ),
        (
            "examples/invalid/comparison_operand_mismatch.rvl",
            include_str!("../../../tests/golden/check_comparison_operand_mismatch.json"),
        ),
        (
            "examples/invalid/comparison_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_comparison_literal_overflow.json"),
        ),
        (
            "examples/invalid/ternary_condition_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_ternary_condition_type_mismatch.json"),
        ),
        (
            "examples/invalid/ternary_branch_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_ternary_branch_type_mismatch.json"),
        ),
        (
            "examples/invalid/ternary_literal_overflow.rvl",
            include_str!("../../../tests/golden/check_ternary_literal_overflow.json"),
        ),
        (
            "examples/invalid/boolean_unary_operand_mismatch.rvl",
            include_str!("../../../tests/golden/check_boolean_unary_operand_mismatch.json"),
        ),
        (
            "examples/invalid/boolean_binary_operand_mismatch.rvl",
            include_str!("../../../tests/golden/check_boolean_binary_operand_mismatch.json"),
        ),
        (
            "examples/invalid/boolean_result_assignment_mismatch.rvl",
            include_str!("../../../tests/golden/check_boolean_result_assignment_mismatch.json"),
        ),
        (
            "examples/invalid/unknown_ready_valid_field.rvl",
            include_str!("../../../tests/golden/check_unknown_ready_valid_field.json"),
        ),
        (
            "examples/invalid/ready_valid_wrong_direction_drive.rvl",
            include_str!("../../../tests/golden/check_ready_valid_wrong_direction_drive.json"),
        ),
        (
            "examples/invalid/missing_ready_valid_drive.rvl",
            include_str!("../../../tests/golden/check_missing_ready_valid_drive.json"),
        ),
        (
            "examples/invalid/bare_ready_valid_stream_rhs.rvl",
            include_str!("../../../tests/golden/check_bare_ready_valid_stream_rhs.json"),
        ),
        (
            "examples/invalid/duplicate_ready_valid_drive.rvl",
            include_str!("../../../tests/golden/check_duplicate_ready_valid_drive.json"),
        ),
        (
            "examples/invalid/ready_valid_ready_cycle.rvl",
            include_str!("../../../tests/golden/check_ready_valid_ready_cycle.json"),
        ),
        (
            "examples/invalid/unsupported_ready_valid_fire.rvl",
            include_str!("../../../tests/golden/check_unsupported_ready_valid_fire.json"),
        ),
        (
            "examples/invalid/ready_valid_pipeline_data_not_held.rvl",
            include_str!("../../../tests/golden/check_ready_valid_pipeline_data_not_held.json"),
        ),
        (
            "examples/invalid/ready_valid_pipeline_valid_not_held.rvl",
            include_str!("../../../tests/golden/check_ready_valid_pipeline_valid_not_held.json"),
        ),
        (
            "examples/invalid/unknown_enum_reg_type.rvl",
            include_str!("../../../tests/golden/check_unknown_enum_reg_type.json"),
        ),
        (
            "examples/invalid/expected_module.rvl",
            include_str!("../../../tests/golden/check_expected_module_parse_error.json"),
        ),
        (
            "examples/invalid/bad_line.rvl",
            include_str!("../../../tests/golden/check_bad_line_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_memory_method_statement.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_memory_method_statement_parse_error.json"
            ),
        ),
        (
            "examples/invalid/unsupported_pipeline_block.rvl",
            include_str!("../../../tests/golden/check_unsupported_pipeline_block_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_property_block.rvl",
            include_str!("../../../tests/golden/check_unsupported_property_block_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_qor_block.rvl",
            include_str!("../../../tests/golden/check_unsupported_qor_block_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_stage_block.rvl",
            include_str!("../../../tests/golden/check_unsupported_stage_block_parse_error.json"),
        ),
        (
            "examples/invalid/unsupported_tune_block.rvl",
            include_str!("../../../tests/golden/check_unsupported_tune_block_parse_error.json"),
        ),
        (
            "examples/invalid/instance_missing_connection.rvl",
            include_str!("../../../tests/golden/check_instance_missing_connection.json"),
        ),
        (
            "examples/invalid/instance_direction_mismatch.rvl",
            include_str!("../../../tests/golden/check_instance_direction_mismatch.json"),
        ),
        (
            "examples/invalid/instance_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_instance_type_mismatch.json"),
        ),
        (
            "examples/invalid/instance_param_type_mismatch.rvl",
            include_str!("../../../tests/golden/check_instance_param_type_mismatch.json"),
        ),
        (
            "examples/ready_valid_pipeline.rvl",
            include_str!("../../../tests/golden/check_ready_valid_pipeline.json"),
        ),
        (
            "examples/sync_fifo.rvl",
            include_str!("../../../tests/golden/check_sync_fifo.json"),
        ),
        (
            "examples/invalid/unterminated_seq.rvl",
            include_str!("../../../tests/golden/check_unterminated_seq_parse_error.json"),
        ),
        (
            "examples/invalid/unterminated_enum_decl.rvl",
            include_str!("../../../tests/golden/check_unterminated_enum_decl_parse_error.json"),
        ),
        (
            "examples/invalid/unterminated_module.rvl",
            include_str!("../../../tests/golden/check_unterminated_module_parse_error.json"),
        ),
    ];

    for (path, golden) in cases {
        assert_check_json_matches_golden(path, golden);
    }
}

#[test]
fn duplicate_symbol_json_preserves_source_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/duplicate_symbol.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0101");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["message"], "duplicate declaration of `y`");
    assert_eq!(diagnostic["hint"], "First declaration appears near line 2.");

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0101 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/duplicate_symbol.rvl"));
    assert_eq!(span["line"], 3);
    assert_eq!(span["column"], 1);
}

#[test]
fn empty_reset_json_preserves_source_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/empty_reset.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0102");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["hint"], "Use `reg name: type reset value;`.");

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0102 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/empty_reset.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn enum_declaration_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/duplicate_enum_decl.rvl",
            "RVL0101",
            6,
            "duplicate enum declaration of `State`",
            "First enum declaration appears near line 2.",
        ),
        (
            "examples/invalid/duplicate_enum_variant.rvl",
            "RVL0101",
            4,
            "duplicate enum variant `State::Idle`",
            "First variant appears near line 3.",
        ),
        (
            "examples/invalid/unknown_enum_reg_type.rvl",
            "RVL0103",
            3,
            "register `state` uses unknown enum type `MissingState`",
            "Declare `enum MissingState { ... }` before using it as a register type.",
        ),
        (
            "examples/invalid/bad_enum_reset_variant.rvl",
            "RVL0104",
            8,
            "reset value `Done` is not a variant of enum `State`",
            "Use one of: Idle, Busy.",
        ),
        (
            "examples/invalid/bad_enum_assignment_variant.rvl",
            "RVL0105",
            13,
            "assignment value `Done` is not a variant of enum `State`",
            "Use one of: Idle, Busy.",
        ),
        (
            "examples/invalid/unsupported_seq_match_bad_enum_assignment.rvl",
            "RVL0105",
            16,
            "assignment value `Done` is not a variant of enum `State`",
            "Use one of: Idle, Busy.",
        ),
    ];

    for (path, expected_code, expected_line, expected_message, expected_hint) in cases {
        let payload = payload_for_relative(path);

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn missing_drive_json_uses_spanless_diagnostic_shape() {
    let payload = payload_for(workspace_path("examples/invalid/missing_drive.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0201");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["span"], Value::Null);
}

#[test]
fn drive_target_diagnostics_json_preserve_assignment_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/drive_input.rvl",
            "RVL0202",
            "cannot drive input `a`",
            None,
            5,
        ),
        (
            "examples/invalid/duplicate_drive.rvl",
            "RVL0203",
            "target `y` is driven more than once",
            Some("Previous drive appears near line 4."),
            5,
        ),
        (
            "examples/invalid/drive_register.rvl",
            "RVL0204",
            "cannot `drive` register `r`",
            Some("Use `:=` inside `seq` to update registers."),
            6,
        ),
        (
            "examples/invalid/drive_param.rvl",
            "RVL0204",
            "cannot `drive` parameter `DEPTH`",
            Some("Parameters are read-only constants in the current slice."),
            4,
        ),
        (
            "examples/invalid/drive_undeclared.rvl",
            "RVL0205",
            "drive target `missing` is not declared",
            Some("Declare it as an `output` or `wire`."),
            4,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");

        match expected_hint {
            Some(hint) => assert_eq!(diagnostic["hint"], hint, "fixture: {path}"),
            None => assert_eq!(diagnostic["hint"], Value::Null, "fixture: {path}"),
        }

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn seq_missing_symbol_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/missing_clock.rvl",
            "RVL0302",
            "clock `clk` is not declared",
            "Declare the clock as `input clk: clock;`.",
            7,
        ),
        (
            "examples/invalid/seq_undeclared_target.rvl",
            "RVL0304",
            "assignment target `missing` is not declared",
            "Declare the state with `reg name: type reset value;`.",
            7,
        ),
        (
            "examples/invalid/missing_reset.rvl",
            "RVL0308",
            "reset `rst` is not declared",
            "Declare the reset as `input rst: reset;`.",
            7,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/bad_clock_type.rvl",
            "RVL0301",
            "clock `clk` is not typed as `clock`",
            "Declare the clock as `input clk: clock;`.",
            8,
        ),
        (
            "examples/invalid/duplicate_seq_assignment.rvl",
            "RVL0305",
            "register `r` is assigned more than once in the same seq block",
            "Merge the next-state logic into one assignment.",
            10,
        ),
        (
            "examples/invalid/seq_when_else_duplicate_assignment.rvl",
            "RVL0305",
            "register `r` is assigned more than once in the same seq block",
            "Merge the next-state logic into one assignment.",
            14,
        ),
        (
            "examples/invalid/nested_seq_when_duplicate_assignment.rvl",
            "RVL0305",
            "register `r` is assigned more than once in the same seq block",
            "Merge the next-state logic into one assignment.",
            14,
        ),
        (
            "examples/invalid/multi_seq_assignment.rvl",
            "RVL0306",
            "register `r` is assigned in multiple seq blocks",
            "Previous assignment appears near line 9.",
            13,
        ),
        (
            "examples/invalid/bad_reset_type.rvl",
            "RVL0307",
            "reset `rst` is not typed as `reset`",
            "Declare the reset as `input rst: reset;`.",
            8,
        ),
        (
            "examples/invalid/bad_clock_domain.rvl",
            "RVL0309",
            "seq block uses clock/reset domain `clk_b`/`rst_b`, but module domain is `clk_a`/`rst_a`",
            "Keep one clock/reset domain per module in the current profile, or split logic from the domain first declared near line 11 into a separate module.",
            15,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn comb_target_diagnostics_json_preserve_assignment_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/comb_output_target.rvl",
            "RVL0401",
            "comb assignment target `y` is an output",
            Some("In the core profile, assign outputs with `drive output = expr;`."),
            6,
        ),
        (
            "examples/invalid/comb_register_target.rvl",
            "RVL0402",
            "comb assignment target `r` is a register",
            Some("Registers must be updated in `seq` with `:=`."),
            9,
        ),
        (
            "examples/invalid/comb_param_target.rvl",
            "RVL0402",
            "comb assignment target `DEPTH` is a parameter",
            Some("Parameters are read-only constants in the current slice."),
            6,
        ),
        (
            "examples/invalid/comb_input_target.rvl",
            "RVL0403",
            "cannot assign to input `a`",
            None,
            6,
        ),
        (
            "examples/invalid/comb_undeclared_target.rvl",
            "RVL0404",
            "comb assignment target `missing` is not declared",
            Some("Declare it with `wire name: type;`."),
            5,
        ),
        (
            "examples/invalid/comb_duplicate_wire_target.rvl",
            "RVL0405",
            "wire `tmp` is assigned more than once",
            None,
            7,
        ),
        (
            "examples/invalid/comb_self_dependency.rvl",
            "RVL0406",
            "comb assignment to `tmp` depends on itself",
            Some(
                "Break the combinational cycle by using a separate input/wire or a registered `seq` update.",
            ),
            6,
        ),
        (
            "examples/invalid/comb_indirect_dependency_cycle.rvl",
            "RVL0406",
            "comb assignment to `a` participates in a combinational dependency cycle",
            Some(
                "Break the combinational cycle by using a separate input/wire or a registered `seq` update.",
            ),
            7,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");

        match expected_hint {
            Some(hint) => assert_eq!(diagnostic["hint"], hint, "fixture: {path}"),
            None => assert_eq!(diagnostic["hint"], Value::Null, "fixture: {path}"),
        }

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn wire_driver_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/comb_partial_assignment.rvl",
            "RVL0407",
            "wire `tmp` has no driver",
            "Assign the wire in `comb { wire = expr; }`, drive it once at module scope, or remove it.",
            3,
        ),
        (
            "examples/invalid/comb_latch_inference.rvl",
            "RVL0407",
            "wire `maybe_y` has no driver",
            "Assign the wire in `comb { wire = expr; }`, drive it once at module scope, or remove it.",
            3,
        ),
        (
            "examples/invalid/comb_multi_driver.rvl",
            "RVL0408",
            "wire `tmp` has multiple drivers",
            "Use either one `comb` assignment or one module-scope `drive` for each wire; previous driver appears near line 6.",
            9,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn missing_ready_valid_drive_json_uses_spanless_diagnostic_shape() {
    let payload = payload_for(workspace_path(
        "examples/invalid/missing_ready_valid_drive.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0703");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "module-owned stream field `out.data` is not driven"
    );
    assert_eq!(
        diagnostic["hint"],
        "Add `drive out.data = <expr>;` at module scope."
    );
    assert_eq!(diagnostic["span"], Value::Null);
}

#[test]
fn bare_ready_valid_stream_rhs_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/bare_ready_valid_stream_rhs.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0704");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "bare stream `in` cannot be used as a scalar expression"
    );
    assert_eq!(
        diagnostic["hint"],
        "Reference an explicit ready/valid field such as `.valid`, `.ready`, or `.data`."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0704 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/bare_ready_valid_stream_rhs.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn duplicate_ready_valid_drive_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/duplicate_ready_valid_drive.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0705");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "stream field `out.valid` is driven more than once"
    );
    assert_eq!(
        diagnostic["hint"],
        "Previous stream field drive appears near line 6."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0705 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/duplicate_ready_valid_drive.rvl"));
    assert_eq!(span["line"], 7);
    assert_eq!(span["column"], 1);
}

#[test]
fn ready_valid_ready_cycle_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/ready_valid_ready_cycle.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0708");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "ready/valid ready dependency cycle detected: a.ready -> b.ready -> a.ready"
    );
    assert_eq!(
        diagnostic["hint"],
        "Break the combinational ready loop with a register, skid buffer, or non-ready condition."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0708 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/ready_valid_ready_cycle.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn bad_sync_memory_json_preserves_declaration_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/bad_sync_memory.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0801");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "memory `ram` depth must be greater than zero"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `sync_mem<T, depth=N, read_latency=1, ports=1>` with N > 0."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0801 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/bad_sync_memory.rvl"));
    assert_eq!(span["line"], 7);
    assert_eq!(span["column"], 1);
}

#[test]
fn sync_memory_operation_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/unknown_sync_memory.rvl",
            "RVL0802",
            "memory `ram` is not declared",
            "Declare the target with `memory name: sync_mem<...>;`.",
            10,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_unknown.rvl",
            "RVL0802",
            "memory `ram` is not declared",
            "Declare the target with `memory name: sync_mem<...>;`.",
            22,
        ),
        (
            "examples/invalid/sync_memory_address_too_narrow.rvl",
            "RVL0803",
            "memory `ram` address width 2 cannot cover depth 16",
            "Use an address type at least `u4`.",
            11,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_address.rvl",
            "RVL0803",
            "memory `ram` address width 2 cannot cover depth 16",
            "Use an address type at least `u4`.",
            23,
        ),
        (
            "examples/invalid/sync_memory_write_data_mismatch.rvl",
            "RVL0804",
            "memory `ram` write data type u16 does not match element type u32",
            "Write data must exactly match the memory element type.",
            12,
        ),
        (
            "examples/invalid/unsupported_seq_match_memory_write_data_mismatch.rvl",
            "RVL0804",
            "memory `ram` write data type u16 does not match element type u32",
            "Write data must exactly match the memory element type.",
            20,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_write_data.rvl",
            "RVL0804",
            "memory `ram` write data type u16 does not match element type u32",
            "Write data must exactly match the memory element type.",
            23,
        ),
        (
            "examples/invalid/sync_memory_write_enable_mismatch.rvl",
            "RVL0805",
            "memory write enable must be bool or one-bit, got type u2",
            "Use a `bit`, `u1`, or `bool` write enable.",
            13,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_enable.rvl",
            "RVL0805",
            "memory write enable must be bool or one-bit, got type u2",
            "Use a `bit`, `u1`, or `bool` write enable.",
            23,
        ),
        (
            "examples/invalid/sync_memory_read_target_error.rvl",
            "RVL0806",
            "memory read target `y` is not a register",
            "Read sync memory data into a declared `reg`.",
            11,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_read_target.rvl",
            "RVL0806",
            "memory read target `y` is not a register",
            "Read sync memory data into a declared `reg`.",
            24,
        ),
        (
            "examples/invalid/duplicate_sync_memory_operation.rvl",
            "RVL0807",
            "memory `ram` has more than one write in the same seq block",
            "Previous write appears near line 12.",
            13,
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_memory_write.rvl",
            "RVL0807",
            "memory `ram` has more than one write in the same seq block",
            "Previous write appears near line 20.",
            21,
        ),
        (
            "examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl",
            "RVL0807",
            "memory `ram` has more than one write in the same seq block",
            "Previous write appears near line 23.",
            24,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code);
        assert_eq!(diagnostic["severity"], "Error");
        assert_eq!(diagnostic["message"], expected_message);
        assert_eq!(diagnostic["hint"], expected_hint);

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn bad_seq_when_condition_json_preserves_span_and_hint() {
    for (path, expected_line) in [
        ("examples/invalid/bad_seq_when_condition.rvl", 10),
        ("examples/invalid/bad_seq_else_if_condition.rvl", 14),
        ("examples/invalid/bad_seq_match_when_condition.rvl", 18),
    ] {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], "RVL0310");
        assert_eq!(diagnostic["severity"], "Error");
        assert_eq!(
            diagnostic["message"],
            "when condition must be bool or one-bit signal, got type u8"
        );
        assert_eq!(
            diagnostic["hint"],
            "Use a bit/bool condition such as `.fire`, a comparison result, or a one-bit signal."
        );

        let span = &diagnostic["span"];
        assert!(span.is_object(), "RVL0310 should include a source span");
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn ready_valid_fire_target_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/unsupported_ready_valid_fire.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0706");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "ready/valid fire helper `out.fire` can only be used as an RHS expression"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `stream.fire` on the RHS, or drive `.valid`, `.ready`, and `.data` explicitly."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0706 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/unsupported_ready_valid_fire.rvl"));
    assert_eq!(span["line"], 8);
    assert_eq!(span["column"], 1);
}

#[test]
fn ready_valid_registered_hold_json_preserves_assignment_span_and_hint() {
    let cases = [
        (
            "examples/invalid/ready_valid_pipeline_data_not_held.rvl",
            "ready/valid output field `out.data` is driven by register `data_reg` without an explicit self-hold branch",
            "Keep `data_reg` on the no-capture/backpressure path, e.g. `data_reg := fire ? <next> : data_reg;`.",
            21,
        ),
        (
            "examples/invalid/ready_valid_pipeline_valid_not_held.rvl",
            "ready/valid output field `out.valid` is driven by register `valid_reg` without an explicit self-hold branch",
            "Keep `valid_reg` on the no-capture/backpressure path, e.g. `valid_reg := fire ? <next> : valid_reg;`.",
            20,
        ),
    ];

    for (path, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], "RVL0707", "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(span.is_object(), "RVL0707 should include a source span");
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn ready_valid_field_diagnostics_json_preserve_assignment_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/unknown_ready_valid_field.rvl",
            "RVL0701",
            "stream field `in.payload` is not declared",
            "Use `.valid`, `.ready`, or `.data` on ready_valid streams.",
            7,
        ),
        (
            "examples/invalid/ready_valid_wrong_direction_drive.rvl",
            "RVL0702",
            "cannot drive input-direction stream field `out.ready`",
            "Drive only module-owned ready/valid fields.",
            6,
        ),
    ];

    for (path, expected_code, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code);
        assert_eq!(diagnostic["severity"], "Error");
        assert_eq!(diagnostic["message"], expected_message);
        assert_eq!(diagnostic["hint"], expected_hint);

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn bad_reg_assignment_json_preserves_source_span() {
    let cases = [
        (
            "examples/invalid/bad_reg_assignment.rvl",
            "`:=` target `y` is not a register",
            "Use `drive` for outputs/wires, and `:=` only for declared registers.",
            9,
        ),
        (
            "examples/invalid/seq_param_assignment.rvl",
            "`:=` target `DEPTH` is a parameter",
            "Parameters are read-only constants in the current slice.",
            8,
        ),
    ];

    for (path, expected_message, expected_hint, expected_line) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], "RVL0303", "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(span.is_object(), "RVL0303 should include a source span");
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn bad_width_helper_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/bad_width_helper.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0601");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "width helper `zext` expects exactly 2 arguments"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `zext(expr, width)`, `sext(expr, width)`, or `trunc(expr, width)` with a positive integer width literal."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0601 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/bad_width_helper.rvl"));
    assert_eq!(span["line"], 7);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_field_access_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/unsupported_field_access.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0603");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "field access `in.ready` is not supported in the current checker slice"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a flat signal name for now; stream field semantics will be enabled in a later ready/valid slice."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0603 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/unsupported_field_access.rvl")
    );
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_field_target_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/unsupported_field_target.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0604");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "field assignment target `in.ready` is not supported in the current checker slice"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a flat signal target for now; stream field ownership will be enabled in a later ready/valid slice."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0604 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/unsupported_field_target.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_method_call_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/unsupported_method_call.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0605");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "method call `ram.read` is not supported in the current checker slice"
    );
    assert_eq!(
        diagnostic["hint"],
        "For memory reads use core syntax `read ram[addr] -> reg;` or statement-level sugar `ram.read(addr) -> reg;`; expression-level method calls are not yet supported."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0605 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/unsupported_method_call.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_call_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/unsupported_call.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0606");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "call `cast` is not supported in the current checker slice"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `zext`, `sext`, or `trunc` for explicit width changes; arbitrary calls and casts are not supported in RHS expressions."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0606 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/unsupported_call.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn raw_rhs_operator_fallback_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/raw_rhs_operator_fallback.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0630");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "unsupported raw RHS expression in assignment to `y`: `a ** b`; parsed expression is not available and would require raw string fallback"
    );
    assert_eq!(
        diagnostic["hint"],
        "Rewrite using supported expression forms (identifiers, literals, arithmetic/shift/bitwise/logical operators, comparisons, ternary, or width helpers). Raw RHS fallback is legacy and will be removed."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0630 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/raw_rhs_operator_fallback.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_assert_property_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/unsupported_assert_property.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0632");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "unsupported raw assertion property expression: `eventually y == 1`; parsed expression is not available"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `assert expr;`, `assert always expr;`, or `assert never expr;` with a supported boolean expression. Complex SVA property sequences are not supported."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0632 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/unsupported_assert_property.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn int_literal_overflow_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path("examples/invalid/int_literal_overflow.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `2` does not fit target `y` of type u1"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the target width or increase the target type width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/int_literal_overflow.rvl"));
    assert_eq!(span["line"], 4);
    assert_eq!(span["column"], 1);
}

#[test]
fn signed_int_literal_overflow_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/signed_int_literal_overflow.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `4'd8` does not fit target `y` of type i4"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the target width or increase the target type width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/signed_int_literal_overflow.rvl"));
    assert_eq!(span["line"], 4);
    assert_eq!(span["column"], 1);
}

#[test]
fn reset_literal_overflow_json_preserves_register_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/reset_literal_overflow.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `2` does not fit reset value for `r` of type u1"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the register width or increase the register type width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/reset_literal_overflow.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn signed_reset_literal_overflow_json_preserves_register_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/signed_reset_literal_overflow.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `128` does not fit reset value for `r` of type i8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the register width or increase the register type width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/signed_reset_literal_overflow.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn identifier_width_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/identifier_width_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0620");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "cannot assign `a` of type u8 to `y` of type u4"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use matching signal types or add an explicit width conversion."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0620 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/identifier_width_mismatch.rvl")
    );
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn helper_operand_type_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/helper_operand_type_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0602");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "width helper `sext` requires signed input, got type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a helper that matches the source signedness or adjust the source type."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0602 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/helper_operand_type_mismatch.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn helper_result_width_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/helper_result_width_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0620");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "cannot assign expression of type u9 to `y` of type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use matching signal types or add an explicit width conversion."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0620 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/helper_result_width_mismatch.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn helper_width_direction_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/helper_width_direction_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0611");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "width helper `zext` target width 4 must be at least as wide as the unsigned input, got input type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use `zext`/`sext` for widening and `trunc` for narrowing."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0611 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/helper_width_direction_mismatch.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn binary_arithmetic_operand_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/binary_arithmetic_operand_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0612");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "binary `+` operands must have matching integer types, got u9 and u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use explicit `zext`/`sext`/`trunc` so both operands have the same signedness and width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0612 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/binary_arithmetic_operand_mismatch.rvl"));
    assert_eq!(span["line"], 8);
    assert_eq!(span["column"], 1);
}

#[test]
fn bitwise_operand_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/bitwise_operand_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0617");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "bitwise `&` operands must have matching integer types, got u8 and u4"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use matching bit/uN/iN operands or explicit width conversion."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0617 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/bitwise_operand_mismatch.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn shift_amount_type_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/shift_amount_type_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0618");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "shift `<<` requires an integer lhs and unsigned integer shift amount, got u8 and i3"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use bit/uN/iN for the shifted value and bit/uN for the shift amount."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0618 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/shift_amount_type_mismatch.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn comparison_operand_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/comparison_operand_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0613");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "comparison `<` operands must have matching integer types, got u8 and u9"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use explicit `zext`/`sext`/`trunc` so both comparison operands have the same signedness and width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0613 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/comparison_operand_mismatch.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn comparison_literal_overflow_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/comparison_literal_overflow.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `256` does not fit comparison operand type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the target width or increase the compared signal width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/comparison_literal_overflow.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn ternary_condition_type_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/ternary_condition_type_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0614");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "ternary condition must be bool or one-bit signal, got type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a bit/bool condition such as a comparison result or one-bit signal."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0614 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/ternary_condition_type_mismatch.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn ternary_branch_type_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/ternary_branch_type_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0615");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "ternary branches must have matching types, got u8 and u9"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use explicit `zext`/`sext`/`trunc` so both ternary branches have the same signedness and width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0615 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/ternary_branch_type_mismatch.rvl"));
    assert_eq!(span["line"], 7);
    assert_eq!(span["column"], 1);
}

#[test]
fn ternary_literal_overflow_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/ternary_literal_overflow.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0610");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "integer literal `256` does not fit ternary branch type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a literal within the branch width or increase the branch type width."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0610 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/ternary_literal_overflow.rvl")
    );
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn boolean_unary_operand_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/boolean_unary_operand_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0616");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "boolean `!` operand must be bool or one-bit signal, got type u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a bool/one-bit signal or compare a wider value before applying `!`."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0616 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/boolean_unary_operand_mismatch.rvl"));
    assert_eq!(span["line"], 5);
    assert_eq!(span["column"], 1);
}

#[test]
fn boolean_binary_operand_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/boolean_binary_operand_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0616");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "boolean `&&` operands must be bool or one-bit signals, got bit and u8"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use bool/one-bit signals or compare wider values before using boolean operators."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0616 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/boolean_binary_operand_mismatch.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn boolean_result_assignment_mismatch_json_preserves_assignment_span_and_hint() {
    let payload = payload_for(workspace_path(
        "examples/invalid/boolean_result_assignment_mismatch.rvl",
    ));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0620");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "cannot assign expression of type bool to `y` of type bit"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use matching signal types or add an explicit width conversion."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0620 should include a source span");
    assert!(normalized_path(&span["file"])
        .ends_with("examples/invalid/boolean_result_assignment_mismatch.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn undeclared_rhs_symbol_json_preserves_assignment_span() {
    let fixed_cases = [
        ("examples/invalid/undeclared_rhs_symbol.rvl", 4),
        ("examples/invalid/comb_undeclared_rhs_symbol.rvl", 6),
        ("examples/invalid/seq_undeclared_rhs_symbol.rvl", 8),
    ];

    for (path, expected_line) in fixed_cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], "RVL0501");
        assert_eq!(
            diagnostic["message"],
            "expression references undeclared symbol `missing`"
        );
        assert_eq!(
            diagnostic["hint"],
            "Declare `missing` or replace it with a declared signal."
        );

        let span = &diagnostic["span"];
        assert!(span.is_object(), "RVL0501 should include a source span");
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn expected_module_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/expected_module.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0001");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "expected `module Name {` before any module items"
    );
    assert_eq!(diagnostic["hint"], "Start the file with `module Name {`.");

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0001 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/expected_module.rvl"));
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn forward_param_reference_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/forward_param_reference.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "unsupported parameter constant expression at line 2: param DEPTH: u32 = BASE + 1;"
    );
    assert_eq!(
        diagnostic["hint"],
        "Parameter values may use decimal, 0b/0x, or sized based integer literals, earlier parameters, +, -, *, /, %, log2ceil, or clog2; forward references, negative signed literals, and division by zero are not supported."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/forward_param_reference.rvl")
    );
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn circular_param_reference_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/circular_param_reference.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "circular parameter constant expression at line 2: parameter `DEPTH` references itself in `param DEPTH: u32 = DEPTH + 1;`"
    );
    assert_eq!(
        diagnostic["hint"],
        "Parameter constant expressions cannot reference themselves; split the expression into earlier acyclic parameters."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/circular_param_reference.rvl")
    );
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn unknown_param_memory_depth_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/unknown_param_memory_depth.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "unknown parameter reference at line 8: parameter `DEPTH` is not declared before `memory ram: sync_mem<u8, depth=DEPTH, read_latency=1, ports=1>;`"
    );
    assert_eq!(
        diagnostic["hint"],
        "Declare the parameter earlier in the module or replace the reference with a supported constant."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/unknown_param_memory_depth.rvl")
    );
    assert_eq!(span["line"], 8);
    assert_eq!(span["column"], 1);
}

#[test]
fn param_expression_overflow_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/param_expression_overflow.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "parameter constant expression overflows at line 2: param DEPTH: u32 = 4294967295 + 1;"
    );
    assert_eq!(
        diagnostic["hint"],
        "Keep parameter constant expressions within the current unsigned 32-bit range."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(
        normalized_path(&span["file"]).ends_with("examples/invalid/param_expression_overflow.rvl")
    );
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn param_divide_by_zero_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/param_divide_by_zero.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "unsupported parameter constant expression at line 2: param DEPTH: u32 = 8 / 0;"
    );
    assert_eq!(
        diagnostic["hint"],
        "Parameter values may use decimal, 0b/0x, or sized based integer literals, earlier parameters, +, -, *, /, %, log2ceil, or clog2; forward references, negative signed literals, and division by zero are not supported."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/param_divide_by_zero.rvl"));
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn param_bad_vector_width_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/param_bad_vector_width.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0011");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "invalid parameterized type width at line 3: parameter `WIDTH` has width value 0 in `input a: uWIDTH;`"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use a previously declared parameter with a positive width value."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0011 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/param_bad_vector_width.rvl"));
    assert_eq!(span["line"], 3);
    assert_eq!(span["column"], 1);
}

#[test]
fn unterminated_seq_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/unterminated_seq.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0003");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["message"], "unterminated seq block");
    assert_eq!(
        diagnostic["hint"],
        "Close the current `seq` block with `}`."
    );
    assert_eq!(diagnostic["span"], Value::Null);
}

#[test]
fn seq_match_semantic_diagnostics_json_preserve_spans_and_hints() {
    let cases = [
        (
            "examples/invalid/unsupported_seq_match_bad_subject.rvl",
            "RVL0311",
            10,
            "match subject `state` must be an enum register, got input of type u2",
            "Declare the subject with `reg state: State reset Variant;`.",
        ),
        (
            "examples/invalid/unsupported_seq_match_unknown_label.rvl",
            "RVL0312",
            15,
            "match case label `Done` is not a variant of enum `State`",
            "Use one of: Idle, Busy; or `default`.",
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_label.rvl",
            "RVL0313",
            18,
            "duplicate match case label `Idle`",
            "Previous `Idle` case appears near line 15.",
        ),
        (
            "examples/invalid/unsupported_seq_match_non_exhaustive.rvl",
            "RVL0314",
            14,
            "sequential `match` on `state` is not exhaustive; missing case: Busy",
            "Add the missing case labels or a `default` branch.",
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_assignment.rvl",
            "RVL0305",
            17,
            "register `state` is assigned more than once in the same seq block",
            "Keep one assignment per register in a single match branch.",
        ),
    ];

    for (path, expected_code, expected_line, expected_message, expected_hint) in cases {
        let payload = payload_for_relative(path);

        assert_check_payload_contract(&payload, false);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn unsupported_seq_control_blocks_report_parse_diagnostics() {
    let cases = [
        (
            "examples/invalid/unsupported_seq_when_else.rvl",
            "RVL0006",
            9,
            "unsupported sequential `else` form at line 9: else {",
            "Place `else { ... }` or `else if ... { ... }` immediately after a supported sequential `when` block.",
        ),
        (
            "examples/invalid/unsupported_seq_else_if_missing_condition.rvl",
            "RVL0006",
            13,
            "unsupported sequential `else` form at line 13: else if {",
            "Place `else { ... }` or `else if ... { ... }` immediately after a supported sequential `when` block.",
        ),
        (
            "examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl",
            "RVL0006",
            12,
            "unsupported sequential `else` form at line 12: } else if {",
            "Place `else { ... }` or `else if ... { ... }` immediately after a supported sequential `when` block.",
        ),
        (
            "examples/invalid/unsupported_seq_match.rvl",
            "RVL0007",
            11,
            "sequential `match` block is not supported at line 11: 0 { r := 0; }",
            "Keep FSM and match-style control flow as design targets until parser/checker/emitter support exists.",
        ),
        (
            "examples/invalid/unsupported_seq_match_missing_brace.rvl",
            "RVL0007",
            10,
            "sequential `match` block is not supported at line 10: match state",
            "Keep FSM and match-style control flow as design targets until parser/checker/emitter support exists.",
        ),
    ];

    for (path, expected_code, expected_line, expected_message, expected_hint) in cases {
        let payload = payload_for_relative(path);

        assert_parse_payload_contract(&payload);
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(diagnostic["code"], expected_code, "fixture: {path}");
        assert_eq!(diagnostic["severity"], "Error", "fixture: {path}");
        assert_eq!(diagnostic["message"], expected_message, "fixture: {path}");
        assert_eq!(diagnostic["hint"], expected_hint, "fixture: {path}");

        let span = &diagnostic["span"];
        assert!(
            span.is_object(),
            "{expected_code} should include a source span"
        );
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn unsupported_memory_method_statement_reports_parse_diagnostic() {
    let path = "examples/invalid/unsupported_memory_method_statement.rvl";
    let payload = payload_for_relative(path);

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0010");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "memory method-call statements are not supported at line 12: ram.read(addr);"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use core-style `write memory[addr] := data when enable;` or `read memory[addr] -> reg;` inside `seq`."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0010 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with(path));
    assert_eq!(span["line"], 12);
    assert_eq!(span["column"], 1);
}

#[test]
fn unsupported_future_state_syntax_reports_parse_diagnostics() {
    let path = "examples/invalid/unsupported_enum_decl.rvl";
    let payload = payload_for_relative(path);

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0008");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "enum declarations are not supported at line 2: enum State {"
    );
    assert_eq!(
        diagnostic["hint"],
        "Keep enum/state declarations as match/FSM design targets until parser/checker/emitter support exists."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0008 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with(path));
    assert_eq!(span["line"], 2);
    assert_eq!(span["column"], 1);
}

#[test]
fn unterminated_enum_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/unterminated_enum_decl.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0009");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["message"], "unterminated enum block");
    assert_eq!(
        diagnostic["hint"],
        "Close the current `enum` block with `}`."
    );
    assert_eq!(diagnostic["span"], Value::Null);
}

#[test]
fn unterminated_module_json_reports_parse_phase_diagnostic() {
    let payload = payload_for_relative("examples/invalid/unterminated_module.rvl");

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0004");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["message"], "unterminated module");
    assert_eq!(diagnostic["hint"], "Close the module with `}`.");
    assert_eq!(diagnostic["span"], Value::Null);
}

#[test]
fn checker_json_covers_current_code_taxonomy() {
    let cases = [
        ("examples/invalid/duplicate_symbol.rvl", "RVL0101"),
        ("examples/invalid/empty_reset.rvl", "RVL0102"),
        ("examples/invalid/unknown_enum_reg_type.rvl", "RVL0103"),
        ("examples/invalid/bad_enum_reset_variant.rvl", "RVL0104"),
        (
            "examples/invalid/bad_enum_assignment_variant.rvl",
            "RVL0105",
        ),
        ("examples/invalid/missing_drive.rvl", "RVL0201"),
        ("examples/invalid/drive_input.rvl", "RVL0202"),
        ("examples/invalid/duplicate_drive.rvl", "RVL0203"),
        ("examples/invalid/drive_register.rvl", "RVL0204"),
        ("examples/invalid/drive_undeclared.rvl", "RVL0205"),
        ("examples/invalid/bad_clock_type.rvl", "RVL0301"),
        ("examples/invalid/missing_clock.rvl", "RVL0302"),
        ("examples/invalid/bad_reg_assignment.rvl", "RVL0303"),
        ("examples/invalid/seq_undeclared_target.rvl", "RVL0304"),
        ("examples/invalid/duplicate_seq_assignment.rvl", "RVL0305"),
        ("examples/invalid/multi_seq_assignment.rvl", "RVL0306"),
        ("examples/invalid/bad_reset_type.rvl", "RVL0307"),
        ("examples/invalid/missing_reset.rvl", "RVL0308"),
        ("examples/invalid/bad_clock_domain.rvl", "RVL0309"),
        ("examples/invalid/bad_seq_when_condition.rvl", "RVL0310"),
        ("examples/invalid/bad_seq_else_if_condition.rvl", "RVL0310"),
        (
            "examples/invalid/bad_seq_match_when_condition.rvl",
            "RVL0310",
        ),
        (
            "examples/invalid/unsupported_seq_match_bad_subject.rvl",
            "RVL0311",
        ),
        (
            "examples/invalid/unsupported_seq_match_unknown_label.rvl",
            "RVL0312",
        ),
        (
            "examples/invalid/unsupported_seq_match_duplicate_label.rvl",
            "RVL0313",
        ),
        (
            "examples/invalid/unsupported_seq_match_non_exhaustive.rvl",
            "RVL0314",
        ),
        ("examples/invalid/comb_output_target.rvl", "RVL0401"),
        ("examples/invalid/comb_register_target.rvl", "RVL0402"),
        ("examples/invalid/comb_input_target.rvl", "RVL0403"),
        ("examples/invalid/comb_undeclared_target.rvl", "RVL0404"),
        ("examples/invalid/comb_duplicate_wire_target.rvl", "RVL0405"),
        ("examples/invalid/comb_self_dependency.rvl", "RVL0406"),
        (
            "examples/invalid/comb_indirect_dependency_cycle.rvl",
            "RVL0406",
        ),
        ("examples/invalid/comb_partial_assignment.rvl", "RVL0407"),
        ("examples/invalid/comb_latch_inference.rvl", "RVL0407"),
        ("examples/invalid/comb_multi_driver.rvl", "RVL0408"),
        ("examples/invalid/undeclared_rhs_symbol.rvl", "RVL0501"),
        ("examples/invalid/bad_width_helper.rvl", "RVL0601"),
        (
            "examples/invalid/helper_operand_type_mismatch.rvl",
            "RVL0602",
        ),
        ("examples/invalid/unsupported_field_access.rvl", "RVL0603"),
        ("examples/invalid/unsupported_field_target.rvl", "RVL0604"),
        ("examples/invalid/unsupported_method_call.rvl", "RVL0605"),
        ("examples/invalid/unsupported_call.rvl", "RVL0606"),
        (
            "examples/invalid/unsupported_assert_property.rvl",
            "RVL0632",
        ),
        ("examples/invalid/int_literal_overflow.rvl", "RVL0610"),
        (
            "examples/invalid/signed_int_literal_overflow.rvl",
            "RVL0610",
        ),
        ("examples/invalid/reset_literal_overflow.rvl", "RVL0610"),
        (
            "examples/invalid/signed_reset_literal_overflow.rvl",
            "RVL0610",
        ),
        (
            "examples/invalid/comparison_literal_overflow.rvl",
            "RVL0610",
        ),
        ("examples/invalid/ternary_literal_overflow.rvl", "RVL0610"),
        (
            "examples/invalid/helper_width_direction_mismatch.rvl",
            "RVL0611",
        ),
        (
            "examples/invalid/binary_arithmetic_operand_mismatch.rvl",
            "RVL0612",
        ),
        (
            "examples/invalid/comparison_operand_mismatch.rvl",
            "RVL0613",
        ),
        (
            "examples/invalid/ternary_condition_type_mismatch.rvl",
            "RVL0614",
        ),
        (
            "examples/invalid/ternary_branch_type_mismatch.rvl",
            "RVL0615",
        ),
        (
            "examples/invalid/boolean_binary_operand_mismatch.rvl",
            "RVL0616",
        ),
        ("examples/invalid/bitwise_operand_mismatch.rvl", "RVL0617"),
        ("examples/invalid/shift_amount_type_mismatch.rvl", "RVL0618"),
        ("examples/invalid/identifier_width_mismatch.rvl", "RVL0620"),
        (
            "examples/invalid/helper_result_width_mismatch.rvl",
            "RVL0620",
        ),
        (
            "examples/invalid/boolean_result_assignment_mismatch.rvl",
            "RVL0620",
        ),
        ("examples/invalid/raw_rhs_operator_fallback.rvl", "RVL0630"),
        ("examples/invalid/unknown_ready_valid_field.rvl", "RVL0701"),
        (
            "examples/invalid/ready_valid_wrong_direction_drive.rvl",
            "RVL0702",
        ),
        ("examples/invalid/missing_ready_valid_drive.rvl", "RVL0703"),
        (
            "examples/invalid/bare_ready_valid_stream_rhs.rvl",
            "RVL0704",
        ),
        (
            "examples/invalid/duplicate_ready_valid_drive.rvl",
            "RVL0705",
        ),
        (
            "examples/invalid/unsupported_ready_valid_fire.rvl",
            "RVL0706",
        ),
        (
            "examples/invalid/ready_valid_pipeline_data_not_held.rvl",
            "RVL0707",
        ),
        ("examples/invalid/ready_valid_ready_cycle.rvl", "RVL0708"),
        ("examples/invalid/bad_sync_memory.rvl", "RVL0801"),
        ("examples/invalid/unknown_sync_memory.rvl", "RVL0802"),
        (
            "examples/invalid/bad_seq_match_guarded_memory_unknown.rvl",
            "RVL0802",
        ),
        (
            "examples/invalid/sync_memory_address_too_narrow.rvl",
            "RVL0803",
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_address.rvl",
            "RVL0803",
        ),
        (
            "examples/invalid/sync_memory_write_data_mismatch.rvl",
            "RVL0804",
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_write_data.rvl",
            "RVL0804",
        ),
        (
            "examples/invalid/sync_memory_write_enable_mismatch.rvl",
            "RVL0805",
        ),
        (
            "examples/invalid/sync_memory_read_target_error.rvl",
            "RVL0806",
        ),
        (
            "examples/invalid/bad_seq_match_guarded_memory_read_target.rvl",
            "RVL0806",
        ),
        (
            "examples/invalid/duplicate_sync_memory_operation.rvl",
            "RVL0807",
        ),
        ("examples/invalid/fifo_bad_full_condition.rvl", "RVL0810"),
        ("examples/invalid/fifo_bad_empty_condition.rvl", "RVL0810"),
        (
            "examples/invalid/fifo_push_missing_memory_write.rvl",
            "RVL0810",
        ),
        (
            "examples/invalid/fifo_pop_missing_rptr_advance.rvl",
            "RVL0810",
        ),
        (
            "examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl",
            "RVL0807",
        ),
        (
            "examples/invalid/instance_missing_connection.rvl",
            "RVL0903",
        ),
        (
            "examples/invalid/instance_direction_mismatch.rvl",
            "RVL0906",
        ),
        ("examples/invalid/instance_type_mismatch.rvl", "RVL0907"),
        (
            "examples/invalid/instance_param_type_mismatch.rvl",
            "RVL0909",
        ),
    ];

    for (path, expected_code) in cases {
        let payload = payload_for(workspace_path(path));

        assert_check_payload_contract(&payload, false);
        let codes = diagnostic_codes(&payload);
        assert!(
            codes.iter().any(|code| code == expected_code),
            "fixture `{path}` should include {expected_code}, got {codes:?}"
        );
    }
}
