# 从 Python seed 到 Rust seed 的迁移说明

## 原 Python seed 的价值

原版 Python seed 适合快速固定想法：

- 文档；
- 语法样例；
- 简单 parser；
- 简单 SV emitter。

但它不适合作为长期 compiler core。

## 迁移目标

```text
Python prototype
  ↓
Rust compiler core
  ↓
Python experiment harness
```

## 哪些部分迁移到 Rust

| 模块 | 迁移原因 |
|---|---|
| AST | Rust enum/struct 更适合表达语法树 |
| Parser | 需要 span、错误恢复、稳定 diagnostics |
| Checker | 需要长期维护、强类型、低运行时错误 |
| IR | 需要 canonicalization 和多 backend |
| SV emitter | 需要 deterministic output 和 snapshot tests |
| CLI | 单 binary 易部署 |

## 哪些部分保留 Python

| 模块 | 保留原因 |
|---|---|
| LLM API 调用 | Python 生态成熟，迭代快 |
| benchmark orchestration | CSV/JSONL/并行脚本方便 |
| 结果分析 | pandas/matplotlib 方便 |
| paper table generation | Python 更高效 |

## 兼容策略

Rust CLI 输出 JSON diagnostics，使 Python repair loop 不依赖 Rust 内部 API：

```bash
ravelc check --json examples/counter.rvl
```

Python 只处理文件和 JSON，不直接链接 Rust crate。
