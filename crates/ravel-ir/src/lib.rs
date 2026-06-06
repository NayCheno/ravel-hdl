use ravel_ast::{BinaryOp, Direction, Expr, Module, Port, StreamPort, TargetRef, Type, UnaryOp};
use ravel_span::Span;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

// ── IntentId ──────────────────────────────────────────────────────────────

/// A unique identifier assigned to each intent-bearing AST node during
/// canonicalization.  Stable IDs make it possible to trace from generated
/// RTL back to the RavelHDL source that produced it.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(transparent)]
pub struct IntentId(pub u64);

/// Discriminant for the kind of intent-bearing node.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum IntentKind {
    Module,
    Port,
    Stream,
    Enum,
    Param,
    Reg,
    Wire,
    Memory,
    CombBlock,
    SeqBlock,
    Drive,
    Assertion,
    SeqWhen,
    SeqMatch,
    CombAssign,
    SeqAssign,
    MemoryWrite,
    MemoryRead,
    MatchArm,
    Instance,
}

/// One entry in the source-to-RTL trace map.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct TraceEntry {
    pub id: IntentId,
    pub kind: IntentKind,
    pub name: String,
    pub span: Span,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub description: Option<String>,
}

// ── TraceMap ───────────────────────────────────────────────────────────────

/// Maps every `IntentId` to its source-location metadata.
///
/// Populated by `canonicalize()` during the `assign_intent_ids` pass and
/// intended to survive through lowering so that simulation/synthesis reports
/// can point back to `.rvl` source lines.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct TraceMap {
    pub entries: BTreeMap<IntentId, TraceEntry>,
}

impl TraceMap {
    pub fn new() -> Self {
        Self {
            entries: BTreeMap::new(),
        }
    }

    pub fn get(&self, id: IntentId) -> Option<&TraceEntry> {
        self.entries.get(&id)
    }

    pub fn lookup_by_span(&self, file: &str, line: usize) -> Vec<&TraceEntry> {
        self.entries
            .values()
            .filter(|e| e.span.file == file && e.span.line == line)
            .collect()
    }
}

impl Default for TraceMap {
    fn default() -> Self {
        Self::new()
    }
}

// ── CanonicalModule ────────────────────────────────────────────────────────

/// The canonicalized module together with traceability metadata.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalModule {
    /// The module after all canonicalization passes.
    pub module: Module,
    /// Source-to-RTL trace map produced during canonicalization.
    pub trace_map: TraceMap,
    /// The next available `IntentId` counter (helpful for downstream passes).
    pub next_id: u64,
}

/// Canonicalized compile unit with globally unique intent IDs across modules.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalCompileUnit {
    pub modules: Vec<CanonicalModule>,
    pub trace_map: TraceMap,
    pub next_id: u64,
}

// ── IdAllocator ────────────────────────────────────────────────────────────

struct IdAllocator {
    next: u64,
    trace_map: TraceMap,
}

impl IdAllocator {
    fn new_at(next: u64) -> Self {
        Self {
            next,
            trace_map: TraceMap::new(),
        }
    }

    fn allocate(&mut self, kind: IntentKind, name: impl Into<String>, span: Span) -> IntentId {
        let id = IntentId(self.next);
        self.next += 1;
        self.trace_map.entries.insert(
            id,
            TraceEntry {
                id,
                kind,
                name: name.into(),
                span,
                description: None,
            },
        );
        id
    }

    fn allocate_with_desc(
        &mut self,
        kind: IntentKind,
        name: impl Into<String>,
        span: Span,
        description: impl Into<String>,
    ) -> IntentId {
        let id = IntentId(self.next);
        self.next += 1;
        self.trace_map.entries.insert(
            id,
            TraceEntry {
                id,
                kind,
                name: name.into(),
                span,
                description: Some(description.into()),
            },
        );
        id
    }
}

// ── Canonicalization ───────────────────────────────────────────────────────

/// Canonicalize a parsed module: assign intent IDs, build the trace map,
/// and run desugaring passes.
pub fn canonicalize(module: Module) -> CanonicalModule {
    canonicalize_with_start(module, 0)
}

/// Canonicalize all modules in a compile unit with one monotonic ID space.
pub fn canonicalize_compile_unit(modules: Vec<Module>) -> CanonicalCompileUnit {
    let mut next_id = 0;
    let mut trace_map = TraceMap::new();
    let mut canonical_modules = Vec::new();

    for module in modules {
        let canonical = canonicalize_with_start(module, next_id);
        next_id = canonical.next_id;
        trace_map
            .entries
            .extend(canonical.trace_map.entries.clone());
        canonical_modules.push(canonical);
    }

    CanonicalCompileUnit {
        modules: canonical_modules,
        trace_map,
        next_id,
    }
}

fn canonicalize_with_start(module: Module, start_id: u64) -> CanonicalModule {
    let mut alloc = IdAllocator::new_at(start_id);

    // Assign IntentIds to every intent-bearing node.
    let _module_id = alloc.allocate(IntentKind::Module, module.name.clone(), module.span.clone());

    for port in &module.ports {
        alloc.allocate(IntentKind::Port, port.name.clone(), port.span.clone());
    }

    for stream in &module.streams {
        alloc.allocate(IntentKind::Stream, stream.name.clone(), stream.span.clone());
    }

    for enum_decl in &module.enums {
        alloc.allocate(
            IntentKind::Enum,
            enum_decl.name.clone(),
            enum_decl.span.clone(),
        );
    }

    for param in &module.params {
        alloc.allocate(IntentKind::Param, param.name.clone(), param.span.clone());
    }

    for reg in &module.regs {
        alloc.allocate(IntentKind::Reg, reg.name.clone(), reg.span.clone());
    }

    for wire in &module.wires {
        alloc.allocate(IntentKind::Wire, wire.name.clone(), wire.span.clone());
    }

    for memory in &module.memories {
        alloc.allocate_with_desc(
            IntentKind::Memory,
            memory.name.clone(),
            memory.span.clone(),
            format!(
                "sync_mem depth={} read_latency={} ports={}",
                memory.depth, memory.read_latency, memory.ports
            ),
        );
    }

    for instance in &module.instances {
        alloc.allocate_with_desc(
            IntentKind::Instance,
            instance.name.clone(),
            instance.span.clone(),
            format!("instance {}: {}", instance.name, instance.module),
        );
    }

    for comb in &module.combs {
        alloc.allocate(
            IntentKind::CombBlock,
            "comb_block".to_string(),
            comb.span.clone(),
        );
        for assign in &comb.assigns {
            alloc.allocate(
                IntentKind::CombAssign,
                format!("comb_assign_{}", assign.lhs),
                assign.span.clone(),
            );
        }
    }

    for seq in &module.seqs {
        alloc.allocate_with_desc(
            IntentKind::SeqBlock,
            "seq_block".to_string(),
            seq.span.clone(),
            format!("clock={} reset={}", seq.clock, seq.reset),
        );
        trace_seq_assigns(&seq.assigns, &mut alloc);
        trace_memory_writes(&seq.memory_writes, &mut alloc);
        trace_memory_reads(&seq.memory_reads, &mut alloc);
        for when in &seq.whens {
            trace_seq_when(when, &mut alloc);
        }
        for seq_match in &seq.matches {
            trace_seq_match(seq_match, &mut alloc);
        }
    }

    for drive in &module.drives {
        alloc.allocate(
            IntentKind::Drive,
            format!("drive_{}", drive.lhs),
            drive.span.clone(),
        );
    }

    for assertion in &module.assertions {
        alloc.allocate(
            IntentKind::Assertion,
            "assert".to_string(),
            assertion.span.clone(),
        );
    }

    CanonicalModule {
        module,
        trace_map: alloc.trace_map,
        next_id: alloc.next,
    }
}

