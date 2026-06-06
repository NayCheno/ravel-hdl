use std::path::{Path, PathBuf};

use ravel_ast::{Module, SeqBlock, SeqWhen};
use ravel_parser::{parse_module, parse_module_legacy};
use serde_json::Value;

fn workspace_path(path: impl AsRef<Path>) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .join(path)
}

fn current_gate_examples() -> Vec<String> {
    let status_path = workspace_path("examples/status.json");
    let payload: Value = serde_json::from_str(
        &std::fs::read_to_string(status_path).expect("examples/status.json should be readable"),
    )
    .expect("examples/status.json should parse");
    let entries = payload["examples"]
        .as_array()
        .expect("examples/status.json examples should be an array");
    let examples: Vec<String> = entries
        .iter()
        .filter_map(|entry| {
            let status = entry["status"].as_str()?;
            let path = entry["path"].as_str()?;
            matches!(status, "phase0_mvp_gate" | "limited_current_gate").then(|| path.to_owned())
        })
        .collect();

    assert_eq!(
        examples.len(),
        33,
        "differential parser harness should cover all current gates"
    );
    examples
}

#[derive(Debug, PartialEq, Eq)]
struct ModuleShape {
    name: String,
    ports: usize,
    streams: usize,
    enums: usize,
    params: usize,
    regs: usize,
    wires: usize,
    memories: usize,
    combs: usize,
    comb_assigns: usize,
    seqs: usize,
    seq_assigns: usize,
    seq_whens: usize,
    seq_matches: usize,
    memory_writes: usize,
    memory_reads: usize,
    drives: usize,
    assertions: usize,
}

fn module_shape(module: &Module) -> ModuleShape {
    let (seq_assigns, seq_whens, seq_matches, memory_writes, memory_reads) =
        module.seqs.iter().fold((0, 0, 0, 0, 0), |acc, seq| {
            let seq_shape = seq_shape(seq);
            (
                acc.0 + seq_shape.0,
                acc.1 + seq_shape.1,
                acc.2 + seq_shape.2,
                acc.3 + seq_shape.3,
                acc.4 + seq_shape.4,
            )
        });

    ModuleShape {
        name: module.name.clone(),
        ports: module.ports.len(),
        streams: module.streams.len(),
        enums: module.enums.len(),
        params: module.params.len(),
        regs: module.regs.len(),
        wires: module.wires.len(),
        memories: module.memories.len(),
        combs: module.combs.len(),
        comb_assigns: module.combs.iter().map(|comb| comb.assigns.len()).sum(),
        seqs: module.seqs.len(),
        seq_assigns,
        seq_whens,
        seq_matches,
        memory_writes,
        memory_reads,
        drives: module.drives.len(),
        assertions: module.assertions.len(),
    }
}

fn seq_shape(seq: &SeqBlock) -> (usize, usize, usize, usize, usize) {
    let mut assigns = seq.assigns.len();
    let mut whens = 0;
    let matches = seq.matches.len();
    let mut memory_writes = seq.memory_writes.len();
    let mut memory_reads = seq.memory_reads.len();

    for when in &seq.whens {
        let shape = when_shape(when);
        assigns += shape.0;
        whens += shape.1;
        memory_writes += shape.2;
        memory_reads += shape.3;
    }
    for seq_match in &seq.matches {
        for arm in &seq_match.arms {
            assigns += arm.assigns.len();
            memory_writes += arm.memory_writes.len();
            memory_reads += arm.memory_reads.len();
            for when in &arm.whens {
                let shape = when_shape(when);
                assigns += shape.0;
                whens += shape.1;
                memory_writes += shape.2;
                memory_reads += shape.3;
            }
        }
    }

    (assigns, whens, matches, memory_writes, memory_reads)
}

fn when_shape(when: &SeqWhen) -> (usize, usize, usize, usize) {
    let mut assigns = when.assigns.len() + when.else_assigns.len();
    let mut whens = 1;
    let mut memory_writes = when.memory_writes.len() + when.else_memory_writes.len();
    let mut memory_reads = when.memory_reads.len() + when.else_memory_reads.len();

    for nested in when.whens.iter().chain(when.else_whens.iter()) {
        let shape = when_shape(nested);
        assigns += shape.0;
        whens += shape.1;
        memory_writes += shape.2;
        memory_reads += shape.3;
    }

    (assigns, whens, memory_writes, memory_reads)
}

#[test]
fn public_parser_matches_legacy_parser_for_current_gates() {
    for path in current_gate_examples() {
        let source = std::fs::read_to_string(workspace_path(&path))
            .unwrap_or_else(|err| panic!("{path} should be readable: {err}"));
        let public = parse_module(&source, &path)
            .unwrap_or_else(|err| panic!("public parser failed for {path}: {err}"));
        let legacy = parse_module_legacy(&source, &path)
            .unwrap_or_else(|err| panic!("legacy parser failed for {path}: {err}"));

        assert_eq!(
            module_shape(&public),
            module_shape(&legacy),
            "parser shape mismatch for {path}"
        );
        assert_eq!(public, legacy, "parser AST mismatch for {path}");
    }
}

#[test]
fn parser_phase_diagnostics_are_stable_for_reserved_syntax() {
    let cases = [
        ("examples/invalid/unsupported_enum_decl.rvl", "RVL0008"),
        (
            "examples/invalid/unsupported_memory_method_statement.rvl",
            "RVL0010",
        ),
        ("examples/invalid/unsupported_seq_when_else.rvl", "RVL0006"),
        ("examples/invalid/unterminated_module.rvl", "RVL0004"),
    ];

    for (path, expected_code) in cases {
        let source = std::fs::read_to_string(workspace_path(path))
            .unwrap_or_else(|err| panic!("{path} should be readable: {err}"));
        let err = parse_module_legacy(&source, path)
            .expect_err("reserved syntax fixture should stay a parse error");
        let diagnostic = err.to_diagnostic(path);

        assert_eq!(
            diagnostic.code, expected_code,
            "parser diagnostic code changed for {path}"
        );
    }
}
