use std::collections::HashMap;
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
            let module = match ravel_parser::parse_module(&src, &file_name) {
                Ok(module) => module,
                Err(err) if json => {
                    print_check_json(false, "parse", vec![err.to_diagnostic(&file_name)])?;
                    return Ok(());
                }
                Err(err) => return Err(Box::new(err)),
            };
            let diagnostics = ravel_check::check_module(&module);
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
            let module = load_module(&file)?;
            let diagnostics = ravel_check::check_module(&module);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            let diagnostics = ravel_emit_sv::check_emit_supported(&module);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            let sv = if trace_comments {
                let canonical = ravel_ir::canonicalize(module.clone());
                ravel_emit_sv::emit_systemverilog_with_trace(&module, &canonical.trace_map)
            } else {
                ravel_emit_sv::emit_systemverilog(&module)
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
            let module = load_module(&file)?;
            println!("{}", serde_json::to_string_pretty(&module)?);
        }
        Command::TypedAstJson { file, output } => {
            let module = load_module(&file)?;
            let typed = build_typed_ast_summary(&module);
            let json = serde_json::to_string_pretty(&typed)?;
            if let Some(output) = output {
                fs::write(output, json)?;
            } else {
                println!("{}", json);
            }
        }
        Command::Format { file } => {
            let module = load_module(&file)?;
            let diagnostics = ravel_check::check_module(&module);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            print!("{}", ravel_format::format_module(&module));
        }
        Command::TraceJson { file, output } => {
            let module = load_module(&file)?;
            let canonical = ravel_ir::canonicalize(module);
            let trace_json = serde_json::to_string_pretty(&canonical.trace_map)?;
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
            let module = load_module(&file)?;
            let canonical = ravel_ir::canonicalize(module);
            let sv = ravel_emit_sv::emit_systemverilog(&canonical.module);
            let line_ranges = ravel_emit_sv::compute_sv_line_ranges(&sv, &canonical.trace_map);
            let range_by_id: std::collections::HashMap<u64, &ravel_emit_sv::SvLineRange> =
                line_ranges.iter().map(|r| (r.intent_id, r)).collect();
            let entries: Vec<_> = canonical
                .trace_map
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
                    if let Some(r) = range_by_id.get(&e.id.0) {
                        entry["sv_line_start"] = serde_json::json!(r.sv_line_start);
                        entry["sv_line_end"] = serde_json::json!(r.sv_line_end);
                        entry["sv_text_hash"] = serde_json::json!(r.sv_text_hash);
                    }
                    entry
                })
                .collect();
            let sidecar = serde_json::json!({
                "schema": "ravel.sv_trace.v1",
                "source": file.display().to_string(),
                "entries": entries,
            });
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

fn load_module(file: &PathBuf) -> Result<ravel_ast::Module, Box<dyn std::error::Error>> {
    let src = fs::read_to_string(file)?;
    let file_name = file.to_string_lossy().to_string();
    Ok(ravel_parser::parse_module(&src, &file_name)?)
}

/// Build a typed expression summary for the typed-ast-json command.
fn build_typed_ast_summary(module: &ravel_ast::Module) -> serde_json::Value {
    let symbols = collect_typed_symbols(module);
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
            ));
        }
    }
    for a in &module.assertions {
        assertions.push(serde_json::json!({
            "property": a.property,
            "property_expr_kind": expr_kind_name(&a.property_expr),
            "property_expr": typed_expr_json(&a.property_expr, &symbols),
        }));
    }

    serde_json::json!({
        "schema": "ravel.typed_ast_summary.v1",
        "module": module.name,
        "assignments": assignments,
        "drives": drives,
        "memory_writes": memory_writes,
        "memory_reads": memory_reads,
        "conditions": conditions,
        "match_subjects": match_subjects,
        "assertions": assertions,
    })
}

#[derive(Clone, Debug)]
struct TypedSymbol {
    ty: ravel_ast::Type,
    constant: Option<String>,
}

