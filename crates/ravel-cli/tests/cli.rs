use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;

mod support;

use support::{
    current_gate_examples, current_gate_examples_with_command, workspace_path, workspace_root,
};

fn run(bin: &str, args: &[&str]) -> Output {
    let exe = match bin {
        "ravel" => env!("CARGO_BIN_EXE_ravel"),
        "ravelc" => env!("CARGO_BIN_EXE_ravelc"),
        _ => panic!("unknown binary `{bin}`"),
    };
    Command::new(exe)
        .args(args)
        .output()
        .expect("CLI command should launch")
}

fn run_from_workspace(bin: &str, args: &[&str]) -> Output {
    let exe = match bin {
        "ravel" => env!("CARGO_BIN_EXE_ravel"),
        "ravelc" => env!("CARGO_BIN_EXE_ravelc"),
        _ => panic!("unknown binary `{bin}`"),
    };
    Command::new(exe)
        .current_dir(workspace_root())
        .args(args)
        .output()
        .expect("CLI command should launch")
}

fn stdout(output: &Output) -> String {
    String::from_utf8(output.stdout.clone()).expect("stdout should be UTF-8")
}

fn stderr(output: &Output) -> String {
    String::from_utf8(output.stderr.clone()).expect("stderr should be UTF-8")
}

fn assert_failed_with_empty_stdout(output: &Output) {
    let output_stdout = stdout(output);
    assert!(!output.status.success(), "stdout:\n{output_stdout}");
    assert_eq!(output_stdout, "");
}

fn assert_succeeded_with_empty_stderr(output: &Output) {
    let output_stderr = stderr(output);
    assert!(output.status.success(), "stderr:\n{output_stderr}");
    assert_eq!(output_stderr, "");
}

fn assert_unsupported_seq_match_parse_error(stderr: &str) {
    assert!(stderr.contains("UnsupportedSeqMatch"), "stderr:\n{stderr}");
    assert!(stderr.contains("0 { r := 0; }"), "stderr:\n{stderr}");
}

fn assert_unsupported_method_call_check_error(stderr: &str) {
    assert!(stderr.contains("error[RVL0605]"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("method call `ram.read` is not supported"),
        "stderr:\n{stderr}"
    );
}

fn temp_dir(stem: &str) -> PathBuf {
    let suffix = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock should be after Unix epoch")
        .as_nanos();
    let path = std::env::temp_dir().join(format!("ravel-cli-{stem}-{suffix}"));
    std::fs::create_dir_all(&path).expect("temporary directory should be created");
    path
}

fn ast_json_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/ast_{stem}.json"))
}

fn assert_ast_json_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let output = run_from_workspace("ravel", &["ast-json", path]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(
        &std::fs::read_to_string(golden_path.as_ref())
            .expect("AST JSON golden file should be readable"),
    )
    .expect("golden JSON should parse");

    assert_eq!(actual, expected, "AST JSON golden mismatch for {path}");
}

fn sv_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/{stem}.sv"))
}

fn assert_emit_sv_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let output = run_from_workspace("ravel", &["emit-sv", path]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let expected = std::fs::read_to_string(golden_path.as_ref())
        .expect("SystemVerilog golden file should be readable");

    assert_eq!(stdout(&output), expected, "SV golden mismatch for {path}");
}

fn format_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/format_{stem}.rvl"))
}

fn assert_format_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let output = run_from_workspace("ravel", &["format", path]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let expected = std::fs::read_to_string(golden_path.as_ref())
        .expect("format golden file should be readable");

    assert_eq!(
        stdout(&output),
        expected,
        "format golden mismatch for {path}"
    );
}

#[test]
fn ravel_check_current_gate_examples_return_ok() {
    for example in current_gate_examples_with_command("check") {
        let output = run_from_workspace("ravel", &["check", example.as_str()]);

        assert!(
            output.status.success(),
            "{example} stderr:\n{}",
            stderr(&output)
        );
        assert_eq!(stdout(&output), "ok\n", "{example}");
    }
}

