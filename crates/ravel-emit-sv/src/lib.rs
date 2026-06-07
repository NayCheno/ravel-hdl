use std::collections::{HashMap, HashSet};

use ravel_ast::{BinaryOp, Direction, Expr, Module, Type, UnaryOp};
use ravel_diagnostics::Diagnostic;
use ravel_ir::{
    expr_path, int_literal_width, integer_width, is_integer_type, merge_integer_types,
    parse_int_literal,
};

/// Conservative backend support check: traverses the Module AST and flags
/// expressions / constructs that the emitter cannot lower deterministically.
/// Returns empty for all current-gate examples.
pub fn check_emit_supported(module: &Module) -> Vec<Diagnostic> {
    let mut diags = Vec::new();
    check_module(module, &mut diags);
    diags
}

pub fn check_emit_supported_compile_unit(modules: &[Module]) -> Vec<Diagnostic> {
    let mut diags = Vec::new();
    for module in modules {
        check_module(module, &mut diags);
    }
    check_instance_param_override_support(modules, &mut diags);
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

fn check_instance_param_override_support(modules: &[Module], diags: &mut Vec<Diagnostic>) {
    let structural_refs = structural_param_refs_by_module(modules);
    for module in modules {
        for instance in &module.instances {
            let Some(child_structural_refs) = structural_refs.get(&instance.module) else {
                continue;
            };
            for param in &instance.param_overrides {
                if child_structural_refs.contains(&param.name) {
                    diags.push(backend_diag(
                        "RVL0913",
                        format!(
                            "instance `{}` parameter override `{}` cannot be emitted because the child parameter is used in a structural width or memory depth",
                            instance.name, param.name
                        ),
                        Some(param.span.clone()),
                        Some("Only scalar same-file parameter overrides that do not require port-width, stream-payload, register, wire, or memory-depth recomputation are supported.".into()),
                    ));
                }
            }
        }
    }
}

fn structural_param_refs_by_module(modules: &[Module]) -> HashMap<String, HashSet<String>> {
    modules
        .iter()
        .map(|module| (module.name.clone(), collect_structural_param_refs(module)))
        .collect()
}

fn collect_structural_param_refs(module: &Module) -> HashSet<String> {
    let mut refs = HashSet::new();
    for port in &module.ports {
        refs.extend(port.type_param_refs.iter().cloned());
    }
    for stream in &module.streams {
        refs.extend(stream.payload_type_param_refs.iter().cloned());
    }
    for reg in &module.regs {
        refs.extend(reg.type_param_refs.iter().cloned());
    }
    for wire in &module.wires {
        refs.extend(wire.type_param_refs.iter().cloned());
    }
    for memory in &module.memories {
        refs.extend(memory.elem_type_param_refs.iter().cloned());
        if let Some(name) = &memory.depth_param_ref {
            refs.insert(name.clone());
        }
    }
    refs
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
    raw: &str,
    span: &ravel_span::Span,
    context: &str,
    diags: &mut Vec<Diagnostic>,
) {
    if let Some(ref expr) = expr_opt {
        check_expr(expr, span, context, diags);
    } else if !raw.trim().is_empty() {
        diags.push(backend_diag(
            "RVL0905",
            format!(
                "unsupported raw expression in {context}: `{}`; parsed expression is not available",
                raw.trim()
            ),
            Some(span.clone()),
            Some(
                "Rewrite using supported parsed expression forms before emitting SystemVerilog."
                    .into(),
            ),
        ));
    }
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
                    Some("Use an operator supported by the typed lowering path or split the expression into supported subexpressions.".into()),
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
                    Some("Use a supported width helper (zext/sext/trunc) or add typed lowering for this call.".into()),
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
                Some("Use a supported expression form or add typed lowering for this method call.".into()),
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

#[derive(Default)]
struct SvNameAllocator {
    used: HashSet<String>,
}

impl SvNameAllocator {
    fn allocate(&mut self, preferred: String) -> String {
        let base = if preferred.is_empty() {
            "_".to_string()
        } else {
            preferred
        };
        let mut candidate = base.clone();
        let mut suffix = 2;
        while !self.used.insert(candidate.clone()) {
            candidate = format!("{base}_rvl{suffix}");
            suffix += 1;
        }
        candidate
    }
}

#[derive(Clone, Debug, Default)]
struct LocalNameMaps {
    param_names: HashMap<String, String>,
    signal_names: HashMap<String, String>,
    enum_variant_names: HashMap<(String, String), String>,
    instance_names: HashMap<String, String>,
}

#[derive(Clone, Debug)]
struct EmitContext {
    symbols: HashMap<String, Type>,
    params: HashMap<String, String>,
    enums: HashMap<String, EnumEmitInfo>,
    module_names: HashMap<String, String>,
    param_names: HashMap<String, String>,
    signal_names: HashMap<String, String>,
    enum_variant_names: HashMap<(String, String), String>,
    instance_names: HashMap<String, String>,
}

impl EmitContext {
    fn with_module_names(module: &Module, module_names: &HashMap<String, String>) -> Self {
        let local_names = local_name_maps(module);
        Self {
            symbols: symbol_types(module),
            params: param_values(module),
            enums: enum_emit_info(module),
            module_names: module_names.clone(),
            param_names: local_names.param_names,
            signal_names: local_names.signal_names,
            enum_variant_names: local_names.enum_variant_names,
            instance_names: local_names.instance_names,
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

    fn enum_name_for_label(&self, label: &str) -> Option<&str> {
        let Type::Custom(enum_name) = self.symbols.get(label)? else {
            return None;
        };
        self.enums
            .contains_key(enum_name)
            .then_some(enum_name.as_str())
    }

    fn enum_has_unused_encodings(&self, enum_name: &str) -> bool {
        let Some(info) = self.enums.get(enum_name) else {
            return false;
        };
        let encodings = 1u128.checked_shl(info.width.min(127)).unwrap_or(u128::MAX);
        (info.variants.len() as u128) < encodings
    }

    fn enum_variant_label(&self, enum_name: &str, variant: &str) -> String {
        self.enum_variant_names
            .get(&(enum_name.to_string(), variant.to_string()))
            .cloned()
            .unwrap_or_else(|| sanitize_sv_ident_base(&format!("{enum_name}_{variant}")))
    }

    fn sv_module_name(&self, name: &str) -> String {
        self.module_names
            .get(name)
            .cloned()
            .unwrap_or_else(|| sanitize_sv_ident_base(name))
    }

    fn sv_signal_label(&self, label: &str) -> String {
        self.signal_names
            .get(label)
            .cloned()
            .unwrap_or_else(|| sanitize_sv_flat_label(label))
    }

    fn sv_param_label(&self, name: &str) -> String {
        self.param_names
            .get(name)
            .cloned()
            .unwrap_or_else(|| sanitize_sv_ident_base(name))
    }

    fn sv_instance_name(&self, name: &str) -> String {
        self.instance_names
            .get(name)
            .cloned()
            .unwrap_or_else(|| sanitize_sv_ident_base(name))
    }

    fn infer_expr_type(&self, expr: &Expr) -> Option<Type> {
        match expr {
            Expr::Ident(name) => self.symbols.get(name).cloned(),
            Expr::IntLiteral(value) => parse_int_literal(value).map(|literal| {
                let width = int_literal_width(value);
                if literal.signed || literal.is_negative {
                    Type::Int(width)
                } else {
                    Type::UInt(width)
                }
            }),
            Expr::BoolLiteral(_) => Some(Type::Bool),
            Expr::Unary { op, expr } => match op {
                UnaryOp::Not => Some(Type::Bool),
                UnaryOp::BitNot => self.infer_expr_type(expr),
            },
            Expr::Binary { op, lhs, rhs } => match op {
                BinaryOp::Add | BinaryOp::Sub | BinaryOp::Mul | BinaryOp::Div | BinaryOp::Mod => {
                    self.infer_numeric_binary_type(lhs, rhs)
                }
                BinaryOp::Shl | BinaryOp::Shr => self.infer_expr_type(lhs),
                BinaryOp::BitAnd | BinaryOp::BitOr | BinaryOp::BitXor => {
                    self.infer_bitwise_binary_type(lhs, rhs)
                }
                BinaryOp::Eq
                | BinaryOp::NotEq
                | BinaryOp::Lt
                | BinaryOp::Le
                | BinaryOp::Gt
                | BinaryOp::Ge => Some(Type::Bit),
                BinaryOp::And | BinaryOp::Or => Some(Type::Bool),
            },
            Expr::Ternary {
                when_true,
                when_false,
                ..
            } => self.infer_branch_type(when_true, when_false),
            Expr::FieldAccess { .. } => {
                expr_path(expr).and_then(|path| self.symbols.get(&path).cloned())
            }
            Expr::Call { callee, args } if is_width_helper(callee) => infer_width_helper_type(args),
            _ => None,
        }
    }

    fn infer_numeric_binary_type(&self, lhs: &Expr, rhs: &Expr) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs)?;
        let rhs_ty = self.infer_expr_type(rhs)?;
        if lhs_ty == rhs_ty {
            return Some(lhs_ty);
        }
        if let Some(merged) = merge_integer_types(&lhs_ty, &rhs_ty) {
            return Some(merged);
        }
        if matches!(lhs, Expr::IntLiteral(_)) && is_integer_type(&rhs_ty) {
            return Some(rhs_ty);
        }
        if matches!(rhs, Expr::IntLiteral(_)) && is_integer_type(&lhs_ty) {
            return Some(lhs_ty);
        }
        None
    }

    fn infer_bitwise_binary_type(&self, lhs: &Expr, rhs: &Expr) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs)?;
        let rhs_ty = self.infer_expr_type(rhs)?;
        merge_integer_types(&lhs_ty, &rhs_ty).or_else(|| (lhs_ty == rhs_ty).then_some(lhs_ty))
    }

    fn infer_branch_type(&self, when_true: &Expr, when_false: &Expr) -> Option<Type> {
        let true_ty = self.infer_expr_type(when_true)?;
        let false_ty = self.infer_expr_type(when_false)?;
        if true_ty == false_ty {
            return Some(true_ty);
        }
        if let Some(merged) = merge_integer_types(&true_ty, &false_ty) {
            return Some(merged);
        }
        if matches!(when_true, Expr::IntLiteral(_)) && is_integer_type(&false_ty) {
            return Some(false_ty);
        }
        if matches!(when_false, Expr::IntLiteral(_)) && is_integer_type(&true_ty) {
            return Some(true_ty);
        }
        None
    }
}

