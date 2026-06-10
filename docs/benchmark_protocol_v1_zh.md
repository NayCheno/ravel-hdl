# RavelHDL 基准测试协议 v1

更新时间：2026-06-04。

本文档定义 RavelHDL v0.3 基准测试的三种运行模式、两种目标语言、JSONL schema、确定性保证和 CI 策略。

---

## 1. 三种运行模式

| 模式 | 命令行 | 模型调用 | 确定性 | CI gate | 用途 |
| --- | --- | --- | --- | --- | --- |
| no-model-local | `--mode check` | 无 | 是 | 是 | 验证已检入 .rvl 文件的编译状态 |
| replay-repair | `--replay <fixture>` | 无 | 是 | 否 | 确定性诊断回放，可用于 paper artifact |
| live-small | `--mode live` | 可选 LLM | 否 | 否 | 端到端生成评估，非默认 gate |

### 1.1 no-model-local（`--mode check`）

不对 LLM 发起任何调用。遍历 `seed_tasks.csv`，对每个 `source_path` 不为空的任务执行 `ravel check --json`，记录编译结果。

**关键特性：**
- 零外部依赖（不需要 LLM provider、网络、API key）。
- 结果完全由检入源码和编译器版本决定。
- 适合作为持续集成（CI）gate 和回归测试。
- 产生 paper artifact 级别的可重现数字。

**命令：**
```bash
# 运行全部 seed tasks 的 check 模式
uv run python scripts/run_benchmarks.py --mode check

# 仅 ravel 目标的 seed tasks
uv run python scripts/run_benchmarks.py --mode check --target ravel

# 仅 systemverilog 目标的 seed tasks
uv run python scripts/run_benchmarks.py --mode check --target systemverilog

# 限制前 N 个任务（调试用）
uv run python scripts/run_benchmarks.py --mode check --limit 5

# 写入文件而非 stdout
uv run python scripts/run_benchmarks.py --mode check --output results.jsonl
```

### 1.2 replay-repair / benchmark replay

确定性诊断回放有两层：

- `scripts/llm_repair_loop.py --replay <fixture-or-dir>` 回放修复 fixture；
- `scripts/run_benchmarks.py --mode replay --replay-input <jsonl>` 按 `task_id`
  读取既有 benchmark JSONL，并重新运行其中记录的 `source_path`，用于验证
  `benchmark_v1` 的 no-model replay path。

二者都不调用任何 LLM API。
**关键特性：**
- 修复过程的纯函数回放：输入是 task_id、spec、initial_source、诊断 JSON，输出是修复结果。
- 结果完全由 fixture JSON 决定，零网络依赖。
- 适合 paper artifact：审阅者可重现每个修复案例。
- 不依赖 LLM provider 配置。

**命令：**
```bash
# 回放一个修复 fixture
uv run python scripts/llm_repair_loop.py --replay tests/fixtures/repair_counter.json

# 验证配置（无需 --replay）
uv run python scripts/llm_repair_loop.py --config config/llm_provider.toml --print-config

# benchmark_v1 JSONL replay（不调用模型）
uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode replay \
  --schema v2 --replay-input build/benchmarks/benchmark_v1_check_v2.jsonl
```

Fixture JSON 结构：
```json
{
  "mode": "replay",
  "task_id": "counter_001",
  "spec": "8-bit counter with enable signal and synchronous reset.",
  "initial_source": "module Counter { ... }",
  "diagnostics_json": {
    "ok": false,
    "phase": "check",
    "diagnostics": [
      { "code": "RVLO501", "severity": "Error", "message": "...", "span": null, "hint": null }
    ]
  },
  "expected_result": {
    "ok": true,
    "iterations": 1,
    "diagnostic_codes": ["RVLO501"],
    "source": "..."
  }
}
```

### 1.3 live-small（`--mode live`）

端到端生成评估。调用 LLM（OpenAI 兼容 API）从自然语言描述生成代码，运行编译检查，支持可选的修复循环和 SystemVerilog lint。

**关键特性：**
- 调用 LLM，需要 provider 配置（`--config` 或 `RAVEL_LLM_BASE_URL` / `RAVEL_LLM_MODEL` / `RAVEL_LLM_API_KEY` 环境变量）。
- 结果受模型版本、温度、提示词版本影响，**不可完全确定重现**。
- 支持 `--repair-rounds N` 自动修复循环（仅 `ravel` 目标）。
- 支持 `--lint verilator|iverilog` 对发射的 SystemVerilog 做外部 lint（需要工具在 PATH 上）。
- **不是 CI 默认 gate**。

