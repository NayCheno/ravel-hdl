# RavelHDL 语言设计文档

## 设计目标

RavelHDL 的语法必须同时满足三方需求：

```text
人类：能读、能 review、接近 RTL 习惯
LLM：低熵、结构固定、少歧义、易修复
编译器：可解析、可检查、可 lowering、可优化
```

## 基本风格

采用大括号和分号，不使用缩进作为语义：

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

## 关键语义规则

### 1. 端口必须显式声明

```ravel
input a: u8;
output y: u9;
```

没有隐式 net，没有隐式端口。

### 2. 状态必须集中声明

```ravel
reg acc: u32 reset 0;
reg busy: bit reset 0;
```

所有寄存器必须有 reset 策略。后续可支持 `reset none`，但需要显式写出。

### 3. `=` 与 `:=` 严格区分

```text
=   组合定义或 continuous drive
:=  寄存器 next-state 更新
```

示例：

```ravel
comb {
  next_count = count + 1;
}

seq on rising(clk) reset rst {
  count := en ? next_count : count;
}
```

### 4. `drive` 负责模块输出和 wire 的持续驱动

```ravel
drive value = count;
```

输出没有 `drive` 会报错。

### 5. `seq` 负责寄存器更新

```ravel
seq on rising(clk) reset rst {
  count := count + 1;
}
```

`seq` 内只能更新已经声明的 `reg`。

### 6. 不允许多驱动

同一个 output/wire/reg 不能在多个语义位置被写入。

### 7. 位宽转换应显式

推荐：

```ravel
sum = zext(a, 9) + zext(b, 9);
y = overflow ? 255 : trunc(sum, 8);
```

不推荐依赖隐式 Verilog 扩展和截断。

## 类型系统

基础类型：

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
stream<T>
mem<T, depth=N>
```

第一阶段实现：

```text
bit, bool, clock, reset, u<N>, i<N>, custom/raw type
```

## Surface syntax 与 Core profile

人类可以写较简洁的 surface syntax。LLM 默认生成更规整的 core profile。

Human-friendly surface:

```ravel
count += 1 when en;
```

LLM/core canonical form:

```ravel
seq on rising(clk) reset rst {
  count := en ? count + 1 : count;
}
```

编译器 pipeline：

```text
Surface RavelHDL
  ↓ desugar
Core RavelHDL
  ↓ check
Canonical IR
  ↓ emit
RTL / MLIR
```

## 协议一等公民

第二阶段引入：

```ravel
stream in: input ready_valid<u32>;
stream out: output ready_valid<u32>;

pipeline latency 2 initiation 1 {
  stage s0 when in.fire {
    x0 = in.data;
  }

  stage s1 {
    y1 = x0 + 1;
  }

  stage s2 {
    out.data = y1;
    out.valid = valid(s2);
  }
}
```

编译器负责展开 ready/valid 信号，并检查：

- valid/data 对齐；
- backpressure 传播；
- ready 环路；
- latency 声明与实现是否一致。

## Memory 一等公民

第二阶段引入：

```ravel
memory ram: sync_mem<u32, depth=1024, read_latency=1, ports=1>;

seq on rising(clk) reset rst {
  ram.write(waddr, wdata) when wen;
  rdata := ram.read(raddr);
}
```

目标是避免 LLM 手写不稳定的 RAM inference 模板。

## Pipeline 一等公民

第二阶段引入：

```ravel
pipeline latency 2 initiation 1 {
  stage s0 {
    m = a * b;
  }
  stage s1 {
    y = m + c;
  }
}
```

这样将微架构选择显式化，便于 QoR-aware generation。
