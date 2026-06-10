# Pi LLM 优化接入设计

更新时间：2026-06-11。

本文设计一个可选的 `pi` 接入层，用于提升 RavelHDL live LLM benchmark、
repair、trace localization 和 LLM-as-reviewer pilot 的稳定性、成本可观测性与
工具反馈效率。它不替代 Rust compiler core，也不进入默认 `make validate`。

参考项目：

- `earendil-works/pi` mono repo：包含 coding-agent CLI、agent runtime 和
  `pi-ai` unified multi-provider LLM API。
- `@earendil-works/pi-ai`：统一多 provider API，支持 OpenCode Go、OpenAI、
  Anthropic、Google、OpenRouter、Ollama 等 provider，提供 tool calling、
  streaming、usage/cost tracking、context persistence 和 model handoff。
- Pi 文档明确支持 interactive、print/JSON、RPC 和 SDK 四种模式；这对
  Python harness 通过 sidecar/RPC 调用很合适。

## 1. 目标

当前 RavelHDL 的 LLM 路径已经能通过 OpenAI-compatible endpoint 和可选
OpenAI Python SDK 调用 OpenCode Go。但它仍有几个限制：

- provider 能力发现弱：模型、tool calling、reasoning、context window 和 cost
  元数据需要手写。
- repair loop 主要是 prompt-string 循环，缺少 typed tool-call contract。
- live benchmark 的 token/cost、abort、partial output 和跨模型 handoff 记录不足。
- trace / verification / synthesis feedback 已能压缩进 prompt，但模型不能主动调用
  `ravel check`、`trace-json`、`analyze_results` 等工具。
- 长 live run 被中断时容易丢掉中间状态，难以做 session-level diagnosis。

设计目标：

1. 保留当前 Python/OpenAI SDK 路径作为稳定 fallback。
2. 新增 `client = "pi"` 可选路径，专门用于 live benchmark / repair / review。
3. 将 compiler feedback 暴露为 typed tools，而不是只拼接文本。
4. 所有 pi 运行产出 JSONL/summary artifact，记录 model、provider、token、cost、
   tool-call trace、session id 和 fallback 状态。
5. 不让 Node/npm 依赖进入默认 CI；只进入 `make pi-live-smoke` 或显式实验命令。

## 2. 推荐架构

采用 **Python harness + Node sidecar**，而不是直接把完整 Pi coding-agent CLI
嵌入 benchmark。

```text
scripts/run_benchmarks.py
scripts/llm_repair_loop.py
scripts/llm_review_pilot.py
        |
        | JSONL request/response over stdin/stdout
        v
tools/pi_bridge/src/provider_bridge.ts
        |
        | @earendil-works/pi-ai / pi-agent-core
        v
OpenCode Go / OpenAI / Anthropic / local OpenAI-compatible providers
```

原因：

- RavelHDL 现有实验脚本是 Python；sidecar 可以最小化重写面。
- Pi 是 TypeScript/Node 生态；sidecar 隔离 npm lockfile、package policy 和
  runtime failure。
- JSONL RPC 比直接 shell 调 `pi` CLI 更容易做 deterministic tests、timeout、
  incremental artifact flush 和 schema validation。
- 不使用完整 coding-agent 自动改仓库，避免 benchmark 中出现不可控文件编辑。

### 2.1 客户端边界：OpenAI SDK、OpenAI-compatible、AI SDK 与 Pi

结论：**可以继续通过 OpenAI-compatible endpoint / OpenAI Python SDK 调用当前
OpenCode Go provider；Pi 不应替代这条稳定基线，而应作为显式 opt-in 的工具化
agent sidecar。**

推荐分层：

| 层 | 推荐实现 | 进入默认验证 | 作用 |
| --- | --- | --- | --- |
| Baseline provider | Python `urllib` / OpenAI Python SDK | 是 | 最小依赖、可复现 live baseline |
| Pi provider | Node sidecar + Pi SDK/RPC | 否，显式 opt-in | tool calling、session、events、model routing |
| AI SDK / OpenAI-compatible adapter | 仅限 `tools/pi_bridge` 内部 fallback | 否 | 当 Pi provider registry 缺模型或需要统一 OpenAI-compatible 调用时使用 |

具体约束：

1. `client="auto"` 保持现状：优先 OpenAI Python SDK（安装 live extra 时），否则
   stdlib `urllib`。它继续用于 benchmark control arm。
2. `client="pi"` 才启动 sidecar；sidecar 不可用时，row 写
   `runner_failed_pi_unavailable`，不得自动降级成 baseline 成功。
3. Vercel AI SDK / `@ai-sdk/openai-compatible` 不放进 Python 主路径；如果使用，只能
   放在 `tools/pi_bridge` 内，作为 TypeScript sidecar 的 provider adapter。这样不会
   让默认 Rust/Python validation 依赖 npm。