**命令：**
```bash
# 基本 live 模式（所有目标、无修复）
uv run python scripts/run_benchmarks.py --mode live --config config/llm_provider.toml

# 仅 ravel 目标，最多 3 轮修复
uv run python scripts/run_benchmarks.py --mode live --target ravel --repair-rounds 3 --config config/llm_provider.toml

# 带 Verilator lint
uv run python scripts/run_benchmarks.py --mode live --lint verilator --config config/llm_provider.toml

# 写入文件
uv run python scripts/run_benchmarks.py --mode live --output results.jsonl --config config/llm_provider.toml

# 独立修复循环（针对单个任务）
uv run python scripts/llm_repair_loop.py --repair tasks/counter_fix.json --config config/llm_provider.toml --max-iters 3
```

修复任务 JSON 结构（`--repair` 输入）：
```json
{
  "task_id": "counter_001",
  "spec": "8-bit counter with enable signal and synchronous reset.",
  "initial_source": "module Counter { ... }"
}
```

---

## 2. 两种目标

每个 seed task 的 `target` 字段指定模型应当生成的语言：

| target | 含义 | 检查流程 | 发射流程 |
| --- | --- | --- | --- |
| `ravel` | 生成 RavelHDL 源码 | `ravel check --json` | `ravel emit-sv` → SV 文件 |
| `systemverilog` | 直接生成 SystemVerilog | `sv_lint`（可选，需工具） | 直接使用生成的 .sv 文件 |

两种目标的 JSONL 输出使用相同 schema，但 `systemverilog` 目标跳过 RavelHDL 特有的 `emit_ok` 字段和修复循环。

---

## 3. JSONL Schema 字段（按模式）

### 3.1 公共字段（所有模式）

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `schema` | string | 是 | 固定为 `"ravel.benchmark.result.v1"` |
| `task_id` | string | 是 | 来自 seed_tasks.csv |
| `status` | string | 是 | `todo` / `check_pass` / `check_failed` / `runner_failed` / `unknown` |
| `category` | string | 是 | 来自 seed_tasks.csv |
| `name` | string | 是 | 来自 seed_tasks.csv |
| `target` | string | 是 | `ravel` 或 `systemverilog` |
| `git_commit` | string | 是 | Git HEAD commit hash |
| `compiler_version` | string | 是 | 编译器版本号 |

### 3.2 no-model-local 模式额外字段

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `source_path` | string | 是 | 被检查的 .rvl 文件路径 |
| `ok` | boolean | 是 | `ravel check --json` 的 `ok` 字段 |
| `phase` | string 或 null | 是 | `"parse"` / `"check"` 或 null |
| `diagnostic_codes` | array[string] | 是 | 所有诊断的 code 列表 |
| `diagnostic_count` | integer | 是 | 诊断数量 |
| `error` | string | 失败时 | 运行失败原因 |

### 3.3 live-small 模式额外字段

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `model` | string | 是 | 模型标识符 |
| `temperature` | float | 是 | `--temperature` 请求的采样温度（cold-start 默认 `0.0`） |
| `parse_ok` | boolean | 是 | 生成的源码是否能解析为 AST |
| `check_ok` | boolean | 是 | checker 是否返回 ok |
| `emit_ok` | boolean | ravel 目标 | 发射器是否成功产生 SV（systemverilog 目标为 null） |
| `sv_lint_ok` | boolean 或 null | `--lint` 时 | 外部 SV linter 是否接受输出；`null` 表示请求的 lint 阶段未实际运行 |
| `sv_lint_tool` | string 或 null | `--lint` 时 | `verilator` / `iverilog` |
| `sv_lint_status` | string 或 null | `--lint` 时 | `pass`、`fail`、`tool_missing`、`not_run_emit_failed` 或 null |
| `repair_iterations` | integer | 是 | 实际使用的修复轮数 |
| `diagnostic_codes` | array[string] | 是 | 最终检查的诊断 code 列表 |
| `source_chars` | integer | 是 | 生成源码的字符数 |
| `generated_lines` | integer | 是 | 生成源码的行数 |
| `model_calls` | integer | 是 | 总 LLM API 调用次数（1 + 修复轮数） |
| `elapsed_ms` | integer | 是 | 该任务的墙上时钟时间 |
| `source_path` | string | 是 | 生成源码在 `build/benchmarks/` 下的路径 |
| `error` | string | 失败时 | 运行失败原因 |
| `prompt_hash` | string | live 模式 | 系统提示+用户提示的 SHA-256 哈希（前 16 字符） |
| `git_commit` | string | 是 | Git HEAD commit hash |
| `compiler_version` | string | 是 | 编译器版本号 |