fn trace_seq_assigns(assigns: &[ravel_ast::SeqAssign], alloc: &mut IdAllocator) {
    for assign in assigns {
        alloc.allocate(
            IntentKind::SeqAssign,
            format!("seq_assign_{}", assign.lhs),
            assign.span.clone(),
        );
    }
}

fn trace_memory_writes(writes: &[ravel_ast::MemoryWrite], alloc: &mut IdAllocator) {
    for write in writes {
        alloc.allocate(
            IntentKind::MemoryWrite,
            format!("write_{}[{}]", write.memory, write.addr),
            write.span.clone(),
        );
    }
}

fn trace_memory_reads(reads: &[ravel_ast::MemoryRead], alloc: &mut IdAllocator) {
    for read in reads {
        alloc.allocate(
            IntentKind::MemoryRead,
            format!("read_{}[{}]->{}", read.memory, read.addr, read.target_reg),
            read.span.clone(),
        );
    }
}

fn trace_seq_when(when: &ravel_ast::SeqWhen, alloc: &mut IdAllocator) {
    alloc.allocate(
        IntentKind::SeqWhen,
        format!("when_{}", when.condition),
        when.span.clone(),
    );
    trace_seq_assigns(&when.assigns, alloc);
    trace_memory_writes(&when.memory_writes, alloc);
    trace_memory_reads(&when.memory_reads, alloc);
    for nested in &when.whens {
        trace_seq_when(nested, alloc);
    }
    if !when.else_assigns.is_empty()
        || !when.else_memory_writes.is_empty()
        || !when.else_memory_reads.is_empty()
    {
        alloc.allocate(
            IntentKind::SeqWhen,
            format!("else_{}", when.condition),
            when.span.clone(),
        );
        trace_seq_assigns(&when.else_assigns, alloc);
        trace_memory_writes(&when.else_memory_writes, alloc);
        trace_memory_reads(&when.else_memory_reads, alloc);
        for nested in &when.else_whens {
            trace_seq_when(nested, alloc);
        }
    }
}

fn trace_seq_match(seq_match: &ravel_ast::SeqMatch, alloc: &mut IdAllocator) {
    alloc.allocate(
        IntentKind::SeqMatch,
        format!("match_{}", seq_match.subject),
        seq_match.span.clone(),
    );
    for arm in &seq_match.arms {
        alloc.allocate(
            IntentKind::MatchArm,
            format!("arm_{}", arm.label),
            arm.span.clone(),
        );
        trace_seq_assigns(&arm.assigns, alloc);
        trace_memory_writes(&arm.memory_writes, alloc);
        trace_memory_reads(&arm.memory_reads, alloc);
        for when in &arm.whens {
            trace_seq_when(when, alloc);
        }
    }
}

// ── Stream flattening pass ─────────────────────────────────────────────────

/// Expansion of a single stream port into its constituent signal ports.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StreamExpansion {
    pub valid: Port,
    pub ready: Port,
    pub data: Port,
}

/// Expand a `stream name: direction ready_valid<T>` declaration into three
/// individual port declarations:
///
/// - `name_valid: bit` (same direction as stream)
/// - `name_ready: bit` (opposite direction)
/// - `name_data: T` (same direction as stream)
pub fn expand_stream(stream: &StreamPort, span: &Span) -> StreamExpansion {
    let (valid_dir, ready_dir) = match stream.direction {
        Direction::Input => (Direction::Input, Direction::Output),
        Direction::Output => (Direction::Output, Direction::Input),
    };

    StreamExpansion {
        valid: Port {
            name: format!("{}_valid", stream.name),
            direction: valid_dir,
            ty: Type::Bit,
            type_param_refs: Vec::new(),
            span: span.clone(),
        },
        ready: Port {
            name: format!("{}_ready", stream.name),
            direction: ready_dir,
            ty: Type::Bit,
            type_param_refs: Vec::new(),
            span: span.clone(),
        },
        data: Port {
            name: format!("{}_data", stream.name),
            direction: stream.direction,
            ty: stream.payload_ty.clone(),
            type_param_refs: stream.payload_type_param_refs.clone(),
            span: span.clone(),
        },
    }
}

/// Given a module, return the expanded port list with all stream ports
/// flattened into individual signal ports. The original streams are kept;
/// callers that want fully-flattened modules should use `flatten_module`.
pub fn expanded_ports(module: &Module) -> Vec<Port> {
    let mut ports: Vec<Port> = module.ports.clone();
    for stream in &module.streams {
        let exp = expand_stream(stream, &stream.span);
        ports.push(exp.valid);
        ports.push(exp.ready);
        ports.push(exp.data);
    }
    ports
}

/// Produce a fully-flattened module: streams are expanded into ports and
/// the `streams` vector is cleared.
pub fn flatten_module(mut module: Module) -> Module {
    let expanded = expanded_ports(&module);
    module.ports = expanded;
    module.streams.clear();
    module
}

// ── Typed expression analysis ──────────────────────────────────────────────

/// One symbol visible to typed expression analysis.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TypedSymbol {
    pub ty: Type,
    pub constant: Option<String>,
}

/// Pure typed-expression facts derived from a parsed module.
///
/// This is deliberately diagnostic-free. The checker wraps these facts with
/// policy-specific diagnostics; CLI summary generation can reuse the same facts
/// without depending on checker internals.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct TypedScope {
    symbols: BTreeMap<String, TypedSymbol>,
}