4. OpenAI Python SDK 已足够覆盖当前 OpenCode Go 的 OpenAI-compatible
   `/chat/completions` 路径；它解决的是“稳定调用 provider”，不是“让模型主动用
   compiler tools”。Pi 的价值主要来自 session、tool events、custom tools、model
   metadata 和 handoff。
5. 代理问题必须显式传递：Python 端的 `proxy_url` 解析后，要注入 sidecar 的
   `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`，并把 `proxy_mode` 写入 JSONL row，避免
   live run 因未继承本机代理而出现 403。

## 3. 新增组件

建议新增：

```text
tools/pi_bridge/package.json
tools/pi_bridge/package-lock.json
tools/pi_bridge/src/provider_bridge.ts
tools/pi_bridge/src/ravel_tools.ts
tools/pi_bridge/src/schemas.ts
scripts/pi_provider_client.py
tests/python/test_pi_provider_client.py
docs/pi_llm_optimization_design_zh.md
```

### 3.1 `provider_bridge.ts`

输入 JSONL request：

```json
{
  "schema": "ravel.pi.request.v1",
  "session_id": "bench:benchmark_v1:task_001",
  "provider": "opencode-go",
  "model": "deepseek-v4-flash",
  "messages": [
    {"role": "system", "content": "..."},
    {"role": "user", "content": "..."}
  ],
  "tools": ["ravel_check", "emit_sv", "trace_json"],
  "temperature": 0.0,
  "max_tool_rounds": 3,
  "timeout_seconds": 180
}
```

输出 JSONL response：

```json
{
  "schema": "ravel.pi.response.v1",
  "session_id": "bench:benchmark_v1:task_001",
  "status": "ok",
  "provider": "opencode-go",
  "model": "deepseek-v4-flash",
  "stop_reason": "stop",
  "content": "...",
  "tool_calls": [
    {"name": "ravel_check", "ok": false, "diagnostic_codes": ["RVL0201"]}
  ],
  "usage": {
    "input_tokens": 1234,
    "output_tokens": 456,
    "cost_total_usd": 0.0012
  },
  "latency_ms": 12000
}
```

失败也必须结构化：

```json
{
  "schema": "ravel.pi.response.v1",
  "status": "provider_failed",
  "error": "timeout",
  "partial_content": "...",
  "usage": {"input_tokens": 1234, "output_tokens": 0}
}
```

### 3.2 Ravel tools

只暴露只读或 build-dir 写入工具，避免 sidecar 修改源码：

| Tool | 输入 | 输出 | 用途 |
| --- | --- | --- | --- |
| `ravel_check` | source text/path | diagnostics JSON | repair 主反馈 |
| `emit_sv` | checked `.rvl` | SV path + status | 约束生成必须可发射 |
| `trace_json` | checked `.rvl` | trace summary | source localization |
| `analyze_results` | JSONL path | compact summary | benchmark feedback |
| `synthesis_qor_smoke` | source/path | QoR smoke JSON | QoR feedback，仅 optional |
| `schema_validate` | response object | validation errors | 强制模型输出 JSON |

工具调用规则：

- 所有工具参数用 TypeBox schema 定义。
- 所有工具输出限制在 compact JSON，避免把完整源码/完整日志反复塞进 context。
- 工具只能读 repo 或写 `build/pi_sessions/**`、`build/benchmarks/**`、
  `build/evidence/**`。
- live benchmark 默认 `max_tool_rounds=2`；repair fixture 默认 `max_tool_rounds=3`。

## 4. LLM 效率优化策略

### 4.1 Prompt 变短

当前 repair prompt 可进一步拆成：

- stable system prompt：语言规则、输出格式、禁止 markdown fence；
- task prompt：自然语言 spec；
- compact evidence：diagnostic codes、stage、trace locations、QoR summary；
- tool budget：允许调用哪些工具、最多几轮。

Pi 的 context/session 能记录稳定前缀和历史，Python row 只记录 hash 与 session id。

### 4.2 工具优先 repair

推荐 repair loop：

1. LLM 生成 `.rvl`。
2. 调 `ravel_check`。
3. 若失败，只回传 compact diagnostics。
4. 若 check pass，调 `emit_sv` 和可选 `trace_json`。
5. 若 protocol / simulation / QoR 失败，只回传对应 compact feedback。
6. 超过 tool budget 后停止，记录 `repair_failed_budget_exhausted`。

这比纯文本 repair 更有效，因为模型看到的是机器校验过的状态，而不是冗长日志。

### 4.3 Model routing / handoff

用 Pi 的 provider/model metadata 做分层：

| 阶段 | 默认模型 | 升级条件 |
| --- | --- | --- |
| initial generation | cheap/fast OpenCode Go model，如 `deepseek-v4-flash` | parse fail 或 repeated RVL diagnostic |
| diagnostics repair | same model + tools | 同一 diagnostic code 连续两轮失败 |
| trace localization | reasoning-capable model | simulation/protocol/QoR feedback present |
| final judge/review | independent judge model | benchmark row 进入 paper artifact |