fn module_name_map<'a>(modules: impl IntoIterator<Item = &'a Module>) -> HashMap<String, String> {
    let mut allocator = SvNameAllocator::default();
    let mut names = HashMap::new();
    for module in modules {
        let preferred = sanitize_sv_ident_base(&module.name);
        let emitted = allocator.allocate(preferred);
        names.insert(module.name.clone(), emitted);
    }
    names
}

fn local_name_maps(module: &Module) -> LocalNameMaps {
    let mut allocator = SvNameAllocator::default();
    let mut maps = LocalNameMaps::default();

    for param in &module.params {
        let preferred = sanitize_sv_ident_base(&param.name);
        maps.param_names
            .insert(param.name.clone(), allocator.allocate(preferred));
    }

    for label in emitted_signal_labels(module) {
        let preferred = sanitize_sv_flat_label(&label);
        maps.signal_names
            .insert(label, allocator.allocate(preferred));
    }

    for enum_decl in &module.enums {
        for variant in &enum_decl.variants {
            let preferred = sanitize_sv_ident_base(&format!("{}_{}", enum_decl.name, variant.name));
            maps.enum_variant_names.insert(
                (enum_decl.name.clone(), variant.name.clone()),
                allocator.allocate(preferred),
            );
        }
    }

    for instance in &module.instances {
        let preferred = sanitize_sv_ident_base(&instance.name);
        maps.instance_names
            .insert(instance.name.clone(), allocator.allocate(preferred));
    }

    maps
}

fn emitted_signal_labels(module: &Module) -> Vec<String> {
    let mut labels = Vec::new();
    labels.extend(module.ports.iter().map(|port| port.name.clone()));
    for stream in &module.streams {
        for (field, _, _) in ready_valid_fields(stream.direction, &stream.payload_ty) {
            labels.push(format!("{}.{}", stream.name, field));
        }
    }
    labels.extend(module.wires.iter().map(|wire| wire.name.clone()));
    labels.extend(module.regs.iter().map(|reg| reg.name.clone()));
    labels.extend(module.memories.iter().map(|memory| memory.name.clone()));
    labels
}

fn sanitize_sv_flat_label(label: &str) -> String {
    let joined = label
        .split('.')
        .map(sanitize_sv_ident_base)
        .collect::<Vec<_>>()
        .join("_");
    sanitize_sv_ident_base(&joined)
}

fn sanitize_sv_ident_base(name: &str) -> String {
    let mut out = String::new();
    for ch in name.chars() {
        if ch.is_ascii_alphanumeric() || ch == '_' {
            out.push(ch);
        } else {
            out.push('_');
        }
    }
    if out.is_empty() {
        out.push('_');
    }
    if out.chars().next().is_some_and(|ch| ch.is_ascii_digit()) {
        out.insert(0, '_');
    }
    if is_systemverilog_keyword(&out) {
        out.push_str("_rvl");
    }
    out
}

