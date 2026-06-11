# 形式验证未来集成设计

更新时间：2026-06-04。

本文是 RavelHDL 形式验证集成的长期路线图设计文档，覆盖工具选择、可形式化示例、属性分类、CI 策略和过渡方案。它不承诺具体实现时间线，只约束后续 Waves 4/5 中 formal 相关决策的取舍范围。

## 1. 工具选择：Yosys + SymbiYosys

### 推荐方案

正式形式验证工具链选择 **Yosys + SymbiYosys (sby)** 作为默认后端：

- Yosys 是开源 RTL 综合前端，支持 Verilog/SystemVerilog 解析、逻辑综合、formal check 所需的 netlist 转换；
- SymbiYosys 是形式验证流程管理器，内建对 **BMC (bounded model check)**、**k-induction**、**prove (unbounded)**、**cover** 等引擎的支持；
- 两个工具均采用 BSD 许可，无 vendor lock-in，适合学术项目；
- Yosys 已有成熟的 SVA (SystemVerilog Assertions) 解析通道，能消费 `.sva` 或 `assert`/`assume`/`cover` 内嵌在 RTL 中的 property；
- 社区活跃，SymbiYosys 可直接结合 **smtbmc**（SMT-based BMC）、**SuperProve**、**AIGER 引擎** 使用。

### 不推荐方案及理由

| 候选工具 | 不推荐原因 |
|----------|------------|
| **Verilator** | 仅仿真，不支持 formal proof |
| **Icarus Verilog** | 行为仿真，无 formal 通道 |
| **VCS / NC-Formal / JasperGold** | 商业 EDA 工具，外部贡献者不可访问 |
| **Clash / BlarC** | 基于 Haskell 类型系统；与 RavelHDL 技术栈距离过远 |
| **NuSMV / nuXmv** | 输入语言非 SVA，需要额外转换器；SymbiYosys 已支持 SMV 后端，但 SVA 是更自然的 lowering 目标 |

### 工程约束

Yosys/SymbiYosys 不引入 Phase 0/Phase 1-3 的硬依赖。

- Yosys 当前不在 Docker 镜像中；后续 formal 切片需要在 Dockerfile 中加入 `yosys` 和 `symbiyosys` 包（或从源码编译）。
- SymbiYosys 需要命令 `sby` 可用，且项目根目录下提供 `formal/<example>/config.sby` 作为 formal run 入口。
- Yosys 对 SystemVerilog 2012 的支持不是完整的；大量 SVA 结构（`sequence`、`property`、`expect`、`checker`）解析有限。RavelHDL 的 assertion lowering 需要约束在 Yosys 支持的 SVA 子集内。

## 2. 可形式化示例

以下 examples 是 formal 切片的候选目标。每个示例在具备 formal 工具链后可作为 bounded/unbounded prove 的 gate。

### 2.1 `examples/counter.rvl`

- 属性：计数器在复位后回到初始值；在增量周期后单调递增；上溢时回绕。
- Safety：counter <= MAX（隐式上溢边界）。
- Liveness：counter 最终变化（或在 reset 后稳定在 0）。
- 复杂度：极低；适合初始 formal 通道的端到端验证。

### 2.2 `examples/fsm_minimal.rvl`

- 属性：状态机始终处于有效枚举状态（`invalid_state` 不可达）；状态转换遵守 enum variant 定义。
- Safety：
  - `state != IDLE` 时相应的状态标志（如 `busy`）为有效。
  - 不触发未定义的 match arm。
- 形式化价值：检查 `match` / `when` guard 是否产生组合环或不可达状态。

### 2.3 `examples/fsm_priority_arbiter_2.rvl` & `fsm_round_robin_arbiter_2.rvl`

- 属性：仲裁互斥（`grant[0]` 与 `grant[1]` 不同时有效）；饥饿自由（每个活跃请求最终获得 grant）。
- Safety：`grant0 && grant1` 永不为真（互斥）。
- Liveness：`request0 && !request0_fire -> eventually grant0`（在仿真/ bounding bound 内可证）。
- 形式化价值：验证 arbitration policy 的互斥性；round robin 的轮转公平性。

### 2.4 `examples/sync_fifo.rvl`

- 属性：FIFO 空/满标志一致性；读写指针不冲突；数据不丢失。
- Safety：
  - `empty && valid` 不同时成立。
  - 写入深度不超过 `FIFO_DEPTH`。
  - 已占用的条目不会被第二次写入。