artifact 中记录：

- `initial_model`
- `final_model`
- `handoff_reason`
- `model_calls_by_model`
- `total_tokens`
- `cost_total_usd`

### 4.4 Abort 与增量产物

所有 live runner 必须逐行 flush JSONL。Pi 的 streaming/abort 能用来保留 partial
content；Python wrapper 应把 partial content 写入 row：

```json
{
  "status": "aborted",
  "partial_content_available": true,
  "stop_reason": "aborted"
}
```

这样长 benchmark 被中断时不会丢失已完成样本。

## 5. 配置设计

扩展 `config/llm_provider.example.toml`，但保持兼容：

```toml
[provider]
base_url = "https://opencode.ai/zen/go/v1/chat/completions"
model = "deepseek-v4-flash"
api_key = ""
client = "pi"          # auto | openai | urllib | pi
proxy_url = "system"

[pi]
provider = "opencode-go"
model = "deepseek-v4-flash"
bridge = "tools/pi_bridge/dist/provider_bridge.js"
session_dir = "build/pi_sessions"
max_tool_rounds = 3
record_usage = true
```

Fallback 规则：

1. `client="pi"` 且 sidecar 不可用：row 记 `runner_failed_pi_unavailable`，不自动伪装成功。
2. `client="auto"`：默认仍用 Python OpenAI SDK；只有显式 `--client pi` 或
   config `client="pi"` 才用 Pi。
3. OpenCode Go `/messages` 类模型只有在 Pi provider 支持且 schema 测试通过后才能进入 quantitative benchmark。

## 6. 实验设计

### 6.1 A/B 对照

固定：

- suite：`benchmark_v1`
- model：`deepseek-v4-flash`
- temperature：0.0
- repair rounds/tool rounds：3
- timeout：180s
- prompt version hash

对比：

| Arm | Client | Tools | 目的 |
| --- | --- | --- | --- |
| baseline-openai-sdk | Python OpenAI SDK | none | 当前 live baseline |
| pi-no-tools | Pi bridge | none | 只比较 provider/runtime |
| pi-check-tools | Pi bridge | `ravel_check` | 测 compiler feedback |
| pi-trace-tools | Pi bridge | `ravel_check`, `trace_json` | 测 trace localization |
| pi-full-feedback | Pi bridge | check/emit/trace/QoR smoke | 测完整反馈 |

主要指标：

- pass@1 / pass@5
- repair pass rate
- mean repair iterations
- runner failure rate
- JSON/schema parse failure rate
- token/cost per accepted task
- latency per accepted task
- diagnostic-code resolution rate

### 6.2 验收标准

Phase A：可运行 sidecar

- `npm ci --ignore-scripts` 仅在 `tools/pi_bridge` 内运行。
- `uv run python -m unittest tests.python.test_pi_provider_client -v` 通过。
- faux provider / mock bridge 可以离线测试，不需要真实 API key。

Phase B：live smoke

- `uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode live --client pi --limit 3 ...`
  产出 JSONL/summary。
- 每行包含 `client="pi"`、`usage`、`tool_calls`、`session_id`。
- 中断后已有 rows 不丢失。

Phase C：paper-facing experiment

- 至少 20 个 `benchmark_v1` live rows。
- 至少 2 个 arms：`baseline-openai-sdk` 与 `pi-check-tools`。
- JSONL/summary 均进入 `build/benchmarks/pi_ablation/**`。
- 报告只 claim “Pi-assisted tool feedback improved/failed to improve this
  measured setup”，不 claim 一般性 LLM 优越性。

## 7. 风险与边界

- Pi 是 TypeScript/Node 生态，会增加可选 npm supply-chain 面；必须独立 lockfile，
  不进入默认 Rust/Python validation。
- Pi 自身不是安全沙箱；需要延续 RavelHDL 的 Docker / build-dir 写入边界。
- `pi-ai` 主要面向 tool-calling 模型；不支持 tool calling 的模型必须 fallback 到
  Python OpenAI SDK / urllib。
- 完整 Pi coding-agent CLI 不应在 benchmark 中自动编辑仓库；benchmark 只能调用
  sidecar 和受限 tools。
- 使用 LLM reviewer pilot 不能替代真实 human review；只能作为 automation evidence。

## 8. 推荐下一步实现顺序

1. 新增 `tools/pi_bridge` mock/faux provider sidecar，不接真实 provider。
2. 新增 `scripts/pi_provider_client.py`，实现 JSONL request/response 和 timeout。
3. 接入 `client="pi"` 到 `llm_repair_loop.py`，只跑单 fixture smoke。
4. 暴露 `ravel_check` tool，记录 tool-call trace。
5. 加 `run_benchmarks.py --client pi --pi-tools ravel_check,trace_json`。
6. 跑 3-row live smoke，再跑 20-row A/B ablation。
7. 把结果汇总到 `benchmark_experiment_summary.json`，保持 claim boundary。
