use std::collections::HashMap;

use ravel_ast::{BinaryOp, Direction, Expr, Module, Type, UnaryOp};
use ravel_diagnostics::Diagnostic;

/// Conservative backend support check: traverses the Module AST and flags
/// expressions / constructs that the emitter cannot lower deterministically.
/// Returns empty for all current-gate examples.
pub fn check_emit_supported(module: &Module) -> Vec<Diagnostic> {
    let mut diags = Vec::new();
    check_module(module, &mut diags);
    diags
}

fn check_module(module: &Module, diags: &mut Vec<Diagnostic>) {
    for drive in &module.drives {
        check_expr_opt(&drive.rhs_expr, &drive.rhs, &drive.span, "drive RHS", diags);
        check_target_ref_opt(
            &drive.lhs_target,
            &drive.lhs,
            &drive.span,
            "drive LHS",
            diags,
        );
    }
    for comb in &module.combs {
        for assign in &comb.assigns {
            check_expr_opt(
                &assign.rhs_expr,
                &assign.rhs,
                &assign.span,
                "comb assign RHS",
                diags,
            );
            check_target_ref_opt(
                &assign.lhs_target,
                &assign.lhs,
                &assign.span,
                "comb assign LHS",
                diags,
            );
        }
    }
    for seq in &module.seqs {
        check_seq_block(seq, diags);
    }
}

fn check_seq_block(seq: &ravel_ast::SeqBlock, diags: &mut Vec<Diagnostic>) {
    for assign in &seq.assigns {
        check_expr_opt(
            &assign.rhs_expr,
            &assign.rhs,
            &assign.span,
            "seq assign RHS",
            diags,
        );
        check_target_ref_opt(
            &assign.lhs_target,
            &assign.lhs,
            &assign.span,
            "seq assign LHS",
            diags,
        );
    }
    for mem_write in &seq.memory_writes {
        check_expr_opt(
            &mem_write.addr_expr,
            &mem_write.addr,
            &mem_write.span,
            "memory write address",
            diags,
        );
        check_expr_opt(
            &mem_write.data_expr,
            &mem_write.data,
            &mem_write.span,
            "memory write data",
            diags,
        );
        if let Some(ref enable_expr) = mem_write.enable_expr {
            check_expr(enable_expr, &mem_write.span, "memory write enable", diags);
        }
    }
    for mem_read in &seq.memory_reads {
        check_expr_opt(
            &mem_read.addr_expr,
            &mem_read.addr,
            &mem_read.span,
            "memory read address",
            diags,
        );
    }
    for when in &seq.whens {
        check_seq_when(when, diags);
    }
    for seq_match in &seq.matches {
        check_seq_match(seq_match, diags);
    }
}

fn check_seq_when(when: &ravel_ast::SeqWhen, diags: &mut Vec<Diagnostic>) {
    check_expr_opt(
        &when.condition_expr,
        &when.condition,
        &when.span,
        "when condition",
        diags,
    );
    for assign in &when.assigns {
        check_expr_opt(
            &assign.rhs_expr,
            &assign.rhs,
            &assign.span,
            "when assign RHS",
            diags,
        );
        check_target_ref_opt(
            &assign.lhs_target,
            &assign.lhs,
            &assign.span,
            "when assign LHS",
            diags,
        );
    }
    for mem_write in &when.memory_writes {
        check_expr_opt(
            &mem_write.addr_expr,
            &mem_write.addr,
            &mem_write.span,
            "when memory write address",
            diags,
        );
        check_expr_opt(
            &mem_write.data_expr,
            &mem_write.data,
            &mem_write.span,
            "when memory write data",
            diags,
        );
        if let Some(ref enable_expr) = mem_write.enable_expr {
            check_expr(
                enable_expr,
                &mem_write.span,
                "when memory write enable",
                diags,
            );
        }
    }
    for mem_read in &when.memory_reads {
        check_expr_opt(
            &mem_read.addr_expr,
            &mem_read.addr,
            &mem_read.span,
            "when memory read address",
            diags,
        );
    }
    for nested in &when.whens {
        check_seq_when(nested, diags);
    }
    for assign in &when.else_assigns {
        check_expr_opt(
            &assign.rhs_expr,
            &assign.rhs,
            &assign.span,
            "else assign RHS",
            diags,
        );
        check_target_ref_opt(
            &assign.lhs_target,
            &assign.lhs,
            &assign.span,
            "else assign LHS",
            diags,
        );
    }
    for mem_write in &when.else_memory_writes {
        check_expr_opt(
            &mem_write.addr_expr,
            &mem_write.addr,
            &mem_write.span,
            "else memory write address",
            diags,
        );
        check_expr_opt(
            &mem_write.data_expr,
            &mem_write.data,
            &mem_write.span,
            "else memory write data",
            diags,
        );
        if let Some(ref enable_expr) = mem_write.enable_expr {
            check_expr(
                enable_expr,
                &mem_write.span,
                "else memory write enable",
                diags,
            );
        }
    }
    for mem_read in &when.else_memory_reads {
        check_expr_opt(
            &mem_read.addr_expr,
            &mem_read.addr,
            &mem_read.span,
            "else memory read address",
            diags,
        );
    }
    for nested in &when.else_whens {
        check_seq_when(nested, diags);
    }
}

fn check_seq_match(seq_match: &ravel_ast::SeqMatch, diags: &mut Vec<Diagnostic>) {
    for arm in &seq_match.arms {
        for assign in &arm.assigns {
            check_expr_opt(
                &assign.rhs_expr,
                &assign.rhs,
                &assign.span,
                "match arm RHS",
                diags,
            );
            check_target_ref_opt(
                &assign.lhs_target,
                &assign.lhs,
                &assign.span,
                "match arm LHS",
                diags,
            );
        }
        for mem_write in &arm.memory_writes {
            check_expr_opt(
                &mem_write.addr_expr,
                &mem_write.addr,
                &mem_write.span,
                "match arm memory write address",
                diags,
            );
            check_expr_opt(
                &mem_write.data_expr,
                &mem_write.data,
                &mem_write.span,
                "match arm memory write data",
                diags,
            );
            if let Some(ref enable_expr) = mem_write.enable_expr {
                check_expr(
                    enable_expr,
                    &mem_write.span,
                    "match arm memory write enable",
                    diags,
                );
            }
        }
        for mem_read in &arm.memory_reads {
            check_expr_opt(
                &mem_read.addr_expr,
                &mem_read.addr,
                &mem_read.span,
                "match arm memory read address",
                diags,
            );
        }
        for when in &arm.whens {
            check_seq_when(when, diags);
        }
    }
}

