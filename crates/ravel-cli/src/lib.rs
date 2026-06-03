use std::fs;
use std::path::PathBuf;

use clap::{Parser, Subcommand};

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
    },
    AstJson {
        file: PathBuf,
    },
}

pub fn run() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();
    match cli.command {
        Command::Check { file, json } => {
            let module = load_module(&file)?;
            let diagnostics = ravel_check::check_module(&module);
            if json {
                let payload = serde_json::json!({
                    "ok": diagnostics.is_empty(),
                    "phase": "check",
                    "diagnostics": diagnostics,
                });
                println!("{}", serde_json::to_string_pretty(&payload)?);
            } else if diagnostics.is_empty() {
                println!("ok");
            } else {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
        }
        Command::EmitSv { file, output } => {
            let module = load_module(&file)?;
            let diagnostics = ravel_check::check_module(&module);
            if !diagnostics.is_empty() {
                for diagnostic in &diagnostics {
                    eprintln!("{}\n", diagnostic.render_text());
                }
                std::process::exit(1);
            }
            let sv = ravel_emit_sv::emit_systemverilog(&module);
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
    }
    Ok(())
}

fn load_module(file: &PathBuf) -> Result<ravel_ast::Module, Box<dyn std::error::Error>> {
    let src = fs::read_to_string(file)?;
    let file_name = file.to_string_lossy().to_string();
    Ok(ravel_parser::parse_module(&src, &file_name)?)
}
