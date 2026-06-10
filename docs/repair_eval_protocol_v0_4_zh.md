# RavelHDL v0.4 Protocol/FIFO Repair Eval

更新时间：2026-06-05。

本文冻结 v0.4 的 diagnostics-driven repair replay 评估口径。它不是 live LLM
benchmark；目标是确保 protocol / FIFO 相关 diagnostics 可以稳定进入 repair
prompt，并能被脚本批量统计。

## 输入 Fixtures

当前 protocol/FIFO replay fixtures 位于 `tests/fixtures/repair/`：

| Fixture | Diagnostic | 场景 |
|---|---|---|
| `protocol_fifo_replay.jsonl` line 1 / `pipeline_missing_ready_drive.json` | `RVL0703` | ready/valid pipeline 缺少 module-owned stream field drive |
| `protocol_fifo_replay.jsonl` line 2 / `fifo_read_target_not_reg.json` | `RVL0806` | sync memory read target 不是 register |

每个 fixture 包含：

- `task_id`
- `spec`
- `initial_source`
- `diagnostics_json`
- `model_response`

## Replay 命令

JSONL fixture replay 可在单文件中输出 batch summary：

```bash
uv run python scripts/llm_repair_loop.py --replay tests/fixtures/repair/protocol_fifo_replay.jsonl
```

目录 replay 输出 batch summary：

```bash
uv run python scripts/llm_repair_loop.py --replay tests/fixtures/repair
```

single-fixture replay 使用 schema `ravel.repair_replay.v2`，除旧字段外还记录：

- `parse_ok`
- `check_ok`
- `emit_ok`
- `lint_ok`
- `sim_ok`
- `protocol_ok`
- `formal_ok`
- `synth_ok`
- `repair_iters`
- `token_budget`
- `wall_time_ms`
- `model`
- `seed`
- `trace_available`
- `diagnostics_count`
- `diagnostics_feedback`（schema `ravel.diagnostics_feedback_compact.v1`）
- `trace_feedback`（可选，schema `ravel.trace_feedback_compact.v1`）
- `verification_feedback`（可选，schema `ravel.verification_feedback_compact.v1`）

batch summary 使用 schema `ravel.repair_eval.v2`，包含：

- `total_fixtures`
- `first_pass_success`
- `repaired_success`
- `stage_counts`
- `diagnostic_code_counts`
- `repair_hint_count`
- `repair_hint_coverage`
- `repeated_diagnostics`
- `new_diagnostics_introduced`
- 每个 fixture 的 `task_id`、`iterations`、`repair_iters`、stage fields、
  `diagnostics_count`、`diagnostic_codes` 和 feedback availability 字段

## 当前边界

- replay 不调用模型 API。
- replay prompt 使用压缩后的 diagnostics feedback：保留 code、severity、
  bounded message/hint、span、count 和 code list，不把任意长 diagnostics payload
  原样塞入 prompt。
- replay prompt 可附加压缩后的 trace-localized feedback：保留 case id、stage、
  Ravel source ground truth、generated artifact location、expected signal 和 trace
  artifacts；这只是 repair prompt plumbing，不代表已经完成 G6 localization study。
- replay prompt 可附加压缩后的 verification feedback：保留 lint/simulation/protocol/formal
  stage、tool、status、signals、artifacts 和 bounded diagnostics excerpt；这只是
  simulator/formal feedback plumbing，不代表已经完成完整验证实验。
- replay 的 `model` 固定为 `null`；live repair 在提供 provider config 时记录
  config 中的模型名。
- live repair 可通过 `scripts/live_repair_artifacts.py --config ...` 调用
  OpenAI-compatible endpoint；同一 config 可用 `--base-url`、`--model`、
  `--client {auto,openai,urllib}` 和 `--proxy-url` 覆盖 provider/client/proxy，
  用于做 SDK、urllib、模型或代理条件的受控对照。
- live repair summary 中 `all_ok=true` 只表示没有 runner/provider 级失败，不表示
  所有样本都被修复；真实修复质量必须看 `repair_attempts`、`repair_passes`、
  `repair_failures` 和 `repair_pass_rate`。
- replay 不验证 `model_response` 是否真的修复源码。
- `first_pass_success` 在 replay fixtures 中固定为 0，因为 fixtures 表示
  已失败并需要 repair 的样本。
- `repaired_success` 在 replay mode 中为 `null`；live repair 才能统计真实修复率。
- `emit_ok`、`lint_ok`、`sim_ok`、`protocol_ok`、`formal_ok`、`synth_ok` 在
  replay mode 中为 `null` 或 0-count；这些字段只为与 benchmark v2 / paper
  table schema 对齐，不代表 replay 已执行这些阶段。

## 验证

```bash
uv run python -m unittest tests.python.test_llm_repair_loop
```
