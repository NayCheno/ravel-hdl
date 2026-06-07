use std::collections::{BTreeSet, HashMap};
use std::fs;
use std::path::PathBuf;

use clap::{Parser, Subcommand};
use ravel_diagnostics::Diagnostic;

#[derive(Parser, Debug)]
#[command(name = "ravel")]
#[command(about = "RavelHDL compiler prototype", long_about = None)]
struct Cli {
    #[command(subcommand)]
    command: Command,
}

#[derive(Subcommand, Debug)]
enum Command {
    Check {
        file: PathBuf,
        #[arg(long)]
        json: bool,
    },
    EmitSv {
        file: PathBuf,
        #[arg(short, long)]
        output: Option<PathBuf>,
        #[arg(long)]
        trace_comments: bool,
    },
    AstJson {
        file: PathBuf,
    },
    ParseTreeJson {
        file: PathBuf,
        #[arg(short, long)]
        output: Option<PathBuf>,
    },
    Format {
        file: PathBuf,
    },
    TraceJson {
        file: PathBuf,
        #[arg(short, long)]
        output: Option<PathBuf>,
    },
    TypedAstJson {
        file: PathBuf,
        #[arg(short, long)]
        output: Option<PathBuf>,
    },
    SvTraceJson {
        file: PathBuf,
        #[arg(short, long)]
        output: Option<PathBuf>,
    },
}

pub fn run() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();
    match cli.command {
        Command::Check { file, json } => {
            let src = fs::read_to_string(&file)?;
            let file_name = file.to_string_lossy().to_string();
            let modules = match ravel_parser::parse_modules(&src, &file_name) {
                Ok(modules) => modules,
                Err(err) if json => {
                    print_check_json(false, "parse", vec![err.to_diagnostic(&file_name)])?;
                    return Ok(());
                }
                Err(err) => return Err(Box::new(err)),
            };
            let diagnostics = ravel_check::check_compile_unit(&modules);
            if json {
                print_check_json(diagnostics.is_empty(), "check", diagnostics)?;
            } else if diagnostics.is_empty() {
                println!("ok");
            } else {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
        }
        Command::EmitSv {
            file,
            output,
            trace_comments,
        } => {
            let src = fs::read_to_string(&file)?;
            let file_name = file.to_string_lossy().to_string();
            let modules = ravel_parser::parse_modules(&src, &file_name)?;
            let diagnostics = ravel_check::check_compile_unit(&modules);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            let diagnostics = ravel_emit_sv::check_emit_supported_compile_unit(&modules);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            let sv = if trace_comments {
                if modules.len() != 1 {
                    return Err(
                        "emit-sv --trace-comments currently requires a single module".into(),
                    );
                }
                let module = modules
                    .first()
                    .expect("parse_modules returned at least one module")
                    .clone();
                let canonical = ravel_ir::canonicalize(module.clone());
                ravel_emit_sv::emit_systemverilog_with_trace(&module, &canonical.trace_map)
            } else {
                ravel_emit_sv::emit_systemverilog_compile_unit(&modules)
            };
            if let Some(output) = output {
                if let Some(parent) = output.parent() {
                    if !parent.as_os_str().is_empty() {
                        fs::create_dir_all(parent)?;
                    }
                }
                fs::write(output, sv)?;
            } else {
                print!("{}", sv);
            }
        }
        Command::AstJson { file } => {
            let modules = load_modules(&file)?;
            if modules.len() == 1 {
                println!("{}", serde_json::to_string_pretty(&modules[0])?);
            } else {
                let payload = serde_json::json!({
                    "schema": "ravel.ast_compile_unit.v1",
                    "modules": modules,
                });
                println!("{}", serde_json::to_string_pretty(&payload)?);
            }
        }
        Command::ParseTreeJson { file, output } => {
            let src = fs::read_to_string(&file)?;
            let file_name = file.to_string_lossy().to_string();
            let tree = ravel_parser::parse_block_tree(&src, &file_name)?;
            let payload = build_parse_tree_json(&file_name, &tree);
            let json = serde_json::to_string_pretty(&payload)?;
            if let Some(output) = output {
                if let Some(parent) = output.parent() {
                    if !parent.as_os_str().is_empty() {
                        fs::create_dir_all(parent)?;
                    }
                }
                fs::write(output, json)?;
            } else {
                println!("{json}");
            }
        }
        Command::TypedAstJson { file, output } => {
            let modules = load_modules(&file)?;
            let typed = build_typed_ast_output(&modules);
            let json = serde_json::to_string_pretty(&typed)?;
            if let Some(output) = output {
                fs::write(output, json)?;
            } else {
                println!("{}", json);
            }
        }
        Command::Format { file } => {
            let modules = load_modules(&file)?;
            let diagnostics = ravel_check::check_compile_unit(&modules);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            print!("{}", ravel_format::format_modules(&modules));
        }
        Command::TraceJson { file, output } => {
            let modules = load_modules(&file)?;
            let trace_map = if modules.len() == 1 {
                ravel_ir::canonicalize(
                    modules
                        .into_iter()
                        .next()
                        .expect("parse_modules returned at least one module"),
                )
                .trace_map
            } else {
                ravel_ir::canonicalize_compile_unit(modules).trace_map
            };
            let trace_json = serde_json::to_string_pretty(&trace_map)?;
            if let Some(output) = output {
                if let Some(parent) = output.parent() {
                    if !parent.as_os_str().is_empty() {
                        fs::create_dir_all(parent)?;
                    }
                }
                fs::write(&output, trace_json)?;
            } else {
                println!("{}", trace_json);
            }
        }
        Command::SvTraceJson { file, output } => {
            let modules = load_modules(&file)?;
            let sidecar = build_sv_trace_sidecar(modules, file.display().to_string());
            let trace_json = serde_json::to_string_pretty(&sidecar)?;
            if let Some(output) = output {
                if let Some(parent) = output.parent() {
                    if !parent.as_os_str().is_empty() {
                        fs::create_dir_all(parent)?;
                    }
                }
                fs::write(&output, trace_json)?;
            } else {
                println!("{}", trace_json);
            }
        }
    }
    Ok(())
}