impl TypedScope {
    pub fn new() -> Self {
        Self {
            symbols: BTreeMap::new(),
        }
    }

    pub fn from_module(module: &Module) -> Self {
        let mut scope = Self::new();

        for param in &module.params {
            scope.insert(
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
            scope.insert(
                port.name.clone(),
                TypedSymbol {
                    ty: port.ty.clone(),
                    constant: None,
                },
            );
        }
        for stream in &module.streams {
            scope.insert(
                format!("{}.valid", stream.name),
                TypedSymbol {
                    ty: Type::Bit,
                    constant: None,
                },
            );
            scope.insert(
                format!("{}.ready", stream.name),
                TypedSymbol {
                    ty: Type::Bit,
                    constant: None,
                },
            );
            scope.insert(
                format!("{}.fire", stream.name),
                TypedSymbol {
                    ty: Type::Bit,
                    constant: None,
                },
            );
            scope.insert(
                format!("{}.data", stream.name),
                TypedSymbol {
                    ty: stream.payload_ty.clone(),
                    constant: None,
                },
            );
        }
        for enum_decl in &module.enums {
            let ty = Type::Custom(enum_decl.name.clone());
            for variant in &enum_decl.variants {
                scope.insert(
                    variant.name.clone(),
                    TypedSymbol {
                        ty: ty.clone(),
                        constant: Some(variant.name.clone()),
                    },
                );
            }
        }
        for reg in &module.regs {
            scope.insert(
                reg.name.clone(),
                TypedSymbol {
                    ty: reg.ty.clone(),
                    constant: None,
                },
            );
        }
        for wire in &module.wires {
            scope.insert(
                wire.name.clone(),
                TypedSymbol {
                    ty: wire.ty.clone(),
                    constant: None,
                },
            );
        }
        for memory in &module.memories {
            scope.insert(
                memory.name.clone(),
                TypedSymbol {
                    ty: memory.elem_ty.clone(),
                    constant: None,
                },
            );
        }

        scope
    }

    pub fn insert(&mut self, name: String, symbol: TypedSymbol) {
        self.symbols.insert(name, symbol);
    }

    pub fn symbol(&self, label: &str) -> Option<&TypedSymbol> {
        self.symbols.get(label)
    }

    pub fn type_of_label(&self, label: &str) -> Option<&Type> {
        self.symbol(label).map(|symbol| &symbol.ty)
    }

    pub fn infer_expr_type(&self, expr: &Expr) -> Option<Type> {
        match expr {
            Expr::Ident(name) => self.type_of_label(name).cloned(),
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
                BinaryOp::Shl | BinaryOp::Shr => self.infer_shift_type(lhs, rhs),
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
                expr_path(expr).and_then(|path| self.type_of_label(&path).cloned())
            }
            Expr::MethodCall { .. } => None,
            Expr::Call { callee, args } => self.infer_call_type(callee, args),
        }
    }

    pub fn infer_expr_constant(&self, expr: &Expr) -> Option<String> {
        match expr {
            Expr::Ident(name) => self.symbol(name).and_then(|symbol| symbol.constant.clone()),
            Expr::IntLiteral(value) => Some(value.clone()),
            Expr::BoolLiteral(value) => Some(value.to_string()),
            Expr::Unary { op, expr } => self.fold_unary_constant(*op, expr),
            Expr::Binary { op, lhs, rhs } => self.fold_binary_constant(*op, lhs, rhs),
            Expr::Ternary {
                cond,
                when_true,
                when_false,
            } => {
                if self.infer_expr_bool_constant(cond)? {
                    self.infer_expr_constant(when_true)
                } else {
                    self.infer_expr_constant(when_false)
                }
            }
            Expr::Call { callee, args } => self
                .fold_int_constant_call(callee, args)
                .map(|value| value.to_string()),
            Expr::FieldAccess { .. } | Expr::MethodCall { .. } => None,
        }
    }

    fn infer_expr_int_constant(&self, expr: &Expr) -> Option<i128> {
        parse_int_literal(&self.infer_expr_constant(expr)?)?.signed_value()
    }

    fn infer_expr_uint_constant(&self, expr: &Expr) -> Option<u128> {
        parse_int_literal(&self.infer_expr_constant(expr)?)?.unsigned_value()
    }

    fn infer_expr_bool_constant(&self, expr: &Expr) -> Option<bool> {
        match self.infer_expr_constant(expr)?.as_str() {
            "true" => Some(true),
            "false" => Some(false),
            value => parse_int_literal(value)
                .and_then(|literal| literal.unsigned_value())
                .and_then(|value| match value {
                    0 => Some(false),
                    1 => Some(true),
                    _ => None,
                }),
        }
    }

    fn fold_unary_constant(&self, op: UnaryOp, expr: &Expr) -> Option<String> {
        match op {
            UnaryOp::Not => Some((!self.infer_expr_bool_constant(expr)?).to_string()),
            UnaryOp::BitNot => None,
        }
    }

    fn fold_binary_constant(&self, op: BinaryOp, lhs: &Expr, rhs: &Expr) -> Option<String> {
        match op {
            BinaryOp::Add | BinaryOp::Sub | BinaryOp::Mul | BinaryOp::Div | BinaryOp::Mod => self
                .fold_binary_int_constant(op, lhs, rhs)
                .map(|value| value.to_string()),
            BinaryOp::Shl
            | BinaryOp::Shr
            | BinaryOp::BitAnd
            | BinaryOp::BitOr
            | BinaryOp::BitXor => self
                .fold_binary_uint_constant(op, lhs, rhs)
                .map(|value| value.to_string()),
            BinaryOp::Eq
            | BinaryOp::NotEq
            | BinaryOp::Lt
            | BinaryOp::Le
            | BinaryOp::Gt
            | BinaryOp::Ge => self
                .fold_comparison_constant(op, lhs, rhs)
                .map(|value| if value { "1" } else { "0" }.to_string()),
            BinaryOp::And | BinaryOp::Or => self
                .fold_binary_bool_constant(op, lhs, rhs)
                .map(|value| value.to_string()),
        }
    }

    fn fold_binary_int_constant(&self, op: BinaryOp, lhs: &Expr, rhs: &Expr) -> Option<i128> {
        let lhs = self.infer_expr_int_constant(lhs)?;
        let rhs = self.infer_expr_int_constant(rhs)?;
        match op {
            BinaryOp::Add => lhs.checked_add(rhs),
            BinaryOp::Sub => lhs.checked_sub(rhs),
            BinaryOp::Mul => lhs.checked_mul(rhs),
            BinaryOp::Div => (rhs != 0).then(|| lhs.checked_div(rhs)).flatten(),
            BinaryOp::Mod => (rhs != 0).then(|| lhs.checked_rem(rhs)).flatten(),
            _ => None,
        }
    }

