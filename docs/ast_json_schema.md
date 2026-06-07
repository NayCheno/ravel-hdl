# AST JSON Contract

`ravel ast-json <file.rvl>` emits the parsed Phase 0 AST as pretty JSON.
This output is a seed contract for local tests, repair prompts, and Python
analysis harnesses. It is not a long-term stable ABI.

The executable fixture is:

```text
tests/golden/ast_counter.json
tests/golden/ast_ready_valid_pass.json
tests/golden/ast_ready_valid_fire.json
tests/golden/ast_ready_valid_when.json
tests/golden/ast_ready_valid_register_slice.json
tests/golden/ast_ready_valid_two_slot_buffer.json
tests/golden/ast_seq_when_else.json
tests/golden/ast_seq_when_else_memory.json
tests/golden/ast_seq_else_if.json
tests/golden/ast_nested_seq_when.json
tests/golden/ast_deep_nested_seq_when.json
tests/golden/ast_nested_sync_memory.json
tests/golden/ast_fsm_minimal.json
tests/golden/ast_fsm_memory.json
tests/golden/ast_fsm_memory_guarded.json
tests/golden/ast_guarded_sync_memory.json
tests/golden/ast_saturating_add.json
tests/golden/ast_dual_port_mem.json
tests/golden/ast_single_port_mem.json
tests/golden/ast_edge_detect.json
tests/golden/ast_fsm_3state.json
tests/golden/ast_fsm_traffic.json
tests/golden/ast_fsm_arbiter.json
tests/golden/ast_pulse_stretch.json
tests/golden/ast_simple_adder.json
tests/golden/ast_single_port_read.json
tests/golden/ast_read_method_sugar.json
tests/golden/ast_fsm_arbiter_match_seed.json
tests/golden/ast_fsm_priority_arbiter_2.json
tests/golden/ast_fsm_priority_arbiter_4.json
tests/golden/ast_fsm_priority_arbiter_8.json
tests/golden/ast_fsm_round_robin_arbiter_2.json
tests/golden/ast_memory_accumulator.json
tests/golden/ast_memory_accumulator_seed.json
tests/golden/ast_ready_valid_fifo4_register_seed.json
tests/golden/ast_sync_fifo.json
tests/golden/ast_param_fifo_depth.json
tests/golden/ast_ready_valid_pipeline.json
tests/golden/ast_two_module_counter_top.json
tests/golden/ast_rv_pipeline_two_stage_by_instance.json
tests/golden/ast_fifo_wrapper.json
tests/golden/ast_param_instance_override.json
```

The validating CLI test is:

```bash
cargo test -p ravel-cli --test cli
```

Current-gate AST JSON golden coverage is derived from
`examples/status.json` by `ast_json_current_gate_examples_match_goldens`.

`ravel typed-ast-json <file.rvl>` emits `ravel.typed_ast_summary.v1` for a
single module or `ravel.typed_ast_compile_unit_summary.v1` for a same-file
compile unit. This summary is intentionally narrower than `ast-json`: it records
typed expression facts used by current gates. Assignment and drive entries
record raw `lhs` / `rhs`, statement `span`, parsed RHS kind and type metadata,
`lhs_type`, `rhs_type`, typed-IR `assignment_compatibility` (`compatible`,
`incompatible`, or `unknown`), and the current `assignment_policy` string used
by review tools. Condition, match-subject, memory operation, and assertion
entries also include their source statement `span` so typed summaries can be
joined back to diagnostics and trace artifacts.
The nested typed expression payloads report direct literals/bools/params and the
supported simple folded constants (`+`, `-`, `*`, `/`, `%`, non-negative
integer shift/bitwise operators, integer comparisons, boolean operators,
ternary, `log2ceil`, `clog2`) as strings; unsafe or unsupported folds remain
`null`. Compound expressions include recursive `children`, and each child
records the same `kind`, `type`, `width`, `signedness`, and `constant` metadata
as the parent node. Kind-specific review metadata is also emitted: `name` for
identifiers, `literal` for integer/bool literals, `op` for unary/binary
operators, `field` for field access, `method` for method calls, and `callee` for
function calls.
Modules with `param` declarations
include `param_dependencies`, where each entry records `name`, `type`, raw
`value`, evaluated `const_value`, and sorted prior-parameter `depends_on`
edges.

`ravel parse-tree-json <file.rvl>` emits `ravel.parser_v1_block_tree.v1`.
This is a Parser v1 rollout artifact: it records block boundaries, header
tokens, statement tokens, token spans, and nested block structure produced by
the grammar-driven token/block parser. It is not the semantic AST used by
`check` or `emit-sv` during the compatibility window, and changes to this
schema must be treated separately from `ast-json` migrations.