fn build_parse_tree_json(source: &str, tree: &ravel_parser::BlockTree) -> serde_json::Value {
    serde_json::json!({
        "schema": "ravel.parser_v1_block_tree.v1",
        "source": source,
        "items": tree.items.iter().map(block_item_json).collect::<Vec<_>>(),
    })
}

fn block_item_json(item: &ravel_parser::BlockItem) -> serde_json::Value {
    match item {
        ravel_parser::BlockItem::Block(block) => {
            serde_json::json!({
                "kind": "block",
                "block_kind": format!("{:?}", block.kind),
                "name": block.name.as_deref(),
                "span": span_json(&block.span),
                "header_tokens": block.header.iter().map(token_json).collect::<Vec<_>>(),
                "items": block.items.iter().map(block_item_json).collect::<Vec<_>>(),
            })
        }
        ravel_parser::BlockItem::Statement(statement) => {
            serde_json::json!({
                "kind": "statement",
                "span": span_json(&statement.span),
                "tokens": statement.tokens.iter().map(token_json).collect::<Vec<_>>(),
                "text": statement
                    .tokens
                    .iter()
                    .map(|token| token.text.as_str())
                    .collect::<Vec<_>>()
                    .join(" "),
            })
        }
    }
}

fn token_json(token: &ravel_parser::Token) -> serde_json::Value {
    let (kind, value) = match &token.kind {
        ravel_parser::TokenKind::Keyword(value) => ("keyword", value.as_str()),
        ravel_parser::TokenKind::Ident(value) => ("ident", value.as_str()),
        ravel_parser::TokenKind::Literal(value) => ("literal", value.as_str()),
        ravel_parser::TokenKind::Operator(value) => ("operator", value.as_str()),
        ravel_parser::TokenKind::Delimiter(_) => ("delimiter", token.text.as_str()),
    };
    serde_json::json!({
        "kind": kind,
        "value": value,
        "text": token.text.as_str(),
        "span": span_json(&token.span),
    })
}

