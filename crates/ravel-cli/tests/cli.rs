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

fn temp_dir(stem: &str) -> PathBuf {
    let suffix = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .expect("system clock should be after Unix epoch")
        .as_nanos();
    let path = std::env::temp_dir().join(format!("ravel-cli-{stem}-{suffix}"));
    std::fs::create_dir_all(&path).expect("temporary directory should be created");
    path
}

#[test]
fn ravel_check_counter_returns_ok() {
    let counter = workspace_path("examples/counter.rvl");
    let output = run("ravel", &["check", counter.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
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
fn ravelc_check_advanced_example_without_json_returns_parse_error() {
    let advanced_example = workspace_path("examples/ready_valid_pipeline.rvl");
    let output = run("ravelc", &["check", advanced_example.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("pipeline latency 2 initiation 1 {"),
        "stderr:\n{stderr}"
    );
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
fn ravelc_check_json_advanced_example_writes_parse_json_to_stdout_only() {
    let output = run_from_workspace(
        "ravelc",
        &["check", "examples/ready_valid_pipeline.rvl", "--json"],
    );

    assert_succeeded_with_empty_stderr(&output);
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    assert_eq!(payload["ok"], false);
    assert_eq!(payload["phase"], "parse");
    assert_eq!(payload["diagnostics"][0]["code"], "RVL0002");
}

#[test]
fn ravel_check_ready_valid_pass_returns_ok() {
    let source = workspace_path("examples/ready_valid_pass.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_ready_valid_fire_returns_ok() {
    let source = workspace_path("examples/ready_valid_fire.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_ready_valid_when_returns_ok() {
    let source = workspace_path("examples/ready_valid_when.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_seq_when_else_returns_ok() {
    let source = workspace_path("examples/seq_when_else.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_seq_when_else_memory_returns_ok() {
    let source = workspace_path("examples/seq_when_else_memory.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_seq_else_if_returns_ok() {
    let source = workspace_path("examples/seq_else_if.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_nested_seq_when_returns_ok() {
    let source = workspace_path("examples/nested_seq_when.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_deep_nested_seq_when_returns_ok() {
    let source = workspace_path("examples/deep_nested_seq_when.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_nested_sync_memory_returns_ok() {
    let source = workspace_path("examples/nested_sync_memory.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_fsm_minimal_returns_ok() {
    let source = workspace_path("examples/fsm_minimal.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_fsm_memory_returns_ok() {
    let source = workspace_path("examples/fsm_memory.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_fsm_memory_guarded_returns_ok() {
    let source = workspace_path("examples/fsm_memory_guarded.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_guarded_sync_memory_returns_ok() {
    let source = workspace_path("examples/guarded_sync_memory.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
}

#[test]
fn ravel_check_single_port_mem_returns_ok() {
    let source = workspace_path("examples/single_port_mem.rvl");
    let output = run("ravel", &["check", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(stdout(&output), "ok\n");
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
fn check_advanced_example_without_json_returns_parse_error() {
    let advanced_example = workspace_path("examples/ready_valid_pipeline.rvl");
    let output = run("ravel", &["check", advanced_example.to_str().unwrap()]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("pipeline latency 2 initiation 1 {"),
        "stderr:\n{stderr}"
    );
}

#[test]
fn emit_sv_counter_matches_golden() {
    let counter = workspace_path("examples/counter.rvl");
    let output = run("ravel", &["emit-sv", counter.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/counter.sv")
    );
}

#[test]
fn emit_sv_saturating_add_matches_golden() {
    let source = workspace_path("examples/saturating_add.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/saturating_add.sv")
    );
}

#[test]
fn emit_sv_ready_valid_pass_matches_golden() {
    let source = workspace_path("examples/ready_valid_pass.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/ready_valid_pass.sv")
    );
}

#[test]
fn emit_sv_ready_valid_fire_matches_golden() {
    let source = workspace_path("examples/ready_valid_fire.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/ready_valid_fire.sv")
    );
}

#[test]
fn emit_sv_ready_valid_when_matches_golden() {
    let source = workspace_path("examples/ready_valid_when.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/ready_valid_when.sv")
    );
}

#[test]
fn emit_sv_seq_when_else_matches_golden() {
    let source = workspace_path("examples/seq_when_else.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/seq_when_else.sv")
    );
}

#[test]
fn emit_sv_seq_when_else_memory_matches_golden() {
    let source = workspace_path("examples/seq_when_else_memory.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/seq_when_else_memory.sv")
    );
}

#[test]
fn emit_sv_seq_else_if_matches_golden() {
    let source = workspace_path("examples/seq_else_if.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/seq_else_if.sv")
    );
}

#[test]
fn emit_sv_nested_seq_when_matches_golden() {
    let source = workspace_path("examples/nested_seq_when.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/nested_seq_when.sv")
    );
}

#[test]
fn emit_sv_deep_nested_seq_when_matches_golden() {
    let source = workspace_path("examples/deep_nested_seq_when.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/deep_nested_seq_when.sv")
    );
}

#[test]
fn emit_sv_nested_sync_memory_matches_golden() {
    let source = workspace_path("examples/nested_sync_memory.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/nested_sync_memory.sv")
    );
}

#[test]
fn emit_sv_fsm_minimal_matches_golden() {
    let source = workspace_path("examples/fsm_minimal.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/fsm_minimal.sv")
    );
}

#[test]
fn emit_sv_fsm_memory_matches_golden() {
    let source = workspace_path("examples/fsm_memory.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/fsm_memory.sv")
    );
}

#[test]
fn emit_sv_fsm_memory_guarded_matches_golden() {
    let source = workspace_path("examples/fsm_memory_guarded.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/fsm_memory_guarded.sv")
    );
}

#[test]
fn emit_sv_guarded_sync_memory_matches_golden() {
    let source = workspace_path("examples/guarded_sync_memory.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/guarded_sync_memory.sv")
    );
}

#[test]
fn emit_sv_single_port_mem_matches_golden() {
    let source = workspace_path("examples/single_port_mem.rvl");
    let output = run("ravel", &["emit-sv", source.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/single_port_mem.sv")
    );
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
    let output_path = temp_dir.join("ready_valid_pipeline.sv");
    let output = run_from_workspace(
        "ravel",
        &[
            "emit-sv",
            "examples/ready_valid_pipeline.rvl",
            "--output",
            output_path.to_str().unwrap(),
        ],
    );

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("pipeline latency 2 initiation 1 {"),
        "stderr:\n{stderr}"
    );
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
fn ast_json_counter_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/counter.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value =
        serde_json::from_str(include_str!("../../../tests/golden/ast_counter.json"))
            .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_ready_valid_pass_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/ready_valid_pass.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_ready_valid_pass.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_saturating_add_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/saturating_add.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_saturating_add.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_ready_valid_fire_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/ready_valid_fire.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_ready_valid_fire.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_ready_valid_when_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/ready_valid_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_ready_valid_when.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_seq_when_else_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/seq_when_else.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value =
        serde_json::from_str(include_str!("../../../tests/golden/ast_seq_when_else.json"))
            .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_seq_when_else_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/seq_when_else_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_seq_when_else_memory.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_seq_else_if_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/seq_else_if.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value =
        serde_json::from_str(include_str!("../../../tests/golden/ast_seq_else_if.json"))
            .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_nested_seq_when_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/nested_seq_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_nested_seq_when.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_deep_nested_seq_when_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/deep_nested_seq_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_deep_nested_seq_when.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_nested_sync_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/nested_sync_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_nested_sync_memory.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_guarded_sync_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/guarded_sync_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_guarded_sync_memory.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_single_port_mem_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/single_port_mem.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_single_port_mem.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_fsm_minimal_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/fsm_minimal.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value =
        serde_json::from_str(include_str!("../../../tests/golden/ast_fsm_minimal.json"))
            .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_fsm_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/fsm_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value =
        serde_json::from_str(include_str!("../../../tests/golden/ast_fsm_memory.json"))
            .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_fsm_memory_guarded_matches_golden() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/fsm_memory_guarded.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let actual: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");
    let expected: Value = serde_json::from_str(include_str!(
        "../../../tests/golden/ast_fsm_memory_guarded.json"
    ))
    .expect("golden JSON should parse");

    assert_eq!(actual, expected);
}

#[test]
fn ast_json_parse_error_fails_without_output() {
    let output = run_from_workspace("ravel", &["ast-json", "examples/ready_valid_pipeline.rvl"]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("pipeline latency 2 initiation 1 {"),
        "stderr:\n{stderr}"
    );
}

#[test]
fn format_counter_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/counter.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_counter.rvl")
    );
}

#[test]
fn format_ready_valid_pass_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/ready_valid_pass.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_ready_valid_pass.rvl")
    );
}

#[test]
fn format_ready_valid_fire_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/ready_valid_fire.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_ready_valid_fire.rvl")
    );
}

#[test]
fn format_ready_valid_when_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/ready_valid_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_ready_valid_when.rvl")
    );
}

