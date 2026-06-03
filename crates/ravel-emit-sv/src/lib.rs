use ravel_ast::{Direction, Module, Type};

pub fn emit_systemverilog(module: &Module) -> String {
    let mut out = String::new();
    out.push_str(&format!("module {} (\n", module.name));
    for (i, port) in module.ports.iter().enumerate() {
        let comma = if i + 1 == module.ports.len() { "" } else { "," };
        out.push_str(&format!("    {}{}\n", emit_port(port), comma));
    }
    out.push_str(");\n\n");

    for wire in &module.wires {
        out.push_str(&format!("  {} {};\n", sv_logic_decl(&wire.ty), wire.name));
    }
    for reg in &module.regs {
        out.push_str(&format!("  {} {};\n", sv_logic_decl(&reg.ty), reg.name));
    }
    if !module.wires.is_empty() || !module.regs.is_empty() {
        out.push('\n');
    }

    for comb in &module.combs {
        out.push_str("  always_comb begin\n");
        for assign in &comb.assigns {
            out.push_str(&format!(
                "    {} = {};\n",
                assign.lhs,
                lower_expr(&assign.rhs)
            ));
        }
        out.push_str("  end\n\n");
    }

    for seq in &module.seqs {
        out.push_str(&format!("  always_ff @(posedge {}) begin\n", seq.clock));
        out.push_str(&format!("    if ({}) begin\n", seq.reset));
        for reg in &module.regs {
            out.push_str(&format!(
                "      {} <= {};\n",
                reg.name,
                lower_expr(&reg.reset)
            ));
        }
        out.push_str("    end else begin\n");
        for assign in &seq.assigns {
            out.push_str(&format!(
                "      {} <= {};\n",
                assign.lhs,
                lower_expr(&assign.rhs)
            ));
        }
        out.push_str("    end\n");
        out.push_str("  end\n\n");
    }

    for drive in &module.drives {
        out.push_str(&format!(
            "  assign {} = {};\n",
            drive.lhs,
            lower_expr(&drive.rhs)
        ));
    }

    if !module.assertions.is_empty() {
        out.push_str(
            "\n  // RavelHDL assertions are preserved as comments in the v0.1 SV emitter.\n",
        );
        for assertion in &module.assertions {
            out.push_str(&format!("  // assert {};\n", assertion.property));
        }
    }

    out.push_str("endmodule\n");
    out
}

fn emit_port(port: &ravel_ast::Port) -> String {
    let dir = match port.direction {
        Direction::Input => "input",
        Direction::Output => "output",
    };
    format!("{} {} {}", dir, sv_logic_decl(&port.ty), port.name)
}

fn sv_logic_decl(ty: &Type) -> String {
    let signed = if ty.is_signed() { " signed" } else { "" };
    match ty.sv_range() {
        Some(range) => format!("logic{} {}", signed, range),
        None => "logic".to_string(),
    }
}

fn lower_expr(expr: &str) -> String {
    // v0.1 leaves expressions mostly unchanged. A later expression parser should
    // lower zext/sext/trunc, enum constants, and typed integer literals.
    expr.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn emits_counter_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/counter.rvl"),
            "examples/counter.rvl",
        )
        .expect("counter example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked counter before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/counter.sv")
        );
    }
}
