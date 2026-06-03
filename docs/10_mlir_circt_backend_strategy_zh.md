# MLIR/CIRCT 后端策略

## 不在 MVP 中直接做深度集成

MVP 的目标是验证 RavelHDL 语言设计和 LLM 生成效果。过早写 MLIR dialect/pass 会让项目复杂度明显上升。

## 推荐路线

### Step 1：SystemVerilog text emitter

优点：

- 最快端到端；
- 容易用 Verilator/Icarus/Yosys 验证；
- 方便生成 golden tests。

### Step 2：Textual MLIR/CIRCT emitter

输出类似：

```text
hw.module @Counter(%clk: i1, %rst: i1, %en: i1) -> (value: i8) { ... }
```

此阶段可以通过外部工具验证语法，不需要 in-memory binding。

### Step 3：melior / MLIR C API

若需要程序化构建 MLIR module，可以评估 Rust binding。

### Step 4：C++/TableGen dialect

只有在需要自定义优化 pass、rewrite pattern 或复杂 dialect semantics 时才进入该阶段。

## 后端选择矩阵

| 阶段 | 后端 | 工程成本 | 研究收益 |
|---|---|---:|---:|
| Phase 1 | SV text | 低 | 中 |
| Phase 2 | textual CIRCT | 中 | 高 |
| Phase 3 | melior/C API | 中高 | 高 |
| Phase 4 | C++ dialect/pass | 高 | 很高 |

## 论文叙事

论文可以先以 SV emitter 完成核心实验，再把 CIRCT backend 作为增强实验或 future work。如果时间允许，再加入 CIRCT 结果作为 QoR backend 对比。
