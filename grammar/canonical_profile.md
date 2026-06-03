# RavelHDL LLM Canonical Profile

The canonical profile is the subset that LLMs should generate by default.

## Required layout

```text
module Name {
  input ...;
  output ...;

  reg ... reset ...;
  wire ...;

  comb { ... }

  seq on rising(clk) reset rst {
    ...
  }

  drive ... = ...;
}
```

## Restrictions

- No shorthand assignments.
- No implicit declarations.
- No multiple modules unless hierarchy is requested.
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
