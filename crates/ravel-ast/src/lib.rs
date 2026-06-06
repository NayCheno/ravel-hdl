use ravel_span::Span;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Direction {
    Input,
    Output,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Type {
    Bit,
    Bool,
    Clock,
    Reset,
    UInt(u32),
    Int(u32),
    Custom(String),
    Raw(String),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Expr {
    Ident(String),
    IntLiteral(String),
    BoolLiteral(bool),
    Unary {
        op: UnaryOp,
        expr: Box<Expr>,
    },
    Binary {
        op: BinaryOp,
        lhs: Box<Expr>,
        rhs: Box<Expr>,
    },
    Ternary {
        cond: Box<Expr>,
        when_true: Box<Expr>,
        when_false: Box<Expr>,
    },
    FieldAccess {
        base: Box<Expr>,
        field: String,
    },
    MethodCall {
        receiver: Box<Expr>,
        method: String,
        args: Vec<Expr>,
    },
    Call {
        callee: String,
        args: Vec<Expr>,
    },
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum TargetRef {
    Ident(String),
    FieldAccess { base: Box<TargetRef>, field: String },
}

impl Expr {
    pub fn identifier_refs(&self) -> Vec<&str> {
        let mut refs = Vec::new();
        self.collect_identifier_refs(&mut refs);
        refs
    }

    fn collect_identifier_refs<'a>(&'a self, refs: &mut Vec<&'a str>) {
        match self {
            Expr::Ident(name) => refs.push(name.as_str()),
            Expr::IntLiteral(_) | Expr::BoolLiteral(_) => {}
            Expr::Unary { expr, .. } => expr.collect_identifier_refs(refs),
            Expr::Binary { lhs, rhs, .. } => {
                lhs.collect_identifier_refs(refs);
                rhs.collect_identifier_refs(refs);
            }
            Expr::Ternary {
                cond,
                when_true,
                when_false,
            } => {
                cond.collect_identifier_refs(refs);
                when_true.collect_identifier_refs(refs);
                when_false.collect_identifier_refs(refs);
            }
            Expr::FieldAccess { base, .. } => base.collect_identifier_refs(refs),
            Expr::MethodCall { receiver, args, .. } => {
                receiver.collect_identifier_refs(refs);
                for arg in args {
                    arg.collect_identifier_refs(refs);
                }
            }
            Expr::Call { args, .. } => {
                for arg in args {
                    arg.collect_identifier_refs(refs);
                }
            }
        }
    }
}

impl TargetRef {
    pub fn label(&self) -> String {
        match self {
            TargetRef::Ident(name) => name.clone(),
            TargetRef::FieldAccess { base, field } => format!("{}.{field}", base.label()),
        }
    }

    pub fn has_field_access(&self) -> bool {
        matches!(self, TargetRef::FieldAccess { .. })
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum UnaryOp {
    Not,
    BitNot,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum BinaryOp {
    Add,
    Sub,
    Mul,
    Div,
    Mod,
    Shl,
    Shr,
    BitAnd,
    BitOr,
    BitXor,
    Eq,
    NotEq,
    Lt,
    Le,
    Gt,
    Ge,
    And,
    Or,
}

impl Type {
    pub fn parse(raw: &str) -> Self {
        let raw = raw.trim();
        match raw {
            "bit" => Self::Bit,
            "bool" => Self::Bool,
            "clock" => Self::Clock,
            "reset" => Self::Reset,
            _ if raw.starts_with('u') && raw[1..].chars().all(|c| c.is_ascii_digit()) => {
                Self::UInt(raw[1..].parse().unwrap_or(0))
            }
            _ if raw.starts_with('i') && raw[1..].chars().all(|c| c.is_ascii_digit()) => {
                Self::Int(raw[1..].parse().unwrap_or(0))
            }
            _ if raw.chars().all(|c| c.is_ascii_alphanumeric() || c == '_') => {
                Self::Custom(raw.to_string())
            }
            _ => Self::Raw(raw.to_string()),
        }
    }

    pub fn sv_range(&self) -> Option<String> {
        match self {
            Type::UInt(w) | Type::Int(w) if *w > 1 => Some(format!("[{}:0]", w - 1)),
            _ => None,
        }
    }

    pub fn is_signed(&self) -> bool {
        matches!(self, Type::Int(_))
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Port {
    pub name: String,
    pub direction: Direction,
    pub ty: Type,
    #[serde(skip)]
    pub type_param_refs: Vec<String>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct StreamPort {
    pub name: String,
    pub direction: Direction,
    pub payload_ty: Type,
    #[serde(skip)]
    pub payload_type_param_refs: Vec<String>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct EnumVariant {
    pub name: String,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct EnumDecl {
    pub name: String,
    pub variants: Vec<EnumVariant>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ParamDecl {
    pub name: String,
    pub ty: Type,
    pub value: String,
    #[serde(skip)]
    pub value_expr: Option<Expr>,
    #[serde(skip)]
    pub const_value: Option<u32>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Reg {
    pub name: String,
    pub ty: Type,
    #[serde(skip)]
    pub type_param_refs: Vec<String>,
    pub reset: String,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Wire {
    pub name: String,
    pub ty: Type,
    #[serde(skip)]
    pub type_param_refs: Vec<String>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryDecl {
    pub name: String,
    pub elem_ty: Type,
    #[serde(skip)]
    pub elem_type_param_refs: Vec<String>,
    pub depth: u32,
    #[serde(skip)]
    pub depth_param_ref: Option<String>,
    pub read_latency: u32,
    pub ports: u32,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InstanceParamOverride {
    pub name: String,
    pub value: String,
    #[serde(skip)]
    pub value_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InstanceConnection {
    pub port: String,
    pub signal: String,
    #[serde(skip)]
    pub signal_target: Option<TargetRef>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModuleInstance {
    pub name: String,
    pub module: String,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub param_overrides: Vec<InstanceParamOverride>,
    pub connections: Vec<InstanceConnection>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Drive {
    pub lhs: String,
    #[serde(skip)]
    pub lhs_target: Option<TargetRef>,
    pub rhs: String,
    #[serde(skip)]
    pub rhs_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CombAssign {
    pub lhs: String,
    #[serde(skip)]
    pub lhs_target: Option<TargetRef>,
    pub rhs: String,
    #[serde(skip)]
    pub rhs_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SeqAssign {
    pub lhs: String,
    #[serde(skip)]
    pub lhs_target: Option<TargetRef>,
    pub rhs: String,
    #[serde(skip)]
    pub rhs_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryWrite {
    pub memory: String,
    pub addr: String,
    #[serde(skip)]
    pub addr_expr: Option<Expr>,
    pub data: String,
    #[serde(skip)]
    pub data_expr: Option<Expr>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub enable: Option<String>,
    #[serde(skip)]
    pub enable_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct MemoryRead {
    pub memory: String,
    pub addr: String,
    #[serde(skip)]
    pub addr_expr: Option<Expr>,
    pub target_reg: String,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SeqWhen {
    pub condition: String,
    #[serde(skip)]
    pub condition_expr: Option<Expr>,
    #[serde(default, skip_serializing_if = "is_false")]
    pub has_else: bool,
    pub assigns: Vec<SeqAssign>,
    #[serde(default)]
    pub memory_writes: Vec<MemoryWrite>,
    #[serde(default)]
    pub memory_reads: Vec<MemoryRead>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub whens: Vec<SeqWhen>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub else_assigns: Vec<SeqAssign>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub else_memory_writes: Vec<MemoryWrite>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub else_memory_reads: Vec<MemoryRead>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub else_whens: Vec<SeqWhen>,
    pub span: Span,
}

fn is_false(value: &bool) -> bool {
    !*value
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SeqMatchArm {
    pub label: String,
    #[serde(default, skip_serializing_if = "is_false")]
    pub is_default: bool,
    pub assigns: Vec<SeqAssign>,
    #[serde(default)]
    pub memory_writes: Vec<MemoryWrite>,
    #[serde(default)]
    pub memory_reads: Vec<MemoryRead>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub whens: Vec<SeqWhen>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SeqMatch {
    pub subject: String,
    #[serde(skip)]
    pub subject_expr: Option<Expr>,
    pub arms: Vec<SeqMatchArm>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SeqBlock {
    pub clock: String,
    pub reset: String,
    pub assigns: Vec<SeqAssign>,
    #[serde(default)]
    pub memory_writes: Vec<MemoryWrite>,
    #[serde(default)]
    pub memory_reads: Vec<MemoryRead>,
    #[serde(default)]
    pub whens: Vec<SeqWhen>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub matches: Vec<SeqMatch>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CombBlock {
    pub assigns: Vec<CombAssign>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Assertion {
    pub property: String,
    #[serde(skip)]
    pub property_expr: Option<Expr>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Module {
    pub name: String,
    pub ports: Vec<Port>,
    pub streams: Vec<StreamPort>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub enums: Vec<EnumDecl>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub params: Vec<ParamDecl>,
    pub regs: Vec<Reg>,
    pub wires: Vec<Wire>,
    #[serde(default)]
    pub memories: Vec<MemoryDecl>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub instances: Vec<ModuleInstance>,
    pub combs: Vec<CombBlock>,
    pub seqs: Vec<SeqBlock>,
    pub drives: Vec<Drive>,
    pub assertions: Vec<Assertion>,
    pub span: Span,
}

impl Module {
    pub fn new(name: impl Into<String>, span: Span) -> Self {
        Self {
            name: name.into(),
            ports: Vec::new(),
            streams: Vec::new(),
            enums: Vec::new(),
            params: Vec::new(),
            regs: Vec::new(),
            wires: Vec::new(),
            memories: Vec::new(),
            instances: Vec::new(),
            combs: Vec::new(),
            seqs: Vec::new(),
            drives: Vec::new(),
            assertions: Vec::new(),
            span,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn boxed(expr: Expr) -> Box<Expr> {
        Box::new(expr)
    }

    fn boxed_target(target: TargetRef) -> Box<TargetRef> {
        Box::new(target)
    }

    #[test]
    fn expression_identifier_refs_skip_literals_and_callees() {
        let expr = Expr::Ternary {
            cond: boxed(Expr::Ident("overflow".to_string())),
            when_true: boxed(Expr::IntLiteral("255".to_string())),
            when_false: boxed(Expr::Call {
                callee: "trunc".to_string(),
                args: vec![
                    Expr::FieldAccess {
                        base: boxed(Expr::Ident("stream".to_string())),
                        field: "data".to_string(),
                    },
                    Expr::MethodCall {
                        receiver: boxed(Expr::Ident("ram".to_string())),
                        method: "read".to_string(),
                        args: vec![Expr::Ident("addr".to_string())],
                    },
                    Expr::Binary {
                        op: BinaryOp::Add,
                        lhs: boxed(Expr::Ident("sum".to_string())),
                        rhs: boxed(Expr::Ident("carry".to_string())),
                    },
                    Expr::IntLiteral("8".to_string()),
                ],
            }),
        };

        assert_eq!(
            expr.identifier_refs(),
            vec!["overflow", "stream", "ram", "addr", "sum", "carry"]
        );
    }

    #[test]
    fn target_ref_labels_field_paths() {
        let target = TargetRef::FieldAccess {
            base: boxed_target(TargetRef::FieldAccess {
                base: boxed_target(TargetRef::Ident("out".to_string())),
                field: "payload".to_string(),
            }),
            field: "valid".to_string(),
        };

        assert_eq!(target.label(), "out.payload.valid");
        assert!(target.has_field_access());
        assert!(!TargetRef::Ident("out".to_string()).has_field_access());
    }
}
