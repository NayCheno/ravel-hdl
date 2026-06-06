# RavelHDL Canonical Profile

The canonical profile is the target form for LLM generation and compiler
formatting. It intentionally avoids shorthand, implicit state, implicit width
conversion, and handwritten protocol expansion.

LLM-friendly does not mean pretraining-friendly. In RavelHDL, LLM-friendly means
that the target representation has low syntactic entropy, supports
grammar-constrained decoding, exposes compiler-checkable structure, produces
semantic diagnostics, and admits short repair paths.

## Rules

- Declare all ports before state.
- Declare all registers before seq blocks.
- Use `:=` only for register updates.
- Use `=` only for local combinational definitions.
- Use `drive` only for output/wire/stream-field continuous drivers.
- Use protocol primitives instead of manually expanding ready/valid signals when protocol intent is required.
- Use explicit `zext`, `sext`, and `trunc` for width conversions.
- Add `property` blocks for protocol and latency contracts when the task asks for verification intent.
- Add `qor` blocks when performance/area/latency/throughput constraints exist.
- Treat property, QoR, pipeline, FIFO, and traceability constructs as design targets unless the current compiler gate explicitly supports the requested slice.

## Phase 0 compiler status

This profile is generation guidance, not a claim that every listed design idea
is fully checked today. The strict Phase 0 validation gate is the
counter-class subset: `module`, ports, `reg reset`, `seq`, and `drive`.

- `wire` / `comb` are a v0.1 limited seed surface. The compiler accepts wire
  declarations and `comb` assignments to declared wires, checks the LHS target
  class, duplicate assignment, conservative undeclared RHS identifiers, and
  the current parsed-expression slice when available, then emits simple
  `always_comb` blocks. RHS source text still remains raw outside the supported
  expression lowering slice.
- `assert` is not part of default v0.1 generation. The parser/AST accept
  simple expression properties and `never expr`; unsupported assertion
  properties are checker errors rather than generation targets.
- Module-scope `enum` declarations and well-formed sequential `match` blocks
  now have minimal `examples/fsm_minimal.rvl`, `examples/fsm_memory.rvl`, and
  `examples/fsm_memory_guarded.rvl` gates with checker, formatter, `ast-json`,
  and SystemVerilog lowering. This
  does not make arbiter-scale FSMs, full/read-side memory method-call operations, or protocol
  scheduling part of the default canonical profile. Do not generate enum/state
  declarations or `match` by default unless the task explicitly targets the
  current minimal FSM or match-memory slice.
- Module-scope `param NAME: type = const_expr;` is still a narrow metadata
  skeleton. The compiler evaluates decimal, `0b` / `0x`, and sized based
  integer literal params, prior param references, `+` / `-` / `*` / `/` / `%`
  constant expressions, and `log2ceil` / `clog2` for `sync_mem depth=PARAM`,
  `uWIDTH` / `iWIDTH` vector widths, and current parsed RHS expressions. The
  SystemVerilog emitter
  materializes module params as
  module-local `localparam` declarations unless a same-file child instance
  overrides that scalar param, in which case the child declaration is emitted as
  an SV `parameter` and the instance receives `#(...)` bindings. It does not
  support forward references, parameterized port-width recomputation, or
  symbolic memory depth lowering. Do not generate params by default unless the
  task explicitly targets these narrow param slices.
- Function-style expressions such as `zext(...)`, `sext(...)`, and `trunc(...)`
  are the current limited expression style, not a full expression language. The
  current checker validates their call shape, operand types, and
  widening/narrowing direction when parsed, infers direct helper-call result
  types for assignment compatibility, checks direct integer literal fit for
  `bit` / `uN` assignment targets, and checks based/sized/signed `reg reset`
  literals for `bit` / `uN` / `iN` registers. Binary arithmetic `+` / `-` /
  `*` / `/` / `%` has exact-match checker inference for integer-like operands;
  shifts `<<` / `>>` require an integer-like lhs and unsigned shift amount;
  bitwise `&` / `|` / `^` / `~` requires matching integer signal operands.
  Comparison operands are checked with one-bit results when both operands are
  inferable or one side is a contextual integer literal. Ternary expressions
  are checked when the condition and branches are inferable, including
  contextual integer literal branches. Boolean operators are checked when operands are inferable,
  with `bool` results. Direct `zext` / `sext` / `trunc(identifier, width)` RHS
  forms and supported arithmetic / shift / bitwise expressions are lowered by
  the SV emitter, as are supported comparison expressions, ternary expressions,
  and boolean expressions, plus declared ready/valid stream fields and RHS
  `.fire` helper in the minimal passthrough slice, and the single-port sync
  memory read/write slice. Enum register assignment targets may use a
  single-line ternary whose branches are variants or same-typed signals of the
  target enum. Equality/inequality comparisons between an enum-typed signal and
  a variant or same-typed enum signal are also supported. Multi-line chained
  ternaries and arbiter-scale FSM expressions are still outside the default
  profile.
  Non-stream field access, ordinary RHS calls/casts, and expression-level/read-side
  method calls have parser/unsupported diagnostic foundations, but full memory
  method-call surface and arbitrary helper nesting are still outside the emitter gate.