fn is_systemverilog_keyword(name: &str) -> bool {
    matches!(
        name,
        "alias"
            | "always"
            | "always_comb"
            | "always_ff"
            | "always_latch"
            | "and"
            | "assert"
            | "assign"
            | "assume"
            | "automatic"
            | "begin"
            | "bit"
            | "case"
            | "casex"
            | "casez"
            | "cell"
            | "class"
            | "clocking"
            | "config"
            | "const"
            | "constraint"
            | "cover"
            | "covergroup"
            | "coverpoint"
            | "default"
            | "defparam"
            | "design"
            | "disable"
            | "edge"
            | "else"
            | "end"
            | "endcase"
            | "endclass"
            | "endclocking"
            | "endconfig"
            | "endfunction"
            | "endgenerate"
            | "endmodule"
            | "endpackage"
            | "endprimitive"
            | "endprogram"
            | "endproperty"
            | "endspecify"
            | "endsequence"
            | "endtable"
            | "endtask"
            | "enum"
            | "event"
            | "final"
            | "for"
            | "force"
            | "foreach"
            | "forever"
            | "fork"
            | "function"
            | "generate"
            | "genvar"
            | "if"
            | "iff"
            | "initial"
            | "inout"
            | "input"
            | "inside"
            | "int"
            | "integer"
            | "interface"
            | "join"
            | "join_any"
            | "join_none"
            | "large"
            | "liblist"
            | "localparam"
            | "logic"
            | "macromodule"
            | "medium"
            | "module"
            | "nand"
            | "negedge"
            | "new"
            | "nor"
            | "not"
            | "or"
            | "output"
            | "package"
            | "parameter"
            | "posedge"
            | "primitive"
            | "program"
            | "property"
            | "pull0"
            | "pull1"
            | "pulldown"
            | "pullup"
            | "rcmos"
            | "real"
            | "realtime"
            | "ref"
            | "reg"
            | "release"
            | "repeat"
            | "return"
            | "scalared"
            | "sequence"
            | "shortint"
            | "signed"
            | "small"
            | "specify"
            | "specparam"
            | "static"
            | "string"
            | "strong0"
            | "strong1"
            | "supply0"
            | "supply1"
            | "table"
            | "task"
            | "time"
            | "tri"
            | "tri0"
            | "tri1"
            | "triand"
            | "trior"
            | "trireg"
            | "typedef"
            | "union"
            | "unsigned"
            | "uwire"
            | "vectored"
            | "void"
            | "wait"
            | "wand"
            | "weak0"
            | "weak1"
            | "while"
            | "wire"
            | "with"
            | "wor"
            | "xnor"
            | "xor"
    )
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

// ── SV line-level trace sidecar ────────────────────────────────────────────

/// One entry in the SV line-level trace sidecar, recording which emitted
/// SystemVerilog lines correspond to a source-level intent.
#[derive(Debug, Clone, serde::Serialize)]
pub struct SvLineRange {
    pub intent_id: u64,
    pub sv_line_start: usize,
    pub sv_line_end: usize,
    #[serde(rename = "sv_text_hash")]
    pub sv_text_hash: String,
}

/// Compute SV line ranges by matching intent names against the emitted SV
/// output.  Uses structural knowledge of `emit_systemverilog` to locate each
/// intent's corresponding SV lines.
pub fn compute_sv_line_ranges(sv: &str, trace_map: &ravel_ir::TraceMap) -> Vec<SvLineRange> {
    let lines: Vec<&str> = sv.lines().collect();
    let mut ranges = Vec::new();

    for entry in trace_map.entries.values() {
        if let Some(range) = locate_intent_in_sv(&lines, entry) {
            ranges.push(range);
        }
    }
    ranges
}

fn locate_intent_in_sv(lines: &[&str], entry: &ravel_ir::TraceEntry) -> Option<SvLineRange> {
    use ravel_ir::IntentKind;
    let id = entry.id.0;
    let name = &entry.name;

    match entry.kind {
        IntentKind::Module => {
            let end = lines.len();
            let hash = hash_lines(lines, 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::Port => find_port_line(lines, name).map(|ln| single_line_range(id, ln, lines)),
        IntentKind::Stream => {
            find_stream_flattened_range(lines, name).map(|(start, end)| SvLineRange {
                intent_id: id,
                sv_line_start: start,
                sv_line_end: end,
                sv_text_hash: hash_lines(lines, start, end),
            })
        }
        IntentKind::Param => {
            find_param_decl_line(lines, name).map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::Enum => {
            let first = lines
                .iter()
                .position(|l| l.contains("localparam") && l.contains(name))?;
            let end = lines[first..]
                .iter()
                .position(|l| !l.contains("localparam") && !l.trim().is_empty())
                .map_or(first + 1, |p| first + p);
            let hash = hash_lines(lines, first + 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: first + 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::Reg | IntentKind::Wire => {
            find_decl_line(lines, name).map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::Memory => lines
            .iter()
            .position(|l| l.contains(name) && l.contains('[') && l.contains("logic"))
            .map(|ln| single_line_range(id, ln + 1, lines)),
        IntentKind::SeqBlock => {
            let start = lines.iter().position(|l| l.contains("always_ff"))?;
            let end = find_block_end(lines, start)?;
            let hash = hash_lines(lines, start + 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: start + 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::CombBlock => {
            let start = lines.iter().position(|l| l.contains("always_comb"))?;
            let end = find_block_end(lines, start)?;
            let hash = hash_lines(lines, start + 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: start + 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::Drive => {
            let target = name.strip_prefix("drive_").unwrap_or(name);
            find_line_by_word(lines, "assign", target).map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::SeqAssign => {
            let reg = name.strip_prefix("seq_assign_").unwrap_or(name);
            // Only search in the else block (after "end else begin"), skip reset block
            find_seq_assign_in_else(lines, reg).map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::CombAssign => {
            let wire = name.strip_prefix("comb_assign_").unwrap_or(name);
            let pattern = format!("{} =", wire);
            find_line_in_block(lines, &pattern, "always_comb")
                .or_else(|| find_line_containing_word(lines, &pattern))
                .map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::MemoryWrite => {
            let rest = name.strip_prefix("write_").unwrap_or(name);
            find_line_containing_word(lines, &format!("{} <=", rest))
                .map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::MemoryRead => {
            if let Some(rest) = name.strip_prefix("read_") {
                if let Some(arrow) = rest.find("->") {
                    let target = &rest[arrow + 2..];
                    find_line_containing_word(lines, &format!("{} <=", target))
                        .map(|ln| single_line_range(id, ln, lines))
                } else {
                    None
                }
            } else {
                None
            }
        }
        IntentKind::MatchArm => {
            let state = name.strip_prefix("arm_").unwrap_or(name);
            let pattern1 = format!("{}:", state);
            let pattern2 = format!("State_{}:", state);
            let start = find_line_containing_word(lines, &pattern1)
                .or_else(|| find_line_containing_word(lines, &pattern2))?;
            let end = find_match_arm_end(lines, start);
            let hash = hash_lines(lines, start, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: start,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::SeqWhen => {
            let cond_label = name.strip_prefix("when_").unwrap_or(name);
            let start = lines
                .iter()
                .position(|l| l.contains("if (") && l.contains(cond_label))?;
            let end = find_block_end(lines, start)?;
            let hash = hash_lines(lines, start + 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: start + 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::SeqMatch => {
            let start = lines.iter().position(|l| l.contains("case ("))?;
            let end = lines[start..]
                .iter()
                .position(|l| l.contains("endcase"))
                .map_or(lines.len(), |p| start + p + 1);
            let hash = hash_lines(lines, start + 1, end);
            Some(SvLineRange {
                intent_id: id,
                sv_line_start: start + 1,
                sv_line_end: end,
                sv_text_hash: hash,
            })
        }
        IntentKind::Assertion => {
            find_line_containing_word(lines, "assert").map(|ln| single_line_range(id, ln, lines))
        }
        IntentKind::Instance => find_instance_range(lines, name).map(|(start, end)| SvLineRange {
            intent_id: id,
            sv_line_start: start,
            sv_line_end: end,
            sv_text_hash: hash_lines(lines, start, end),
        }),
    }
}

/// Match a port declaration like "  input logic clk," or "  output logic [7:0] value"
fn find_port_line(lines: &[&str], name: &str) -> Option<usize> {
    lines
        .iter()
        .position(|l| {
            let t = l.trim();
            (t.starts_with("input") || t.starts_with("output"))
                && t.contains("logic")
                && t.contains(name)
        })
        .map(|i| i + 1)
}

fn find_stream_flattened_range(lines: &[&str], name: &str) -> Option<(usize, usize)> {
    let valid = format!("{name}_valid");
    let ready = format!("{name}_ready");
    let data = format!("{name}_data");
    let mut first: Option<usize> = None;
    let mut last: Option<usize> = None;

    for (index, line) in lines.iter().enumerate() {
        if line.contains(&valid) || line.contains(&ready) || line.contains(&data) {
            let line_no = index + 1;
            first = Some(first.map_or(line_no, |current| current.min(line_no)));
            last = Some(last.map_or(line_no, |current| current.max(line_no)));
        }
    }

    first.zip(last)
}

/// Match a declaration like "  logic [7:0] count;" or "  logic state;"
fn find_decl_line(lines: &[&str], name: &str) -> Option<usize> {
    lines
        .iter()
        .position(|l| {
            let t = l.trim();
            t.starts_with("logic") && l.contains(name) && t.ends_with(';') && !l.contains("[0:")
        })
        .map(|i| i + 1)
}

fn find_param_decl_line(lines: &[&str], name: &str) -> Option<usize> {
    let pattern = format!(" {name} =");
    lines
        .iter()
        .position(|l| {
            let t = l.trim();
            (t.starts_with("localparam") || t.starts_with("parameter"))
                && t.contains(&pattern)
                && t.ends_with(';')
        })
        .map(|i| i + 1)
}

fn find_line_in_block(lines: &[&str], needle: &str, block_marker: &str) -> Option<usize> {
    let block_start = lines.iter().position(|l| l.contains(block_marker))?;
    lines[block_start..]
        .iter()
        .position(|l| l.contains(needle))
        .map(|i| block_start + i + 1)
}

/// Find a seq assign "<reg> <=" only in the else block (after "end else begin")
fn find_seq_assign_in_else(lines: &[&str], reg: &str) -> Option<usize> {
    let needle = format!("{} <=", reg);
    // Skip past the reset block: find "end else begin" and search after it
    if let Some(else_begin) = lines.iter().position(|l| l.trim() == "end else begin") {
        lines[else_begin..]
            .iter()
            .position(|l| l.contains(&needle))
            .map(|i| else_begin + i + 1)
    } else {
        // No explicit else block; search after "if (rst)" block
        let always = lines.iter().position(|l| l.contains("always_ff"))?;
        lines[always..]
            .iter()
            .position(|l| l.contains(&needle))
            .map(|i| always + i + 1)
    }
}

/// Match standalone "end" (not "end else", not "endmodule")
fn find_block_end(lines: &[&str], start: usize) -> Option<usize> {
    let mut depth = 1;
    for (i, line) in lines[start..].iter().enumerate().skip(1) {
        let t = line.trim();
        // "end else begin" closes one block and opens another
        if t.starts_with("end else") {
            depth -= 1;
            if depth == 0 {
                return Some(start + i + 1);
            }
            depth += 1; // the "begin" opens a new block
        } else if t.ends_with(" begin") {
            depth += 1;
        } else if t == "end" {
            depth -= 1;
            if depth == 0 {
                return Some(start + i + 1);
            }
        }
    }
    None
}

fn find_match_arm_end(lines: &[&str], start: usize) -> usize {
    let start_idx = start - 1;
    for (i, line) in lines[start_idx..].iter().enumerate().skip(1) {
        let t = line.trim();
        if t == "end"
            || t == "endcase"
            || (t.starts_with("State_") && t.ends_with(':'))
            || ((t.ends_with(':') || t == "default:") && !t.contains("//") && i > 1)
        {
            return start_idx + i;
        }
    }
    lines.len()
}

fn find_instance_range(lines: &[&str], instance_name: &str) -> Option<(usize, usize)> {
    let start = lines
        .iter()
        .position(|l| l.contains(instance_name) && l.contains('('))?;
    let end = lines[start..]
        .iter()
        .position(|l| l.trim() == ");")
        .map_or(start + 1, |offset| start + offset + 1);
    Some((start + 1, end))
}

fn find_line_by_word(lines: &[&str], prefix: &str, word: &str) -> Option<usize> {
    lines
        .iter()
        .position(|l| {
            let t = l.trim();
            t.starts_with(prefix) && l.contains(word)
        })
        .map(|i| i + 1)
}

fn find_line_containing_word(lines: &[&str], needle: &str) -> Option<usize> {
    lines.iter().position(|l| l.contains(needle)).map(|i| i + 1)
}

fn hash_lines(lines: &[&str], start: usize, end: usize) -> String {
    let slice = &lines[(start - 1).min(lines.len())..end.min(lines.len())];
    let joined = slice.join("\n");
    stable_trace_text_hash(&joined)
}

fn stable_trace_text_hash(text: &str) -> String {
    const FNV_OFFSET_BASIS: u64 = 0xcbf29ce484222325;
    const FNV_PRIME: u64 = 0x00000100000001b3;

    let mut hash = FNV_OFFSET_BASIS;
    for byte in text.as_bytes() {
        hash ^= u64::from(*byte);
        hash = hash.wrapping_mul(FNV_PRIME);
    }
    format!("{hash:016x}")
}

fn single_line_range(id: u64, line: usize, lines: &[&str]) -> SvLineRange {
    let hash = hash_lines(lines, line, line);
    SvLineRange {
        intent_id: id,
        sv_line_start: line,
        sv_line_end: line,
        sv_text_hash: hash,
    }
}
pub fn emit_systemverilog_compile_unit(modules: &[Module]) -> String {
    let module_names = module_name_map(modules);
    let overridden_params = overridden_params_by_module(modules);
    let mut out = String::new();
    for (index, module) in modules.iter().enumerate() {
        if index > 0 {
            out.push('\n');
        }
        out.push_str(&emit_systemverilog_module_in_compile_unit_with_names(
            module,
            modules,
            &module_names,
            &overridden_params,
        ));
    }
    out
}

pub fn emit_systemverilog_module_in_compile_unit(module: &Module, modules: &[Module]) -> String {
    let module_names = module_name_map(modules);
    let overridden_params = overridden_params_by_module(modules);
    emit_systemverilog_module_in_compile_unit_with_names(
        module,
        modules,
        &module_names,
        &overridden_params,
    )
}

fn emit_systemverilog_module_in_compile_unit_with_names(
    module: &Module,
    modules: &[Module],
    module_names: &HashMap<String, String>,
    overridden_params: &HashMap<String, HashSet<String>>,
) -> String {
    let modules_by_name = modules
        .iter()
        .map(|module| (module.name.as_str(), module))
        .collect::<HashMap<_, _>>();
    let override_names = overridden_params
        .get(&module.name)
        .cloned()
        .unwrap_or_default();
    emit_systemverilog_with_modules(module, &modules_by_name, module_names, &override_names)
}

pub fn emit_systemverilog(module: &Module) -> String {
    let module_names = module_name_map(std::slice::from_ref(module));
    emit_systemverilog_with_modules(module, &HashMap::new(), &module_names, &HashSet::new())
}

fn emit_systemverilog_with_modules(
    module: &Module,
    modules_by_name: &HashMap<&str, &Module>,
    module_names: &HashMap<String, String>,
    parameterized_params: &HashSet<String>,
) -> String {
    let ctx = EmitContext::with_module_names(module, module_names);
    let mut out = String::new();
    out.push_str(&format!("module {} (\n", ctx.sv_module_name(&module.name)));
    let port_lines = emit_port_lines(module, &ctx);
    for (i, port) in port_lines.iter().enumerate() {
        let comma = if i + 1 == port_lines.len() { "" } else { "," };
        out.push_str(&format!("    {port}{comma}\n"));
    }
    out.push_str(");\n\n");

    for param in &module.params {
        emit_param_decl(
            &mut out,
            param,
            &ctx,
            parameterized_params.contains(&param.name),
        );
    }
    for enum_decl in &module.enums {
        emit_enum_localparams(&mut out, enum_decl, &ctx);
    }
    if !module.params.is_empty() || !module.enums.is_empty() {
        out.push('\n');
    }

    for wire in &module.wires {
        out.push_str(&format!(
            "  {} {};\n",
            ctx.sv_logic_decl(&wire.ty),
            ctx.sv_signal_label(&wire.name)
        ));
    }
    for reg in &module.regs {
        out.push_str(&format!(
            "  {} {};\n",
            ctx.sv_logic_decl(&reg.ty),
            ctx.sv_signal_label(&reg.name)
        ));
    }
    for memory in &module.memories {
        out.push_str(&format!(
            "  {} {} [0:{}];\n",
            ctx.sv_logic_decl(&memory.elem_ty),
            ctx.sv_signal_label(&memory.name),
            memory.depth.saturating_sub(1)
        ));
    }
    if !module.wires.is_empty() || !module.regs.is_empty() || !module.memories.is_empty() {
        out.push('\n');
    }

    for instance in &module.instances {
        emit_instance(
            &mut out,
            instance,
            modules_by_name.get(instance.module.as_str()).copied(),
            &ctx,
        );
    }
    if !module.instances.is_empty() {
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
        out.push_str(&format!(
            "  always_ff @(posedge {}) begin\n",
            ctx.sv_signal_label(&seq.clock)
        ));
        out.push_str(&format!(
            "    if ({}) begin\n",
            ctx.sv_signal_label(&seq.reset)
        ));
        for reg in &module.regs {
            out.push_str(&format!(
                "      {} <= {};\n",
                ctx.sv_signal_label(&reg.name),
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
        .map(|p| ctx.sv_signal_label(&p.name))
        .unwrap_or_else(|| "clk".to_string());
    let reset_name = module
        .ports
        .iter()
        .find(|p| p.ty == Type::Reset)
        .map(|p| ctx.sv_signal_label(&p.name))
        .unwrap_or_else(|| "rst".to_string());

    if module
        .assertions
        .iter()
        .any(|assertion| assertion.property_expr.is_some())
    {
        out.push('\n');
        for assertion in &module.assertions {
            let Some(property_expr) = assertion.property_expr.as_ref() else {
                continue;
            };
            let property_sv = lower_assignment_expr(Some(property_expr), &assertion.property, &ctx);
            if has_clock_reset {
                out.push_str(&format!(
                    "  assert property (@(posedge {clock_name}) disable iff ({reset_name}) ({property_sv}));\n"
                ));
            } else {
                out.push_str(&format!("  assert ({property_sv});\n"));
            }
        }
    }

    out.push_str("endmodule\n");
    out
}

fn emit_instance(
    out: &mut String,
    instance: &ravel_ast::ModuleInstance,
    child_module: Option<&Module>,
    ctx: &EmitContext,
) {
    let child_ctx =
        child_module.map(|module| EmitContext::with_module_names(module, &ctx.module_names));
    let module_name = ctx.sv_module_name(&instance.module);
    let instance_name = ctx.sv_instance_name(&instance.name);
    if instance.param_overrides.is_empty() {
        out.push_str(&format!("  {module_name} {instance_name} (\n"));
    } else {
        out.push_str(&format!("  {module_name} #(\n"));
        for (index, param) in instance.param_overrides.iter().enumerate() {
            let comma = if index + 1 == instance.param_overrides.len() {
                ""
            } else {
                ","
            };
            out.push_str(&format!(
                "    .{}({}){}\n",
                sanitize_sv_flat_label(&param.name),
                lower_assignment_expr(param.value_expr.as_ref(), &param.value, ctx),
                comma
            ));
        }
        out.push_str(&format!("  ) {instance_name} (\n"));
    }

    let connections = emit_instance_connections(instance, child_module, child_ctx.as_ref(), ctx);
    for (index, (child, parent)) in connections.iter().enumerate() {
        let comma = if index + 1 == connections.len() {
            ""
        } else {
            ","
        };
        out.push_str(&format!("    .{}({}){}\n", child, parent, comma));
    }
    out.push_str("  );\n");
}

fn emit_instance_connections(
    instance: &ravel_ast::ModuleInstance,
    child_module: Option<&Module>,
    child_ctx: Option<&EmitContext>,
    ctx: &EmitContext,
) -> Vec<(String, String)> {
    let mut connections = Vec::new();
    for connection in &instance.connections {
        if let Some(child_stream) = child_module.and_then(|module| {
            module
                .streams
                .iter()
                .find(|stream| stream.name == connection.port)
        }) {
            for (field, _, _) in
                ready_valid_fields(child_stream.direction, &child_stream.payload_ty)
            {
                connections.push((
                    child_ctx
                        .map(|ctx| ctx.sv_signal_label(&format!("{}.{}", connection.port, field)))
                        .unwrap_or_else(|| {
                            sanitize_sv_flat_label(&format!("{}.{}", connection.port, field))
                        }),
                    ctx.sv_signal_label(&format!("{}.{}", connection.signal, field)),
                ));
            }
        } else {
            connections.push((
                child_ctx
                    .map(|ctx| ctx.sv_signal_label(&connection.port))
                    .unwrap_or_else(|| sanitize_sv_flat_label(&connection.port)),
                lower_assignment_target(connection.signal_target.as_ref(), &connection.signal, ctx),
            ));
        }
    }
    connections
}

fn emit_param_decl(
    out: &mut String,
    param: &ravel_ast::ParamDecl,
    ctx: &EmitContext,
    is_parameter: bool,
) {
    let keyword = if is_parameter {
        "parameter"
    } else {
        "localparam"
    };
    out.push_str(&format!(
        "  {keyword} {} {} = {};\n",
        ctx.sv_logic_decl(&param.ty),
        ctx.sv_param_label(&param.name),
        lower_param_const_expr(param.value_expr.as_ref(), &param.value, ctx)
    ));
}

fn lower_param_const_expr(expr: Option<&Expr>, raw: &str, ctx: &EmitContext) -> String {
    expr.and_then(|expr| lower_parsed_param_const_expr(expr, ctx))
        .unwrap_or_else(|| lower_expr(raw))
}

fn overridden_params_by_module(modules: &[Module]) -> HashMap<String, HashSet<String>> {
    let module_names = modules
        .iter()
        .map(|module| module.name.as_str())
        .collect::<HashSet<_>>();
    let mut overridden: HashMap<String, HashSet<String>> = HashMap::new();
    for module in modules {
        for instance in &module.instances {
            if !module_names.contains(instance.module.as_str()) {
                continue;
            }
            let names = overridden.entry(instance.module.clone()).or_default();
            for param in &instance.param_overrides {
                names.insert(param.name.clone());
            }
        }
    }
    overridden
}

fn lower_parsed_param_const_expr(expr: &Expr, ctx: &EmitContext) -> Option<String> {
    match expr {
        Expr::Ident(name) if ctx.params.contains_key(name) => Some(ctx.sv_param_label(name)),
        Expr::IntLiteral(value) => Some(value.clone()),
        Expr::Binary { op, lhs, rhs } if matches!(op, BinaryOp::Add | BinaryOp::Sub) => {
            let lhs = lower_parsed_param_const_expr(lhs, ctx)?;
            let rhs = lower_parsed_param_const_expr(rhs, ctx)?;
            Some(format!("({lhs} {} {rhs})", binary_op_label(*op)))
        }
        Expr::Call { callee, args } if matches!(callee.as_str(), "log2ceil" | "clog2") => {
            let [arg] = args.as_slice() else {
                return None;
            };
            let arg = lower_parsed_param_const_expr(arg, ctx)?;
            Some(format!("$clog2({arg})"))
        }
        _ => None,
    }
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
    out.push_str(&format!(
        "{indent}case ({})\n",
        ctx.sv_signal_label(&seq_match.subject)
    ));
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
    if !seq_match.arms.iter().any(|arm| arm.is_default) {
        if let Some(enum_name) = ctx.enum_name_for_label(&seq_match.subject) {
            if ctx.enum_has_unused_encodings(enum_name) {
                out.push_str(&format!("{indent}  default: begin\n"));
                out.push_str(&format!("{indent}  end\n"));
            }
        }
    }
    out.push_str(&format!("{indent}endcase\n"));
}

fn emit_port_lines(module: &Module, ctx: &EmitContext) -> Vec<String> {
    let mut lines = Vec::new();
    for port in &module.ports {
        lines.push(emit_port(port, ctx));
    }
    for stream in &module.streams {
        for (field, direction, ty) in ready_valid_fields(stream.direction, &stream.payload_ty) {
            lines.push(emit_stream_port(&stream.name, field, direction, &ty, ctx));
        }
    }
    lines
}

fn emit_port(port: &ravel_ast::Port, ctx: &EmitContext) -> String {
    let dir = match port.direction {
        Direction::Input => "input",
        Direction::Output => "output",
    };
    format!(
        "{} {} {}",
        dir,
        sv_logic_decl(&port.ty),
        ctx.sv_signal_label(&port.name)
    )
}

fn emit_stream_port(
    name: &str,
    field: &str,
    direction: Direction,
    ty: &Type,
    ctx: &EmitContext,
) -> String {
    let dir = match direction {
        Direction::Input => "input",
        Direction::Output => "output",
    };
    format!(
        "{} {} {}",
        dir,
        sv_logic_decl(ty),
        ctx.sv_signal_label(&format!("{name}.{field}"))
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
            ctx.sv_signal_label(&write.memory),
            addr,
            data
        ));
        out.push_str(&format!("{indent}end\n"));
    } else {
        out.push_str(&format!(
            "{indent}{}[{}] <= {};\n",
            ctx.sv_signal_label(&write.memory),
            addr,
            data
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
        ctx.sv_signal_label(&read.target_reg),
        ctx.sv_signal_label(&read.memory),
        addr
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
        .map(|param| {
            (
                param.name.clone(),
                param
                    .const_value
                    .map(|value| value.to_string())
                    .unwrap_or_else(|| param.value.clone()),
            )
        })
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
            return ctx.sv_signal_label(&label);
        }
    }
    ctx.sv_signal_label(raw_lhs.trim())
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
        Expr::Ident(name) => Some(if ctx.params.contains_key(name) {
            ctx.sv_param_label(name)
        } else {
            ctx.sv_signal_label(name)
        }),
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
        UnaryOp::BitNot => {
            let expr = lower_parsed_expr(expr, ctx)?;
            Some(format!("(~{expr})"))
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

    let lhs_sv = lower_parsed_expr(lhs, ctx)?;
    let rhs_sv = lower_parsed_expr(rhs, ctx)?;
    if is_comparison_op(op) {
        let lhs_ty = ctx.infer_expr_type(lhs);
        let rhs_ty = ctx.infer_expr_type(rhs);
        let (lhs_sv, rhs_sv) =
            cast_comparison_operands(lhs_sv, rhs_sv, lhs_ty.as_ref(), rhs_ty.as_ref());
        return Some(format!("({lhs_sv} {} {rhs_sv})", binary_op_label(op)));
    }
    let lhs = lhs_sv;
    let rhs = rhs_sv;
    Some(format!("({lhs} {} {rhs})", binary_op_label(op)))
}

fn cast_comparison_operands(
    lhs: String,
    rhs: String,
    lhs_ty: Option<&Type>,
    rhs_ty: Option<&Type>,
) -> (String, String) {
    let (Some(lhs_ty), Some(rhs_ty)) = (lhs_ty, rhs_ty) else {
        return (lhs, rhs);
    };
    if !is_integer_type(lhs_ty) || !is_integer_type(rhs_ty) {
        return (lhs, rhs);
    }
    let (Some(lhs_width), Some(rhs_width)) = (integer_width(lhs_ty), integer_width(rhs_ty)) else {
        return (lhs, rhs);
    };
    if lhs_width == rhs_width {
        return (lhs, rhs);
    }
    let target_width = lhs_width.max(rhs_width);
    (
        maybe_size_cast(lhs, lhs_width, target_width),
        maybe_size_cast(rhs, rhs_width, target_width),
    )
}

fn maybe_size_cast(expr: String, source_width: u32, target_width: u32) -> String {
    if source_width == target_width {
        expr
    } else {
        format!("{target_width}'({expr})")
    }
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
    if let Some(lowered) = lower_ready_valid_fire(&label, ctx) {
        return Some(lowered);
    }
    ctx.symbols
        .contains_key(&label)
        .then(|| ctx.sv_signal_label(&label))
}

fn lower_ready_valid_fire(label: &str, ctx: &EmitContext) -> Option<String> {
    let stream = label.strip_suffix(".fire")?;
    let valid = format!("{stream}.valid");
    let ready = format!("{stream}.ready");
    (ctx.symbols.contains_key(&valid) && ctx.symbols.contains_key(&ready)).then(|| {
        format!(
            "({} && {})",
            ctx.sv_signal_label(&valid),
            ctx.sv_signal_label(&ready)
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

fn is_supported_binary_op(op: BinaryOp) -> bool {
    matches!(
        op,
        BinaryOp::Add
            | BinaryOp::Sub
            | BinaryOp::Mul
            | BinaryOp::Div
            | BinaryOp::Mod
            | BinaryOp::Shl
            | BinaryOp::Shr
            | BinaryOp::BitAnd
            | BinaryOp::BitOr
            | BinaryOp::BitXor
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

fn is_comparison_op(op: BinaryOp) -> bool {
    matches!(
        op,
        BinaryOp::Eq | BinaryOp::NotEq | BinaryOp::Lt | BinaryOp::Le | BinaryOp::Gt | BinaryOp::Ge
    )
}

fn infer_width_helper_type(args: &[Expr]) -> Option<Type> {
    let [source, Expr::IntLiteral(width)] = args else {
        return None;
    };
    let width = positive_width_literal(width)?;
    match source {
        Expr::IntLiteral(value) => parse_int_literal(value).map(|literal| {
            if literal.signed || literal.is_negative {
                Type::Int(width)
            } else {
                Type::UInt(width)
            }
        }),
        _ => Some(Type::UInt(width)),
    }
}

fn lower_width_helper(callee: &str, args: &[Expr], ctx: &EmitContext) -> Option<String> {
    let [Expr::Ident(name), Expr::IntLiteral(width)] = args else {
        return None;
    };
    let target_width = positive_width_literal(width)?;
    let source_ty = ctx.symbols.get(name)?;
    let source_width = sv_type_width(source_ty)?;
    let name = if ctx.params.contains_key(name) {
        ctx.sv_param_label(name)
    } else {
        ctx.sv_signal_label(name)
    };

    match callee {
        "zext" => lower_zero_extend(&name, source_width, target_width),
        "sext" => lower_sign_extend(&name, source_width, target_width),
        "trunc" => lower_truncate(&name, source_width, target_width),
        _ => None,
    }
}

fn positive_width_literal(value: &str) -> Option<u32> {
    let value = parse_int_literal(value)?.unsigned_value()?;
    u32::try_from(value).ok().filter(|width| *width > 0)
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
        BinaryOp::Mul => "*",
        BinaryOp::Div => "/",
        BinaryOp::Mod => "%",
        BinaryOp::Shl => "<<",
        BinaryOp::Shr => ">>",
        BinaryOp::BitAnd => "&",
        BinaryOp::BitOr => "|",
        BinaryOp::BitXor => "^",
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
                payload_type_param_refs: Vec::new(),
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

    #[test]
    fn emits_compile_unit_with_module_instance() {
        let modules = ravel_parser::parse_modules(
            r#"module Stage {
  input clk: clock;
  input rst: reset;
  input x: u8;
  output y: u8;

  drive y = x;
}

module Top {
  input clk: clock;
  input rst: reset;
  input in_data: u8;
  output out_data: u8;

  instance stage0: Stage {
    connect clk = clk;
    connect rst = rst;
    connect x = in_data;
    connect y = out_data;
  }
}
"#,
            "instance_emit.rvl",
        )
        .expect("compile unit should parse");

        assert_eq!(
            emit_systemverilog_compile_unit(&modules),
            r#"module Stage (
    input logic clk,
    input logic rst,
    input logic [7:0] x,
    output logic [7:0] y
);

  assign y = x;
endmodule

module Top (
    input logic clk,
    input logic rst,
    input logic [7:0] in_data,
    output logic [7:0] out_data
);

  Stage stage0 (
    .clk(clk),
    .rst(rst),
    .x(in_data),
    .y(out_data)
  );

endmodule
"#
        );
    }

    #[test]
    fn emits_stream_instance_connections_as_flat_fields() {
        let modules = ravel_parser::parse_modules(
            r#"module Pass {
  stream in: input ready_valid<u8>;
  stream out: output ready_valid<u8>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.data;
}

module Top {
  stream in: input ready_valid<u8>;
  stream out: output ready_valid<u8>;

  instance pass0: Pass {
    connect in = in;
    connect out = out;
  }
}
"#,
            "stream_instance_emit.rvl",
        )
        .expect("stream compile unit should parse");

        let sv = emit_systemverilog_compile_unit(&modules);
        assert!(sv.contains(".in_valid(in_valid)"), "sv:\n{sv}");
        assert!(sv.contains(".in_ready(in_ready)"), "sv:\n{sv}");
        assert!(sv.contains(".in_data(in_data)"), "sv:\n{sv}");
        assert!(sv.contains(".out_valid(out_valid)"), "sv:\n{sv}");
        assert!(sv.contains(".out_ready(out_ready)"), "sv:\n{sv}");
        assert!(sv.contains(".out_data(out_data)"), "sv:\n{sv}");
    }

    #[test]
    fn sanitizes_systemverilog_keywords_and_flattened_name_collisions() {
        let modules = ravel_parser::parse_modules(
            r#"module logic {
  input logic: bit;
  output logic_rvl: bit;

  drive logic_rvl = logic;
}

module always_ff {
  input logic: bit;
  output out: bit;

  instance assign: logic {
    connect logic = logic;
    connect logic_rvl = out;
  }
}

module StreamNames {
  stream wire: input ready_valid<bit>;
  output wire_rvl_valid: bit;

  drive wire.ready = wire_rvl_valid;
  drive wire_rvl_valid = wire.valid;
}

module ParamNames {
  param logic: u8 = 1;
  output logic_rvl: u8;

  drive logic_rvl = logic;
}
"#,
            "sv_keyword_names.rvl",
        )
        .expect("SV keyword name source should parse");
        let diagnostics = ravel_check::check_compile_unit(&modules);
        assert!(
            diagnostics.is_empty(),
            "expected checked keyword-name compile unit before emission, got {diagnostics:#?}"
        );

        assert_eq!(
            emit_systemverilog_compile_unit(&modules),
            r#"module logic_rvl (
    input logic logic_rvl,
    output logic logic_rvl_rvl2
);

  assign logic_rvl_rvl2 = logic_rvl;
endmodule

module always_ff_rvl (
    input logic logic_rvl,
    output logic out
);

  logic_rvl assign_rvl (
    .logic_rvl(logic_rvl),
    .logic_rvl_rvl2(out)
  );

endmodule

module StreamNames (
    output logic wire_rvl_valid,
    input logic wire_rvl_valid_rvl2,
    output logic wire_rvl_ready,
    input logic wire_rvl_data
);

  assign wire_rvl_ready = wire_rvl_valid;
  assign wire_rvl_valid = wire_rvl_valid_rvl2;
endmodule

module ParamNames (
    output logic [7:0] logic_rvl_rvl2
);

  localparam logic [7:0] logic_rvl = 1;

  assign logic_rvl_rvl2 = logic_rvl;
endmodule
"#
        );
    }

    #[test]
    fn emits_instance_param_override_as_sv_parameter_override() {
        let modules = ravel_parser::parse_modules(
            r#"module Child {
  param WIDTH: u8 = 8;
  input x: u8;
  output y: u8;

  drive y = x;
}

module Top {
  input x: u8;
  output y: u8;

  instance child0: Child {
    param WIDTH = 8;
    connect x = x;
    connect y = y;
  }
}
"#,
            "instance_param_override.rvl",
        )
        .expect("param override compile unit should parse");

        let diagnostics = check_emit_supported_compile_unit(&modules);
        assert!(
            diagnostics.is_empty(),
            "parameter override should be emit-supported: {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog_compile_unit(&modules),
            r#"module Child (
    input logic [7:0] x,
    output logic [7:0] y
);

  parameter logic [7:0] WIDTH = 8;

  assign y = x;
endmodule

module Top (
    input logic [7:0] x,
    output logic [7:0] y
);

  Child #(
    .WIDTH(8)
  ) child0 (
    .x(x),
    .y(y)
  );

endmodule
"#
        );
    }

    #[test]
    fn backend_check_rejects_structural_param_override() {
        let modules = ravel_parser::parse_modules(
            r#"module Child {
  param WIDTH: u32 = 8;

  input x: uWIDTH;
  output y: uWIDTH;

  drive y = x;
}

module Top {
  input x: u8;
  output y: u8;

  instance child0: Child {
    param WIDTH = 4;
    connect x = x;
    connect y = y;
  }
}"#,
            "param-width-override.rvl",
        )
        .expect("structural param override compile unit should parse");

        let diagnostics = check_emit_supported_compile_unit(&modules);
        assert_eq!(diagnostics.len(), 1);
        assert_eq!(diagnostics[0].code, "RVL0913");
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
            let modules = ravel_parser::parse_modules(&source, &path)
                .unwrap_or_else(|err| panic!("{path} should parse: {err:?}"));
            let diagnostics = ravel_check::check_compile_unit(&modules);

            assert!(
                diagnostics.is_empty(),
                "expected checked {path} before emission, got {diagnostics:#?}"
            );
            let emit_diagnostics = check_emit_supported_compile_unit(&modules);
            assert!(emit_diagnostics.is_empty(), "expected {path} emit support");
            assert_eq!(
                emit_systemverilog_compile_unit(&modules),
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
        assert!(!sv.contains("// assert"));
    }

    #[test]
    fn omits_unparsed_assertion_property_fallback() {
        let module = ravel_parser::parse_module(
            r#"module UnsupportedAssertProperty {
  output flag: bit;

  drive flag = 0;
  assert eventually flag == 1;
}
"#,
            "unsupported_assert_property.rvl",
        )
        .expect("unsupported assertion source should still parse");

        let sv = emit_systemverilog(&module);
        assert!(!sv.contains("// assert"));
        assert!(!sv.contains("assert property"));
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
    fn emits_width_helpers_with_based_width_literals() {
        let module = ravel_parser::parse_module(
            r#"module BasedHelperLowering {
  input a: u8;
  input b: i8;
  output y: u9;
  output z: i9;
  output w: u4;

  drive y = zext(a, 4'h9);
  drive z = sext(b, 0x9);
  drive w = trunc(a, 3'b100);
}
"#,
            "based_helper_lowering.rvl",
        )
        .expect("based helper lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked based helper lowering before emission, got {diagnostics:#?}"
        );
        let sv = emit_systemverilog(&module);
        assert!(sv.contains("assign y = {{1{1'b0}}, a};"));
        assert!(sv.contains("assign z = {{1{b[7]}}, b};"));
        assert!(sv.contains("assign w = a[3:0];"));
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

  param BASE: u32 = 15;
  param DEPTH: u32 = BASE + 1;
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

  localparam logic [31:0] BASE = 15;
  localparam logic [31:0] DEPTH = (BASE + 1);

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
    fn emits_param_rhs_as_localparam_contract() {
        let module = ravel_parser::parse_module(
            r#"module ParamRhsComparison {
  input count: u5;
  output ready: bit;

  param BASE: u32 = 15;
  param DEPTH: u32 = BASE + 1;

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

  localparam logic [31:0] BASE = 15;
  localparam logic [31:0] DEPTH = (BASE + 1);

  assign ready = (32'(count) != DEPTH);
endmodule
"#
        );
    }

    #[test]
    fn emits_log2ceil_param_rhs_as_localparam_contract() {
        let module = ravel_parser::parse_module(
            r#"module Log2CeilParamRhs {
  input count: u4;
  output ready: bit;

  param DEPTH: u32 = 16;
  param ADDR_W: u32 = log2ceil(DEPTH);

  drive ready = count == ADDR_W;
}
"#,
            "log2ceil_param_rhs.rvl",
        )
        .expect("log2ceil param RHS source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked log2ceil param RHS before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            r#"module Log2CeilParamRhs (
    input logic [3:0] count,
    output logic ready
);

  localparam logic [31:0] DEPTH = 16;
  localparam logic [31:0] ADDR_W = $clog2(DEPTH);

  assign ready = (32'(count) == ADDR_W);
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

    #[test]
    fn emits_extended_operator_lowering_contract() {
        let module = ravel_parser::parse_module(
            r#"module ExtendedOperatorLowering {
  input a: u8;
  input b: u8;
  input c: u8;
  input sh: u3;
  output y: u8;
  output z: u8;

  drive y = (a * b) / c % b;
  drive z = (~(a & b) | c) << sh;
}
"#,
            "extended_operator_lowering.rvl",
        )
        .expect("extended operator lowering source should parse");
        let diagnostics = ravel_check::check_module(&module);

        assert!(
            diagnostics.is_empty(),
            "expected checked extended operator lowering before emission, got {diagnostics:#?}"
        );
        assert_eq!(
            emit_systemverilog(&module),
            include_str!("../../../tests/golden/extended_operator_lowering.sv")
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
    fn backend_check_flags_unparsed_raw_rhs() {
        use ravel_ast::Drive;
        use ravel_span::Span;

        let mut module = ravel_ast::Module::new("Test", Span::line("test.rvl", 1));
        module.drives.push(Drive {
            lhs: "x".into(),
            lhs_target: Some(ravel_ast::TargetRef::Ident("x".into())),
            rhs: "a * b".into(),
            rhs_expr: None,
            span: Span::line("test.rvl", 2),
        });

        let diags = check_emit_supported(&module);
        assert_eq!(diags.len(), 1, "should flag raw RHS");
        assert_eq!(diags[0].code, "RVL0905");
        assert!(diags[0].message.contains("a * b"));
    }

    #[test]
    fn backend_check_flags_simple_raw_rhs_fallback() {
        use ravel_ast::Drive;
        use ravel_span::Span;

        let mut module = ravel_ast::Module::new("Test", Span::line("test.rvl", 1));
        module.drives.push(Drive {
            lhs: "x".into(),
            lhs_target: Some(ravel_ast::TargetRef::Ident("x".into())),
            rhs: "a".into(),
            rhs_expr: None,
            span: Span::line("test.rvl", 2),
        });

        let diags = check_emit_supported(&module);
        assert_eq!(diags.len(), 1, "should flag simple raw RHS");
        assert_eq!(diags[0].code, "RVL0905");
        assert!(diags[0].message.contains("drive RHS"));
        assert!(diags[0].message.contains("a"));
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
            let modules = ravel_parser::parse_modules(
                &std::fs::read_to_string(&full_path)
                    .unwrap_or_else(|e| panic!("{path} should be readable: {e}")),
                &path,
            )
            .unwrap_or_else(|e| panic!("{path} should parse: {e:?}"));
            let diags = check_emit_supported_compile_unit(&modules);
            assert!(
                diags.is_empty(),
                "check_emit_supported_compile_unit should return empty for current gate {path}, got {diags:#?}"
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

    #[test]
    fn trace_sidecar_records_line_ranges() {
        let module = ravel_parser::parse_module(
            &std::fs::read_to_string(workspace_path("examples/counter.rvl")).unwrap(),
            "examples/counter.rvl",
        )
        .unwrap();
        let canonical = ravel_ir::canonicalize(module);
        let sv = emit_systemverilog(&canonical.module);
        let ranges = compute_sv_line_ranges(&sv, &canonical.trace_map);

        assert!(!ranges.is_empty(), "should produce line ranges");

        // Verify required intent kinds are covered
        let kinds: std::collections::HashSet<String> = canonical
            .trace_map
            .entries
            .values()
            .map(|e| format!("{:?}", e.kind))
            .collect();
        for required in &["Module", "Port", "Reg", "Drive", "SeqBlock", "SeqAssign"] {
            assert!(
                kinds.contains(*required),
                "counter should have {required} entry"
            );
        }

        // Verify sv_line_start <= sv_line_end for all entries
        for r in &ranges {
            assert!(
                r.sv_line_start <= r.sv_line_end,
                "sv_line_start ({}) <= sv_line_end ({}) for intent_id={}",
                r.sv_line_start,
                r.sv_line_end,
                r.intent_id
            );
            assert!(r.sv_line_start >= 1, "sv_line_start should be >= 1");
            assert!(
                !r.sv_text_hash.is_empty(),
                "sv_text_hash should not be empty"
            );

            // Verify line range is locatable in SV
            let sv_lines: Vec<&str> = sv.lines().collect();
            let start = r.sv_line_start - 1;
            let end = (r.sv_line_end - 1).min(sv_lines.len().saturating_sub(1));
            assert!(
                start < sv_lines.len(),
                "line {} should be within SV ({} lines total)",
                r.sv_line_start,
                sv_lines.len()
            );
            // Verify the text at that line is non-empty
            assert!(
                !sv_lines[start].trim().is_empty() || r.sv_line_start == r.sv_line_end,
                "line {} should be non-empty in SV output",
                r.sv_line_start
            );
            let _ = end; // end might be beyond sv end for Module entry
        }

        // Verify module entry covers the full output
        let module_range = ranges
            .iter()
            .find(|r| {
                canonical
                    .trace_map
                    .entries
                    .get(&ravel_ir::IntentId(r.intent_id))
                    .map(|e| matches!(e.kind, ravel_ir::IntentKind::Module))
                    .unwrap_or(false)
            })
            .expect("should have Module entry");
        assert_eq!(
            module_range.sv_line_start, 1,
            "Module should start at line 1"
        );
    }

    #[test]
    fn trace_text_hash_uses_stable_fnv1a_vector() {
        assert_eq!(stable_trace_text_hash("hello"), "a430d84680aabd0b");
    }
}
