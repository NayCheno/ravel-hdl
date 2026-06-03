use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;

fn workspace_path(path: impl AsRef<Path>) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join(path)
}

fn run_check_json(path: &Path) -> Output {
    Command::new(env!("CARGO_BIN_EXE_ravel"))
        .args(["check", path.to_str().unwrap(), "--json"])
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
fn missing_drive_json_uses_spanless_diagnostic_shape() {
    let payload = payload_for(workspace_path("examples/invalid/missing_drive.rvl"));

    assert_check_payload_contract(&payload, false);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0201");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["span"], Value::Null);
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
fn advanced_example_json_reports_parse_phase_diagnostic() {
    let payload = payload_for(workspace_path("examples/ready_valid_pipeline.rvl"));

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0002");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(
        diagnostic["message"],
        "could not parse line 6: stream in: input ready_valid<u32>;"
    );
    assert_eq!(
        diagnostic["hint"],
        "Use the Phase 0 module/port/reg/seq/drive subset."
    );

    let span = &diagnostic["span"];
    assert!(span.is_object(), "RVL0002 should include a source span");
    assert!(normalized_path(&span["file"]).ends_with("examples/ready_valid_pipeline.rvl"));
    assert_eq!(span["line"], 6);
    assert_eq!(span["column"], 1);
}

#[test]
fn unterminated_module_json_reports_parse_phase_diagnostic() {
    let fixture = write_temp_ravel_file(
        "unterminated-module",
        "module Broken {\n  output y: u1;\n  drive y = 0;\n",
    );
    let payload = payload_for(&fixture);
    let _ = std::fs::remove_file(&fixture);

    assert_parse_payload_contract(&payload);
    let diagnostic = &payload["diagnostics"][0];
    assert_eq!(diagnostic["code"], "RVL0004");
    assert_eq!(diagnostic["severity"], "Error");
    assert_eq!(diagnostic["message"], "unterminated module");
    assert_eq!(diagnostic["hint"], "Close the module with `}`.");
    assert_eq!(diagnostic["span"], Value::Null);
}
