# RavelHDL 项目 idea 计划

## 一句话定位

**RavelHDL 是一门面向 LLM 辅助 RTL 生成的人类可审查硬件意图语言，用于在确定性降到可综合 RTL 之前，将协议行为、微架构选择、验证属性、QoR 约束和源码追踪信息显式化。**

它不是普通“新 HDL”，也不是假设 LLM 已经在预训练中学会了这门语言。RavelHDL 研究的是：在几乎没有预训练语料的情况下，能否通过低熵语法、canonical profile、grammar-constrained generation、语义化 compiler diagnostics、协议级抽象、验证属性和 QoR 约束，把 LLM 辅助 RTL 生成从低层文本生成提升为可审查、可验证、可优化的 intent-to-RTL 流程。

## 背景

直接让 LLM 生成 Verilog/SystemVerilog 正在快速进步，Verilog/SystemVerilog 也因为预训练语料和成熟工具链仍然是强 baseline。但直接 RTL 生成会把设计意图隐藏在低层代码里：

1. protocol 行为、valid/data 对齐、backpressure 和 memory latency 常常是隐式展开逻辑；
2. pipeline stage、latency、II、resource binding 和 target Fmax 往往不在源码中作为可检查意图出现；
3. assertion、monitor、coverage 和 trace map 常常需要事后补齐；
4. 人类 review 的对象是大量寄存器、wire 和控制细节，而不是接口、状态、协议和微架构意图；
5. 生成 RTL 出错后，错误很难映射回高层设计意图，LLM repair 也容易退化为 patch 低层 RTL。

## 核心矛盾

旧叙事把重点放在“语法更简单，所以 LLM 更容易生成”。这个说法不足以回答 cold-start 问题：如果 RavelHDL 是新语言，LLM 几乎没有见过它，为什么它会比 Verilog/SystemVerilog 更适合作为生成目标？

新的研究问题是：

> 在几乎没有预训练语料的情况下，一门人类可审查、语法可约束的硬件意图语言，能否让 LLM 生成的 RTL 比直接生成 RTL 更易审查、更易验证、且 QoR 更可控？

因此，RavelHDL 的 LLM-friendly 不等于 pretraining-friendly。它指的是目标表示具有低语法熵，支持 grammar-constrained decoding，暴露编译器可检查结构，能产生语义化诊断，并且具备较短的自动修复路径。

## 人、LLM、编译器和工具的分工

```text
LLM:      生成候选硬件意图、修复编译器诊断、提出微架构候选
Human:    审查接口、状态、协议、pipeline、QoR intent、property
Compiler: 解析、类型检查、协议检查、QoR hint 检查、生成 RTL/SVA/trace map
Tools:    仿真、形式验证、综合、QoR feedback
```

## 核心价值点

### 1. 可审查性

RavelHDL 将人类审查对象从低层 RTL 展开逻辑提升到意图层制品：接口、状态、协议契约、流水级、存储器时序、QoR 约束和验证属性。JSON IR 可以低熵，但硬件工程师通常不愿直接 review JSON；RavelHDL 保留代码风格 surface syntax，同时让编译器能检查结构化意图。

### 2. 协议正确性

ready/valid backpressure、valid/data 对齐、FIFO full/empty、memory read latency、pipeline stall、arbiter fairness 和 ready 组合环是 LLM 直接写 RTL 时常见错误源。RavelHDL 的设计目标是把 `ready_valid`、`fifo`、`sync_mem`、`pipeline`、`arbiter` 等协议和时序结构做成一等语言结构，并由 compiler/protocol checker 和默认 SVA/monitor 约束它们。

### 3. QoR 可控性

功能正确不等于面积、频率、延迟和吞吐满足目标。RavelHDL 通过显式表示 latency、initiation interval、resource binding、target fmax、area/frequency objective，把 QoR intent 放在 lowering 之前。后续实验应让综合报告反馈到 RavelHDL 意图层，而不是直接 patch 低层 RTL。

### 4. 验证制品生成

RavelHDL 不应只 emit RTL。长期目标是从 intent-level property 和 protocol primitive 生成 SystemVerilog Assertions、monitor、coverage hook、testbench skeleton 和 trace map，使 LLM 生成的硬件更容易验证。

### 5. 源码追踪和调试

每个 AST 节点保留 `Span`，高层意图节点分配 `IntentId`，lowering 生成 source-to-RTL trace map。仿真、断言、综合或 QoR 报告中的问题应能映射回 `.rvl` 源码，服务人类调试和 LLM repair。

### 6. 设计空间探索

硬件设计通常是在面积、频率、延迟、吞吐和功耗之间权衡。RavelHDL 应允许表达 tunable design parameters，让 compiler/scripts 生成多个候选，通过 QoR 工具得到 Pareto frontier，再由人类或 LLM 选择下一步优化方向。

## 与现有方向的差异

| 对象 | 需要承认的优势 | RavelHDL 的定位 |
|---|---|---|
| Direct Verilog/SystemVerilog | 预训练数据多，工具成熟，是强 baseline | 把 protocol、memory、pipeline、property、QoR 和 traceability 检查前移到意图层 |
| Chisel/FIRRTL | 生成能力强，生态成熟 | 避免让 LLM 同时处理 Scala host language 和硬件语义 |
| JSON/structured IR | 低熵，易验证 | JSON 作为内部 canonical form，不作为主要人类 review 表示 |
| CPPL-style frontend | 证明 compiler-mediated frontend 有价值 | 更强调 human-reviewable syntax、protocol/property/QoR/traceability contract |
| Arch / AI-native HDL | first-class microarchitecture constructs | RavelHDL 更聚焦 cold-start generation、人类审查、验证制品、QoR feedback 和 source traceability |
| CIRCT/MLIR/Calyx | 后端基础设施和 IR 价值清楚 | MVP 先直接 emit SystemVerilog，后续再接 textual MLIR/CIRCT 或相关 API |

## MVP 范围

当前 Rust seed compiler 已支持小范围可验证切片：`module`、port、`reg reset`、`seq`、`drive`、有限 `wire/comb`、有限表达式检查、有限 ready/valid passthrough、有限 sync memory、有限 enum-state `match` / FSM，以及 SystemVerilog emission。具体支持矩阵以 `docs/project_status_zh.md` 和 `examples/status.json` 为准。

当前仍是设计目标、不能宣传为已完整支持：

- ready/valid pipeline stage 和 full FIFO；
- property/SVA/monitor/coverage lowering；
- QoR block、tuning 和 synthesis feedback loop；
- source-to-RTL trace map；
- full arbiter-scale FSM、memory accumulator、完整参数系统；
- CIRCT/MLIR 后端和 EDA gate。

## 非目标

- RavelHDL 不是 SystemVerilog 的 drop-in replacement。
- RavelHDL 不声称新语言会自动提升 LLM 生成能力。
- RavelHDL 不承诺没有综合反馈时 QoR 一定更好。
- RavelHDL 不替代硬件工程师 review。

## 成功标准

最低成功标准：

1. 在相同模型、prompt budget 和 repair budget 下，RavelHDL 的 cold-start parse/check/sim pass rate 具有竞争力。
2. 对 ready/valid、FIFO、pipeline、memory 任务，RavelHDL 的 protocol-specific failure 少于 direct SystemVerilog。
3. 人类 reviewer 能更快审查接口、状态、协议、pipeline、property 和 QoR intent。
4. RavelHDL 能生成可用 RTL，并逐步生成 SVA/monitor/trace map。
5. QoR 实验使用 area/Fmax/latency/throughput 度量，不把“性能更好”当作未经验证的主张。
