use std::collections::HashMap;

use ravel_ast::{BinaryOp, Direction, Expr, Module, Type, UnaryOp};
use ravel_diagnostics::Diagnostic;

pub fn check_emit_supported(_module: &Module) -> Vec<Diagnostic> {
    Vec::new()
}

#[derive(Clone, Debug)]
struct EnumEmitInfo {
    width: u32,
    variants: Vec<String>,
}

#[derive(Clone, Debug)]
struct EmitContext {
    symbols: HashMap<String, Type>,
    enums: HashMap<String, EnumEmitInfo>,
}

impl EmitContext {
    fn new(module: &Module) -> Self {
        Self {
            symbols: symbol_types(module),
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

    fn enum_variant_label(&self, enum_name: &str, variant: &str) -> String {
        format!("{enum_name}_{variant}")
    }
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
        for (field, direction, ty) in
            ready_valid_fields(stream.direction.clone(), &stream.payload_ty)
        {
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
    for port in &module.ports {
        symbols.insert(port.name.clone(), port.ty.clone());
    }
    for stream in &module.streams {
        for (field, _, ty) in ready_valid_fields(stream.direction.clone(), &stream.payload_ty) {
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
        Expr::Ident(name) => Some(name.clone()),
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

    #[test]
    fn emits_saturating_add_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/saturating_add.rvl"),
            "examples/saturating_add.rvl",
        )
        .expect("saturating_add example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked saturating_add before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/saturating_add.sv")
        );
    }

    #[test]
    fn emits_ready_valid_pass_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_pass.rvl"),
            "examples/ready_valid_pass.rvl",
        )
        .expect("ready/valid passthrough example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked ready_valid_pass before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/ready_valid_pass.sv")
        );
    }

    #[test]
    fn emits_ready_valid_fire_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_fire.rvl"),
            "examples/ready_valid_fire.rvl",
        )
        .expect("ready/valid fire example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked ready_valid_fire before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/ready_valid_fire.sv")
        );
    }

    #[test]
    fn emits_ready_valid_when_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/ready_valid_when.rvl"),
            "examples/ready_valid_when.rvl",
        )
        .expect("ready/valid when example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked ready_valid_when before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/ready_valid_when.sv")
        );
    }

    #[test]
    fn emits_seq_when_else_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_when_else.rvl"),
            "examples/seq_when_else.rvl",
        )
        .expect("seq_when_else example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked seq_when_else before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/seq_when_else.sv")
        );
    }

    #[test]
    fn emits_seq_when_else_memory_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_when_else_memory.rvl"),
            "examples/seq_when_else_memory.rvl",
        )
        .expect("seq_when_else_memory example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked seq_when_else_memory before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/seq_when_else_memory.sv")
        );
    }

    #[test]
    fn emits_nested_seq_when_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/nested_seq_when.rvl"),
            "examples/nested_seq_when.rvl",
        )
        .expect("nested_seq_when example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked nested_seq_when before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/nested_seq_when.sv")
        );
    }

    #[test]
    fn emits_deep_nested_seq_when_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/deep_nested_seq_when.rvl"),
            "examples/deep_nested_seq_when.rvl",
        )
        .expect("deep_nested_seq_when example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked deep_nested_seq_when before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/deep_nested_seq_when.sv")
        );
    }

    #[test]
    fn emits_seq_else_if_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/seq_else_if.rvl"),
            "examples/seq_else_if.rvl",
        )
        .expect("seq_else_if example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked seq_else_if before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/seq_else_if.sv")
        );
    }

    #[test]
    fn emits_nested_sync_memory_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/nested_sync_memory.rvl"),
            "examples/nested_sync_memory.rvl",
        )
        .expect("nested_sync_memory example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked nested_sync_memory before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/nested_sync_memory.sv")
        );
    }

    #[test]
    fn emits_guarded_sync_memory_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/guarded_sync_memory.rvl"),
            "examples/guarded_sync_memory.rvl",
        )
        .expect("guarded_sync_memory example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked guarded_sync_memory before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/guarded_sync_memory.sv")
        );
    }

    #[test]
    fn emits_single_port_memory_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/single_port_mem.rvl"),
            "examples/single_port_mem.rvl",
        )
        .expect("single_port_mem example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked single_port_mem before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/single_port_mem.sv")
        );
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
    fn emits_fsm_minimal_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_minimal.rvl"),
            "examples/fsm_minimal.rvl",
        )
        .expect("fsm_minimal example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked fsm_minimal before emission, got {diagnostics:#?}"
        );
        assert!(
            check_emit_supported(&module).is_empty(),
            "expected fsm_minimal emit support"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/fsm_minimal.sv")
        );
    }

    #[test]
    fn emits_fsm_memory_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_memory.rvl"),
            "examples/fsm_memory.rvl",
        )
        .expect("fsm_memory example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked fsm_memory before emission, got {diagnostics:#?}"
        );
        assert!(
            check_emit_supported(&module).is_empty(),
            "expected fsm_memory emit support"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/fsm_memory.sv")
        );
    }

    #[test]
    fn emits_fsm_memory_guarded_golden_systemverilog() {
        let module = ravel_parser::parse_module(
            include_str!("../../../examples/fsm_memory_guarded.rvl"),
            "examples/fsm_memory_guarded.rvl",
        )
        .expect("fsm_memory_guarded example should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked fsm_memory_guarded before emission, got {diagnostics:#?}"
        );
        assert!(
            check_emit_supported(&module).is_empty(),
            "expected fsm_memory_guarded emit support"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/fsm_memory_guarded.sv")
        );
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
}