```json
{
  "schema": "ravel.parser_v1_block_tree.v1",
  "source": "examples/counter.rvl",
  "items": [
    {
      "kind": "block",
      "block_kind": "Module",
      "name": "Counter",
      "header_tokens": [
        { "kind": "keyword", "text": "module" }
      ],
      "items": []
    }
  ]
}
```

## Top-Level Module

For single-module files, the top-level payload is a module object:

| Field | Shape | Notes |
| --- | --- | --- |
| `name` | string | Module name. |
| `ports` | array of port objects | Input and output declarations in source order. |
| `streams` | array of stream port objects | Ready/valid stream declarations in source order. |
| `enums` | array of enum declaration objects | Module-scope enum declarations; omitted when empty. |
| `regs` | array of register objects | Register declarations in source order. |
| `wires` | array of wire objects | Limited skeleton surface; no width/expression inference. |
| `memories` | array of sync memory declaration objects | Single-port sync memory declarations in source order. |
| `combs` | array of comb block objects | Limited skeleton surface; assignments keep raw RHS strings. |
| `seqs` | array of seq block objects | Sequential blocks in source order. |
| `drives` | array of drive objects | Module-scope continuous output/wire drives. |
| `assertions` | array of assertion objects | SVA immediate or clocked assertion lowering from parseable properties; unsupported syntax is rejected by checker diagnostics. |
| `span` | span object | Source location for the module header. |

Established Phase 0 collections are serialized as empty arrays, not omitted.
The newer `enums` skeleton field is omitted when empty to avoid rewriting older
seed goldens. Optional `when/else` and nested `when` fields are omitted when
they are empty.

For multi-module compile units, the top-level payload is a wrapper:

```json
{
  "schema": "ravel.ast_compile_unit.v1",
  "modules": [
    { "name": "Child", "ports": [] },
    { "name": "Top", "instances": [] }
  ]
}
```

Each item in `modules` uses the same module-object shape described above.

## Node Shapes

Ports:

```json
{
  "name": "value",
  "direction": "Output",
  "ty": { "UInt": 8 },
  "span": { "file": "examples/counter.rvl", "start": 0, "end": 0, "line": 5, "column": 1 }
}
```

Stream ports:

```json
{
  "name": "in",
  "direction": "Input",
  "payload_ty": { "UInt": 32 },
  "span": { "file": "examples/ready_valid_pass.rvl", "start": 0, "end": 0, "line": 2, "column": 1 }
}
```

Enum declarations:

```json
{
  "name": "State",
  "variants": [
    { "name": "Idle", "span": { "file": "enum_skeleton.rvl", "start": 0, "end": 0, "line": 3, "column": 1 } },
    { "name": "Busy", "span": { "file": "enum_skeleton.rvl", "start": 0, "end": 0, "line": 4, "column": 1 } }
  ],
  "span": { "file": "enum_skeleton.rvl", "start": 0, "end": 0, "line": 2, "column": 1 }
}
```

Enum declarations are parser/AST/formatter skeletons only. `ast-json`
visibility does not imply enum/state checking, FSM semantics, or SystemVerilog
enum lowering.

Registers:

```json
{
  "name": "count",
  "ty": { "UInt": 8 },
  "reset": "0",
  "span": { "file": "examples/counter.rvl", "start": 0, "end": 0, "line": 7, "column": 1 }
}
```

Sequential blocks:

```json
{
  "clock": "clk",
  "reset": "rst",
  "assigns": [
    {
      "lhs": "count",
      "rhs": "en ? count + 1 : count",
      "span": { "file": "examples/counter.rvl", "start": 0, "end": 0, "line": 10, "column": 1 }
    }
  ],
  "memory_writes": [],
  "memory_reads": [],
  "whens": [],
  "span": { "file": "examples/counter.rvl", "start": 0, "end": 0, "line": 9, "column": 1 }
}
```

Sync memory declarations:

```json
{
  "name": "ram",
  "elem_ty": { "UInt": 32 },
  "depth": 16,
  "read_latency": 1,
  "ports": 1,
  "span": { "file": "examples/single_port_mem.rvl", "start": 0, "end": 0, "line": 10, "column": 1 }
}
```

Sync memory operations inside `seq` blocks:

```json
{
  "memory_writes": [
    { "memory": "ram", "addr": "addr", "data": "wdata", "enable": "wen", "span": { "file": "examples/single_port_mem.rvl", "start": 0, "end": 0, "line": 13, "column": 1 } }
  ],
  "memory_reads": [
    { "memory": "ram", "addr": "addr", "target_reg": "rdata", "span": { "file": "examples/single_port_mem.rvl", "start": 0, "end": 0, "line": 14, "column": 1 } }
  ]
}
```

Sequential `when` guards inside `seq` blocks:

