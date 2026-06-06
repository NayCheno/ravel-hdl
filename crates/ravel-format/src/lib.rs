use ravel_ast::{Direction, Module, Type};

pub fn format_modules(modules: &[Module]) -> String {
    let mut out = String::new();
    for (index, module) in modules.iter().enumerate() {
        if index > 0 {
            out.push('\n');
        }
        out.push_str(&format_module(module));
    }
    out
}

pub fn format_module(module: &Module) -> String {
    let mut out = String::new();
    let mut wrote_group = false;

    out.push_str(&format!("module {} {{\n", module.name.trim()));

    write_group(
        &mut out,
        &mut wrote_group,
        !module.ports.is_empty(),
        |out| {
            for port in &module.ports {
                let direction = match port.direction {
                    Direction::Input => "input",
                    Direction::Output => "output",
                };
                out.push_str(&format!(
                    "  {} {}: {};\n",
                    direction,
                    port.name.trim(),
                    format_type(&port.ty)
                ));
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.streams.is_empty(),
        |out| {
            for stream in &module.streams {
                let direction = match stream.direction {
                    Direction::Input => "input",
                    Direction::Output => "output",
                };
                out.push_str(&format!(
                    "  stream {}: {} ready_valid<{}>;\n",
                    stream.name.trim(),
                    direction,
                    format_type(&stream.payload_ty)
                ));
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.enums.is_empty(),
        |out| {
            for enum_decl in &module.enums {
                out.push_str(&format!("  enum {} {{\n", enum_decl.name.trim()));
                for variant in &enum_decl.variants {
                    out.push_str(&format!("    {},\n", variant.name.trim()));
                }
                out.push_str("  }\n");
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.params.is_empty(),
        |out| {
            for param in &module.params {
                out.push_str(&format!(
                    "  param {}: {} = {};\n",
                    param.name.trim(),
                    format_type(&param.ty),
                    param.value.trim()
                ));
            }
        },
    );

    write_group(&mut out, &mut wrote_group, !module.regs.is_empty(), |out| {
        for reg in &module.regs {
            out.push_str(&format!(
                "  reg {}: {} reset {};\n",
                reg.name.trim(),
                format_type(&reg.ty),
                reg.reset.trim()
            ));
        }
    });

    write_group(
        &mut out,
        &mut wrote_group,
        !module.wires.is_empty(),
        |out| {
            for wire in &module.wires {
                out.push_str(&format!(
                    "  wire {}: {};\n",
                    wire.name.trim(),
                    format_type(&wire.ty)
                ));
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.memories.is_empty(),
        |out| {
            for memory in &module.memories {
                out.push_str(&format!(
                    "  memory {}: sync_mem<{}, depth={}, read_latency={}, ports={}>;\n",
                    memory.name.trim(),
                    format_type(&memory.elem_ty),
                    memory.depth,
                    memory.read_latency,
                    memory.ports
                ));
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.instances.is_empty(),
        |out| {
            for instance in &module.instances {
                out.push_str(&format!(
                    "  instance {}: {} {{\n",
                    instance.name.trim(),
                    instance.module.trim()
                ));
                for param in &instance.param_overrides {
                    out.push_str(&format!(
                        "    param {} = {};\n",
                        param.name.trim(),
                        param.value.trim()
                    ));
                }
                for connection in &instance.connections {
                    out.push_str(&format!(
                        "    connect {} = {};\n",
                        connection.port.trim(),
                        connection.signal.trim()
                    ));
                }
                out.push_str("  }\n");
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.combs.is_empty(),
        |out| {
            for (index, comb) in module.combs.iter().enumerate() {
                if index > 0 {
                    out.push('\n');
                }
                out.push_str("  comb {\n");
                for assign in &comb.assigns {
                    out.push_str(&format!(
                        "    {} = {};\n",
                        assign.lhs.trim(),
                        assign.rhs.trim()
                    ));
                }
                out.push_str("  }\n");
            }
        },
    );

    write_group(&mut out, &mut wrote_group, !module.seqs.is_empty(), |out| {
        for (index, seq) in module.seqs.iter().enumerate() {
            if index > 0 {
                out.push('\n');
            }
            out.push_str(&format!(
                "  seq on rising({}) reset {} {{\n",
                seq.clock.trim(),
                seq.reset.trim()
            ));
            for assign in &seq.assigns {
                format_seq_assign(out, assign, "    ");
            }
            for write in &seq.memory_writes {
                format_memory_write(out, write, "    ");
            }
            for read in &seq.memory_reads {
                format_memory_read(out, read, "    ");
            }
            for when in &seq.whens {
                format_seq_when(out, when, "    ");
            }
            for seq_match in &seq.matches {
                format_seq_match(out, seq_match, "    ");
            }
            out.push_str("  }\n");
        }
    });

    write_group(
        &mut out,
        &mut wrote_group,
        !module.drives.is_empty(),
        |out| {
            for drive in &module.drives {
                out.push_str(&format!(
                    "  drive {} = {};\n",
                    drive.lhs.trim(),
                    drive.rhs.trim()
                ));
            }
        },
    );

    write_group(
        &mut out,
        &mut wrote_group,
        !module.assertions.is_empty(),
        |out| {
            for assertion in &module.assertions {
                out.push_str(&format!("  assert {};\n", assertion.property.trim()));
            }
        },
    );

    out.push_str("}\n");
    out
}

fn format_seq_when(out: &mut String, when: &ravel_ast::SeqWhen, indent: &str) {
    out.push_str(&format!("{indent}when {} {{\n", when.condition.trim()));
    let branch_indent = format!("{indent}  ");
    format_seq_when_branch(
        out,
        &when.assigns,
        &when.memory_writes,
        &when.memory_reads,
        &when.whens,
        &branch_indent,
    );
    if when.has_else {
        out.push_str(&format!("{indent}}} else {{\n"));
        format_seq_when_branch(
            out,
            &when.else_assigns,
            &when.else_memory_writes,
            &when.else_memory_reads,
            &when.else_whens,
            &branch_indent,
        );
    }
    out.push_str(&format!("{indent}}}\n"));
}

fn format_seq_when_branch(
    out: &mut String,
    assigns: &[ravel_ast::SeqAssign],
    writes: &[ravel_ast::MemoryWrite],
    reads: &[ravel_ast::MemoryRead],
    whens: &[ravel_ast::SeqWhen],
    indent: &str,
) {
    for assign in assigns {
        format_seq_assign(out, assign, indent);
    }
    for write in writes {
        format_memory_write(out, write, indent);
    }
    for read in reads {
        format_memory_read(out, read, indent);
    }
    for when in whens {
        format_seq_when(out, when, indent);
    }
}

fn format_seq_match(out: &mut String, seq_match: &ravel_ast::SeqMatch, indent: &str) {
    out.push_str(&format!("{indent}match {} {{\n", seq_match.subject.trim()));
    for arm in &seq_match.arms {
        let label = if arm.is_default {
            "default"
        } else {
            arm.label.trim()
        };
        out.push_str(&format!("{indent}  {label} => {{\n"));
        format_seq_when_branch(
            out,
            &arm.assigns,
            &arm.memory_writes,
            &arm.memory_reads,
            &arm.whens,
            &format!("{indent}    "),
        );
        out.push_str(&format!("{indent}  }}\n"));
    }
    out.push_str(&format!("{indent}}}\n"));
}

fn format_seq_assign(out: &mut String, assign: &ravel_ast::SeqAssign, indent: &str) {
    out.push_str(&format!(
        "{indent}{} := {};\n",
        assign.lhs.trim(),
        assign.rhs.trim()
    ));
}

fn format_memory_write(out: &mut String, write: &ravel_ast::MemoryWrite, indent: &str) {
    out.push_str(&format!(
        "{indent}write {}[{}] := {}",
        write.memory.trim(),
        write.addr.trim(),
        write.data.trim()
    ));
    if let Some(enable) = &write.enable {
        out.push_str(&format!(" when {}", enable.trim()));
    }
    out.push_str(";\n");
}

fn format_memory_read(out: &mut String, read: &ravel_ast::MemoryRead, indent: &str) {
    out.push_str(&format!(
        "{indent}read {}[{}] -> {};\n",
        read.memory.trim(),
        read.addr.trim(),
        read.target_reg.trim()
    ));
}

fn write_group(
    out: &mut String,
    wrote_group: &mut bool,
    should_write: bool,
    write: impl FnOnce(&mut String),
) {
    if !should_write {
        return;
    }

    if *wrote_group {
        out.push('\n');
    }
    write(out);
    *wrote_group = true;
}

fn format_type(ty: &Type) -> String {
    match ty {
        Type::Bit => "bit".to_string(),
        Type::Bool => "bool".to_string(),
        Type::Clock => "clock".to_string(),
        Type::Reset => "reset".to_string(),
        Type::UInt(width) => format!("u{width}"),
        Type::Int(width) => format!("i{width}"),
        Type::Custom(name) | Type::Raw(name) => name.trim().to_string(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;
    use std::path::{Path, PathBuf};

    fn workspace_path(path: impl AsRef<Path>) -> PathBuf {
        PathBuf::from(env!("CARGO_MANIFEST_DIR"))
            .join("../..")
            .join(path)
    }

    fn current_gate_examples() -> Vec<String> {
        let payload: Value = serde_json::from_str(
            &std::fs::read_to_string(workspace_path("examples/status.json"))
                .expect("examples/status.json should be readable"),
        )
        .expect("examples/status.json should parse");
        let entries = payload["examples"]
            .as_array()
            .expect("examples/status.json examples should be an array");
        let examples: Vec<String> = entries
            .iter()
            .filter_map(|entry| {
                let status = entry["status"]
                    .as_str()
                    .expect("example status should be a string");
                matches!(status, "phase0_mvp_gate" | "limited_current_gate").then(|| {
                    entry["path"]
                        .as_str()
                        .expect("example path should be a string")
                        .to_owned()
                })
            })
            .collect();

        assert!(
            !examples.is_empty(),
            "examples/status.json should list at least one current gate"
        );
        examples
    }

    fn format_golden_path_for(example_path: &str) -> PathBuf {
        let stem = Path::new(example_path)
            .file_stem()
            .expect("example path should have a file stem")
            .to_str()
            .expect("example file stem should be UTF-8");
        workspace_path(format!("tests/golden/format_{stem}.rvl"))
    }

    fn assert_format_is_parseable_and_idempotent(source: &str, file: &str) {
        let modules = ravel_parser::parse_modules(source, file)
            .unwrap_or_else(|err| panic!("{file} should parse before formatting: {err:?}"));
        let formatted = format_modules(&modules);
        let reparsed = ravel_parser::parse_modules(&formatted, file)
            .unwrap_or_else(|err| panic!("formatted {file} should parse: {err:?}"));

        assert_eq!(format_modules(&reparsed), formatted);
    }

    #[test]
    fn formats_current_gate_examples_from_status() {
        for path in current_gate_examples() {
            let source =
                std::fs::read_to_string(workspace_path(&path)).expect("example should be readable");
            let modules = ravel_parser::parse_modules(&source, &path)
                .unwrap_or_else(|err| panic!("{path} should parse: {err:?}"));
            let expected = std::fs::read_to_string(format_golden_path_for(&path))
                .expect("format golden should be readable");

            assert_eq!(format_modules(&modules), expected, "{path}");
        }
    }

    #[test]
    fn round_trips_current_gate_examples_through_format_and_parse() {
        for path in current_gate_examples() {
            let source =
                std::fs::read_to_string(workspace_path(&path)).expect("example should be readable");
            assert_format_is_parseable_and_idempotent(&source, &path);
        }
    }

    #[test]
    fn formats_limited_wire_comb_assert_golden_source() {
        let module = ravel_parser::parse_module(
            r#"module LimitedSurface {
  input clk: clock;
  input rst: reset;
  input a: u8;
  output y: u8;

  wire tmp: u8;
  reg acc: u8 reset 0;

  comb {
    tmp = a;
  }

  seq on rising(clk) reset rst {
    acc := tmp;
  }

  assert never tmp == 8'hff;
  drive y = acc;
}
"#,
            "limited_surface.rvl",
        )
        .expect("limited wire/comb/assert source should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_limited_wire_comb_assert.rvl")
        );
    }

    #[test]
    fn formats_enum_declaration_skeleton() {
        let module = ravel_parser::parse_module(
            r#"module EnumSkeleton {
  enum State {
    Idle
    Busy,
  }

  output y: bit;
  drive y = 0;
}
"#,
            "enum_skeleton.rvl",
        )
        .expect("enum skeleton source should parse");

        assert_eq!(
            format_module(&module),
            r#"module EnumSkeleton {
  output y: bit;

  enum State {
    Idle,
    Busy,
  }

  drive y = 0;
}
"#
        );
    }

    #[test]
    fn formats_param_declaration_skeleton() {
        let module = ravel_parser::parse_module(
            r#"module ParamSkeleton {
  output y: bit;
  param DEPTH: u32 = 16;
  drive y = 0;
}
"#,
            "param_skeleton.rvl",
        )
        .expect("param skeleton source should parse");

        assert_eq!(
            format_module(&module),
            r#"module ParamSkeleton {
  output y: bit;

  param DEPTH: u32 = 16;

  drive y = 0;
}
"#
        );
    }

    #[test]
    fn formats_module_instance_surface() {
        let module = ravel_parser::parse_module(
            r#"module InstanceSurface {
  input clk: clock;
  input rst: reset;
  stream in: input ready_valid<u8>;
  stream out: output ready_valid<u8>;
  instance stage0: Stage {
    connect out = out;
    param WIDTH = 8;
    connect clk = clk;
    connect rst = rst;
    connect in = in;
  }
}
"#,
            "instance_surface.rvl",
        )
        .expect("instance surface source should parse");

        assert_eq!(
            format_module(&module),
            r#"module InstanceSurface {
  input clk: clock;
  input rst: reset;

  stream in: input ready_valid<u8>;
  stream out: output ready_valid<u8>;

  instance stage0: Stage {
    param WIDTH = 8;
    connect out = out;
    connect clk = clk;
    connect rst = rst;
    connect in = in;
  }
}
"#
        );
    }

    #[test]
    fn formats_memory_write_method_call_as_core_write() {
        let module = ravel_parser::parse_module(
            r#"module MemoryWriteMethodSugar {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u8;
  output y: u8;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;
  reg out: u8 reset 0;

  seq on rising(clk) reset rst {
    ram.write(addr, wdata);
    read ram[addr] -> out;
  }

  drive y = out;
}
"#,
            "memory_write_method_sugar.rvl",
        )
        .expect("memory write method sugar source should parse");

        assert_eq!(
            format_module(&module),
            r#"module MemoryWriteMethodSugar {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u8;
  output y: u8;

  reg out: u8 reset 0;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    write ram[addr] := wdata;
    read ram[addr] -> out;
  }

  drive y = out;
}
"#
        );
    }
}
