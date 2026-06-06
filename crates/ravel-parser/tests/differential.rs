use std::path::{Path, PathBuf};

use ravel_ast::{Module, SeqBlock, SeqWhen};
use ravel_parser::{
    parse_block_tree, parse_module, parse_module_header_v1, parse_module_legacy, parse_modules,
    BlockItem, BlockKind,
};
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

    assert!(
        examples.len() >= 33,
        "differential parser harness should cover the current gates plus any graduated C1 gates"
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

#[derive(Debug, Default, PartialEq, Eq)]
struct BlockTreeShape {
    modules: usize,
    enums: usize,
    combs: usize,
    seqs: usize,
    matches: usize,
    match_arms: usize,
    unknowns: usize,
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

fn block_tree_shape(items: &[BlockItem]) -> BlockTreeShape {
    let mut shape = BlockTreeShape::default();
    collect_block_tree_shape(items, &mut shape);
    shape
}

fn collect_block_tree_shape(items: &[BlockItem], shape: &mut BlockTreeShape) {
    for item in items {
        let BlockItem::Block(block) = item else {
            continue;
        };
        match block.kind {
            BlockKind::Module => shape.modules += 1,
            BlockKind::Enum => shape.enums += 1,
            BlockKind::Comb => shape.combs += 1,
            BlockKind::Seq => shape.seqs += 1,
            BlockKind::Match => shape.matches += 1,
            BlockKind::MatchArm => shape.match_arms += 1,
            BlockKind::Unknown => shape.unknowns += 1,
            BlockKind::When
            | BlockKind::Else
            | BlockKind::Instance
            | BlockKind::Property
            | BlockKind::Qor
            | BlockKind::Pipeline
            | BlockKind::Stage
            | BlockKind::Tune => {}
        }
        collect_block_tree_shape(&block.items, shape);
    }
}

fn root_module_names(items: &[BlockItem]) -> Vec<&str> {
    items
        .iter()
        .filter_map(|item| {
            let BlockItem::Block(block) = item else {
                return None;
            };
            (block.kind == BlockKind::Module)
                .then_some(block.name.as_deref())
                .flatten()
        })
        .collect()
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
fn public_parser_covers_current_gate_compile_units() {
    for path in current_gate_examples() {
        let source = std::fs::read_to_string(workspace_path(&path))
            .unwrap_or_else(|err| panic!("{path} should be readable: {err}"));
        let modules = parse_modules(&source, &path)
            .unwrap_or_else(|err| panic!("public parser failed for {path}: {err}"));

        assert!(!modules.is_empty(), "parser returned no modules for {path}");
        if modules.len() == 1 {
            let public = parse_module(&source, &path)
                .unwrap_or_else(|err| panic!("single-module parser failed for {path}: {err}"));
            let legacy = parse_module_legacy(&source, &path)
                .unwrap_or_else(|err| panic!("legacy parser failed for {path}: {err}"));

            assert_eq!(
                module_shape(&public),
                module_shape(&legacy),
                "parser shape mismatch for {path}"
            );
            assert_eq!(public, legacy, "parser AST mismatch for {path}");
            assert_eq!(
                modules[0], legacy,
                "compile-unit parser changed single-module AST for {path}"
            );
        }
    }
}

#[test]
fn parser_v1_block_tree_covers_current_gates() {
    for path in current_gate_examples() {
        let source = std::fs::read_to_string(workspace_path(&path))
            .unwrap_or_else(|err| panic!("{path} should be readable: {err}"));
        let modules = parse_modules(&source, &path)
            .unwrap_or_else(|err| panic!("parser failed for {path}: {err}"));
        let header_name = parse_module_header_v1(&source)
            .unwrap_or_else(|err| panic!("parser v1 header failed for {path}: {err:?}"));
        assert_eq!(
            header_name, modules[0].name,
            "parser v1 header module mismatch for {path}"
        );
        let module_shapes: Vec<ModuleShape> = modules.iter().map(module_shape).collect();
        let tree = parse_block_tree(&source, &path)
            .unwrap_or_else(|err| panic!("parser v1 block tree failed for {path}: {err}"));
        let tree_shape = block_tree_shape(&tree.items);

        assert_eq!(
            root_module_names(&tree.items),
            modules
                .iter()
                .map(|module| module.name.as_str())
                .collect::<Vec<_>>(),
            "parser v1 block tree module root mismatch for {path}"
        );
        assert_eq!(
            tree_shape.modules,
            modules.len(),
            "module count mismatch for {path}"
        );
        assert_eq!(
            tree_shape.unknowns, 0,
            "parser v1 block tree produced unknown blocks for {path}"
        );
        assert_eq!(
            tree_shape.enums,
            module_shapes.iter().map(|shape| shape.enums).sum::<usize>(),
            "enum block count mismatch for {path}"
        );
        assert_eq!(
            tree_shape.combs,
            module_shapes.iter().map(|shape| shape.combs).sum::<usize>(),
            "comb block count mismatch for {path}"
        );
        assert_eq!(
            tree_shape.seqs,
            module_shapes.iter().map(|shape| shape.seqs).sum::<usize>(),
            "seq block count mismatch for {path}"
        );
        assert_eq!(
            tree_shape.matches,
            module_shapes
                .iter()
                .map(|shape| shape.seq_matches)
                .sum::<usize>(),
            "match block count mismatch for {path}"
        );
        assert_eq!(
            tree_shape.match_arms,
            modules
                .iter()
                .flat_map(|module| &module.seqs)
                .flat_map(|seq| &seq.matches)
                .map(|seq_match| seq_match.arms.len())
                .sum::<usize>(),
            "match arm count mismatch for {path}"
        );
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