#[test]
fn format_seq_when_else_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/seq_when_else.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_seq_when_else.rvl")
    );
}

#[test]
fn format_seq_when_else_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/seq_when_else_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_seq_when_else_memory.rvl")
    );
}

#[test]
fn format_seq_else_if_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/seq_else_if.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_seq_else_if.rvl")
    );
}

#[test]
fn format_nested_seq_when_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/nested_seq_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_nested_seq_when.rvl")
    );
}

#[test]
fn format_deep_nested_seq_when_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/deep_nested_seq_when.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_deep_nested_seq_when.rvl")
    );
}

#[test]
fn format_nested_sync_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/nested_sync_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_nested_sync_memory.rvl")
    );
}

#[test]
fn format_fsm_minimal_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/fsm_minimal.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_fsm_minimal.rvl")
    );
}

#[test]
fn format_fsm_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/fsm_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_fsm_memory.rvl")
    );
}

#[test]
fn format_fsm_memory_guarded_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/fsm_memory_guarded.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_fsm_memory_guarded.rvl")
    );
}

#[test]
fn format_guarded_sync_memory_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/guarded_sync_memory.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_guarded_sync_memory.rvl")
    );
}

#[test]
fn format_saturating_add_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/saturating_add.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_saturating_add.rvl")
    );
}

#[test]
fn format_single_port_mem_matches_golden() {
    let output = run_from_workspace("ravel", &["format", "examples/single_port_mem.rvl"]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    assert_eq!(
        stdout(&output),
        include_str!("../../../tests/golden/format_single_port_mem.rvl")
    );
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
    let output = run_from_workspace("ravel", &["format", "examples/ready_valid_pipeline.rvl"]);

    assert_failed_with_empty_stdout(&output);
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("pipeline latency 2 initiation 1 {"),
        "stderr:\n{stderr}"
    );
}
