# RavelHDL 项目完整 idea 计划

## 一句话定义

**RavelHDL 是一门人类可读、LLM 易生成、编译器可严格检查的硬件意图语言。**

它不是让 LLM 直接写 Verilog，也不是让人类阅读 JSON IR，而是提供一个中间层：

```text
自然语言规格
  ↓
LLM 生成 RavelHDL
  ↓
Rust 编译器解析、检查、规范化
  ↓
SystemVerilog / CIRCT / FIRRTL
  ↓
仿真、形式检查、综合、QoR 反馈
```

## 背景问题

当前 LLM 生成 RTL 的问题不是只在语法层。真正困难包括：

1. 端口、位宽、signedness、reset 等细节容易错；
2. `always_comb` / `always_ff` / continuous assign 的边界容易混；
3. ready/valid、memory、pipeline 等工程协议很容易生成“能编译但语义错”的代码；
4. Chisel 需要 LLM 同时处理 Scala host language 和硬件语义；
5. CIRCT/MLIR IR 虽强，但不适合 LLM 直接生成；
6. JSON IR 对 LLM 友好，但对人类审查不友好。

## 核心研究假设

> 如果一门硬件 DSL 同时具备人类可读表面语法、LLM-friendly canonical profile、强静态检查和修复式诊断，则它可以在 LLM-assisted RTL generation 中同时提升功能正确率、人类审查效率和 QoR 可控性。

## 为什么引入 Rust

RavelHDL 的核心不是脚本任务，而是语言工具链任务。Rust 适合承担：

- parser；
- AST / IR；
- type checker；
- width checker；
- state checker；
- protocol checker；
- diagnostics；
- SystemVerilog emitter；
- 后续 MLIR/CIRCT bridge。

Python 继续保留给：

- LLM 调用；
- repair loop；
- benchmark orchestration；
- CSV/JSONL 结果处理；
- 绘图和论文表格生成。

## 项目差异化

| 对象 | 优点 | 缺点 | RavelHDL 的处理 |
|---|---|---|---|
| Verilog/SystemVerilog | 人类熟悉、工具成熟 | 语言歧义和历史包袱多 | 用受限语义和检查器降低错误空间 |
| Chisel | 生成能力强、类型安全 | 混入 Scala host language | 保留生成能力，但限制元编程自由度 |
| JSON IR | LLM 低熵、易检查 | 人类阅读差 | JSON 只作为内部 canonical IR，不暴露为主语法 |
| Raw CIRCT/MLIR | 后端优化能力强 | LLM 直接生成难 | 通过 RavelHDL lowering 到 CIRCT |
| CPPL-style frontend | 证明 compiler-mediated 方向有效 | 更偏 Python DSL + JSON IR | RavelHDL 更强调人类可读 syntax、protocol、pipeline、QoR |

## MVP 范围

第一版不要支持完整硬件世界。MVP 支持：

- module；
- input/output；
- `uN` / `iN` / `bit` / `bool` / `clock` / `reset`；
- `reg` with reset；
- `wire`；
- `comb`；
- `seq`；
- `drive`；
- `assert`；
- 简单 enum/FSM；
- SystemVerilog emitter。

设计目标，但可以第二阶段实现：

- ready/valid stream；
- sync memory；
- pipeline stage；
- MLIR/CIRCT textual emitter；
- Verilator/Yosys 集成；
- LLM repair loop。

## 论文主张

论文不是宣称“新语言替代 Verilog”，而是提出：

> 面向 LLM 的硬件生成系统需要一门介于人类 HDL 和编译器 IR 之间的语言。RavelHDL 用人类可读语法表达硬件意图，用 Rust 编译器实现静态检查和 deterministic lowering，用反馈闭环提升 LLM 生成质量。

## 成功标准

最低成功标准：

1. 同一批 spec 下，RavelHDL 的 syntax/check pass rate 高于 direct Verilog；
2. RavelHDL 修复轮数少于 direct Verilog；
3. 人类读者能比 JSON IR 更快发现错误；
4. 生成 SystemVerilog 能通过仿真；
5. 小型模块综合结果在面积/时序上不显著劣于手写 baseline。

更强成功标准：

1. 对 ready/valid/pipeline/memory 类任务，RavelHDL 显著减少协议错误；
2. QoR feedback loop 能自动改进 Fmax 或面积；
3. CIRCT lowering 后比 direct SV emitter 有可测 QoR 改进。
