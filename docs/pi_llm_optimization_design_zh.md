# Pi LLM 优化接入设计

更新时间：2026-06-12。

本文设计一个可选的 `pi` 接入层，用于提升 RavelHDL live LLM benchmark、
repair、trace localization 和 LLM-as-reviewer pilot 的稳定性、成本可观测性与
工具反馈效率。它不替代 Rust compiler core，也不进入默认 `make validate`。

本轮决策摘要：

- 可以使用 `earendil-works/pi`，但只作为 **显式 opt-in 的 LLM efficiency
  sidecar**。它的价值在 provider/model registry、streaming event、session state、
  tool calling、usage/cost accounting 和可定制 context/compaction；不能把 Pi
  本身写成“RavelHDL 语言优势”证据。
- Phase B 的最小可行接入优先用 `@earendil-works/pi-ai`，而不是完整
  `@earendil-works/pi-coding-agent`。`pi-ai` 已覆盖 OpenCode Go、Kimi、MiMo
  和 any OpenAI-compatible API，且暴露 unified completion/stream、tool-call
  event 与 usage/cost accounting；这足够验证 provider/runtime 与 token/cost
  可观测性。只有 Phase C 需要 agent session、custom tools 或 compaction 时，才
  引入 `pi-coding-agent` SDK，并且必须禁用内置文件/命令工具。
- 当前 OpenCode Go / OpenAI-compatible provider 仍由 Python `urllib` 或 OpenAI
  Python SDK 作为默认稳定基线。`client="auto"`、`client="openai"` 和
  `client="urllib"` 的行为不改；只有显式 `client="pi"` 才进入 sidecar。
- 2026-06-12 已先完成 baseline provider timeout/retry controls：
  Python OpenAI SDK / `urllib` 路径都可配置 `timeout_seconds`、`max_retries`，
  live JSONL row 会记录 `provider_request_attempts` 和 `provider_retry_count`。
  Pi 方案必须复用同一控制面，不能另设不可比较的 retry policy。
- `@ai-sdk/openai-compatible` 可以用于 Node sidecar 的内部 fallback 或 provider
  adapter，但不进入 Python 主路径，也不进入默认 validation。当前 OpenCode Go
  `/chat/completions` 已可由 OpenAI Python SDK 覆盖，AI SDK 的主要价值是与
  Pi/Node 生态内的 model registry 和工具循环集成。
- Phase A 只证明 JSONL contract、proxy metadata、usage 字段和结构化失败处理；
  Phase B 才允许 live completion smoke；Phase C 才允许 typed tool loop benchmark。
- 所有 Pi 结果必须与 `baseline-openai-sdk` 和 `pi-no-tools` 成对报告。只有
  `pi-check-tools` / `pi-trace-tools` 相对 `pi-no-tools` 的提升，才能归因于
  RavelHDL compiler/trace tool feedback。

参考项目与已核对事实：

- `earendil-works/pi` mono repo：包含 coding-agent CLI、agent runtime 和
  `@earendil-works/pi-ai` unified multi-provider LLM API。核对来源：
  <https://github.com/earendil-works/pi>。
- Pi 官方文档把 SDK、RPC mode、JSON event stream mode 列为 programmatic
  integration 入口；主页还明确列出 interactive、print/JSON、RPC 和 SDK
  四种模式。核对来源：<https://pi.dev/docs/latest>、
  <https://pi.dev/docs/latest/sdk>、<https://pi.dev/docs/latest/rpc>、
  <https://pi.dev/docs/latest/json>。
- Pi provider 文档列出 subscription providers 与 API-key providers；其中
  OpenCode Zen / OpenCode Go 使用 `OPENCODE_API_KEY`，并有 provider key
  resolution order。核对来源：<https://pi.dev/docs/latest/providers>。
- Custom provider extension 可通过 `pi.registerProvider()` 覆盖现有 provider、
  注册新 provider、自定义 endpoint、OAuth/SSO 或非标准 streaming API；示例
  provider 支持 `api: "openai-completions"`，且 model metadata 包含
  `contextWindow`、`maxTokens` 和 cost 字段。核对来源：
  <https://pi.dev/docs/latest/custom-provider>。
- Pi JSON event stream/RPC 会暴露 message/tool/compaction/auto-retry events；
  RPC 还提供 `set_auto_retry` 和 `get_session_stats`，可读取 session tokens、
  cost 和 context-window usage。核对来源：<https://pi.dev/docs/latest/rpc>、
  <https://pi.dev/docs/latest/json>。
- Pi SDK 可用 `createAgentSession()`、`AuthStorage`、`ModelRegistry`、
  `SessionManager.inMemory()`、`defineTool()` 和 runtime API key override，
  因此适合做不持久化凭据的 Node sidecar。核对来源：
  <https://pi.dev/docs/latest/sdk>。