fn check_expr_opt(
    expr_opt: &Option<Expr>,
    _raw: &str,
    span: &ravel_span::Span,
    context: &str,
    diags: &mut Vec<Diagnostic>,
) {
    if let Some(ref expr) = expr_opt {
        check_expr(expr, span, context, diags);
    }
    // If expr_opt is None, the emitter will use the raw string — that's acceptable
    // as long as the checker has validated the identifiers.
}

fn check_target_ref_opt(
    target_opt: &Option<ravel_ast::TargetRef>,
    _raw: &str,
    span: &ravel_span::Span,
    context: &str,
    diags: &mut Vec<Diagnostic>,
) {
    if let Some(ref target) = target_opt {
        check_target_ref(target, span, context, diags);
    }
}

fn check_target_ref(
    target: &ravel_ast::TargetRef,
    _span: &ravel_span::Span,
    _context: &str,
    _diags: &mut Vec<Diagnostic>,
) {
    match target {
        ravel_ast::TargetRef::Ident(_) => {} // always supported
        ravel_ast::TargetRef::FieldAccess { .. } => {} // stream field access, supported
    }
}

fn check_expr(expr: &Expr, span: &ravel_span::Span, context: &str, diags: &mut Vec<Diagnostic>) {
    match expr {
        Expr::Ident(_) | Expr::IntLiteral(_) | Expr::BoolLiteral(_) => {}
        Expr::Unary { expr: inner, .. } => check_expr(inner, span, context, diags),
        Expr::Binary { op, lhs, rhs } => {
            if !is_supported_binary_op(*op) {
                diags.push(backend_diag(
                    "RVL0902",
                    format!("unsupported binary operator `{:?}` in {}: the emitter does not lower this operator to SystemVerilog", op, context),
                    Some(span.clone()),
                    Some("Use a supported operator (==, !=, <, <=, >, >=, +, -, *, &, |, ^) or emit the expression as raw text.".into()),
                ));
            }
            check_expr(lhs, span, context, diags);
            check_expr(rhs, span, context, diags);
        }
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => {
            check_expr(cond, span, context, diags);
            check_expr(when_true, span, context, diags);
            check_expr(when_false, span, context, diags);
        }
        Expr::FieldAccess { base, .. } => {
            check_expr(base, span, context, diags);
        }
        Expr::Call { callee, args } => {
            if !is_width_helper(callee) {
                diags.push(backend_diag(
                    "RVL0903",
                    format!("unsupported call `{}` in {}: the emitter only lowers width helpers (zext, sext, trunc)", callee, context),
                    Some(span.clone()),
                    Some("Use a width helper (zext/sext/trunc) or emit the expression as raw text.".into()),
                ));
            }
            for arg in args {
                check_expr(arg, span, context, diags);
            }
        }
        Expr::MethodCall {
            receiver, method, ..
        } => {
            diags.push(backend_diag(
                "RVL0904",
                format!("unsupported method call `.{method}()` in {}: the emitter does not lower method-call expressions", context),
                Some(span.clone()),
                Some("Use a supported expression form or lower the method call manually.".into()),
            ));
            check_expr(receiver, span, context, diags);
        }
    }
}

fn backend_diag(
    code: &str,
    message: String,
    span: Option<ravel_span::Span>,
    hint: Option<String>,
) -> Diagnostic {
    let mut diag = Diagnostic::error(code, message, span);
    if let Some(h) = hint {
        diag = diag.with_hint(h).clone();
    }
    diag
}

#[derive(Clone, Debug)]
struct EnumEmitInfo {
    width: u32,
    variants: Vec<String>,
}

#[derive(Clone, Debug)]
struct EmitContext {
    symbols: HashMap<String, Type>,
    params: HashMap<String, String>,
    enums: HashMap<String, EnumEmitInfo>,
}

impl EmitContext {
    fn new(module: &Module) -> Self {
        Self {
            symbols: symbol_types(module),
            params: param_values(module),
            enums: enum_emit_info(module),
        }
    }

    fn sv_logic_decl(&self, ty: &Type) -> String {
        match ty {
            Type::Custom(enum_name) => self
                .enums
                .get(enum_name)
                .map(|info| sv_logic_decl_for_width(info.width))
                .unwrap_or_else(|| sv_logic_decl(ty)),
            _ => sv_logic_decl(ty),
        }
    }

    fn enum_has_variant(&self, enum_name: &str, variant: &str) -> bool {
        self.enums
            .get(enum_name)
            .is_some_and(|info| info.variants.iter().any(|known| known == variant))
    }

    fn enum_name_for_expr(&self, expr: &Expr) -> Option<String> {
        let Expr::Ident(name) = expr else {
            return None;
        };
        let Type::Custom(enum_name) = self.symbols.get(name)? else {
            return None;
        };
        self.enums
            .contains_key(enum_name)
            .then(|| enum_name.clone())
    }

    fn enum_variant_label(&self, enum_name: &str, variant: &str) -> String {
        format!("{enum_name}_{variant}")
    }

    fn param_value(&self, name: &str) -> Option<&str> {
        self.params.get(name).map(String::as_str)
    }
}

/// Emit SystemVerilog with trace map comment header.
pub fn emit_systemverilog_with_trace(module: &Module, trace_map: &ravel_ir::TraceMap) -> String {
    let mut sv = emit_systemverilog(module);
    let header = build_trace_header(trace_map);
    if let Some(pos) = sv.find(");\n\n") {
        sv.insert_str(pos + 4, &header);
    }
    sv
}