fn collect_typed_symbols(module: &ravel_ast::Module) -> HashMap<String, TypedSymbol> {
    let mut symbols = HashMap::new();

    for param in &module.params {
        symbols.insert(
            param.name.clone(),
            TypedSymbol {
                ty: param.ty.clone(),
                constant: param
                    .const_value
                    .map(|value| value.to_string())
                    .or_else(|| Some(param.value.clone())),
            },
        );
    }
    for port in &module.ports {
        symbols.insert(
            port.name.clone(),
            TypedSymbol {
                ty: port.ty.clone(),
                constant: None,
            },
        );
    }
    for stream in &module.streams {
        symbols.insert(
            format!("{}.valid", stream.name),
            TypedSymbol {
                ty: ravel_ast::Type::Bit,
                constant: None,
            },
        );
        symbols.insert(
            format!("{}.ready", stream.name),
            TypedSymbol {
                ty: ravel_ast::Type::Bit,
                constant: None,
            },
        );
        symbols.insert(
            format!("{}.fire", stream.name),
            TypedSymbol {
                ty: ravel_ast::Type::Bit,
                constant: None,
            },
        );
        symbols.insert(
            format!("{}.data", stream.name),
            TypedSymbol {
                ty: stream.payload_ty.clone(),
                constant: None,
            },
        );
    }
    for enum_decl in &module.enums {
        let ty = ravel_ast::Type::Custom(enum_decl.name.clone());
        for variant in &enum_decl.variants {
            symbols.insert(
                variant.name.clone(),
                TypedSymbol {
                    ty: ty.clone(),
                    constant: Some(variant.name.clone()),
                },
            );
        }
    }
    for reg in &module.regs {
        symbols.insert(
            reg.name.clone(),
            TypedSymbol {
                ty: reg.ty.clone(),
                constant: None,
            },
        );
    }
    for wire in &module.wires {
        symbols.insert(
            wire.name.clone(),
            TypedSymbol {
                ty: wire.ty.clone(),
                constant: None,
            },
        );
    }
    for memory in &module.memories {
        symbols.insert(
            memory.name.clone(),
            TypedSymbol {
                ty: memory.elem_ty.clone(),
                constant: None,
            },
        );
    }

    symbols
}

fn assignment_entry(
    lhs: &str,
    lhs_target: &Option<ravel_ast::TargetRef>,
    rhs: &str,
    rhs_expr: &Option<ravel_ast::Expr>,
    symbols: &HashMap<String, TypedSymbol>,
) -> serde_json::Value {
    let lhs_type = lhs_target
        .as_ref()
        .and_then(|target| symbols.get(&target.label()))
        .or_else(|| symbols.get(lhs))
        .map(|symbol| symbol.ty.clone());
    let rhs_type = rhs_expr
        .as_ref()
        .and_then(|expr| infer_expr_type(expr, symbols));
    let mut entry = serde_json::json!({
        "lhs": lhs,
        "rhs": rhs,
        "rhs_expr_kind": expr_kind_name(rhs_expr),
        "rhs_expr": typed_expr_json(rhs_expr, symbols),
        "lhs_type": type_label_opt(lhs_type.as_ref()),
        "rhs_type": type_label_opt(rhs_type.as_ref()),
        "assignment_policy": assignment_policy(lhs_type.as_ref(), rhs_type.as_ref(), rhs_expr),
    });
    if let Some(ref t) = lhs_target {
        entry["lhs_expr_kind"] = serde_json::json!(target_kind_name(t));
    }
    entry
}

fn expr_kind_name(expr: &Option<ravel_ast::Expr>) -> String {
    expr.as_ref()
        .map(|expr| expr_kind(expr).to_string())
        .unwrap_or_else(|| "Raw".to_string())
}

fn expr_kind(expr: &ravel_ast::Expr) -> &'static str {
    match expr {
        ravel_ast::Expr::Ident(_) => "Ident",
        ravel_ast::Expr::IntLiteral(_) => "IntLiteral",
        ravel_ast::Expr::BoolLiteral(_) => "BoolLiteral",
        ravel_ast::Expr::Unary { .. } => "Unary",
        ravel_ast::Expr::Binary { .. } => "Binary",
        ravel_ast::Expr::Ternary { .. } => "Ternary",
        ravel_ast::Expr::FieldAccess { .. } => "FieldAccess",
        ravel_ast::Expr::MethodCall { .. } => "MethodCall",
        ravel_ast::Expr::Call { .. } => "Call",
    }
}

