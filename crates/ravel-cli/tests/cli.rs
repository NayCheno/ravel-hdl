use std::path::{Path, PathBuf};
use std::process::{Command, Output};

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
fn check_advanced_example_without_json_returns_parse_error() {
    let advanced_example = workspace_path("examples/ready_valid_pipeline.rvl");
    let output = run("ravel", &["check", advanced_example.to_str().unwrap()]);

    assert!(!output.status.success(), "stdout:\n{}", stdout(&output));
    let stderr = stderr(&output);
    assert!(stderr.contains("BadLine"), "stderr:\n{stderr}");
    assert!(
        stderr.contains("stream in: input ready_valid<u32>;"),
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
fn ast_json_counter_is_valid_json() {
    let counter = workspace_path("examples/counter.rvl");
    let output = run("ravel", &["ast-json", counter.to_str().unwrap()]);

    assert!(output.status.success(), "stderr:\n{}", stderr(&output));
    let payload: Value = serde_json::from_slice(&output.stdout).expect("stdout should be JSON");

    assert_eq!(payload["name"], "Counter");
    assert_eq!(payload["ports"].as_array().expect("ports array").len(), 4);
    assert_eq!(payload["regs"].as_array().expect("regs array").len(), 1);
    assert_eq!(payload["seqs"].as_array().expect("seqs array").len(), 1);
    assert_eq!(payload["drives"].as_array().expect("drives array").len(), 1);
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
