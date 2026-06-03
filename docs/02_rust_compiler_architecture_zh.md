# Rust 编译器架构

## 总体原则

RavelHDL 编译器核心用 Rust 写，原因是该项目需要长期维护的强类型 AST/IR、静态检查、错误诊断和多后端 lowering。Rust 适合把非法状态尽可能前移到类型系统，而不是让运行时字典字段检查承担复杂语义。

## 总 pipeline

```text
.rvl source
  ↓
ravel-parser
  ↓
ravel-ast
  ↓
ravel-check
  ↓
ravel-ir
  ↓
ravel-emit-sv      Phase 1
  ↓
SystemVerilog
```

未来：

```text
ravel-ir
  ↓
ravel-emit-mlir    Phase 2
  ↓
Textual MLIR/CIRCT
  ↓
circt-opt / firtool
  ↓
SystemVerilog
```

## Workspace 分层

```text
crates/ravel-span
  Source span and location model.

crates/ravel-ast
  Source-level AST, hardware types, statements, modules.

crates/ravel-parser
  Parses RavelHDL text into AST.
  MVP uses a minimal parser; later can migrate to chumsky/pest/lalrpop.

crates/ravel-check
  Name resolution, type checks, output-drive checks, state-update checks.

crates/ravel-ir
  Desugaring and canonical IR placeholder.

crates/ravel-emit-sv
  SystemVerilog emitter.

crates/ravel-diagnostics
  Diagnostic model, eventually ariadne-style human diagnostics and JSON diagnostics for LLM repair.

crates/ravel-cli
  Command line driver.
```

## 为什么不是一开始接 MLIR/CIRCT API

一开始直接接 MLIR/CIRCT API 会带来过高复杂度：

- MLIR dialect/pass 通常走 C++/TableGen 生态；
- CIRCT 工具链版本依赖较强；
- Rust binding 可以作为后续桥接方案，但不应阻塞语言 MVP；
- 第一阶段最需要验证的是：语法、静态检查、LLM 生成/修复是否有效。

因此路线为：

```text
Phase 1: Rust → SystemVerilog text emitter
Phase 2: Rust → textual MLIR/CIRCT emitter
Phase 3: Rust + melior / C API bridge
Phase 4: C++/TableGen out-of-tree MLIR dialect/pass if needed
```

## 诊断设计

诊断同时服务两类用户：

1. 人类工程师；
2. LLM repair loop。

因此每个错误都应有：

```text
code: RVLxxxx
severity: error/warning/note
message: human-readable message
span: file/line/column/range
hint: repair hint
related: optional related spans
```

示例：

```text
error[RVL0201]: output `value` is not driven
  --> examples/counter.rvl:4:10
   |
 4 |   output value: u8;
   |          ^^^^^ declared here
   |
help: add `drive value = <expr>;` at module scope
```

机器可读 JSON：

```json
{
  "code": "RVL0201",
  "severity": "error",
  "message": "output `value` is not driven",
  "hint": "Add `drive value = <expr>;` at module scope."
}
```

## 编译器可信边界

LLM 只生成候选 RavelHDL。可信边界从 parser 开始：

```text
untrusted: LLM output
trusted: parser/checker/canonicalizer/emitter/simulator/synthesis tool
```

这使研究主张更强：RavelHDL 不是“prompt trick”，而是 compiler-mediated hardware generation system。