fn target_kind_name(target: &ravel_ast::TargetRef) -> &'static str {
    match target {
        ravel_ast::TargetRef::Ident(_) => "Ident",
        ravel_ast::TargetRef::FieldAccess { .. } => "FieldAccess",
    }
}

fn typed_expr_json(
    expr: &Option<ravel_ast::Expr>,
    symbols: &HashMap<String, TypedSymbol>,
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
    let ty = infer_expr_type(expr, symbols);
    serde_json::json!({
        "kind": expr_kind(expr),
        "type": type_label_opt(ty.as_ref()),
        "width": ty.as_ref().and_then(type_width),
        "signedness": ty.as_ref().map(type_signedness).unwrap_or("unknown"),
        "constant": infer_expr_constant(expr, symbols),
    })
}

fn infer_expr_type(
    expr: &ravel_ast::Expr,
    symbols: &HashMap<String, TypedSymbol>,
) -> Option<ravel_ast::Type> {
    match expr {
        ravel_ast::Expr::Ident(name) => symbols.get(name).map(|symbol| symbol.ty.clone()),
        ravel_ast::Expr::IntLiteral(value) => Some(ravel_ast::Type::UInt(int_literal_width(value))),
        ravel_ast::Expr::BoolLiteral(_) => Some(ravel_ast::Type::Bool),
        ravel_ast::Expr::Unary { op, .. } => match op {
            ravel_ast::UnaryOp::Not => Some(ravel_ast::Type::Bool),
        },
        ravel_ast::Expr::Binary { op, lhs, rhs } => match op {
            ravel_ast::BinaryOp::Add | ravel_ast::BinaryOp::Sub => {
                infer_numeric_binary_type(lhs, rhs, symbols)
            }
            ravel_ast::BinaryOp::Eq
            | ravel_ast::BinaryOp::NotEq
            | ravel_ast::BinaryOp::Lt
            | ravel_ast::BinaryOp::Le
            | ravel_ast::BinaryOp::Gt
            | ravel_ast::BinaryOp::Ge => Some(ravel_ast::Type::Bit),
            ravel_ast::BinaryOp::And | ravel_ast::BinaryOp::Or => Some(ravel_ast::Type::Bool),
        },
        ravel_ast::Expr::Ternary {
            when_true,
            when_false,
            ..
        } => infer_branch_type(when_true, when_false, symbols),
        ravel_ast::Expr::FieldAccess { .. } => {
            expr_path(expr).and_then(|path| symbols.get(&path).map(|symbol| symbol.ty.clone()))
        }
        ravel_ast::Expr::MethodCall { .. } => None,
        ravel_ast::Expr::Call { callee, args } => infer_call_type(callee, args, symbols),
    }
}

fn infer_numeric_binary_type(
    lhs: &ravel_ast::Expr,
    rhs: &ravel_ast::Expr,
    symbols: &HashMap<String, TypedSymbol>,
) -> Option<ravel_ast::Type> {
    let lhs_ty = infer_expr_type(lhs, symbols)?;
    let rhs_ty = infer_expr_type(rhs, symbols)?;
    if lhs_ty == rhs_ty {
        return Some(lhs_ty);
    }
    if let Some(merged) = merge_integer_types(&lhs_ty, &rhs_ty) {
        return Some(merged);
    }
    if matches!(lhs, ravel_ast::Expr::IntLiteral(_)) && is_integer_type(&rhs_ty) {
        return Some(rhs_ty);
    }
    if matches!(rhs, ravel_ast::Expr::IntLiteral(_)) && is_integer_type(&lhs_ty) {
        return Some(lhs_ty);
    }
    None
}

fn infer_branch_type(
    when_true: &ravel_ast::Expr,
    when_false: &ravel_ast::Expr,
    symbols: &HashMap<String, TypedSymbol>,
) -> Option<ravel_ast::Type> {
    let true_ty = infer_expr_type(when_true, symbols)?;
    let false_ty = infer_expr_type(when_false, symbols)?;
    if true_ty == false_ty {
        return Some(true_ty);
    }
    if let Some(merged) = merge_integer_types(&true_ty, &false_ty) {
        return Some(merged);
    }
    if matches!(when_true, ravel_ast::Expr::IntLiteral(_)) && is_integer_type(&false_ty) {
        return Some(false_ty);
    }
    if matches!(when_false, ravel_ast::Expr::IntLiteral(_)) && is_integer_type(&true_ty) {
        return Some(true_ty);
    }
    None
}

