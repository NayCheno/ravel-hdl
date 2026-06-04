use ravel_ast::{Direction, Module, Port, StreamPort, Type};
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

// ── IdAllocator ────────────────────────────────────────────────────────────

struct IdAllocator {
    next: u64,
    trace_map: TraceMap,
}

impl IdAllocator {
    fn new() -> Self {
        Self {
            next: 0,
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
    let mut alloc = IdAllocator::new();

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
            span: span.clone(),
        },
        ready: Port {
            name: format!("{}_ready", stream.name),
            direction: ready_dir,
            ty: Type::Bit,
            span: span.clone(),
        },
        data: Port {
            name: format!("{}_data", stream.name),
            direction: stream.direction,
            ty: stream.payload_ty.clone(),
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

// ── Tests ──────────────────────────────────────────────────────────────────

#[cfg(test)]
mod tests {
    use super::*;
    use ravel_ast::{Assertion, Drive, MemoryDecl, Reg, StreamPort};

    fn mk_span() -> Span {
        Span::line("test.rvl", 1)
    }

    #[test]
    fn allocator_assigns_monotonic_ids() {
        let mut alloc = IdAllocator::new();
        let a = alloc.allocate(IntentKind::Port, "a", mk_span());
        let b = alloc.allocate(IntentKind::Port, "b", mk_span());
        assert_eq!(a, IntentId(0));
        assert_eq!(b, IntentId(1));
        assert_eq!(alloc.next, 2);
    }

    #[test]
    fn trace_map_lookup_by_id() {
        let mut alloc = IdAllocator::new();
        let id = alloc.allocate(IntentKind::Reg, "counter", mk_span());
        let entry = alloc.trace_map.get(id).unwrap();
        assert_eq!(entry.kind, IntentKind::Reg);
        assert_eq!(entry.name, "counter");
    }

    #[test]
    fn trace_map_lookup_by_span() {
        let mut alloc = IdAllocator::new();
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
            span: mk_span(),
        });
        module.regs.push(Reg {
            name: "count".into(),
            ty: Type::UInt(8),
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
            span: mk_span(),
        });
        module.memories.push(MemoryDecl {
            name: "ram".into(),
            elem_ty: Type::UInt(8),
            depth: 16,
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
            span: mk_span(),
        });
        module.streams.push(StreamPort {
            name: "in".into(),
            direction: Direction::Input,
            payload_ty: Type::UInt(8),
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
}
