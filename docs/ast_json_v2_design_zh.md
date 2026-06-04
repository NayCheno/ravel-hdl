# AST JSON v2 设计文档

更新时间：2026-06-04。
关联文档：`docs/ast_json_schema.md`（v1 schema）。

## 目标

为 CIRCT/MLIR backend、external tooling、trace sidecar 和 benchmark artifact
提供稳定的、typed 的 AST JSON representation。当前 v1 schema 把 parsed expression
存为 serde-skipped 字段，只保留 raw RHS/LHS string；v2 目标是将 parsed expression
作为可选序列化字段暴露。

## 背景

当前 v1 schema 的 `ast-json` 有以下限制：

- `SeqAssign.rhs` 是 raw string（例如 `"en ? count + 1 : count"`）；
- `Drive.lhs` / `Drive.rhs` 是 raw string；
- `CombAssign` 的 `lhs` / `rhs` 是 raw string；
- `MemoryWrite.addr` / `MemoryWrite.data` / `MemoryWrite.enable` 是 raw string；
- Parsed `Expr` AST（`Ident`、`IntLiteral`、`Binary`、`Ternary` 等）存在 but
  serde-skipped，不出现在 `ast-json` 输出中。

这对 seed compiler 是实用设计，但阻碍：
1. CIRCT lowering（需要 typed AST 做 dialect mapping）；
2. Trace sidecar（需要 AST-level source→emit mapping）；
3. External tooling（Python analysis harness 需要 typed expression 做 dependency
   analysis/comparison）。

## v2 Schema 设计

### 新增 command

```bash
ravel ast-json --schema v2 <file.rvl>
```

或单独 binary/CLI entry：

```bash
ravel typed-ast-json <file.rvl>
```

**推荐：** 新增 `--schema v2` flag，保持 `ravel ast-json` 作为 v1 默认入口。
不引入新 binary。

### v2 输出结构

v2 输出在 v1 的基础上新增 `expr` 字段，位于每个有 parsed expression 的节点上：


### v2 Golden 示例（设计参考）

`docs/ast-json-v2-golden-counter.json` 展示了 `examples/counter.rvl` 的预期 v2 输出。
该文件为设计参考，非机器生成；待 v2 CLI 实现后将替换为实际输出的 golden 文件并移入
`tests/golden/`。
```json
{
  "name": "Counter",
  "ports": [...],
  "seqs": [
    {
      "clock": "clk",
      "reset": "rst",
      "assigns": [
        {
          "lhs": "count",
          "rhs": "en ? count + 1 : count",
          "rhs_expr": {
            "kind": "Ternary",
            "condition": {
              "kind": "Ident",
              "name": "en"
            },
            "consequent": {
              "kind": "Binary",
              "op": "Add",
              "lhs": { "kind": "Ident", "name": "count" },
              "rhs": { "kind": "IntLiteral", "value": 1 }
            },
            "alternative": {
              "kind": "Ident",
              "name": "count"
            }
          },
          "span": { ... }
        }
      ]
    }
  ]
}
```

### Expression node schema

| Kind | Fields | Notes |
|---|---|---|
| `Ident` | `name: string` | 标识符引用 |
| `IntLiteral` | `value: integer` | 十进制整数字面量 |
| `BoolLiteral` | `value: boolean` | `true` / `false` |
| `Unary` | `op: string`, `expr: Expr` | `!x` |
| `Binary` | `op: string`, `lhs: Expr`, `rhs: Expr` | `+`, `-`, `==`, `&&` 等 |
| `Ternary` | `condition: Expr`, `consequent: Expr`, `alternative: Expr` | `c ? t : f` |
| `FieldAccess` | `object: string`, `field: string` | `in.valid`, `out.data` |
| `MethodCall` | `object: string`, `method: string`, `args: [Expr]` | `zext(x, 8)`, `ram.read(addr)` |
| `Call` | `callee: string`, `args: [Expr]` | 通用函数调用 |

### Target 节点 schema

| Kind | Fields | Notes |
|---|---|---|
| `Ident` | `name: string` | `count` |
| `FieldAccess` | `object: string`, `field: string` | `out.fire`（主要 ready/valid context） |

### Expression 覆盖节点

v2 在以下节点新增 `expr`（或 `target_expr`）字段：

| v1 节点 | v2 新增字段 | 类型 | 未解析时 |
|---|---|---|---|
| `SeqAssign` | `rhs_expr` | `Expr \| null` | `null` |
| `SeqAssign` | `lhs_expr` | `TargetRef \| null` | `null` |
| `Drive` | `rhs_expr` | `Expr \| null` | `null` |
| `Drive` | `lhs_expr` | `TargetRef \| null` | `null` |
| `CombAssign` | `rhs_expr` | `Expr \| null` | `null` |
| `CombAssign` | `lhs_expr` | `TargetRef \| null` | `null` |
| `MemoryWrite` | `addr_expr` | `Expr \| null` | `null` |
| `MemoryWrite` | `data_expr` | `Expr \| null` | `null` |
| `MemoryWrite` | `enable_expr` | `Expr \| null` | `null` |
| `MemoryRead` | `addr_expr` | `Expr \| null` | `null` |
| `SeqWhen` | `condition_expr` | `Expr \| null` | `null` |
| `SeqMatch` | `subject_expr` | `Expr \| null` | `null` |
| `Assertion` | `property_expr` | `Expr \| null` | `null` |

所有新字段均为 optional (`null` 表示 parser 未解析该 expression，raw string 仍保留在原字段中)。

### Raw vs Parsed 区分

v2 的 key insight：**同时保留 raw string 和 parsed expression**。

- `rhs` / `lhs` 等 raw string 字段**继续存在**（v1 backward compatibility）；
- `rhs_expr` / `lhs_expr` 为 **optional typed addition**；
- 工具可以选择读取 raw string（简单分析）或 typed expression（深层分析）；
- 如果 `rhs_expr` 为 `null`，则 expression 是 unsupported/raw-fallback，工具可以检测并适当地降级处理。

## v1/v2 兼容策略

### Phase 1：设计+文档（当前）

- 本设计文档
- 不改动任何代码
- v1 `ast-json` goldens 不变
- Cargo.toml 依赖不变

### Phase 2：实现（后续 PR）

- 移除 `rav parser` 中 `Expr` / `TargetRef` 字段的 `#[serde(skip)]` 注解
- 在 output format 中添加 `expr` / `target_expr` 字段
- 为 `null` expression 新增 `null` JSON 输出
- 实现 `--schema v2` CLI flag
- 生成 v2 goldens for representative gates（counter, fsm_memory_guarded, ready_valid_register_slice）

### Phase 3：迁移（后续 PR）

- 更新 Python harness 读取 v2 字段
- 修复和工具集成
- Benchmark protocol 使用 v2 fields

### 非破坏性保证

- v1 `ast-json` goldens **不会因 v2 而改变**
- v1 command `ravel ast-json <file>` 继续输出 v1 schema
- v2 是 additive, not replacement
- 现有 CLi golden tests（`ast_json_current_gate_examples_match_goldens`）继续通过
- 没有删除任何 serde 字段的计划，直到迁移完成

## 非目标

- 不在此阶段实现
- 不实现 full type inference 或 width deduction
- 不改变 checker/emitter parser 逻辑
- 不影响 current gate status
- 不强制所有 expression 都有 typed representation

## 验收

```bash
cargo run -p ravel-cli -- ast-json examples/counter.rvl
cargo test -p ravel-cli --test cli
git diff --check
```

当前 `ravel ast-json` 继续输出 v1 schema。所有 golden tests 仍然通过。
v2 实现不在本 PR scope 内。
