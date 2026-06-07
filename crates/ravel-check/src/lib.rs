use std::collections::{HashMap, HashSet};

use ravel_ast::{
    BinaryOp, Direction, EnumDecl, Expr, Module, ModuleInstance, TargetRef, Type, UnaryOp,
};
use ravel_diagnostics::Diagnostic;
use ravel_span::Span;

mod assignment_ownership;
mod expr_type;
mod ready_valid_protocol;
mod symbol_table;
mod sync_memory_policy;
use assignment_ownership::OwnerSet;
use expr_type::{type_family, type_family_width, TypeFamily};
use symbol_table::is_rhs_builtin;

use ready_valid_protocol::{
    fields as ready_valid_fields, fire_stream as ready_valid_fire_stream,
    is_fire_field as is_ready_valid_fire_field, module_owned_fields as module_owned_stream_fields,
};

#[derive(Clone, Debug, PartialEq, Eq)]
enum SymbolKind {
    Input,
    Output,
    Wire,
    Reg,
    Param,
    Memory,
    StreamField { direction: Direction },
}

#[derive(Clone, Debug)]
struct Symbol {
    kind: SymbolKind,
    ty: Type,
    span: Span,
}

#[derive(Clone, Debug)]
struct MemoryInfo {
    elem_ty: Type,
    depth: u32,
    ports: u32,
}

#[derive(Clone, Debug)]
struct EnumInfo {
    span: Span,
    variants: HashMap<String, Span>,
    variant_order: Vec<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum EndpointKind {
    Port,
    Stream,
    Wire,
    Reg,
}

#[derive(Clone, Debug)]
struct Endpoint {
    kind: EndpointKind,
    direction: Option<Direction>,
    ty: Type,
}

#[derive(Clone, Debug)]
struct ParamInfo {
    ty: Type,
    span: Span,
}

#[derive(Clone, Debug)]
struct ModuleSignature {
    span: Span,
    params: HashMap<String, ParamInfo>,
    endpoints: HashMap<String, Endpoint>,
    endpoint_order: Vec<String>,
}

pub fn check_module(module: &Module) -> Vec<Diagnostic> {
    check_module_with_external_drivers(module, &HashMap::new())
}

fn check_module_with_external_drivers(
    module: &Module,
    external_drivers: &HashMap<String, Span>,
) -> Vec<Diagnostic> {
    let mut cx = Checker {
        symbols: HashMap::new(),
        stream_names: HashSet::new(),
        params: HashMap::new(),
        memories: HashMap::new(),
        enum_types: HashMap::new(),
        typed: ravel_ir::TypedScope::from_module(module),
        external_drivers: external_drivers.clone(),
        diagnostics: Vec::new(),
    };
    cx.collect_symbols(module);
    cx.check_seq_matches(module);
    cx.check_seq_blocks(module);
    cx.check_comb_blocks(module);
    cx.check_drives(module);
    cx.check_ready_valid_ready_cycles(module);
    cx.check_wire_driver_coverage(module);
    cx.check_ready_valid_registered_holds(module);
    cx.check_fifo_structural_policy(module);
    cx.check_rhs_references(module);
    cx.check_assertions(module);
    cx.check_assignment_expression_widths(module);
    cx.check_seq_when_conditions(module);
    cx.check_memory_operations(module);
    cx.check_clock_reset(module);
    cx.diagnostics
}

pub fn check_compile_unit(modules: &[Module]) -> Vec<Diagnostic> {
    let mut cx = CompileUnitChecker::new(modules);
    cx.collect_module_signatures();
    let external_drivers = cx.instance_output_drivers();

    let mut diagnostics = Vec::new();
    for module in modules {
        let empty = HashMap::new();
        let module_external_drivers = external_drivers.get(&module.name).unwrap_or(&empty);
        diagnostics.extend(check_module_with_external_drivers(
            module,
            module_external_drivers,
        ));
    }

    cx.check_instances();
    diagnostics.extend(cx.diagnostics);
    diagnostics
}

struct CompileUnitChecker<'a> {
    modules: &'a [Module],
    signatures: HashMap<String, ModuleSignature>,
    diagnostics: Vec<Diagnostic>,
}

impl<'a> CompileUnitChecker<'a> {
    fn new(modules: &'a [Module]) -> Self {
        Self {
            modules,
            signatures: HashMap::new(),
            diagnostics: Vec::new(),
        }
    }

    fn collect_module_signatures(&mut self) {
        for module in self.modules {
            if let Some(previous_line) = self
                .signatures
                .get(&module.name)
                .map(|previous| previous.span.line)
            {
                self.error(
                    "RVL0901",
                    format!("duplicate module declaration `{}`", module.name),
                    Some(module.span.clone()),
                )
                .with_hint(format!(
                    "First module declaration appears near line {}.",
                    previous_line
                ));
                continue;
            }
            self.signatures
                .insert(module.name.clone(), module_signature(module));
        }
    }

    fn instance_output_drivers(&self) -> HashMap<String, HashMap<String, Span>> {
        let mut drivers: HashMap<String, HashMap<String, Span>> = HashMap::new();

        for module in self.modules {
            let Some(child_parent_signature) = self.signatures.get(&module.name) else {
                continue;
            };
            for instance in &module.instances {
                let Some(child_signature) = self.signatures.get(&instance.module) else {
                    continue;
                };
                for connection in &instance.connections {
                    let Some(child_endpoint) = child_signature.endpoints.get(&connection.port)
                    else {
                        continue;
                    };
                    let Some(parent_endpoint) =
                        child_parent_signature.endpoints.get(&connection.signal)
                    else {
                        continue;
                    };
                    match (child_endpoint.kind, parent_endpoint.kind) {
                        (EndpointKind::Port, EndpointKind::Port | EndpointKind::Wire)
                            if matches!(child_endpoint.direction, Some(Direction::Output)) =>
                        {
                            drivers
                                .entry(module.name.clone())
                                .or_default()
                                .entry(connection.signal.clone())
                                .or_insert_with(|| connection.span.clone());
                        }
                        (EndpointKind::Stream, EndpointKind::Stream) => {
                            let child_stream = self
                                .signatures
                                .get(&instance.module)
                                .and_then(|_| {
                                    self.modules
                                        .iter()
                                        .find(|known| known.name == instance.module)
                                })
                                .and_then(|known| {
                                    known
                                        .streams
                                        .iter()
                                        .find(|stream| stream.name == connection.port)
                                });
                            let parent_stream = module
                                .streams
                                .iter()
                                .find(|stream| stream.name == connection.signal);
                            if let (Some(child_stream), Some(parent_stream)) =
                                (child_stream, parent_stream)
                            {
                                let parent_fields: HashSet<String> =
                                    module_owned_stream_fields(parent_stream)
                                        .into_iter()
                                        .collect();
                                for (field, field_direction, _) in ready_valid_fields(
                                    child_stream.direction,
                                    &child_stream.payload_ty,
                                ) {
                                    if !matches!(field_direction, Direction::Output) {
                                        continue;
                                    }
                                    let parent_field = format!("{}.{}", connection.signal, field);
                                    if !parent_fields.contains(&parent_field) {
                                        continue;
                                    }
                                    drivers
                                        .entry(module.name.clone())
                                        .or_default()
                                        .entry(parent_field)
                                        .or_insert_with(|| connection.span.clone());
                                }
                            }
                        }
                        _ => {}
                    }
                }
            }
        }

        drivers
    }

    fn check_instances(&mut self) {
        for module in self.modules {
            self.check_module_instances(module);
        }
    }

    fn check_module_instances(&mut self, module: &Module) {
        let Some(parent_signature) = self.signatures.get(&module.name).cloned() else {
            return;
        };
        let mut instance_names: HashMap<String, Span> = HashMap::new();

        for instance in &module.instances {
            if let Some(previous) = instance_names.get(&instance.name) {
                self.error(
                    "RVL0912",
                    format!("duplicate instance name `{}`", instance.name),
                    Some(instance.span.clone()),
                )
                .with_hint(format!(
                    "First instance with this name appears near line {}.",
                    previous.line
                ));
            } else if parent_signature.endpoints.contains_key(&instance.name) {
                self.error(
                    "RVL0912",
                    format!("instance `{}` conflicts with a local signal", instance.name),
                    Some(instance.span.clone()),
                )
                .with_hint("Choose an instance name that does not shadow a port, stream, wire, or register.");
            } else {
                instance_names.insert(instance.name.clone(), instance.span.clone());
            }

            let Some(child_signature) = self.signatures.get(&instance.module).cloned() else {
                self.error(
                    "RVL0902",
                    format!(
                        "instance `{}` references unknown module `{}`",
                        instance.name, instance.module
                    ),
                    Some(instance.span.clone()),
                )
                .with_hint(
                    "Declare the child module in the same compile unit before checking hierarchy.",
                );
                continue;
            };

            self.check_instance_params(instance, &child_signature);
            self.check_instance_connections(instance, &parent_signature, &child_signature);
        }
    }

    fn check_instance_params(
        &mut self,
        instance: &ModuleInstance,
        child_signature: &ModuleSignature,
    ) {
        let mut seen: HashMap<String, Span> = HashMap::new();
        for param in &instance.param_overrides {
            if let Some(previous) = seen.get(&param.name) {
                self.error(
                    "RVL0910",
                    format!(
                        "instance `{}` overrides parameter `{}` more than once",
                        instance.name, param.name
                    ),
                    Some(param.span.clone()),
                )
                .with_hint(format!(
                    "First override for this parameter appears near line {}.",
                    previous.line
                ));
                continue;
            }
            seen.insert(param.name.clone(), param.span.clone());

            let Some(child_param) = child_signature.params.get(&param.name) else {
                self.error(
                    "RVL0908",
                    format!(
                        "module `{}` has no parameter `{}`",
                        instance.module, param.name
                    ),
                    Some(param.span.clone()),
                )
                .with_hint("Override only parameters declared by the child module.");
                continue;
            };

            if !param_override_value_matches(&param.value_expr, &param.value, &child_param.ty) {
                self.error(
                    "RVL0909",
                    format!(
                        "parameter override `{}` value `{}` does not match child type {}",
                        param.name,
                        param.value,
                        type_label(&child_param.ty)
                    ),
                    Some(param.span.clone()),
                )
                .with_hint(format!(
                    "Use a value compatible with parameter `{}` declared near line {}.",
                    param.name, child_param.span.line
                ));
            }
        }
    }