fn build_trace_header(trace_map: &ravel_ir::TraceMap) -> String {
    let mut h = String::from("\n  // ── RavelHDL Trace Map ──\n");
    for entry in trace_map.entries.values() {
        h.push_str(&format!(
            "  // ravel: intent_id={} kind={:?} line={} name={}\n",
            entry.id.0, entry.kind, entry.span.line, entry.name
        ));
    }
    h.push_str("  // ── end trace map ──\n");
    h
}
pub fn emit_systemverilog(module: &Module) -> String {
    let ctx = EmitContext::new(module);
    let mut out = String::new();
    out.push_str(&format!("module {} (\n", module.name));
    let port_lines = emit_port_lines(module);
    for (i, port) in port_lines.iter().enumerate() {
        let comma = if i + 1 == port_lines.len() { "" } else { "," };
        out.push_str(&format!("    {port}{comma}\n"));
    }
    out.push_str(");\n\n");

    for enum_decl in &module.enums {
        emit_enum_localparams(&mut out, enum_decl, &ctx);
    }
    if !module.enums.is_empty() {
        out.push('\n');
    }

    for wire in &module.wires {
        out.push_str(&format!(
            "  {} {};\n",
            ctx.sv_logic_decl(&wire.ty),
            wire.name
        ));
    }
    for reg in &module.regs {
        out.push_str(&format!("  {} {};\n", ctx.sv_logic_decl(&reg.ty), reg.name));
    }
    for memory in &module.memories {
        out.push_str(&format!(
            "  {} {} [0:{}];\n",
            ctx.sv_logic_decl(&memory.elem_ty),
            memory.name,
            memory.depth.saturating_sub(1)
        ));
    }
    if !module.wires.is_empty() || !module.regs.is_empty() || !module.memories.is_empty() {
        out.push('\n');
    }

    for comb in &module.combs {
        out.push_str("  always_comb begin\n");
        for assign in &comb.assigns {
            out.push_str(&format!(
                "    {} = {};\n",
                lower_assignment_target(assign.lhs_target.as_ref(), &assign.lhs, &ctx),
                lower_assignment_expr(assign.rhs_expr.as_ref(), &assign.rhs, &ctx)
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
                lower_reset_value(reg, &ctx)
            ));
        }
        out.push_str("    end else begin\n");
        for assign in &seq.assigns {
            emit_seq_assign(&mut out, assign, &ctx, "      ");
        }
        for write in &seq.memory_writes {
            emit_memory_write(&mut out, write, &ctx, "      ");
        }
        for read in &seq.memory_reads {
            emit_memory_read(&mut out, read, &ctx, "      ");
        }
        for when in &seq.whens {
            emit_seq_when(&mut out, when, &ctx, "      ");
        }
        for seq_match in &seq.matches {
            emit_seq_match(&mut out, seq_match, &ctx, "      ");
        }
        out.push_str("    end\n");
        out.push_str("  end\n\n");
    }

    for drive in &module.drives {
        out.push_str(&format!(
            "  assign {} = {};\n",
            lower_assignment_target(drive.lhs_target.as_ref(), &drive.lhs, &ctx),
            lower_assignment_expr(drive.rhs_expr.as_ref(), &drive.rhs, &ctx)
        ));
    }

    // Detect clock/reset for clocked SVA assertions
    let has_clock_reset = module.ports.iter().any(|p| p.ty == Type::Clock)
        && module.ports.iter().any(|p| p.ty == Type::Reset);
    let clock_name = module
        .ports
        .iter()
        .find(|p| p.ty == Type::Clock)
        .map(|p| p.name.as_str())
        .unwrap_or("clk");
    let reset_name = module
        .ports
        .iter()
        .find(|p| p.ty == Type::Reset)
        .map(|p| p.name.as_str())
        .unwrap_or("rst");

    if !module.assertions.is_empty() {
        out.push('\n');
        for assertion in &module.assertions {
            let property_sv =
                lower_assignment_expr(assertion.property_expr.as_ref(), &assertion.property, &ctx);
            if assertion.property_expr.is_some() && has_clock_reset {
                out.push_str(&format!(
                    "  assert property (@(posedge {clock_name}) disable iff ({reset_name}) ({property_sv}));\n"
                ));
            } else if assertion.property_expr.is_some() {
                out.push_str(&format!("  assert ({property_sv});\n"));
            } else {
                out.push_str(&format!("  // assert {};\n", assertion.property));
            }
        }
    }

    out.push_str("endmodule\n");
    out
}

fn emit_enum_localparams(out: &mut String, enum_decl: &ravel_ast::EnumDecl, ctx: &EmitContext) {
    let Some(info) = ctx.enums.get(&enum_decl.name) else {
        return;
    };
    let decl = sv_logic_decl_for_width(info.width);
    for (index, variant) in info.variants.iter().enumerate() {
        out.push_str(&format!(
            "  localparam {} {} = {}'d{};\n",
            decl,
            ctx.enum_variant_label(&enum_decl.name, variant),
            info.width,
            index
        ));
    }
}

fn emit_seq_when(out: &mut String, when: &ravel_ast::SeqWhen, ctx: &EmitContext, indent: &str) {
    let condition = lower_assignment_expr(when.condition_expr.as_ref(), &when.condition, ctx);
    out.push_str(&format!("{indent}if ({condition}) begin\n"));
    let branch_indent = format!("{indent}  ");
    emit_seq_when_branch(
        out,
        &when.assigns,
        &when.memory_writes,
        &when.memory_reads,
        &when.whens,
        ctx,
        &branch_indent,
    );
    if when.has_else {
        out.push_str(&format!("{indent}end else begin\n"));
        emit_seq_when_branch(
            out,
            &when.else_assigns,
            &when.else_memory_writes,
            &when.else_memory_reads,
            &when.else_whens,
            ctx,
            &branch_indent,
        );
    }
    out.push_str(&format!("{indent}end\n"));
}

fn emit_seq_when_branch(
    out: &mut String,
    assigns: &[ravel_ast::SeqAssign],
    writes: &[ravel_ast::MemoryWrite],
    reads: &[ravel_ast::MemoryRead],
    whens: &[ravel_ast::SeqWhen],
    ctx: &EmitContext,
    indent: &str,
) {
    for assign in assigns {
        emit_seq_assign(out, assign, ctx, indent);
    }
    for write in writes {
        emit_memory_write(out, write, ctx, indent);
    }
    for read in reads {
        emit_memory_read(out, read, ctx, indent);
    }
    for when in whens {
        emit_seq_when(out, when, ctx, indent);
    }
}