fn span_json(span: &ravel_span::Span) -> serde_json::Value {
    serde_json::json!({
        "file": span.file.as_str(),
        "start": span.start,
        "end": span.end,
        "line": span.line,
        "column": span.column,
    })
}

fn print_check_json(
    ok: bool,
    phase: &str,
    diagnostics: Vec<Diagnostic>,
) -> Result<(), serde_json::Error> {
    let payload = serde_json::json!({
        "ok": ok,
        "phase": phase,
        "diagnostics": diagnostics,
    });
    println!("{}", serde_json::to_string_pretty(&payload)?);
    Ok(())
}

fn load_modules(file: &PathBuf) -> Result<Vec<ravel_ast::Module>, Box<dyn std::error::Error>> {
    let src = fs::read_to_string(file)?;
    let file_name = file.to_string_lossy().to_string();
    Ok(ravel_parser::parse_modules(&src, &file_name)?)
}

fn build_typed_ast_output(modules: &[ravel_ast::Module]) -> serde_json::Value {
    if modules.len() == 1 {
        return build_typed_ast_summary(&modules[0]);
    }

    let module_summaries: Vec<_> = modules.iter().map(build_typed_ast_summary).collect();
    serde_json::json!({
        "schema": "ravel.typed_ast_compile_unit_summary.v1",
        "modules": module_summaries,
    })
}

fn build_sv_trace_sidecar(modules: Vec<ravel_ast::Module>, source: String) -> serde_json::Value {
    if modules.len() == 1 {
        let canonical = ravel_ir::canonicalize(
            modules
                .into_iter()
                .next()
                .expect("parse_modules returned at least one module"),
        );
        let sv = ravel_emit_sv::emit_systemverilog(&canonical.module);
        return sv_trace_sidecar_from_ranges(
            source,
            &canonical.trace_map,
            vec![(0, canonical.trace_map.clone(), sv)],
        );
    }

    let canonical = ravel_ir::canonicalize_compile_unit(modules);
    let canonical_modules: Vec<_> = canonical
        .modules
        .iter()
        .map(|module| module.module.clone())
        .collect();
    let mut segments = Vec::new();
    let mut line_offset = 0usize;
    for (index, module) in canonical.modules.iter().enumerate() {
        let sv = ravel_emit_sv::emit_systemverilog_module_in_compile_unit(
            &module.module,
            &canonical_modules,
        );
        segments.push((line_offset, module.trace_map.clone(), sv.clone()));
        line_offset += sv.lines().count();
        if index + 1 != canonical.modules.len() {
            line_offset += 1;
        }
    }

    sv_trace_sidecar_from_ranges(source, &canonical.trace_map, segments)
}

fn sv_trace_sidecar_from_ranges(
    source: String,
    trace_map: &ravel_ir::TraceMap,
    sv_segments: Vec<(usize, ravel_ir::TraceMap, String)>,
) -> serde_json::Value {
    let mut ranges_by_id: HashMap<u64, ravel_emit_sv::SvLineRange> = HashMap::new();
    for (offset, segment_trace_map, sv) in sv_segments {
        for mut range in ravel_emit_sv::compute_sv_line_ranges(&sv, &segment_trace_map) {
            range.sv_line_start += offset;
            range.sv_line_end += offset;
            ranges_by_id.insert(range.intent_id, range);
        }
    }

    let entries: Vec<_> = trace_map
        .entries
        .values()
        .map(|e| {
            let mut entry = serde_json::json!({
                "intent_id": e.id.0,
                "kind": format!("{:?}", e.kind),
                "source_file": e.span.file,
                "source_line": e.span.line,
                "name": e.name,
            });
            if let Some(r) = ranges_by_id.get(&e.id.0) {
                entry["sv_line_start"] = serde_json::json!(r.sv_line_start);
                entry["sv_line_end"] = serde_json::json!(r.sv_line_end);
                entry["sv_text_hash"] = serde_json::json!(r.sv_text_hash);
            }
            entry
        })
        .collect();

    serde_json::json!({
        "schema": "ravel.sv_trace.v1",
        "source": source,
        "entries": entries,
    })
}

