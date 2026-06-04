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

目标不是只生成 RTL，而是从 intent-level property 和 protocol primitive 生成 SVA、monitor、coverage hook，并把失败映射回 `.rvl` 源码。

## 5. Traceability

输出：

```text
build/foo.sv
build/foo.sva
build/foo.trace.json
build/foo.diagnostics.json
```

设计目标：

- AST 节点保留 `Span`；
- 高层 protocol/pipeline/property/QoR 节点分配 `IntentId`；
- generated RTL/SVA span 映射回 `.rvl` source span；
- 仿真、形式验证、综合和 QoR feedback 可以进入 intent-level repair loop。

## 6. QoR-guided repair

循环：

```text
RavelHDL → SV → synth → QoR report → compressed feedback → LLM modifies RavelHDL
```

## 7. Design-space exploration

候选语法：

```ravel
tune {
  latency in 1..4;
  fifo_depth in {4, 8, 16, 32};
  mul_resource in {lut, dsp};
  objective: minimize_area subject_to fmax >= 400MHz;
}
```

目标是生成多个候选、综合得到 Pareto frontier，再由人类或 LLM 选择下一轮优化方向。

## 8. CIRCT backend

路线：

```text
RavelHDL IR → textual MLIR/CIRCT → circt-opt/firtool → SystemVerilog
```

更深集成：

```text
RavelHDL IR → melior / C API → in-memory MLIR module
```

## 9. Dataset generation

生成 RavelHDL instruction-code pairs，用于微调小模型或做 constrained decoding。
