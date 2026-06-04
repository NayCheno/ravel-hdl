# RavelHDL Repair Prompt Template

You are repairing RavelHDL source.

Repair the RavelHDL source, not the generated SystemVerilog.
Use the compiler diagnostic code and source span.
Prefer the smallest intent-level change that satisfies the original specification.
Do not bypass protocol primitives by manually writing low-level ready/valid signals unless the diagnostic explicitly asks for it or the current compiler gate only supports that limited slice.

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