#[test]
fn ravelc_check_counter_returns_ok() {
    let counter = workspace_path("examples/counter.rvl");
    let output = run("ravelc", &["check", counter.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravelc_check_missing_drive_without_json_fails_without_output() {
    let missing_drive = workspace_path("examples/invalid/missing_drive.rvl");
    let output = run("ravelc", &["check", missing_drive.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("error[RVL0201]"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("output `y` is not driven"),
        "stderr:\n{stderr}"
    );
}

#[test]
fn ravelc_check_unsupported_method_call_without_json_returns_check_error() {
    let fixture = workspace_path("examples/invalid/unsupported_method_call.rvl");
    let output = run("ravelc", &["check", fixture.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert_unsupported_method_call_check_error(&stderr);
}

#[test]
fn ravelc_check_json_missing_drive_writes_json_to_stdout_only() {
    let output = run_from_workspace(
        "ravelc",
        &["check", "examples/invalid/missing_drive.rvl", "--json"],
    );

    assert_succeeded_with_empty_stderr(&output);
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "check");
    assert_eq!(payload["diagnostics"][0]["code"], "RVL0201");
}

#[test]
fn ravelc_check_json_unsupported_method_call_writes_check_json_to_stdout_only() {
    let output = run_from_workspace(
        "ravelc",
        &[
            "check",
            "examples/invalid/unsupported_method_call.rvl",
            "--json",
        ],
    );

    assert_succeeded_with_empty_stderr(&output);
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "check");
    assert_eq!(payload["diagnostics"][0]["code"], "RVL0605");
}

#[test]
fn check_missing_drive_json_reports_structured_diagnostic() {
    let missing_drive = workspace_path("examples/invalid/missing_drive.rvl");
    let output = run(
        "ravel",
        &["check", missing_drive.to_str().unwrap(), "--json"],
    );

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "check");

    let diagnostics = payload["diagnostics"]
        .as_array()
        .expect("diagnostics should be an array");
    assert_eq!(diagnostics.len(), 1);
    assert_eq!(diagnostics[0]["code"], "RVL0201");
    assert_eq!(diagnostics[0]["severity"], "Error");
    assert_eq!(diagnostics[0]["message"], "output `y` is not driven");
    assert_eq!(
        diagnostics[0]["hint"],
        "Add `drive y = <expr>;` at module scope."
    );
}

#[test]
fn check_accepts_multi_module_file() {
    let temp_dir = temp_dir("multi-module-check");
    let source_path = temp_dir.join("two_modules.rvl");
    std::fs::write(
        &source_path,
        r#"module First {
  output y: u1;

  drive y = 0;
}

module Second {
  output z: u1;

  drive z = 1;
}
"#,
    )
    .expect("multi-module fixture should be written");

    let output = run("ravel", &["check", source_path.to_str().unwrap()]);

    assert_succeeded_with_empty_stderr(&output);
    assert_eq!(stdout(&output), "ok\n");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn check_json_reports_multi_module_checker_diagnostics() {
    let temp_dir = temp_dir("multi-module-check-json");
    let source_path = temp_dir.join("two_modules_with_error.rvl");
    std::fs::write(
        &source_path,
        r#"module First {
  output y: u1;

  drive y = 0;
}

module Second {
  output z: u1;
}
"#,
    )
    .expect("multi-module diagnostic fixture should be written");

    let output = run("ravel", &["check", source_path.to_str().unwrap(), "--json"]);

    assert_succeeded_with_empty_stderr(&output);
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "check");
    let diagnostics = payload["diagnostics"]
        .as_array()
        .expect("diagnostics should be an array");
    assert_eq!(diagnostics.len(), 1);
    assert_eq!(diagnostics[0]["code"], "RVL0201");
    assert_eq!(diagnostics[0]["message"], "output `z` is not driven");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn check_json_reports_instance_binding_diagnostics() {
    let temp_dir = temp_dir("instance-binding-check-json");
    let source_path = temp_dir.join("instance_missing_connection.rvl");
    std::fs::write(
        &source_path,
        r#"module Child {
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u8;
  output y: u8;

  instance child0: Child {
    connect a = a;
  }

  drive y = 0;
}
"#,
    )
    .expect("instance binding diagnostic fixture should be written");

    let output = run("ravel", &["check", source_path.to_str().unwrap(), "--json"]);

    assert_succeeded_with_empty_stderr(&output);
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "check");
    let diagnostics = payload["diagnostics"]
        .as_array()
        .expect("diagnostics should be an array");
    assert_eq!(diagnostics.len(), 1);
    assert_eq!(diagnostics[0]["code"], "RVL0903");
    assert_eq!(
        diagnostics[0]["message"],
        "instance `child0` is missing connection for child port `y`"
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn compile_unit_auxiliary_commands_accept_instances() {
    let temp_dir = temp_dir("compile-unit-aux");
    let source_path = temp_dir.join("instance_aux.rvl");
    std::fs::write(
        &source_path,
        r#"module Stage {
  input x: u8;
  output y: u8;

  drive y = x;
}

module Top {
  input in_data: u8;
  output out_data: u8;

  instance stage0: Stage {
    connect x = in_data;
    connect y = out_data;
  }
}
"#,
    )
    .expect("compile-unit fixture should be written");
    let source = source_path.to_str().unwrap();

    let ast = run("ravel", &["ast-json", source]);
    assert_succeeded_with_empty_stderr(&ast);
    let ast_json: Value = serde_json::from_slice(&ast.stdout).expect("ast-json should parse");
    assert_eq!(ast_json["schema"], "ravel.ast_compile_unit.v1");
    assert_eq!(ast_json["modules"].as_array().unwrap().len(), 2);
    assert_eq!(ast_json["modules"][1]["instances"][0]["name"], "stage0");

    let typed = run("ravel", &["typed-ast-json", source]);
    assert_succeeded_with_empty_stderr(&typed);
    let typed_json: Value =
        serde_json::from_slice(&typed.stdout).expect("typed-ast-json should parse");
    assert_eq!(
        typed_json["schema"],
        "ravel.typed_ast_compile_unit_summary.v1"
    );
    assert_eq!(typed_json["modules"].as_array().unwrap().len(), 2);

    let formatted = run("ravel", &["format", source]);
    assert_succeeded_with_empty_stderr(&formatted);
    let formatted = stdout(&formatted);
    assert!(formatted.contains("module Stage {"), "stdout:\n{formatted}");
    assert!(formatted.contains("module Top {"), "stdout:\n{formatted}");
    assert!(
        formatted.contains("instance stage0: Stage"),
        "stdout:\n{formatted}"
    );

    let trace = run("ravel", &["trace-json", source]);
    assert_succeeded_with_empty_stderr(&trace);
    let trace_json: Value = serde_json::from_slice(&trace.stdout).expect("trace-json should parse");
    let entries = trace_json["entries"].as_object().unwrap();
    let mut ids = std::collections::HashSet::new();
    let mut saw_instance = false;
    for entry in entries.values() {
        ids.insert(entry["id"].as_u64().unwrap());
        saw_instance |= entry["kind"].as_str() == Some("Instance");
    }
    assert_eq!(ids.len(), entries.len(), "intent ids should be unique");
    assert!(saw_instance, "trace-json should include instance intent");

    let sv_trace = run("ravel", &["sv-trace-json", source]);
    assert_succeeded_with_empty_stderr(&sv_trace);
    let sv_trace_json: Value =
        serde_json::from_slice(&sv_trace.stdout).expect("sv-trace-json should parse");
    let sv_entries = sv_trace_json["entries"].as_array().unwrap();
    let instance = sv_entries
        .iter()
        .find(|entry| entry["kind"].as_str() == Some("Instance"))
        .expect("sv-trace-json should include instance entry");
    assert_eq!(instance["name"], "stage0");
    assert!(instance["sv_line_start"].as_u64().is_some());

    let _ = std::fs::remove_dir_all(temp_dir);
}

fn count_parse_tree_blocks(items: &[Value], block_kind: &str) -> usize {
    items
        .iter()
        .map(|item| {
            let self_count = usize::from(item["block_kind"].as_str() == Some(block_kind));
            let child_count = item["items"]
                .as_array()
                .map(|items| count_parse_tree_blocks(items, block_kind))
                .unwrap_or(0);
            self_count + child_count
        })
        .sum()
}

#[test]
fn parse_tree_json_reports_parser_v1_block_structure() {
    let output = run_from_workspace(
        "ravel",
        &["parse-tree-json", "examples/ready_valid_when.rvl"],
    );
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_slice(&output.stdout).expect("parse-tree-json should parse");

    assert_eq!(payload["schema"], "ravel.parser_v1_block_tree.v1");
    assert_eq!(payload["source"], "examples/ready_valid_when.rvl");
    let items = payload["items"]
        .as_array()
        .expect("items should be an array");
    assert_eq!(items.len(), 1);
    assert_eq!(items[0]["kind"], "block");
    assert_eq!(items[0]["block_kind"], "Module");
    assert_eq!(items[0]["name"], "ReadyValidWhen");
    assert_eq!(count_parse_tree_blocks(items, "Seq"), 1);
    assert_eq!(count_parse_tree_blocks(items, "When"), 1);

    let header_tokens = items[0]["header_tokens"]
        .as_array()
        .expect("module header tokens should be an array");
    assert_eq!(header_tokens[0]["kind"], "keyword");
    assert_eq!(header_tokens[0]["text"], "module");
    assert_eq!(header_tokens[0]["span"]["line"], 1);
}

#[test]
fn parse_tree_json_can_write_output_file() {
    let temp_dir = temp_dir("parse-tree-json-output");
    let out_path = temp_dir.join("nested").join("tree.json");

    let output = run_from_workspace(
        "ravel",
        &[
            "parse-tree-json",
            "examples/counter.rvl",
            "-o",
            out_path.to_str().unwrap(),
        ],
    );
    assert_succeeded_with_empty_stderr(&output);
    assert_eq!(stdout(&output), "");

    let payload: Value = serde_json::from_str(
        &std::fs::read_to_string(&out_path).expect("parse-tree-json output should be written"),
    )
    .expect("parse-tree-json output should be JSON");
    assert_eq!(payload["schema"], "ravel.parser_v1_block_tree.v1");
    assert_eq!(payload["items"][0]["name"], "Counter");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn check_missing_drive_without_json_fails_without_output() {
    let missing_drive = workspace_path("examples/invalid/missing_drive.rvl");
    let output = run("ravel", &["check", missing_drive.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("error[RVL0201]"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("output `y` is not driven"),
        "stderr:\n{stderr}"
    );
}

#[test]
fn check_unsupported_method_call_without_json_returns_check_error() {
    let fixture = workspace_path("examples/invalid/unsupported_method_call.rvl");
    let output = run("ravel", &["check", fixture.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert_unsupported_method_call_check_error(&stderr);
}

#[test]
fn emit_sv_current_gate_examples_match_goldens() {
    for path in current_gate_examples() {
        let golden_path = sv_golden_path_for(&path);
        assert_emit_sv_matches_golden_file(&path, golden_path);
    }
}

#[test]
fn emit_sv_direct_helper_lowering_matches_golden() {
    let temp_dir = temp_dir("direct-helper-lowering");
    let source_path = temp_dir.join("direct_helper_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module HelperLowering {
  input a: u8;
  input b: i8;
  output y: u9;
  output z: i9;
  output w: u4;

  drive y = zext(a, 9);
  drive z = sext(b, 9);
  drive w = trunc(a, 4);
}
"#,
    )
    .expect("direct helper lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/direct_helper_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_binary_helper_lowering_matches_golden() {
    let temp_dir = temp_dir("binary-helper-lowering");
    let source_path = temp_dir.join("binary_helper_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module BinaryHelperLowering {
  input a: u8;
  input b: u8;
  output y: u9;

  wire sum: u9;

  comb {
    sum = zext(a, 9) + zext(b, 9);
  }

  drive y = sum;
}
"#,
    )
    .expect("binary helper lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/binary_helper_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_comparison_lowering_matches_golden() {
    let temp_dir = temp_dir("comparison-lowering");
    let source_path = temp_dir.join("comparison_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module ComparisonLowering {
  input a: u8;
  input b: u8;
  output y: bit;

  wire sum: u9;

  comb {
    sum = zext(a, 9) + zext(b, 9);
  }

  drive y = sum > 255;
}
"#,
    )
    .expect("comparison lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/comparison_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_ternary_lowering_matches_golden() {
    let temp_dir = temp_dir("ternary-lowering");
    let source_path = temp_dir.join("ternary_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module TernaryLowering {
  input a: u8;
  input b: u8;
  output y: u8;

  wire sum: u9;
  wire overflow: bit;

  comb {
    sum = zext(a, 9) + zext(b, 9);
    overflow = sum > 255;
  }

  drive y = overflow ? 255 : trunc(sum, 8);
}
"#,
    )
    .expect("ternary lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/ternary_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_boolean_lowering_matches_golden() {
    let temp_dir = temp_dir("boolean-lowering");
    let source_path = temp_dir.join("boolean_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module BooleanLowering {
  input a: bit;
  input b: bit;
  output y: bool;
  output z: bool;

  drive y = !a || b;
  drive z = true && !false;
}
"#,
    )
    .expect("boolean lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/boolean_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_extended_operator_lowering_matches_golden() {
    let temp_dir = temp_dir("extended-operator-lowering");
    let source_path = temp_dir.join("extended_operator_lowering.rvl");
    std::fs::write(
        &source_path,
        r#"module ExtendedOperatorLowering {
  input a: u8;
  input b: u8;
  input c: u8;
  input sh: u3;
  output y: u8;
  output z: u8;

  drive y = (a * b) / c % b;
  drive z = (~(a & b) | c) << sh;
}
"#,
    )
    .expect("extended operator lowering fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/extended_operator_lowering.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_counter_writes_output_file() {
    let temp_dir = temp_dir("emit-sv");
    let output_path = temp_dir.join("nested").join("counter.sv");
    let output = run_from_workspace(
        "ravel",
        &[
            "emit-sv",
            "examples/counter.rvl",
            "--output",
            output_path.to_str().unwrap(),
        ],
    );

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "");
    assert_eq!(
        std::fs::read_to_string(&output_path).expect("SV output file should be written"),
        include_str!("../../../tests/golden/counter.sv")
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_accepts_multi_module_instance_file() {
    let temp_dir = temp_dir("emit-sv-instance");
    let source_path = temp_dir.join("instance_emit.rvl");
    std::fs::write(
        &source_path,
        r#"module Stage {
  input clk: clock;
  input rst: reset;
  input x: u8;
  output y: u8;

  drive y = x;
}

module Top {
  input clk: clock;
  input rst: reset;
  input in_data: u8;
  output out_data: u8;

  instance stage0: Stage {
    connect clk = clk;
    connect rst = rst;
    connect x = in_data;
    connect y = out_data;
  }
}
"#,
    )
    .expect("instance emit fixture should be written");

    let output = run("ravel", &["emit-sv", source_path.to_str().unwrap()]);

    assert_succeeded_with_empty_stderr(&output);
    let sv = stdout(&output);
    assert!(sv.contains("module Stage ("), "stdout:\n{sv}");
    assert!(sv.contains("module Top ("), "stdout:\n{sv}");
    assert!(sv.contains("Stage stage0 ("), "stdout:\n{sv}");
    assert!(sv.contains(".x(in_data)"), "stdout:\n{sv}");
    assert!(sv.contains(".y(out_data)"), "stdout:\n{sv}");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_invalid_input_fails_without_writing_output_file() {
    let temp_dir = temp_dir("emit-sv-invalid");
    let output_path = temp_dir.join("missing_drive.sv");
    let output = run_from_workspace(
        "ravel",
        &[
            "emit-sv",
            "examples/invalid/missing_drive.rvl",
            "--output",
            output_path.to_str().unwrap(),
        ],
    );

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("error[RVL0201]"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("output `y` is not driven"),
        "stderr:\n{stderr}"
    );
    assert!(
        !output_path.exists(),
        "emit-sv should not write output when checking fails"
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn emit_sv_parse_error_fails_without_writing_output_file() {
    let temp_dir = temp_dir("emit-sv-parse-error");
    let output_path = temp_dir.join("unsupported_seq_match.sv");
    let output = run_from_workspace(
        "ravel",
        &[
            "emit-sv",
            "examples/invalid/unsupported_seq_match.rvl",
            "--output",
            output_path.to_str().unwrap(),
        ],
    );

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert_unsupported_seq_match_parse_error(&stderr);
    assert!(
        !output_path.exists(),
        "emit-sv should not write output when parsing fails"
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn ast_json_counter_is_valid_json() {
    let counter = workspace_path("examples/counter.rvl");
    let output = run("ravel", &["ast-json", counter.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");

    assert_eq!(payload["name"], "Counter");
    assert_eq!(payload["ports"].as_array().expect("ports array").len(), 4);
    assert_eq!(
        payload["streams"].as_array().expect("streams array").len(),
        0
    );
    assert_eq!(payload["regs"].as_array().expect("regs array").len(), 1);
    assert_eq!(payload["seqs"].as_array().expect("seqs array").len(), 1);
    assert_eq!(payload["drives"].as_array().expect("drives array").len(), 1);
}

#[test]
fn ast_json_enum_skeleton_includes_variants() {
    let temp_dir = temp_dir("ast-json-enum");
    let source_path = temp_dir.join("enum_skeleton.rvl");
    std::fs::write(
        &source_path,
        r#"module EnumSkeleton {
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  drive y = 0;
}
"#,
    )
    .expect("enum skeleton fixture should be written");

    let output = run("ravel", &["ast-json", source_path.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let enums = payload["enums"]
        .as_array()
        .expect("enums should be an array");
    assert_eq!(enums.len(), 1);
    assert_eq!(enums[0]["name"], "State");
    assert_eq!(enums[0]["variants"][0]["name"], "Idle");
    assert_eq!(enums[0]["variants"][1]["name"], "Busy");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn ast_json_ready_valid_pass_includes_stream_ports() {
    let source = workspace_path("examples/ready_valid_pass.rvl");
    let output = run("ravel", &["ast-json", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let streams = payload["streams"]
        .as_array()
        .expect("streams should be an array");

    assert_eq!(streams.len(), 2);
    assert_eq!(streams[0]["name"], "in");
    assert_eq!(streams[0]["direction"], "Input");
    assert_eq!(streams[0]["payload_ty"]["UInt"], 32);
    assert_eq!(streams[1]["name"], "out");
    assert_eq!(streams[1]["direction"], "Output");
    assert_eq!(streams[1]["payload_ty"]["UInt"], 32);
}

#[test]
fn ast_json_current_gate_examples_match_goldens() {
    for path in current_gate_examples() {
        let golden_path = ast_json_golden_path_for(&path);
        assert_ast_json_matches_golden_file(&path, golden_path);
    }
}

#[test]
fn ast_json_parse_error_fails_without_output() {
    let output = run_from_workspace(
        "ravel",
        &["ast-json", "examples/invalid/unsupported_seq_match.rvl"],
    );

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert_unsupported_seq_match_parse_error(&stderr);
}

#[test]
fn format_current_gate_examples_match_goldens() {
    for path in current_gate_examples() {
        let golden_path = format_golden_path_for(&path);
        assert_format_matches_golden_file(&path, golden_path);
    }
}

#[test]
fn format_invalid_input_fails_without_output() {
    let output = run_from_workspace("ravel", &["format", "examples/invalid/missing_drive.rvl"]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("error[RVL0201]"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("output `y` is not driven"),
        "stderr:\n{stderr}"
    );
}

#[test]
fn format_parse_error_fails_without_output() {
    let output = run_from_workspace(
        "ravel",
        &["format", "examples/invalid/unsupported_seq_match.rvl"],
    );

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert_unsupported_seq_match_parse_error(&stderr);
}

fn trace_json_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/trace_{stem}.json"))
}

fn assert_trace_json_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let output = run_from_workspace("ravel", &["trace-json", path]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let expected = std::fs::read_to_string(golden_path.as_ref())
        .expect("trace-json golden file should be readable");

    // Parse both as JSON for structural comparison (key ordering might differ)
    let actual_value: Value =
        serde_json::from_str(&stdout(&output)).expect("trace-json output should be valid JSON");
    let expected_value: Value =
        serde_json::from_str(&expected).expect("trace-json golden should be valid JSON");
    assert_eq!(
        actual_value, expected_value,
        "trace-json golden mismatch for {path}"
    );
}

#[test]
fn trace_json_counter_matches_golden() {
    let golden_path = trace_json_golden_path_for("examples/counter.rvl");
    assert_trace_json_matches_golden_file("examples/counter.rvl", golden_path);
}

#[test]
fn trace_json_current_gate_examples_match_goldens() {
    for path in current_gate_examples() {
        let golden_path = trace_json_golden_path_for(&path);
        assert_trace_json_matches_golden_file(&path, golden_path);
    }
}

#[test]
fn trace_json_output_contains_intent_entries() {
    let output = run_from_workspace("ravel", &["trace-json", "examples/counter.rvl"]);
    assert!(output.status.success(), "stderr:\n{}", stderr(&output));

    let value: Value =
        serde_json::from_str(&stdout(&output)).expect("trace-json output should be valid JSON");
    let entries = value["entries"]
        .as_object()
        .expect("entries should be an object");

    // Verify key intent types are present
    let kinds: Vec<&str> = entries
        .values()
        .filter_map(|v| v["kind"].as_str())
        .collect();
    assert!(kinds.contains(&"Module"), "should contain Module entry");
    assert!(kinds.contains(&"Port"), "should contain Port entry");
    assert!(kinds.contains(&"Reg"), "should contain Reg entry");
    assert!(kinds.contains(&"SeqBlock"), "should contain SeqBlock entry");
    assert!(kinds.contains(&"Drive"), "should contain Drive entry");
}

#[test]
fn trace_json_statement_level_entries_for_fsm_memory_guarded() {
    let output = run_from_workspace("ravel", &["trace-json", "examples/fsm_memory_guarded.rvl"]);
    assert!(output.status.success(), "stderr:\n{}", stderr(&output));

    let value: Value =
        serde_json::from_str(&stdout(&output)).expect("trace-json output should be valid JSON");
    let entries = value["entries"]
        .as_object()
        .expect("entries should be an object");

    let kinds: Vec<&str> = entries
        .values()
        .filter_map(|v| v["kind"].as_str())
        .collect();

    // Verify statement-level trace entries
    assert!(kinds.contains(&"SeqMatch"), "should contain SeqMatch entry");
    assert!(kinds.contains(&"MatchArm"), "should contain MatchArm entry");
    assert!(
        kinds.contains(&"SeqAssign"),
        "should contain SeqAssign entry"
    );
    assert!(kinds.contains(&"SeqWhen"), "should contain SeqWhen entry");
    assert!(
        kinds.contains(&"MemoryWrite"),
        "should contain MemoryWrite entry"
    );
    assert!(
        kinds.contains(&"MemoryRead"),
        "should contain MemoryRead entry"
    );

    // Count entries by kind
    let match_arm_count = kinds.iter().filter(|k| **k == "MatchArm").count();
    assert!(
        match_arm_count >= 2,
        "should have at least 2 match arms, got {}",
        match_arm_count
    );
}

#[test]
fn trace_json_fsm_memory_guarded_matches_golden() {
    let golden_path = trace_json_golden_path_for("examples/fsm_memory_guarded.rvl");
    assert_trace_json_matches_golden_file("examples/fsm_memory_guarded.rvl", golden_path);
}

// ── sv-trace-json ──────────────────────────────────────────────────────

fn sv_trace_json_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/sv_trace_{stem}.json"))
}

fn assert_sv_trace_json_matches_golden_file(path: &str, golden_path: impl AsRef<Path>) {
    let output = run_from_workspace("ravel", &["sv-trace-json", path]);
    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let expected = std::fs::read_to_string(golden_path.as_ref())
        .expect("sv-trace-json golden file should be readable");
    let actual_value: Value =
        serde_json::from_str(&stdout(&output)).expect("sv-trace-json output should be valid JSON");
    let expected_value: Value =
        serde_json::from_str(&expected).expect("sv-trace-json golden should be valid JSON");
    assert_eq!(
        actual_value, expected_value,
        "sv-trace-json golden mismatch for {path}"
    );
}

#[test]
fn sv_trace_json_current_gate_examples_match_goldens() {
    for path in current_gate_examples() {
        let golden_path = sv_trace_json_golden_path_for(&path);
        assert_sv_trace_json_matches_golden_file(&path, golden_path);
    }
}

#[test]
fn sv_trace_json_entries_have_valid_line_ranges() {
    let output = run_from_workspace(
        "ravel",
        &["sv-trace-json", "examples/fsm_memory_guarded.rvl"],
    );
    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let value: Value =
        serde_json::from_str(&stdout(&output)).expect("sv-trace-json should be valid JSON");
    assert_eq!(value["schema"], "ravel.sv_trace.v1");
    let entries = value["entries"]
        .as_array()
        .expect("entries should be an array");
    let mut kinds_seen = std::collections::HashSet::new();
    for entry in entries {
        let start = entry["sv_line_start"].as_u64();
        let end = entry["sv_line_end"].as_u64();
        if let (Some(s), Some(e)) = (start, end) {
            assert!(
                s <= e,
                "sv_line_start ({s}) <= sv_line_end ({e}) for entry {:?}",
                entry["intent_id"]
            );
            assert!(s >= 1, "sv_line_start should be >= 1");
            let hash = entry["sv_text_hash"]
                .as_str()
                .expect("sv_text_hash should be a string");
            assert!(!hash.is_empty(), "sv_text_hash should not be empty");
        }
        if let Some(kind) = entry["kind"].as_str() {
            kinds_seen.insert(kind.to_string());
        }
    }
    // Verify required intent kinds are covered
    for required in &[
        "Module",
        "Port",
        "Reg",
        "Drive",
        "SeqAssign",
        "MemoryWrite",
        "MemoryRead",
        "MatchArm",
    ] {
        assert!(
            kinds_seen.contains(*required),
            "should contain {required} entry"
        );
    }
}

// ── typed-ast-json ──────────────────────────────────────────────────

fn typed_ast_json_golden_path_for(example_path: &str) -> PathBuf {
    let stem = Path::new(example_path)
        .file_stem()
        .expect("example path should have a file stem")
        .to_str()
        .expect("example file stem should be UTF-8");
    workspace_path(format!("tests/golden/typed_ast_{stem}.json"))
}

#[test]
fn typed_ast_json_current_seed_examples_match_goldens() {
    for path in current_gate_examples() {
        let output = run_from_workspace("ravel", &["typed-ast-json", &path]);
        assert!(output.status.success(), "stderr:\n{}", stderr(&output));
        let actual: Value =
            serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");
        let expected: Value = serde_json::from_str(
            &std::fs::read_to_string(typed_ast_json_golden_path_for(&path))
                .expect("golden file should be readable"),
        )
        .expect("golden should be valid JSON");
        assert_eq!(
            actual, expected,
            "typed-ast-json golden mismatch for {path}"
        );
    }
}

#[test]
fn typed_ast_json_reports_folded_integer_constants() {
    let temp_dir = temp_dir("typed-ast-json-const-fold");
    let source_path = temp_dir.join("const_fold_typed.rvl");
    std::fs::write(
        &source_path,
        r#"module ConstFoldTyped {
  param BASE: u32 = 4;
  output out: u32;
  wire folded: u32;

  comb {
    folded = BASE + 1;
  }

  drive out = folded;
}
"#,
    )
    .expect("source fixture should be written");

    let output = run("ravel", &["typed-ast-json", source_path.to_str().unwrap()]);
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");

    assert_eq!(payload["assignments"][0]["rhs_expr"]["kind"], "Binary");
    assert_eq!(payload["assignments"][0]["rhs_expr"]["type"], "u32");
    assert_eq!(payload["assignments"][0]["rhs_expr"]["constant"], "5");
    assert!(payload["drives"][0]["rhs_expr"]["constant"].is_null());

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn typed_ast_json_reports_extended_folded_constants() {
    let temp_dir = temp_dir("typed-ast-json-extended-const-fold");
    let source_path = temp_dir.join("extended_const_fold_typed.rvl");
    std::fs::write(
        &source_path,
        r#"module ExtendedConstFoldTyped {
  output out: u4;
  output flag: bool;
  wire folded: u8;

  comb {
    folded = (8'd3 << 3'd2) | 8'd1;
  }

  drive out = 4'h9 > 0x8 ? 4'd7 : 4'd9;
  drive flag = true && !false;
}
"#,
    )
    .expect("source fixture should be written");

    let output = run("ravel", &["typed-ast-json", source_path.to_str().unwrap()]);
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");

    assert_eq!(payload["assignments"][0]["rhs_expr"]["constant"], "13");
    assert_eq!(payload["drives"][0]["rhs_expr"]["constant"], "4'd7");
    assert_eq!(payload["drives"][1]["rhs_expr"]["constant"], "true");

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn typed_ast_json_reports_based_width_helper_literals() {
    let temp_dir = temp_dir("typed-ast-json-width-helper");
    let source_path = temp_dir.join("based_width_helper_typed.rvl");
    std::fs::write(
        &source_path,
        r#"module BasedWidthHelperTyped {
  input a: u8;
  output out: u9;

  drive out = zext(a, 4'h9);
}
"#,
    )
    .expect("source fixture should be written");

    let output = run("ravel", &["typed-ast-json", source_path.to_str().unwrap()]);
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");

    assert_eq!(payload["drives"][0]["rhs_expr"]["kind"], "Call");
    assert_eq!(payload["drives"][0]["rhs_expr"]["type"], "u9");
    assert_eq!(payload["drives"][0]["rhs_expr"]["width"], 9);
    assert_eq!(
        payload["drives"][0]["assignment_compatibility"],
        "compatible"
    );

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn typed_ast_json_reports_multiplicative_param_constants() {
    let temp_dir = temp_dir("typed-ast-json-param-fold");
    let source_path = temp_dir.join("param_fold_typed.rvl");
    std::fs::write(
        &source_path,
        r#"module ParamFoldTyped {
  param BASE: u32 = 6;
  param DEPTH: u32 = BASE * 4;
  param ADDR_W: u32 = log2ceil(DEPTH / 3);
  output out: u8;

  drive out = 0;
}
"#,
    )
    .expect("source fixture should be written");

    let output = run("ravel", &["typed-ast-json", source_path.to_str().unwrap()]);
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");
    let params = payload["param_dependencies"]
        .as_array()
        .expect("typed-ast-json should report param dependencies");

    assert_eq!(params[0]["name"], "BASE");
    assert_eq!(params[0]["const_value"], 6);
    assert_eq!(params[1]["name"], "DEPTH");
    assert_eq!(params[1]["value"], "BASE * 4");
    assert_eq!(params[1]["const_value"], 24);
    assert_eq!(params[1]["depends_on"], serde_json::json!(["BASE"]));
    assert_eq!(params[2]["name"], "ADDR_W");
    assert_eq!(params[2]["const_value"], 3);
    assert_eq!(params[2]["depends_on"], serde_json::json!(["DEPTH"]));

    let _ = std::fs::remove_dir_all(temp_dir);
}

#[test]
fn typed_ast_json_reports_based_param_constants() {
    let temp_dir = temp_dir("typed-ast-json-param-literals");
    let source_path = temp_dir.join("param_literals_typed.rvl");
    std::fs::write(
        &source_path,
        r#"module ParamLiteralTyped {
  param HEX: u32 = 8'h0f;
  param BIN: u32 = 0b1010;
  param WIDTH: u32 = HEX + BIN;
  output out: u8;

  drive out = 0;
}
"#,
    )
    .expect("source fixture should be written");

    let output = run("ravel", &["typed-ast-json", source_path.to_str().unwrap()]);
    assert_succeeded_with_empty_stderr(&output);
    let payload: Value =
        serde_json::from_str(&stdout(&output)).expect("typed-ast-json should be valid JSON");
    let params = payload["param_dependencies"]
        .as_array()
        .expect("typed-ast-json should report param dependencies");

    assert_eq!(params[0]["name"], "HEX");
    assert_eq!(params[0]["const_value"], 15);
    assert_eq!(params[1]["name"], "BIN");
    assert_eq!(params[1]["const_value"], 10);
    assert_eq!(params[2]["name"], "WIDTH");
    assert_eq!(params[2]["const_value"], 25);
    assert_eq!(params[2]["depends_on"], serde_json::json!(["BIN", "HEX"]));

    let _ = std::fs::remove_dir_all(temp_dir);
}

// ── trace-comments alignment ────────────────────────────────────────

#[test]
fn trace_comments_and_sv_trace_json_share_intent_ids() {
    let output = run_from_workspace(
        "ravel",
        &[
            "emit-sv",
            "--trace-comments",
            "examples/fsm_memory_guarded.rvl",
        ],
    );
    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let sv_with_comments = stdout(&output);

    // Extract intent ids from trace comments (format: // ravel: intent_id=N)
    let re = regex::Regex::new(r"// ravel: intent_id=(\d+)").unwrap();
    let comment_ids: std::collections::HashSet<u64> = re
        .captures_iter(&sv_with_comments)
        .filter_map(|cap| cap[1].parse::<u64>().ok())
        .collect();
    assert!(
        !comment_ids.is_empty(),
        "trace-comments should contain intent ids"
    );

    // Get intent ids from sv-trace-json sidecar
    let trace_output = run_from_workspace(
        "ravel",
        &["sv-trace-json", "examples/fsm_memory_guarded.rvl"],
    );
    assert!(
        trace_output.status.success(),
        "stderr:\n{}",
        stderr(&trace_output)
    );
    let trace: Value =
        serde_json::from_str(&stdout(&trace_output)).expect("sv-trace-json should be valid JSON");
    let _trace_ids: std::collections::HashSet<u64> = trace["entries"]
        .as_array()
        .expect("entries should be an array")
        .iter()
        .filter_map(|e| e["intent_id"].as_u64())
        .collect();

    // Key intent kinds must be present in both
    let key_kinds = [
        "Module",
        "Port",
        "Reg",
        "Drive",
        "SeqBlock",
        "SeqAssign",
        "MemoryRead",
        "MemoryWrite",
        "MatchArm",
    ];
    for kind in &key_kinds {
        let kind_ids: std::collections::HashSet<u64> = trace["entries"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|e| e["kind"].as_str() == Some(kind))
            .filter_map(|e| e["intent_id"].as_u64())
            .collect();

        let overlap: Vec<_> = kind_ids.intersection(&comment_ids).collect();
        assert!(
            !overlap.is_empty(),
            "kind '{kind}' should have overlapping intent ids between trace-comments and sv-trace-json"
        );
    }
}