    fn fold_binary_uint_constant(&self, op: BinaryOp, lhs: &Expr, rhs: &Expr) -> Option<u128> {
        let lhs = self.infer_expr_uint_constant(lhs)?;
        let rhs = self.infer_expr_uint_constant(rhs)?;
        match op {
            BinaryOp::Shl => {
                let shift = u32::try_from(rhs).ok()?;
                lhs.checked_shl(shift)
            }
            BinaryOp::Shr => {
                let shift = u32::try_from(rhs).ok()?;
                lhs.checked_shr(shift)
            }
            BinaryOp::BitAnd => Some(lhs & rhs),
            BinaryOp::BitOr => Some(lhs | rhs),
            BinaryOp::BitXor => Some(lhs ^ rhs),
            _ => None,
        }
    }

    fn fold_comparison_constant(&self, op: BinaryOp, lhs: &Expr, rhs: &Expr) -> Option<bool> {
        let lhs = self.infer_expr_int_constant(lhs)?;
        let rhs = self.infer_expr_int_constant(rhs)?;
        match op {
            BinaryOp::Eq => Some(lhs == rhs),
            BinaryOp::NotEq => Some(lhs != rhs),
            BinaryOp::Lt => Some(lhs < rhs),
            BinaryOp::Le => Some(lhs <= rhs),
            BinaryOp::Gt => Some(lhs > rhs),
            BinaryOp::Ge => Some(lhs >= rhs),
            _ => None,
        }
    }

    fn fold_binary_bool_constant(&self, op: BinaryOp, lhs: &Expr, rhs: &Expr) -> Option<bool> {
        let lhs = self.infer_expr_bool_constant(lhs)?;
        let rhs = self.infer_expr_bool_constant(rhs)?;
        match op {
            BinaryOp::And => Some(lhs && rhs),
            BinaryOp::Or => Some(lhs || rhs),
            _ => None,
        }
    }

    fn fold_int_constant_call(&self, callee: &str, args: &[Expr]) -> Option<i128> {
        match (callee, args) {
            ("log2ceil" | "clog2", [arg]) => log2ceil(self.infer_expr_int_constant(arg)?),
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

    fn infer_shift_type(&self, lhs: &Expr, rhs: &Expr) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs)?;
        let rhs_ty = self.infer_expr_type(rhs)?;
        (is_integer_type(&lhs_ty) && is_integer_type(&rhs_ty)).then_some(lhs_ty)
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

    fn infer_call_type(&self, callee: &str, args: &[Expr]) -> Option<Type> {
        let width = match args {
            [_, Expr::IntLiteral(width)] => positive_width_literal(width)?,
            _ => return None,
        };
        match callee {
            "zext" => Some(Type::UInt(width)),
            "sext" => Some(Type::Int(width)),
            "trunc" => {
                let source_ty = self.infer_expr_type(args.first()?)?;
                match source_ty {
                    Type::Int(_) => Some(Type::Int(width)),
                    Type::UInt(_) | Type::Bit => Some(Type::UInt(width)),
                    _ => None,
                }
            }
            _ => None,
        }
    }
}

pub fn expr_kind(expr: &Expr) -> &'static str {
    match expr {
        Expr::Ident(_) => "Ident",
        Expr::IntLiteral(_) => "IntLiteral",
        Expr::BoolLiteral(_) => "BoolLiteral",
        Expr::Unary { .. } => "Unary",
        Expr::Binary { .. } => "Binary",
        Expr::Ternary { .. } => "Ternary",
        Expr::FieldAccess { .. } => "FieldAccess",
        Expr::MethodCall { .. } => "MethodCall",
        Expr::Call { .. } => "Call",
    }
}

pub fn target_kind(target: &TargetRef) -> &'static str {
    match target {
        TargetRef::Ident(_) => "Ident",
        TargetRef::FieldAccess { .. } => "FieldAccess",
    }
}

pub fn expr_path(expr: &Expr) -> Option<String> {
    match expr {
        Expr::Ident(name) => Some(name.clone()),
        Expr::FieldAccess { base, field } => Some(format!("{}.{field}", expr_path(base)?)),
        _ => None,
    }
}

pub fn type_label(ty: &Type) -> String {
    match ty {
        Type::Bit => "bit".to_string(),
        Type::Bool => "bool".to_string(),
        Type::Clock => "clock".to_string(),
        Type::Reset => "reset".to_string(),
        Type::UInt(width) => format!("u{width}"),
        Type::Int(width) => format!("i{width}"),
        Type::Custom(name) => name.clone(),
        Type::Raw(raw) => raw.clone(),
    }
}

pub fn type_width(ty: &Type) -> Option<u32> {
    match ty {
        Type::Bit | Type::Bool | Type::Clock | Type::Reset => Some(1),
        Type::UInt(width) | Type::Int(width) => Some(*width),
        Type::Custom(_) | Type::Raw(_) => None,
    }
}

pub fn type_signedness(ty: &Type) -> &'static str {
    match ty {
        Type::Int(_) => "signed",
        Type::UInt(_) | Type::Bit => "unsigned",
        Type::Bool | Type::Clock | Type::Reset => "none",
        Type::Custom(_) | Type::Raw(_) => "unknown",
    }
}

