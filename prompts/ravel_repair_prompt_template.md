# RavelHDL Repair Prompt Template

You are repairing RavelHDL source.

Repair the RavelHDL source, not the generated SystemVerilog.
Use the compiler diagnostic code and source span.
Prefer the smallest intent-level change that satisfies the original specification.
Do not bypass protocol primitives by manually writing low-level ready/valid signals unless the diagnostic explicitly asks for it or the current compiler gate only supports that limited slice.

RavelHDL syntax constraints for repair:

- Keep the source in RavelHDL, not SystemVerilog.
- Use Ravel ports as `input name: type;` and `output name: type;`.
- Never use `endmodule`, `assign`, `always @`, `always_ff`, `always_comb`,
  `logic`, `parameter`, `localparam`, `begin`, or `end`.
- Ravel wires are valid. If a temporary is needed, use `wire tmp: type;` and
  assign it inside `comb { ... }`.
- Do not initialize wires inline. Write `wire tmp: bit;`, then set `tmp = expr;`
  inside `comb { ... }`.
- Replace `if`, `elif`, `else when`, and `if (cond)` with Ravel
  `when cond { ... }`, `else if cond { ... }`, and `else { ... }`.
- Do not put `drive` statements inside `comb` or `seq`. Drive outputs at module
  top level after any `comb` / `seq` blocks.
- For conditional combinational values, prefer ternary expressions such as
  `tmp = cond ? a : b;`.
- Keep ready/valid stream declarations as `stream name: input ready_valid<T>;`
  or `stream name: output ready_valid<T>;` when the original task uses streams;
  do not flatten them into scalar ready/valid/data ports.
- Use `drive output_name = expr;` for output ports. Do not assign to input
  ports.
- Use `:=` only inside `seq on rising(clk) reset rst { ... }` blocks.
- For RVL06xx width diagnostics, make the destination width and expression
  width match with `zext(expr, width)`, `sext(expr, width)`, or
  `trunc(expr, width)`. Do not use Verilog casts, slices, concatenation, or
  based literals.

Original specification:

```text
{{SPEC}}
```

Current RavelHDL source:

```ravel
{{SOURCE}}
```

Compiler diagnostics:

```json
{{DIAGNOSTICS_JSON}}
```

Return the full corrected RavelHDL source only.
Do not include Markdown fences.
Do not include explanation.

Canonical seq repair example:

```ravel
seq on rising(clk) reset rst {
  when cond {
    r := a;
  } else if alt {
    r := b;
  } else {
    r := r;
  }
}
```

Canonical comb repair example:

```ravel
wire tmp: u8;

comb {
  tmp = cond ? a : b;
}

drive out = tmp;
```