fn emit_seq_match(
    out: &mut String,
    seq_match: &ravel_ast::SeqMatch,
    ctx: &EmitContext,
    indent: &str,
) {
    let subject_ty = ctx.symbols.get(&seq_match.subject);
    out.push_str(&format!("{indent}case ({})\n", seq_match.subject));
    for arm in &seq_match.arms {
        let label = match (arm.is_default, subject_ty) {
            (true, _) => "default".to_string(),
            (false, Some(Type::Custom(enum_name)))
                if ctx.enum_has_variant(enum_name, &arm.label) =>
            {
                ctx.enum_variant_label(enum_name, &arm.label)
            }
            _ => arm.label.clone(),
        };
        out.push_str(&format!("{indent}  {label}: begin\n"));
        emit_seq_when_branch(
            out,
            &arm.assigns,
            &arm.memory_writes,
            &arm.memory_reads,
            &arm.whens,
            ctx,
            &format!("{indent}    "),
        );
        out.push_str(&format!("{indent}  end\n"));
    }
    out.push_str(&format!("{indent}endcase\n"));
}

fn emit_port_lines(module: &Module) -> Vec<String> {
    let mut lines = Vec::new();
    for port in &module.ports {
        lines.push(emit_port(port));
    }
    for stream in &module.streams {
        for (field, direction, ty) in ready_valid_fields(stream.direction, &stream.payload_ty) {
            lines.push(emit_stream_port(&stream.name, field, direction, &ty));
        }
    }
    lines
}

fn emit_port(port: &ravel_ast::Port) -> String {
    let dir = match port.direction {
        Direction::Input => "input",
        Direction::Output => "output",
    };
    format!("{} {} {}", dir, sv_logic_decl(&port.ty), port.name)
}

fn emit_stream_port(name: &str, field: &str, direction: Direction, ty: &Type) -> String {
    let dir = match direction {
        Direction::Input => "input",
        Direction::Output => "output",
    };
    format!(
        "{} {} {}",
        dir,
        sv_logic_decl(ty),
        lower_field_label(&format!("{name}.{field}"))
    )
}

fn emit_seq_assign(
    out: &mut String,
    assign: &ravel_ast::SeqAssign,
    ctx: &EmitContext,
    indent: &str,
) {
    let target_label = lower_assignment_target(assign.lhs_target.as_ref(), &assign.lhs, ctx);
    let target_ty = ctx.symbols.get(&assign.lhs);
    out.push_str(&format!(
        "{indent}{} <= {};\n",
        target_label,
        lower_assignment_expr_for_target(assign.rhs_expr.as_ref(), &assign.rhs, target_ty, ctx)
    ));
}

fn emit_memory_write(
    out: &mut String,
    write: &ravel_ast::MemoryWrite,
    ctx: &EmitContext,
    indent: &str,
) {
    let addr = lower_assignment_expr(write.addr_expr.as_ref(), &write.addr, ctx);
    let data = lower_assignment_expr(write.data_expr.as_ref(), &write.data, ctx);
    if let Some(enable) = &write.enable {
        let enable = lower_assignment_expr(write.enable_expr.as_ref(), enable, ctx);
        out.push_str(&format!("{indent}if ({enable}) begin\n"));
        out.push_str(&format!(
            "{indent}  {}[{}] <= {};\n",
            write.memory, addr, data
        ));
        out.push_str(&format!("{indent}end\n"));
    } else {
        out.push_str(&format!(
            "{indent}{}[{}] <= {};\n",
            write.memory, addr, data
        ));
    }
}

fn emit_memory_read(
    out: &mut String,
    read: &ravel_ast::MemoryRead,
    ctx: &EmitContext,
    indent: &str,
) {
    let addr = lower_assignment_expr(read.addr_expr.as_ref(), &read.addr, ctx);
    out.push_str(&format!(
        "{indent}{} <= {}[{}];\n",
        read.target_reg, read.memory, addr
    ));
}

fn lower_reset_value(reg: &ravel_ast::Reg, ctx: &EmitContext) -> String {
    if let Type::Custom(enum_name) = &reg.ty {
        let reset = reg.reset.trim();
        if ctx.enum_has_variant(enum_name, reset) {
            return ctx.enum_variant_label(enum_name, reset);
        }
    }
    lower_expr(&reg.reset)
}

fn sv_logic_decl(ty: &Type) -> String {
    let signed = if ty.is_signed() { " signed" } else { "" };
    match ty.sv_range() {
        Some(range) => format!("logic{} {}", signed, range),
        None => "logic".to_string(),
    }
}

fn sv_logic_decl_for_width(width: u32) -> String {
    if width <= 1 {
        "logic".to_string()
    } else {
        format!("logic [{}:0]", width - 1)
    }
}

fn symbol_types(module: &Module) -> HashMap<String, Type> {
    let mut symbols = HashMap::new();
    for param in &module.params {
        symbols.insert(param.name.clone(), param.ty.clone());
    }
    for port in &module.ports {
        symbols.insert(port.name.clone(), port.ty.clone());
    }
    for stream in &module.streams {
        for (field, _, ty) in ready_valid_fields(stream.direction, &stream.payload_ty) {
            symbols.insert(format!("{}.{}", stream.name, field), ty);
        }
    }
    for wire in &module.wires {
        symbols.insert(wire.name.clone(), wire.ty.clone());
    }
    for reg in &module.regs {
        symbols.insert(reg.name.clone(), reg.ty.clone());
    }
    for memory in &module.memories {
        symbols.insert(memory.name.clone(), memory.elem_ty.clone());
    }
    symbols
}

fn param_values(module: &Module) -> HashMap<String, String> {
    module
        .params
        .iter()
        .map(|param| (param.name.clone(), param.value.clone()))
        .collect()
}

fn enum_emit_info(module: &Module) -> HashMap<String, EnumEmitInfo> {
    module
        .enums
        .iter()
        .map(|enum_decl| {
            (
                enum_decl.name.clone(),
                EnumEmitInfo {
                    width: enum_value_width(enum_decl.variants.len()),
                    variants: enum_decl
                        .variants
                        .iter()
                        .map(|variant| variant.name.clone())
                        .collect(),
                },
            )
        })
        .collect()
}