fn infer_call_type(
    callee: &str,
    args: &[ravel_ast::Expr],
    symbols: &HashMap<String, TypedSymbol>,
) -> Option<ravel_ast::Type> {
    let width = match args {
        [_, ravel_ast::Expr::IntLiteral(width)] => width.parse::<u32>().ok()?,
        _ => return None,
    };
    match callee {
        "zext" => Some(ravel_ast::Type::UInt(width)),
        "sext" => Some(ravel_ast::Type::Int(width)),
        "trunc" => {
            let source_ty = infer_expr_type(args.first()?, symbols)?;
            match source_ty {
                ravel_ast::Type::Int(_) => Some(ravel_ast::Type::Int(width)),
                ravel_ast::Type::UInt(_) | ravel_ast::Type::Bit => {
                    Some(ravel_ast::Type::UInt(width))
                }
                _ => None,
            }
        }
        _ => None,
    }
}

fn infer_expr_constant(
    expr: &ravel_ast::Expr,
    symbols: &HashMap<String, TypedSymbol>,
) -> Option<String> {
    match expr {
        ravel_ast::Expr::Ident(name) => {
            symbols.get(name).and_then(|symbol| symbol.constant.clone())
        }
        ravel_ast::Expr::IntLiteral(value) => Some(value.clone()),
        ravel_ast::Expr::BoolLiteral(value) => Some(value.to_string()),
        _ => None,
    }
}

fn expr_path(expr: &ravel_ast::Expr) -> Option<String> {
    match expr {
        ravel_ast::Expr::Ident(name) => Some(name.clone()),
        ravel_ast::Expr::FieldAccess { base, field } => {
            Some(format!("{}.{field}", expr_path(base)?))
        }
        _ => None,
    }
}

fn type_label_opt(ty: Option<&ravel_ast::Type>) -> serde_json::Value {
    match ty {
        Some(ty) => serde_json::json!(type_label(ty)),
        None => serde_json::Value::Null,
    }
}

fn type_label(ty: &ravel_ast::Type) -> String {
    match ty {
        ravel_ast::Type::Bit => "bit".to_string(),
        ravel_ast::Type::Bool => "bool".to_string(),
        ravel_ast::Type::Clock => "clock".to_string(),
        ravel_ast::Type::Reset => "reset".to_string(),
        ravel_ast::Type::UInt(width) => format!("u{width}"),
        ravel_ast::Type::Int(width) => format!("i{width}"),
        ravel_ast::Type::Custom(name) => name.clone(),
        ravel_ast::Type::Raw(raw) => raw.clone(),
    }
}

fn type_width(ty: &ravel_ast::Type) -> Option<u32> {
    match ty {
        ravel_ast::Type::Bit
        | ravel_ast::Type::Bool
        | ravel_ast::Type::Clock
        | ravel_ast::Type::Reset => Some(1),
        ravel_ast::Type::UInt(width) | ravel_ast::Type::Int(width) => Some(*width),
        ravel_ast::Type::Custom(_) | ravel_ast::Type::Raw(_) => None,
    }
}

fn type_signedness(ty: &ravel_ast::Type) -> &'static str {
    match ty {
        ravel_ast::Type::Int(_) => "signed",
        ravel_ast::Type::UInt(_) | ravel_ast::Type::Bit => "unsigned",
        ravel_ast::Type::Bool | ravel_ast::Type::Clock | ravel_ast::Type::Reset => "none",
        ravel_ast::Type::Custom(_) | ravel_ast::Type::Raw(_) => "unknown",
    }
}

fn int_literal_width(value: &str) -> u32 {
    let Ok(parsed) = value.parse::<u128>() else {
        return 0;
    };
    if parsed == 0 {
        1
    } else {
        128 - parsed.leading_zeros()
    }
}

fn is_integer_type(ty: &ravel_ast::Type) -> bool {
    matches!(
        ty,
        ravel_ast::Type::Bit | ravel_ast::Type::UInt(_) | ravel_ast::Type::Int(_)
    )
}

