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
