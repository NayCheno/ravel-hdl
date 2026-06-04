use std::path::{Path, PathBuf};

use serde_json::Value;

pub fn workspace_path(path: impl AsRef<Path>) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join(path)
}

pub fn workspace_root() -> PathBuf {
    workspace_path("")
}

fn current_gate_examples_matching(command: Option<&str>) -> Vec<String> {
    let status_path = workspace_path("examples/status.json");
    let payload: Value = serde_json::from_str(
        &std::fs::read_to_string(status_path).expect("examples/status.json should be readable"),
    )
    .expect("examples/status.json should parse");
    let entries = payload["examples"]
        .as_array()
        .expect("examples/status.json examples should be an array");
    let mut examples = Vec::new();

    for entry in entries {
        let path = entry["path"]
            .as_str()
            .expect("example path should be a string");
        let status = entry["status"]
            .as_str()
            .expect("example status should be a string");
        let commands = entry["validation_commands"]
            .as_array()
            .expect("validation_commands should be an array");
        let is_current_gate = matches!(status, "phase0_mvp_gate" | "limited_current_gate");
        let has_command = match command {
            Some(expected) => commands
                .iter()
                .any(|value| value.as_str() == Some(expected)),
            None => true,
        };

        if is_current_gate && has_command {
            examples.push(path.to_owned());
        }
    }

    examples
}

#[allow(dead_code)]
pub fn current_gate_examples() -> Vec<String> {
    let examples = current_gate_examples_matching(None);
    assert!(
        !examples.is_empty(),
        "examples/status.json should list at least one current gate"
    );
    examples
}

pub fn current_gate_examples_with_command(command: &str) -> Vec<String> {
    let examples = current_gate_examples_matching(Some(command));
    assert!(
        !examples.is_empty(),
        "examples/status.json should list at least one current gate for `{command}`"
    );
    examples
}