    fn check_instance_connections(
        &mut self,
        instance: &ModuleInstance,
        parent_signature: &ModuleSignature,
        child_signature: &ModuleSignature,
    ) {
        let mut seen: HashMap<String, Span> = HashMap::new();

        for connection in &instance.connections {
            if let Some(previous) = seen.get(&connection.port) {
                self.error(
                    "RVL0911",
                    format!(
                        "instance `{}` connects `{}` more than once",
                        instance.name, connection.port
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint(format!(
                    "First connection for this child endpoint appears near line {}.",
                    previous.line
                ));
                continue;
            }
            seen.insert(connection.port.clone(), connection.span.clone());

            let Some(child_endpoint) = child_signature.endpoints.get(&connection.port) else {
                self.error(
                    "RVL0904",
                    format!(
                        "module `{}` has no port or stream `{}`",
                        instance.module, connection.port
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint("Connect only named ports or streams declared by the child module.");
                continue;
            };
            if !is_child_connectable_endpoint(child_endpoint.kind) {
                self.error(
                    "RVL0904",
                    format!(
                        "module `{}` has no port or stream `{}`",
                        instance.module, connection.port
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint("Connect only named ports or streams declared by the child module.");
                continue;
            }

            let Some(parent_endpoint) = parent_signature.endpoints.get(&connection.signal) else {
                self.error(
                    "RVL0905",
                    format!(
                        "instance `{}` connects `{}` to unknown parent signal `{}`",
                        instance.name, connection.port, connection.signal
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint("Declare the parent-side signal, stream, wire, or register before connecting it.");
                continue;
            };

            if !connection_shapes_compatible(child_endpoint, parent_endpoint)
                || !same_connection_type(&child_endpoint.ty, &parent_endpoint.ty)
            {
                self.error(
                    "RVL0907",
                    format!(
                        "instance `{}` connection `{}` type mismatch: child expects {}, parent has {}",
                        instance.name,
                        connection.port,
                        endpoint_type_label(child_endpoint),
                        endpoint_type_label(parent_endpoint)
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint("Connect endpoints with the same shape and type.");
                continue;
            }

            if !directions_compatible(child_endpoint, parent_endpoint) {
                self.error(
                    "RVL0906",
                    format!(
                        "instance `{}` connection `{}` has incompatible directions",
                        instance.name, connection.port
                    ),
                    Some(connection.span.clone()),
                )
                .with_hint(format!(
                    "Child {} connects to parent {}; use matching boundary direction or an internal wire.",
                    endpoint_direction_label(child_endpoint),
                    endpoint_direction_label(parent_endpoint)
                ));
            }
        }

        for endpoint_name in &child_signature.endpoint_order {
            let endpoint = child_signature
                .endpoints
                .get(endpoint_name)
                .expect("endpoint order entries exist");
            if !is_child_connectable_endpoint(endpoint.kind) || seen.contains_key(endpoint_name) {
                continue;
            }
            self.error(
                "RVL0903",
                format!(
                    "instance `{}` is missing connection for child {} `{}`",
                    instance.name,
                    endpoint_kind_label(endpoint.kind),
                    endpoint_name
                ),
                Some(instance.span.clone()),
            )
            .with_hint(format!(
                "Add `connect {} = <parent_signal>;` inside the instance block.",
                endpoint_name
            ));
        }
    }

    fn error(
        &mut self,
        code: impl Into<String>,
        message: impl Into<String>,
        span: Option<Span>,
    ) -> &mut Diagnostic {
        self.diagnostics
            .push(Diagnostic::error(code, message, span));
        self.diagnostics.last_mut().expect("diagnostic was pushed")
    }
}

fn module_signature(module: &Module) -> ModuleSignature {
    let mut signature = ModuleSignature {
        span: module.span.clone(),
        params: HashMap::new(),
        endpoints: HashMap::new(),
        endpoint_order: Vec::new(),
    };

    for param in &module.params {
        signature.params.insert(
            param.name.clone(),
            ParamInfo {
                ty: param.ty.clone(),
                span: param.span.clone(),
            },
        );
    }

    for port in &module.ports {
        signature.insert_endpoint(
            port.name.clone(),
            Endpoint {
                kind: EndpointKind::Port,
                direction: Some(port.direction),
                ty: port.ty.clone(),
            },
        );
    }

    for stream in &module.streams {
        signature.insert_endpoint(
            stream.name.clone(),
            Endpoint {
                kind: EndpointKind::Stream,
                direction: Some(stream.direction),
                ty: stream.payload_ty.clone(),
            },
        );
    }

    for wire in &module.wires {
        signature.insert_endpoint(
            wire.name.clone(),
            Endpoint {
                kind: EndpointKind::Wire,
                direction: None,
                ty: wire.ty.clone(),
            },
        );
    }

    for reg in &module.regs {
        signature.insert_endpoint(
            reg.name.clone(),
            Endpoint {
                kind: EndpointKind::Reg,
                direction: None,
                ty: reg.ty.clone(),
            },
        );
    }

    signature
}

impl ModuleSignature {
    fn insert_endpoint(&mut self, name: String, endpoint: Endpoint) {
        if self.endpoints.contains_key(&name) {
            return;
        }
        self.endpoint_order.push(name.clone());
        self.endpoints.insert(name, endpoint);
    }
}

fn param_override_value_matches(expr: &Option<Expr>, raw: &str, ty: &Type) -> bool {
    match (expr, ty) {
        (Some(Expr::IntLiteral(value)), Type::Bit) => int_literal_fits_unsigned_width(value, 1),
        (Some(Expr::IntLiteral(value)), Type::UInt(width)) => {
            int_literal_fits_unsigned_width(value, *width)
        }
        (Some(Expr::IntLiteral(value)), Type::Int(width)) => {
            int_literal_fits_signed_width(value, *width)
        }
        (Some(Expr::BoolLiteral(_)), Type::Bool) => true,
        (Some(Expr::BoolLiteral(_)), _) => false,
        _ if raw.trim().is_empty() => false,
        _ => true,
    }
}

fn same_connection_type(child: &Type, parent: &Type) -> bool {
    child == parent
}

fn connection_shapes_compatible(child: &Endpoint, parent: &Endpoint) -> bool {
    match child.kind {
        EndpointKind::Port => matches!(
            parent.kind,
            EndpointKind::Port | EndpointKind::Wire | EndpointKind::Reg
        ),
        EndpointKind::Stream => matches!(parent.kind, EndpointKind::Stream),
        EndpointKind::Wire | EndpointKind::Reg => false,
    }
}

fn directions_compatible(child: &Endpoint, parent: &Endpoint) -> bool {
    match child.direction {
        Some(Direction::Input) => match parent.direction {
            Some(Direction::Input) | None => true,
            Some(Direction::Output) => false,
        },
        Some(Direction::Output) => match parent.direction {
            Some(Direction::Output) => true,
            None => matches!(parent.kind, EndpointKind::Wire),
            Some(Direction::Input) => false,
        },
        None => true,
    }
}

fn endpoint_type_label(endpoint: &Endpoint) -> String {
    match endpoint.kind {
        EndpointKind::Stream => format!("ready_valid<{}>", type_label(&endpoint.ty)),
        _ => type_label(&endpoint.ty),
    }
}

fn endpoint_direction_label(endpoint: &Endpoint) -> String {
    match endpoint.direction {
        Some(Direction::Input) => format!("input {}", endpoint_kind_label(endpoint.kind)),
        Some(Direction::Output) => format!("output {}", endpoint_kind_label(endpoint.kind)),
        None => format!("internal {}", endpoint_kind_label(endpoint.kind)),
    }
}

fn endpoint_kind_label(kind: EndpointKind) -> &'static str {
    match kind {
        EndpointKind::Port => "port",
        EndpointKind::Stream => "stream",
        EndpointKind::Wire => "wire",
        EndpointKind::Reg => "register",
    }
}

fn is_child_connectable_endpoint(kind: EndpointKind) -> bool {
    matches!(kind, EndpointKind::Port | EndpointKind::Stream)
}

struct Checker {
    symbols: HashMap<String, Symbol>,
    stream_names: HashSet<String>,
    params: HashMap<String, String>,
    memories: HashMap<String, MemoryInfo>,
    enum_types: HashMap<String, EnumInfo>,
    typed: ravel_ir::TypedScope,
    external_drivers: HashMap<String, Span>,
    diagnostics: Vec<Diagnostic>,
}

impl Checker {
    fn collect_symbols(&mut self, module: &Module) {
        self.collect_enums(module);

        for param in &module.params {
            self.params.insert(
                param.name.clone(),
                param
                    .const_value
                    .map(|value| value.to_string())
                    .unwrap_or_else(|| param.value.clone()),
            );
            self.define(
                param.name.clone(),
                Symbol {
                    kind: SymbolKind::Param,
                    ty: param.ty.clone(),
                    span: param.span.clone(),
                },
            );
        }

        for port in &module.ports {
            let kind = match port.direction {
                Direction::Input => SymbolKind::Input,
                Direction::Output => SymbolKind::Output,
            };
            self.define(
                port.name.clone(),
                Symbol {
                    kind,
                    ty: port.ty.clone(),
                    span: port.span.clone(),
                },
            );
        }

        for stream in &module.streams {
            if self.symbols.contains_key(&stream.name) || self.stream_names.contains(&stream.name) {
                self.error(
                    "RVL0101",
                    format!("duplicate declaration of `{}`", stream.name),
                    Some(stream.span.clone()),
                );
                continue;
            }
            self.stream_names.insert(stream.name.clone());

            for (field, direction, ty) in ready_valid_fields(stream.direction, &stream.payload_ty) {
                self.define(
                    format!("{}.{}", stream.name, field),
                    Symbol {
                        kind: SymbolKind::StreamField { direction },
                        ty,
                        span: stream.span.clone(),
                    },
                );
            }
        }

        for wire in &module.wires {
            self.define(
                wire.name.clone(),
                Symbol {
                    kind: SymbolKind::Wire,
                    ty: wire.ty.clone(),
                    span: wire.span.clone(),
                },
            );
        }

        for memory in &module.memories {
            if self.stream_names.contains(&memory.name) {
                self.error(
                    "RVL0101",
                    format!("duplicate declaration of `{}`", memory.name),
                    Some(memory.span.clone()),
                );
                continue;
            }
            self.check_memory_decl(memory);
            self.define(
                memory.name.clone(),
                Symbol {
                    kind: SymbolKind::Memory,
                    ty: memory.elem_ty.clone(),
                    span: memory.span.clone(),
                },
            );
            self.memories.insert(
                memory.name.clone(),
                MemoryInfo {
                    elem_ty: memory.elem_ty.clone(),
                    depth: memory.depth,
                    ports: memory.ports,
                },
            );
        }

        for reg in &module.regs {
            if reg.reset.trim().is_empty() {
                self.error(
                    "RVL0102",
                    format!("register `{}` must have an explicit reset value", reg.name),
                    Some(reg.span.clone()),
                )
                .with_hint("Use `reg name: type reset value;`.");
            }
            self.check_reset_literal_fit(&reg.name, &reg.ty, &reg.reset, &reg.span);
            self.check_reg_enum_reset(reg);
            self.define(
                reg.name.clone(),
                Symbol {
                    kind: SymbolKind::Reg,
                    ty: reg.ty.clone(),
                    span: reg.span.clone(),
                },
            );
        }
    }

    fn collect_enums(&mut self, module: &Module) {
        for enum_decl in &module.enums {
            self.define_enum(enum_decl);
        }
    }

    fn define_enum(&mut self, enum_decl: &EnumDecl) {
        if let Some(previous_line) = self
            .enum_types
            .get(&enum_decl.name)
            .map(|previous| previous.span.line)
        {
            self.error(
                "RVL0101",
                format!("duplicate enum declaration of `{}`", enum_decl.name),
                Some(enum_decl.span.clone()),
            )
            .with_hint(format!(
                "First enum declaration appears near line {}.",
                previous_line
            ));
            return;
        }

        let mut variants: HashMap<String, Span> = HashMap::new();
        let mut variant_order = Vec::new();
        for variant in &enum_decl.variants {
            if let Some(previous) = variants.get(&variant.name) {
                self.error(
                    "RVL0101",
                    format!(
                        "duplicate enum variant `{}::{}`",
                        enum_decl.name, variant.name
                    ),
                    Some(variant.span.clone()),
                )
                .with_hint(format!(
                    "First variant appears near line {}.",
                    previous.line
                ));
                continue;
            }
            variants.insert(variant.name.clone(), variant.span.clone());
            variant_order.push(variant.name.clone());
        }

        self.enum_types.insert(
            enum_decl.name.clone(),
            EnumInfo {
                span: enum_decl.span.clone(),
                variants,
                variant_order,
            },
        );
    }

    fn check_reg_enum_reset(&mut self, reg: &ravel_ast::Reg) {
        let Type::Custom(enum_name) = &reg.ty else {
            return;
        };
        let Some(enum_info) = self.enum_types.get(enum_name) else {
            self.error(
                "RVL0103",
                format!(
                    "register `{}` uses unknown enum type `{}`",
                    reg.name, enum_name
                ),
                Some(reg.span.clone()),
            )
            .with_hint(format!(
                "Declare `enum {enum_name} {{ ... }}` before using it as a register type."
            ));
            return;
        };

        let reset = reg.reset.trim();
        if enum_info.variants.contains_key(reset) {
            return;
        }
        let variants = enum_info.variant_order.join(", ");
        self.error(
            "RVL0104",
            format!("reset value `{reset}` is not a variant of enum `{enum_name}`"),
            Some(reg.span.clone()),
        )
        .with_hint(format!("Use one of: {variants}."));
    }

    fn check_memory_decl(&mut self, memory: &ravel_ast::MemoryDecl) {
        if !is_memory_element_type(&memory.elem_ty) {
            self.error(
                "RVL0801",
                format!(
                    "memory `{}` element type {} is not supported",
                    memory.name,
                    type_label(&memory.elem_ty)
                ),
                Some(memory.span.clone()),
            )
            .with_hint("Use `bit`, `uN`, or `iN` for the first sync memory slice.");
        }

        if memory.depth == 0 {
            self.error(
                "RVL0801",
                format!("memory `{}` depth must be greater than zero", memory.name),
                Some(memory.span.clone()),
            )
            .with_hint("Use `sync_mem<T, depth=N, read_latency=1, ports=1>` with N > 0.");
        }

        if !sync_memory_policy::is_supported_read_latency(memory.read_latency) {
            self.error(
                "RVL0801",
                format!(
                    "memory `{}` read_latency={} is not supported",
                    memory.name, memory.read_latency
                ),
                Some(memory.span.clone()),
            )
            .with_hint("The first sync memory slice only supports `read_latency=1`.");
        }

        if !sync_memory_policy::is_supported_port_count(memory.ports) {
            self.error(
                "RVL0801",
                format!(
                    "memory `{}` ports={} is not supported",
                    memory.name, memory.ports
                ),
                Some(memory.span.clone()),
            )
            .with_hint("The current sync memory slice supports `ports=1` or `ports=2`.");
        }
    }

    fn check_reset_literal_fit(&mut self, name: &str, ty: &Type, reset: &str, span: &Span) {
        let value = reset.trim();
        if value.is_empty() || ravel_ir::parse_int_literal(value).is_none() {
            return;
        }
        let Some(fits) = reset_literal_fits_type(value, ty) else {
            return;
        };

        if !fits {
            self.error(
                "RVL0610",
                format!(
                    "integer literal `{value}` does not fit reset value for `{name}` of type {}",
                    type_label(ty)
                ),
                Some(span.clone()),
            )
            .with_hint(
                "Use a literal within the register width or increase the register type width.",
            );
        }
    }

    fn define(&mut self, name: String, symbol: Symbol) {
        if let Some(previous_line) = self.symbols.get(&name).map(|previous| previous.span.line) {
            self.error(
                "RVL0101",
                format!("duplicate declaration of `{}`", name),
                Some(symbol.span.clone()),
            )
            .with_hint(format!(
                "First declaration appears near line {}.",
                previous_line
            ));
        } else {
            self.symbols.insert(name, symbol);
        }
    }

    fn check_seq_blocks(&mut self, module: &Module) {
        let mut globally_assigned = OwnerSet::default();
        for seq in &module.seqs {
            let mut seq_assigned = OwnerSet::default();
            for assign in &seq.assigns {
                if self.check_seq_assign_target_kind(assign) {
                    self.record_seq_owner(
                        &mut seq_assigned,
                        &assign.lhs,
                        &assign.span,
                        "Merge the next-state logic into one assignment.",
                    );
                }
            }

            for read in &seq.memory_reads {
                self.check_seq_memory_read_target_kind(read);
                self.record_seq_owner(
                    &mut seq_assigned,
                    &read.target_reg,
                    &read.span,
                    "Use one assignment or one memory read target per register.",
                );
            }

            for when in &seq.whens {
                let control_assigned = self.collect_seq_when_owners(when);
                self.merge_seq_owners(&mut seq_assigned, &control_assigned);
            }

            for seq_match in &seq.matches {
                let match_assigned = self.collect_seq_match_owners(seq_match, false);
                self.merge_seq_owners(&mut seq_assigned, &match_assigned);
            }

            for (name, span) in seq_assigned.iter() {
                if let Some(previous) = globally_assigned.insert(name.to_string(), span.clone()) {
                    self.error(
                        "RVL0306",
                        format!("register `{name}` is assigned in multiple seq blocks"),
                        Some(span.clone()),
                    )
                    .with_hint(format!(
                        "Previous assignment appears near line {}.",
                        previous.line
                    ));
                }
            }
        }
    }

    fn check_seq_matches(&mut self, module: &Module) {
        for seq in &module.seqs {
            for seq_match in &seq.matches {
                let mut has_structural_error = false;
                if let Some(enum_name) = self.check_seq_match_subject(seq_match) {
                    has_structural_error |= self.check_seq_match_arms(seq_match, &enum_name);
                    has_structural_error |= self.check_seq_match_branch_statements(seq_match);
                    has_structural_error |= self.check_seq_match_branch_ownership(seq_match);
                    has_structural_error |= self.check_seq_match_memory_operations(seq_match);
                } else {
                    has_structural_error = true;
                }

                if has_structural_error {
                    continue;
                }
            }
        }
    }

    fn check_seq_match_subject(&mut self, seq_match: &ravel_ast::SeqMatch) -> Option<String> {
        let Some(symbol) = self.symbols.get(&seq_match.subject).cloned() else {
            self.error(
                "RVL0311",
                format!("match subject `{}` is not declared", seq_match.subject),
                Some(seq_match.span.clone()),
            )
            .with_hint("Match subjects must be declared enum-typed registers.");
            return None;
        };

        if symbol.kind != SymbolKind::Reg {
            self.error(
                "RVL0311",
                format!(
                    "match subject `{}` must be an enum register, got {} of type {}",
                    seq_match.subject,
                    symbol_kind_label(&symbol.kind),
                    type_label(&symbol.ty)
                ),
                Some(seq_match.span.clone()),
            )
            .with_hint("Declare the subject with `reg state: State reset Variant;`.");
            return None;
        }

        let Type::Custom(enum_name) = &symbol.ty else {
            self.error(
                "RVL0311",
                format!(
                    "match subject `{}` must be an enum register, got type {}",
                    seq_match.subject,
                    type_label(&symbol.ty)
                ),
                Some(seq_match.span.clone()),
            )
            .with_hint("Use a register whose type names a declared enum.");
            return None;
        };
        let enum_name = enum_name.clone();

        if self.enum_types.contains_key(&enum_name) {
            Some(enum_name)
        } else {
            self.error(
                "RVL0311",
                format!(
                    "match subject `{}` uses unknown enum type `{}`",
                    seq_match.subject, enum_name
                ),
                Some(seq_match.span.clone()),
            )
            .with_hint(format!(
                "Declare `enum {enum_name} {{ ... }}` before matching on `{}`.",
                seq_match.subject
            ));
            None
        }
    }

    fn check_seq_match_arms(&mut self, seq_match: &ravel_ast::SeqMatch, enum_name: &str) -> bool {
        let mut has_error = false;
        let mut seen_labels: HashMap<String, Span> = HashMap::new();
        let mut seen_default: Option<Span> = None;

        for arm in &seq_match.arms {
            if arm.is_default {
                if let Some(previous) = &seen_default {
                    self.error(
                        "RVL0313",
                        "duplicate match default branch",
                        Some(arm.span.clone()),
                    )
                    .with_hint(format!(
                        "Previous default branch appears near line {}.",
                        previous.line
                    ));
                    has_error = true;
                } else {
                    seen_default = Some(arm.span.clone());
                }
                continue;
            }

            if let Some(previous) = seen_labels.get(&arm.label) {
                self.error(
                    "RVL0313",
                    format!("duplicate match case label `{}`", arm.label),
                    Some(arm.span.clone()),
                )
                .with_hint(format!(
                    "Previous `{}` case appears near line {}.",
                    arm.label, previous.line
                ));
                has_error = true;
                continue;
            }
            seen_labels.insert(arm.label.clone(), arm.span.clone());

            if !self.enum_has_variant(enum_name, &arm.label) {
                let variants = self.enum_variant_list(enum_name);
                self.error(
                    "RVL0312",
                    format!(
                        "match case label `{}` is not a variant of enum `{}`",
                        arm.label, enum_name
                    ),
                    Some(arm.span.clone()),
                )
                .with_hint(format!("Use one of: {variants}; or `default`."));
                has_error = true;
            }
        }

        if !has_error && seen_default.is_none() {
            let missing = self.missing_enum_variants(enum_name, seen_labels.keys());
            if !missing.is_empty() {
                let case_label = if missing.len() == 1 { "case" } else { "cases" };
                self.error(
                    "RVL0314",
                    format!(
                        "sequential `match` on `{}` is not exhaustive; missing {case_label}: {}",
                        seq_match.subject,
                        missing.join(", ")
                    ),
                    Some(seq_match.span.clone()),
                )
                .with_hint("Add the missing case labels or a `default` branch.");
                has_error = true;
            }
        }

        has_error
    }

    fn check_seq_match_branch_statements(&mut self, seq_match: &ravel_ast::SeqMatch) -> bool {
        let before = self.diagnostics.len();
        for arm in &seq_match.arms {
            self.check_seq_match_branch_assignments(&arm.assigns);
            self.check_seq_match_branch_memory_references(&arm.memory_writes, &arm.memory_reads);
            self.check_seq_match_branch_whens(&arm.whens);
        }
        self.diagnostics.len() > before
    }

    fn check_seq_match_branch_whens(&mut self, whens: &[ravel_ast::SeqWhen]) {
        for when in whens {
            self.check_seq_when_condition(when);
            self.check_seq_match_branch_assignments(&when.assigns);
            self.check_seq_match_branch_assignments(&when.else_assigns);
            self.check_seq_match_branch_memory_references(&when.memory_writes, &when.memory_reads);
            self.check_seq_match_branch_memory_references(
                &when.else_memory_writes,
                &when.else_memory_reads,
            );
            self.check_seq_match_branch_whens(&when.whens);
            self.check_seq_match_branch_whens(&when.else_whens);
        }
    }

    fn check_seq_match_branch_assignments(&mut self, assigns: &[ravel_ast::SeqAssign]) {
        for assign in assigns {
            self.check_seq_assign_target_kind(assign);
            self.check_assignment_rhs_symbols(
                &assign.lhs,
                assign.rhs_expr.as_ref(),
                &assign.rhs,
                &assign.span,
            );
            self.check_assignment_expr_constraints(
                &assign.lhs,
                assign.rhs_expr.as_ref(),
                &assign.rhs,
                &assign.span,
            );
        }
    }

    fn check_seq_match_branch_memory_references(
        &mut self,
        writes: &[ravel_ast::MemoryWrite],
        reads: &[ravel_ast::MemoryRead],
    ) {
        for write in writes {
            self.check_rhs_symbols(write.addr_expr.as_ref(), &write.addr, &write.span);
            self.check_rhs_symbols(write.data_expr.as_ref(), &write.data, &write.span);
            if let Some(enable) = &write.enable {
                self.check_rhs_symbols(write.enable_expr.as_ref(), enable, &write.span);
            }
        }
        for read in reads {
            self.check_seq_memory_read_target_kind(read);
            self.check_rhs_symbols(read.addr_expr.as_ref(), &read.addr, &read.span);
        }
    }

    fn check_seq_match_branch_ownership(&mut self, seq_match: &ravel_ast::SeqMatch) -> bool {
        let before = self.diagnostics.len();
        self.collect_seq_match_owners(seq_match, true);
        self.diagnostics.len() > before
    }

    fn check_seq_match_memory_operations(&mut self, seq_match: &ravel_ast::SeqMatch) -> bool {
        let before = self.diagnostics.len();
        self.collect_seq_match_memory_owners(seq_match, true, true);
        self.diagnostics.len() > before
    }

    fn collect_seq_when_owners(&mut self, when: &ravel_ast::SeqWhen) -> OwnerSet {
        let then_assigned =
            self.collect_seq_branch_owners(&when.assigns, &when.memory_reads, &when.whens);
        if !when.has_else {
            return then_assigned;
        }
        let else_assigned = self.collect_seq_branch_owners(
            &when.else_assigns,
            &when.else_memory_reads,
            &when.else_whens,
        );
        mutually_exclusive_union(&then_assigned, &else_assigned)
    }

    fn collect_seq_branch_owners(
        &mut self,
        assigns: &[ravel_ast::SeqAssign],
        reads: &[ravel_ast::MemoryRead],
        whens: &[ravel_ast::SeqWhen],
    ) -> OwnerSet {
        let mut branch_assigned = OwnerSet::default();
        for assign in assigns {
            if self.check_seq_assign_target_kind(assign) {
                self.record_seq_owner(
                    &mut branch_assigned,
                    &assign.lhs,
                    &assign.span,
                    "Merge the next-state logic into one assignment.",
                );
            }
        }
        for read in reads {
            self.check_seq_memory_read_target_kind(read);
            self.record_seq_owner(
                &mut branch_assigned,
                &read.target_reg,
                &read.span,
                "Use one assignment or one memory read target per register.",
            );
        }
        for when in whens {
            let nested_assigned = self.collect_seq_when_owners(when);
            self.merge_seq_owners(&mut branch_assigned, &nested_assigned);
        }
        branch_assigned
    }

    fn collect_seq_match_owners(
        &mut self,
        seq_match: &ravel_ast::SeqMatch,
        report_internal_duplicates: bool,
    ) -> OwnerSet {
        let mut match_assigned = OwnerSet::default();
        for arm in &seq_match.arms {
            let arm_assigned = self.collect_seq_match_branch_owners(
                &arm.assigns,
                &arm.whens,
                report_internal_duplicates,
            );
            match_assigned = mutually_exclusive_union(&match_assigned, &arm_assigned);
        }
        match_assigned
    }

    fn collect_seq_match_when_owners(
        &mut self,
        when: &ravel_ast::SeqWhen,
        report_internal_duplicates: bool,
    ) -> OwnerSet {
        let then_assigned = self.collect_seq_match_branch_owners(
            &when.assigns,
            &when.whens,
            report_internal_duplicates,
        );
        if !when.has_else {
            return then_assigned;
        }
        let else_assigned = self.collect_seq_match_branch_owners(
            &when.else_assigns,
            &when.else_whens,
            report_internal_duplicates,
        );
        mutually_exclusive_union(&then_assigned, &else_assigned)
    }

    fn collect_seq_match_branch_owners(
        &mut self,
        assigns: &[ravel_ast::SeqAssign],
        whens: &[ravel_ast::SeqWhen],
        report_internal_duplicates: bool,
    ) -> OwnerSet {
        let mut branch_assigned = OwnerSet::default();
        for assign in assigns {
            if assign
                .lhs_target
                .as_ref()
                .is_some_and(TargetRef::has_field_access)
            {
                continue;
            }
            if report_internal_duplicates {
                self.record_seq_owner(
                    &mut branch_assigned,
                    &assign.lhs,
                    &assign.span,
                    "Keep one assignment per register in a single match branch.",
                );
            } else {
                branch_assigned.insert(assign.lhs.clone(), assign.span.clone());
            }
        }
        for when in whens {
            let nested_assigned =
                self.collect_seq_match_when_owners(when, report_internal_duplicates);
            if report_internal_duplicates {
                self.merge_seq_owners(&mut branch_assigned, &nested_assigned);
            } else {
                merge_owner_sets_silently(&mut branch_assigned, &nested_assigned);
            }
        }
        branch_assigned
    }

    fn merge_seq_owners(&mut self, seq_assigned: &mut OwnerSet, control_assigned: &OwnerSet) {
        for (name, span) in control_assigned.iter() {
            self.record_seq_owner(
                seq_assigned,
                name,
                span,
                "Merge the next-state logic into one assignment.",
            );
        }
    }

    fn record_seq_owner(&mut self, owners: &mut OwnerSet, target: &str, span: &Span, hint: &str) {
        if owners.insert(target.to_string(), span.clone()).is_some() {
            self.error(
                "RVL0305",
                format!("register `{target}` is assigned more than once in the same seq block"),
                Some(span.clone()),
            )
            .with_hint(hint);
        }
    }

    fn check_seq_assign_target_kind(&mut self, assign: &ravel_ast::SeqAssign) -> bool {
        if self.report_unsupported_field_target(assign.lhs_target.as_ref(), &assign.span) {
            return false;
        }
        match self.symbols.get(&assign.lhs).map(|s| s.kind.clone()) {
            Some(SymbolKind::Reg) => {}
            Some(SymbolKind::Memory) => {
                self.error(
                    "RVL0303",
                    format!("`:=` target `{}` is a memory", assign.lhs),
                    Some(assign.span.clone()),
                )
                .with_hint("Use `write memory[addr] := data when enable;` in `seq`.");
            }
            Some(SymbolKind::StreamField { .. }) => {
                self.error(
                    "RVL0702",
                    format!(
                        "stream field `{}` must be driven at module scope",
                        assign.lhs
                    ),
                    Some(assign.span.clone()),
                )
                .with_hint("Use `drive stream.field = expr;` for ready/valid fields.");
            }
            Some(SymbolKind::Param) => {
                self.error(
                    "RVL0303",
                    format!("`:=` target `{}` is a parameter", assign.lhs),
                    Some(assign.span.clone()),
                )
                .with_hint("Parameters are read-only constants in the current slice.");
            }
            Some(_) => {
                self.error(
                    "RVL0303",
                    format!("`:=` target `{}` is not a register", assign.lhs),
                    Some(assign.span.clone()),
                )
                .with_hint("Use `drive` for outputs/wires, and `:=` only for declared registers.");
            }
            None => {
                self.error(
                    "RVL0304",
                    format!("assignment target `{}` is not declared", assign.lhs),
                    Some(assign.span.clone()),
                )
                .with_hint("Declare the state with `reg name: type reset value;`.");
            }
        }
        true
    }

    fn check_seq_memory_read_target_kind(&mut self, read: &ravel_ast::MemoryRead) {
        match self.symbols.get(&read.target_reg).map(|s| s.kind.clone()) {
            Some(SymbolKind::Reg) => {}
            Some(_) => {
                self.error(
                    "RVL0806",
                    format!("memory read target `{}` is not a register", read.target_reg),
                    Some(read.span.clone()),
                )
                .with_hint("Read sync memory data into a declared `reg`.");
            }
            None => {
                self.error(
                    "RVL0806",
                    format!("memory read target `{}` is not declared", read.target_reg),
                    Some(read.span.clone()),
                )
                .with_hint("Declare the read target with `reg name: type reset value;`.");
            }
        }
    }

    fn check_comb_blocks(&mut self, module: &Module) {
        let mut assigned = HashSet::<String>::new();
        let mut comb_wire_deps = HashMap::<String, Vec<String>>::new();
        let mut comb_wire_spans = HashMap::<String, Span>::new();
        let mut comb_wire_order = Vec::<String>::new();
        for comb in &module.combs {
            for assign in &comb.assigns {
                if self.report_unsupported_field_target(assign.lhs_target.as_ref(), &assign.span) {
                    continue;
                }
                let target_kind = self.symbols.get(&assign.lhs).map(|s| s.kind.clone());
                let is_wire_target = matches!(&target_kind, Some(SymbolKind::Wire));
                match target_kind {
                    Some(SymbolKind::Wire) => {}
                    Some(SymbolKind::Output) => {
                        self.error(
                            "RVL0401",
                            format!("comb assignment target `{}` is an output", assign.lhs),
                            Some(assign.span.clone()),
                        )
                        .with_hint(
                            "In the core profile, assign outputs with `drive output = expr;`.",
                        );
                    }
                    Some(SymbolKind::Reg) => {
                        self.error(
                            "RVL0402",
                            format!("comb assignment target `{}` is a register", assign.lhs),
                            Some(assign.span.clone()),
                        )
                        .with_hint("Registers must be updated in `seq` with `:=`.");
                    }
                    Some(SymbolKind::Memory) => {
                        self.error(
                            "RVL0402",
                            format!("comb assignment target `{}` is a memory", assign.lhs),
                            Some(assign.span.clone()),
                        )
                        .with_hint("Use memory read/write statements inside `seq`.");
                    }
                    Some(SymbolKind::Input) => {
                        self.error(
                            "RVL0403",
                            format!("cannot assign to input `{}`", assign.lhs),
                            Some(assign.span.clone()),
                        );
                    }
                    Some(SymbolKind::Param) => {
                        self.error(
                            "RVL0402",
                            format!("comb assignment target `{}` is a parameter", assign.lhs),
                            Some(assign.span.clone()),
                        )
                        .with_hint("Parameters are read-only constants in the current slice.");
                    }
                    Some(SymbolKind::StreamField { .. }) => {
                        self.error(
                            "RVL0702",
                            format!(
                                "stream field `{}` must be driven at module scope",
                                assign.lhs
                            ),
                            Some(assign.span.clone()),
                        )
                        .with_hint("Use `drive stream.field = expr;` for ready/valid fields.");
                    }
                    None => {
                        self.error(
                            "RVL0404",
                            format!("comb assignment target `{}` is not declared", assign.lhs),
                            Some(assign.span.clone()),
                        )
                        .with_hint("Declare it with `wire name: type;`.");
                    }
                }

                let rhs_refs = assign
                    .rhs_expr
                    .as_ref()
                    .map(Expr::identifier_refs)
                    .unwrap_or_default();

                let has_direct_self_dependency =
                    is_wire_target && rhs_refs.contains(&assign.lhs.as_str());
                if has_direct_self_dependency {
                    self.error(
                        "RVL0406",
                        format!("comb assignment to `{}` depends on itself", assign.lhs),
                        Some(assign.span.clone()),
                    )
                    .with_hint(
                        "Break the combinational cycle by using a separate input/wire or a registered `seq` update.",
                    );
                }

                let is_first_assignment = assigned.insert(assign.lhs.clone());
                if !is_first_assignment {
                    self.error(
                        "RVL0405",
                        format!("wire `{}` is assigned more than once", assign.lhs),
                        Some(assign.span.clone()),
                    );
                }

                if is_wire_target && is_first_assignment && !has_direct_self_dependency {
                    comb_wire_order.push(assign.lhs.clone());
                    comb_wire_spans.insert(assign.lhs.clone(), assign.span.clone());
                    comb_wire_deps.insert(
                        assign.lhs.clone(),
                        rhs_refs.into_iter().map(str::to_string).collect(),
                    );
                }
            }
        }
        self.check_comb_dependency_cycles(&comb_wire_deps, &comb_wire_spans, &comb_wire_order);
    }

    fn check_comb_dependency_cycles(
        &mut self,
        graph: &HashMap<String, Vec<String>>,
        spans: &HashMap<String, Span>,
        order: &[String],
    ) {
        let mut reported = HashSet::<String>::new();
        for target in order {
            if reported.contains(target) {
                continue;
            }

            let mut seen = HashSet::<String>::from([target.clone()]);
            let mut path = vec![target.clone()];
            let Some(cycle_path) =
                comb_cycle_path_to_start(target, target, graph, &mut seen, &mut path)
            else {
                continue;
            };

            for node in &cycle_path {
                reported.insert(node.clone());
            }

            self.error(
                "RVL0406",
                format!(
                    "comb assignment to `{target}` participates in a combinational dependency cycle"
                ),
                spans.get(target).cloned(),
            )
            .with_hint(
                "Break the combinational cycle by using a separate input/wire or a registered `seq` update.",
            );
        }
    }

    fn check_drives(&mut self, module: &Module) {
        let outputs: HashSet<String> = module
            .ports
            .iter()
            .filter(|p| matches!(p.direction, Direction::Output))
            .map(|p| p.name.clone())
            .collect();
        let stream_outputs: Vec<String> = module
            .streams
            .iter()
            .flat_map(module_owned_stream_fields)
            .collect();

        let mut driven = HashMap::<String, Span>::new();
        for (target, span) in &self.external_drivers {
            driven.insert(target.clone(), span.clone());
        }
        for drive in &module.drives {
            if self.report_unsupported_field_target(drive.lhs_target.as_ref(), &drive.span) {
                continue;
            }
            match self.symbols.get(&drive.lhs).map(|s| s.kind.clone()) {
                Some(SymbolKind::Output)
                | Some(SymbolKind::Wire)
                | Some(SymbolKind::StreamField {
                    direction: Direction::Output,
                }) => {}
                Some(SymbolKind::StreamField {
                    direction: Direction::Input,
                }) => {
                    self.error(
                        "RVL0702",
                        format!("cannot drive input-direction stream field `{}`", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint("Drive only module-owned ready/valid fields.");
                }
                Some(SymbolKind::Input) => {
                    self.error(
                        "RVL0202",
                        format!("cannot drive input `{}`", drive.lhs),
                        Some(drive.span.clone()),
                    );
                }
                Some(SymbolKind::Reg) => {
                    self.error(
                        "RVL0204",
                        format!("cannot `drive` register `{}`", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint("Use `:=` inside `seq` to update registers.");
                }
                Some(SymbolKind::Memory) => {
                    self.error(
                        "RVL0204",
                        format!("cannot `drive` memory `{}`", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint("Use memory read/write statements inside `seq`.");
                }
                Some(SymbolKind::Param) => {
                    self.error(
                        "RVL0204",
                        format!("cannot `drive` parameter `{}`", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint("Parameters are read-only constants in the current slice.");
                }
                None => {
                    self.error(
                        "RVL0205",
                        format!("drive target `{}` is not declared", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint("Declare it as an `output` or `wire`.");
                }
            }

            if let Some(previous) = driven.insert(drive.lhs.clone(), drive.span.clone()) {
                if matches!(
                    self.symbols.get(&drive.lhs).map(|symbol| &symbol.kind),
                    Some(SymbolKind::StreamField { .. })
                ) {
                    self.error(
                        "RVL0705",
                        format!("stream field `{}` is driven more than once", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint(format!(
                        "Previous stream field drive appears near line {}.",
                        previous.line
                    ));
                } else {
                    self.error(
                        "RVL0203",
                        format!("target `{}` is driven more than once", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint(format!(
                        "Previous drive appears near line {}.",
                        previous.line
                    ));
                }
            }
        }

        for output in outputs {
            if !driven.contains_key(&output) {
                self.error(
                    "RVL0201",
                    format!("output `{}` is not driven", output),
                    None,
                )
                .with_hint(format!("Add `drive {} = <expr>;` at module scope.", output));
            }
        }

        for field in stream_outputs {
            if !driven.contains_key(&field) {
                self.error(
                    "RVL0703",
                    format!("module-owned stream field `{field}` is not driven"),
                    None,
                )
                .with_hint(format!("Add `drive {field} = <expr>;` at module scope."));
            }
        }
    }

    fn check_ready_valid_ready_cycles(&mut self, module: &Module) {
        let ready_fields: HashSet<String> = module
            .streams
            .iter()
            .map(|stream| format!("{}.ready", stream.name))
            .collect();
        let module_owned_ready_fields: HashSet<String> = module
            .streams
            .iter()
            .filter(|stream| matches!(stream.direction, Direction::Input))
            .map(|stream| format!("{}.ready", stream.name))
            .collect();
        let mut ready_dependencies = HashMap::<String, (String, Span)>::new();

        for drive in &module.drives {
            if !module_owned_ready_fields.contains(&drive.lhs) {
                continue;
            }
            let Some(rhs_ready) = drive.rhs_expr.as_ref().and_then(ready_field_expr_label) else {
                continue;
            };
            if ready_fields.contains(&rhs_ready) {
                ready_dependencies.insert(drive.lhs.clone(), (rhs_ready, drive.span.clone()));
            }
        }

        let mut reported_cycles = HashSet::<String>::new();
        let mut start_fields = ready_dependencies.keys().cloned().collect::<Vec<_>>();
        start_fields.sort();
        for start in start_fields {
            let mut path = Vec::<String>::new();
            let mut positions = HashMap::<String, usize>::new();
            let mut node = start;

            loop {
                if let Some(cycle_start) = positions.get(&node).copied() {
                    let cycle = path[cycle_start..].to_vec();
                    if cycle.is_empty() {
                        break;
                    }
                    let mut cycle_key = cycle.clone();
                    cycle_key.sort();
                    if reported_cycles.insert(cycle_key.join("|")) {
                        let span = ready_dependencies
                            .get(&cycle[0])
                            .map(|(_, span)| span.clone());
                        let cycle_label = ready_cycle_label(&cycle);
                        self.error(
                            "RVL0708",
                            format!("ready/valid ready dependency cycle detected: {cycle_label}"),
                            span,
                        )
                        .with_hint(
                            "Break the combinational ready loop with a register, skid buffer, or non-ready condition.",
                        );
                    }
                    break;
                }

                let Some((next, _)) = ready_dependencies.get(&node) else {
                    break;
                };
                positions.insert(node.clone(), path.len());
                path.push(node);
                node = next.clone();
            }
        }
    }

    fn check_wire_driver_coverage(&mut self, module: &Module) {
        let mut comb_driven_wires = HashMap::<String, Span>::new();
        let mut drive_driven_wires = HashMap::<String, Span>::new();

        for comb in &module.combs {
            for assign in &comb.assigns {
                if assign
                    .lhs_target
                    .as_ref()
                    .is_some_and(TargetRef::has_field_access)
                {
                    continue;
                }
                if matches!(
                    self.symbols.get(&assign.lhs).map(|symbol| &symbol.kind),
                    Some(SymbolKind::Wire)
                ) {
                    comb_driven_wires
                        .entry(assign.lhs.clone())
                        .or_insert_with(|| assign.span.clone());
                }
            }
        }

        let external_driver_entries = self
            .external_drivers
            .iter()
            .map(|(target, span)| (target.clone(), span.clone()))
            .collect::<Vec<_>>();
        for (target, span) in external_driver_entries {
            if matches!(
                self.symbols.get(&target).map(|symbol| &symbol.kind),
                Some(SymbolKind::Wire)
            ) {
                if let Some(previous) = comb_driven_wires.get(&target) {
                    self.error(
                        "RVL0408",
                        format!("wire `{target}` has multiple drivers"),
                        Some(span.clone()),
                    )
                    .with_hint(format!(
                        "Use either one `comb` assignment or one module-scope `drive` for each wire; previous driver appears near line {}.",
                        previous.line
                    ));
                }
                drive_driven_wires
                    .entry(target)
                    .or_insert_with(|| span.clone());
            }
        }

        for drive in &module.drives {
            if drive
                .lhs_target
                .as_ref()
                .is_some_and(TargetRef::has_field_access)
            {
                continue;
            }
            if matches!(
                self.symbols.get(&drive.lhs).map(|symbol| &symbol.kind),
                Some(SymbolKind::Wire)
            ) {
                if let Some(previous) = comb_driven_wires.get(&drive.lhs) {
                    self.error(
                        "RVL0408",
                        format!("wire `{}` has multiple drivers", drive.lhs),
                        Some(drive.span.clone()),
                    )
                    .with_hint(format!(
                        "Use either one `comb` assignment or one module-scope `drive` for each wire; previous driver appears near line {}.",
                        previous.line
                    ));
                }
                drive_driven_wires
                    .entry(drive.lhs.clone())
                    .or_insert_with(|| drive.span.clone());
            }
        }

        for wire in &module.wires {
            if !matches!(
                self.symbols.get(&wire.name).map(|symbol| &symbol.kind),
                Some(SymbolKind::Wire)
            ) {
                continue;
            }
            if !comb_driven_wires.contains_key(&wire.name)
                && !drive_driven_wires.contains_key(&wire.name)
            {
                self.error(
                    "RVL0407",
                    format!("wire `{}` has no driver", wire.name),
                    Some(wire.span.clone()),
                )
                .with_hint(
                    "Assign the wire in `comb { wire = expr; }`, drive it once at module scope, or remove it.",
                );
            }
        }
    }

    fn check_ready_valid_registered_holds(&mut self, module: &Module) {
        let drives: HashMap<&str, &ravel_ast::Drive> = module
            .drives
            .iter()
            .map(|drive| (drive.lhs.as_str(), drive))
            .collect();

        for stream in module
            .streams
            .iter()
            .filter(|stream| matches!(stream.direction, Direction::Output))
        {
            let valid_field = format!("{}.valid", stream.name);
            let data_field = format!("{}.data", stream.name);
            let Some(valid_drive) = drives.get(valid_field.as_str()) else {
                continue;
            };
            let Some(data_drive) = drives.get(data_field.as_str()) else {
                continue;
            };

            let Some(valid_reg) = self.direct_reg_drive_rhs(valid_drive) else {
                continue;
            };
            let Some(data_reg) = self.direct_reg_drive_rhs(data_drive) else {
                continue;
            };

            self.check_ready_valid_hold_reg(module, &valid_field, &valid_reg);
            self.check_ready_valid_hold_reg(module, &data_field, &data_reg);
        }
    }

    fn direct_reg_drive_rhs(&self, drive: &ravel_ast::Drive) -> Option<String> {
        let Some(Expr::Ident(name)) = &drive.rhs_expr else {
            return None;
        };
        matches!(
            self.symbols.get(name).map(|symbol| &symbol.kind),
            Some(SymbolKind::Reg)
        )
        .then(|| name.clone())
    }

    fn check_ready_valid_hold_reg(&mut self, module: &Module, field: &str, reg: &str) {
        let Some(assign) = module
            .seqs
            .iter()
            .flat_map(|seq| seq.assigns.iter())
            .find(|assign| assign.lhs == reg)
        else {
            return;
        };
        let Some(rhs_expr) = &assign.rhs_expr else {
            return;
        };
        if expr_has_self_hold_branch(rhs_expr, reg) {
            return;
        }

        self.error(
            "RVL0707",
            format!(
                "ready/valid output field `{field}` is driven by register `{reg}` without an explicit self-hold branch"
            ),
            Some(assign.span.clone()),
        )
        .with_hint(format!(
            "Keep `{reg}` on the no-capture/backpressure path, e.g. `{reg} := fire ? <next> : {reg};`."
        ));
    }

    fn check_fifo_structural_policy(&mut self, module: &Module) {
        if !is_fixed_fifo_candidate(module) {
            return;
        }

        let Some(memory) = self.memories.get("data").cloned() else {
            return;
        };
        let memory_span = module
            .memories
            .iter()
            .find(|memory| memory.name == "data")
            .map(|memory| &memory.span);
        if memory.depth != 4 {
            self.report_fifo_policy(
                "sync FIFO memory `data` must have depth 4 in the v0.4 fixed-depth gate",
                memory_span,
                "Use `memory data: sync_mem<..., depth=DEPTH, read_latency=1, ports=2>;` with DEPTH evaluating to 4.",
            );
        }
        if memory.ports != 2 {
            self.report_fifo_policy(
                "sync FIFO memory `data` must use two ports in the v0.4 fixed-depth gate",
                memory_span,
                "Use `ports=2` so the fixed FIFO can perform one read and one write per cycle.",
            );
        }

        self.check_fifo_reg_width("rptr", 2);
        self.check_fifo_reg_width("wptr", 2);
        self.check_fifo_reg_width("count", 3);

        let drives: HashMap<&str, &ravel_ast::Drive> = module
            .drives
            .iter()
            .map(|drive| (drive.lhs.as_str(), drive))
            .collect();
        self.check_fifo_drive_expr(
            drives.get("in.ready"),
            expr_is_count_lt_depth_ternary,
            "sync FIFO `in.ready` must be driven by `count < DEPTH ? 1 : 0`",
            "Keep `in.ready` tied to the documented fixed-depth FIFO occupancy rule.",
        );
        self.check_fifo_drive_expr(
            drives.get("out.valid"),
            expr_is_count_nonzero_ternary,
            "sync FIFO `out.valid` must be driven by `count != 0 ? 1 : 0`",
            "Keep `out.valid` tied to the documented fixed-depth FIFO occupancy rule.",
        );

        let writes: Vec<&ravel_ast::MemoryWrite> = module
            .seqs
            .iter()
            .flat_map(seq_memory_writes)
            .filter(|write| write.memory == "data")
            .collect();
        if !writes.iter().any(|write| {
            expr_is_ident(write.addr_expr.as_ref(), "wptr")
                && expr_is_field(write.data_expr.as_ref(), "in", "data")
        }) {
            self.report_fifo_policy(
                "sync FIFO push path must write `in.data` into memory `data` at `wptr`",
                writes.first().map(|write| &write.span),
                "Use `data.write(wptr, in.data);` in the `in.fire` push branch.",
            );
        }

        let reads: Vec<&ravel_ast::MemoryRead> = module
            .seqs
            .iter()
            .flat_map(seq_memory_reads)
            .filter(|read| read.memory == "data")
            .collect();
        let out_data_reg = drives
            .get("out.data")
            .and_then(|drive| self.direct_reg_drive_rhs(drive));
        if !reads.iter().any(|read| {
            expr_is_ident(read.addr_expr.as_ref(), "rptr")
                && out_data_reg.as_deref() == Some(read.target_reg.as_str())
        }) {
            self.report_fifo_policy(
                "sync FIFO pop path must read memory `data` at `rptr` into the output data register",
                reads.first().map(|read| &read.span),
                "Use `read data[rptr] -> <out.data register>;` so output data observes the read-latency policy.",
            );
        }

        if !seq_assign_rhs(module, "wptr")
            .is_some_and(|expr| expr_has_binary_add_ident(expr, "wptr"))
        {
            self.report_fifo_policy(
                "sync FIFO push path must advance `wptr`",
                seq_assign_span(module, "wptr"),
                "Assign `wptr := wptr + 1;` on the `in.fire` push path.",
            );
        }
        if !seq_assign_rhs(module, "rptr")
            .is_some_and(|expr| expr_has_binary_add_ident(expr, "rptr"))
        {
            self.report_fifo_policy(
                "sync FIFO pop path must advance `rptr`",
                seq_assign_span(module, "rptr"),
                "Assign `rptr := rptr + 1;` on the `out.fire` pop path.",
            );
        }
        if !seq_assign_rhs(module, "count").is_some_and(expr_is_fifo_count_delta) {
            self.report_fifo_policy(
                "sync FIFO occupancy `count` must include push and pop deltas",
                seq_assign_span(module, "count"),
                "Use `count := count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0);`.",
            );
        }
    }

    fn check_fifo_reg_width(&mut self, name: &str, expected_width: u32) {
        let Some(symbol) = self.symbols.get(name) else {
            return;
        };
        let Type::UInt(width) = symbol.ty else {
            return;
        };
        if width == expected_width {
            return;
        }
        let span = symbol.span.clone();
        self.report_fifo_policy(
            format!("sync FIFO register `{name}` must have width {expected_width}"),
            Some(&span),
            format!("Use `{name}: u{expected_width}` for the fixed-depth v0.4 FIFO gate."),
        );
    }

    fn check_fifo_drive_expr(
        &mut self,
        drive: Option<&&ravel_ast::Drive>,
        predicate: impl Fn(&Expr) -> bool,
        message: &str,
        hint: &str,
    ) {
        let Some(drive) = drive else {
            return;
        };
        let Some(expr) = drive.rhs_expr.as_ref() else {
            return;
        };
        if predicate(expr) {
            return;
        }
        self.report_fifo_policy(message, Some(&drive.span), hint);
    }

    fn report_fifo_policy(
        &mut self,
        message: impl Into<String>,
        span: Option<&Span>,
        hint: impl Into<String>,
    ) {
        self.error("RVL0810", message, span.cloned())
            .with_hint(hint.into());
    }

    fn check_rhs_references(&mut self, module: &Module) {
        for seq in &module.seqs {
            for assign in &seq.assigns {
                self.check_assignment_rhs_symbols(
                    &assign.lhs,
                    assign.rhs_expr.as_ref(),
                    &assign.rhs,
                    &assign.span,
                );
                if assign.rhs_expr.is_none() && self.is_non_trivial_raw_rhs(&assign.rhs) {
                    self.report_raw_rhs_fallback(&assign.lhs, &assign.rhs, &assign.span);
                }
            }
            for write in &seq.memory_writes {
                self.check_rhs_symbols(write.addr_expr.as_ref(), &write.addr, &write.span);
                self.check_rhs_symbols(write.data_expr.as_ref(), &write.data, &write.span);
                if let Some(enable) = &write.enable {
                    self.check_rhs_symbols(write.enable_expr.as_ref(), enable, &write.span);
                }
                if write.addr_expr.is_none() && self.is_non_trivial_raw_rhs(&write.addr) {
                    self.report_raw_memory_addr_fallback(&write.memory, &write.addr, &write.span);
                }
            }
            for read in &seq.memory_reads {
                self.check_rhs_symbols(read.addr_expr.as_ref(), &read.addr, &read.span);
                if read.addr_expr.is_none() && self.is_non_trivial_raw_rhs(&read.addr) {
                    self.report_raw_memory_addr_fallback(&read.memory, &read.addr, &read.span);
                }
            }

            for when in &seq.whens {
                self.check_seq_when_rhs_references(when);
            }
        }

        for comb in &module.combs {
            for assign in &comb.assigns {
                self.check_assignment_rhs_symbols(
                    &assign.lhs,
                    assign.rhs_expr.as_ref(),
                    &assign.rhs,
                    &assign.span,
                );
                if assign.rhs_expr.is_none() && self.is_non_trivial_raw_rhs(&assign.rhs) {
                    self.report_raw_rhs_fallback(&assign.lhs, &assign.rhs, &assign.span);
                }
            }
        }

        for drive in &module.drives {
            self.check_assignment_rhs_symbols(
                &drive.lhs,
                drive.rhs_expr.as_ref(),
                &drive.rhs,
                &drive.span,
            );
            if drive.rhs_expr.is_none() && self.is_non_trivial_raw_rhs(&drive.rhs) {
                self.report_raw_rhs_fallback(&drive.lhs, &drive.rhs, &drive.span);
            }
        }
    }

    fn check_assertions(&mut self, module: &Module) {
        for assertion in &module.assertions {
            let Some(property_expr) = assertion.property_expr.as_ref() else {
                self.report_raw_assertion_property_fallback(&assertion.property, &assertion.span);
                continue;
            };

            let mut reported = HashSet::<String>::new();
            self.check_expr_symbols(property_expr, &assertion.span, &mut reported);
        }
    }

    /// Returns true when a raw RHS string looks like it should have been parsed
    /// but wasn't (contains operators, method calls, field access, etc.).
    fn is_non_trivial_raw_rhs(&self, raw: &str) -> bool {
        let s = raw.trim();
        if s.is_empty() {
            return false;
        }
        // Simple identifiers and literals are fine as raw
        if s.chars().all(|c| c.is_alphanumeric() || c == '_') {
            return false;
        }
        if s.chars().all(|c| c.is_ascii_digit()) {
            return false;
        }
        // Contains operators, spaces, dots, parens → should have been parsed
        s.contains('+')
            || s.contains('-')
            || s.contains('*')
            || s.contains('/')
            || s.contains("==")
            || s.contains('?')
            || s.contains('.')
            || s.contains('(')
            || s.contains(' ')
    }

    fn check_assignment_expression_widths(&mut self, module: &Module) {
        for seq in &module.seqs {
            for assign in &seq.assigns {
                self.check_assignment_expr_constraints(
                    &assign.lhs,
                    assign.rhs_expr.as_ref(),
                    &assign.rhs,
                    &assign.span,
                );
            }
            for when in &seq.whens {
                self.check_seq_when_assignment_expression_widths(when);
            }
        }

        for comb in &module.combs {
            for assign in &comb.assigns {
                self.check_assignment_expr_constraints(
                    &assign.lhs,
                    assign.rhs_expr.as_ref(),
                    &assign.rhs,
                    &assign.span,
                );
            }
        }

        for drive in &module.drives {
            self.check_assignment_expr_constraints(
                &drive.lhs,
                drive.rhs_expr.as_ref(),
                &drive.rhs,
                &drive.span,
            );
        }
    }

    fn check_seq_when_rhs_references(&mut self, when: &ravel_ast::SeqWhen) {
        self.check_rhs_symbols(when.condition_expr.as_ref(), &when.condition, &when.span);
        self.check_seq_branch_rhs_references(
            &when.assigns,
            &when.memory_writes,
            &when.memory_reads,
            &when.whens,
        );
        self.check_seq_branch_rhs_references(
            &when.else_assigns,
            &when.else_memory_writes,
            &when.else_memory_reads,
            &when.else_whens,
        );
    }

    fn check_seq_branch_rhs_references(
        &mut self,
        assigns: &[ravel_ast::SeqAssign],
        writes: &[ravel_ast::MemoryWrite],
        reads: &[ravel_ast::MemoryRead],
        whens: &[ravel_ast::SeqWhen],
    ) {
        for assign in assigns {
            self.check_assignment_rhs_symbols(
                &assign.lhs,
                assign.rhs_expr.as_ref(),
                &assign.rhs,
                &assign.span,
            );
        }
        for write in writes {
            self.check_rhs_symbols(write.addr_expr.as_ref(), &write.addr, &write.span);
            self.check_rhs_symbols(write.data_expr.as_ref(), &write.data, &write.span);
            if let Some(enable) = &write.enable {
                self.check_rhs_symbols(write.enable_expr.as_ref(), enable, &write.span);
            }
        }
        for read in reads {
            self.check_rhs_symbols(read.addr_expr.as_ref(), &read.addr, &read.span);
        }
        for when in whens {
            self.check_seq_when_rhs_references(when);
        }
    }

    fn check_seq_when_assignment_expression_widths(&mut self, when: &ravel_ast::SeqWhen) {
        self.check_seq_branch_assignment_expression_widths(&when.assigns, &when.whens);
        self.check_seq_branch_assignment_expression_widths(&when.else_assigns, &when.else_whens);
    }

    fn check_seq_branch_assignment_expression_widths(
        &mut self,
        assigns: &[ravel_ast::SeqAssign],
        whens: &[ravel_ast::SeqWhen],
    ) {
        for assign in assigns {
            self.check_assignment_expr_constraints(
                &assign.lhs,
                assign.rhs_expr.as_ref(),
                &assign.rhs,
                &assign.span,
            );
        }
        for when in whens {
            self.check_seq_when_assignment_expression_widths(when);
        }
    }

    fn check_seq_when_conditions(&mut self, module: &Module) {
        for seq in &module.seqs {
            for when in &seq.whens {
                self.check_seq_when_condition(when);
            }
        }
    }

    fn check_seq_when_condition(&mut self, when: &ravel_ast::SeqWhen) {
        if let Some(expr) = &when.condition_expr {
            if let Some(condition_ty) = self.infer_expr_type(expr, &when.span) {
                if !is_boolean_operand_type(&condition_ty) {
                    self.error(
                        "RVL0310",
                        format!(
                            "when condition must be bool or one-bit signal, got type {}",
                            type_label(&condition_ty)
                        ),
                        Some(when.span.clone()),
                    )
                    .with_hint("Use a bit/bool condition such as `.fire`, a comparison result, or a one-bit signal.");
                }
            }
        }
        for when in &when.whens {
            self.check_seq_when_condition(when);
        }
        for when in &when.else_whens {
            self.check_seq_when_condition(when);
        }
    }

    fn check_memory_operations(&mut self, module: &Module) {
        for seq in &module.seqs {
            let mut seq_writes = OwnerSet::default();
            let mut seq_reads = OwnerSet::default();

            for write in &seq.memory_writes {
                self.record_memory_owner(&mut seq_writes, &write.memory, "write", &write.span);
                self.check_memory_write_operation(write);
            }

            for read in &seq.memory_reads {
                self.record_memory_owner(&mut seq_reads, &read.memory, "read", &read.span);
                self.check_memory_read_operation(read);
            }

            for when in &seq.whens {
                let (control_writes, control_reads) = self.collect_memory_when_owners(when);
                self.merge_memory_owners(&mut seq_writes, &control_writes, "write");
                self.merge_memory_owners(&mut seq_reads, &control_reads, "read");
            }

            for seq_match in &seq.matches {
                let (match_writes, match_reads) =
                    self.collect_seq_match_memory_owners(seq_match, false, false);
                self.merge_memory_owners(&mut seq_writes, &match_writes, "write");
                self.merge_memory_owners(&mut seq_reads, &match_reads, "read");
            }
        }
    }

    fn collect_memory_when_owners(&mut self, when: &ravel_ast::SeqWhen) -> (OwnerSet, OwnerSet) {
        let (then_writes, then_reads) =
            self.collect_memory_branch_owners(&when.memory_writes, &when.memory_reads, &when.whens);
        if !when.has_else {
            return (then_writes, then_reads);
        }
        let (else_writes, else_reads) = self.collect_memory_branch_owners(
            &when.else_memory_writes,
            &when.else_memory_reads,
            &when.else_whens,
        );
        (
            mutually_exclusive_union(&then_writes, &else_writes),
            mutually_exclusive_union(&then_reads, &else_reads),
        )
    }

    fn collect_memory_branch_owners(
        &mut self,
        writes: &[ravel_ast::MemoryWrite],
        reads: &[ravel_ast::MemoryRead],
        whens: &[ravel_ast::SeqWhen],
    ) -> (OwnerSet, OwnerSet) {
        let mut branch_writes = OwnerSet::default();
        let mut branch_reads = OwnerSet::default();
        for write in writes {
            self.record_memory_owner(&mut branch_writes, &write.memory, "write", &write.span);
            self.check_memory_write_operation(write);
        }
        for read in reads {
            self.record_memory_owner(&mut branch_reads, &read.memory, "read", &read.span);
            self.check_memory_read_operation(read);
        }
        for when in whens {
            let (nested_writes, nested_reads) = self.collect_memory_when_owners(when);
            self.merge_memory_owners(&mut branch_writes, &nested_writes, "write");
            self.merge_memory_owners(&mut branch_reads, &nested_reads, "read");
        }
        (branch_writes, branch_reads)
    }

    fn collect_seq_match_memory_owners(
        &mut self,
        seq_match: &ravel_ast::SeqMatch,
        check_operations: bool,
        report_internal_duplicates: bool,
    ) -> (OwnerSet, OwnerSet) {
        let mut match_writes = OwnerSet::default();
        let mut match_reads = OwnerSet::default();
        for arm in &seq_match.arms {
            let (arm_writes, arm_reads) = self.collect_seq_match_memory_branch_owners(
                &arm.memory_writes,
                &arm.memory_reads,
                &arm.whens,
                check_operations,
                report_internal_duplicates,
            );
            match_writes = mutually_exclusive_union(&match_writes, &arm_writes);
            match_reads = mutually_exclusive_union(&match_reads, &arm_reads);
        }
        (match_writes, match_reads)
    }

    fn collect_seq_match_memory_when_owners(
        &mut self,
        when: &ravel_ast::SeqWhen,
        check_operations: bool,
        report_internal_duplicates: bool,
    ) -> (OwnerSet, OwnerSet) {
        let (then_writes, then_reads) = self.collect_seq_match_memory_branch_owners(
            &when.memory_writes,
            &when.memory_reads,
            &when.whens,
            check_operations,
            report_internal_duplicates,
        );
        if !when.has_else {
            return (then_writes, then_reads);
        }
        let (else_writes, else_reads) = self.collect_seq_match_memory_branch_owners(
            &when.else_memory_writes,
            &when.else_memory_reads,
            &when.else_whens,
            check_operations,
            report_internal_duplicates,
        );
        (
            mutually_exclusive_union(&then_writes, &else_writes),
            mutually_exclusive_union(&then_reads, &else_reads),
        )
    }

    fn collect_seq_match_memory_branch_owners(
        &mut self,
        writes: &[ravel_ast::MemoryWrite],
        reads: &[ravel_ast::MemoryRead],
        whens: &[ravel_ast::SeqWhen],
        check_operations: bool,
        report_internal_duplicates: bool,
    ) -> (OwnerSet, OwnerSet) {
        let mut branch_writes = OwnerSet::default();
        let mut branch_reads = OwnerSet::default();
        for write in writes {
            if report_internal_duplicates {
                self.record_memory_owner(&mut branch_writes, &write.memory, "write", &write.span);
            } else {
                branch_writes.insert_if_absent(write.memory.clone(), write.span.clone());
            }
            if check_operations {
                self.check_memory_write_operation(write);
            }
        }
        for read in reads {
            if report_internal_duplicates {
                self.record_memory_owner(&mut branch_reads, &read.memory, "read", &read.span);
            } else {
                branch_reads.insert_if_absent(read.memory.clone(), read.span.clone());
            }
            if check_operations {
                self.check_memory_read_operation(read);
            }
        }
        for when in whens {
            let (nested_writes, nested_reads) = self.collect_seq_match_memory_when_owners(
                when,
                check_operations,
                report_internal_duplicates,
            );
            if report_internal_duplicates {
                self.merge_memory_owners(&mut branch_writes, &nested_writes, "write");
                self.merge_memory_owners(&mut branch_reads, &nested_reads, "read");
            } else {
                merge_owner_sets_silently(&mut branch_writes, &nested_writes);
                merge_owner_sets_silently(&mut branch_reads, &nested_reads);
            }
        }
        (branch_writes, branch_reads)
    }

    fn merge_memory_owners(
        &mut self,
        seq_owners: &mut OwnerSet,
        control_owners: &OwnerSet,
        operation: &str,
    ) {
        for (name, span) in control_owners.iter() {
            self.record_memory_owner(seq_owners, name, operation, span);
        }
    }

    fn record_memory_owner(
        &mut self,
        owners: &mut OwnerSet,
        name: &str,
        operation: &str,
        span: &Span,
    ) {
        // Multi-port memories (ports >= 2) allow multiple concurrent
        // operations of the same kind.  Single-port memories still
        // enforce at-most-one.
        let max_ops = self.memories.get(name).map(|m| m.ports).unwrap_or(1);
        if max_ops >= 2 {
            owners.insert_if_absent(name.to_string(), span.clone());
            return;
        }
        if let Some(previous) = owners.insert(name.to_string(), span.clone()) {
            self.report_duplicate_memory_operation(name, operation, &previous, span);
        }
    }

    fn check_memory_write_operation(&mut self, write: &ravel_ast::MemoryWrite) {
        let Some(memory) = self.memory_info_for_operation(&write.memory, &write.span) else {
            return;
        };
        self.check_memory_address(&write.memory, &write.addr_expr, &memory, &write.span);
        self.check_memory_write_data(&write.memory, &write.data_expr, &memory, &write.span);
        self.check_memory_write_enable(write.enable_expr.as_ref(), &write.span);
    }

    fn check_memory_read_operation(&mut self, read: &ravel_ast::MemoryRead) {
        let Some(memory) = self.memory_info_for_operation(&read.memory, &read.span) else {
            return;
        };
        self.check_memory_address(&read.memory, &read.addr_expr, &memory, &read.span);
        self.check_memory_read_target(read, &memory);
    }

    fn memory_info_for_operation(&mut self, name: &str, span: &Span) -> Option<MemoryInfo> {
        match self.symbols.get(name).map(|symbol| symbol.kind.clone()) {
            Some(SymbolKind::Memory) => self.memories.get(name).cloned(),
            Some(_) => {
                self.error(
                    "RVL0802",
                    format!("memory operation target `{name}` is not a memory"),
                    Some(span.clone()),
                )
                .with_hint("Declare the target with `memory name: sync_mem<...>;`.");
                None
            }
            None => {
                self.error(
                    "RVL0802",
                    format!("memory `{name}` is not declared"),
                    Some(span.clone()),
                )
                .with_hint("Declare the target with `memory name: sync_mem<...>;`.");
                None
            }
        }
    }

    fn check_memory_address(
        &mut self,
        name: &str,
        addr_expr: &Option<Expr>,
        memory: &MemoryInfo,
        span: &Span,
    ) {
        let Some(expr) = addr_expr else {
            return;
        };
        let Some(addr_ty) = self.infer_expr_type(expr, span) else {
            return;
        };
        let Some(addr_width) = unsigned_target_width(&addr_ty) else {
            self.error(
                "RVL0803",
                format!(
                    "memory `{name}` address must be unsigned, got type {}",
                    type_label(&addr_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a `bit` or `uN` address expression.");
            return;
        };
        let required = address_width_for_depth(memory.depth);
        if addr_width < required {
            self.error(
                "RVL0803",
                format!(
                    "memory `{name}` address width {addr_width} cannot cover depth {}",
                    memory.depth
                ),
                Some(span.clone()),
            )
            .with_hint(format!("Use an address type at least `u{required}`."));
        }
    }

    fn check_memory_write_data(
        &mut self,
        name: &str,
        data_expr: &Option<Expr>,
        memory: &MemoryInfo,
        span: &Span,
    ) {
        let Some(expr) = data_expr else {
            return;
        };
        let Some(data_ty) = self.infer_expr_type(expr, span) else {
            return;
        };
        if data_ty == memory.elem_ty {
            return;
        }
        self.error(
            "RVL0804",
            format!(
                "memory `{name}` write data type {} does not match element type {}",
                type_label(&data_ty),
                type_label(&memory.elem_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Write data must exactly match the memory element type.");
    }

    fn check_memory_write_enable(&mut self, enable_expr: Option<&Expr>, span: &Span) {
        let Some(expr) = enable_expr else {
            return;
        };
        let Some(enable_ty) = self.infer_expr_type(expr, span) else {
            return;
        };
        if is_boolean_operand_type(&enable_ty) {
            return;
        }
        self.error(
            "RVL0805",
            format!(
                "memory write enable must be bool or one-bit, got type {}",
                type_label(&enable_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use a `bit`, `u1`, or `bool` write enable.");
    }

    fn check_memory_read_target(&mut self, read: &ravel_ast::MemoryRead, memory: &MemoryInfo) {
        let Some(target_ty) = self.symbols.get(&read.target_reg).map(|symbol| {
            if matches!(symbol.kind, SymbolKind::Reg) {
                Some(symbol.ty.clone())
            } else {
                None
            }
        }) else {
            return;
        };
        let Some(target_ty) = target_ty else {
            return;
        };
        if target_ty == memory.elem_ty {
            return;
        }
        self.error(
            "RVL0806",
            format!(
                "memory read target `{}` type {} does not match element type {}",
                read.target_reg,
                type_label(&target_ty),
                type_label(&memory.elem_ty)
            ),
            Some(read.span.clone()),
        )
        .with_hint("Read sync memory data into a register with the same type.");
    }

    fn report_duplicate_memory_operation(
        &mut self,
        name: &str,
        operation: &str,
        previous: &Span,
        span: &Span,
    ) {
        self.error(
            "RVL0807",
            format!("memory `{name}` has more than one {operation} in the same seq block"),
            Some(span.clone()),
        )
        .with_hint(format!(
            "Previous {operation} appears near line {}.",
            previous.line
        ));
    }

    fn check_assignment_expr_constraints(
        &mut self,
        lhs: &str,
        rhs_expr: Option<&Expr>,
        rhs: &str,
        span: &Span,
    ) {
        if self.check_enum_assignment_constraints(lhs, rhs_expr, rhs, span) {
            return;
        }

        match rhs_expr {
            Some(Expr::IntLiteral(value)) => self.check_int_literal_fit(lhs, value, span),
            Some(Expr::Ident(rhs)) => {
                self.check_identifier_assignment_compatibility(lhs, rhs, span)
            }
            Some(expr) => self.check_inferred_expression_assignment_compatibility(lhs, expr, span),
            _ => {}
        }
    }

    fn check_enum_assignment_constraints(
        &mut self,
        lhs: &str,
        rhs_expr: Option<&Expr>,
        rhs: &str,
        span: &Span,
    ) -> bool {
        let Some(enum_name) = self.enum_register_type(lhs) else {
            return false;
        };

        if let Some(expr @ Expr::Ternary { .. }) = rhs_expr {
            self.check_enum_ternary_assignment_constraints(lhs, &enum_name, expr, span);
            return true;
        }

        let Some(value) = simple_ident_rhs(rhs_expr, rhs) else {
            let variants = self.enum_variant_list(&enum_name);
            self.error(
                "RVL0105",
                format!(
                    "enum register `{lhs}` assignment must use a variant of enum `{enum_name}` or a same-typed enum signal"
                ),
                Some(span.clone()),
            )
            .with_hint(format!("Use one of: {variants}."));
            return true;
        };

        if self.enum_has_variant(&enum_name, &value) {
            return true;
        }

        if let Some(source_ty) = self.symbols.get(&value).map(|symbol| symbol.ty.clone()) {
            if source_ty == Type::Custom(enum_name.clone()) {
                return true;
            }

            self.error(
                "RVL0105",
                format!(
                    "cannot assign `{value}` of type {} to enum register `{lhs}` of type `{enum_name}`",
                    type_label(&source_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a variant of the target enum or a same-typed enum signal.");
            return true;
        }

        let variants = self.enum_variant_list(&enum_name);
        self.error(
            "RVL0105",
            format!("assignment value `{value}` is not a variant of enum `{enum_name}`"),
            Some(span.clone()),
        )
        .with_hint(format!("Use one of: {variants}."));
        true
    }

    fn check_enum_ternary_assignment_constraints(
        &mut self,
        lhs: &str,
        enum_name: &str,
        expr: &Expr,
        span: &Span,
    ) {
        let before = self.diagnostics.len();
        let Some(source_ty) = self.infer_enum_ternary_type(expr, enum_name, span) else {
            if self.diagnostics.len() == before {
                let variants = self.enum_variant_list(enum_name);
                self.error(
                    "RVL0105",
                    format!(
                        "enum register `{lhs}` assignment must use variants of enum `{enum_name}` or same-typed enum signals"
                    ),
                    Some(span.clone()),
                )
                .with_hint(format!("Use one of: {variants}."));
            }
            return;
        };

        if source_ty == Type::Custom(enum_name.to_string()) {
            return;
        }

        self.error(
            "RVL0105",
            format!(
                "cannot assign expression of type {} to enum register `{lhs}` of type `{enum_name}`",
                type_label(&source_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use variants of the target enum or same-typed enum signals.");
    }

    fn check_int_literal_fit(&mut self, lhs: &str, value: &str, span: &Span) {
        let Some(target_ty) = self.symbols.get(lhs).map(|symbol| symbol.ty.clone()) else {
            return;
        };
        let Some(fits) = int_literal_fits_context_type(value, &target_ty) else {
            return;
        };

        if !fits {
            self.error(
                "RVL0610",
                format!(
                    "integer literal `{value}` does not fit target `{lhs}` of type {}",
                    type_label(&target_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a literal within the target width or increase the target type width.");
        }
    }

    fn check_identifier_assignment_compatibility(&mut self, lhs: &str, rhs: &str, span: &Span) {
        if !self.symbols.contains_key(lhs) || !self.symbols.contains_key(rhs) {
            return;
        }
        let Some(target_ty) = self.typed.type_of_label(lhs).cloned() else {
            return;
        };
        let Some(source_ty) = self.typed.type_of_label(rhs).cloned() else {
            return;
        };
        let Some(compatible) =
            ravel_ir::assignment_compatibility(&target_ty, &source_ty).known_bool()
        else {
            return;
        };
        if compatible {
            return;
        }

        self.error(
            "RVL0620",
            format!(
                "cannot assign `{rhs}` of type {} to `{lhs}` of type {}",
                type_label(&source_ty),
                type_label(&target_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use matching signal types or add an explicit width conversion.");
    }

    fn check_inferred_expression_assignment_compatibility(
        &mut self,
        lhs: &str,
        expr: &Expr,
        span: &Span,
    ) {
        let Some(target_ty) = self.typed.type_of_label(lhs).cloned() else {
            return;
        };
        let Some(source_ty) = self.infer_expr_type(expr, span) else {
            return;
        };
        let Some(compatible) =
            ravel_ir::assignment_compatibility(&target_ty, &source_ty).known_bool()
        else {
            return;
        };
        if compatible {
            return;
        }

        self.error(
            "RVL0620",
            format!(
                "cannot assign expression of type {} to `{lhs}` of type {}",
                type_label(&source_ty),
                type_label(&target_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use matching signal types or add an explicit width conversion.");
    }

    fn infer_expr_type(&mut self, expr: &Expr, span: &Span) -> Option<Type> {
        match expr {
            Expr::Ident(name) => {
                let symbol = self.symbols.get(name)?;
                if matches!(symbol.kind, SymbolKind::Memory) {
                    None
                } else {
                    self.typed.type_of_label(name).cloned()
                }
            }
            Expr::BoolLiteral(_) => self.typed.infer_expr_type(expr),
            Expr::FieldAccess { base, field } => self.infer_field_access_type(base, field),
            Expr::Call { callee, args } if is_width_helper(callee) => {
                self.infer_width_helper_type(callee, args, span)
            }
            Expr::Unary { op, expr } => self.infer_unary_expr_type(*op, expr, span),
            Expr::Binary { op, lhs, rhs } => self.infer_binary_expr_type(*op, lhs, rhs, span),
            Expr::Ternary {
                cond,
                when_true,
                when_false,
            } => self.infer_ternary_type(cond, when_true, when_false, span),
            _ => None,
        }
    }

    fn infer_field_access_type(&self, base: &Expr, field: &str) -> Option<Type> {
        let label = field_access_label(base, field);
        self.typed.type_of_label(&label).cloned()
    }

    fn infer_unary_expr_type(&mut self, op: UnaryOp, expr: &Expr, span: &Span) -> Option<Type> {
        match op {
            UnaryOp::Not => self.infer_unary_boolean_type(expr, span),
            UnaryOp::BitNot => self.infer_unary_bitwise_type(expr, span),
        }
    }

    fn infer_unary_boolean_type(&mut self, expr: &Expr, span: &Span) -> Option<Type> {
        let operand_ty = self.infer_expr_type(expr, span)?;
        if is_boolean_operand_type(&operand_ty) {
            return Some(Type::Bool);
        }

        self.error(
            "RVL0616",
            format!(
                "boolean `!` operand must be bool or one-bit signal, got type {}",
                type_label(&operand_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use a bool/one-bit signal or compare a wider value before applying `!`.");
        None
    }

    fn infer_unary_bitwise_type(&mut self, expr: &Expr, span: &Span) -> Option<Type> {
        let operand_ty = self.infer_expr_type(expr, span)?;
        if matches!(
            type_family(&operand_ty),
            Some(TypeFamily::SingleBit | TypeFamily::UInt(_) | TypeFamily::Int(_))
        ) {
            return Some(operand_ty);
        }

        self.error(
            "RVL0617",
            format!(
                "bitwise `~` operand must be an integer signal, got type {}",
                type_label(&operand_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use `~` on bit/uN/iN values, or `!` for boolean negation.");
        None
    }

    fn infer_binary_expr_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        match op {
            BinaryOp::Add | BinaryOp::Sub | BinaryOp::Mul | BinaryOp::Div | BinaryOp::Mod => {
                self.infer_binary_arithmetic_type(op, lhs, rhs, span)
            }
            BinaryOp::Shl | BinaryOp::Shr => self.infer_shift_type(op, lhs, rhs, span),
            BinaryOp::BitAnd | BinaryOp::BitOr | BinaryOp::BitXor => {
                self.infer_binary_bitwise_type(op, lhs, rhs, span)
            }
            BinaryOp::Eq
            | BinaryOp::NotEq
            | BinaryOp::Lt
            | BinaryOp::Le
            | BinaryOp::Gt
            | BinaryOp::Ge => self.infer_comparison_type(op, lhs, rhs, span),
            BinaryOp::And | BinaryOp::Or => self.infer_binary_boolean_type(op, lhs, rhs, span),
        }
    }

    fn infer_binary_arithmetic_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs, span)?;
        let rhs_ty = self.infer_expr_type(rhs, span)?;

        if let Some(result_ty) = arithmetic_result_type(&lhs_ty, &rhs_ty) {
            return Some(result_ty);
        }

        self.error(
            "RVL0612",
            format!(
                "binary `{}` operands must have matching integer types, got {} and {}",
                binary_op_label(op),
                type_label(&lhs_ty),
                type_label(&rhs_ty)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use explicit `zext`/`sext`/`trunc` so both operands have the same signedness and width.",
        );
        None
    }

    fn infer_binary_bitwise_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs, span)?;
        let rhs_ty = self.infer_expr_type(rhs, span)?;

        if let Some(result_ty) = bitwise_result_type(&lhs_ty, &rhs_ty) {
            return Some(result_ty);
        }

        self.error(
            "RVL0617",
            format!(
                "bitwise `{}` operands must have matching integer types, got {} and {}",
                binary_op_label(op),
                type_label(&lhs_ty),
                type_label(&rhs_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use matching bit/uN/iN operands or explicit width conversion.");
        None
    }

    fn infer_shift_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs, span)?;
        let rhs_ty = self.infer_expr_type(rhs, span)?;

        if is_integer_operand_type(&lhs_ty) && is_unsigned_shift_amount_type(&rhs_ty) {
            return Some(lhs_ty);
        }

        self.error(
            "RVL0618",
            format!(
                "shift `{}` requires an integer lhs and unsigned integer shift amount, got {} and {}",
                binary_op_label(op),
                type_label(&lhs_ty),
                type_label(&rhs_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use bit/uN/iN for the shifted value and bit/uN for the shift amount.");
        None
    }

    fn infer_comparison_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs, span);
        let rhs_ty = self.infer_expr_type(rhs, span);

        if is_enum_equality_op(op) {
            if let Some(enum_name) = lhs_ty
                .as_ref()
                .and_then(|ty| self.declared_enum_type_name(ty))
                .map(str::to_string)
            {
                let rhs_ty = match rhs_ty {
                    Some(rhs_ty) => rhs_ty,
                    None => self.infer_contextual_enum_comparison_operand(rhs, &enum_name, span)?,
                };
                if rhs_ty == Type::Custom(enum_name.clone()) {
                    return Some(Type::Bit);
                }
                self.report_enum_comparison_operand_mismatch(op, &enum_name, &rhs_ty, span);
                return None;
            }

            if let Some(enum_name) = rhs_ty
                .as_ref()
                .and_then(|ty| self.declared_enum_type_name(ty))
                .map(str::to_string)
            {
                let lhs_ty = match lhs_ty {
                    Some(lhs_ty) => lhs_ty,
                    None => self.infer_contextual_enum_comparison_operand(lhs, &enum_name, span)?,
                };
                if lhs_ty == Type::Custom(enum_name.clone()) {
                    return Some(Type::Bit);
                }
                self.report_enum_comparison_operand_mismatch(op, &enum_name, &lhs_ty, span);
                return None;
            }
        }

        let (lhs_ty, rhs_ty) = match (lhs_ty, rhs_ty) {
            (Some(lhs_ty), Some(rhs_ty)) if comparable_operand_types(&lhs_ty, &rhs_ty) => {
                return Some(Type::Bit);
            }
            (Some(lhs_ty), Some(_rhs_ty)) if self.contextual_int_literal_value(rhs).is_some() => {
                let rhs_ty = self.infer_contextual_comparison_literal(rhs, &lhs_ty, span)?;
                (lhs_ty, rhs_ty)
            }
            (Some(_lhs_ty), Some(rhs_ty)) if self.contextual_int_literal_value(lhs).is_some() => {
                let lhs_ty = self.infer_contextual_comparison_literal(lhs, &rhs_ty, span)?;
                (lhs_ty, rhs_ty)
            }
            (Some(lhs_ty), Some(rhs_ty)) => (lhs_ty, rhs_ty),
            (Some(lhs_ty), None) => {
                let rhs_ty = self.infer_contextual_comparison_literal(rhs, &lhs_ty, span)?;
                (lhs_ty, rhs_ty)
            }
            (None, Some(rhs_ty)) => {
                let lhs_ty = self.infer_contextual_comparison_literal(lhs, &rhs_ty, span)?;
                (lhs_ty, rhs_ty)
            }
            (None, None) => return None,
        };

        if comparable_operand_types(&lhs_ty, &rhs_ty) {
            return Some(Type::Bit);
        }

        self.error(
            "RVL0613",
            format!(
                "comparison `{}` operands must have matching integer types, got {} and {}",
                binary_op_label(op),
                type_label(&lhs_ty),
                type_label(&rhs_ty)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use explicit `zext`/`sext`/`trunc` so both comparison operands have the same signedness and width.",
        );
        None
    }

    fn infer_contextual_enum_comparison_operand(
        &mut self,
        expr: &Expr,
        enum_name: &str,
        span: &Span,
    ) -> Option<Type> {
        match expr {
            Expr::Ident(name) if self.enum_has_variant(enum_name, name) => {
                Some(Type::Custom(enum_name.to_string()))
            }
            Expr::Ident(name) if self.symbols.contains_key(name) => {
                self.symbols.get(name).map(|symbol| symbol.ty.clone())
            }
            Expr::Ident(name) => {
                let variants = self.enum_variant_list(enum_name);
                self.error(
                    "RVL0613",
                    format!("comparison operand `{name}` is not a variant of enum `{enum_name}`"),
                    Some(span.clone()),
                )
                .with_hint(format!(
                    "Use one of: {}, or compare against a same-typed enum signal.",
                    variants
                ));
                None
            }
            _ => {
                let variants = self.enum_variant_list(enum_name);
                self.error(
                    "RVL0613",
                    format!(
                        "comparison operand must be a variant of enum `{enum_name}` or a same-typed enum signal"
                    ),
                    Some(span.clone()),
                )
                .with_hint(format!("Use one of: {variants}."));
                None
            }
        }
    }

    fn report_enum_comparison_operand_mismatch(
        &mut self,
        op: BinaryOp,
        enum_name: &str,
        actual_ty: &Type,
        span: &Span,
    ) {
        self.error(
            "RVL0613",
            format!(
                "comparison `{}` enum operands must both have type `{enum_name}`, got {}",
                binary_op_label(op),
                type_label(actual_ty)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Compare enum signals with variants of the same enum or same-typed enum signals.",
        );
    }

    fn infer_contextual_comparison_literal(
        &mut self,
        expr: &Expr,
        context_ty: &Type,
        span: &Span,
    ) -> Option<Type> {
        let value = self.contextual_int_literal_value(expr)?;
        let fits = int_literal_fits_context_type(&value, context_ty)?;

        if !fits {
            self.error(
                "RVL0610",
                format!(
                    "integer literal `{value}` does not fit comparison operand type {}",
                    type_label(context_ty)
                ),
                Some(span.clone()),
            )
            .with_hint(
                "Use a literal within the target width or increase the compared signal width.",
            );
            return None;
        }

        Some(context_ty.clone())
    }

    fn contextual_int_literal_value(&self, expr: &Expr) -> Option<String> {
        match expr {
            Expr::IntLiteral(value) => Some(value.clone()),
            Expr::Ident(name)
                if matches!(
                    self.symbols.get(name).map(|symbol| &symbol.kind),
                    Some(SymbolKind::Param)
                ) =>
            {
                self.params.get(name).cloned()
            }
            _ => None,
        }
    }

    fn infer_binary_boolean_type(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let lhs_ty = self.infer_expr_type(lhs, span)?;
        let rhs_ty = self.infer_expr_type(rhs, span)?;

        if is_boolean_operand_type(&lhs_ty) && is_boolean_operand_type(&rhs_ty) {
            return Some(Type::Bool);
        }

        self.error(
            "RVL0616",
            format!(
                "boolean `{}` operands must be bool or one-bit signals, got {} and {}",
                binary_op_label(op),
                type_label(&lhs_ty),
                type_label(&rhs_ty)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use bool/one-bit signals or compare wider values before using boolean operators.",
        );
        None
    }

    fn infer_ternary_type(
        &mut self,
        cond: &Expr,
        when_true: &Expr,
        when_false: &Expr,
        span: &Span,
    ) -> Option<Type> {
        let cond_ty = self.infer_expr_type(cond, span)?;
        if !is_ternary_condition_type(&cond_ty) {
            self.error(
                "RVL0614",
                format!(
                    "ternary condition must be bool or one-bit signal, got type {}",
                    type_label(&cond_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a bit/bool condition such as a comparison result or one-bit signal.");
            return None;
        }

        let true_ty = self.infer_expr_type(when_true, span);
        let false_ty = self.infer_expr_type(when_false, span);
        let (true_ty, false_ty) = match (true_ty, false_ty) {
            (Some(true_ty), Some(false_ty)) => (true_ty, false_ty),
            (Some(true_ty), None) => {
                let false_ty = self.infer_contextual_ternary_literal(when_false, &true_ty, span)?;
                (true_ty, false_ty)
            }
            (None, Some(false_ty)) => {
                let true_ty = self.infer_contextual_ternary_literal(when_true, &false_ty, span)?;
                (true_ty, false_ty)
            }
            (None, None) => return None,
        };

        if let Some(result_ty) = ternary_branch_result_type(&true_ty, &false_ty) {
            return Some(result_ty);
        }

        self.error(
            "RVL0615",
            format!(
                "ternary branches must have matching types, got {} and {}",
                type_label(&true_ty),
                type_label(&false_ty)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use explicit `zext`/`sext`/`trunc` so both ternary branches have the same signedness and width.",
        );
        None
    }

    fn infer_contextual_ternary_literal(
        &mut self,
        expr: &Expr,
        context_ty: &Type,
        span: &Span,
    ) -> Option<Type> {
        let Expr::IntLiteral(value) = expr else {
            return None;
        };
        let fits = int_literal_fits_context_type(value, context_ty)?;

        if !fits {
            self.error(
                "RVL0610",
                format!(
                    "integer literal `{value}` does not fit ternary branch type {}",
                    type_label(context_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a literal within the branch width or increase the branch type width.");
            return None;
        }

        Some(context_ty.clone())
    }

    fn infer_enum_ternary_type(
        &mut self,
        expr: &Expr,
        enum_name: &str,
        span: &Span,
    ) -> Option<Type> {
        let Expr::Ternary {
            cond,
            when_true,
            when_false,
        } = expr
        else {
            return None;
        };

        let cond_ty = self.infer_expr_type(cond, span)?;
        if !is_ternary_condition_type(&cond_ty) {
            self.error(
                "RVL0614",
                format!(
                    "ternary condition must be bool or one-bit signal, got type {}",
                    type_label(&cond_ty)
                ),
                Some(span.clone()),
            )
            .with_hint("Use a bit/bool condition such as a comparison result or one-bit signal.");
            return None;
        }

        let true_ty = self.infer_enum_branch_type(when_true, enum_name, span);
        let false_ty = self.infer_enum_branch_type(when_false, enum_name, span);
        let (true_ty, false_ty) = match (true_ty, false_ty) {
            (Some(true_ty), Some(false_ty)) => (true_ty, false_ty),
            _ => return None,
        };

        if let Some(result_ty) = ternary_branch_result_type(&true_ty, &false_ty) {
            return Some(result_ty);
        }

        self.error(
            "RVL0615",
            format!(
                "ternary branches must have matching types, got {} and {}",
                type_label(&true_ty),
                type_label(&false_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use branches with the same enum type or variants from the target enum.");
        None
    }

    fn infer_enum_branch_type(
        &mut self,
        expr: &Expr,
        enum_name: &str,
        span: &Span,
    ) -> Option<Type> {
        match expr {
            Expr::Ident(name) if self.enum_has_variant(enum_name, name) => {
                Some(Type::Custom(enum_name.to_string()))
            }
            Expr::Ternary { .. } => self.infer_enum_ternary_type(expr, enum_name, span),
            _ => self.infer_expr_type(expr, span),
        }
    }

    fn infer_width_helper_type(
        &mut self,
        callee: &str,
        args: &[Expr],
        span: &Span,
    ) -> Option<Type> {
        let width = width_helper_literal(args)?;
        let source_ty = self.infer_expr_type(args.first()?, span)?;
        let source_family = type_family(&source_ty)?;
        let source_width = type_family_width(source_family);

        match (callee, source_family) {
            ("zext", TypeFamily::SingleBit | TypeFamily::UInt(_)) => {
                if width < source_width {
                    self.report_width_helper_direction_error(
                        callee,
                        width,
                        &source_ty,
                        "at least as wide as the unsigned input",
                        span,
                    );
                    None
                } else {
                    Some(Type::UInt(width))
                }
            }
            ("sext", TypeFamily::Int(_)) => {
                if width < source_width {
                    self.report_width_helper_direction_error(
                        callee,
                        width,
                        &source_ty,
                        "at least as wide as the signed input",
                        span,
                    );
                    None
                } else {
                    Some(Type::Int(width))
                }
            }
            ("trunc", TypeFamily::SingleBit | TypeFamily::UInt(_)) => {
                if width > source_width {
                    self.report_width_helper_direction_error(
                        callee,
                        width,
                        &source_ty,
                        "no wider than the input",
                        span,
                    );
                    None
                } else {
                    Some(Type::UInt(width))
                }
            }
            ("trunc", TypeFamily::Int(_)) => {
                if width > source_width {
                    self.report_width_helper_direction_error(
                        callee,
                        width,
                        &source_ty,
                        "no wider than the input",
                        span,
                    );
                    None
                } else {
                    Some(Type::Int(width))
                }
            }
            ("zext", _) => {
                self.report_width_helper_type_error(callee, "unsigned input", &source_ty, span);
                None
            }
            ("sext", _) => {
                self.report_width_helper_type_error(callee, "signed input", &source_ty, span);
                None
            }
            ("trunc", _) => {
                self.report_width_helper_type_error(
                    callee,
                    "integer or bit input",
                    &source_ty,
                    span,
                );
                None
            }
            _ => None,
        }
    }

    fn report_width_helper_type_error(
        &mut self,
        callee: &str,
        expected: &str,
        actual: &Type,
        span: &Span,
    ) {
        self.error(
            "RVL0602",
            format!(
                "width helper `{callee}` requires {expected}, got type {}",
                type_label(actual)
            ),
            Some(span.clone()),
        )
        .with_hint("Use a helper that matches the source signedness or adjust the source type.");
    }

    fn report_width_helper_direction_error(
        &mut self,
        callee: &str,
        width: u32,
        source_ty: &Type,
        expected: &str,
        span: &Span,
    ) {
        self.error(
            "RVL0611",
            format!(
                "width helper `{callee}` target width {width} must be {expected}, got input type {}",
                type_label(source_ty)
            ),
            Some(span.clone()),
        )
        .with_hint("Use `zext`/`sext` for widening and `trunc` for narrowing.");
    }

    fn check_rhs_symbols(&mut self, rhs_expr: Option<&Expr>, rhs: &str, span: &Span) {
        let mut reported = HashSet::<String>::new();
        if let Some(expr) = rhs_expr {
            self.check_expr_symbols(expr, span, &mut reported);
            return;
        }

        for ident in rhs_identifiers(rhs) {
            self.check_rhs_ident(ident, span, &mut reported);
        }
    }

    fn check_assignment_rhs_symbols(
        &mut self,
        lhs: &str,
        rhs_expr: Option<&Expr>,
        rhs: &str,
        span: &Span,
    ) {
        if let Some(enum_name) = self.enum_register_type(lhs) {
            if let Some(value) = simple_ident_rhs(rhs_expr, rhs) {
                if self.enum_has_variant(&enum_name, &value)
                    || (!self.symbols.contains_key(&value) && !is_rhs_builtin(&value))
                {
                    return;
                }
            }
            if let Some(expr) = rhs_expr {
                let mut reported = HashSet::<String>::new();
                self.check_expr_symbols_with_enum_context(expr, &enum_name, span, &mut reported);
                return;
            }
        }

        self.check_rhs_symbols(rhs_expr, rhs, span);
    }

    fn check_expr_symbols_with_enum_context(
        &mut self,
        expr: &Expr,
        enum_name: &str,
        span: &Span,
        reported: &mut HashSet<String>,
    ) {
        match expr {
            Expr::Ident(name) if self.enum_has_variant(enum_name, name) => {}
            Expr::Ternary {
                cond,
                when_true,
                when_false,
            } => {
                self.check_expr_symbols(cond, span, reported);
                self.check_expr_symbols_with_enum_context(when_true, enum_name, span, reported);
                self.check_expr_symbols_with_enum_context(when_false, enum_name, span, reported);
            }
            _ => self.check_expr_symbols(expr, span, reported),
        }
    }

    fn check_expr_symbols(&mut self, expr: &Expr, span: &Span, reported: &mut HashSet<String>) {
        match expr {
            Expr::Ident(name) => self.check_rhs_ident(name, span, reported),
            Expr::IntLiteral(_) | Expr::BoolLiteral(_) => {}
            Expr::Unary { expr, .. } => self.check_expr_symbols(expr, span, reported),
            Expr::Binary { op, lhs, rhs } => {
                self.check_binary_expr_symbols(*op, lhs, rhs, span, reported);
            }
            Expr::Ternary {
                cond,
                when_true,
                when_false,
            } => {
                self.check_expr_symbols(cond, span, reported);
                self.check_expr_symbols(when_true, span, reported);
                self.check_expr_symbols(when_false, span, reported);
            }
            Expr::FieldAccess { base, field } => {
                let label = field_access_label(base, field);
                if self.is_declared_ready_valid_fire_field(&label) {
                    return;
                }
                if self.symbols.contains_key(&label) {
                    return;
                }
                if self.is_known_stream_field_root(base) {
                    self.report_unknown_stream_field(&label, span);
                    return;
                }

                self.check_expr_symbols(base, span, reported);
                self.report_unsupported_field_access(base, field, span);
            }
            Expr::MethodCall {
                receiver,
                method,
                args,
            } => {
                self.check_method_receiver_symbols(receiver, span, reported);
                for arg in args {
                    self.check_expr_symbols(arg, span, reported);
                }
                self.report_unsupported_method_call(receiver, method, span);
            }
            Expr::Call { callee, args } => {
                if is_width_helper(callee) {
                    self.check_width_helper_shape(callee, args, span);
                } else {
                    self.report_unsupported_call(callee, span);
                }
                for arg in args {
                    self.check_expr_symbols(arg, span, reported);
                }
            }
        }
    }

    fn check_binary_expr_symbols(
        &mut self,
        op: BinaryOp,
        lhs: &Expr,
        rhs: &Expr,
        span: &Span,
        reported: &mut HashSet<String>,
    ) {
        if is_enum_equality_op(op) {
            if let Some(enum_name) = self.enum_comparison_context_name(lhs, rhs) {
                self.check_expr_symbols_with_enum_comparison_context(
                    lhs, &enum_name, span, reported,
                );
                self.check_expr_symbols_with_enum_comparison_context(
                    rhs, &enum_name, span, reported,
                );
                return;
            }
        }

        self.check_expr_symbols(lhs, span, reported);
        self.check_expr_symbols(rhs, span, reported);
    }

    fn check_expr_symbols_with_enum_comparison_context(
        &mut self,
        expr: &Expr,
        enum_name: &str,
        span: &Span,
        reported: &mut HashSet<String>,
    ) {
        match expr {
            Expr::Ident(name)
                if self.enum_has_variant(enum_name, name) || !self.symbols.contains_key(name) => {}
            _ => self.check_expr_symbols(expr, span, reported),
        }
    }

    fn report_unsupported_field_access(&mut self, base: &Expr, field: &str, span: &Span) {
        self.error(
            "RVL0603",
            format!(
                "field access `{}` is not supported in the current checker slice",
                field_access_label(base, field)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use a flat signal name for now; stream field semantics will be enabled in a later ready/valid slice.",
        );
    }

    fn report_unsupported_method_call(&mut self, receiver: &Expr, method: &str, span: &Span) {
        self.error(
            "RVL0605",
            format!(
                "method call `{}` is not supported in the current checker slice",
                method_call_label(receiver, method)
            ),
            Some(span.clone()),
        )
        .with_hint(
            "For memory reads use core syntax `read ram[addr] -> reg;` or statement-level sugar `ram.read(addr) -> reg;`; expression-level method calls are not yet supported.",
        );
    }

    fn report_unsupported_call(&mut self, callee: &str, span: &Span) {
        self.error(
            "RVL0606",
            format!("call `{callee}` is not supported in the current checker slice"),
            Some(span.clone()),
        )
        .with_hint(
            "Use `zext`, `sext`, or `trunc` for explicit width changes; arbitrary calls and casts are not supported in RHS expressions.",
        );
    }

    fn report_raw_rhs_fallback(&mut self, lhs: &str, rhs: &str, span: &Span) {
        self.error(
            "RVL0630",
            format!(
                "unsupported raw RHS expression in assignment to `{}`: `{}`; parsed expression is not available and would require raw string fallback",
                lhs, rhs
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Rewrite using supported expression forms (identifiers, literals, arithmetic/shift/bitwise/logical operators, comparisons, ternary, or width helpers). Raw RHS fallback is legacy and will be removed.",
        );
    }

    fn report_raw_memory_addr_fallback(&mut self, mem: &str, addr: &str, span: &Span) {
        self.error(
            "RVL0631",
            format!(
                "unsupported raw memory address expression in access to `{}`: `{}`; parsed expression is not available",
                mem, addr
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use a simple identifier or literal for memory addresses. Expression-level address computation is not yet supported.",
        );
    }

    fn report_raw_assertion_property_fallback(&mut self, property: &str, span: &Span) {
        self.error(
            "RVL0632",
            format!(
                "unsupported raw assertion property expression: `{}`; parsed expression is not available",
                property
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use `assert expr;`, `assert always expr;`, or `assert never expr;` with a supported boolean expression. Complex SVA property sequences are not supported.",
        );
    }
    fn check_method_receiver_symbols(
        &mut self,
        receiver: &Expr,
        span: &Span,
        reported: &mut HashSet<String>,
    ) {
        match receiver {
            Expr::Ident(name) if self.symbols.contains_key(name) => {}
            Expr::Ident(name) => self.check_rhs_ident(name, span, reported),
            _ => self.check_expr_symbols(receiver, span, reported),
        }
    }

    fn report_unsupported_field_target(&mut self, target: Option<&TargetRef>, span: &Span) -> bool {
        let Some(target) = target else {
            return false;
        };
        if !target.has_field_access() {
            return false;
        }
        let label = target.label();
        if self.symbols.contains_key(&label) {
            return false;
        }
        if self.is_known_stream_target_root(target) {
            self.report_unknown_stream_field(&label, span);
            return true;
        }

        self.error(
            "RVL0604",
            format!(
                "field assignment target `{}` is not supported in the current checker slice",
                label
            ),
            Some(span.clone()),
        )
        .with_hint(
            "Use a flat signal target for now; stream field ownership will be enabled in a later ready/valid slice.",
        );
        true
    }

    fn report_unknown_stream_field(&mut self, label: &str, span: &Span) {
        if is_ready_valid_fire_field(label) {
            self.error(
                "RVL0706",
                format!("ready/valid fire helper `{label}` can only be used as an RHS expression"),
                Some(span.clone()),
            )
            .with_hint(
                "Use `stream.fire` on the RHS, or drive `.valid`, `.ready`, and `.data` explicitly.",
            );
            return;
        }

        self.error(
            "RVL0701",
            format!("stream field `{label}` is not declared"),
            Some(span.clone()),
        )
        .with_hint("Use `.valid`, `.ready`, or `.data` on ready_valid streams.");
    }

    fn check_width_helper_shape(&mut self, callee: &str, args: &[Expr], span: &Span) {
        if args.len() != 2 {
            self.error(
                "RVL0601",
                format!("width helper `{callee}` expects exactly 2 arguments"),
                Some(span.clone()),
            )
            .with_hint(width_helper_hint());
            return;
        }

        match &args[1] {
            Expr::IntLiteral(width) if positive_int_literal(width) => {}
            _ => {
                self.error(
                    "RVL0601",
                    format!("width helper `{callee}` requires a positive integer width literal"),
                    Some(span.clone()),
                )
                .with_hint(width_helper_hint());
            }
        }
    }

    fn check_rhs_ident(&mut self, ident: &str, span: &Span, reported: &mut HashSet<String>) {
        if is_rhs_builtin(ident) {
            return;
        }
        if let Some(symbol) = self.symbols.get(ident) {
            if matches!(symbol.kind, SymbolKind::Memory) && reported.insert(ident.to_string()) {
                self.error(
                    "RVL0802",
                    format!("memory `{ident}` cannot be used as a scalar expression"),
                    Some(span.clone()),
                )
                .with_hint("Use `read memory[addr] -> reg;` or `write memory[addr] := data when enable;` in `seq`.");
            }
            return;
        }
        if self.stream_names.contains(ident) {
            if reported.insert(ident.to_string()) {
                self.error(
                    "RVL0704",
                    format!("bare stream `{ident}` cannot be used as a scalar expression"),
                    Some(span.clone()),
                )
                .with_hint("Reference an explicit ready/valid field such as `.valid`, `.ready`, or `.data`.");
            }
            return;
        }
        if reported.insert(ident.to_string()) {
            self.error(
                "RVL0501",
                format!("expression references undeclared symbol `{ident}`"),
                Some(span.clone()),
            )
            .with_hint(format!(
                "Declare `{ident}` or replace it with a declared signal."
            ));
        }
    }

    fn is_known_stream_field_root(&self, expr: &Expr) -> bool {
        field_access_root_ident(expr).is_some_and(|root| self.stream_names.contains(root))
    }

    fn is_known_stream_target_root(&self, target: &TargetRef) -> bool {
        target_root_ident(target).is_some_and(|root| self.stream_names.contains(root))
    }

    fn is_declared_ready_valid_fire_field(&self, label: &str) -> bool {
        ready_valid_fire_stream(label).is_some_and(|stream| self.stream_names.contains(stream))
    }

    fn enum_register_type(&self, lhs: &str) -> Option<String> {
        let symbol = self.symbols.get(lhs)?;
        if symbol.kind != SymbolKind::Reg {
            return None;
        }
        let Type::Custom(enum_name) = &symbol.ty else {
            return None;
        };
        self.enum_types
            .contains_key(enum_name)
            .then(|| enum_name.clone())
    }

    fn enum_comparison_context_name(&self, lhs: &Expr, rhs: &Expr) -> Option<String> {
        self.enum_name_for_expr(lhs)
            .or_else(|| self.enum_name_for_expr(rhs))
    }

    fn enum_name_for_expr(&self, expr: &Expr) -> Option<String> {
        let Expr::Ident(name) = expr else {
            return None;
        };
        self.symbols
            .get(name)
            .and_then(|symbol| self.declared_enum_type_name(&symbol.ty))
            .map(str::to_string)
    }

    fn declared_enum_type_name<'a>(&self, ty: &'a Type) -> Option<&'a str> {
        let Type::Custom(enum_name) = ty else {
            return None;
        };
        self.enum_types
            .contains_key(enum_name)
            .then_some(enum_name.as_str())
    }

    fn enum_has_variant(&self, enum_name: &str, value: &str) -> bool {
        self.enum_types
            .get(enum_name)
            .is_some_and(|enum_info| enum_info.variants.contains_key(value))
    }

    fn enum_variant_list(&self, enum_name: &str) -> String {
        self.enum_types
            .get(enum_name)
            .map(|enum_info| enum_info.variant_order.join(", "))
            .unwrap_or_default()
    }

    fn missing_enum_variants<'a>(
        &self,
        enum_name: &str,
        labels: impl Iterator<Item = &'a String>,
    ) -> Vec<String> {
        let present: HashSet<&str> = labels.map(String::as_str).collect();
        self.enum_types
            .get(enum_name)
            .map(|enum_info| {
                enum_info
                    .variant_order
                    .iter()
                    .filter(|variant| !present.contains(variant.as_str()))
                    .cloned()
                    .collect()
            })
            .unwrap_or_default()
    }

    fn check_clock_reset(&mut self, module: &Module) {
        let mut module_domain: Option<(String, String, Span)> = None;
        for seq in &module.seqs {
            let clock_ty = self.symbols.get(&seq.clock).map(|symbol| symbol.ty.clone());
            match clock_ty {
                Some(Type::Clock) => {}
                Some(_) => {
                    self.error(
                        "RVL0301",
                        format!("clock `{}` is not typed as `clock`", seq.clock),
                        Some(seq.span.clone()),
                    )
                    .with_hint("Declare the clock as `input clk: clock;`.");
                }
                None => {
                    self.error(
                        "RVL0302",
                        format!("clock `{}` is not declared", seq.clock),
                        Some(seq.span.clone()),
                    )
                    .with_hint("Declare the clock as `input clk: clock;`.");
                }
            }

            let reset_ty = self.symbols.get(&seq.reset).map(|symbol| symbol.ty.clone());
            match reset_ty {
                Some(Type::Reset) => {}
                Some(_) => {
                    self.error(
                        "RVL0307",
                        format!("reset `{}` is not typed as `reset`", seq.reset),
                        Some(seq.span.clone()),
                    )
                    .with_hint("Declare the reset as `input rst: reset;`.");
                }
                None => {
                    self.error(
                        "RVL0308",
                        format!("reset `{}` is not declared", seq.reset),
                        Some(seq.span.clone()),
                    )
                    .with_hint("Declare the reset as `input rst: reset;`.");
                }
            }

            if let Some((clock, reset, first_span)) = &module_domain {
                if seq.clock != *clock || seq.reset != *reset {
                    self.error(
                        "RVL0309",
                        format!(
                            "seq block uses clock/reset domain `{}`/`{}`, but module domain is `{clock}`/`{reset}`",
                            seq.clock, seq.reset
                        ),
                        Some(seq.span.clone()),
                    )
                    .with_hint(format!(
                        "Keep one clock/reset domain per module in the current profile, or split logic from the domain first declared near line {} into a separate module.",
                        first_span.line
                    ));
                }
            } else {
                module_domain = Some((seq.clock.clone(), seq.reset.clone(), seq.span.clone()));
            }
        }
    }

    fn error(
        &mut self,
        code: impl Into<String>,
        message: impl Into<String>,
        span: Option<Span>,
    ) -> &mut Diagnostic {
        self.diagnostics
            .push(Diagnostic::error(code, message, span));
        self.diagnostics.last_mut().expect("diagnostic just pushed")
    }
}

fn is_fixed_fifo_candidate(module: &Module) -> bool {
    let targeted_fifo = matches!(
        module.name.as_str(),
        "SyncFifo"
            | "FifoBadFullCondition"
            | "FifoBadEmptyCondition"
            | "FifoPushMissingMemoryWrite"
            | "FifoPopMissingRptrAdvance"
    );
    if !targeted_fifo {
        return false;
    }
    let has_stream = |name: &str, direction| {
        module
            .streams
            .iter()
            .any(|stream| stream.name == name && stream.direction == direction)
    };
    has_stream("in", Direction::Input)
        && has_stream("out", Direction::Output)
        && module.memories.iter().any(|memory| memory.name == "data")
        && module.regs.iter().any(|reg| reg.name == "rptr")
        && module.regs.iter().any(|reg| reg.name == "wptr")
        && module.regs.iter().any(|reg| reg.name == "count")
}

fn seq_memory_writes(seq: &ravel_ast::SeqBlock) -> Vec<&ravel_ast::MemoryWrite> {
    let mut writes: Vec<&ravel_ast::MemoryWrite> = seq.memory_writes.iter().collect();
    for when in &seq.whens {
        collect_when_memory_writes(when, &mut writes);
    }
    for seq_match in &seq.matches {
        for arm in &seq_match.arms {
            collect_match_arm_memory_writes(arm, &mut writes);
        }
    }
    writes
}

fn collect_when_memory_writes<'a>(
    when: &'a ravel_ast::SeqWhen,
    writes: &mut Vec<&'a ravel_ast::MemoryWrite>,
) {
    writes.extend(when.memory_writes.iter());
    writes.extend(when.else_memory_writes.iter());
    for nested in &when.whens {
        collect_when_memory_writes(nested, writes);
    }
    for nested in &when.else_whens {
        collect_when_memory_writes(nested, writes);
    }
}

fn collect_match_arm_memory_writes<'a>(
    arm: &'a ravel_ast::SeqMatchArm,
    writes: &mut Vec<&'a ravel_ast::MemoryWrite>,
) {
    writes.extend(arm.memory_writes.iter());
    for when in &arm.whens {
        collect_when_memory_writes(when, writes);
    }
}

fn seq_memory_reads(seq: &ravel_ast::SeqBlock) -> Vec<&ravel_ast::MemoryRead> {
    let mut reads: Vec<&ravel_ast::MemoryRead> = seq.memory_reads.iter().collect();
    for when in &seq.whens {
        collect_when_memory_reads(when, &mut reads);
    }
    for seq_match in &seq.matches {
        for arm in &seq_match.arms {
            collect_match_arm_memory_reads(arm, &mut reads);
        }
    }
    reads
}

fn collect_when_memory_reads<'a>(
    when: &'a ravel_ast::SeqWhen,
    reads: &mut Vec<&'a ravel_ast::MemoryRead>,
) {
    reads.extend(when.memory_reads.iter());
    reads.extend(when.else_memory_reads.iter());
    for nested in &when.whens {
        collect_when_memory_reads(nested, reads);
    }
    for nested in &when.else_whens {
        collect_when_memory_reads(nested, reads);
    }
}

fn collect_match_arm_memory_reads<'a>(
    arm: &'a ravel_ast::SeqMatchArm,
    reads: &mut Vec<&'a ravel_ast::MemoryRead>,
) {
    reads.extend(arm.memory_reads.iter());
    for when in &arm.whens {
        collect_when_memory_reads(when, reads);
    }
}

fn seq_assign_rhs<'a>(module: &'a Module, lhs: &str) -> Option<&'a Expr> {
    module
        .seqs
        .iter()
        .flat_map(seq_assigns)
        .find(|assign| assign.lhs == lhs)
        .and_then(|assign| assign.rhs_expr.as_ref())
}

fn seq_assign_span<'a>(module: &'a Module, lhs: &str) -> Option<&'a Span> {
    module
        .seqs
        .iter()
        .flat_map(seq_assigns)
        .find(|assign| assign.lhs == lhs)
        .map(|assign| &assign.span)
}

fn seq_assigns(seq: &ravel_ast::SeqBlock) -> Vec<&ravel_ast::SeqAssign> {
    let mut assigns: Vec<&ravel_ast::SeqAssign> = seq.assigns.iter().collect();
    for when in &seq.whens {
        collect_when_assigns(when, &mut assigns);
    }
    for seq_match in &seq.matches {
        for arm in &seq_match.arms {
            collect_match_arm_assigns(arm, &mut assigns);
        }
    }
    assigns
}

fn collect_when_assigns<'a>(
    when: &'a ravel_ast::SeqWhen,
    assigns: &mut Vec<&'a ravel_ast::SeqAssign>,
) {
    assigns.extend(when.assigns.iter());
    assigns.extend(when.else_assigns.iter());
    for nested in &when.whens {
        collect_when_assigns(nested, assigns);
    }
    for nested in &when.else_whens {
        collect_when_assigns(nested, assigns);
    }
}

fn collect_match_arm_assigns<'a>(
    arm: &'a ravel_ast::SeqMatchArm,
    assigns: &mut Vec<&'a ravel_ast::SeqAssign>,
) {
    assigns.extend(arm.assigns.iter());
    for when in &arm.whens {
        collect_when_assigns(when, assigns);
    }
}

fn expr_is_count_lt_depth_ternary(expr: &Expr) -> bool {
    matches!(
        expr,
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } if expr_is_binary_ident_ident(cond, BinaryOp::Lt, "count", "DEPTH")
            && expr_is_int(when_true, "1")
            && expr_is_int(when_false, "0")
    )
}

fn expr_is_count_nonzero_ternary(expr: &Expr) -> bool {
    matches!(
        expr,
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } if expr_is_binary_ident_int(cond, BinaryOp::NotEq, "count", "0")
            && expr_is_int(when_true, "1")
            && expr_is_int(when_false, "0")
    )
}

fn expr_is_fifo_count_delta(expr: &Expr) -> bool {
    let Expr::Binary {
        op: BinaryOp::Sub,
        lhs,
        rhs,
    } = expr
    else {
        return false;
    };
    expr_contains_ident(lhs, "count")
        && expr_contains_field(lhs, "in", "fire")
        && expr_contains_field(rhs, "out", "fire")
}

fn expr_has_binary_add_ident(expr: &Expr, ident: &str) -> bool {
    matches!(
        expr,
        Expr::Binary {
            op: BinaryOp::Add,
            lhs,
            rhs,
        } if expr_contains_ident(lhs, ident) && expr_is_int(rhs, "1")
    )
}

fn expr_is_binary_ident_ident(expr: &Expr, op: BinaryOp, lhs_ident: &str, rhs_ident: &str) -> bool {
    matches!(
        expr,
        Expr::Binary { op: actual, lhs, rhs }
            if *actual == op
                && expr_is_ident(Some(lhs.as_ref()), lhs_ident)
                && expr_is_ident(Some(rhs.as_ref()), rhs_ident)
    )
}

fn expr_is_binary_ident_int(expr: &Expr, op: BinaryOp, lhs_ident: &str, rhs_lit: &str) -> bool {
    matches!(
        expr,
        Expr::Binary { op: actual, lhs, rhs }
            if *actual == op && expr_is_ident(Some(lhs.as_ref()), lhs_ident) && expr_is_int(rhs, rhs_lit)
    )
}

fn expr_is_ident(expr: Option<&Expr>, ident: &str) -> bool {
    matches!(expr, Some(Expr::Ident(name)) if name == ident)
}

fn expr_is_int(expr: &Expr, literal: &str) -> bool {
    matches!(expr, Expr::IntLiteral(value) if value == literal)
}

fn expr_is_field(expr: Option<&Expr>, base_name: &str, field_name: &str) -> bool {
    matches!(
        expr,
        Some(Expr::FieldAccess { base, field })
            if field == field_name && matches!(base.as_ref(), Expr::Ident(name) if name == base_name)
    )
}

fn expr_contains_ident(expr: &Expr, ident: &str) -> bool {
    match expr {
        Expr::Ident(name) => name == ident,
        Expr::Unary { expr, .. } => expr_contains_ident(expr, ident),
        Expr::Binary { lhs, rhs, .. } => {
            expr_contains_ident(lhs, ident) || expr_contains_ident(rhs, ident)
        }
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => {
            expr_contains_ident(cond, ident)
                || expr_contains_ident(when_true, ident)
                || expr_contains_ident(when_false, ident)
        }
        Expr::FieldAccess { base, .. } => expr_contains_ident(base, ident),
        Expr::MethodCall { receiver, args, .. } => {
            expr_contains_ident(receiver, ident)
                || args.iter().any(|arg| expr_contains_ident(arg, ident))
        }
        Expr::Call { args, .. } => args.iter().any(|arg| expr_contains_ident(arg, ident)),
        Expr::IntLiteral(_) | Expr::BoolLiteral(_) => false,
    }
}

fn expr_contains_field(expr: &Expr, base_name: &str, field_name: &str) -> bool {
    match expr {
        Expr::FieldAccess { base, field } => {
            field == field_name && matches!(base.as_ref(), Expr::Ident(name) if name == base_name)
        }
        Expr::Unary { expr, .. } => expr_contains_field(expr, base_name, field_name),
        Expr::Binary { lhs, rhs, .. } => {
            expr_contains_field(lhs, base_name, field_name)
                || expr_contains_field(rhs, base_name, field_name)
        }
        Expr::Ternary {
            cond,
            when_true,
            when_false,
        } => {
            expr_contains_field(cond, base_name, field_name)
                || expr_contains_field(when_true, base_name, field_name)
                || expr_contains_field(when_false, base_name, field_name)
        }
        Expr::MethodCall { receiver, args, .. } => {
            expr_contains_field(receiver, base_name, field_name)
                || args
                    .iter()
                    .any(|arg| expr_contains_field(arg, base_name, field_name))
        }
        Expr::Call { args, .. } => args
            .iter()
            .any(|arg| expr_contains_field(arg, base_name, field_name)),
        Expr::Ident(_) | Expr::IntLiteral(_) | Expr::BoolLiteral(_) => false,
    }
}

fn rhs_identifiers(expr: &str) -> Vec<&str> {
    let bytes = expr.as_bytes();
    let mut identifiers = Vec::new();
    let mut i = 0;

    while i < bytes.len() {
        let c = bytes[i] as char;

        if c.is_ascii_digit() {
            i += 1;
            while i < bytes.len() {
                let next = bytes[i] as char;
                if next.is_ascii_alphanumeric() || next == '_' || next == '\'' {
                    i += 1;
                } else {
                    break;
                }
            }
            continue;
        }

        if is_ident_start(c) {
            let start = i;
            i += 1;
            while i < bytes.len() && is_ident_continue(bytes[i] as char) {
                i += 1;
            }
            identifiers.push(&expr[start..i]);
            continue;
        }

        i += 1;
    }

    identifiers
}

fn is_ident_start(c: char) -> bool {
    c.is_ascii_alphabetic() || c == '_'
}

fn is_ident_continue(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

fn expr_has_self_hold_branch(expr: &Expr, reg: &str) -> bool {
    match expr {
        Expr::Ident(name) => name == reg,
        Expr::Ternary {
            when_true,
            when_false,
            ..
        } => {
            expr_has_self_hold_branch(when_true, reg) || expr_has_self_hold_branch(when_false, reg)
        }
        _ => false,
    }
}

fn mutually_exclusive_union(then_owners: &OwnerSet, else_owners: &OwnerSet) -> OwnerSet {
    let mut owners = OwnerSet::default();
    for (name, span) in then_owners.iter() {
        owners.insert_if_absent(name.to_string(), span.clone());
    }
    for (name, span) in else_owners.iter() {
        owners.insert_if_absent(name.to_string(), span.clone());
    }
    owners
}

fn merge_owner_sets_silently(owners: &mut OwnerSet, additions: &OwnerSet) {
    for (name, span) in additions.iter() {
        owners.insert_if_absent(name.to_string(), span.clone());
    }
}

fn is_width_helper(ident: &str) -> bool {
    matches!(ident, "zext" | "sext" | "trunc")
}

fn positive_int_literal(value: &str) -> bool {
    positive_width_literal(value).is_some()
}

fn width_helper_hint() -> &'static str {
    "Use `zext(expr, width)`, `sext(expr, width)`, or `trunc(expr, width)` with a positive integer width literal."
}

fn width_helper_literal(args: &[Expr]) -> Option<u32> {
    let [_, Expr::IntLiteral(width)] = args else {
        return None;
    };
    positive_width_literal(width)
}

fn positive_width_literal(value: &str) -> Option<u32> {
    let value = ravel_ir::parse_int_literal(value)?.unsigned_value()?;
    u32::try_from(value).ok().filter(|width| *width > 0)
}

fn field_access_label(base: &Expr, field: &str) -> String {
    match base {
        Expr::Ident(name) => format!("{name}.{field}"),
        Expr::FieldAccess {
            base,
            field: parent,
        } => {
            format!("{}.{}", field_access_label(base, parent), field)
        }
        _ => format!("<expr>.{field}"),
    }
}

fn field_access_root_ident(expr: &Expr) -> Option<&str> {
    match expr {
        Expr::Ident(name) => Some(name),
        Expr::FieldAccess { base, .. } => field_access_root_ident(base),
        _ => None,
    }
}

fn ready_field_expr_label(expr: &Expr) -> Option<String> {
    let Expr::FieldAccess { base, field } = expr else {
        return None;
    };
    if field != "ready" {
        return None;
    }
    let Expr::Ident(stream) = base.as_ref() else {
        return None;
    };
    Some(format!("{stream}.ready"))
}

fn ready_cycle_label(cycle: &[String]) -> String {
    let mut labels = cycle.to_vec();
    if let Some(first) = cycle.first() {
        labels.push(first.clone());
    }
    labels.join(" -> ")
}

fn comb_cycle_path_to_start(
    start: &str,
    node: &str,
    graph: &HashMap<String, Vec<String>>,
    seen: &mut HashSet<String>,
    path: &mut Vec<String>,
) -> Option<Vec<String>> {
    for dependency in graph.get(node).into_iter().flatten() {
        if !graph.contains_key(dependency) {
            continue;
        }
        if dependency.as_str() == start {
            let mut cycle = path.clone();
            cycle.push(dependency.clone());
            return Some(cycle);
        }
        if seen.insert(dependency.clone()) {
            path.push(dependency.clone());
            if let Some(cycle) = comb_cycle_path_to_start(start, dependency, graph, seen, path) {
                return Some(cycle);
            }
            path.pop();
        }
    }
    None
}

fn method_call_label(receiver: &Expr, method: &str) -> String {
    match receiver {
        Expr::Ident(name) => format!("{name}.{method}"),
        Expr::FieldAccess { base, field } => {
            format!("{}.{}", field_access_label(base, field), method)
        }
        _ => format!("<expr>.{method}"),
    }
}

fn target_root_ident(target: &TargetRef) -> Option<&str> {
    match target {
        TargetRef::Ident(name) => Some(name),
        TargetRef::FieldAccess { base, .. } => target_root_ident(base),
    }
}

fn unsigned_target_width(ty: &Type) -> Option<u32> {
    match ty {
        Type::Bit => Some(1),
        Type::UInt(width) => Some(*width),
        _ => None,
    }
}

fn is_memory_element_type(ty: &Type) -> bool {
    matches!(
        type_family(ty),
        Some(TypeFamily::SingleBit | TypeFamily::UInt(_) | TypeFamily::Int(_))
    )
}

fn address_width_for_depth(depth: u32) -> u32 {
    let slots = depth.saturating_sub(1);
    if slots == 0 {
        1
    } else {
        u32::BITS - slots.leading_zeros()
    }
}

fn reset_literal_fits_type(value: &str, ty: &Type) -> Option<bool> {
    match ty {
        Type::Bit => Some(int_literal_fits_unsigned_reset_width(value, 1)),
        Type::UInt(width) => Some(int_literal_fits_unsigned_reset_width(value, *width)),
        Type::Int(width) => Some(int_literal_fits_signed_width(value, *width)),
        _ => None,
    }
}

fn int_literal_fits_unsigned_reset_width(value: &str, width: u32) -> bool {
    if value.starts_with('-') {
        return false;
    }
    int_literal_fits_unsigned_width(value, width)
}

fn arithmetic_result_type(lhs: &Type, rhs: &Type) -> Option<Type> {
    match (type_family(lhs)?, type_family(rhs)?) {
        (TypeFamily::SingleBit, TypeFamily::SingleBit) => Some(Type::Bit),
        (TypeFamily::UInt(lhs), TypeFamily::UInt(rhs)) if lhs == rhs => Some(Type::UInt(lhs)),
        (TypeFamily::Int(lhs), TypeFamily::Int(rhs)) if lhs == rhs => Some(Type::Int(lhs)),
        _ => None,
    }
}

fn bitwise_result_type(lhs: &Type, rhs: &Type) -> Option<Type> {
    match (type_family(lhs)?, type_family(rhs)?) {
        (TypeFamily::SingleBit, TypeFamily::SingleBit) => Some(Type::Bit),
        (TypeFamily::UInt(lhs), TypeFamily::UInt(rhs)) if lhs == rhs => Some(Type::UInt(lhs)),
        (TypeFamily::Int(lhs), TypeFamily::Int(rhs)) if lhs == rhs => Some(Type::Int(lhs)),
        _ => None,
    }
}

fn is_integer_operand_type(ty: &Type) -> bool {
    matches!(
        type_family(ty),
        Some(TypeFamily::SingleBit | TypeFamily::UInt(_) | TypeFamily::Int(_))
    )
}

fn is_unsigned_shift_amount_type(ty: &Type) -> bool {
    matches!(
        type_family(ty),
        Some(TypeFamily::SingleBit | TypeFamily::UInt(_))
    )
}

fn comparable_operand_types(lhs: &Type, rhs: &Type) -> bool {
    match (type_family(lhs), type_family(rhs)) {
        (Some(TypeFamily::SingleBit), Some(TypeFamily::SingleBit)) => true,
        (Some(TypeFamily::UInt(lhs)), Some(TypeFamily::UInt(rhs))) => lhs == rhs,
        (Some(TypeFamily::Int(lhs)), Some(TypeFamily::Int(rhs))) => lhs == rhs,
        _ => false,
    }
}

fn is_boolean_operand_type(ty: &Type) -> bool {
    matches!(
        type_family(ty),
        Some(TypeFamily::SingleBit | TypeFamily::Bool)
    )
}

fn is_ternary_condition_type(ty: &Type) -> bool {
    is_boolean_operand_type(ty)
}

fn ternary_branch_result_type(when_true: &Type, when_false: &Type) -> Option<Type> {
    if let (Type::Custom(lhs), Type::Custom(rhs)) = (when_true, when_false) {
        return (lhs == rhs).then(|| Type::Custom(lhs.clone()));
    }

    match (type_family(when_true)?, type_family(when_false)?) {
        (TypeFamily::SingleBit, TypeFamily::SingleBit) => Some(Type::Bit),
        (TypeFamily::Bool, TypeFamily::Bool) => Some(Type::Bool),
        (TypeFamily::UInt(lhs), TypeFamily::UInt(rhs)) if lhs == rhs => Some(Type::UInt(lhs)),
        (TypeFamily::Int(lhs), TypeFamily::Int(rhs)) if lhs == rhs => Some(Type::Int(lhs)),
        _ => None,
    }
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

fn int_literal_fits_unsigned_width(value: &str, width: u32) -> bool {
    let Some(value) =
        ravel_ir::parse_int_literal(value).and_then(|literal| literal.unsigned_value())
    else {
        return false;
    };
    if width == 0 {
        return false;
    }
    if width >= 128 {
        return true;
    }
    value <= ((1u128 << width) - 1)
}

fn int_literal_fits_context_type(value: &str, ty: &Type) -> Option<bool> {
    match type_family(ty)? {
        TypeFamily::SingleBit => Some(int_literal_fits_unsigned_width(value, 1)),
        TypeFamily::UInt(width) => Some(int_literal_fits_unsigned_width(value, width)),
        TypeFamily::Int(width) => Some(int_literal_fits_signed_width(value, width)),
        TypeFamily::Bool | TypeFamily::Clock | TypeFamily::Reset => None,
    }
}

fn int_literal_fits_signed_width(value: &str, width: u32) -> bool {
    let Some(value) = ravel_ir::parse_int_literal(value).and_then(|literal| literal.signed_value())
    else {
        return false;
    };
    if width == 0 {
        return false;
    }
    if width >= 128 {
        return true;
    }
    let min = -(1i128 << (width - 1));
    let max = (1i128 << (width - 1)) - 1;
    (min..=max).contains(&value)
}

fn type_label(ty: &Type) -> String {
    match ty {
        Type::Bit => "bit".to_string(),
        Type::Bool => "bool".to_string(),
        Type::Clock => "clock".to_string(),
        Type::Reset => "reset".to_string(),
        Type::UInt(width) => format!("u{width}"),
        Type::Int(width) => format!("i{width}"),
        Type::Custom(name) | Type::Raw(name) => name.clone(),
    }
}

fn symbol_kind_label(kind: &SymbolKind) -> &'static str {
    match kind {
        SymbolKind::Input => "input",
        SymbolKind::Output => "output",
        SymbolKind::Wire => "wire",
        SymbolKind::Reg => "register",
        SymbolKind::Param => "parameter",
        SymbolKind::Memory => "memory",
        SymbolKind::StreamField { .. } => "stream field",
    }
}

fn simple_ident_rhs(rhs_expr: Option<&Expr>, rhs: &str) -> Option<String> {
    if let Some(Expr::Ident(name)) = rhs_expr {
        return Some(name.clone());
    }
    let trimmed = rhs.trim();
    if is_simple_ident(trimmed) {
        Some(trimmed.to_string())
    } else {
        None
    }
}

fn is_simple_ident(value: &str) -> bool {
    let mut chars = value.chars();
    let Some(first) = chars.next() else {
        return false;
    };
    if !(first.is_ascii_alphabetic() || first == '_') {
        return false;
    }
    chars.all(|ch| ch.is_ascii_alphanumeric() || ch == '_')
}

#[cfg(test)]
mod tests {
    use super::*;

    fn diagnostics_for(source: &str) -> Vec<Diagnostic> {
        let module =
            ravel_parser::parse_module(source, "test.rvl").expect("checker fixture should parse");
        check_module(&module)
    }

    fn compile_unit_diagnostics_for(source: &str) -> Vec<Diagnostic> {
        let modules = ravel_parser::parse_modules(source, "test.rvl")
            .expect("compile-unit checker fixture should parse");
        check_compile_unit(&modules)
    }

    fn codes(diagnostics: &[Diagnostic]) -> Vec<&str> {
        diagnostics
            .iter()
            .map(|diagnostic| diagnostic.code.as_str())
            .collect()
    }

    #[test]
    fn accepts_counter_mvp_subset() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/counter.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_valid_module_instance_connections() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Stage {
  param WIDTH: u8 = 8;
  input clk: clock;
  input rst: reset;
  input x: u8;
  output y: u8;
  reg acc: u8 reset 0;

  drive y = x;
}

module Top {
  input clk: clock;
  input rst: reset;
  input in_data: u8;
  output out_data: u8;

  instance stage0: Stage {
    param WIDTH = 8;
    connect clk = clk;
    connect rst = rst;
    connect x = in_data;
    connect y = out_data;
  }
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected valid instance to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_instance_port_connections_to_internal_wires() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Child {
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u8;
  output y: u8;

  wire mid: u8;

  instance child0: Child {
    connect a = a;
    connect y = mid;
  }

  drive y = mid;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected instance wire connection to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_instance_missing_port_connection() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Child {
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u8;
  output y: u8;

  instance child0: Child {
    connect a = a;
  }

  drive y = 0;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0903"),
            "expected missing instance connection diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_valid_stream_instance_connections() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Pass {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected stream instance to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_instance_direction_mismatch() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Child {
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u8;
  output y: u8;

  instance child0: Child {
    connect a = y;
    connect y = y;
  }

  drive y = 0;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0906"),
            "expected instance direction diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_instance_type_mismatch() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Child {
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u16;
  output y: u8;

  instance child0: Child {
    connect a = a;
    connect y = y;
  }

  drive y = 0;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0907"),
            "expected instance type diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_instance_param_mismatch() {
        let diagnostics = compile_unit_diagnostics_for(
            r#"
module Child {
  param WIDTH: u2 = 2;
  input a: u8;
  output y: u8;

  drive y = a;
}

module Top {
  input a: u8;
  output y: u8;

  instance child0: Child {
    param WIDTH = 7;
    connect a = a;
    connect y = y;
  }

  drive y = 0;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0909"),
            "expected instance param mismatch diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_enum_reg_reset_variant() {
        let diagnostics = diagnostics_for(
            r#"
module EnumStateReset {
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  reg state: State reset Idle;

  drive y = 0;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected enum reset variant to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_enum_reg_direct_variant_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module EnumStateAssign {
  input clk: clock;
  input rst: reset;
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  reg state: State reset Idle;
  reg next: State reset Busy;

  seq on rising(clk) reset rst {
    state := Busy;
    next := state;
  }

  drive y = 0;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected enum assignment to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_match_minimal_fsm_surface() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/fsm_minimal.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected minimal match/FSM surface to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_match_memory_surface_when_operations_are_valid() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/fsm_memory.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected match memory surface to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_match_guarded_memory_surface_when_operations_are_valid() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/fsm_memory_guarded.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected guarded match memory surface to check, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_seq_match_subject_and_case_label_errors() {
        let bad_subject = diagnostics_for(
            r#"
module BadMatchSubject {
  input clk: clock;
  input rst: reset;
  input state: u2;
  output y: bit;
  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    match state {
      default => {
        r := 0;
      }
    }
  }

  drive y = r;
}
"#,
        );
        assert!(codes(&bad_subject).contains(&"RVL0311"));

        let unknown_label = diagnostics_for(
            r#"
module UnknownMatchLabel {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Done => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&unknown_label).contains(&"RVL0312"));

        let duplicate_label = diagnostics_for(
            r#"
module DuplicateMatchLabel {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        state := Busy;
      }
      Idle => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&duplicate_label).contains(&"RVL0313"));
    }

    #[test]
    fn reports_seq_match_non_exhaustive_error() {
        let diagnostics = diagnostics_for(
            r#"
module NonExhaustiveMatch {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        state := Busy;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&diagnostics).contains(&"RVL0314"));
    }

    #[test]
    fn reports_seq_match_branch_assignment_errors() {
        let bad_target = diagnostics_for(
            r#"
module BadMatchBranchTarget {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        y := 0;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&bad_target).contains(&"RVL0303"));

        let bad_enum_variant = diagnostics_for(
            r#"
module BadMatchBranchEnum {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        state := Done;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&bad_enum_variant).contains(&"RVL0105"));
    }

    #[test]
    fn reports_seq_match_branch_assignment_owner_errors() {
        let duplicate_in_arm = diagnostics_for(
            r#"
module DuplicateMatchBranchAssignment {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        state := Busy;
        state := Idle;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&duplicate_in_arm).contains(&"RVL0305"));

        let cross_arm_assignments = diagnostics_for(
            r#"
module CrossArmAssignments {
  input clk: clock;
  input rst: reset;
  output y: bit;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        state := Busy;
      }
      Busy => {
        state := Idle;
      }
    }
  }

  drive y = 0;
}
"#,
        );
        assert!(!codes(&cross_arm_assignments).contains(&"RVL0305"));
    }

    #[test]
    fn reports_seq_match_branch_memory_errors() {
        let data_mismatch = diagnostics_for(
            r#"
module MatchMemoryDataMismatch {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u16;
  output y: u32;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        write ram[addr] := wdata when 1;
        state := Busy;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = rdata;
}
"#,
        );
        assert!(codes(&data_mismatch).contains(&"RVL0804"));

        let duplicate_write = diagnostics_for(
            r#"
module MatchMemoryDuplicateWrite {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u32;
  output y: u32;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        write ram[addr] := wdata when 1;
        write ram[addr] := wdata when 1;
        state := Busy;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = rdata;
}
"#,
        );
        assert!(codes(&duplicate_write).contains(&"RVL0807"));

        let cross_arm_writes = diagnostics_for(
            r#"
module MatchMemoryCrossArmWrites {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u32;
  output y: u32;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        write ram[addr] := wdata when 1;
        state := Busy;
      }
      Busy => {
        write ram[addr] := wdata when 1;
        state := Idle;
      }
    }
  }

  drive y = rdata;
}
"#,
        );
        assert!(!codes(&cross_arm_writes).contains(&"RVL0807"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_memory_enable_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_memory_enable.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0805"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_memory_address_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_memory_address.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0803"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_memory_read_target_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_memory_read_target.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0806"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_unknown_memory_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_memory_unknown.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0802"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_memory_write_data_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_memory_write_data.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0804"));
    }

    #[test]
    fn reports_seq_match_guarded_branch_duplicate_memory_write_error() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0807"));
    }

    #[test]
    fn reports_duplicate_enum_declarations_and_variants() {
        let duplicate_enum = diagnostics_for(
            r#"
module DuplicateEnumDecl {
  enum State {
    Idle,
  }

  enum State {
    Busy,
  }

  output y: bit;
  drive y = 0;
}
"#,
        );
        assert!(codes(&duplicate_enum).contains(&"RVL0101"));

        let duplicate_variant = diagnostics_for(
            r#"
module DuplicateEnumVariant {
  enum State {
    Idle,
    Idle,
  }

  output y: bit;
  drive y = 0;
}
"#,
        );
        assert!(codes(&duplicate_variant).contains(&"RVL0101"));
    }

    #[test]
    fn reports_enum_reg_type_and_reset_errors() {
        let unknown_type = diagnostics_for(
            r#"
module UnknownEnumRegType {
  output y: bit;
  reg state: MissingState reset Idle;

  drive y = 0;
}
"#,
        );
        assert!(codes(&unknown_type).contains(&"RVL0103"));

        let bad_reset = diagnostics_for(
            r#"
module BadEnumResetVariant {
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  reg state: State reset Done;

  drive y = 0;
}
"#,
        );
        assert!(codes(&bad_reset).contains(&"RVL0104"));

        let bad_assignment = diagnostics_for(
            r#"
module BadEnumAssignmentVariant {
  input clk: clock;
  input rst: reset;
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  reg state: State reset Idle;

  seq on rising(clk) reset rst {
    state := Done;
  }

  drive y = 0;
}
"#,
        );
        assert!(codes(&bad_assignment).contains(&"RVL0105"));
        assert!(
            !codes(&bad_assignment).contains(&"RVL0501"),
            "bad enum variant should use enum assignment diagnostics, got {bad_assignment:#?}"
        );
    }

    #[test]
    fn reports_missing_output_drive() {
        let diagnostics =
            diagnostics_for(include_str!("../../../examples/invalid/missing_drive.rvl"));

        assert!(codes(&diagnostics).contains(&"RVL0201"));
    }

    #[test]
    fn reports_seq_assignment_to_non_register() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_reg_assignment.rvl"
        ));

        assert!(codes(&diagnostics).contains(&"RVL0303"));
    }

    #[test]
    fn reports_duplicate_seq_assignment_without_multi_seq_noise() {
        let diagnostics = diagnostics_for(
            r#"
module DuplicateSeqAssignment {
  input clk: clock;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;

  seq on rising(clk) reset rst {
    r := r;
    r := 0;
  }

  drive y = r;
}
"#,
        );
        let codes = codes(&diagnostics);

        assert!(
            codes.contains(&"RVL0305"),
            "expected duplicate seq assignment diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes.contains(&"RVL0306"),
            "same-block duplicate assignment should not also report multi-seq assignment"
        );
    }

    #[test]
    fn accepts_seq_when_else_cross_branch_assignment_owner() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/seq_when_else.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_seq_when_else_duplicate_assignment_in_one_branch() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/seq_when_else_duplicate_assignment.rvl"
        ));
        let codes = codes(&diagnostics);

        assert!(
            codes.contains(&"RVL0305"),
            "expected duplicate assignment diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes.contains(&"RVL0306"),
            "same-block duplicate branch assignment should not report multi-seq assignment"
        );
    }

    #[test]
    fn reports_top_level_and_when_else_assignment_conflict() {
        let diagnostics = diagnostics_for(
            r#"
module TopLevelWhenElseConflict {
  input clk: clock;
  input rst: reset;
  input cond: bit;
  output y: bit;

  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    r := 0;
    when cond {
      r := 1;
    } else {
      r := 0;
    }
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0305"),
            "expected top-level/control owner conflict, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_when_else_cross_branch_memory_owners() {
        let diagnostics = diagnostics_for(
            r#"
module WhenElseMemoryOwners {
  input clk: clock;
  input rst: reset;
  input cond: bit;
  input wen: bit;
  input addr_a: u4;
  input addr_b: u4;
  input wdata: u8;
  output y: u8;

  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    when cond {
      write ram[addr_a] := wdata when wen;
      read ram[addr_a] -> rdata;
    } else {
      write ram[addr_b] := wdata when wen;
      read ram[addr_b] -> rdata;
    }
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_nested_seq_when_assignment_owner() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/nested_seq_when.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_deep_nested_seq_when_assignment_owner() {
        let diagnostics =
            diagnostics_for(include_str!("../../../examples/deep_nested_seq_when.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_else_if_branch_assignment_owner() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/seq_else_if.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_nested_seq_when_memory_operations() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/nested_sync_memory.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_nested_seq_when_memory_parent_child_conflict() {
        let diagnostics = diagnostics_for(
            r#"
module NestedMemoryConflict {
  input clk: clock;
  input rst: reset;
  input fire: bit;
  input gate: bit;
  input wen: bit;
  input addr: u4;
  input wdata: u8;
  output y: u8;

  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    when fire {
      write ram[addr] := wdata when wen;
      when gate {
        write ram[addr] := wdata when wen;
      }
      read ram[addr] -> rdata;
    }
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0807"),
            "expected duplicate nested memory owner diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_nested_seq_when_parent_child_assignment_conflict() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/nested_seq_when_duplicate_assignment.rvl"
        ));
        let codes = codes(&diagnostics);

        assert!(
            codes.contains(&"RVL0305"),
            "expected duplicate assignment diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes.contains(&"RVL0306"),
            "same-block nested duplicate should not report multi-seq assignment"
        );
    }

    #[test]
    fn reports_nested_seq_when_bad_condition_type() {
        let diagnostics = diagnostics_for(
            r#"
module NestedBadCondition {
  input clk: clock;
  input rst: reset;
  input cond: bit;
  input wide: u8;
  output y: bit;

  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    when cond {
      when wide {
        r := 1;
      }
    }
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0310"),
            "expected nested bad condition diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_undeclared_drive_rhs_symbol() {
        let diagnostics = diagnostics_for(
            r#"
module UnknownDriveRhs {
  output y: u1;

  drive y = missing;
}
"#,
        );

        assert!(codes(&diagnostics).contains(&"RVL0501"));
    }

    #[test]
    fn reports_undeclared_seq_rhs_symbol() {
        let diagnostics = diagnostics_for(
            r#"
module UnknownSeqRhs {
  input clk: clock;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;

  seq on rising(clk) reset rst {
    r := missing;
  }

  drive y = r;
}
"#,
        );

        assert!(codes(&diagnostics).contains(&"RVL0501"));
    }

    #[test]
    fn accepts_declared_rhs_symbols_and_width_helpers() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/saturating_add.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_ready_valid_passthrough_fields() {
        let diagnostics = diagnostics_for(
            r#"
module ReadyValidPass {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected ready/valid passthrough to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_missing_ready_valid_field_drive() {
        let diagnostics = diagnostics_for(
            r#"
module MissingReadyValidFieldDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0703"),
            "expected missing stream field drive diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ready_valid_wrong_direction_drive() {
        let diagnostics = diagnostics_for(
            r#"
module ReadyValidWrongDirectionDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.ready = in.valid;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0702"),
            "expected wrong-direction stream field diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_duplicate_ready_valid_field_drive() {
        let diagnostics = diagnostics_for(
            r#"
module DuplicateReadyValidFieldDrive {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.valid = in.valid;
  drive out.data = in.data;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0705"),
            "expected duplicate stream field drive diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes(&diagnostics).contains(&"RVL0203"),
            "ready/valid stream duplicates should use RVL0705, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ready_valid_ready_cycle() {
        let diagnostics = diagnostics_for(
            r#"
module ReadyValidReadyCycle {
  stream a: input ready_valid<u32>;
  stream b: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive a.ready = b.ready;
  drive b.ready = a.ready;
  drive out.valid = a.valid;
  drive out.data = a.data;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0708"),
            "expected ready cycle diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_unknown_ready_valid_field() {
        let diagnostics = diagnostics_for(
            r#"
module UnknownReadyValidField {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.payload;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0701"),
            "expected unknown stream field diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_ready_valid_fire_rhs_helper() {
        let diagnostics = diagnostics_for(
            r#"
module ReadyValidFire {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;
  output fired: bit;

  drive in.ready = out.ready;
  drive out.valid = in.fire;
  drive out.data = in.data;
  drive fired = out.fire;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected ready/valid fire RHS helper to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_ready_valid_pipeline_registered_hold_pattern() {
        let diagnostics =
            diagnostics_for(include_str!("../../../examples/ready_valid_pipeline.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected ready/valid pipeline hold pattern to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ready_valid_registered_data_without_hold() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/ready_valid_pipeline_data_not_held.rvl"
        ));

        assert!(
            codes(&diagnostics).contains(&"RVL0707"),
            "expected registered data hold diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ready_valid_registered_valid_without_hold() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/ready_valid_pipeline_valid_not_held.rvl"
        ));

        assert!(
            codes(&diagnostics).contains(&"RVL0707"),
            "expected registered valid hold diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_when_guard() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/ready_valid_when.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected ready/valid when guard to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_seq_when_guarded_sync_memory() {
        let diagnostics =
            diagnostics_for(include_str!("../../../examples/guarded_sync_memory.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected guarded sync memory to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_bad_seq_when_condition_type() {
        let diagnostics = diagnostics_for(include_str!(
            "../../../examples/invalid/bad_seq_when_condition.rvl"
        ));

        assert!(
            codes(&diagnostics).contains(&"RVL0310"),
            "expected bad seq when condition diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_fixed_fifo_structural_policy_errors() {
        let cases = [
            include_str!("../../../examples/invalid/fifo_bad_full_condition.rvl"),
            include_str!("../../../examples/invalid/fifo_bad_empty_condition.rvl"),
            include_str!("../../../examples/invalid/fifo_push_missing_memory_write.rvl"),
            include_str!("../../../examples/invalid/fifo_pop_missing_rptr_advance.rvl"),
        ];

        for source in cases {
            let diagnostics = diagnostics_for(source);
            assert!(
                codes(&diagnostics).contains(&"RVL0810"),
                "expected FIFO structural diagnostic, got {diagnostics:#?}"
            );
        }
    }

    #[test]
    fn reports_ready_valid_fire_assignment_target() {
        let diagnostics = diagnostics_for(
            r#"
module ReadyValidFireTarget {
  stream in: input ready_valid<u32>;
  stream out: output ready_valid<u32>;

  drive in.ready = out.ready;
  drive out.valid = in.valid;
  drive out.data = in.data;
  drive out.fire = in.valid;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0706"),
            "expected ready/valid fire target diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes(&diagnostics).contains(&"RVL0701"),
            "ready/valid fire target should use RVL0706, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_single_port_sync_memory() {
        let diagnostics = diagnostics_for(include_str!("../../../examples/single_port_mem.rvl"));

        assert!(
            diagnostics.is_empty(),
            "expected single-port sync memory to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_two_port_sync_memory_declaration() {
        let diagnostics = diagnostics_for(
            r#"
module TwoPortMemory {
  input clk: clock;
  input rst: reset;
  input addr_a: u4;
  input addr_b: u4;
  input wdata: u8;
  output y: u8;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=2>;
  reg rdata_a: u8 reset 0;
  reg rdata_b: u8 reset 0;

  seq on rising(clk) reset rst {
    read ram[addr_a] -> rdata_a;
    read ram[addr_b] -> rdata_b;
  }

  wire result: u8;
  comb {
    result = rdata_a;
  }
  drive y = result;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected two-port sync memory to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_memory_write_method_call_sugar() {
        let diagnostics = diagnostics_for(
            r#"
module MemoryWriteMethodSugar {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected memory write method sugar to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_constant_param_sync_memory_depth() {
        let diagnostics = diagnostics_for(
            r#"
module ParamDepthMemory {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected const-expression param sync memory depth to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_log2ceil_param_rhs_and_sync_memory_depth() {
        let diagnostics = diagnostics_for(
            r#"
module Log2CeilParamOk {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u8;
  output ready: bit;

  param DEPTH: u32 = 16;
  param ADDR_W: u32 = log2ceil(DEPTH);
  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=DEPTH, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }

  drive y = rdata;
  drive ready = ADDR_W == 4;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected log2ceil param expression to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_decimal_param_rhs_comparison() {
        let diagnostics = diagnostics_for(
            r#"
module ParamRhsComparison {
  input count: u5;
  output ready: bit;

  param BASE: u32 = 15;
  param DEPTH: u32 = BASE + 1;

  drive ready = count != DEPTH;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected const-expression param RHS comparison to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_decimal_param_rhs_comparison_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module ParamRhsComparisonOverflow {
  input count: u5;
  output ready: bit;

  param DEPTH: u32 = 32;

  drive ready = count != DEPTH;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected decimal param RHS comparison overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_bad_sync_memory_parameters() {
        let diagnostics = diagnostics_for(
            r#"
module BadSyncMemoryParams {
  input clk: clock;
  input rst: reset;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=0, read_latency=2, ports=3>;

  seq on rising(clk) reset rst {
    read ram[0] -> rdata;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0801"),
            "expected sync memory parameter diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_sync_memory_address_width_error() {
        let diagnostics = diagnostics_for(
            r#"
module BadSyncMemoryAddress {
  input clk: clock;
  input rst: reset;
  input addr: u2;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0803"),
            "expected sync memory address diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_sync_memory_write_data_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BadSyncMemoryWriteData {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u16;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    write ram[addr] := wdata;
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0804"),
            "expected sync memory write data diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_sync_memory_write_enable_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BadSyncMemoryWriteEnable {
  input clk: clock;
  input rst: reset;
  input wen: u2;
  input addr: u4;
  input wdata: u32;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    write ram[addr] := wdata when wen;
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0805"),
            "expected sync memory write enable diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_sync_memory_read_target_error() {
        let diagnostics = diagnostics_for(
            r#"
module BadSyncMemoryReadTarget {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[addr] -> y;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0806"),
            "expected sync memory read target diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_duplicate_sync_memory_operation() {
        let diagnostics = diagnostics_for(
            r#"
module DuplicateSyncMemoryOperation {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u32;
  output y: u32;

  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    write ram[addr] := wdata;
    write ram[addr] := wdata;
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0807"),
            "expected duplicate sync memory operation diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn rhs_check_prefers_parsed_expression_refs_when_available() {
        let mut module = ravel_parser::parse_module(
            r#"
module ParsedRhsRefs {
  input a: u1;
  output y: u1;

  drive y = a;
}
"#,
            "test.rvl",
        )
        .expect("fixture should parse");
        module.drives[0].rhs = "missing".to_string();

        let diagnostics = check_module(&module);

        assert!(
            !codes(&diagnostics).contains(&"RVL0501"),
            "checker should use parsed rhs_expr before raw fallback, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_comb_direct_self_dependency() {
        let diagnostics = diagnostics_for(
            r#"
module CombSelfDependency {
  output y: u8;
  wire tmp: u8;

  comb {
    tmp = tmp + 1;
  }

  drive y = tmp;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0406")
            .expect("RVL0406 should be reported");
        assert_eq!(
            diagnostic.message,
            "comb assignment to `tmp` depends on itself"
        );
        assert_eq!(
            diagnostic.hint.as_deref(),
            Some(
                "Break the combinational cycle by using a separate input/wire or a registered `seq` update."
            )
        );
    }

    #[test]
    fn reports_comb_indirect_dependency_cycle() {
        let diagnostics = diagnostics_for(
            r#"
module CombIndirectDependencyCycle {
  output y: u8;
  wire a: u8;
  wire b: u8;

  comb {
    a = b + 1;
    b = a + 1;
  }

  drive y = a;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0406")
            .expect("RVL0406 should be reported");
        assert_eq!(
            diagnostic.message,
            "comb assignment to `a` participates in a combinational dependency cycle"
        );
        assert_eq!(
            diagnostic.hint.as_deref(),
            Some(
                "Break the combinational cycle by using a separate input/wire or a registered `seq` update."
            )
        );
    }

    #[test]
    fn reports_raw_assertion_property_fallback() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedAssertProperty {
  output y: bit;

  drive y = 0;
  assert eventually y == 1;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0632")
            .expect("RVL0632 should be reported");
        assert_eq!(
            diagnostic.message,
            "unsupported raw assertion property expression: `eventually y == 1`; parsed expression is not available"
        );
    }

    #[test]
    fn reports_undriven_wire() {
        let diagnostics = diagnostics_for(
            r#"
module CombPartialAssignment {
  output y: u1;
  wire tmp: u1;

  drive y = tmp;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0407")
            .expect("RVL0407 should be reported");
        assert_eq!(diagnostic.message, "wire `tmp` has no driver");
    }

    #[test]
    fn reports_wire_comb_drive_multi_driver() {
        let diagnostics = diagnostics_for(
            r#"
module CombMultiDriver {
  output y: u1;
  wire tmp: u1;

  comb {
    tmp = 0;
  }

  drive tmp = 1;
  drive y = tmp;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0408")
            .expect("RVL0408 should be reported");
        assert_eq!(diagnostic.message, "wire `tmp` has multiple drivers");
    }

    #[test]
    fn reports_unsupported_field_access_expression() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedFieldAccess {
  input in: bit;
  output y: bit;

  drive y = in.ready;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0603"),
            "expected unsupported field access diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_unsupported_field_assignment_target() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedFieldTarget {
  input in: bit;
  output y: bit;

  drive y = in;
  drive in.ready = y;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0604"),
            "expected unsupported field target diagnostic, got {diagnostics:#?}"
        );
    }

    #[test]
    fn unsupported_seq_field_targets_do_not_record_assignment_owners() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedSeqFieldTarget {
  input clk: clock;
  input rst: reset;
  input in: bit;

  seq on rising(clk) reset rst {
    in.ready := 0;
    in.ready := 1;
  }
}
"#,
        );
        let codes = codes(&diagnostics);

        assert!(
            codes.contains(&"RVL0604"),
            "expected unsupported field target diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes.contains(&"RVL0305"),
            "unsupported field targets should not also report duplicate seq assignment owners"
        );
    }

    #[test]
    fn reports_unsupported_method_call_expression() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedMethodCall {
  input ram: u8;
  input addr: u4;
  output y: u8;

  drive y = ram.read(addr);
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0605"),
            "expected unsupported method call diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes(&diagnostics).contains(&"RVL0501"),
            "method names should not be reported as undeclared symbols, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_expression_level_memory_read_unsupported() {
        // Expression-level memory read `ram.read(addr)` should produce RVL0605
        let diagnostics = diagnostics_for(
            r#"
module MemReadExpr {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u8;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;
  reg rdata: u8 reset 0;

  seq on rising(clk) reset rst {
    rdata := ram.read(addr);
  }

  drive y = rdata;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0605"),
            "expression-level memory read should produce RVL0605, got {diagnostics:#?}"
        );

        let diag = diagnostics
            .iter()
            .find(|d| d.code == "RVL0605")
            .expect("RVL0605 should be reported");
        assert!(
            diag.message.contains("read"),
            "diagnostic should mention the unsupported read method, got: {}",
            diag.message
        );
    }

    #[test]
    fn reports_unsupported_rhs_call() {
        let diagnostics = diagnostics_for(
            r#"
module UnsupportedCall {
  input a: u1;
  output y: u1;

  drive y = cast(a);
}
"#,
        );

        assert!(codes(&diagnostics).contains(&"RVL0606"));
        assert_eq!(
            diagnostics
                .iter()
                .find(|diagnostic| diagnostic.code == "RVL0606")
                .expect("RVL0606 should be reported")
                .message,
            "call `cast` is not supported in the current checker slice"
        );
    }

    #[test]
    fn reports_bad_width_helper_shape() {
        let cases = [
            ("zext(a)", "width helper `zext` expects exactly 2 arguments"),
            (
                "sext(a, width)",
                "width helper `sext` requires a positive integer width literal",
            ),
            (
                "trunc(a, 0)",
                "width helper `trunc` requires a positive integer width literal",
            ),
            (
                "zext(a, 8'shff)",
                "width helper `zext` requires a positive integer width literal",
            ),
        ];

        for (rhs, expected_message) in cases {
            let diagnostics = diagnostics_for(&format!(
                r#"
module BadWidthHelper {{
  input a: u8;
  input width: u8;
  output y: u8;

  drive y = {rhs};
}}
"#,
            ));

            assert!(codes(&diagnostics).contains(&"RVL0601"));
            assert_eq!(
                diagnostics
                    .iter()
                    .find(|diagnostic| diagnostic.code == "RVL0601")
                    .expect("RVL0601 should be reported")
                    .message,
                expected_message
            );
        }
    }

    #[test]
    fn reports_integer_literal_that_does_not_fit_assignment_target() {
        let cases = [
            (
                "drive-literal",
                r#"
module BadDriveLiteral {
  output y: u1;
  drive y = 2;
}
"#,
            ),
            (
                "drive-based-literal",
                r#"
module BadDriveBasedLiteral {
  output y: u4;
  drive y = 5'h10;
}
"#,
            ),
            (
                "comb-literal",
                r#"
module BadCombLiteral {
  output y: u1;
  wire tmp: bit;
  comb {
    tmp = 2;
  }
  drive y = tmp;
}
"#,
            ),
            (
                "seq-literal",
                r#"
module BadSeqLiteral {
  input clk: clock;
  input rst: reset;
  output y: u1;
  reg r: u1 reset 0;
  seq on rising(clk) reset rst {
    r := 2;
  }
  drive y = r;
}
"#,
            ),
            (
                "signed-drive-literal",
                r#"
module BadSignedDriveLiteral {
  output y: i4;
  drive y = 4'd8;
}
"#,
            ),
        ];

        for (name, source) in cases {
            let diagnostics = diagnostics_for(source);
            assert!(
                codes(&diagnostics).contains(&"RVL0610"),
                "case {name} should report RVL0610, got {diagnostics:#?}"
            );
        }
    }

    #[test]
    fn accepts_signed_integer_literal_assignment_bounds() {
        let diagnostics = diagnostics_for(
            r#"
module SignedLiteralAssignmentBounds {
  output lo: i4;
  output hi: i4;

  drive lo = 4'sh8;
  drive hi = 4'd7;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected signed literal assignment bounds to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_integer_literal_that_does_not_fit_reset_value() {
        let diagnostics = diagnostics_for(
            r#"
module ResetLiteralOverflow {
  input clk: clock;
  input rst: reset;
  output y: bit;
  reg r: u1 reset 2;

  seq on rising(clk) reset rst {
    r := 0;
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected reset literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_signed_integer_literal_that_does_not_fit_reset_value() {
        let diagnostics = diagnostics_for(
            r#"
module SignedResetLiteralOverflow {
  input clk: clock;
  input rst: reset;
  output y: i8;
  reg r: i8 reset 128;

  seq on rising(clk) reset rst {
    r := r;
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected signed reset literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_signed_reset_literal_bounds() {
        let diagnostics = diagnostics_for(
            r#"
module SignedResetLiteralBounds {
  input clk: clock;
  input rst: reset;
  output y: i8;
  reg lo: i8 reset -128;
  reg hi: i8 reset 127;

  seq on rising(clk) reset rst {
    lo := lo;
    hi := hi;
  }

  drive y = lo;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected signed reset literal bounds to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_negative_reset_literal_for_unsigned_register() {
        let diagnostics = diagnostics_for(
            r#"
module UnsignedNegativeResetLiteral {
  input clk: clock;
  input rst: reset;
  output y: u8;
  reg r: u8 reset -1;

  seq on rising(clk) reset rst {
    r := r;
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected unsigned negative reset literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_based_reset_literals() {
        let diagnostics = diagnostics_for(
            r#"
module ResetBasedLiteral {
  input clk: clock;
  input rst: reset;
  output y: i8;
  reg r: u1 reset 1'b0;
  reg hex: u8 reset 8'hff;
  reg signed_neg: i8 reset 8'shff;
  reg signed_min: i8 reset 8'sh80;

  seq on rising(clk) reset rst {
    r := 0;
    hex := hex;
    signed_neg := signed_neg;
    signed_min := signed_min;
  }

  drive y = signed_neg;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected based reset literals to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_based_reset_literal_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module ResetBasedLiteralOverflow {
  input clk: clock;
  input rst: reset;
  output y: u4;
  reg r: u4 reset 8'hff;

  seq on rising(clk) reset rst {
    r := r;
  }

  drive y = r;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected based reset literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_incompatible_identifier_assignment_types() {
        let cases = [
            (
                "drive-ident-width",
                r#"
module BadDriveIdentWidth {
  input a: u8;
  output y: u4;
  drive y = a;
}
"#,
            ),
            (
                "comb-ident-width",
                r#"
module BadCombIdentWidth {
  input a: u8;
  output y: u4;
  wire tmp: u4;
  comb {
    tmp = a;
  }
  drive y = tmp;
}
"#,
            ),
            (
                "seq-ident-width",
                r#"
module BadSeqIdentWidth {
  input clk: clock;
  input rst: reset;
  input a: u8;
  output y: u4;
  reg r: u4 reset 0;
  seq on rising(clk) reset rst {
    r := a;
  }
  drive y = r;
}
"#,
            ),
        ];

        for (name, source) in cases {
            let diagnostics = diagnostics_for(source);
            assert!(
                codes(&diagnostics).contains(&"RVL0620"),
                "case {name} should report RVL0620, got {diagnostics:#?}"
            );
        }
    }

    #[test]
    fn checks_width_helper_operand_type_and_inferred_result_type() {
        let cases = [
            (
                "sext-unsigned-input",
                "RVL0602",
                r#"
module BadSextInput {
  input a: u8;
  output y: i9;
  drive y = sext(a, 9);
}
"#,
            ),
            (
                "zext-result-target-mismatch",
                "RVL0620",
                r#"
module BadZextResult {
  input a: u8;
  output y: u8;
  drive y = zext(a, 9);
}
"#,
            ),
            (
                "trunc-result-target-mismatch",
                "RVL0620",
                r#"
module BadTruncResult {
  input a: i9;
  output y: u8;
  drive y = trunc(a, 8);
}
"#,
            ),
        ];

        for (name, expected_code, source) in cases {
            let diagnostics = diagnostics_for(source);
            assert!(
                codes(&diagnostics).contains(&expected_code),
                "case {name} should report {expected_code}, got {diagnostics:#?}"
            );
        }
    }

    #[test]
    fn reports_width_helper_direction_mismatch() {
        let cases = [
            (
                "zext-narrows",
                r#"
module BadZextDirection {
  input a: u8;
  output y: u4;
  drive y = zext(a, 4);
}
"#,
            ),
            (
                "sext-narrows",
                r#"
module BadSextDirection {
  input a: i8;
  output y: i4;
  drive y = sext(a, 4);
}
"#,
            ),
            (
                "trunc-widens",
                r#"
module BadTruncDirection {
  input a: u8;
  output y: u9;
  drive y = trunc(a, 9);
}
"#,
            ),
        ];

        for (name, source) in cases {
            let diagnostics = diagnostics_for(source);
            assert!(
                codes(&diagnostics).contains(&"RVL0611"),
                "case {name} should report RVL0611, got {diagnostics:#?}"
            );
        }
    }

    #[test]
    fn accepts_width_helper_inferred_result_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module WidthHelperResultOk {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected width helper result assignments to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_based_width_helper_literals() {
        let diagnostics = diagnostics_for(
            r#"
module BasedWidthHelperResultOk {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected based width helper literals to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_binary_arithmetic_inferred_result_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module BinaryArithmeticResultOk {
  input a: u8;
  input b: u8;
  output y: u9;

  drive y = zext(a, 9) + zext(b, 9);
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected binary arithmetic result assignment to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_binary_arithmetic_assignment_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BinaryArithmeticAssignmentMismatch {
  input a: u8;
  input b: u8;
  output y: u8;

  drive y = zext(a, 9) + zext(b, 9);
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0620"),
            "expected binary arithmetic assignment mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_binary_arithmetic_operand_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BinaryArithmeticOperandMismatch {
  input a: u8;
  input b: u8;
  output y: u9;
  wire sum: u9;

  comb {
    sum = zext(a, 9) + zext(b, 8);
  }

  drive y = sum;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0612"),
            "expected binary arithmetic operand mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_extended_arithmetic_operator_assignments() {
        let diagnostics = diagnostics_for(
            r#"
module ExtendedArithmeticOk {
  input a: u8;
  input b: u8;
  input c: u8;
  output y: u8;

  drive y = (a * b) / c % b;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected extended arithmetic operators to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_bitwise_and_shift_operator_assignments() {
        let diagnostics = diagnostics_for(
            r#"
module BitwiseShiftOk {
  input a: u8;
  input b: u8;
  input c: u8;
  input sh: u3;
  output y: u8;

  drive y = (~(a & b) | c) << sh;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected bitwise and shift operators to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_bitwise_operand_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BitwiseOperandMismatch {
  input a: u8;
  input b: u4;
  output y: u8;

  drive y = a & b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0617"),
            "expected bitwise operand mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_shift_amount_type_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module ShiftAmountMismatch {
  input a: u8;
  input sh: i3;
  output y: u8;

  drive y = a << sh;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0618"),
            "expected shift amount mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_comparison_inferred_bit_result_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module ComparisonResultOk {
  input a: u8;
  input b: u8;
  output y: bit;

  drive y = a == b;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected comparison result assignment to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_comparison_operand_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module ComparisonOperandMismatch {
  input a: u8;
  input b: u9;
  output y: bit;

  drive y = a < b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0613"),
            "expected comparison operand mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_comparison_result_assignment_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module ComparisonAssignmentMismatch {
  input a: u8;
  input b: u8;
  output y: u2;

  drive y = a == b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0620"),
            "expected comparison result assignment mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_comparison_contextual_integer_literals() {
        let diagnostics = diagnostics_for(
            r#"
module ComparisonLiteralOk {
  input sum: u9;
  output gt: bit;
  output lt: bit;

  drive gt = sum > 255;
  drive lt = 0 < sum;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected contextual comparison literals to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_enum_equality_comparison_operands() {
        let diagnostics = diagnostics_for(
            r#"
module EnumComparisonOk {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected enum equality comparisons to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_enum_equality_unknown_variant() {
        let diagnostics = diagnostics_for(
            r#"
module EnumComparisonBad {
  output y: bit;

  enum State {
    Idle,
    Busy,
  }

  reg state: State reset Idle;

  drive y = state == Done;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0613"),
            "expected enum comparison operand diagnostic, got {diagnostics:#?}"
        );
        assert!(
            !codes(&diagnostics).contains(&"RVL0501"),
            "enum variant typo should not also report undeclared symbol, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_comparison_contextual_integer_literal_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module ComparisonLiteralOverflow {
  input a: u8;
  output y: bit;

  drive y = a < 256;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected comparison literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_signed_comparison_contextual_integer_literals() {
        let diagnostics = diagnostics_for(
            r#"
module SignedComparisonLiteralOk {
  input a: i4;
  output lo: bit;
  output hi: bit;

  drive lo = a == 4'sh8;
  drive hi = a == 7;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected signed comparison literals to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_signed_comparison_contextual_integer_literal_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module SignedComparisonLiteralOverflow {
  input a: i4;
  output y: bit;

  drive y = a == 4'd8;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected signed comparison literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_ternary_inferred_result_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module TernaryResultOk {
  input cond: bit;
  input sum: u9;
  output y: u8;

  drive y = cond ? 255 : trunc(sum, 8);
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected ternary result assignment to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_enum_valued_ternary_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module EnumTernaryOk {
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
        );

        assert!(
            diagnostics.is_empty(),
            "expected enum-valued ternary assignment to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ternary_condition_type_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module TernaryConditionMismatch {
  input cond: u8;
  input a: u8;
  output y: u8;

  drive y = cond ? a : a;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0614"),
            "expected ternary condition mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ternary_branch_type_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module TernaryBranchMismatch {
  input cond: bit;
  input a: u8;
  input b: u9;
  output y: u8;

  drive y = cond ? a : b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0615"),
            "expected ternary branch mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_enum_valued_ternary_branch_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module EnumTernaryBranchMismatch {
  input clk: clock;
  input rst: reset;
  input sel: bit;
  output y: bit;

  enum State {
    Idle,
    Busy,
  }

  enum OtherState {
    OtherIdle,
    OtherBusy,
  }

  reg state: State reset Idle;
  reg other: OtherState reset OtherIdle;

  seq on rising(clk) reset rst {
    state := sel ? Busy : other;
  }

  drive y = sel;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0615"),
            "expected enum-valued ternary branch mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_ternary_contextual_integer_literal_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module TernaryLiteralOverflow {
  input cond: bit;
  input a: u8;
  output y: u8;

  drive y = cond ? 256 : a;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected ternary literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_signed_ternary_contextual_integer_literals() {
        let diagnostics = diagnostics_for(
            r#"
module SignedTernaryLiteralOk {
  input cond: bit;
  input a: i4;
  output y: i4;

  drive y = cond ? 4'sh8 : a;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected signed ternary literal to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_signed_ternary_contextual_integer_literal_overflow() {
        let diagnostics = diagnostics_for(
            r#"
module SignedTernaryLiteralOverflow {
  input cond: bit;
  input a: i4;
  output y: i4;

  drive y = cond ? 4'd8 : a;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0610"),
            "expected signed ternary literal overflow, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_boolean_operator_inferred_result_assignment() {
        let diagnostics = diagnostics_for(
            r#"
module BooleanOperatorResultOk {
  input a: bit;
  input b: u1;
  output y: bool;

  drive y = !a && b;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected boolean operator result assignment to pass, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_unary_boolean_operand_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BooleanUnaryOperandMismatch {
  input a: u8;
  output y: bool;

  drive y = !a;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0616"),
            "expected unary boolean operand mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_binary_boolean_operand_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BooleanBinaryOperandMismatch {
  input a: bit;
  input b: u8;
  output y: bool;

  drive y = a && b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0616"),
            "expected binary boolean operand mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_boolean_operator_result_assignment_mismatch() {
        let diagnostics = diagnostics_for(
            r#"
module BooleanResultAssignmentMismatch {
  input a: bit;
  input b: bit;
  output y: bit;

  drive y = a || b;
}
"#,
        );

        assert!(
            codes(&diagnostics).contains(&"RVL0620"),
            "expected boolean result assignment mismatch, got {diagnostics:#?}"
        );
    }

    #[test]
    fn accepts_bit_and_u1_identifier_assignment_compatibility() {
        let diagnostics = diagnostics_for(
            r#"
module BitU1Compat {
  input a: bit;
  output y: u1;
  wire tmp: u1;
  comb {
    tmp = a;
  }
  drive y = tmp;
}
"#,
        );

        assert!(
            diagnostics.is_empty(),
            "expected no diagnostics for bit/u1 assignment compatibility, got {diagnostics:#?}"
        );
    }

    #[test]
    fn reports_duplicate_symbol() {
        let diagnostics = diagnostics_for(
            r#"
module DuplicateSymbol {
  input a: bit;
  output a: bit;

  drive a = 0;
}
"#,
        );

        assert!(codes(&diagnostics).contains(&"RVL0101"));
    }

    #[test]
    fn reports_clock_and_reset_type_errors() {
        let diagnostics = diagnostics_for(
            r#"
module BadClockReset {
  input clk: bit;
  input rst: bit;
  output y: u8;

  reg count: u8 reset 0;

  seq on rising(clk) reset rst {
    count := count;
  }

  drive y = count;
}
"#,
        );
        let codes = codes(&diagnostics);

        assert!(codes.contains(&"RVL0301"));
        assert!(codes.contains(&"RVL0307"));
    }

    #[test]
    fn reports_mixed_seq_clock_domains() {
        let diagnostics = diagnostics_for(
            r#"
module BadClockDomain {
  input clk_a: clock;
  input rst_a: reset;
  input clk_b: clock;
  input rst_b: reset;
  output y: u1;

  reg a: u1 reset 0;
  reg b: u1 reset 0;

  seq on rising(clk_a) reset rst_a {
    a := b;
  }

  seq on rising(clk_b) reset rst_b {
    b := a;
  }

  drive y = a;
}
"#,
        );

        let diagnostic = diagnostics
            .iter()
            .find(|diagnostic| diagnostic.code == "RVL0309")
            .expect("RVL0309 should be reported");
        assert_eq!(
            diagnostic.message,
            "seq block uses clock/reset domain `clk_b`/`rst_b`, but module domain is `clk_a`/`rst_a`"
        );
    }
}