- Liveness：
  - 非空 FIFO 最终输出有效数据。
  - 非满 FIFO 最终接收写入。
- 形式化价值：这是 protocol-level formal 的关键切片；需要参数化 depth。

### 2.5 `examples/ready_valid_two_slot_buffer.rvl`

- 属性：两槽 buffer 的 occupancy 边界；数据保序；`valid`/`ready` handshake 不违例。
- Safety：槽位占用数在 [0, 2] 内；写入同一槽位时旧数据已移出。
- Liveness：非空时最终 `valid`；非满时最终接受输入。

### 2.6 `examples/saturating_add.rvl`

- 属性：加法的 saturating 语义（结果不超过 MAX）。
- Safety：`result <= MAX`（使用 SVA `assert`）。
- 形式化价值：验证组合表达式 lowering 的正确性；可作为 formal 通道中 `smtbmc` 字级求解的早期验证。

## 3. Safety 属性 (invariant / mutual exclusion / bounds)

Safety properties 是形式验证的核心交付物：它们在每个时间步都必须成立（`assert property (@(posedge clk) …)` 或 immediate `assert (expr);`）。

### 3.1 互斥属性

在仲裁器、多路选择器、资源控制器中最为典型。

```ravellog
# 预期 lower 为：
assert property (@(posedge clk) !(grant0 && grant1));
```

RavelHDL 当前 grammar 尚无 `assert never` 或 `assert mutually_exclusive` 的显式语法，但 future grammar 应支持：

```
assert never grant0 && grant1;
```

或通过 property 关键字：

```
property mutual_exclusion = never grant0 && grant1;
assert mutual_exclusion;
```

### 3.2 占用边界

FIFO、buffer、pipeline stage 中的 slot/entry 计数。在 RavelHDL 层级，可以通过计数 variable 或 hardware occupancy 信号表达：

```
property occupancy_bound = fifo.count >= 0 && fifo.count <= DEPTH;
assert occupancy_bound;
```

### 3.3 数据完整性

- Write-after-read hazard 不会破坏数据。
- RAM 读取在对应地址写入后返回预期值（`read_after_write` 一致性）。

```
property ram_write_read_coh = @(posedge clk)
  waddr == raddr && we -> (rdata_next == wdata);
```

### 3.4 隐式 safety 约束

RavelHDL compiler 自身也会生成 safety assumption：

- `assume` 输入接口的 valid 信号不会在同一个周期同时 assert 和 deassert（对有寄存器割的状态机是平凡约束）；
- `assume` 输入 RAM 的地址在 `[0, DEPTH-1]` 范围内。

## 4. Liveness 属性 (request->grant fairness / not empty -> not valid)

Liveness properties 在形式验证中通常用 bounded liveness 或 fairness constraints 描述。SymbiYosys 的 `prove` 模式（k-induction）支持有限假设下的 liveness；完全的 unbounded liveness 需要 `LTL` 通道或 manual induction strengthening。

### 4.1 Request -> Grant

仲裁器中的标准 fairness 属性：

```
property req_grant_fairness = @(posedge clk)
  req0 |-> ##[1:$] grant0;
```

在 bounded BMC 中，可以用固定延迟窗口替代 `##[1:$]`：

```
property req_grant_bounded = @(posedge clk)
  req0 |-> ##[1:GRANT_LATENCY_MAX] grant0;
```

### 4.2 Not Empty -> Valid (eventually valid)

FIFO / buffer 的标准产出保证：

```
property fifo_not_empty_valid = @(posedge clk)
  fifo.empty |-> ##[1:DEPTH*2] out.valid;
```

需要 bounded liveness 或 assume 输入行为（例如：read enable 最终会到来）。

### 4.3 Not Full -> Ready

输入端的接受保证：

```
property fifo_not_full_ready = @(posedge clk)
  !fifo.full && in.valid |-> ##[1:DEPTH*2] in.ready;
```

### 4.4 工程约定

RavelHDL 的 liveness 属性规范约定：

- 语言默认不承诺 unbounded liveness；使用 bounded variant（用户指定窗口长度）；
- 对 fairness 属性，使用 `assert eventually` future 语法：
  ```ravel
  assert eventually in.valid -> in.fire;
  ```
  在 lowering 阶段，此类 `eventually` lower 为 bounded SVA（窗口由选项 `--formal-bounded-liveness=16` 决定）：
  ```systemverilog
  assert property (@(posedge clk)
    valid |-> ##[1:16] valid && ready);
  ```

