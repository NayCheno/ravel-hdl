# RavelHDL Language Design

## 1. Design Principles

RavelHDL 的语言设计服务于 intent-to-RTL 流程，而不是做一门普通 HDL：

- Human-reviewable surface syntax：工程师 review 接口、状态、协议、pipeline、memory timing、property、QoR intent，而不是所有 RTL 展开细节。
- LLM canonical profile：默认生成形态低熵、结构固定、少语法糖，便于 constrained decoding 和 repair。
- Explicit state：寄存器、reset、状态转移显式出现。
- Explicit protocol：ready/valid、FIFO、memory latency、arbiter 等协议目标应成为可检查结构。
- Explicit timing/pipeline intent：latency、initiation interval、stage 边界和 valid/data 对齐必须可审查。
- Explicit QoR hints：resource binding、target Fmax、area/latency/throughput objective 应在 RTL lowering 前表达。
- Embedded properties：安全性、活性、协议和 latency contract 应能生成 SVA/monitor/coverage。
- Source traceability：AST `Span`、`IntentId` 和 trace map（ravel-ir 库 API，暂未 CLI 暴露）把生成 RTL 的问题映射回 `.rvl` 源码。

## 2. Core Syntax

当前 Phase 0 / limited gates 使用大括号和分号，不用缩进作为语义：

```ravel
module Counter {
  input clk: clock;
  input rst: reset;
  input en: bit;
  output value: u8;

  reg count: u8 reset 0;

  seq on rising(clk) reset rst {
    count := en ? count + 1 : count;
  }

  drive value = count;
}
```

核心语义：

- `input` / `output`：端口必须显式声明，没有 implicit net。
- `reg ... reset ...`：状态集中声明，reset 策略显式。
- `wire` / `comb`：当前已有有限 seed surface，用于组合临时量。
- `seq on rising(clk) reset rst`：寄存器 next-state 更新。
- `drive`：输出、wire 和当前支持的 module-owned stream field 使用显式驱动。
- `when` / `match`：当前仅支持有限 sequential guard 和 minimal enum-state FSM slice。
- `=` 与 `:=` 分离：`=` 用于组合定义或 continuous drive，`:=` 只用于寄存器更新。
- 位宽转换使用 `zext`、`sext`、`trunc`，不依赖隐式 Verilog 扩展或截断。

类型草案：

```text
bit
bool
clock
reset
u<N>
i<N>
enum {...}
struct {...}
array<T, N>
ready_valid<T>
fifo<T, depth=N>
sync_mem<T, depth=N, read_latency=M>
```

当前实现支持的子集以 `docs/project_status_zh.md` 为准；上面的 protocol/property/QoR 形态包含路线图内容。

## 3. Protocol Primitives

协议是 RavelHDL 的核心设计目标，不应由 LLM 手写底层 ready/valid 展开逻辑。

目标语法示例：

```ravel
stream in  : input  ready_valid<u32>;
stream out : output ready_valid<u32>;

pipeline latency 2 initiation 1 {
  stage s0 when in.fire {
    x = in.data;
  }

  stage s1 {
    y = x + 1;
  }

  stage s2 {
    out.data = y;
  }
}

property data_latency {
  in.fire -> after[2] out.valid && out.data == delay(in.data + 1, 2);
}
```

Protocol checker 应覆盖：

- valid/data 对齐；
- backpressure 传播；
- FIFO full/empty；
- memory read latency；
- pipeline stall；
- arbiter fairness；
- ready 组合环；
- multi-cycle done/ready 合约。

当前 compiler 只实现了 limited ready/valid stream field、RHS `.fire` helper、ready/valid passthrough 和 explicit-register buffer 小切片；pipeline stage、FIFO 和完整 protocol checker 仍是设计目标。

## 4. QoR Constructs

RavelHDL 不声称自动得到更好 QoR。它的目标是把 QoR intent 显式化，使候选生成和综合反馈有可审查对象。

候选模块级语法：

```ravel
qor {
  objective: minimize_area subject_to fmax >= 400MHz;
  latency: 2;
  initiation_interval: 1;
  resource mul: dsp;
  memory ram: bram;
}
```

候选 implementation block：

```ravel
implementation {
  schedule: pipeline;
  latency: 2;
  initiation_interval: 1;
  resource mul: dsp;
  target_fmax_mhz: 500;
}
```

这些 hint 是否是硬约束、优化偏好或评测目标，需要在 checker、lowering 和 benchmark 中分别定义。当前 Phase 0 不实现 QoR block，也不把综合工具作为 validation gate。

## 5. Properties

RavelHDL 的 property 目标是从意图层生成 SVA、monitor、coverage hook 和 traceable diagnostics。

候选语法：

```ravel
property no_empty_pop {
  always !(fifo.empty && pop.fire);
}

property no_full_push {
  always !(fifo.full && push.fire);
}

property latency_contract {
  in.fire -> eventually[2] out.fire;
}
```

Property expression 草案：

```text
always expr
never expr
eventually[N] expr
after[N] expr
delay(expr, N)
```

当前 parser/AST 支持 `assert` skeleton，SystemVerilog emitter 对可解析 property 形式的断言做 SVA lowering；`assert never expr;` 会作为 negated boolean property lowering。不支持的语法（property block、sequence、timing 表达式、连续蕴含等）由 checker 以 `RVL0632` 拒绝，避免 current gate 静默注释回退。

## 6. Human Profile vs Canonical Profile

Human profile 可以保留少量可读 shorthand；canonical profile 是 LLM 默认生成和 formatter 稳定输出的目标形式。

Human-friendly surface:

```ravel
count += 1 when en;
```

Canonical profile:

```ravel
seq on rising(clk) reset rst {
  count := en ? count + 1 : count;
}
```

Canonical profile 规则：

- ports before state；
- registers before seq blocks；
- `:=` only for register updates；
- `=` only for local combinational definitions；
- `drive` only for output/wire/stream-field continuous drivers；
- protocol primitives instead of handwritten ready/valid expansion；
- explicit `zext` / `sext` / `trunc` for width conversions；
- property blocks for protocol and latency contracts；
- QoR blocks when performance/area/latency/throughput constraints exist；
- no implicit state, no implicit width conversion, no host-language computation。

## 7. Lowering and Traceability

RavelHDL lowering should eventually emit more than RTL:

```text
build/foo.sv
build/foo.sva
build/foo.trace.json
build/foo.diagnostics.json
```

Trace map（已在 ravel-ir 中实现）设计结构：

```rust
pub struct IntentId(pub u32);

pub struct TraceRecord {
    pub intent_id: IntentId,
    pub source_file: String,
    pub source_span: Span,
    pub generated_file: String,
    pub generated_span: Span,
    pub kind: TraceKind,
}
```

The MVP emits SystemVerilog directly for controllability and rapid evaluation. Later versions can lower to textual MLIR/CIRCT or integrate through MLIR/CIRCT APIs to reuse existing hardware compiler infrastructure.
