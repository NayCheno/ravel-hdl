# RavelHDL Repair Prompt Template

You are repairing RavelHDL source.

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