/// Build a typed expression summary for the typed-ast-json command.
fn build_typed_ast_summary(module: &ravel_ast::Module) -> serde_json::Value {
    let symbols = ravel_ir::TypedScope::from_module(module);
    let mut assignments: Vec<serde_json::Value> = Vec::new();
    let mut drives: Vec<serde_json::Value> = Vec::new();
    let mut memory_writes: Vec<serde_json::Value> = Vec::new();
    let mut memory_reads: Vec<serde_json::Value> = Vec::new();
    let mut conditions: Vec<serde_json::Value> = Vec::new();
    let mut match_subjects: Vec<serde_json::Value> = Vec::new();
    let mut assertions: Vec<serde_json::Value> = Vec::new();

    for seq in &module.seqs {
        for a in &seq.assigns {
            assignments.push(assignment_entry(
                &a.lhs,
                &a.lhs_target,
                &a.rhs,
                &a.rhs_expr,
                &symbols,
                &a.span,
            ));
        }
        for w in &seq.whens {
            collect_when_typed(
                w,
                &symbols,
                &mut assignments,
                &mut memory_writes,
                &mut memory_reads,
                &mut conditions,
            );
        }
        for m in &seq.matches {
            collect_match_typed(
                m,
                &symbols,
                &mut assignments,
                &mut memory_writes,
                &mut memory_reads,
                &mut conditions,
                &mut match_subjects,
            );
        }
    }
    for d in &module.drives {
        drives.push(assignment_entry(
            &d.lhs,
            &d.lhs_target,
            &d.rhs,
            &d.rhs_expr,
            &symbols,
            &d.span,
        ));
    }
    for comb in &module.combs {
        for a in &comb.assigns {
            assignments.push(assignment_entry(
                &a.lhs,
                &a.lhs_target,
                &a.rhs,
                &a.rhs_expr,
                &symbols,
                &a.span,
            ));
        }
    }
    for a in &module.assertions {
        assertions.push(serde_json::json!({
            "property": a.property,
            "property_expr_kind": expr_kind_name(&a.property_expr),
            "property_expr": typed_expr_json(&a.property_expr, &symbols),
            "span": span_json(&a.span),
        }));
    }

    let mut summary = serde_json::json!({
        "schema": "ravel.typed_ast_summary.v1",
        "module": module.name,
        "assignments": assignments,
        "drives": drives,
        "memory_writes": memory_writes,
        "memory_reads": memory_reads,
        "conditions": conditions,
        "match_subjects": match_subjects,
        "assertions": assertions,
    });
    if !module.params.is_empty() {
        summary["param_dependencies"] = serde_json::json!(param_dependency_entries(module));
    }
    summary
}

fn param_dependency_entries(module: &ravel_ast::Module) -> Vec<serde_json::Value> {
    let param_names: BTreeSet<&str> = module
        .params
        .iter()
        .map(|param| param.name.as_str())
        .collect();

    module
        .params
        .iter()
        .map(|param| {
            let depends_on: Vec<String> = param
                .value_expr
                .as_ref()
                .map(|expr| {
                    expr.identifier_refs()
                        .into_iter()
                        .filter(|name| param_names.contains(*name) && *name != param.name.as_str())
                        .map(str::to_string)
                        .collect::<BTreeSet<_>>()
                        .into_iter()
                        .collect()
                })
                .unwrap_or_default();

            serde_json::json!({
                "name": param.name,
                "type": ravel_ir::type_label(&param.ty),
                "value": param.value,
                "const_value": param.const_value,
                "depends_on": depends_on,
            })
        })
        .collect()
}

