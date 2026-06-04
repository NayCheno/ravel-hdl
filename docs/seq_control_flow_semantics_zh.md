# Sequential Control-Flow Semantics

本文冻结并记录 Phase 7A/P7B 的 one-level sequential `when else` 语义，
以及 Phase 7C 的一层 nested sequential `when` 最小语义边界。
当前 compiler 已支持 `seq` 内一层 `when expr { ... }` 和
`when expr { ... } else { ... }` guard，也支持在该 branch 内再嵌套一层
`when` guard，并支持 `examples/fsm_minimal.rvl` 这种 minimal enum-state
sequential `match` / FSM slice。更深 nested `when`、`else if`、dangling `else`
和 arbiter-scale FSM / match branch memory lowering 仍不是 current support。

## Current Support

当前支持：

- `seq on rising(clk) reset rst { ... }`；
- top-level `seq` assignment；
- top-level sync memory read/write；
- 一层 `when expr { ... }`，branch 内允许 ordinary seq assignment 和当前
  sync memory read/write slice；
- 一层 `when expr { ... } else { ... }`，true/else branch 互斥执行；
- 一层 nested `when expr { ... }`，nested branch 的 current gate 只覆盖 ordinary
  seq assignment；
- module-scope `enum` declaration 和 minimal enum-state sequential `match` lowering；
- `when` condition 必须能推导为 `bool` 或 one-bit signal，否则报告 `RVL0310`。

当前不支持：

- 更深 nested `when`；
- arbiter-scale FSM dispatch、compound RHS enum expression 和 match branch memory
  lowering；
- `else if`；
- `comb` 或 module scope 中的 `when`；
- ready/valid pipeline/FIFO scheduling 或 memory method-call control semantics。

## One-Level `when else`

当前最小垂直切片只接受以下形态：

```ravel
seq on rising(clk) reset rst {
  when cond {
    state := next_when_true;
  } else {
    state := next_when_false;
  }
}
```

语义边界：

- `when else` 只允许出现在 `seq` reset-else 分支内。
- condition 复用现有 `when` expression inference：必须是 `bool` 或 one-bit signal。
- true branch 和 else branch 的 statement set 与当前 one-level `when` branch 一致：
  ordinary seq assignment、`write mem[addr] := data when en;`、`read mem[addr] -> reg;`。
- 不支持更深 nested `when`、`match`、`else if` 或 dangling `else`。
- 空 true branch 或 empty else branch 可作为 parser/formatter 形态保留；checker 不因
  branch 为空额外报错。

## Assignment Ownership

one-level `when else` 使用 branch-local ownership 加 sibling-level conflict 规则：

- 同一个 true branch 内重复赋值同一 register 仍报告 `RVL0305`。
- 同一个 else branch 内重复赋值同一 register 仍报告 `RVL0305`。
- 同一个 `when else` 的 true branch 和 else branch 互斥执行，因此允许两个 branch
  各自赋值同一 register 一次。
- top-level `seq` assignment 与任一 branch assignment 赋值同一 register 仍报告
  `RVL0305`，避免一个 clocked block 中混合 unconditional 和 guarded next-state owner。
- sibling control blocks 赋值同一 register 仍报告 `RVL0305`。例如两个并列 `when`
  或两个并列 `when else` 不共享 target ownership。
- 不同 `seq` block 赋值同一 register 仍报告 `RVL0306`。
- sync memory read target register 参与同一 assignment ownership 规则。

该策略刻意避免完整 control-flow dataflow analysis。RavelHDL seed compiler 只在
同一个 `when else` 节点内承认 true/else 的互斥性。

## Sync Memory Ownership

else branch 可使用当前 sync memory slice：

```ravel
when sel {
  write ram[addr_a] := data_a when wen_a;
  read ram[addr_a] -> out;
} else {
  write ram[addr_b] := data_b when wen_b;
  read ram[addr_b] -> out;
}
```

规则：

- 同一个 true branch 内对同一 memory 的重复 write 或重复 read 仍报告 `RVL0807`。
- 同一个 else branch 内对同一 memory 的重复 write 或重复 read 仍报告 `RVL0807`。
- 同一个 `when else` 的 true branch 和 else branch 互斥执行，因此允许两个 branch
  各自包含一次同一 memory 的 write，也允许各自包含一次同一 memory 的 read。