fn enum_value_width(variant_count: usize) -> u32 {
    let mut max_value = variant_count.saturating_sub(1);
    let mut width = 1;
    while max_value > 1 {
        max_value >>= 1;
        width += 1;
    }
    width
}

fn ready_valid_fields(
    direction: Direction,
    payload_ty: &Type,
) -> Vec<(&'static str, Direction, Type)> {
    match direction {
        Direction::Input => vec![
            ("valid", Direction::Input, Type::Bit),
            ("ready", Direction::Output, Type::Bit),
            ("data", Direction::Input, payload_ty.clone()),
        ],
        Direction::Output => vec![
            ("valid", Direction::Output, Type::Bit),
            ("ready", Direction::Input, Type::Bit),
            ("data", Direction::Output, payload_ty.clone()),
        ],
    }
}

fn lower_assignment_target(
    lhs_target: Option<&ravel_ast::TargetRef>,
    raw_lhs: &str,
    ctx: &EmitContext,
) -> String {
    if let Some(target) = lhs_target {
        let label = target.label();
        if ctx.symbols.contains_key(&label) {
            return lower_field_label(&label);
        }
    }
    raw_lhs.to_string()
}

fn lower_assignment_expr(rhs_expr: Option<&Expr>, raw_rhs: &str, ctx: &EmitContext) -> String {
    match rhs_expr {
        Some(expr) => lower_parsed_expr(expr, ctx).unwrap_or_else(|| lower_expr(raw_rhs)),
        None => lower_expr(raw_rhs),
    }
}

fn lower_assignment_expr_for_target(
    rhs_expr: Option<&Expr>,
    raw_rhs: &str,
    target_ty: Option<&Type>,
    ctx: &EmitContext,
) -> String {
    if let Some(Type::Custom(enum_name)) = target_ty {
        if let Some(expr) = rhs_expr {
            if let Some(lowered) = lower_parsed_expr_for_enum_target(expr, enum_name, ctx) {
                return lowered;
            }
        }
        if let Some(value) = simple_ident_expr(rhs_expr, raw_rhs) {
            if ctx.enum_has_variant(enum_name, &value) {
                return ctx.enum_variant_label(enum_name, &value);
            }
        }
    }
    lower_assignment_expr(rhs_expr, raw_rhs, ctx)
}

fn simple_ident_expr(rhs_expr: Option<&Expr>, raw_rhs: &str) -> Option<String> {
    match rhs_expr {
        Some(Expr::Ident(name)) => Some(name.clone()),
        Some(_) => None,
        None => {
            let value = raw_rhs.trim();
            (!value.is_empty()
                && value
                    .chars()
                    .all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
                && !value.chars().next().is_some_and(|ch| ch.is_ascii_digit()))
            .then(|| value.to_string())
        }
    }
}

fn lower_parsed_expr(expr: &Expr, ctx: &EmitContext) -> Option<String> {
    match expr {
        Expr::Ident(name) => Some(
            ctx.param_value(name)
                .map(str::to_string)
                .unwrap_or_else(|| name.clone()),
        ),
        Expr::IntLiteral(value) => Some(value.clone()),
        Expr::BoolLiteral(value) => Some(bool_literal_label(*value).to_string()),
        Expr::Unary { op, expr } => lower_unary_expr(*op, expr, ctx),
        Expr::Binary { op, lhs, rhs } => lower_binary_expr(*op, lhs, rhs, ctx),
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => lower_ternary_expr(cond, when_true, when_false, ctx),
        Expr::FieldAccess { base, field } => lower_field_access(base, field, ctx),
        Expr::Call { callee, args } if is_width_helper(callee) => {
            lower_width_helper(callee, args, ctx)
        }
        _ => None,
    }
}

fn lower_parsed_expr_for_enum_target(
    expr: &Expr,
    enum_name: &str,
    ctx: &EmitContext,
) -> Option<String> {
    match expr {
        Expr::Ident(name) if ctx.enum_has_variant(enum_name, name) => {
            Some(ctx.enum_variant_label(enum_name, name))
        }
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => {
            let cond = lower_parsed_expr(cond, ctx)?;
            let when_true = lower_parsed_expr_for_enum_target(when_true, enum_name, ctx)?;
            let when_false = lower_parsed_expr_for_enum_target(when_false, enum_name, ctx)?;
            Some(format!("({cond} ? {when_true} : {when_false})"))
        }
        _ => lower_parsed_expr(expr, ctx),
    }
}

fn lower_unary_expr(op: UnaryOp, expr: &Expr, ctx: &EmitContext) -> Option<String> {
    match op {
        UnaryOp::Not => {
            let expr = lower_parsed_expr(expr, ctx)?;
            Some(format!("(!{expr})"))
        }
    }
}

fn lower_binary_expr(op: BinaryOp, lhs: &Expr, rhs: &Expr, ctx: &EmitContext) -> Option<String> {
    if !is_supported_binary_op(op) {
        return None;
    }

    if is_enum_equality_op(op) {
        if let Some(enum_name) = ctx
            .enum_name_for_expr(lhs)
            .or_else(|| ctx.enum_name_for_expr(rhs))
        {
            let lhs = lower_parsed_expr_for_enum_target(lhs, &enum_name, ctx)?;
            let rhs = lower_parsed_expr_for_enum_target(rhs, &enum_name, ctx)?;
            return Some(format!("({lhs} {} {rhs})", binary_op_label(op)));
        }
    }

    let lhs = lower_parsed_expr(lhs, ctx)?;
    let rhs = lower_parsed_expr(rhs, ctx)?;
    Some(format!("({lhs} {} {rhs})", binary_op_label(op)))
}

fn lower_ternary_expr(
    cond: &Expr,
    when_true: &Expr,
    when_false: &Expr,
    ctx: &EmitContext,
) -> Option<String> {
    let cond = lower_parsed_expr(cond, ctx)?;
    let when_true = lower_parsed_expr(when_true, ctx)?;
    let when_false = lower_parsed_expr(when_false, ctx)?;
    Some(format!("({cond} ? {when_true} : {when_false})"))
}

fn lower_field_access(base: &Expr, field: &str, ctx: &EmitContext) -> Option<String> {
    let label = field_access_label(base, field)?;
    if let Some(lowered) = lower_ready_valid_fire(&label, &ctx.symbols) {
        return Some(lowered);
    }
    ctx.symbols
        .contains_key(&label)
        .then(|| lower_field_label(&label))
}