```json
{
  "whens": [
    {
      "condition": "in.fire",
      "assigns": [
        { "lhs": "seen", "rhs": "1", "span": { "file": "examples/ready_valid_when.rvl", "start": 0, "end": 0, "line": 13, "column": 1 } }
      ],
      "memory_writes": [],
      "memory_reads": [],
      "span": { "file": "examples/ready_valid_when.rvl", "start": 0, "end": 0, "line": 12, "column": 1 }
    }
  ]
}
```

Sequential `when/else` guards add `has_else` and else branch collections:

```json
{
  "whens": [
    {
      "condition": "cond",
      "has_else": true,
      "assigns": [
        { "lhs": "state", "rhs": "a", "span": { "file": "examples/seq_when_else.rvl", "start": 0, "end": 0, "line": 13, "column": 1 } }
      ],
      "memory_writes": [],
      "memory_reads": [],
      "else_assigns": [
        { "lhs": "state", "rhs": "b", "span": { "file": "examples/seq_when_else.rvl", "start": 0, "end": 0, "line": 15, "column": 1 } }
      ],
      "span": { "file": "examples/seq_when_else.rvl", "start": 0, "end": 0, "line": 12, "column": 1 }
    }
  ]
}
```

Sequential nested `when` guards add nested `whens` collections inside the
parent branch:

```json
{
  "whens": [
    {
      "condition": "cond",
      "assigns": [],
      "memory_writes": [],
      "memory_reads": [],
      "whens": [
        {
          "condition": "en",
          "assigns": [
            { "lhs": "state", "rhs": "next_value", "span": { "file": "examples/nested_seq_when.rvl", "start": 0, "end": 0, "line": 14, "column": 1 } }
          ],
          "memory_writes": [],
          "memory_reads": [],
          "span": { "file": "examples/nested_seq_when.rvl", "start": 0, "end": 0, "line": 13, "column": 1 }
        }
      ],
      "span": { "file": "examples/nested_seq_when.rvl", "start": 0, "end": 0, "line": 12, "column": 1 }
    }
  ]
}
```

Drives, comb assignments, and seq assignments use `lhs`, raw-string `rhs`, and
`span`. Assertions use `property` and `span`.

## Type Encoding

Simple built-in types serialize as strings:

```json
"Bit"
"Bool"
"Clock"
"Reset"
```

Sized integer and non-built-in types serialize as tagged objects:

```json
{ "UInt": 8 }
{ "Int": 9 }
{ "Custom": "MyType" }
{ "Raw": "ready_valid<u32>" }
```

The current parser stores expressions as raw strings. `ast-json` does not prove
expression syntax, symbol references, width inference, truncation, extension, or
hardware type semantics. The internal seed `Expr` parser is not currently
reflected in `ast-json` output; parsed RHS fields are skipped during
serialization.

## Span Encoding

Every AST node currently carries a span object:

```json
{
  "file": "examples/counter.rvl",
  "start": 0,
  "end": 0,
  "line": 1,
  "column": 1
}
```

Phase 0 spans preserve file, line, and column for repairability. `start` and
`end` are placeholders in the seed parser and should not be used as byte ranges
yet.

Use relative paths when generating golden fixtures so `span.file` stays stable
across Windows hosts and Ubuntu containers.

## Stability Policy

- Adding fields requires a golden update and a note in this document.
- Removing or renaming fields should be treated as a breaking change for local
  repair/analysis harnesses.
- Changes to type encoding, span shape, stream AST fields, `seq when`, `else if`
  desugaring, or memory AST fields must update `tests/golden/ast_counter.json`,
  `tests/golden/ast_ready_valid_pass.json`,
  `tests/golden/ast_ready_valid_fire.json`,
  `tests/golden/ast_ready_valid_when.json`,
  `tests/golden/ast_seq_when_else.json`,
  `tests/golden/ast_seq_when_else_memory.json`,
  `tests/golden/ast_seq_else_if.json`,
  `tests/golden/ast_nested_seq_when.json`,
  `tests/golden/ast_deep_nested_seq_when.json`,
  `tests/golden/ast_nested_sync_memory.json`,
  `tests/golden/ast_fsm_minimal.json`,
  `tests/golden/ast_fsm_memory.json`,
  `tests/golden/ast_fsm_memory_guarded.json`,
  `tests/golden/ast_guarded_sync_memory.json`,
  `tests/golden/ast_saturating_add.json`,
  `tests/golden/ast_single_port_mem.json`,
  `tests/golden/ast_dual_port_mem.json`,
  `tests/golden/ast_read_method_sugar.json`, and
  `tests/golden/ast_fsm_arbiter.json`, and
  `tests/golden/ast_fsm_arbiter_match_seed.json`, and
  `tests/golden/ast_memory_accumulator.json`.
- Advanced examples remain design targets unless parser/checker tests prove
  support.