fn assignment_entry(
    lhs: &str,
    lhs_target: &Option<ravel_ast::TargetRef>,
    rhs: &str,
    rhs_expr: &Option<ravel_ast::Expr>,
    symbols: &ravel_ir::TypedScope,
    span: &ravel_span::Span,
) -> serde_json::Value {
    let lhs_type = lhs_target
        .as_ref()
        .and_then(|target| symbols.type_of_label(&target.label()))
        .or_else(|| symbols.type_of_label(lhs))
        .cloned();
    let rhs_type = rhs_expr
        .as_ref()
        .and_then(|expr| symbols.infer_expr_type(expr));
    let assignment_compatibility = match (lhs_type.as_ref(), rhs_type.as_ref()) {
        (Some(lhs), Some(rhs)) => ravel_ir::assignment_compatibility(lhs, rhs),
        _ => ravel_ir::AssignmentCompatibility::Unknown,
    };
    let mut entry = serde_json::json!({
        "lhs": lhs,
        "rhs": rhs,
        "span": span_json(span),
        "rhs_expr_kind": expr_kind_name(rhs_expr),
        "rhs_expr": typed_expr_json(rhs_expr, symbols),
        "lhs_type": type_label_opt(lhs_type.as_ref()),
        "rhs_type": type_label_opt(rhs_type.as_ref()),
        "assignment_compatibility": assignment_compatibility.label(),
        "assignment_policy": ravel_ir::assignment_policy(
            lhs_type.as_ref(),
            rhs_type.as_ref(),
            rhs_expr.as_ref(),
        ),
    });
    if let Some(ref t) = lhs_target {
        entry["lhs_expr_kind"] = serde_json::json!(ravel_ir::target_kind(t));
    }
    entry
}

fn expr_kind_name(expr: &Option<ravel_ast::Expr>) -> String {
    expr.as_ref()
        .map(|expr| ravel_ir::expr_kind(expr).to_string())
        .unwrap_or_else(|| "Raw".to_string())
}

fn typed_expr_json(
    expr: &Option<ravel_ast::Expr>,
    symbols: &ravel_ir::TypedScope,
) -> serde_json::Value {
    let Some(expr) = expr else {
        return serde_json::json!({
            "kind": "Raw",
            "type": null,
            "width": null,
            "signedness": "unknown",
            "constant": null,
        });
    };
    typed_expr_node_json(expr, symbols)
}

fn typed_expr_node_json(
    expr: &ravel_ast::Expr,
    symbols: &ravel_ir::TypedScope,
) -> serde_json::Value {
    let ty = symbols.infer_expr_type(expr);
    let mut payload = serde_json::json!({
        "kind": ravel_ir::expr_kind(expr),
        "type": type_label_opt(ty.as_ref()),
        "width": ty.as_ref().and_then(ravel_ir::type_width),
        "signedness": ty.as_ref().map(ravel_ir::type_signedness).unwrap_or("unknown"),
        "constant": symbols.infer_expr_constant(expr),
    });
    add_typed_expr_shape_metadata(&mut payload, expr);
    let children = typed_expr_children_json(expr, symbols);
    if !children.is_empty() {
        payload["children"] = serde_json::Value::Array(children);
    }
    payload
}

fn add_typed_expr_shape_metadata(payload: &mut serde_json::Value, expr: &ravel_ast::Expr) {
    match expr {
        ravel_ast::Expr::Ident(name) => payload["name"] = serde_json::json!(name),
        ravel_ast::Expr::IntLiteral(value) => payload["literal"] = serde_json::json!(value),
        ravel_ast::Expr::BoolLiteral(value) => payload["literal"] = serde_json::json!(value),
        ravel_ast::Expr::Unary { op, .. } => {
            payload["op"] = serde_json::json!(unary_op_label(*op));
        }
        ravel_ast::Expr::Binary { op, .. } => {
            payload["op"] = serde_json::json!(binary_op_label(*op));
        }
        ravel_ast::Expr::Ternary { .. } => {}
        ravel_ast::Expr::FieldAccess { field, .. } => payload["field"] = serde_json::json!(field),
        ravel_ast::Expr::MethodCall { method, .. } => {
            payload["method"] = serde_json::json!(method);
        }
        ravel_ast::Expr::Call { callee, .. } => payload["callee"] = serde_json::json!(callee),
    }
}