fn lower_ready_valid_fire(label: &str, symbols: &HashMap<String, Type>) -> Option<String> {
    let stream = label.strip_suffix(".fire")?;
    let valid = format!("{stream}.valid");
    let ready = format!("{stream}.ready");
    (symbols.contains_key(&valid) && symbols.contains_key(&ready)).then(|| {
        format!(
            "({} && {})",
            lower_field_label(&valid),
            lower_field_label(&ready)
        )
    })
}

fn field_access_label(base: &Expr, field: &str) -> Option<String> {
    match base {
        Expr::Ident(name) => Some(format!("{name}.{field}")),
        Expr::FieldAccess {
            base,
            field: parent,
        } => field_access_label(base, parent).map(|base| format!("{base}.{field}")),
        _ => None,
    }
}

fn lower_field_label(label: &str) -> String {
    label.replace('.', "_")
}

fn is_supported_binary_op(op: BinaryOp) -> bool {
    matches!(
        op,
        BinaryOp::Add
            | BinaryOp::Sub
            | BinaryOp::Eq
            | BinaryOp::NotEq
            | BinaryOp::Lt
            | BinaryOp::Le
            | BinaryOp::Gt
            | BinaryOp::Ge
            | BinaryOp::And
            | BinaryOp::Or
    )
}

fn lower_width_helper(callee: &str, args: &[Expr], ctx: &EmitContext) -> Option<String> {
    let [Expr::Ident(name), Expr::IntLiteral(width)] = args else {
        return None;
    };
    let target_width = width.parse::<u32>().ok()?;
    let source_ty = ctx.symbols.get(name)?;
    let source_width = sv_type_width(source_ty)?;
    if let Some(value) = ctx.param_value(name) {
        return Some(value.to_string());
    }

    match callee {
        "zext" => lower_zero_extend(name, source_width, target_width),
        "sext" => lower_sign_extend(name, source_width, target_width),
        "trunc" => lower_truncate(name, source_width, target_width),
        _ => None,
    }
}

fn lower_zero_extend(name: &str, source_width: u32, target_width: u32) -> Option<String> {
    if target_width == source_width {
        return Some(name.to_string());
    }
    if target_width < source_width {
        return None;
    }
    let extra = target_width - source_width;
    Some(format!("{{{{{extra}{{1'b0}}}}, {name}}}"))
}

fn lower_sign_extend(name: &str, source_width: u32, target_width: u32) -> Option<String> {
    if target_width == source_width {
        return Some(name.to_string());
    }
    if target_width < source_width {
        return None;
    }
    let extra = target_width - source_width;
    let sign_bit = if source_width == 1 {
        name.to_string()
    } else {
        format!("{name}[{}]", source_width - 1)
    };
    Some(format!("{{{{{extra}{{{sign_bit}}}}}, {name}}}"))
}

fn lower_truncate(name: &str, source_width: u32, target_width: u32) -> Option<String> {
    if target_width == source_width {
        return Some(name.to_string());
    }
    if target_width == 0 || target_width > source_width {
        return None;
    }
    if target_width == 1 {
        Some(format!("{name}[0]"))
    } else {
        Some(format!("{name}[{}:0]", target_width - 1))
    }
}

fn sv_type_width(ty: &Type) -> Option<u32> {
    match ty {
        Type::Bit | Type::Bool => Some(1),
        Type::UInt(width) | Type::Int(width) => Some(*width),
        _ => None,
    }
}

fn is_width_helper(callee: &str) -> bool {
    matches!(callee, "zext" | "sext" | "trunc")
}

fn binary_op_label(op: BinaryOp) -> &'static str {
    match op {
        BinaryOp::Add => "+",
        BinaryOp::Sub => "-",
        BinaryOp::Eq => "==",
        BinaryOp::NotEq => "!=",
        BinaryOp::Lt => "<",
        BinaryOp::Le => "<=",
        BinaryOp::Gt => ">",
        BinaryOp::Ge => ">=",
        BinaryOp::And => "&&",
        BinaryOp::Or => "||",
    }
}

fn is_enum_equality_op(op: BinaryOp) -> bool {
    matches!(op, BinaryOp::Eq | BinaryOp::NotEq)
}

fn bool_literal_label(value: bool) -> &'static str {
    if value {
        "1'b1"
    } else {
        "1'b0"
    }
}