- Pi 文档明确说明它不是 sandbox：project trust 只控制是否加载 project-local
  settings/resources/extensions，不能限制后续工具读写文件或运行命令。因此
  RavelHDL 只能把 Pi 放进受限 sidecar，而不能把完整 coding-agent CLI 当作
  benchmark runner。核对来源：<https://pi.dev/docs/latest/security>。

当前 RavelHDL 事实边界：

- `scripts/llm_repair_loop.py` 的 `ProviderConfig.client_mode` 目前只接受
  `auto`、`openai`、`urllib`。
- `ProviderConfig` 已支持 `timeout_seconds` 和 `max_retries`；`run_benchmarks.py`
  live row 已记录 `provider_timeout_seconds`、`provider_max_retries`、
  `provider_request_attempts`、`provider_retry_count`，runner-failed row 还记录
  `provider_last_error`。
- `scripts/run_benchmarks.py`、`scripts/llm_review_pilot.py` 和
  `scripts/llm_trace_localization_pilot.py` 复用这条 OpenAI-compatible 路径。
- 因此 `client = "pi"` 只能作为下一步实现目标，不能写进当前可运行示例配置；
  当前 live baseline 仍应通过 Python OpenAI SDK / urllib 产生。
- `tools/pi_bridge` 已有零依赖 Node mock bridge；`scripts/pi_provider_client.py`
  可写 `build/evidence/pi_provider_client_smoke.jsonl` 与 summary。它只证明
  Phase A JSONL contract、proxy metadata、usage 字段和结构化失败处理。
- 2026-06-11 的 paired trace/no-trace repair pilot 暴露了一个直接优化点：
  `token_budget=1024` 时部分 OpenCode Go response 以 `finish_reason=length` 和空
  content 失败；同一 runner 在 3-case、`token_budget=2048` 下两个 arm 均 3/3
  repair pass。Pi 设计应优先解决 provider capability、max-token、usage/cost、
  partial-output 和 retry policy 的可观测性，而不是把 Pi 写成生成质量提升来源。
- 2026-06-12 的 1-task DeepSeek provider-control smoke 证明 Python OpenAI SDK
  baseline 能继承本机代理并记录 timeout/retry controls；该 smoke 没有触发 retry，
  不能证明 timeout 风险已经消失。

本轮设计结论：

- 可以使用 Pi，但定位是 **LLM efficiency sidecar**，不是新的 trusted compiler
  component，也不是替代当前 OpenAI-compatible baseline。
- Pi 最值得接入的位置是 live repair / benchmark 的 tool-feedback loop：把
  `ravel_check`、`trace_json`、`emit_sv`、optional QoR smoke 暴露为 typed tools，
  让模型在有限轮次内得到短反馈，而不是把长 diagnostics / simulator log 反复塞进
  prompt。
- 当前 provider 403 / proxy 问题仍应先由 Python/OpenAI-compatible baseline 保持可跑；
  Pi sidecar 必须显式继承 `HTTP_PROXY`、`HTTPS_PROXY`、`NO_PROXY`，并把
  `proxy_mode` 写入每个 JSONL row。
- 论文 claim 必须分三类：provider-runtime 稳定性、tool-feedback repair 效率、
  RavelHDL 语言/trace/protocol 带来的质量差异。Pi 只能直接支持前两类，不能单独证明
  RavelHDL 语言优势。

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
5. 不让 Node/npm 依赖进入默认 CI；Phase A 只进入 `make pi-provider-smoke`，
   Phase B 再新增显式 `make pi-live-smoke` 或实验命令。
6. 把 provider failure 作为一等结果写入 artifact，包括 `finish_reason=length`、
   empty content、proxy mode、retry count、partial content 和 request token budget。

### 1.1 “更有效”的可验收定义

Pi 不能被写成“让 LLM 自然更强”的黑箱优化。本文只承认可测的工程效率指标：

| 维度 | 主要指标 | 必须控制的混杂因素 |
| --- | --- | --- |
| 生成质量 | check/sim pass@1、repair pass rate、JSON/schema parse failure rate | 同一 task subset、prompt hash、temperature、token budget |
| 修复效率 | mean repair iterations、diagnostic-code resolution rate | 同一 max repair/tool rounds、同一 compiler diagnostic version |
| 资源效率 | tokens/cost per accepted task、latency per accepted task | 同一 provider/model 或明确 model-routing arm |
| 稳定性 | runner/provider failure rate、partial row recovery rate | 同一 proxy policy、timeout、retry policy |
| 可审查性 | tool-call trace completeness、session id reproducibility | 原始 JSONL、summary、tool versions 必须进入 artifact |

验收口径：

- 如果 `pi-no-tools` 与 `baseline-openai-sdk` 差异很大，只能说明 runtime/provider
  路径不同，不能归因于 RavelHDL tools。