fn unary_op_label(op: ravel_ast::UnaryOp) -> &'static str {
    match op {
        ravel_ast::UnaryOp::Not => "!",
        ravel_ast::UnaryOp::BitNot => "~",
    }
}

fn binary_op_label(op: ravel_ast::BinaryOp) -> &'static str {
    match op {
        ravel_ast::BinaryOp::Add => "+",
        ravel_ast::BinaryOp::Sub => "-",
        ravel_ast::BinaryOp::Mul => "*",
        ravel_ast::BinaryOp::Div => "/",
        ravel_ast::BinaryOp::Mod => "%",
        ravel_ast::BinaryOp::Shl => "<<",
        ravel_ast::BinaryOp::Shr => ">>",
        ravel_ast::BinaryOp::BitAnd => "&",
        ravel_ast::BinaryOp::BitOr => "|",
        ravel_ast::BinaryOp::BitXor => "^",
        ravel_ast::BinaryOp::Eq => "==",
        ravel_ast::BinaryOp::NotEq => "!=",
        ravel_ast::BinaryOp::Lt => "<",
        ravel_ast::BinaryOp::Le => "<=",
        ravel_ast::BinaryOp::Gt => ">",
        ravel_ast::BinaryOp::Ge => ">=",
        ravel_ast::BinaryOp::And => "&&",
        ravel_ast::BinaryOp::Or => "||",
    }
}

fn typed_expr_children_json(
    expr: &ravel_ast::Expr,
    symbols: &ravel_ir::TypedScope,
) -> Vec<serde_json::Value> {
    match expr {
        ravel_ast::Expr::Ident(_)
        | ravel_ast::Expr::IntLiteral(_)
        | ravel_ast::Expr::BoolLiteral(_) => Vec::new(),
        ravel_ast::Expr::Unary { expr, .. } => {
            vec![typed_expr_node_json(expr, symbols)]
        }
        ravel_ast::Expr::Binary { lhs, rhs, .. } => vec![
            typed_expr_node_json(lhs, symbols),
            typed_expr_node_json(rhs, symbols),
        ],
        ravel_ast::Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => vec![
            typed_expr_node_json(cond, symbols),
            typed_expr_node_json(when_true, symbols),
            typed_expr_node_json(when_false, symbols),
        ],
        ravel_ast::Expr::FieldAccess { base, .. } => vec![typed_expr_node_json(base, symbols)],
        ravel_ast::Expr::MethodCall { receiver, args, .. } => {
            let mut children = Vec::with_capacity(args.len() + 1);
            children.push(typed_expr_node_json(receiver, symbols));
            children.extend(args.iter().map(|arg| typed_expr_node_json(arg, symbols)));
            children
        }
        ravel_ast::Expr::Call { args, .. } => args
            .iter()
            .map(|arg| typed_expr_node_json(arg, symbols))
            .collect(),
    }
}

fn type_label_opt(ty: Option<&ravel_ast::Type>) -> serde_json::Value {
    match ty {
        Some(ty) => serde_json::json!(ravel_ir::type_label(ty)),
        None => serde_json::Value::Null,
    }
}