fn lower_expr(expr: &str) -> String {
    // Fallback path for expressions that are not in the narrow parsed helper
    // lowering slice yet.
    expr.to_string()
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::Value;

    #[test]
    fn stream_expansion_matches_ready_valid_fields() {
        // Verify that ravel-ir::expand_stream and ravel-emit-sv::ready_valid_fields
        use ravel_ast::{Direction, StreamPort, Type};
        use ravel_span::Span;
        let span = Span::line("test.rvl", 1);

        for (dir_name, direction, payload_ty) in [
            ("input", Direction::Input, Type::UInt(8)),
            ("output", Direction::Output, Type::UInt(16)),
        ] {
            let stream = StreamPort {
                name: "s".into(),
                direction,
                payload_ty: payload_ty.clone(),
                span: span.clone(),
            };
            let exp = ravel_ir::expand_stream(&stream, &span);
            let fields = ready_valid_fields(direction, &payload_ty);

            assert_eq!(fields.len(), 3, "{} stream should have 3 fields", dir_name);

            // valid
            assert_eq!(
                exp.valid.direction, fields[0].1,
                "{} stream valid direction mismatch: IR={:?} emitter={:?}",
                dir_name, exp.valid.direction, fields[0].1
            );
            // ready
            assert_eq!(
                exp.ready.direction, fields[1].1,
                "{} stream ready direction mismatch: IR={:?} emitter={:?}",
                dir_name, exp.ready.direction, fields[1].1
            );
            // data
            assert_eq!(
                exp.data.direction, fields[2].1,
                "{} stream data direction mismatch: IR={:?} emitter={:?}",
                dir_name, exp.data.direction, fields[2].1
            );
        }
    }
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

    fn sv_golden_path_for(example_path: &str) -> PathBuf {
        let stem = Path::new(example_path)
            .file_stem()
            .expect("example path should have a file stem")
            .to_str()
            .expect("example file stem should be UTF-8");
        workspace_path(format!("tests/golden/{stem}.sv"))
    }

    #[test]
    fn emits_current_gate_examples_from_status() {
        for path in current_gate_examples() {
            let source =
                std::fs::read_to_string(workspace_path(&path)).expect("example should be readable");
            let module = ravel_parser::parse_module(&source, &path)
                .unwrap_or_else(|err| panic!("{path} should parse: {err:?}"));
            let diagnostics = ravel_check::check_module(&module);

            assert!(
                diagnostics.is_empty(),
                "expected checked {path} before emission, got {diagnostics:#?}"
            );
            assert!(
                check_emit_supported(&module).is_empty(),
                "expected {path} emit support"
            );
            assert_eq!(
                emit_systemverilog(&module),
                std::fs::read_to_string(sv_golden_path_for(&path))
                    .expect("SV golden should be readable"),
                "{path}"
            );
        }
    }

    #[test]
    fn emits_limited_wire_comb_assert_contract() {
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
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked limited surface before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/limited_wire_comb_assert.sv")
        );
    }

    #[test]
    fn emits_sva_assertion_for_parsed_property() {
        let module = ravel_parser::parse_module(
            r#"module SvaAssert {
  input clk: clock;
  input rst: reset;
  input en: bit;
  output flag: bit;

  reg triggered: bit reset 0;

  seq on rising(clk) reset rst {
    triggered := 1;
  }

  assert triggered == 1;
  drive flag = triggered;
}
"#,
            "sva_assert.rvl",
        )
        .expect("sva assert source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked sva assert before emission"
        );
        let sv = emit_systemverilog(&module);
        assert!(
            sv.contains("assert property (@(posedge clk) disable iff (rst) ((triggered == 1)));"),
            "expected clocked SVA assert property, got:\n{sv}"
        );
        // Should NOT contain the comment fallback
        assert!(!sv.contains("RavelHDL assertions are preserved"));
    }

    #[test]
    fn emits_direct_width_helper_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module HelperLowering {
  input a: u8;
  input b: i8;
  output y: u9;
  output z: i9;
  output w: u4;

  drive y = zext(a, 9);
  drive z = sext(b, 9);
  drive w = trunc(a, 4);
}
"#,
            "helper_lowering.rvl",
        )
        .expect("direct helper lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked direct helper lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/direct_helper_lowering.sv")
        );
    }

    #[test]
    fn emits_binary_helper_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module BinaryHelperLowering {
  input a: u8;
  input b: u8;
  output y: u9;

  wire sum: u9;

  comb {
    sum = zext(a, 9) + zext(b, 9);
  }

  drive y = sum;
}
"#,
            "binary_helper_lowering.rvl",
        )
        .expect("binary helper lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked binary helper lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/binary_helper_lowering.sv")
        );
    }

    #[test]
    fn emits_comparison_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module ComparisonLowering {
  input a: u8;
  input b: u8;
  output y: bit;

  wire sum: u9;

  comb {
    sum = zext(a, 9) + zext(b, 9);
  }

  drive y = sum > 255;
}
"#,
            "comparison_lowering.rvl",
        )
        .expect("comparison lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked comparison lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/comparison_lowering.sv")
        );
    }

    #[test]
    fn emits_ternary_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module TernaryLowering {
  input a: u8;
  input b: u8;
  output y: u8;

  wire sum: u9;
  wire overflow: bit;

  comb {
    sum = zext(a, 9) + zext(b, 9);
    overflow = sum > 255;
  }

  drive y = overflow ? 255 : trunc(sum, 8);
}
"#,
            "ternary_lowering.rvl",
        )
        .expect("ternary lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked ternary lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/ternary_lowering.sv")
        );
    }

    #[test]
    fn emits_enum_ternary_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module EnumTernaryLowering {
  input clk: clock;
  input rst: reset;
  input sel: bit;
  output y: bit;

  enum State {
    Idle,
    Busy,
  }

  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    state := sel ? Busy : Idle;
  }

  drive y = sel;
}
"#,
            "enum_ternary_lowering.rvl",
        )
        .expect("enum ternary lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked enum ternary lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/enum_ternary_lowering.sv")
        );
    }

    #[test]
    fn emits_enum_comparison_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module EnumComparisonLowering {
  input clk: clock;
  input rst: reset;
  output idle: bit;
  output not_busy: bit;
  output seen_out: bit;

  enum State {
    Idle,
    Busy,
  }

  reg state: State reset Idle;
  reg seen: bit reset 0;

  seq on rising(clk) reset rst {
    when state == Idle {
      seen := 1;
    }
  }

  drive idle = state == Idle;
  drive not_busy = Busy != state;
  drive seen_out = seen;
}
"#,
            "enum_comparison_lowering.rvl",
        )
        .expect("enum comparison lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked enum comparison lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            r#"module EnumComparisonLowering (
    input logic clk,
    input logic rst,
    output logic idle,
    output logic not_busy,
    output logic seen_out
);

  localparam logic State_Idle = 1'd0;
  localparam logic State_Busy = 1'd1;

  logic state;
  logic seen;

  always_ff @(posedge clk) begin
    if (rst) begin
      state <= State_Idle;
      seen <= 0;
    end else begin
      if ((state == State_Idle)) begin
        seen <= 1;
      end
    end
  end

  assign idle = (state == State_Idle);
  assign not_busy = (State_Busy != state);
  assign seen_out = seen;
endmodule
"#
        );
    }

    #[test]
    fn emits_constant_param_sync_memory_depth_contract() {
        let module = ravel_parser::parse_module(
            r#"module ParamDepthMemory {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u8;

  param DEPTH: u32 = 16;
  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=DEPTH, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
            "param_depth_memory.rvl",
        )
        .expect("param depth memory source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked param depth memory before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            r#"module ParamDepthMemory (
    input logic clk,
    input logic rst,
    input logic [3:0] addr,
    output logic [7:0] y
);

  logic [7:0] rdata;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      rdata <= 0;
    end else begin
      rdata <= ram[addr];
    end
  end

  assign y = rdata;
endmodule
"#
        );
    }

    #[test]
    fn emits_decimal_param_rhs_as_literal_contract() {
        let module = ravel_parser::parse_module(
            r#"module ParamRhsComparison {
  input count: u5;
  output ready: bit;

  param DEPTH: u32 = 16;

  drive ready = count != DEPTH;
}
"#,
            "param_rhs_comparison.rvl",
        )
        .expect("param RHS comparison source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked param RHS comparison before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            r#"module ParamRhsComparison (
    input logic [4:0] count,
    output logic ready
);

  assign ready = (count != 16);
endmodule
"#
        );
    }

    #[test]
    fn emits_memory_write_method_call_sugar_contract() {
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
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked memory write method sugar before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            r#"module MemoryWriteMethodSugar (
    input logic clk,
    input logic rst,
    input logic [3:0] addr,
    input logic [7:0] wdata,
    output logic [7:0] y
);

  logic [7:0] out;
  logic [7:0] ram [0:15];

  always_ff @(posedge clk) begin
    if (rst) begin
      out <= 0;
    end else begin
      ram[addr] <= wdata;
      out <= ram[addr];
    end
  end

  assign y = out;