- top-level memory operation 与任一 branch 对同一 memory 的同类 operation 仍报告
  `RVL0807`。
- sibling control blocks 对同一 memory 的同类 operation 仍报告 `RVL0807`。
- address/data/enable/read-target 类型检查继续复用 `RVL0802`-`RVL0806`。

## Lowering Policy

SystemVerilog lowering 目标：

```systemverilog
always_ff @(posedge clk) begin
  if (rst) begin
    state <= RESET_VALUE;
  end else begin
    if (cond) begin
      state <= next_when_true;
    end else begin
      state <= next_when_false;
    end
  end
end
```

约束：

- reset branch 始终优先，`when else` 只出现在 reset 的 `else` branch 内。
- formatter 使用 canonical block form，不引入 `else if`。
- emitter 只 lower 当前已支持的 expression 和 memory operation surface。
- 不把 `when else` lowering 扩展为 FSM、pipeline stage 或 ready/valid scheduling。

## Nested `when` Policy

当前 compiler 支持一层 nested `when`，并用
`examples/nested_seq_when.rvl` 作为最小 pass gate。parser 继续用 `RVL0005`
锁定超过当前深度限制的 `examples/invalid/unsupported_nested_seq_when.rvl`。
当前支持面冻结为：

```ravel
seq on rising(clk) reset rst {
  when outer {
    when inner {
      state := next;
    }
  }
}
```

语义边界：

- nested `when` 仍只允许出现在 `seq` reset-else 分支内。
- condition 检查逐层复用当前 `when` 规则：每层 condition 必须是 `bool` 或 one-bit
  signal，否则报告 `RVL0310`。
- nested branch 的 current gate 只覆盖 ordinary seq assignment；sync memory
  operation 继续保持 one-level `when` / `when else` 能力，直到补齐 nested memory
  ownership tests。
- nested `when` 不引入 `else if`、`match`、FSM dispatch、enum exhaustiveness 或
  full control-flow dataflow analysis。
- formatter 必须输出显式 block nesting；不把 nested `when` 重写为 `&&` condition。

assignment ownership 规则冻结为路径内严格、路径间保守：

- 同一条 nested branch path 内重复赋值同一 register 报告 `RVL0305`。
- outer block 的 assignment 与其 nested child assignment 赋值同一 register 报告
  `RVL0305`，因为二者可能在同一时钟周期同时执行。
- sibling nested control nodes 赋值同一 register 仍按保守 sibling-level conflict
  处理并报告 `RVL0305`，直到未来明确引入互斥分析。
- 只有同一个已支持的 `when else` 节点的 true/else branch 可以共享同一 register
  ownership；nested `when` 本身不新增互斥性。
- 不同 `seq` block 的同一 register owner 继续报告 `RVL0306`。

SystemVerilog lowering 目标是直接嵌套 `if` block：

```systemverilog
always_ff @(posedge clk) begin
  if (rst) begin
    state <= RESET_VALUE;
  end else begin
    if (outer) begin
      if (inner) begin
        state <= next;
      end
    end
  end
end
```

更深 nested `when` graduation 必须同时更新 grammar、AST/parser、checker、
formatter、SystemVerilog emitter、CLI/golden tests、diagnostics matrix 和状态
文档。实现前不得把任意深度 nested `when` 写成 current support。

## Deeper Nested `when` Graduation Criteria

更深 nested `when` 仍是后续目标。后续从当前一层 nested limit 升级时，必须先完成
一个新的 issue-sized 决策切片，而不是直接修改 parser limit。

必须决策：

- depth policy：升级到固定深度 N，还是支持自然递归。
- branch statement policy：是否允许 sync memory read/write 出现在更深 nested branch。
- ownership policy：parent/child、sibling nested blocks、nested `when else` 和
  memory read/write owner 是否继续使用当前保守策略。
- diagnostic policy：`RVL0005` 是否继续用于超过固定深度，或在自然递归后从 parser
  taxonomy 中退休并替换为 malformed-control diagnostic。
