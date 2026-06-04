use ravel_ast::{Direction, Module, Type};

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

    #[test]
    fn formats_counter_golden_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/counter.rvl"),
            "examples/counter.rvl",
        )
        .expect("counter example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_counter.rvl")
        );
    }

    #[test]
    fn round_trips_counter_through_format_and_parse() {
        let file = "examples/counter.rvl";
        let module =
            ravel_parser::parse_module(include_str!("../../../examples/counter.rvl"), file)
                .expect("counter example should parse");
        let formatted = format_module(&module);
        let reparsed =
            ravel_parser::parse_module(&formatted, file).expect("formatted counter should parse");

        assert_eq!(reparsed, module);
    }

    fn assert_format_is_parseable_and_idempotent(source: &str, file: &str) {
        let module = ravel_parser::parse_module(source, file)
            .unwrap_or_else(|err| panic!("{file} should parse before formatting: {err:?}"));
        let formatted = format_module(&module);
        let reparsed = ravel_parser::parse_module(&formatted, file)
            .unwrap_or_else(|err| panic!("formatted {file} should parse: {err:?}"));

        assert_eq!(format_module(&reparsed), formatted);
    }

    #[test]
    fn round_trips_current_limited_examples_through_format_and_parse() {
        for (source, file) in [
            (
                include_str!("../../../examples/saturating_add.rvl"),
                "examples/saturating_add.rvl",
            ),
            (
                include_str!("../../../examples/ready_valid_pass.rvl"),
                "examples/ready_valid_pass.rvl",
            ),
            (
                include_str!("../../../examples/ready_valid_fire.rvl"),
                "examples/ready_valid_fire.rvl",
            ),
            (
                include_str!("../../../examples/ready_valid_when.rvl"),
                "examples/ready_valid_when.rvl",
            ),
            (
                include_str!("../../../examples/seq_when_else.rvl"),
                "examples/seq_when_else.rvl",
            ),
            (
                include_str!("../../../examples/seq_when_else_memory.rvl"),
                "examples/seq_when_else_memory.rvl",
            ),
            (
                include_str!("../../../examples/seq_else_if.rvl"),
                "examples/seq_else_if.rvl",
            ),
            (
                include_str!("../../../examples/nested_seq_when.rvl"),
                "examples/nested_seq_when.rvl",
            ),
            (
                include_str!("../../../examples/deep_nested_seq_when.rvl"),
                "examples/deep_nested_seq_when.rvl",
            ),
            (
                include_str!("../../../examples/nested_sync_memory.rvl"),
                "examples/nested_sync_memory.rvl",
            ),
            (
                include_str!("../../../examples/fsm_minimal.rvl"),
                "examples/fsm_minimal.rvl",
            ),
            (
                include_str!("../../../examples/fsm_memory.rvl"),
                "examples/fsm_memory.rvl",
            ),
            (
                include_str!("../../../examples/fsm_memory_guarded.rvl"),
                "examples/fsm_memory_guarded.rvl",
            ),
            (
                include_str!("../../../examples/guarded_sync_memory.rvl"),
                "examples/guarded_sync_memory.rvl",
            ),
            (
                include_str!("../../../examples/single_port_mem.rvl"),
                "examples/single_port_mem.rvl",
            ),
        ] {
            assert_format_is_parseable_and_idempotent(source, file);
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
    fn formats_fsm_minimal_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_minimal.rvl"),
            "examples/fsm_minimal.rvl",
        )
        .expect("fsm_minimal example should parse");
        let formatted = format_module(&module);

        assert_eq!(
            formatted,
            include_str!("../../../tests/golden/format_fsm_minimal.rvl")
        );
        assert!(formatted.contains("match state {"));
        assert!(formatted.contains("Idle => {"));
        assert!(formatted.contains("default => {"));
        ravel_parser::parse_module(&formatted, "formatted_fsm_minimal.rvl")
            .expect("formatted fsm_minimal should parse");
    }

    #[test]
    fn formats_fsm_memory_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_memory.rvl"),
            "examples/fsm_memory.rvl",
        )
        .expect("fsm_memory example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_fsm_memory.rvl")
        );
    }

    #[test]
    fn formats_fsm_memory_guarded_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_memory_guarded.rvl"),
            "examples/fsm_memory_guarded.rvl",
        )
        .expect("fsm_memory_guarded example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_fsm_memory_guarded.rvl")
        );
    }

    #[test]
    fn formats_ready_valid_passthrough_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_pass.rvl"),
            "examples/ready_valid_pass.rvl",
        )
        .expect("ready/valid passthrough example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_ready_valid_pass.rvl")
        );
    }

    #[test]
    fn formats_ready_valid_fire_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_fire.rvl"),
            "examples/ready_valid_fire.rvl",
        )
        .expect("ready_valid_fire example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_ready_valid_fire.rvl")
        );
    }

    #[test]
    fn formats_ready_valid_when_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_when.rvl"),
            "examples/ready_valid_when.rvl",
        )
        .expect("ready_valid_when example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_ready_valid_when.rvl")
        );
    }

    #[test]
    fn formats_seq_when_else_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_when_else.rvl"),
            "examples/seq_when_else.rvl",
        )
        .expect("seq_when_else example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_seq_when_else.rvl")
        );
    }

    #[test]
    fn formats_seq_when_else_memory_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_when_else_memory.rvl"),
            "examples/seq_when_else_memory.rvl",
        )
        .expect("seq_when_else_memory example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_seq_when_else_memory.rvl")
        );
    }

    #[test]
    fn formats_seq_else_if_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_else_if.rvl"),
            "examples/seq_else_if.rvl",
        )
        .expect("seq_else_if example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_seq_else_if.rvl")
        );
    }

    #[test]
    fn formats_nested_seq_when_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/nested_seq_when.rvl"),
            "examples/nested_seq_when.rvl",
        )
        .expect("nested_seq_when example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_nested_seq_when.rvl")
        );
    }

    #[test]
    fn formats_deep_nested_seq_when_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/deep_nested_seq_when.rvl"),
            "examples/deep_nested_seq_when.rvl",
        )
        .expect("deep_nested_seq_when example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_deep_nested_seq_when.rvl")
        );
    }

    #[test]
    fn formats_nested_sync_memory_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/nested_sync_memory.rvl"),
            "examples/nested_sync_memory.rvl",
        )
        .expect("nested_sync_memory example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_nested_sync_memory.rvl")
        );
    }

    #[test]
    fn formats_guarded_sync_memory_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/guarded_sync_memory.rvl"),
            "examples/guarded_sync_memory.rvl",
        )
        .expect("guarded_sync_memory example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_guarded_sync_memory.rvl")
        );
    }

    #[test]
    fn formats_saturating_add_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/saturating_add.rvl"),
            "examples/saturating_add.rvl",
        )
        .expect("saturating_add example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_saturating_add.rvl")
        );
    }

    #[test]
    fn formats_single_port_memory_source() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/single_port_mem.rvl"),
            "examples/single_port_mem.rvl",
        )
        .expect("single_port_mem example should parse");

        assert_eq!(
            format_module(&module),
            include_str!("../../../tests/golden/format_single_port_mem.rvl")
        );
    }
}