pub fn int_literal_width(value: &str) -> u32 {
    let Some(literal) = parse_int_literal(value) else {
        return 0;
    };
    literal.width.unwrap_or_else(|| {
        if literal.is_negative {
            literal.required_signed_width()
        } else {
            literal.required_unsigned_width()
        }
    })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct IntLiteralValue {
    pub magnitude: u128,
    pub is_negative: bool,
    pub width: Option<u32>,
    pub signed: bool,
}

impl IntLiteralValue {
    pub fn unsigned_value(self) -> Option<u128> {
        if self.is_negative {
            return None;
        }
        if self.signed {
            return (self.signed_value()? >= 0).then_some(self.magnitude);
        }
        Some(self.magnitude)
    }

    pub fn signed_value(self) -> Option<i128> {
        if self.is_negative {
            return signed_negated_magnitude(self.magnitude);
        }
        if self.signed {
            if let Some(width) = self.width {
                return sign_extend_magnitude(self.magnitude, width);
            }
        }
        i128::try_from(self.magnitude).ok()
    }

    pub fn required_unsigned_width(self) -> u32 {
        if self.magnitude == 0 {
            1
        } else {
            128 - self.magnitude.leading_zeros()
        }
    }

    pub fn required_signed_width(self) -> u32 {
        let magnitude = self.magnitude;
        if magnitude == 0 {
            return 1;
        }
        let magnitude_bits = 128 - magnitude.leading_zeros();
        if self.is_negative {
            magnitude_bits + 1 - is_power_of_two(magnitude) as u32
        } else {
            magnitude_bits + 1
        }
    }
}

pub fn parse_int_literal(value: &str) -> Option<IntLiteralValue> {
    let mut text = value.trim();
    let is_negative = text.starts_with('-');
    if is_negative {
        text = text.strip_prefix('-')?;
    }
    if text.is_empty() {
        return None;
    }

    if let Some((width, rest)) = text.split_once('\'') {
        let width = width.parse::<u32>().ok()?;
        let mut rest = rest.to_ascii_lowercase();
        let signed = rest.starts_with('s');
        if signed {
            rest.remove(0);
        }
        let mut chars = rest.chars();
        let base = chars.next()?;
        let digits = chars.as_str();
        let radix = match base {
            'b' => 2,
            'd' => 10,
            'h' => 16,
            _ => return None,
        };
        let magnitude = parse_digits(digits, radix)?;
        if width == 0 || width > 128 || (width < 128 && magnitude >= literal_modulus(width)) {
            return None;
        }
        return Some(IntLiteralValue {
            magnitude,
            is_negative,
            width: Some(width),
            signed,
        });
    }

    let lower = text.to_ascii_lowercase();
    let (digits, radix) = if let Some(digits) = lower.strip_prefix("0b") {
        (digits, 2)
    } else if let Some(digits) = lower.strip_prefix("0x") {
        (digits, 16)
    } else {
        (text, 10)
    };
    Some(IntLiteralValue {
        magnitude: parse_digits(digits, radix)?,
        is_negative,
        width: None,
        signed: is_negative,
    })
}

fn parse_digits(digits: &str, radix: u32) -> Option<u128> {
    let normalized: String = digits.chars().filter(|ch| *ch != '_').collect();
    if normalized.is_empty() {
        return None;
    }
    u128::from_str_radix(&normalized, radix).ok()
}

fn positive_width_literal(value: &str) -> Option<u32> {
    let value = parse_int_literal(value)?.unsigned_value()?;
    u32::try_from(value).ok().filter(|width| *width > 0)
}

fn literal_modulus(width: u32) -> u128 {
    1u128 << width
}

fn sign_extend_magnitude(magnitude: u128, width: u32) -> Option<i128> {
    if width == 0 || width > 128 {
        return None;
    }
    if width == 128 {
        return Some(i128::from_le_bytes(magnitude.to_le_bytes()));
    }
    let sign_bit = 1u128 << (width - 1);
    if magnitude & sign_bit == 0 {
        return i128::try_from(magnitude).ok();
    }
    let extended = magnitude | (!0u128 << width);
    Some(i128::from_le_bytes(extended.to_le_bytes()))
}

fn signed_negated_magnitude(magnitude: u128) -> Option<i128> {
    if magnitude == (1u128 << 127) {
        Some(i128::MIN)
    } else {
        i128::try_from(magnitude).ok().map(|value| -value)
    }
}

fn log2ceil(value: i128) -> Option<i128> {
    if value <= 0 {
        return None;
    }
    let value = u128::try_from(value).ok()?;
    Some((u128::BITS - (value - 1).leading_zeros()).into())
}

fn is_power_of_two(value: u128) -> bool {
    value != 0 && (value & (value - 1)) == 0
}

pub fn is_integer_type(ty: &Type) -> bool {
    matches!(ty, Type::Bit | Type::UInt(_) | Type::Int(_))
}

pub fn integer_width(ty: &Type) -> Option<u32> {
    match ty {
        Type::Bit => Some(1),
        Type::UInt(width) | Type::Int(width) => Some(*width),
        _ => None,
    }
}

pub fn merge_integer_types(lhs: &Type, rhs: &Type) -> Option<Type> {
    match (lhs, rhs) {
        (Type::Int(_), Type::Int(_)) => {
            Some(Type::Int(integer_width(lhs)?.max(integer_width(rhs)?)))
        }
        (Type::Bit | Type::UInt(_), Type::Bit | Type::UInt(_)) => {
            Some(Type::UInt(integer_width(lhs)?.max(integer_width(rhs)?)))
        }
        _ => None,
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AssignmentCompatibility {
    Compatible,
    Incompatible,
    Unknown,
}

impl AssignmentCompatibility {
    pub fn known_bool(self) -> Option<bool> {
        match self {
            AssignmentCompatibility::Compatible => Some(true),
            AssignmentCompatibility::Incompatible => Some(false),
            AssignmentCompatibility::Unknown => None,
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            AssignmentCompatibility::Compatible => "compatible",
            AssignmentCompatibility::Incompatible => "incompatible",
            AssignmentCompatibility::Unknown => "unknown",
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum AssignmentTypeFamily {
    SingleBit,
    Bool,
    Clock,
    Reset,
    UInt(u32),
    Int(u32),
}

fn assignment_type_family(ty: &Type) -> Option<AssignmentTypeFamily> {
    match ty {
        Type::Bit | Type::UInt(1) => Some(AssignmentTypeFamily::SingleBit),
        Type::Bool => Some(AssignmentTypeFamily::Bool),
        Type::Clock => Some(AssignmentTypeFamily::Clock),
        Type::Reset => Some(AssignmentTypeFamily::Reset),
        Type::UInt(width) => Some(AssignmentTypeFamily::UInt(*width)),
        Type::Int(width) => Some(AssignmentTypeFamily::Int(*width)),
        Type::Custom(_) | Type::Raw(_) => None,
    }
}

pub fn assignment_compatibility(lhs: &Type, rhs: &Type) -> AssignmentCompatibility {
    use AssignmentCompatibility::{Compatible, Incompatible, Unknown};
    use AssignmentTypeFamily::{Bool, Clock, Int, Reset, SingleBit, UInt};

    match (assignment_type_family(lhs), assignment_type_family(rhs)) {
        (Some(SingleBit), Some(SingleBit)) => Compatible,
        (Some(UInt(lhs)), Some(UInt(rhs))) if lhs == rhs => Compatible,
        (Some(Int(lhs)), Some(Int(rhs))) if lhs == rhs => Compatible,
        (Some(Bool), Some(Bool)) | (Some(Clock), Some(Clock)) | (Some(Reset), Some(Reset)) => {
            Compatible
        }
        (Some(_), Some(_)) => Incompatible,
        _ => Unknown,
    }
}

pub fn assignment_compatible(lhs: &Type, rhs: &Type) -> bool {
    assignment_compatibility(lhs, rhs)
        .known_bool()
        .unwrap_or(lhs == rhs)
}

pub fn assignment_policy(
    lhs_ty: Option<&Type>,
    rhs_ty: Option<&Type>,
    rhs_expr: Option<&Expr>,
) -> &'static str {
    match (lhs_ty, rhs_ty, rhs_expr) {
        (Some(lhs), Some(rhs), _) if assignment_compatible(lhs, rhs) => "exact",
        (Some(lhs), Some(rhs), Some(Expr::IntLiteral(_)))
            if is_integer_type(lhs) && is_integer_type(rhs) =>
        {
            "contextual_literal"
        }
        (Some(_), Some(_), _) => "checker_validated",
        _ => "unknown",
    }
}

// ── Tests ──────────────────────────────────────────────────────────────────

#[cfg(test)]
mod tests {
    use super::*;
    use ravel_ast::{Assertion, Drive, MemoryDecl, Reg, StreamPort};

    fn mk_span() -> Span {
        Span::line("test.rvl", 1)
    }

    fn ident(name: &str) -> Expr {
        Expr::Ident(name.into())
    }

    fn int(value: &str) -> Expr {
        Expr::IntLiteral(value.into())
    }

    fn binary(op: BinaryOp, lhs: Expr, rhs: Expr) -> Expr {
        Expr::Binary {
            op,
            lhs: Box::new(lhs),
            rhs: Box::new(rhs),
        }
    }

    #[test]
    fn allocator_assigns_monotonic_ids() {
        let mut alloc = IdAllocator::new_at(0);
        let a = alloc.allocate(IntentKind::Port, "a", mk_span());
        let b = alloc.allocate(IntentKind::Port, "b", mk_span());
        assert_eq!(a, IntentId(0));
        assert_eq!(b, IntentId(1));
        assert_eq!(alloc.next, 2);
    }

    #[test]
    fn trace_map_lookup_by_id() {
        let mut alloc = IdAllocator::new_at(0);
        let id = alloc.allocate(IntentKind::Reg, "counter", mk_span());
        let entry = alloc.trace_map.get(id).unwrap();
        assert_eq!(entry.kind, IntentKind::Reg);
        assert_eq!(entry.name, "counter");
    }

    #[test]
    fn trace_map_lookup_by_span() {
        let mut alloc = IdAllocator::new_at(0);
        let span = Span::line("test.rvl", 5);
        alloc.allocate(IntentKind::Port, "clk", span.clone());
        alloc.allocate(IntentKind::Port, "rst", span.clone());
        alloc.allocate(IntentKind::Port, "out", Span::line("test.rvl", 6));

        let hits = alloc.trace_map.lookup_by_span("test.rvl", 5);
        assert_eq!(hits.len(), 2);
    }

    #[test]
    fn canonicalize_counter_module() {
        let mut module = Module::new("Counter", mk_span());
        module.ports.push(Port {
            name: "clk".into(),
            direction: Direction::Input,
            ty: Type::Clock,
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.regs.push(Reg {
            name: "count".into(),
            ty: Type::UInt(8),
            type_param_refs: Vec::new(),
            reset: "0".into(),
            span: mk_span(),
        });
        module.drives.push(Drive {
            lhs: "value".into(),
            lhs_target: None,
            rhs: "count".into(),
            rhs_expr: None,
            span: mk_span(),
        });

        let canonical = canonicalize(module);
        // Module (1) + 1 port + 1 reg + 1 drive = 4 entries + 1 module
        assert_eq!(canonical.trace_map.entries.len(), 4);
        assert!(canonical.next_id >= 4);

        // Verify we have entries for each kind
        let kinds: Vec<IntentKind> = canonical
            .trace_map
            .entries
            .values()
            .map(|e| e.kind)
            .collect();
        assert!(kinds.contains(&IntentKind::Module));
        assert!(kinds.contains(&IntentKind::Port));
        assert!(kinds.contains(&IntentKind::Reg));
        assert!(kinds.contains(&IntentKind::Drive));
    }

    #[test]
    fn canonicalize_with_streams_and_memories() {
        let mut module = Module::new("Buf", mk_span());
        module.streams.push(StreamPort {
            name: "in".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(8),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.memories.push(MemoryDecl {
            name: "ram".into(),
            elem_ty: Type::UInt(8),
            elem_type_param_refs: Vec::new(),
            depth: 16,
            depth_param_ref: None,
            read_latency: 1,
            ports: 1,
            span: mk_span(),
        });
        module.assertions.push(Assertion {
            property: "overflow == 0".into(),
            property_expr: None,
            span: mk_span(),
        });

        let canonical = canonicalize(module);
        let kinds: Vec<IntentKind> = canonical
            .trace_map
            .entries
            .values()
            .map(|e| e.kind)
            .collect();
        assert!(kinds.contains(&IntentKind::Stream));
        assert!(kinds.contains(&IntentKind::Memory));
        assert!(kinds.contains(&IntentKind::Assertion));

        // Memory should have a description
        let mem_entry = canonical
            .trace_map
            .entries
            .values()
            .find(|e| e.kind == IntentKind::Memory)
            .unwrap();
        assert!(mem_entry.description.is_some());
    }

    #[test]
    fn expand_stream_input() {
        let stream = StreamPort {
            name: "rx".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(32),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        };
        let exp = expand_stream(&stream, &mk_span());
        assert_eq!(exp.valid.name, "rx_valid");
        assert_eq!(exp.valid.direction, Direction::Input); // driven by source
        assert_eq!(exp.valid.ty, Type::Bit);

        assert_eq!(exp.ready.name, "rx_ready");
        assert_eq!(exp.ready.direction, Direction::Output); // driven by sink
        assert_eq!(exp.ready.ty, Type::Bit);

        assert_eq!(exp.data.name, "rx_data");
        assert_eq!(exp.data.direction, Direction::Input);
        assert_eq!(exp.data.ty, Type::UInt(32));
    }

    #[test]
    fn expand_stream_output() {
        let stream = StreamPort {
            name: "tx".into(),
            direction: Direction::Output,
            payload_ty: Type::UInt(16),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        };
        let exp = expand_stream(&stream, &mk_span());

        assert_eq!(exp.valid.direction, Direction::Output);
        assert_eq!(exp.ready.direction, Direction::Input);
    }

    #[test]
    fn expanded_ports_combines_native_and_stream_ports() {
        let mut module = Module::new("M", mk_span());
        module.ports.push(Port {
            name: "clk".into(),
            direction: Direction::Input,
            ty: Type::Clock,
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.streams.push(StreamPort {
            name: "in".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(8),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        });

        let ports = expanded_ports(&module);
        // clk + in_valid + in_ready + in_data = 4
        assert_eq!(ports.len(), 4);
        assert!(ports.iter().any(|p| p.name == "clk"));
        assert!(ports.iter().any(|p| p.name == "in_valid"));
        assert!(ports.iter().any(|p| p.name == "in_ready"));
        assert!(ports.iter().any(|p| p.name == "in_data"));
    }

    #[test]
    fn flatten_module_clears_streams() {
        let mut module = Module::new("M", mk_span());
        module.streams.push(StreamPort {
            name: "s".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(8),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        });
        assert_eq!(module.streams.len(), 1);

        let flattened = flatten_module(module);
        assert!(flattened.streams.is_empty());
        assert_eq!(flattened.ports.len(), 3); // s_valid, s_ready, s_data
    }

    #[test]
    fn serde_roundtrip_intent_id() {
        let id = IntentId(42);
        let json = serde_json::to_string(&id).unwrap();
        let back: IntentId = serde_json::from_str(&json).unwrap();
        assert_eq!(back, IntentId(42));
    }

    #[test]
    fn serde_roundtrip_trace_map() {
        let mut map = TraceMap::new();
        map.entries.insert(
            IntentId(0),
            TraceEntry {
                id: IntentId(0),
                kind: IntentKind::Port,
                name: "clk".into(),
                span: Span::line("test.rvl", 1),
                description: None,
            },
        );
        let json = serde_json::to_string(&map).unwrap();
        let back: TraceMap = serde_json::from_str(&json).unwrap();
        assert_eq!(back.entries.len(), 1);
    }

    #[test]
    fn typed_scope_collects_stream_fields_params_and_enum_variants() {
        let mut module = Module::new("Typed", mk_span());
        module.params.push(ravel_ast::ParamDecl {
            name: "DEPTH".into(),
            ty: Type::UInt(32),
            value: "4".into(),
            value_expr: None,
            const_value: Some(4),
            span: mk_span(),
        });
        module.params.push(ravel_ast::ParamDecl {
            name: "ADDR_W".into(),
            ty: Type::UInt(32),
            value: "log2ceil(DEPTH)".into(),
            value_expr: Some(Expr::Call {
                callee: "log2ceil".into(),
                args: vec![Expr::Ident("DEPTH".into())],
            }),
            const_value: Some(2),
            span: mk_span(),
        });
        module.streams.push(StreamPort {
            name: "in".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(8),
            payload_type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.enums.push(ravel_ast::EnumDecl {
            name: "State".into(),
            variants: vec![ravel_ast::EnumVariant {
                name: "Idle".into(),
                span: mk_span(),
            }],
            span: mk_span(),
        });

        let scope = TypedScope::from_module(&module);

        assert_eq!(scope.type_of_label("DEPTH"), Some(&Type::UInt(32)));
        assert_eq!(scope.type_of_label("in.fire"), Some(&Type::Bit));
        assert_eq!(scope.type_of_label("in.data"), Some(&Type::UInt(8)));
        assert_eq!(
            scope.type_of_label("Idle"),
            Some(&Type::Custom("State".into()))
        );
        assert_eq!(
            scope.infer_expr_constant(&Expr::Ident("DEPTH".into())),
            Some("4".into())
        );
        assert_eq!(
            scope.infer_expr_constant(&Expr::Ident("ADDR_W".into())),
            Some("2".into())
        );
    }

    #[test]
    fn typed_scope_infers_expression_metadata() {
        let mut module = Module::new("TypedExpr", mk_span());
        module.ports.push(Port {
            name: "a".into(),
            direction: Direction::Input,
            ty: Type::UInt(8),
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.ports.push(Port {
            name: "b".into(),
            direction: Direction::Input,
            ty: Type::UInt(8),
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        let scope = TypedScope::from_module(&module);
        let expr = Expr::Binary {
            op: BinaryOp::Add,
            lhs: Box::new(Expr::Call {
                callee: "zext".into(),
                args: vec![Expr::Ident("a".into()), Expr::IntLiteral("4'h9".into())],
            }),
            rhs: Box::new(Expr::Call {
                callee: "zext".into(),
                args: vec![Expr::Ident("b".into()), Expr::IntLiteral("0x9".into())],
            }),
        };

        assert_eq!(scope.infer_expr_type(&expr), Some(Type::UInt(9)));
        assert_eq!(type_label(&Type::UInt(9)), "u9");
        assert_eq!(type_width(&Type::UInt(9)), Some(9));
        assert_eq!(type_signedness(&Type::UInt(9)), "unsigned");
        assert_eq!(expr_kind(&expr), "Binary");
    }

    #[test]
    fn typed_scope_infers_extended_operator_types() {
        let mut module = Module::new("ExtendedOps", mk_span());
        module.ports.push(Port {
            name: "a".into(),
            direction: Direction::Input,
            ty: Type::UInt(8),
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.ports.push(Port {
            name: "b".into(),
            direction: Direction::Input,
            ty: Type::UInt(8),
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        module.ports.push(Port {
            name: "sh".into(),
            direction: Direction::Input,
            ty: Type::UInt(3),
            type_param_refs: Vec::new(),
            span: mk_span(),
        });
        let scope = TypedScope::from_module(&module);

        let bitwise = Expr::Binary {
            op: BinaryOp::BitAnd,
            lhs: Box::new(Expr::Unary {
                op: UnaryOp::BitNot,
                expr: Box::new(Expr::Ident("a".into())),
            }),
            rhs: Box::new(Expr::Ident("b".into())),
        };
        let shift = Expr::Binary {
            op: BinaryOp::Shl,
            lhs: Box::new(bitwise),
            rhs: Box::new(Expr::Ident("sh".into())),
        };

        assert_eq!(scope.infer_expr_type(&shift), Some(Type::UInt(8)));
    }

    #[test]
    fn typed_scope_folds_simple_integer_constants() {
        let mut module = Module::new("ConstFold", mk_span());
        module.params.push(ravel_ast::ParamDecl {
            name: "BASE".into(),
            ty: Type::UInt(32),
            value: "4".into(),
            value_expr: Some(int("4")),
            const_value: Some(4),
            span: mk_span(),
        });
        module.params.push(ravel_ast::ParamDecl {
            name: "DEPTH".into(),
            ty: Type::UInt(32),
            value: "16".into(),
            value_expr: Some(int("16")),
            const_value: Some(16),
            span: mk_span(),
        });
        let scope = TypedScope::from_module(&module);

        let arithmetic = binary(
            BinaryOp::Mul,
            binary(BinaryOp::Add, ident("BASE"), int("3")),
            int("2"),
        );
        assert_eq!(scope.infer_expr_constant(&arithmetic), Some("14".into()));

        let log2 = Expr::Call {
            callee: "clog2".into(),
            args: vec![ident("DEPTH")],
        };
        assert_eq!(scope.infer_expr_constant(&log2), Some("4".into()));

        let raw_literal = int("8'hff");
        assert_eq!(
            scope.infer_expr_constant(&raw_literal),
            Some("8'hff".into())
        );
    }

    #[test]
    fn typed_scope_folds_extended_expression_constants() {
        let scope = TypedScope::default();

        let shifted = binary(BinaryOp::Shl, int("3"), int("2"));
        assert_eq!(scope.infer_expr_constant(&shifted), Some("12".into()));

        let bitwise = binary(
            BinaryOp::BitOr,
            binary(BinaryOp::BitAnd, int("0b1010"), int("0x6")),
            int("1"),
        );
        assert_eq!(scope.infer_expr_constant(&bitwise), Some("3".into()));

        let comparison = binary(BinaryOp::Gt, int("4'h9"), int("0x8"));
        assert_eq!(scope.infer_expr_constant(&comparison), Some("1".into()));

        let boolean = binary(
            BinaryOp::And,
            Expr::BoolLiteral(true),
            Expr::Unary {
                op: UnaryOp::Not,
                expr: Box::new(Expr::BoolLiteral(false)),
            },
        );
        assert_eq!(scope.infer_expr_constant(&boolean), Some("true".into()));

        let ternary = Expr::Ternary {
            cond: Box::new(comparison),
            when_true: Box::new(int("7")),
            when_false: Box::new(int("9")),
        };
        assert_eq!(scope.infer_expr_constant(&ternary), Some("7".into()));
    }

    #[test]
    fn typed_scope_keeps_unsafe_constant_folds_unknown() {
        let scope = TypedScope::default();

        let div_by_zero = binary(BinaryOp::Div, int("8"), int("0"));
        assert_eq!(scope.infer_expr_constant(&div_by_zero), None);

        let mod_by_zero = binary(BinaryOp::Mod, int("8"), int("0"));
        assert_eq!(scope.infer_expr_constant(&mod_by_zero), None);

        let overflow = binary(
            BinaryOp::Add,
            int("170141183460469231731687303715884105727"),
            int("1"),
        );
        assert_eq!(scope.infer_expr_constant(&overflow), None);

        let zero_log2 = Expr::Call {
            callee: "log2ceil".into(),
            args: vec![int("0")],
        };
        assert_eq!(scope.infer_expr_constant(&zero_log2), None);

        let width_dependent_bit_not = Expr::Unary {
            op: UnaryOp::BitNot,
            expr: Box::new(int("0")),
        };
        assert_eq!(scope.infer_expr_constant(&width_dependent_bit_not), None);

        let signed_bitwise = binary(BinaryOp::BitAnd, int("8'shff"), int("1"));
        assert_eq!(scope.infer_expr_constant(&signed_bitwise), None);
    }

    #[test]
    fn assignment_compatibility_matrix_covers_current_scalar_policy() {
        use AssignmentCompatibility::{Compatible, Incompatible, Unknown};

        let cases = [
            (Type::Bit, Type::Bit, Compatible),
            (Type::Bit, Type::UInt(1), Compatible),
            (Type::UInt(1), Type::Bit, Compatible),
            (Type::UInt(8), Type::UInt(8), Compatible),
            (Type::UInt(8), Type::UInt(9), Incompatible),
            (Type::Int(8), Type::Int(8), Compatible),
            (Type::Int(8), Type::Int(9), Incompatible),
            (Type::UInt(8), Type::Int(8), Incompatible),
            (Type::Bool, Type::Bool, Compatible),
            (Type::Bool, Type::Bit, Incompatible),
            (Type::Clock, Type::Clock, Compatible),
            (Type::Clock, Type::Reset, Incompatible),
            (Type::Reset, Type::Reset, Compatible),
            (
                Type::Custom("State".into()),
                Type::Custom("State".into()),
                Unknown,
            ),
            (
                Type::Raw("u8[2]".into()),
                Type::Raw("u8[2]".into()),
                Unknown,
            ),
        ];

        for (target, source, expected) in cases {
            assert_eq!(
                assignment_compatibility(&target, &source),
                expected,
                "assignment compatibility mismatch for {} <- {}",
                type_label(&target),
                type_label(&source)
            );
            assert_eq!(
                assignment_compatibility(&target, &source).known_bool(),
                match expected {
                    Compatible => Some(true),
                    Incompatible => Some(false),
                    Unknown => None,
                }
            );
            assert_eq!(
                assignment_compatibility(&target, &source).label(),
                match expected {
                    Compatible => "compatible",
                    Incompatible => "incompatible",
                    Unknown => "unknown",
                }
            );
        }

        assert!(assignment_compatible(
            &Type::Custom("State".into()),
            &Type::Custom("State".into())
        ));
        assert!(!assignment_compatible(
            &Type::Custom("State".into()),
            &Type::Custom("Mode".into())
        ));
    }

    #[test]
    fn parses_based_and_signed_integer_literals() {
        let hex = parse_int_literal("8'hff").expect("hex literal should parse");
        assert_eq!(hex.magnitude, 255);
        assert_eq!(hex.width, Some(8));
        assert!(!hex.signed);
        assert_eq!(hex.unsigned_value(), Some(255));
        assert_eq!(int_literal_width("8'hff"), 8);

        let binary = parse_int_literal("4'b1010").expect("binary literal should parse");
        assert_eq!(binary.magnitude, 10);
        assert_eq!(binary.width, Some(4));
        assert_eq!(binary.unsigned_value(), Some(10));

        let signed_negative = parse_int_literal("8'shff").expect("signed literal should parse");
        assert!(signed_negative.signed);
        assert_eq!(signed_negative.signed_value(), Some(-1));
        assert_eq!(int_literal_width("8'shff"), 8);

        let signed_min = parse_int_literal("8'sh80").expect("signed min literal should parse");
        assert_eq!(signed_min.signed_value(), Some(-128));
    }

    #[test]
    fn rejects_malformed_or_width_overflow_integer_literals() {
        assert!(parse_int_literal("0'b0").is_none());
        assert!(parse_int_literal("4'b10000").is_none());
        assert!(parse_int_literal("4'hff").is_none());
        assert!(parse_int_literal("8'q7").is_none());
    }
}