- formatting policy：formatter 是否保持显式 block nesting，以及最大缩进/可读性约束。

毕业验收：

- 至少一个 accepted deeper nested example 进入 `examples/` current gate，并拥有
  `check`、`ast-json`、`format` 和 `emit-sv` goldens。
- 至少一个 invalid fixture 继续覆盖剩余 unsupported/malformed nested control form，
  或明确记录 `RVL0005` 退休并同步 diagnostics matrix、prompt contract 和 tests。
- checker unit tests 覆盖 path-local duplicate、parent/child conflict、sibling conflict、
  nested condition type error，以及如启用 memory 的 memory owner conflict。
- `make validate` 必须包含新 gate；advanced FSM、pipeline、FIFO examples 不得因此毕业。

## `match` / FSM Graduation Criteria

Sequential `match` 和 FSM 专用语义当前只支持 `examples/fsm_minimal.rvl`
这种 minimal enum-state slice。parser/AST/formatter 接受 well-formed skeleton；
checker 用 `RVL0311`-`RVL0314` 覆盖 subject 必须是已声明 enum register、case label
必须属于该 enum、case/default 不得重复、无 `default` 时必须覆盖所有 enum variants
等结构性错误，并复用既有 seq assignment / direct enum assignment / sync-memory
diagnostics 检查 branch 内 statements；当前 SystemVerilog emitter 将普通 branch
assignment 和 nested `when` lower 为 `case`。含 branch memory operations 的 parsed
`match` 仍用 `RVL0309` 拒绝，直到有独立 golden tests。
malformed/unsupported match syntax 继续用 `RVL0007` 锁定
`examples/invalid/unsupported_seq_match.rvl`。module-scope enum declaration 目前只是
minimal FSM surface 的一部分；top-level enum declaration 继续用 `RVL0008` 拒绝，
advanced `examples/fsm_arbiter.rvl` 仍不是 pass gate。

### Future Concrete Syntax Sketch

以下 syntax sketch 混合了当前 minimal enum-state `match` gate 和后续更完整 FSM
实现目标。module-scope enum declaration 和 well-formed sequential `match` 已在
`grammar/ravel_core.ebnf` 中进入 parser/AST/formatter；`examples/fsm_minimal.rvl`
已经有 checker/emitter/golden gate。更大的 arbiter FSM、compound enum expression、
match branch memory lowering 和 protocol scheduling 仍不是 current support。

当前 enum declaration skeleton 与 future state declaration 候选：

```ravel
enum State {
  Idle,
  Busy,
  Done,
}

reg state: State reset Idle;
```

最小 sequential `match` 候选：

```ravel
seq on rising(clk) reset rst {
  match state {
    Idle => {
      when start {
        state := Busy;
      }
    }
    Busy => {
      when done {
        state := Done;
      }
    }
    default => {
      state := Idle;
    }
  }
}
```

约束：

- `match` 第一版只允许出现在 `seq` reset-else 分支内。
- `match` subject 第一版只允许 enum/state register，不接受 arbitrary raw expression。
- case label 第一版只允许 enum variant 或 `default`。
- case body 第一版复用当前 supported seq statements：ordinary seq assignment、
  one-level `when` / `when else` 和一层 nested `when`；memory operations 是否允许
  必须由独立 owner tests 决定。
- `else if`、fallthrough、pattern guard、range pattern、tuple pattern 和 implicit
  default 都不是第一版目标。
- formatter 必须输出显式 `match` block，不把 `match` 重写为 nested `when`。
- emitter 第一版可以直接 lower 为 SystemVerilog `case`，也可以先经未来 IR；但
  CIRCT/MLIR 不能是第一版必需依赖。

必须决策：

- dispatch model：`match` 是否只允许匹配 enum/state register，还是允许任意
  one-bit / integer-like expression。
- state model：是否需要显式 `enum` declaration，还是用 `reg state: State reset ...`
  加 custom type 先行。
- transition model：transition 是否只允许在 `seq` 内更新 state register，是否允许
  同 branch 更新输出/ready-valid fields。
