use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;

fn workspace_path(path: impl AsRef<Path>) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join(path)
}

fn workspace_root() -> PathBuf {
    workspace_path("")
}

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

fn write_temp_ravel_file(stem: &str, source: &str) -> PathBuf {
    let suffix = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock should be after Unix epoch")
        .as_nanos();
    let path = std::env::temp_dir().join(format!("ravel-cli-{stem}-{suffix}.rvl"));
    std::fs::write(&path, source).expect("temporary RavelHDL fixture should be written");
    path
}

#[test]
fn check_json_ok_payload_has_empty_diagnostics() {
    let payload = payload_for(workspace_path("examples/counter.rvl"));

    assert_check_payload_contract(&payload, true);
    assert_eq!(payload["diagnostics"].as_array().unwrap().len(), 0);
}

#[test]
fn check_json_matches_golden_payloads() {
    let cases = [
        (
            "examples/counter.rvl",
            include_str!("../../../tests/golden/check_counter.json"),
        ),
        (
            "examples/ready_valid_pass.rvl",
            include_str!("../../../tests/golden/check_ready_valid_pass.json"),
        ),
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
            "examples/invalid/missing_clock.rvl",
            include_str!("../../../tests/golden/check_missing_clock.json"),
        ),
        (
            "examples/invalid/bad_reg_assignment.rvl",
            include_str!("../../../tests/golden/check_bad_reg_assignment.json"),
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
            "examples/invalid/comb_input_target.rvl",
            include_str!("../../../tests/golden/check_comb_input_target.json"),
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
            "examples/invalid/bad_seq_when_condition.rvl",
            include_str!("../../../tests/golden/check_bad_seq_when_condition.json"),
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
            "examples/invalid/unsupported_method_call.rvl",
            include_str!("../../../tests/golden/check_unsupported_method_call.json"),
        ),
        (
            "examples/invalid/unsupported_nested_seq_when.rvl",
            include_str!(
                "../../../tests/golden/check_unsupported_nested_seq_when_parse_error.json"
            ),
        ),
        (
            "examples/invalid/unsupported_seq_match.rvl",
            include_str!("../../../tests/golden/check_unsupported_seq_match_parse_error.json"),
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
            "examples/invalid/unsupported_ready_valid_fire.rvl",
            include_str!("../../../tests/golden/check_unsupported_ready_valid_fire.json"),
        ),
        (
            "examples/fsm_arbiter.rvl",
            include_str!("../../../tests/golden/check_fsm_arbiter_parse_error.json"),
        ),
        (
            "examples/invalid/expected_module.rvl",
            include_str!("../../../tests/golden/check_expected_module_parse_error.json"),
        ),
        (
            "examples/memory_accumulator.rvl",
            include_str!("../../../tests/golden/check_memory_accumulator_check_error.json"),
        ),
        (
            "examples/ready_valid_pipeline.rvl",
            include_str!("../../../tests/golden/check_ready_valid_parse_error.json"),
        ),
        (
            "examples/sync_fifo.rvl",
            include_str!("../../../tests/golden/check_sync_fifo_parse_error.json"),
        ),
        (
            "examples/invalid/unterminated_seq.rvl",
            include_str!("../../../tests/golden/check_unterminated_seq_parse_error.json"),
        ),
        (
            "examples/invalid/unterminated_module.rvl",
            include_str!("../../../tests/golden/check_unterminated_module_parse_error.json"),
        ),
    ];

    for (path, golden) in cases {
        let actual = payload_for_relative(path);
        let expected: Value = serde_json::from_str(golden).expect("golden JSON should parse");
        assert_eq!(actual, expected, "golden mismatch for {path}");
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
            "examples/invalid/sync_memory_address_too_narrow.rvl",
            "RVL0803",
            "memory `ram` address width 2 cannot cover depth 16",
            "Use an address type at least `u4`.",
            11,
        ),
        (
            "examples/invalid/sync_memory_write_data_mismatch.rvl",
            "RVL0804",
            "memory `ram` write data type u16 does not match element type u32",
            "Write data must exactly match the memory element type.",
            12,
        ),
        (
            "examples/invalid/sync_memory_write_enable_mismatch.rvl",
            "RVL0805",
            "memory write enable must be bool or one-bit, got type u2",
            "Use a `bit`, `u1`, or `bool` write enable.",
            13,
        ),
        (
            "examples/invalid/sync_memory_read_target_error.rvl",
            "RVL0806",
            "memory read target `y` is not a register",
            "Read sync memory data into a declared `reg`.",
            11,
        ),
        (
            "examples/invalid/duplicate_sync_memory_operation.rvl",
            "RVL0807",
            "memory `ram` has more than one write in the same seq block",
            "Previous write appears near line 12.",
            13,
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
    let payload = payload_for(workspace_path(
        "examples/invalid/bad_seq_when_condition.rvl",
    ));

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
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/bad_seq_when_condition.rvl"));
    assert_eq!(span["line"], 10);
    assert_eq!(span["column"], 1);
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
    let payload = payload_for(workspace_path("examples/invalid/bad_reg_assignment.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0303");
    assert_eq!(diagnostic["severity"], "Error");

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0303 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/invalid/bad_reg_assignment.rvl"));
    assert_eq!(span["line"], 9);
    assert_eq!(span["column"], 1);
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
        "Use a flat signal expression for now; memory method semantics will be enabled in a later sync-memory slice."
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
fn advanced_design_target_examples_report_unsupported_diagnostics() {
    let cases = [
        (
            "examples/fsm_arbiter.rvl",
            "parse",
            "RVL0002",
            12,
            "could not parse line 12: state := state == Idle  ? (req0 ? Grant0 : (req1 ? Grant1 : Idle)) :",
            "Use the current module/port/stream/reg/seq/drive subset.",
        ),
        (
            "examples/ready_valid_pipeline.rvl",
            "parse",
            "RVL0002",
            9,
            "could not parse line 9: pipeline latency 2 initiation 1 {",
            "Use the current module/port/stream/reg/seq/drive subset.",
        ),
        (
            "examples/sync_fifo.rvl",
            "parse",
            "RVL0002",
            9,
            "could not parse line 9: param DEPTH: u32 = 16;",
            "Use the current module/port/stream/reg/seq/drive subset.",
        ),
        (
            "examples/memory_accumulator.rvl",
            "check",
            "RVL0605",
            19,
            "method call `ram.read` is not supported in the current checker slice",
            "Use a flat signal expression for now; memory method semantics will be enabled in a later sync-memory slice.",
        ),
    ];

    for (path, expected_phase, expected_code, expected_line, expected_message, expected_hint) in
        cases
    {
        let payload = payload_for(workspace_path(path));

        if expected_phase == "parse" {
            assert_parse_payload_contract(&payload);
        } else {
            assert_check_payload_contract(&payload, false);
        }
        let diagnostic = &payload["diagnostics"][0];
        assert_eq!(payload["phase"], expected_phase, "advanced example: {path}");
        assert_eq!(
            diagnostic["code"], expected_code,
            "advanced example: {path}"
        );
        assert_eq!(diagnostic["severity"], "Error", "advanced example: {path}");
        assert_eq!(
            diagnostic["message"], expected_message,
            "advanced example: {path}"
        );
        assert_eq!(
            diagnostic["hint"], expected_hint,
            "advanced example: {path}"
        );

        let span = &diagnostic["span"];
        assert!(span.is_object(), "RVL0002 should include a source span");
        assert!(normalized_path(&span["file"]).ends_with(path));
        assert_eq!(span["line"], expected_line);
        assert_eq!(span["column"], 1);
    }
}

#[test]
fn unsupported_seq_control_blocks_report_parse_diagnostics() {
    let cases = [
        (
            "examples/invalid/unsupported_nested_seq_when.rvl",
            "RVL0005",
            12,
            "nested sequential `when` block is not supported at line 12: when en {",
            "Keep `seq` guards one level deep; combine conditions with `&&` when the expression is supported.",
        ),
        (
            "examples/invalid/unsupported_seq_when_else.rvl",
            "RVL0006",
            13,
            "sequential `when` else branch is not supported at line 13: else {",
            "Use a single supported `when` guard or a supported ternary assignment expression; do not generate `else` blocks yet.",
        ),
        (
            "examples/invalid/unsupported_seq_match.rvl",
            "RVL0007",
            10,
            "sequential `match` block is not supported at line 10: match state {",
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
        (
            "duplicate-symbol",
            "RVL0101",
            r#"
module DuplicateSymbol {
  input a: bit;
  output a: bit;
  drive a = 0;
}
"#,
        ),
        (
            "empty-register-reset",
            "RVL0102",
            r#"
module EmptyRegisterReset {
  output y: u1;
  reg r: u1 reset ;
  drive y = r;
}
"#,
        ),
        (
            "missing-output-drive",
            "RVL0201",
            r#"
module MissingOutputDrive {
  output y: u1;
}
"#,
        ),
        (
            "drive-input",
            "RVL0202",
            r#"
module DriveInput {
  input a: u1;
  output y: u1;
  drive a = 0;
  drive y = a;
}
"#,
        ),
        (
            "duplicate-drive",
            "RVL0203",
            r#"
module DuplicateDrive {
  output y: u1;
  drive y = 0;
  drive y = 1;
}
"#,
        ),
        (
            "drive-register",
            "RVL0204",
            r#"
module DriveRegister {
  output y: u1;
  reg r: u1 reset 0;
  drive r = 0;
  drive y = r;
}
"#,
        ),
        (
            "drive-undeclared",
            "RVL0205",
            r#"
module DriveUndeclared {
  output y: u1;
  drive missing = 0;
  drive y = 0;
}
"#,
        ),
        (
            "bad-clock-type",
            "RVL0301",
            r#"
module BadClockType {
  input clk: bit;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
  }
  drive y = r;
}
"#,
        ),
        (
            "missing-clock",
            "RVL0302",
            r#"
module MissingClock {
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
  }
  drive y = r;
}
"#,
        ),
        (
            "seq-output-target",
            "RVL0303",
            r#"
module SeqOutputTarget {
  input clk: clock;
  input rst: reset;
  output y: u1;
  seq on rising(clk) reset rst {
    y := 0;
  }
  drive y = 0;
}
"#,
        ),
        (
            "seq-undeclared-target",
            "RVL0304",
            r#"
module SeqUndeclaredTarget {
  input clk: clock;
  input rst: reset;
  output y: u1;
  seq on rising(clk) reset rst {
    missing := 0;
  }
  drive y = 0;
}
"#,
        ),
        (
            "duplicate-seq-assignment",
            "RVL0305",
            r#"
module DuplicateSeqAssignment {
  input clk: clock;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
    r := 0;
  }
  drive y = r;
}
"#,
        ),
        (
            "multi-seq-assignment",
            "RVL0306",
            r#"
module MultiSeqAssignment {
  input clk: clock;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
  }
  seq on rising(clk) reset rst {
    r := 0;
  }
  drive y = r;
}
"#,
        ),
        (
            "bad-reset-type",
            "RVL0307",
            r#"
module BadResetType {
  input clk: clock;
  input rst: bit;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
  }
  drive y = r;
}
"#,
        ),
        (
            "missing-reset",
            "RVL0308",
            r#"
module MissingReset {
  input clk: clock;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := r;
  }
  drive y = r;
}
"#,
        ),
        (
            "bad-seq-when-condition",
            "RVL0310",
            r#"
module BadSeqWhenCondition {
  input clk: clock;
  input rst: reset;
  input cond: u8;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    when cond {
      r := 1;
    }
  }
  drive y = r;
}
"#,
        ),
        (
            "comb-output-target",
            "RVL0401",
            r#"
module CombOutputTarget {
  output y: u1;
  comb {
    y = 0;
  }
  drive y = 0;
}
"#,
        ),
        (
            "comb-register-target",
            "RVL0402",
            r#"
module CombRegisterTarget {
  output y: u1;
  reg r: u1 reset 0;
  comb {
    r = 0;
  }
  drive y = r;
}
"#,
        ),
        (
            "comb-input-target",
            "RVL0403",
            r#"
module CombInputTarget {
  input a: u1;
  output y: u1;
  comb {
    a = 0;
  }
  drive y = a;
}
"#,
        ),
        (
            "comb-undeclared-target",
            "RVL0404",
            r#"
module CombUndeclaredTarget {
  output y: u1;
  comb {
    missing = 0;
  }
  drive y = 0;
}
"#,
        ),
        (
            "comb-duplicate-wire-target",
            "RVL0405",
            r#"
module CombDuplicateWireTarget {
  output y: u1;
  wire tmp: u1;
  comb {
    tmp = 0;
    tmp = 1;
  }
  drive y = tmp;
}
"#,
        ),
        (
            "rhs-undeclared-symbol",
            "RVL0501",
            r#"
module RhsUndeclaredSymbol {
  output y: u1;
  drive y = missing;
}
"#,
        ),
        (
            "bad-width-helper-shape",
            "RVL0601",
            r#"
module BadWidthHelperShape {
  input a: u8;
  output y: u9;
  drive y = zext(a);
}
"#,
        ),
        (
            "unsupported-field-access",
            "RVL0603",
            r#"
module UnsupportedFieldAccess {
  input in: bit;
  output y: bit;
  drive y = in.ready;
}
"#,
        ),
        (
            "unsupported-field-target",
            "RVL0604",
            r#"
module UnsupportedFieldTarget {
  input in: bit;
  output y: bit;
  drive y = in;
  drive in.ready = y;
}
"#,
        ),
        (
            "unsupported-method-call",
            "RVL0605",
            r#"
module UnsupportedMethodCall {
  input ram: u8;
  input addr: u4;
  output y: u8;
  drive y = ram.read(addr);
}
"#,
        ),
        (
            "unknown-ready-valid-field",
            "RVL0701",
            r#"
module UnknownReadyValidField {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.payload;
}
"#,
        ),
        (
            "ready-valid-wrong-direction-drive",
            "RVL0702",
            r#"
module ReadyValidWrongDirectionDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.ready = in.valid;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
"#,
        ),
        (
            "missing-ready-valid-field-drive",
            "RVL0703",
            r#"
module MissingReadyValidFieldDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.valid = in.valid;
}
"#,
        ),
        (
            "bare-ready-valid-stream-rhs",
            "RVL0704",
            r#"
module BareReadyValidStreamRhs {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.valid = in;
  drive out.data = in.data;
}
"#,
        ),
        (
            "duplicate-ready-valid-field-drive",
            "RVL0705",
            r#"
module DuplicateReadyValidFieldDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
"#,
        ),
        (
            "unsupported-ready-valid-fire-target",
            "RVL0706",
            r#"
module UnsupportedReadyValidFire {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.data;
  drive out.fire = in.valid;
}
"#,
        ),
        (
            "bad-sync-memory-parameter",
            "RVL0801",
            r#"
module BadSyncMemoryParameter {
  input clk: clock;
  input rst: reset;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=0, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    read ram[0] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "unknown-sync-memory",
            "RVL0802",
            r#"
module UnknownSyncMemory {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u32;
  reg rdata: u32 reset 0;
  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "sync-memory-address-too-narrow",
            "RVL0803",
            r#"
module SyncMemoryAddressTooNarrow {
  input clk: clock;
  input rst: reset;
  input addr: u2;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "sync-memory-write-data-mismatch",
            "RVL0804",
            r#"
module SyncMemoryWriteDataMismatch {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u16;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    write ram[addr] := wdata;
    read ram[addr] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "sync-memory-write-enable-mismatch",
            "RVL0805",
            r#"
module SyncMemoryWriteEnableMismatch {
  input clk: clock;
  input rst: reset;
  input wen: u2;
  input addr: u4;
  input wdata: u32;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    write ram[addr] := wdata when wen;
    read ram[addr] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "sync-memory-read-target-error",
            "RVL0806",
            r#"
module SyncMemoryReadTargetError {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    read ram[addr] -> y;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "duplicate-sync-memory-operation",
            "RVL0807",
            r#"
module DuplicateSyncMemoryOperation {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u32;
  output y: u32;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;
  seq on rising(clk) reset rst {
    write ram[addr] := wdata;
    write ram[addr] := wdata;
    read ram[addr] -> rdata;
  }
  drive y = rdata;
}
"#,
        ),
        (
            "int-literal-overflow",
            "RVL0610",
            r#"
module IntLiteralOverflow {
  output y: u1;
  drive y = 2;
}
"#,
        ),
        (
            "reset-literal-overflow",
            "RVL0610",
            r#"
module ResetLiteralOverflow {
  input clk: clock;
  input rst: reset;
  output y: bit;
  reg r: u1 reset 2;
  seq on rising(clk) reset rst {
    r := 0;
  }
  drive y = r;
}
"#,
        ),
        (
            "signed-reset-literal-overflow",
            "RVL0610",
            r#"
module SignedResetLiteralOverflow {
  input clk: clock;
  input rst: reset;
  output y: i8;
  reg r: i8 reset 128;
  seq on rising(clk) reset rst {
    r := r;
  }
  drive y = r;
}
"#,
        ),
        (
            "comparison-literal-overflow",
            "RVL0610",
            r#"
module ComparisonLiteralOverflow {
  input a: u8;
  output y: bit;
  drive y = a < 256;
}
"#,
        ),
        (
            "ternary-literal-overflow",
            "RVL0610",
            r#"
module TernaryLiteralOverflow {
  input cond: bit;
  input a: u8;
  output y: u8;
  drive y = cond ? 256 : a;
}
"#,
        ),
        (
            "identifier-width-mismatch",
            "RVL0620",
            r#"
module IdentifierWidthMismatch {
  input a: u8;
  output y: u4;
  drive y = a;
}
"#,
        ),
        (
            "helper-operand-type-mismatch",
            "RVL0602",
            r#"
module HelperOperandTypeMismatch {
  input a: u8;
  output y: i9;
  drive y = sext(a, 9);
}
"#,
        ),
        (
            "helper-result-width-mismatch",
            "RVL0620",
            r#"
module HelperResultWidthMismatch {
  input a: u8;
  output y: u8;
  drive y = zext(a, 9);
}
"#,
        ),
        (
            "helper-width-direction-mismatch",
            "RVL0611",
            r#"
module HelperWidthDirectionMismatch {
  input a: u8;
  output y: u4;
  drive y = zext(a, 4);
}
"#,
        ),
        (
            "binary-arithmetic-operand-mismatch",
            "RVL0612",
            r#"
module BinaryArithmeticOperandMismatch {
  input a: u8;
  input b: u8;
  output y: u9;
  wire sum: u9;
  comb {
    sum = zext(a, 9) + zext(b, 8);
  }
  drive y = sum;
}
"#,
        ),
        (
            "comparison-operand-mismatch",
            "RVL0613",
            r#"
module ComparisonOperandMismatch {
  input a: u8;
  input b: u9;
  output y: bit;
  drive y = a < b;
}
"#,
        ),
        (
            "ternary-condition-type-mismatch",
            "RVL0614",
            r#"
module TernaryConditionMismatch {
  input cond: u8;
  input a: u8;
  output y: u8;
  drive y = cond ? a : a;
}
"#,
        ),
        (
            "ternary-branch-type-mismatch",
            "RVL0615",
            r#"
module TernaryBranchMismatch {
  input cond: bit;
  input a: u8;
  input b: u9;
  output y: u8;
  drive y = cond ? a : b;
}
"#,
        ),
        (
            "boolean-operator-operand-mismatch",
            "RVL0616",
            r#"
module BooleanOperatorOperandMismatch {
  input a: bit;
  input b: u8;
  output y: bool;
  drive y = a && b;
}
"#,
        ),
    ];

    for (name, expected_code, source) in cases {
        let fixture = write_temp_ravel_file(name, source);
        let payload = payload_for(&fixture);
        let _ = std::fs::remove_file(&fixture);

        assert_check_payload_contract(&payload, false);
        let codes = diagnostic_codes(&payload);
        assert!(
            codes.iter().any(|code| code == expected_code),
            "case `{name}` should include {expected_code}, got {codes:?}\nsource:\n{source}"
        );
    }
}