### 3.4 replay-repair 模式输出字段

replay-repair 模式输出单条 JSON 对象（非 JSONL）：

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `schema` | string | 是 | 固定为 `"ravel.repair_replay.v2"` |
| `mode` | string | 是 | 固定为 `"replay"` |
| `task_id` | string | 是 | 来自 fixture |
| `iterations` | integer | 是 | 实际迭代次数 |
| `repair_iters` | integer | 是 | `iterations` 的 paper-facing alias |
| `parse_ok` / `check_ok` | boolean | 是 | 从 fixture diagnostics JSON 推导的 replay stage status |
| `emit_ok` / `lint_ok` / `sim_ok` | null | 是 | replay 不执行这些阶段 |
| `protocol_ok` / `formal_ok` / `synth_ok` | null | 是 | replay 不执行这些阶段 |
| `model` | null | 是 | replay 不调用模型 |
| `token_budget` / `wall_time_ms` / `seed` | number | 是 | deterministic replay metadata |
| `diagnostics_count` | integer | 是 | diagnostics JSON 中的诊断数量 |
| `diagnostic_codes` | array[string] | 是 | 最终诊断 code 列表 |
| `diagnostics_feedback` | object | 是 | 压缩后的 diagnostics feedback，schema 为 `ravel.diagnostics_feedback_compact.v1`，用于 repair prompt |
| `trace_feedback` | object or null | 是 | 可选压缩 trace-localized feedback，schema 为 `ravel.trace_feedback_compact.v1` |
| `verification_feedback` | object or null | 是 | 可选压缩 lint/simulation/protocol/formal feedback，schema 为 `ravel.verification_feedback_compact.v1` |
| `prompt` | string | 是 | 从 spec/source/diagnostics 组装出的 repair prompt |
| `model_response` | string | 是 | fixture 中记录的模拟模型响应；replay 不验证其修复效果 |

### 3.5 live 修复循环输出字段（`llm_repair_loop.py --repair`）

| 字段 | 类型 | 必需 | 说明 |
| --- | --- | --- | --- |
| `schema` | string | 是 | 固定为 `"ravel.repair_result.v2"` |
| `mode` | string | 是 | 固定为 `"repair"` |
| `task_id` | string | 是 | 来自修复任务文件 |
| `ok` | boolean | 是 | 修复后是否通过检查 |
| `phase` | string or null | 是 | 最后一轮 check phase |
| `iterations` | integer | 是 | 实际迭代次数 |
| `repair_iters` | integer | 是 | `iterations` 的 paper-facing alias |
| `parse_ok` / `check_ok` | boolean | 是 | live repair 最后一轮 compiler stage status |
| `emit_ok` / `lint_ok` / `sim_ok` | null | 是 | 当前 repair harness 不执行这些阶段 |
| `protocol_ok` / `formal_ok` / `synth_ok` | null | 是 | 当前 repair harness 不执行这些阶段 |
| `model` | string or null | 是 | 来自 provider config；无 config 时为 null |
| `token_budget` / `wall_time_ms` / `seed` | number or null | 是 | repair metadata；当前 token budget 为 0 |
| `diagnostics_count` | integer | 是 | 最后一轮 diagnostics 数量 |
| `diagnostic_codes` | array[string] | 是 | 最终诊断 code 列表 |
| `source` | string | 是 | 修复后的完整源码 |

---

## 4. 确定性保证

### 4.1 no-model-local

- 输入：`seed_tasks.csv`（已检入 git）+ 对应 `source_path` 的 .rvl 文件（已检入 git）+ `ravel` 编译器的确定版本。
- 编译器在给定相同输入时产生相同的 JSON 诊断输出。
- 跨机器、跨操作系统可重现（编译器行为仅取决于编译器源码和标准输入）。
- 建议固定 `git_commit` 和 `compiler_version` 字段以追踪回归。

