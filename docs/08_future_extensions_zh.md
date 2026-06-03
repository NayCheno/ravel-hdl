# 未来扩展

## 1. RavelHDL formatter

让 LLM 生成的 RavelHDL 变成统一风格，降低 human review 成本。

## 2. Language server

提供：

- syntax highlight；
- diagnostics；
- hover type；
- go to definition；
- format on save。

## 3. Protocol library

内置：

- ready_valid；
- AXI-lite；
- APB；
- SRAM port；
- FIFO interface。

## 4. Formal/property integration

语法：

```ravel
assert never grant0 && grant1;
assume in.valid stable_until in.fire;
cover eventually out.fire;
```

## 5. QoR-guided repair

循环：

```text
RavelHDL → SV → synth → QoR report → compressed feedback → LLM modifies RavelHDL
```

## 6. CIRCT backend

路线：

```text
RavelHDL IR → textual MLIR/CIRCT → circt-opt/firtool → SystemVerilog
```

更深集成：

```text
RavelHDL IR → melior / C API → in-memory MLIR module
```

## 7. Dataset generation

生成 RavelHDL instruction-code pairs，用于微调小模型或做 constrained decoding。