fn collect_when_typed(
    w: &ravel_ast::SeqWhen,
    symbols: &ravel_ir::TypedScope,
    assignments: &mut Vec<serde_json::Value>,
    memory_writes: &mut Vec<serde_json::Value>,
    memory_reads: &mut Vec<serde_json::Value>,
    conditions: &mut Vec<serde_json::Value>,
) {
    conditions.push(serde_json::json!({
        "condition": w.condition,
        "condition_expr_kind": expr_kind_name(&w.condition_expr),
        "condition_expr": typed_expr_json(&w.condition_expr, symbols),
        "span": span_json(&w.span),
    }));
    for a in &w.assigns {
        assignments.push(assignment_entry(
            &a.lhs,
            &a.lhs_target,
            &a.rhs,
            &a.rhs_expr,
            symbols,
            &a.span,
        ));
    }
    for a in &w.else_assigns {
        assignments.push(assignment_entry(
            &a.lhs,
            &a.lhs_target,
            &a.rhs,
            &a.rhs_expr,
            symbols,
            &a.span,
        ));
    }
    for mw in &w.memory_writes {
        memory_writes.push(memory_write_entry(mw, symbols));
    }
    for mw in &w.else_memory_writes {
        memory_writes.push(memory_write_entry(mw, symbols));
    }
    for mr in &w.memory_reads {
        memory_reads.push(memory_read_entry(mr, symbols));
    }
    for mr in &w.else_memory_reads {
        memory_reads.push(memory_read_entry(mr, symbols));
    }
    for sw in &w.whens {
        collect_when_typed(
            sw,
            symbols,
            assignments,
            memory_writes,
            memory_reads,
            conditions,
        );
    }
    for sw in &w.else_whens {
        collect_when_typed(
            sw,
            symbols,
            assignments,
            memory_writes,
            memory_reads,
            conditions,
        );
    }
}

fn collect_match_typed(
    m: &ravel_ast::SeqMatch,
    symbols: &ravel_ir::TypedScope,
    assignments: &mut Vec<serde_json::Value>,
    memory_writes: &mut Vec<serde_json::Value>,
    memory_reads: &mut Vec<serde_json::Value>,
    conditions: &mut Vec<serde_json::Value>,
    match_subjects: &mut Vec<serde_json::Value>,
) {
    match_subjects.push(serde_json::json!({
        "subject": m.subject,
        "subject_expr_kind": expr_kind_name(&m.subject_expr),
        "subject_expr": typed_expr_json(&m.subject_expr, symbols),
        "span": span_json(&m.span),
    }));
    for arm in &m.arms {
        for a in &arm.assigns {
            assignments.push(assignment_entry(
                &a.lhs,
                &a.lhs_target,
                &a.rhs,
                &a.rhs_expr,
                symbols,
                &a.span,
            ));
        }
        for mw in &arm.memory_writes {
            memory_writes.push(memory_write_entry(mw, symbols));
        }
        for mr in &arm.memory_reads {
            memory_reads.push(memory_read_entry(mr, symbols));
        }
        for when in &arm.whens {
            collect_when_typed(
                when,
                symbols,
                assignments,
                memory_writes,
                memory_reads,
                conditions,
            );
        }
    }
}

fn memory_write_entry(
    mw: &ravel_ast::MemoryWrite,
    symbols: &ravel_ir::TypedScope,
) -> serde_json::Value {
    let mut entry = serde_json::json!({
        "mem": mw.memory,
        "addr": mw.addr,
        "addr_expr_kind": expr_kind_name(&mw.addr_expr),
        "addr_expr": typed_expr_json(&mw.addr_expr, symbols),
        "data": mw.data,
        "data_expr_kind": expr_kind_name(&mw.data_expr),
        "data_expr": typed_expr_json(&mw.data_expr, symbols),
        "span": span_json(&mw.span),
    });
    if let Some(enable) = &mw.enable {
        entry["enable"] = serde_json::json!(enable);
        entry["enable_expr_kind"] = serde_json::json!(expr_kind_name(&mw.enable_expr));
        entry["enable_expr"] = typed_expr_json(&mw.enable_expr, symbols);
    }
    entry
}

fn memory_read_entry(
    mr: &ravel_ast::MemoryRead,
    symbols: &ravel_ir::TypedScope,
) -> serde_json::Value {
    serde_json::json!({
        "mem": mr.memory,
        "addr": mr.addr,
        "addr_expr_kind": expr_kind_name(&mr.addr_expr),
        "addr_expr": typed_expr_json(&mr.addr_expr, symbols),
        "target_reg": mr.target_reg,
        "span": span_json(&mr.span),
        "target_type": symbols.type_of_label(&mr.target_reg).map(ravel_ir::type_label),
    })
}