**可用于 paper 的断言：**「给定 seed_tasks.csv 的 commit X，check 模式输出唯一确定的 JSONL。」

### 4.2 replay-repair

- 输入：一个 JSON fixture 文件，包含 `task_id`、`spec`、`initial_source`、`diagnostics_json`。
- 修复循环是确定性函数：相同的 fixture 输入 + 相同的编译器版本 → 相同的修复输出。
- `llm_repair_loop.py --replay` 不发起任何网络调用，不需要 API key。
- 可用于 paper 附录：每个修复案例的 fixture JSON 随 repo 发布，审阅者可一步重现。

**可用于 paper 的断言：**「Fixture X 的修复结果是确定性的，不依赖模型 provider。」

### 4.3 live-small

- 输出受 LLM 版本、采样温度、随机种子、网络延迟和 API provider 行为影响。
- 项目不承诺 live 模式的可重现性。
- 记录 `model`、`temperature`、`model_calls`、`elapsed_ms`、`prompt_hash` 以支持近似对比；`temperature` 由 CLI `--temperature` 明确控制。
- 不能作为 CI gate 或 paper 的主要定量主张来源。

---

## 5. Live 模式定位

Live 模式的定位是**可选补充**，不是默认 CI gate。

- 项目 CI（`make validate`、GitHub Actions）不包含 `--mode live`。
- Live 模式用于：
  - 检查 prompt 设计是否合理。
  - 端到端集成测试（编译器 + 模型 + 修复循环）。
  - 支持论文的定性讨论（cold-start 输出模式、常见错误分类）。
- 不在 paper 中将其通过率作为主要定量基准。
- Live 模式失败（模型生成无效代码）不触发 CI 中断，不视为编译器 bug。

CI 中允许的可选 check（当前不 gate）：
```bash
# 验证 live 模式的 --help 能正常输出（不实际调用模型）
uv run python scripts/run_benchmarks.py --help

# 验证 repair loop 的 --help 能正常输出
uv run python scripts/llm_repair_loop.py --help
```

---

## 6. 命令速查

### 6.1 seed-scale compiler validation（CI gate）

```bash
# Rust 层验证
cargo fmt --all --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings

# 基准测试 no-model-local 模式（检入 .rvl 的编译状态）
uv run python scripts/run_benchmarks.py --mode check

# Python 测试
uv run python -m unittest discover -s tests/python

# 分析结果
uv run python scripts/analyze_results.py <results.jsonl>
```

### 6.2 no-model-local

```bash
uv run python scripts/run_benchmarks.py --mode check
uv run python scripts/run_benchmarks.py --mode check --target ravel
uv run python scripts/run_benchmarks.py --mode check --target systemverilog
uv run python scripts/run_benchmarks.py --mode check --limit 5
uv run python scripts/run_benchmarks.py --mode check --output results.jsonl
```

### 6.3 replay-repair

```bash
uv run python scripts/llm_repair_loop.py --replay tests/fixtures/repair_counter.json
uv run python scripts/llm_repair_loop.py --help
```

### 6.4 live-small

```bash
uv run python scripts/run_benchmarks.py --mode live --config config/llm_provider.toml
uv run python scripts/run_benchmarks.py --mode live --target ravel --repair-rounds 3 --config config/llm_provider.toml
uv run python scripts/run_benchmarks.py --mode live --lint verilator --config config/llm_provider.toml
uv run python scripts/llm_repair_loop.py --repair tasks/counter_fix.json --config config/llm_provider.toml --max-iters 3
```

### 6.5 结果分析

```bash
uv run python scripts/analyze_results.py results.jsonl
uv run python scripts/analyze_results.py results.jsonl --verbose
```

---

## 7. Acceptance

本节所有命令应成功退出（exit 0），且 `uv run python scripts/run_benchmarks.py --mode check` 输出格式正确的 JSONL：

```bash
# 验证 check 模式正常运行
uv run python scripts/run_benchmarks.py --mode check --limit 1

# 验证输出格式：每个非空行是有效 JSON
uv run python scripts/run_benchmarks.py --mode check --limit 1 | python -c "
import sys, json
for line in sys.stdin:
    line = line.strip()
    if line:
        obj = json.loads(line)
        print(f'OK: task_id={obj[\"task_id\"]} status={obj[\"status\"]}')
"

# 验证 help 输出
uv run python scripts/run_benchmarks.py --help
```
