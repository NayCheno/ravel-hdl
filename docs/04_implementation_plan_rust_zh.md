# Rust 版实现计划

## Phase 0：需求冻结

产出：

- 语言核心语法冻结 v0.1；
- benchmark seed tasks；
- direct Verilog baseline prompt；
- RavelHDL core profile prompt；
- CI skeleton。

## Phase 1：最小 parser + AST

支持：

- module；
- input/output；
- reg reset；
- seq block；
- drive；
- raw expression。

验收：

```bash
cargo run -p ravel-cli -- ast-json examples/counter.rvl
```

## Phase 2：静态检查

实现：

- duplicate symbol check；
- undeclared symbol check；
- output drive check；
- register reset check；
- seq assignment target check；
- multiple assignment check。

验收：

```bash
cargo run -p ravel-cli -- check examples/counter.rvl
cargo run -p ravel-cli -- check examples/invalid/missing_drive.rvl
```

## Phase 3：SystemVerilog emitter

实现：

- port declaration；
- reg declaration；
- always_ff；
- reset branch；
- continuous assign。

验收：

```bash
cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o build/counter.sv
```

## Phase 4：formatter + canonicalizer

实现：

- stable pretty-printer；
- surface syntax desugaring；
- canonical core profile output；
- snapshot tests。

## Phase 5：LLM repair loop

实现 Python harness：

```text
spec → model → RavelHDL → ravelc check → diagnostics JSON → model repair → repeat
```

验收：

- 记录 pass@1；
- 记录 pass@k；
- 记录平均修复轮数；
- 记录 cold-start example budget / prompt budget / repair budget；
- 输出 JSONL 结果。

## Phase 6：协议和 memory primitives

实现：

- `stream ready_valid<T>`；
- `in.fire`；
- simple ready/valid expansion；
- `sync_mem<T, depth=N, read_latency=M>`；
- RAM backend pattern；
- protocol diagnostics；
- protocol-derived default assertion/monitor skeleton。

## Phase 7：property / traceability

实现：

- `property` block AST；
- basic property checker；
- SVA lowering path with checker rejection for unsupported property syntax；
- AST `Span` preservation audit；
- `IntentId` allocation（已完成：ravel-ir canonicalization 中分配）；
- source-to-RTL trace map schema and emission（已完成：ravel-ir 中 TraceMap）。

## Phase 8：pipeline/QoR hints and feedback

- `pipeline latency L initiation I`；
- stage variables；
- valid/data alignment；
- basic retiming/pipeline checks；
- `qor` / `implementation` hints；
- synthesis feedback fields；
- QoR report compression for LLM repair。

## Phase 9：MLIR/CIRCT backend

第一步：emit textual MLIR/CIRCT dialect subset。

第二步：调用外部 `firtool` / `circt-opt`。

第三步：根据需要评估 melior 或 C++ bridge。

## Phase 10：论文系统化

产出：

- 完整 benchmark；
- baseline 对比；
- ablation study；
- human readability study；
- verification collateral study；
- traceability/debugging study；
- QoR table；
- paper draft。
