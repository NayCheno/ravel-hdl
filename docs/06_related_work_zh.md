# 相关工作笔记

## VerilogEval / RTLLM / OpenLLM-RTL

这些工作说明 LLM 生成 RTL 是真实研究问题，并且需要标准 benchmark、测试用例和验证流程。RavelHDL 应该复用这些任务作为 baseline，而不是自造只对自己有利的小集合。

## VerilogCoder / agent-based RTL generation

这类工作表明：LLM 单次生成 RTL 不够可靠，必须接入语法检查器、仿真器、波形工具、调试反馈。RavelHDL 的 repair loop 与此一致，但把目标语言改为更可检查的硬件意图语言。

## Chisel / FIRRTL

Chisel 证明高级硬件构造语言有价值，但其 Scala embedded DSL 对 LLM 不一定友好。RavelHDL 借鉴其生成能力和 FIRRTL/CIRCT lowering 思想，但避免 host language 复杂度。

## CIRCT / MLIR

CIRCT/MLIR 是 RavelHDL 后端方向。RavelHDL 不让 LLM 直接写 raw MLIR，而是用人类可读 DSL 作为前端，再 lowering 到硬件 compiler infrastructure。

## Calyx

Calyx 的 cells/wires/control 分离对 RavelHDL 很有启发，特别是把结构、组合连接和控制调度分开，能降低 LLM 生成的交错复杂度。

## CPPL

CPPL 是最接近的相关工作之一：它把 LLM-assisted hardware generation 转为 compiler-mediated frontend problem，并使用 Python DSL + JSON-like IR + CIRCT lowering。RavelHDL 的差异化是：

1. 表面语法以人类可读为首要目标；
2. 编译器核心采用 Rust；
3. JSON/structured IR 只作为内部 canonical form；
4. 更强调 protocol、pipeline 和 QoR intent；
5. 把 human readability 作为一等评测指标。