## 5. Formal 不加入默认 `make validate` 的理由

`make validate` 是 Phase 0 的核心 CI 门禁，用于验证 compiler 变更不破坏已有功能。formal 不进入该目标的原因：

### 5.1 工具链依赖

- Yosys / SymbiYosys 不是 trivial dependency：
  - 需要安装 Python 包 `symbiyosys`；
  - 需要 yosys binary（有编译/版本兼容问题）；
  - Windows 宿主机的 Docker 容器内需要额外一层信赖认证。
- Phase 0 基线明确约定不引入 EDA 工具硬依赖（见 `phase6_entry_criteria_zh.md`）。

### 5.2 运行时开销

- Formal proof 的求解时间不可预测：小变动可能使 SMT solver 从 1 秒变为 10 分钟。
- 在 compiler 开发 cycle 中（每次 `make validate` 在数秒内完成）插入 formal 将使 CI 延迟不可接受。

### 5.3 假阴性管理

- Formal engine 的资源限制（depth bound、timeout）可能导致 `fail` 而非 `pass`，即使属性正确；
- 需要维护 formal pass/fail baseline（`examples/*.sby` 和 `formal/*/expect.txt`），与 compiler golden test 的频率和机制不同。

### 5.4 目标分离

| 验证类型 | 目标 | 频率 | 环境 |
|----------|------|------|------|
| `make validate` | compiler 正确性 | 每次提交 | 无 EDA |
| `make formal` | RTL 正确性 | 重要提交 / 发布 | 需 yosys+sby |
| `make formal-all` | 全部 formal gate | nightly | 高资源 |

`make validate` 保持 lightweight、no-EDA、fast-feedback 特性。Formal 构建为独立目标：`make formal` 或 `make formal-<example>`。

当前 D2 FIFO depth evidence 和 C3 arbiter seeds 另有两个过渡性
formal-smoke 目标：

- `make fifo-formal-smoke` 运行 `scripts/fifo_bounded_formal.py`，对 depth
  2/4/16 FIFO reference transition model 做 bounded state-space 穷举，覆盖
  count bounds、no overflow、no underflow、ordering preserved 和 simultaneous
  push/pop count stability，并输出
  `build/evidence/fifo_bounded_formal.json`。
- `make arbiter-formal-smoke` 运行 `scripts/arbiter_bounded_formal.py`，对
  fixed 2-request priority / round-robin Python transition model 做 bounded
  state-space 穷举，并输出 `build/evidence/arbiter_bounded_formal.json`。

这些目标不依赖 Yosys / SymbiYosys，不改变 `make validate` 的默认工具链，也
不构成 full FIFO proof、generic N-request proof 或 liveness proof。

v0.5 前置切片新增一个外部 formal-readiness 目标：

- `make formal-yosys-smoke` 运行 `scripts/formal_yosys_smoke.py`，对带
  `assert` 的 current gates 生成 SystemVerilog，并写出
  `build/evidence/formal_yosys_summary.json`。该 summary 记录 Yosys /
  SymbiYosys 是否可用、Yosys formal-read 是否执行、是否生成 `.sby` 文件、
  以及 proof 是否因工具缺失或未显式请求而 skipped。
- 对当前支持的 clocked-SVA subset，脚本会额外写出 `.formal.sv`
  formal-read view，把 `assert property (@(posedge clk) disable iff (rst) expr)`
  降低为 clocked immediate `assert`，以便 Yosys 0.33 执行 read/proc/check。
  原始 emitted SV 仍保留；该 view 只服务 readiness/proof backend，不改变
  SystemVerilog golden。
- `make docker-formal-yosys-smoke` 使用 opt-in Yosys Docker image 执行同一
  readiness gate。当前 Dockerfile 只安装 `yosys`，不安装 `sby`，因此默认
  仍应产生 `*_no_formal_claim` 状态。
- `make formal-yosys-sat-smoke` / `make docker-formal-yosys-sat-smoke` 显式
  请求 Yosys 内置 `sat -seq 6 -set-init-zero -prove-asserts -verify`。该入口
  只记录 depth-limited bounded SAT evidence；它不等价于 SymbiYosys flow、
  induction proof、cover proof 或完整 formal verification。

