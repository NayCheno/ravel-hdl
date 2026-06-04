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
    let mut assignments: Vec<serde_json::Value> = Vec::new();
    let mut drives: Vec<serde_json::Value> = Vec::new();
    let mut memory_writes: Vec<serde_json::Value> = Vec::new();
    let mut memory_reads: Vec<serde_json::Value> = Vec::new();
    let mut assertions: Vec<serde_json::Value> = Vec::new();

    for seq in &module.seqs {
        for a in &seq.assigns {
            let mut entry = serde_json::json!({
                "lhs": a.lhs,
                "rhs": a.rhs,
                "rhs_expr_kind": expr_kind_name(&a.rhs_expr),
            });
            if let Some(ref t) = a.lhs_target {
                entry["lhs_expr_kind"] = serde_json::json!(target_kind_name(t));
            }
            assignments.push(entry);
        }
        for w in &seq.whens {
            collect_when_typed(w, &mut assignments, &mut memory_writes, &mut memory_reads);
        }
        for m in &seq.matches {
            collect_match_typed(m, &mut assignments, &mut memory_writes, &mut memory_reads);
        }
    }
    for d in &module.drives {
        let mut entry = serde_json::json!({
            "lhs": d.lhs,
            "rhs": d.rhs,
            "rhs_expr_kind": expr_kind_name(&d.rhs_expr),
        });
        if let Some(ref t) = d.lhs_target {
            entry["lhs_expr_kind"] = serde_json::json!(target_kind_name(t));
        }
        drives.push(entry);
    }
    for comb in &module.combs {
        for a in &comb.assigns {
            let entry = serde_json::json!({
                "lhs": a.lhs,
                "rhs": a.rhs,
                "rhs_expr_kind": expr_kind_name(&a.rhs_expr),
            });
            assignments.push(entry);
        }
    }
    // Memory write/read are collected via when/match traversals, not top-level
    for a in &module.assertions {
        assertions.push(serde_json::json!({
            "property": a.property,
            "property_expr_kind": expr_kind_name(&a.property_expr),
        }));
    }

    serde_json::json!({
        "module": module.name,
        "assignments": assignments,
        "drives": drives,
        "memory_writes": memory_writes,
        "memory_reads": memory_reads,
        "assertions": assertions,
    })
}

fn expr_kind_name(expr: &Option<ravel_ast::Expr>) -> String {
    match expr {
        Some(e) => format!("{:?}", e)
            .split('(')
            .next()
            .unwrap_or("Expr")
            .to_string(),
        None => "Raw".to_string(),
    }
}

fn target_kind_name(target: &ravel_ast::TargetRef) -> &'static str {
    match target {
        ravel_ast::TargetRef::Ident(_) => "Ident",
        ravel_ast::TargetRef::FieldAccess { .. } => "FieldAccess",
    }
}

fn collect_when_typed(
    w: &ravel_ast::SeqWhen,
    assignments: &mut Vec<serde_json::Value>,
    memory_writes: &mut Vec<serde_json::Value>,
    memory_reads: &mut Vec<serde_json::Value>,
) {
    for a in &w.assigns {
        let entry = serde_json::json!({
            "lhs": a.lhs,
            "rhs": a.rhs,
            "rhs_expr_kind": expr_kind_name(&a.rhs_expr),
        });
        assignments.push(entry);
    }
    for mw in &w.memory_writes {
        memory_writes.push(serde_json::json!({
            "mem": mw.memory,
            "addr": mw.addr,
            "addr_expr_kind": expr_kind_name(&mw.addr_expr),
            "data": mw.data,
            "data_expr_kind": expr_kind_name(&mw.data_expr),
        }));
    }
    for mr in &w.memory_reads {
        memory_reads.push(serde_json::json!({
            "mem": mr.memory,
            "addr": mr.addr,
            "addr_expr_kind": expr_kind_name(&mr.addr_expr),
            "target_reg": mr.target_reg,
        }));
    }
    for sw in &w.whens {
        collect_when_typed(sw, assignments, memory_writes, memory_reads);
    }
}

fn collect_match_typed(
    m: &ravel_ast::SeqMatch,
    assignments: &mut Vec<serde_json::Value>,
    memory_writes: &mut Vec<serde_json::Value>,
    memory_reads: &mut Vec<serde_json::Value>,
) {
    for arm in &m.arms {
        for a in &arm.assigns {
            let entry = serde_json::json!({
                "lhs": a.lhs,
                "rhs": a.rhs,
                "rhs_expr_kind": expr_kind_name(&a.rhs_expr),
            });
            assignments.push(entry);
        }
        for mw in &arm.memory_writes {
            memory_writes.push(serde_json::json!({
                "mem": mw.memory,
                "addr": mw.addr,
                "addr_expr_kind": expr_kind_name(&mw.addr_expr),
                "data": mw.data,
                "data_expr_kind": expr_kind_name(&mw.data_expr),
            }));
        }
        for mr in &arm.memory_reads {
            memory_reads.push(serde_json::json!({
                "mem": mr.memory,
                "addr": mr.addr,
                "addr_expr_kind": expr_kind_name(&mr.addr_expr),
                "target_reg": mr.target_reg,
            }));
        }
    }
}