fn integer_width(ty: &ravel_ast::Type) -> Option<u32> {
    match ty {
        ravel_ast::Type::Bit => Some(1),
        ravel_ast::Type::UInt(width) | ravel_ast::Type::Int(width) => Some(*width),
        _ => None,
    }
}

fn merge_integer_types(lhs: &ravel_ast::Type, rhs: &ravel_ast::Type) -> Option<ravel_ast::Type> {
    match (lhs, rhs) {
        (ravel_ast::Type::Int(_), ravel_ast::Type::Int(_)) => Some(ravel_ast::Type::Int(
            integer_width(lhs)?.max(integer_width(rhs)?),
        )),
        (
            ravel_ast::Type::Bit | ravel_ast::Type::UInt(_),
            ravel_ast::Type::Bit | ravel_ast::Type::UInt(_),
        ) => Some(ravel_ast::Type::UInt(
            integer_width(lhs)?.max(integer_width(rhs)?),
        )),
        _ => None,
    }
}

fn assignment_compatible(lhs: &ravel_ast::Type, rhs: &ravel_ast::Type) -> bool {
    lhs == rhs
        || matches!(
            (lhs, rhs),
            (ravel_ast::Type::Bit, ravel_ast::Type::UInt(1))
                | (ravel_ast::Type::UInt(1), ravel_ast::Type::Bit)
        )
}

fn assignment_policy(
    lhs_ty: Option<&ravel_ast::Type>,
    rhs_ty: Option<&ravel_ast::Type>,
    rhs_expr: &Option<ravel_ast::Expr>,
) -> &'static str {
    match (lhs_ty, rhs_ty, rhs_expr) {
        (Some(lhs), Some(rhs), _) if assignment_compatible(lhs, rhs) => "exact",
        (Some(lhs), Some(rhs), Some(ravel_ast::Expr::IntLiteral(_)))
            if is_integer_type(lhs) && is_integer_type(rhs) =>
        {
            "contextual_literal"
        }
        (Some(_), Some(_), _) => "checker_validated",
        _ => "unknown",
    }
}

fn collect_when_typed(
    w: &ravel_ast::SeqWhen,
    symbols: &HashMap<String, TypedSymbol>,
    assignments: &mut Vec<serde_json::Value>,
    memory_writes: &mut Vec<serde_json::Value>,
    memory_reads: &mut Vec<serde_json::Value>,
    conditions: &mut Vec<serde_json::Value>,
) {
    conditions.push(serde_json::json!({
        "condition": w.condition,
        "condition_expr_kind": expr_kind_name(&w.condition_expr),
        "condition_expr": typed_expr_json(&w.condition_expr, symbols),
    }));
    for a in &w.assigns {
        assignments.push(assignment_entry(
            &a.lhs,
            &a.lhs_target,
            &a.rhs,
            &a.rhs_expr,
            symbols,
        ));
    }
    for a in &w.else_assigns {
        assignments.push(assignment_entry(
            &a.lhs,
            &a.lhs_target,
            &a.rhs,
            &a.rhs_expr,
            symbols,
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
    symbols: &HashMap<String, TypedSymbol>,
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
    }));
    for arm in &m.arms {
        for a in &arm.assigns {
            assignments.push(assignment_entry(
                &a.lhs,
                &a.lhs_target,
                &a.rhs,
                &a.rhs_expr,
                symbols,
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
    symbols: &HashMap<String, TypedSymbol>,
) -> serde_json::Value {
    let mut entry = serde_json::json!({
        "mem": mw.memory,
        "addr": mw.addr,
        "addr_expr_kind": expr_kind_name(&mw.addr_expr),
        "addr_expr": typed_expr_json(&mw.addr_expr, symbols),
        "data": mw.data,
        "data_expr_kind": expr_kind_name(&mw.data_expr),
        "data_expr": typed_expr_json(&mw.data_expr, symbols),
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
    symbols: &HashMap<String, TypedSymbol>,
) -> serde_json::Value {
    serde_json::json!({
        "mem": mr.memory,
        "addr": mr.addr,
        "addr_expr_kind": expr_kind_name(&mr.addr_expr),
        "addr_expr": typed_expr_json(&mr.addr_expr, symbols),
        "target_reg": mr.target_reg,
        "target_type": symbols
            .get(&mr.target_reg)
            .map(|symbol| type_label(&symbol.ty)),
    })
}