这一步只把外部 formal 工具链边界变成 machine-readable artifact；除非
`formal_yosys_summary.json` 中出现成功的 SBY proof rows，或显式标注为
`bounded_yosys_sat_results_available` 的 bounded SAT rows，否则论文不得把它写成
Yosys/SymbiYosys formal proof。即使 bounded SAT rows 全部通过，也只能写成
“depth-limited bounded assertion evidence”，不能写成 unbounded proof。

## 6. 过渡方案：checker rejection before full property AST

当前 seed compiler 对 `assert` property 的处理方式已为此过渡方案奠基：

### 当前实现

- Parser 对 `assert` 后的 property 尝试 parse 为 `Expr`（如 `assert tmp == 8'hff;`）。
- Parser 支持 `assert never expr;`，并把 `never expr` 规范化为 negated boolean property。
- Checker 对 parsed Expr 做 basic RHS scanning；若 property 不可 parse（如 `assert eventually y == 1;`），则报告 `RVL0632`。
- SystemVerilog emitter：
  - 可 parse 的 property → `assert (expr);` SVA immediate assertion 或 clocked `assert property (...)`。
  - 不可 parse 的 property 不进入 emission。

### 过渡策略

对于未来新增的 formal-specific 语法（`eventually`、`property ... ; assert ...`、`assume`、`cover`），在没有完整 lowering 前：

1. **Parser 层**：
   - 把 formal-specific 关键字（`eventually`、`assume`、`cover`）注册为 token，使 property 主体可 parse 为专用 AST 节点；
   - `AssertStatement` / `AssumeStatement` / `CoverStatement` 等 AST 节点携带 parsed property AST 而非 raw string。

2. **Checker 层**：
   - 对不可 lowering 的 property 文法保持 hard error，直到 checker/emitter/proof flow 同时具备明确语义；
   - 若未来需要 advisory stub，应使用显式 diagnostic 和显式 CLI flag，而不是静默输出。

3. **Emitter 层**：
   - 在所有 property 可 lowering（Expr-only subset）时生成 SVA；
   - 在遇到不支持的结构时依赖 checker 提前拒绝，避免生成不可执行或误导性的 RTL。

4. **JSON diagnostics 层**：
   - 每条 unsupported property 记录一条 checker diagnostic：
     ```json
     {
       "code": "RVL0632",
       "severity": "Error",
       "message": "unsupported raw assertion property expression"
     }
     ```
   - 预留 `RVL1000`-`RVL1099` 段给未来 formal lowering 专用错误或 proof-flow diagnostics。

5. **形式验证测试层**：
   - `tests/golden/*.sv` golden file 锁定当前可 parse property 的 SVA lowering；
   - `tests/golden/check_unsupported_assert_property.json` 锁定 unsupported property 的 checker rejection；
   - 不需要 Yosys 即可验证 emitter 输出；
   - future formal gate 的 `.sby` 文件和 expect 文件不是 golden test 的一部分。

该过渡方案使 RavelHDL 用户和 LLM 在 current gate 内只能提交已具备明确 checker/emitter 语义的 assertion property，不会把 future formal property 误认为已实现。当 SVA lowering 成熟时，golden file 同步扩展。

## 7. 路线图摘要

| 阶段 | 内容 | 工具依赖 |
|------|------|----------|
| **Phase 0-3** | `assert (Expr)` / `assert never Expr` immediate or clocked SVA lowering；unsupported property checker rejection | 无 |
| **Wave 4** | Formal grammar design；AST 节点 `Assert`/`Assume`/`Cover` 含 parsed property；checker 中 property-skeleton 具有明确 diagnostic；emitter 不做隐式 unsupported stub；预留 `RVL1000+` diagnostics | 无 |
| **Wave 5** | Yosys/SymbiYosys 集成；`make formal` 目标；counter、fsm_minimal、fsm_priority_arbiter_2 的 formal gate；safety property subset（mutex、bound）lowering | Yosys ≥ 0.40, SymbiYosys ≥ 1.5 |
| **Wave 5+** | FIFO4 seed formal gate；liveness property bounded lowering；saturating_add 组合验证；formal coverage | 同上 |

`make validate` 始终不依赖 EDA 工具。`make formal` 作为独立 CI job 运行在 nightly 或 release tag 上。
