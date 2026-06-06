# RavelHDL SV Trace Sidecar 覆盖矩阵

本文档记录 `ravel sv-trace-json` 输出的 SV line-range trace sidecar 的覆盖率情况。
schema 版本：`ravel.sv_trace.v1`。

## 验证基线

- CLI 测试：`cargo test -p ravel-cli --test cli sv_trace_json`
- 单元测试：`cargo test -p ravel-emit-sv trace_sidecar_records_line_ranges`
- 所有 `examples/status.json` 派生的 current gates 都有 `trace_*.json`、
  `sv_trace_*.json` 和 `typed_ast_*.json` goldens
- Python 一致性测试：`uv run python -m unittest tests.python.test_file_list`

## Intent Kind 覆盖矩阵

| Intent Kind | 入口 | 覆盖状态 | 覆盖 golden 示例 | 备注 |
|---|---|---|---|---|
| Module | `emit_systemverilog` | ✅ mapped | current-gate goldens | 覆盖整个 SV 输出（第 1 行至最后一行为止） |
| Port | `emit_systemverilog` | ✅ mapped | counter, ready_valid_register_slice, fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2, single_port_read | 匹配 `input/output logic <name>` 行 |
| Stream | `ravel-ir` canonicalize | ⚠️ unmapped | — | Stream 端口在 IR canonicalization 中被 expand 为单独信号，emitted SV 不会保留 stream 作为一条语句；不注入低质量的虚假 line range |
| Reg | `emit_systemverilog` | ✅ mapped | current-gate goldens | 匹配 `logic <name>;` 声明行 |
| Wire | `emit_systemverilog` | ✅ mapped | ready_valid_register_slice | 与 reg 相同的声明匹配 |
| Memory | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, single_port_read | 匹配 `logic ... <name> [` 声明行 |
| Enum | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2 | 匹配 `localparam logic <EnumName>_` 行范围 |
| Param | `emit_systemverilog` | ✅ mapped | sync_fifo, param_fifo_depth, fifo_wrapper, param_instance_override | 匹配 module-local `localparam logic ... <name> =` 或 overridden child `parameter logic ... <name> =` 行 |
| Drive | `emit_systemverilog` | ✅ mapped | counter, fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2, single_port_read | 匹配 `assign <target> =` 行；当 drive target 名称含重命名（例如 stream flattening）时可能未能映射 |
| CombBlock | `emit_systemverilog` | ✅ mapped | ready_valid_register_slice | 匹配 `always_comb begin` 至 `end` 的完整块 |
| CombAssign | `emit_systemverilog` | ✅ mapped | ready_valid_register_slice | 匹配 `comb_assign_<wire>` → `<wire> =` 行 |
| SeqBlock | `emit_systemverilog` | ✅ mapped | current-gate goldens | 匹配 `always_ff @(...)` 至对应的 `end` |
| SeqAssign | `emit_systemverilog` | ✅ mapped | counter, fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2, ready_valid_register_slice | 在 else 块中匹配 `<reg> <=` 行；同一寄存器多次赋值时仅匹配首次出现 |
| SeqWhen | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, fsm_priority_arbiter_2 | 匹配条件标签 `if (...) begin` 至对应 `end` 的块；简单条件/非嵌套 when 存在匹配失败边界情况 |
| SeqMatch | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2 | 匹配 `case (` 至 `endcase` 的块 |
| MatchArm | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, fsm_priority_arbiter_2, fsm_round_robin_arbiter_2 | 匹配 `State_<name>:` 或 `<name>:` 至分支末尾 |
| MemoryWrite | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded | 匹配 `<mem>[<addr>] <=` 行 |
| MemoryRead | `emit_systemverilog` | ✅ mapped | fsm_memory_guarded, single_port_read | 匹配 `<reg> <= <mem>[` 行 |
| Assertion | `emit_systemverilog` | ✅ mapped | ready_valid_register_slice, fsm_round_robin_arbiter_2 | 匹配 `assert` 行 |

## 已知限制

1. **Stream ports (unmapped by design)**：stream 端口在 IR canonicalization 时被 expand/de-layered 为多个单独信号；emitted SV 不含与之对应的单行声明。不生成虚假 line range。

2. **同一寄存器多次 SeqAssign**：当同一个寄存器在一个 seq 块内被多次赋值（例如匹配不同 match arm）时，只有首次匹配会被记录。后续赋值共享同一个寄存器名称，当前纯文本匹配无法区分。

3. **简单条件 SeqWhen**：当 `when` 条件只包含简单的 register 引用（例如 `last == 0`），没有 condition label，匹配可能失败。匹配逻辑依赖条件标签嵌入到 SV 的 `if (...)` 行中。

4. **Stream-flattened Drive**：当 drive target 名称因 stream expansion 而被重命名（例如 `data` → `in_data`），drive intent 名称不再与 emitted SV 匹配。

## 稳定性保证

- `sv_text_hash` 对相同 SV 输出具有确定性。
- `sv_line_start <= sv_line_end` 由 CLI 测试强制保证。
- Line range 在 SV 输出范围内由 emit-sv 单元测试保证。
- Golden 文件基于 `compute_sv_line_ranges`；如果输出格式发生变化，golden 测试将会捕获。