endmodule
"#
        );
    }

    #[test]
    fn emits_boolean_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module BooleanLowering {
  input a: bit;
  input b: bit;
  output y: bool;
  output z: bool;

  drive y = !a || b;
  drive z = true && !false;
}
"#,
            "boolean_lowering.rvl",
        )
        .expect("boolean lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked boolean lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/boolean_lowering.sv")
        );
    }

    // ── check_emit_supported ─────────────────────────────────────────

    #[test]
    fn backend_check_returns_empty_for_current_gate_counter() {
        let module = ravel_parser::parse_module(
            &std::fs::read_to_string(workspace_path("examples/counter.rvl"))
                .expect("counter.rvl should be readable"),
            "counter.rvl",
        )
        .expect("counter.rvl should parse");
        let diags = check_emit_supported(&module);
        assert!(
            diags.is_empty(),
            "check_emit_supported should return empty for counter, got {diags:#?}"
        );
    }

    #[test]
    fn backend_check_flags_unsupported_method_call_in_rhs() {
        use ravel_ast::{Drive, Expr};
        use ravel_span::Span;

        let mut module = ravel_ast::Module::new("Test", Span::line("test.rvl", 1));
        module.drives.push(Drive {
            lhs: "x".into(),
            lhs_target: Some(ravel_ast::TargetRef::Ident("x".into())),
            rhs: "ram.read(addr)".into(),
            rhs_expr: Some(Expr::MethodCall {
                receiver: Box::new(Expr::Ident("ram".into())),
                method: "read".into(),
                args: vec![Expr::Ident("addr".into())],
            }),
            span: Span::line("test.rvl", 2),
        });

        let diags = check_emit_supported(&module);
        assert!(!diags.is_empty(), "should flag unsupported method call");
        assert_eq!(diags[0].code, "RVL0904");
        assert!(diags[0].message.contains("read"));
    }

    #[test]
    fn backend_check_flags_unsupported_call_in_rhs() {
        use ravel_ast::{Drive, Expr};
        use ravel_span::Span;

        let mut module = ravel_ast::Module::new("Test", Span::line("test.rvl", 1));
        module.drives.push(Drive {
            lhs: "x".into(),
            lhs_target: Some(ravel_ast::TargetRef::Ident("x".into())),
            rhs: "foo(a)".into(),
            rhs_expr: Some(Expr::Call {
                callee: "foo".into(),
                args: vec![Expr::Ident("a".into())],
            }),
            span: Span::line("test.rvl", 2),
        });

        let diags = check_emit_supported(&module);
        assert!(!diags.is_empty(), "should flag unsupported call");
        assert_eq!(diags[0].code, "RVL0903");
        assert!(diags[0].message.contains("foo"));
    }

    #[test]
    fn backend_check_accepts_width_helper_calls() {
        use ravel_ast::{Drive, Expr};
        use ravel_span::Span;

        let mut module = ravel_ast::Module::new("Test", Span::line("test.rvl", 1));
        module.drives.push(Drive {
            lhs: "x".into(),
            lhs_target: Some(ravel_ast::TargetRef::Ident("x".into())),
            rhs: "zext(a, 8)".into(),
            rhs_expr: Some(Expr::Call {
                callee: "zext".into(),
                args: vec![Expr::Ident("a".into()), Expr::IntLiteral("8".into())],
            }),
            span: Span::line("test.rvl", 2),
        });

        let diags = check_emit_supported(&module);
        assert!(
            diags.is_empty(),
            "width helpers should be supported, got {diags:#?}"
        );
    }

    #[test]
    fn backend_check_empty_for_all_current_gates() {
        for path in current_gate_examples() {
            let full_path = workspace_path(&path);
            let module = ravel_parser::parse_module(
                &std::fs::read_to_string(&full_path)
                    .unwrap_or_else(|e| panic!("{path} should be readable: {e}")),
                &path,
            )
            .unwrap_or_else(|e| panic!("{path} should parse: {e:?}"));
            let diags = check_emit_supported(&module);
            assert!(
                diags.is_empty(),
                "check_emit_supported should return empty for current gate {path}, got {diags:#?}"
            );
        }
    }

    #[test]
    fn trace_comments_goldens_match_all_four_reference_examples() {
        let refs: &[(&str, &str)] = &[
            (
                "examples/counter.rvl",
                include_str!("../../../tests/golden/trace_counter.sv"),
            ),
            (
                "examples/ready_valid_register_slice.rvl",
                include_str!("../../../tests/golden/trace_ready_valid_register_slice.sv"),
            ),
            (
                "examples/single_port_read.rvl",
                include_str!("../../../tests/golden/trace_single_port_read.sv"),
            ),
            (
                "examples/fsm_memory_guarded.rvl",
                include_str!("../../../tests/golden/trace_fsm_memory_guarded.sv"),
            ),
        ];
        for (example, expected) in refs {
            let module = ravel_parser::parse_module(
                &std::fs::read_to_string(workspace_path(example)).unwrap(),
                example,
            )
            .unwrap();
            let canonical = ravel_ir::canonicalize(module);
            let sv = emit_systemverilog_with_trace(&canonical.module, &canonical.trace_map);
            assert_eq!(sv, *expected, "trace golden mismatch for {example}");
        }
    }
}