- `memory ... sync_mem<T, depth=N|PARAM, read_latency=1, ports=1>` is a limited
  single-port read-first memory slice. `PARAM` must name a prior module-scope
  evaluable prior param; arbitrary parameter expressions are not supported. Use
  core-style `write ram[addr] := data when en;` and `read ram[addr] -> reg;`
  inside `seq` by default. Statement-level `ram.write(addr, data);` is accepted
  as frontend sugar and formats back to core-style write, but do not generate it
  by default unless explicitly targeting method-call sugar. Do not generate
  `ram.read(...)`, FIFO, or ready/valid memory integration by default.
- `stream.fire` may be used only as an RHS expression on declared ready/valid
  streams. A one-level sequential `when expr { ... }` guard may be used inside
  `seq` when the condition is `bool` or one-bit, including `when stream.fire`.
  A single-entry ready/valid register slice may be generated only in the
  current canonical single-assignment shape: use one next-state assignment per
  register and encode accept/consume priority in ternary or boolean RHS
  expressions. Do not generate multiple sibling guarded assignments to the
  same register.
  A two-slot ready/valid registered buffer may also be generated only in this
  explicit-register, canonical next-state style. Do not describe it as a full
  FIFO, and do not generate memory-backed FIFO logic by default.
  A one-level `when expr { ... } else { ... }` form is allowed for mutually
  exclusive branch assignments. Nested sequential `when` guards are accepted
  recursively for ordinary register assignments, but should only be generated
  when the task naturally needs nested guards. Core-style sync memory read/write
  operations are also accepted in one-level `when/else` branches and nested
  guards when the control shape naturally requires them.
  Sequential `else if` is accepted as parser sugar, but canonical formatting
  expands it to `else { when ... { ... } }`; prefer the expanded form when stable
  formatting matters. Do not generate `drive stream.fire = ...;`, memory
  method-call reads, arbiter-scale `match`, pipeline stages, or FIFO control by
  default.

## Required layout

```text
module Name {
  input ...;
  output ...;

  reg ... reset ...;
  wire ...;
  memory ...;

  comb { ... }

  seq on rising(clk) reset rst {
    ...
  }

  drive ... = ...;
}
```

Treat `wire` / `comb` as optional limited seed constructs. Omit them for
counter-class validation examples unless a temporary wire is necessary.

## Restrictions

- No shorthand assignments.
- No implicit declarations.
- Multiple top-level modules are accepted by `ravel check`; same-file instance
  connections, including scalar child parameter overrides, can be emitted to
  multi-module SystemVerilog, and compile-unit trace artifacts include instance
  intents. Stream scheduling and parameterized backend lowering beyond that
  scalar override slice remain outside the current supported profile.
- No inferred reset.
- No implicit truncation or sign extension.
- No arbitrary host-language computation.
- No Markdown fences in LLM output.

## Expression style

Preferred:

```ravel
sum = zext(a, 9) + zext(b, 9);
y = overflow ? 255 : trunc(sum, 8);
```

Avoid:

```ravel
y = a + b;
```

when width behavior matters.

Do not use non-stream field access, method-call read semantics, or arbitrary helper
nesting in current `emit-sv` validation gates until expression lowering covers
those forms.

The limited expression and width-checking boundary is recorded in
`docs/expression_width_policy_zh.md`; it is a design prerequisite for later
protocol and memory primitives, not a claim of complete expression support.