- 只有 `pi-check-tools` / `pi-trace-tools` 在同一 paired tasks 上优于
  `pi-no-tools`，才可以写成 “tool feedback improved this measured setup”。
- 如果 pass rate 没提升但 token/cost、latency 或 failure recovery 更好，也可以作为
  工程优化结果；但不能写成生成质量提升。
- 如果 Pi 只减少 `finish_reason=length`、empty content 或 proxy/auth 失败，它属于
  provider-runtime 稳定性提升；不能归因于 RavelHDL 语言或 trace feedback。
- 所有结果必须有 raw JSONL 和 summary；没有 artifact 的观察只能写进设计风险。

## 2. 推荐架构

采用 **Python harness + Node sidecar**，而不是直接把完整 Pi coding-agent CLI
嵌入 benchmark。sidecar 可以使用 Pi SDK 或 RPC/JSON event stream；RavelHDL
端只依赖一个稳定的 JSONL request/response contract。

```text
scripts/run_benchmarks.py
scripts/llm_repair_loop.py
scripts/llm_review_pilot.py
        |
        | JSONL request/response over stdin/stdout
        v
tools/pi_bridge/src/provider_bridge.js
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
- 不使用完整 coding-agent 自动改仓库，避免 benchmark 中出现不可控文件编辑；
  sidecar 只允许调用 RavelHDL 显式暴露的 tools。

### 2.0 接入模式选择

第一轮不直接依赖完整 `pi` CLI。推荐按以下顺序收敛风险：

| 阶段 | Pi 能力 | RavelHDL 侧实现 | 是否允许 live benchmark |
| --- | --- | --- | --- |
| A | mock/faux provider | 零依赖 Node sidecar，验证 JSONL contract、timeout、usage 字段 | 否 |
| B | `pi-ai` OpenAI-compatible model | `client="pi"` 单次 completion，无 tools | 只允许 smoke |
| C | `pi-agent-core` tool loop | 暴露 `ravel_check` / `emit_sv` compact tools | 允许 3-row pilot |
| D | SDK/RPC session runtime | session、abort、handoff、event stream | 允许 paper-facing paired pilot |

这样做的原因是：RavelHDL 的可信边界在 Rust compiler 和 Python harness，Pi 只作为
可选 provider/tool sidecar。完整 coding-agent CLI 的文件编辑能力、用户态权限和
本地资源加载不进入 benchmark 默认路径。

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
   `runner_failed_pi_unavailable`，不得自动降级成 baseline 成功。否则 A/B
   对照会把 provider/runtime failure 混进 baseline success。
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
6. `@ai-sdk/openai-compatible` 可以作为 TypeScript sidecar 内部 adapter，但不作为
   Python 主路径依赖；当前 OpenCode Go 的 `/chat/completions` 已可由 OpenAI
   Python SDK 调用，AI SDK 的价值主要在 Node/Pi 生态内统一 fallback。

### 2.2 Pi 接入选型：pi-ai、SDK、RPC、JSON event stream、AI SDK

推荐优先级：**`pi-ai` direct sidecar > `pi-coding-agent` SDK with built-ins
disabled > RPC fallback > JSON event stream audit > AI SDK/OpenAI-compatible
fallback**。

| 选型 | 推荐用途 | 优点 | 限制 |
| --- | --- | --- | --- |
| `@earendil-works/pi-ai` inside `tools/pi_bridge` | Phase B 主路径；Phase C 可做手动 tool loop | 依赖面小；直接支持 unified completion/stream、OpenCode Go、Kimi、MiMo、any OpenAI-compatible API、usage/cost；不会默认暴露读写/命令工具 | 不提供完整 coding-agent session UI、project resources 和内置 compaction policy |
| `@earendil-works/pi-coding-agent` SDK | Phase C/D，当需要 agent session、custom tools、compaction 或 handoff | 可用 `createAgentSession()`、in-memory session、runtime API key、`defineTool()` 和自定义 ResourceLoader；能显式 `noTools`/allowlist tools | 依赖面更大；默认内置 `read/bash/edit/write` 等工具必须禁用或严格 allowlist |
| Pi RPC subprocess | Phase D 或 CLI-compatible fallback | JSONL stdin/stdout 协议，能设置 model/retry/compaction，能读 session stats | 完整 `pi` 进程能力更宽；需要严格 `--no-approve` / sandbox / cwd 策略 |
| Pi JSON event stream | 单次输出和事件审计 | 自带 session/event JSONL，能记录 message/tool/auto-retry/compaction events | 不适合作为双向 benchmark control plane |
| `@ai-sdk/openai-compatible` | Node sidecar provider fallback | 适合补齐 OpenAI-compatible endpoint 调用 | 不提供 Pi session/tool policy；不能替代 `baseline-openai-sdk` |

Phase B 的推荐实现是 `pi-ai` direct sidecar：`tools/pi_bridge` 读取
`ravel.pi.request.v1`，把 `config/llm_provider.toml` 的 key 作为进程环境或
runtime option 注入，不写入 `~/.pi/agent/auth.json`；只做 one-shot
completion/stream，不注册工具。response 必须写回 model、finish reason、usage、
cost、latency、provider error、partial content 和 proxy metadata。只有当 Phase C
需要 custom tools、agent session、handoff 或 compaction 时，才切换到
`pi-coding-agent` SDK；此时必须设置 `noTools="all"` 或等效 built-in tool disable，
然后只注册 RavelHDL compact tools。

Pi RPC/JSON 模式如果被用于实验，必须满足：

- `cwd` 固定为 repo root，且 sidecar 只写 `build/pi_sessions/**`、
  `build/benchmarks/**`、`build/evidence/**`。
- 默认禁用完整 built-in write/edit/bash 能力；Phase C 只注册 RavelHDL compact
  tools。
- `set_auto_retry` 与 Python `provider_max_retries` 使用同一 budget，并在 row 中
  同时记录 Pi auto-retry events 和 Python wrapper attempts。
- `get_session_stats` 的 tokens/cost/context usage 只作为 observed metadata；
  缺失时不得用 registry 估算值替代真实 usage。

### 2.3 Phase B/C 具体执行设计

Phase B 只做 live completion bridge，不做 agent tool loop。目标是证明 Pi runtime
不会破坏当前 benchmark 可复现性：

```text
Python harness
  -> ravel.pi.request.v1 JSONL
  -> tools/pi_bridge/src/provider_bridge.js --mode live-completion
  -> Pi provider/model API or OpenAI-compatible adapter
  -> ravel.pi.response.v1 JSONL
```

Phase B request/response 必须保持 Phase A 字段兼容，并新增以下字段：

- request：`prompt_hash`、`token_budget`、`timeout_seconds`、`max_retries`、
  `proxy_mode`、`proxy_url_redacted`、`allowed_tools=[]`、`live_mode=true`。
- response：`selected_client`、`provider_request_id`、`finish_reason`、
  `partial_content_available`、`retry_count`、`auto_retry_events`、
  `usage.accounting`、`session_stats`、`raw_error_class`。
- summary：`runner_failed_count`、`provider_failed_count`、`length_stop_count`、
  `empty_content_count`、`cost_total_usd`、`latency_ms_mean`、
  `context_overflow_recovered_count`。

Phase C 才启用 typed tools。工具 loop 不允许模型改源码或任意运行 shell，只能消费
request row 中的 transient source text，并把输出写到 `build/pi_sessions/**`：

```text
generate candidate
  -> tool:ravel_check
  -> if check failed: compact diagnostic feedback
  -> if check passed: tool:emit_sv
  -> if requested: tool:trace_json / sim_smoke / synthesis_qor_smoke
  -> final answer must be source-only or structured JSON
```

Phase C 的最小 arms：

| Arm | Client | Tools | 解释力 |
| --- | --- | --- | --- |
| baseline-openai-sdk | Python OpenAI SDK | none | 当前稳定 provider control |
| pi-no-tools | Pi bridge | none | Pi runtime / provider routing overhead |
| pi-check-tools | Pi bridge | `ravel_check` | compiler feedback 是否减少 repair 轮数 |
| pi-trace-tools | Pi bridge | `ravel_check`, `trace_json` | trace localization 是否改善定位/修复 |

只有 `pi-check-tools` 或 `pi-trace-tools` 相对 `pi-no-tools` 提升，才能归因到 RavelHDL
tool feedback；相对 `baseline-openai-sdk` 的差异只能说明“Pi runtime + tool policy”的
整体效果。

## 3. 组件边界

当前已有一个独立可选包，Phase B 在此基础上扩展 live-completion mode：

```text
tools/pi_bridge/package.json
tools/pi_bridge/package-lock.json
tools/pi_bridge/src/provider_bridge.js
tools/pi_bridge/src/ravel_tools.js
tools/pi_bridge/src/schemas.js
scripts/pi_provider_client.py
tests/python/test_pi_provider_client.py
docs/pi_llm_optimization_design_zh.md
```

`tools/pi_bridge` 不进入 workspace 默认构建；Phase A 只由
`make pi-provider-smoke` 运行 mock contract，Phase B 再新增 `make pi-live-smoke`
或显式实验命令安装依赖和运行。

### 3.1 `provider_bridge.js`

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

Pi 不能直接让模型“更聪明”。这里的优化目标是减少无效上下文、让模型通过 typed
tool 得到短反馈、记录 provider/model 元数据，并把失败中断变成可分析 artifact。

### 4.1 Prompt 变短

当前 repair prompt 可进一步拆成：

- stable system prompt：语言规则、输出格式、禁止 markdown fence；
- task prompt：自然语言 spec；
- compact evidence：diagnostic codes、stage、trace locations、QoR summary；
- tool budget：允许调用哪些工具、最多几轮。

Pi 的 session 能记录稳定前缀和历史；Python row 只记录 prompt hash、session id
和 compact evidence，避免每个 repair round 重复写入长系统提示和完整日志。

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

用 Pi 的 provider/model metadata 做分层，但必须把 handoff 作为实验 arm 明确记录，
不能在同一 arm 内偷偷切模型：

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

Phase A 已实现 mock/faux sidecar contract：

- `tools/pi_bridge/src/provider_bridge.js` 从 stdin 读取 `ravel.pi.request.v1`
  JSONL，并写出 `ravel.pi.response.v1` JSONL；
- `scripts/pi_provider_client.py` 包装 sidecar 调用，写
  `build/evidence/pi_provider_client_smoke.jsonl` 和
  `build/evidence/pi_provider_client_smoke_summary.json`；
- `make pi-provider-smoke` 运行 mock contract smoke 和 Python unit tests。

但 `llm_repair_loop.py`、`run_benchmarks.py` 和 `config/llm_provider.example.toml`
尚未支持 `client="pi"`。在 Phase B 以前，不要把 `client = "pi"` 写成当前可运行
provider 配置。目标配置形态如下：

```toml
[provider]
base_url = "https://opencode.ai/zen/go/v1/chat/completions"
model = "deepseek-v4-flash"
api_key = ""
client = "pi"          # auto | openai | urllib | pi
proxy_url = "system"
timeout_seconds = 180
max_retries = 1

[pi]
provider = "opencode-go"
model = "deepseek-v4-flash"
bridge = "tools/pi_bridge/src/provider_bridge.js"
session_dir = "build/pi_sessions"
mode = "sdk"           # sdk | rpc | json
max_tool_rounds = 3
auto_retry = true
persist_credentials = false
record_usage = true
```

Fallback 规则：

1. `client="pi"` 且 sidecar 不可用：row 记 `runner_failed_pi_unavailable`，不自动伪装成功。
2. `client="auto"`：默认仍用 Python OpenAI SDK；只有显式 `--client pi` 或
   config `client="pi"` 才用 Pi。
3. OpenCode Go `/messages` 类模型只有在 Pi provider 支持且 schema 测试通过后才能进入 quantitative benchmark。
4. `api_key` 从 `config/llm_provider.toml` 传入 sidecar runtime，不写入
   `~/.pi/agent/auth.json`；如果需要使用 Pi 自身 auth file，必须作为单独实验 arm
   记录。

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

所有 arm 必须使用相同 task subset、temperature、repair/tool budget、timeout、
prompt version hash 和 proxy policy。`pi-no-tools` 是必需 arm：它区分“Pi runtime
本身”与“tool feedback”带来的效果。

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
- `config/llm_provider.example.toml` 仍能被当前 `llm_repair_loop.py --print-config`
  解析；`client="pi"` 尚未加入 allowed clients。
- 产物：`build/evidence/pi_provider_client_smoke.jsonl` 和
  `build/evidence/pi_provider_client_smoke_summary.json`。

当前 Phase A status：已实现 mock sidecar、Python wrapper、Make target、schema
registry 和 release artifact optional glob。它只证明 JSONL contract、usage 字段、
proxy metadata 和 structured runner failure，不证明 live LLM 或 tool-feedback
效果。

Phase B：live smoke

- `uv run python scripts/run_benchmarks.py --suite benchmark_v1 --mode live --client pi --limit 3 ...`
  产出 JSONL/summary。
- 每行包含 `client="pi"`、`usage`、`tool_calls`、`session_id`。
- 中断后已有 rows 不丢失。
- 同一命令用 `--client openai` 跑 paired control；否则不能评价 Pi runtime overhead。

Phase C：paper-facing experiment

- 至少 20 个 `benchmark_v1` live rows。
- 至少 2 个 arms：`baseline-openai-sdk` 与 `pi-check-tools`。
- 推荐 3 个 arms：`baseline-openai-sdk`、`pi-no-tools`、`pi-check-tools`。
- JSONL/summary 均进入 `build/benchmarks/pi_ablation/**`。
- summary 包含 runner failure rate、tool-call count、token/cost、latency、repair
  iterations 和 diagnostic resolution rate。
- 报告只 claim “Pi-assisted tool feedback improved/failed to improve this
  measured setup”，不 claim 一般性 LLM 优越性。

Phase D：主会证据门槛

- 至少覆盖 80-task registry 中可量化任务，且包含 direct-SV 强 baseline。
- 至少 3 个模型或 2 个模型家族；如果预算不足，明确降级为 pilot evidence。
- 所有原始 JSONL、summary、prompt hash、provider config redaction、proxy mode、
  tool versions 和 git commit 写入 release artifact。
- 任何 “Pi 提升了 LLM 效率” 的论文句子必须绑定到 raw artifact 和统计结果；否则
  只能写成设计或 pilot。

## 7. 风险与边界

- Pi 是 TypeScript/Node 生态，会增加可选 npm supply-chain 面；必须独立 lockfile，
  不进入默认 Rust/Python validation。
- Pi 自身不是安全沙箱；需要延续 RavelHDL 的 Docker / build-dir 写入边界。
- `pi-ai` 主要面向 tool-calling 模型；不支持 tool calling 的模型必须 fallback 到
  Python OpenAI SDK / urllib。
- 完整 Pi coding-agent CLI 不应在 benchmark 中自动编辑仓库；benchmark 只能调用
  sidecar 和受限 tools。
- 使用 LLM reviewer pilot 可替代当前 P6 surrogate review gate；它仍不计作真实 human participants，也不能支撑 human-review superiority。
- 如果 Pi provider registry 的模型 metadata 与 OpenCode Go 实际 endpoint 行为不一致，
  以 live JSONL 中的 request/response、usage 和 failure rows 为准，不用 registry
  metadata 填补真实结果。

## 8. 推荐下一步实现顺序

0. 已完成 Phase A：`tools/pi_bridge` mock/faux provider sidecar、
   `scripts/pi_provider_client.py`、`make pi-provider-smoke`、release artifact
   optional glob。
1. 新增 Phase B live-completion bridge：在 `tools/pi_bridge` 内引入 Pi SDK 或
   RPC fallback，仍保持 `allowed_tools=[]`。
2. 接入 `client="pi"` 到 `llm_repair_loop.py` / `run_benchmarks.py`，只允许显式
   CLI/config opt-in；同时更新 `ProviderConfig.client_mode`、schema registry 和
   provider config tests。
3. 跑 3-row paired live smoke：`baseline-openai-sdk` vs `pi-no-tools`，同一
   timeout/retry/proxy/token budget；产物进入 `build/benchmarks/pi_ablation/**`。
4. 暴露 `ravel_check` compact tool，记录 tool-call trace，并加入
   `pi-check-tools` arm。
5. 再暴露 `trace_json`，加入 `pi-trace-tools` arm；只在 `pi-check-tools` 已有
   clean evidence 后推进。
6. 跑 20-row A/B ablation，并把结果汇总到
   `build/benchmarks/pi_ablation/pi_ablation_comparison_*.json`。
7. 只有当 `pi-check-tools` / `pi-trace-tools` 相对 `pi-no-tools` 在 paired tasks
   上改善，才写入 paper-facing claim；否则只写 provider-runtime 或 negative
   evidence。

### 8.1 下一轮 Phase B 实现任务拆分

Phase A 已完成；下一轮只做“Pi live completion bridge，不启用 tools”的小切片：

| 顺序 | 修改文件 | 实现内容 | 验证命令 | 验收 |
| --- | --- | --- | --- | --- |
| 1 | `tools/pi_bridge/package.json` / `package-lock.json` | 在 bridge 包内精确 pin Pi SDK 依赖；默认 repo 不安装 | `npm ci --ignore-scripts`（仅 `tools/pi_bridge`） | npm 依赖不进入根 workspace |
| 2 | `tools/pi_bridge/src/provider_bridge.js` | 增加 `--mode live-completion`，用 Pi SDK 或 RPC fallback 调 OpenCode Go；`allowed_tools=[]` | `node src/provider_bridge.js --mode live-completion < fixture.jsonl`（需要 fake provider test） | live/fake 均结构化输出 |
| 3 | `scripts/pi_provider_client.py` | 增加 live mode 参数、runtime key 注入、timeout/retry/proxy 继承、partial row flush | `uv run python -m unittest tests.python.test_pi_provider_client -v` | mock/fake/live failure 都有 summary |
| 4 | `scripts/run_benchmarks.py` / `scripts/llm_repair_loop.py` | 只在 `--client pi` 显式指定时调用 wrapper；row 写 `client="pi"`、session/usage/tool fields | targeted unittest + 3-row live smoke | `auto/openai/urllib` 行为不变 |
| 5 | `scripts/compare_benchmark_arms.py` 或新 summary | 增加 `baseline-openai-sdk` vs `pi-no-tools` comparison 字段 | `uv run python -m unittest tests.python.test_*pi* -v` | 能区分 runtime overhead 与 tool effect |

这五步应拆成至少 2 个小提交：先 fake/live-completion bridge，再接入 benchmark
client。没有 3-row paired `baseline-openai-sdk` / `pi-no-tools` smoke 前，不允许把
Pi 写成 paper-facing improvement evidence。

实现注记：当前 Phase A 为零依赖 Node mock bridge，因此文件名为
`tools/pi_bridge/src/*.js`，没有引入 TypeBox 或 `@earendil-works/pi-*` 依赖。Phase B
接入真实 Pi SDK 时，可以继续用 JS 以降低构建负担；若引入 TypeScript/TypeBox，必须
先保留现有 JSONL 字段兼容性，再新增 schema validation。

## 9. 最小验收产物路径

Phase A 已产出或应保持以下文件：

```text
tools/pi_bridge/package.json
tools/pi_bridge/package-lock.json
tools/pi_bridge/src/provider_bridge.js
tools/pi_bridge/src/ravel_tools.js
tools/pi_bridge/src/schemas.js
scripts/pi_provider_client.py
tests/python/test_pi_provider_client.py
build/evidence/pi_provider_client_smoke.jsonl
build/evidence/pi_provider_client_smoke_summary.json
```

Phase B/C 进入 benchmark 时，产物路径固定为：

```text
build/benchmarks/pi_ablation/baseline_openai_sdk_*.jsonl
build/benchmarks/pi_ablation/baseline_openai_sdk_*_summary.json
build/benchmarks/pi_ablation/baseline_openai_sdk_*_manifest.json
build/benchmarks/pi_ablation/pi_no_tools_*.jsonl
build/benchmarks/pi_ablation/pi_no_tools_*_summary.json
build/benchmarks/pi_ablation/pi_no_tools_*_manifest.json
build/benchmarks/pi_ablation/pi_check_tools_*.jsonl
build/benchmarks/pi_ablation/pi_check_tools_*_summary.json
build/benchmarks/pi_ablation/pi_check_tools_*_manifest.json
build/benchmarks/pi_ablation/pi_ablation_comparison_*.json
```

这些路径必须被 release artifact manifest 发现；否则不能进入 paper-facing evidence。

## 10. 2026-06-12 增量设计：用 Pi 优化 20+ case repair-scale pilot

本轮重新核对 `earendil-works/pi` GitHub README 后，Pi 最适合承担的是
**provider/runtime + typed tool feedback sidecar**，而不是完整替代现有 Python
LLM runner。关键事实如下：

- `pi` mono repo 明确包含 `@earendil-works/pi-coding-agent`、
  `@earendil-works/pi-agent-core` 和 `@earendil-works/pi-ai`；其中 `pi-ai`
  是 unified multi-provider LLM API。
- `pi-ai` 支持 automatic model discovery、provider configuration、
  token/cost tracking、context persistence 和 cross-provider handoff。
- `pi-ai` 支持 OpenCode Go / OpenCode Zen、MiMo、Kimi 和 any
  OpenAI-compatible API，并且 Node 环境可从 `OPENCODE_API_KEY` 等环境变量读取
  provider key。
- `pi-ai` 的 custom model 机制支持 `api: "openai-completions"`、`baseUrl`、
  `contextWindow`、`maxTokens`、cost metadata 和 OpenAI-compatible `compat`
  flags；这正好覆盖 OpenCode Go、LiteLLM、本地 vLLM/Ollama 以及后续 provider
  扩展。
- `pi-ai` 工具调用使用 TypeBox schema，支持 tool-call argument validation 和
  streaming/partial JSON 事件；这比自由文本 repair prompt 更适合 RavelHDL 的
  compiler-feedback loop。

参考源码页：

- <https://github.com/earendil-works/pi>
- <https://github.com/earendil-works/pi/tree/main/packages/ai>

### 10.1 优化目标从“模型更强”改成“无效调用更少”

Pi 不应被描述为让 LLM 本体能力提升。RavelHDL 可验证的优化目标是减少无效调用、
缩短 repair loop、减少空响应/length stop、提升 token/cost 可观测性。具体机制：

| 机制 | Pi 能提供什么 | RavelHDL 需要如何验证 |
| --- | --- | --- |
| provider normalization | 统一 OpenCode Go、MiMo、Kimi、OpenAI-compatible endpoint | `baseline-openai-sdk` vs `pi-no-tools` paired smoke |
| context/session | 保留稳定 system prompt、prompt hash、session id 和 partial output | JSONL row 记录 `session_id`、`prompt_hash`、`partial_content_available` |
| typed tools | `ravel_check` / `trace_json` / `emit_sv` 作为 schema-bound tools | `pi-check-tools` / `pi-trace-tools` 相对 `pi-no-tools` 的 repair pass/iters/token delta |
| usage/cost | 记录真实 usage/cost，缺失时显式标记 unavailable | summary 不用估算 usage 代替 provider usage |
| handoff/routing | fast model 初稿、reasoning model 处理重复诊断 | handoff 作为独立 arm，记录 `handoff_reason` 和 per-model token/cost |

### 10.2 与 22-case scale registry 的结合

当前已有 `scripts/trace_repair_scale_registry.py`，默认从 22 个 invalid examples
生成：

```text
build/evidence/trace_repair_scale_registry.json
build/evidence/trace_repair_scale_registry.jsonl
build/evidence/trace_repair_scale_registry_summary.json
```

Pi Phase B/C 应直接复用这份 registry，避免临时挑选 easy cases。推荐第一组
paper-facing pilot：

| Arm | Client | Tools | Case set | 目标 |
| --- | --- | --- | --- | --- |
| `baseline-openai-sdk` | Python OpenAI SDK | none | registry 前 20 个 case | 当前 provider baseline |
| `pi-no-tools` | Pi sidecar | none | 同 20 个 case | 测 Pi runtime/provider overhead |
| `pi-check-tools` | Pi sidecar | `ravel_check` | 同 20 个 case | 测 compiler feedback 是否减少 repair 轮数 |
| `pi-trace-tools` | Pi sidecar | `ravel_check`, `trace_json` | 同 20 个 case | 测 trace feedback 是否额外改善定位/修复 |

最低验收：

- 每个 arm 都有 raw JSONL 和 summary，路径在 `build/benchmarks/pi_ablation/**`。
- 每个 case 至少有 paired `pi-no-tools` / `pi-check-tools` rows；否则不能声称 tool
  feedback 提升。
- summary 必须报告 `matched_case_count >= 20`、repair pass rate、mean/median
  repair iters、runner/provider failure rate、length stop、empty content、usage/cost、
  proxy mode 和 prompt hash。
- 如果 `pi-check-tools` 没优于 `pi-no-tools`，结果仍可作为 negative evidence；
  不能把 Pi 写成有效提升。

### 10.3 最小实现切片

下一轮不要直接引入完整 coding-agent CLI。推荐按以下提交边界推进：

1. **live-completion bridge**：
   - 修改 `tools/pi_bridge/package.json` / lockfile，pin
     `@earendil-works/pi-ai`。
   - 扩展 `tools/pi_bridge/src/provider_bridge.js`，新增
     `mode="live-completion"`，只做 one-shot completion，`allowed_tools=[]`。
   - response 增加 `finish_reason`、`usage`、`cost_total_usd`、
     `latency_ms`、`partial_content_available`、`provider_error`。
   - 验证：`npm ci --ignore-scripts`（仅 `tools/pi_bridge`）、
     `node src/provider_bridge.js < test/fixtures/smoke_request.jsonl`、
     `make pi-provider-smoke`。

2. **Python client opt-in**：
   - 修改 `scripts/pi_provider_client.py`，把 `config/llm_provider.toml` 的
     provider 信息 redacted 后传给 sidecar；显式继承 `HTTP_PROXY` /
     `HTTPS_PROXY` / `NO_PROXY`。
   - 修改 `scripts/llm_repair_loop.py` / `scripts/run_benchmarks.py`，只在
     `client="pi"` 或 `--client pi` 时调用 sidecar。
   - `client="auto"` 仍保持 Python OpenAI SDK / `urllib` 路径，作为 baseline。
   - 验证：targeted Python unit tests、3-case
     `baseline-openai-sdk` vs `pi-no-tools` live smoke。

3. **typed tool loop**：
   - 增加 `tools/pi_bridge/src/ravel_tools.js` 的真实 `ravel_check` compact tool；
     工具只能读 request source text 或写 `build/pi_sessions/**`。
   - 再增加 `trace_json`，不要同时打开 shell/edit/write built-ins。
   - 验证：3-case `pi-no-tools` / `pi-check-tools` / `pi-trace-tools` paired smoke。

4. **20-case ablation summary**：
   - 新增或扩展 summary 脚本，读取 20-case paired rows 并输出
     `pi_ablation_comparison_*.json`。
   - release artifact glob 必须包含 `build/benchmarks/pi_ablation/**`。
   - 验证：`make release-check`、`make artifact`。

### 10.4 OpenAI SDK / AI SDK / Pi 的取舍

- OpenAI Python SDK：继续作为当前最稳定 baseline，尤其适合 OpenCode Go
  `/chat/completions` 和代理环境验证。
- `@ai-sdk/openai-compatible`：可以作为 Node sidecar 内部 fallback，但它本身不提供
  Pi 的 session/tool/handoff 价值；除非 `pi-ai` 对某个 provider 不兼容，否则不优先。
- `@earendil-works/pi-ai`：Phase B/C 首选，因为它同时覆盖 provider registry、
  OpenAI-compatible custom model、tool-call event、usage/cost 和 cross-provider
  handoff。
- 完整 `pi-coding-agent` CLI：只适合人工交互或后续 agent session 实验，不进入
  benchmark 默认路径；如果使用，必须禁用内置读写/命令工具，只注册 RavelHDL
  compact tools。

最终 claim 模板只能写成：

> In a controlled paired pilot over N repair-scale diagnostics, Pi-assisted
> typed compiler feedback changed repair pass rate / iterations / token cost by
> X relative to `pi-no-tools`.

不能写成：

> Pi makes LLMs better at RavelHDL.
