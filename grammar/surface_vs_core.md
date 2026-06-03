# Surface Syntax vs Core Syntax

RavelHDL may expose human-friendly syntax but lower it into a core form before checking.

## Example

Surface:

```ravel
count += 1 when en;
```

Core:

```ravel
seq on rising(clk) reset rst {
  count := en ? count + 1 : count;
}
```

## Rule

The compiler should only trust core/canonical IR. Surface syntax is sugar.

```text
Surface RavelHDL → desugar → Core RavelHDL → AST → IR → RTL
```