- exhaustiveness：是否要求所有 enum cases 覆盖，是否允许 `default` branch，以及
  missing/duplicate case diagnostics 的 code range。
- lowering：SystemVerilog emitter 是直接 lower 为 `case`，还是先经过未来 IR；不得把
  CIRCT/MLIR 作为第一版实现依赖。

毕业验收：

- 至少一个 small FSM example 进入 current gate，并拥有 `check`、`ast-json`、
  `format` 和 `emit-sv` goldens。
- 至少一个 invalid fixture 覆盖 missing/default/exhaustiveness 或 malformed `match`
  diagnostic。
- checker tests 覆盖 state type、duplicate transition owner、missing default 或
  exhaustiveness、bad case label 和 output drive completeness。
- `examples/fsm_arbiter.rvl` 只有在上述小 slice 稳定后才能考虑毕业；不能用它作为
  第一个 `match` 实现 gate。

## Diagnostic Policy

`RVL0005` 当前保留给超过一层 nested `when` limit 的 sequential `when` nesting。

实现 one-level `when else` 后，`RVL0006` 不再表示普通 else branch unsupported。
该 code 应保留给仍 unsupported 或 malformed 的 sequential else forms，例如：

- `else if`；
- dangling `else`；
- `else` 不紧跟一个刚闭合的 supported sequential `when`。

`RVL0007` 当前保留给 malformed/unsupported sequential `match` syntax。
`RVL0311`-`RVL0314` 覆盖 parsed `match` subject、case-label 和 coverage 结构性错误；
branch 内普通赋值复用 `RVL0303`、`RVL0304`、`RVL0105` 等既有 seq/enum assignment
diagnostics；branch-local duplicate assignment 复用 `RVL0305`，不同 match arms
视为互斥 owner；branch 内 sync memory read/write 复用 `RVL0802`-`RVL0807`。
`RVL0309` 当前只保留给 parsed `match` branch memory operations 尚未进入
FSM lowering gate 的情况。

`RVL0008` 当前保留给 unsupported top-level enum declaration；module-scope enum
declaration skeleton 已进入 parser/AST/formatter；checker 只覆盖 enum declaration、
reset variant 和 direct enum register assignment 的小切片，以及 `fsm_minimal`
所需的 minimal enum-state lowering；不包含完整 enum/state semantics。

`RVL0009` 当前保留给 unterminated enum declaration block。

当前 `examples/invalid/unsupported_seq_when_else.rvl` 已改写为 `else if` fixture，
用于继续覆盖 `RVL0006`。

## Non-Goals

当前 one-level `when else` slice 不实现：

- 更深 nested `when`；
- `match`；
- enum/state-machine exhaustiveness；
- complete expression language；
- ready/valid scheduling、FIFO 或 registered backpressure；
- memory method-call surface 或 memory accumulator；
- CIRCT/MLIR backend lowering。

## Graduation Checklist

one-level `when else` 已因以下内容全部完成而写入 current support：

- grammar 更新；
- `SeqWhen` AST branch 表示更新；
- parser tests 覆盖 accepted and rejected forms；
- checker tests 覆盖 assignment/memory ownership 和 bad condition；
- formatter golden；
- SystemVerilog golden；
- CLI `check`、`ast-json`、`format`、`emit-sv` tests；
- diagnostics coverage 和 LLM generation contract 同步；
- `docs/project_status_zh.md`、`PROJECT_MANIFEST.json` 和 benchmark graduation matrix 同步。

一层 nested `when` 已因以下内容全部完成而写入 current support：

- grammar 更新，明确只支持一个 nested level；
- `SeqWhen` AST 增加 nested branch 表示；
- parser tests 覆盖 accepted one-level nested form 和 rejected deeper form；
- checker tests 覆盖 nested assignment owner、parent/child conflict 和 nested bad condition；
- formatter golden；
- SystemVerilog golden；
- CLI `check`、`ast-json`、`format`、`emit-sv` tests；
- diagnostics coverage 和 LLM generation contract 同步；
- `docs/project_status_zh.md`、`PROJECT_MANIFEST.json` 和 benchmark graduation matrix 同步。
