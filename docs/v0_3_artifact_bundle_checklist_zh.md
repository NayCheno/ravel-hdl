# RavelHDL v0.3 发布构件包核对清单

更新时间：2026-06-04。

## 目标

本文档定义 v0.3 发布构件包（artifact bundle）的目录结构、内容标准和生成方式。发布构件包是一个自包含的快照，用于论文审阅和归档，不依赖于当前工作树中的 `cargo build` 产物或临时构建状态。

## 目录结构

```
build/release_artifacts/
├── evidence/              Icarus/Verilator 逐例 lint 结果（JSONL + summary）
├── sv/                    emitter 为所有 current gate 生成的 SystemVerilog
├── trace/                 sv-trace-json 侧车文件（intent → SV line range 映射）
├── benchmark/             no-model 模式 benchmark JSONL + summary
├── docs_snapshot/         docs/*.md 只读副本
└── MANIFEST.json          文件列表与生成元数据
```

发布构件包根目录为 `build/release_artifacts/`。生成命令参见下文「生成方式」。

## evidence/

Icarus 和 Verilator 对每个 current gate 示例做 SV syntax lint 的结果。

```
evidence/
├── iverilog.jsonl         逐例 Icarus lint 结果（JSONL）
├── verilator.jsonl        逐例 Verilator lint 结果（JSONL）
└── summary.json           汇总计数
```

### 数据格式

每个 JSONL 行包含以下字段：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `example_path` | string | 输入 `.rvl` 文件路径 |
| `status` | string | `"ok"` / `"fail"` |
| `tool` | string | 使用的 lint 工具名称 |
| `ok` | boolean | emit 和 lint 均通过 |
| `sv_path` | string | 生成的 `.sv` 文件路径 |
| `diagnostics` | string[] | 工具输出的诊断信息 |
| `elapsed_ms` | int | 耗时（毫秒） |

### summary.json

```json
{
  "schema": "ravel.evidence.summary.v1",
  "total_gates": <int>,
  "iverilog_ok": <int>,
  "verilator_ok": <int>,
  "all_ok": <bool>
}
```

生成方式：`make evidence`。会依次调用 `sv_lint_current_gates.py --lint iverilog --jsonl build/evidence/iverilog.jsonl` 和 `sv_lint_current_gates.py --lint verilator --jsonl build/evidence/verilator.jsonl`，然后内联 Python 脚本计算 summary。

## sv/

emitter 输出的 SystemVerilog 源文件，以 `examples/status.json` 中 `status` 为 `phase0_mvp_gate` 或 `limited_current_gate` 的全部示例为输入。

```
sv/
├── counter.sv
├── saturating_add.sv
├── ready_valid_pass.sv
├── ready_valid_fire.sv
├── ready_valid_when.sv
├── ready_valid_register_slice.sv
├── ready_valid_two_slot_buffer.sv
├── seq_when_else.sv
├── seq_when_else_memory.sv
├── seq_else_if.sv
├── nested_seq_when.sv
├── deep_nested_seq_when.sv
├── nested_sync_memory.sv
├── fsm_minimal.sv
├── fsm_memory.sv
├── fsm_memory_guarded.sv
├── guarded_sync_memory.sv
├── single_port_mem.sv
├── dual_port_mem.sv
├── read_method_sugar.sv
├── fsm_arbiter_match_seed.sv
├── fsm_priority_arbiter_2.sv
├── fsm_round_robin_arbiter_2.sv
├── edge_detect.sv
├── pulse_stretch.sv
├── simple_adder.sv
├── single_port_read.sv
├── fsm_3state.sv
├── fsm_traffic.sv
├── limited_wire_comb_assert.sv
└── enum_ternary_lowering.sv
```

生成方式：

```bash
cargo build -p ravel-cli
mkdir -p build/release_artifacts/sv
uv run python scripts/sv_lint_current_gates.py  # 生成 build/sv_lint/*.sv
cp build/sv_lint/*.sv build/release_artifacts/sv/
```

或通过 `make validate` 的 emitter 环节按需逐例生成。

## trace/

sv-trace-json 侧车文件。对每个 current gate，`ravel sv-trace-json` 输出的 SV line-range trace 映射，包含每个 intent-bearing AST node 在生成 SV 中的行号范围与 SV 文本 hash。

```
trace/
├── sv_trace_counter.json
├── sv_trace_ready_valid_register_slice.json
├── sv_trace_fsm_memory_guarded.json
├── sv_trace_fsm_priority_arbiter_2.json
├── sv_trace_fsm_round_robin_arbiter_2.json
└── sv_trace_single_port_read.json
```

schema 为 `ravel.sv_trace.v1`，结构：

| 顶层字段 | 类型 | 含义 |
| --- | --- | --- |
| `schema` | string | `"ravel.sv_trace.v1"` |
| `source` | string | 输入 `.rvl` 文件路径 |
| `entries` | array | intent-to-SV-line-range 映射条目 |

每个 entry：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `intent_kind` | string | intent 类型（`module`/`port`/`reg`/`drive`/`seq_assign`/`comb_assign`/`memory_read`/`memory_write`/`match_arm` 等） |
| `intent_location` | object | 源文件 `{file, line, column}` |
| `sv_line_start` | int | 在生成 SV 中的起始行号（1-indexed） |
| `sv_line_end` | int | 在生成 SV 中的结束行号 |
| `sv_text_hash` | string | 对应 SV 行范围的 SHA-256 hex 摘要 |

sv-trace-json 的 current gate 范围在不断扩展；上表列出目前已生成 golden 的示例，并非完整列表。

生成方式：

```bash
cargo build -p ravel-cli
mkdir -p build/release_artifacts/trace
for rvl in examples/counter.rvl examples/ready_valid_register_slice.rvl \
           examples/fsm_memory_guarded.rvl examples/fsm_priority_arbiter_2.rvl \
           examples/fsm_round_robin_arbiter_2.rvl examples/single_port_read.rvl; do
  basename=$(basename "$rvl" .rvl)
  cargo run -p ravel-cli -- sv-trace-json "$rvl" \
    > "build/release_artifacts/trace/sv_trace_${basename}.json"
done
```

## benchmark/

no-model local checks 模式下的 benchmark JSONL 结果。

```
benchmark/
├── check.jsonl            --mode check 输出
└── summary.json           分析汇总
```

### check.jsonl

由 `run_benchmarks.py --mode check` 生成，每行一个 JSON 对象。字段定义见 `docs/benchmark_jsonl_schema.md`。

核心字段：

| 字段 | 类型 | 含义 |
| --- | --- | --- |
| `schema` | string | `"ravel.benchmark.result.v1"` |
| `task_id` | string | 来自 `benchmarks/seed_tasks.csv` |
| `status` | string | `"ok"` / `"check_error"` / `"emit_error"` / `"todo"` |
| `parse_ok` | boolean | parser 是否接受 |
| `check_ok` | boolean | 语义检查是否通过 |
| `emit_ok` | boolean | SystemVerilog 生成是否成功 |
| `sv_path` | string | 生成的 `.sv` 文件路径或空 |
| `elapsed_ms` | int | 耗时（毫秒） |

### summary.json

由 `analyze_results.py` 生成，包含：

```json
{
  "schema": "ravel.benchmark.summary.v1",
  "total_tasks": <int>,
  "ok": <int>,
  "check_error": <int>,
  "emit_error": <int>,
  "elapsed_ms": <int>
}
```

生成方式：

```bash
cargo build -p ravel-cli
mkdir -p build/release_artifacts/benchmark
uv run python scripts/run_benchmarks.py --mode check \
  --output build/release_artifacts/benchmark/check.jsonl
uv run python scripts/analyze_results.py \
  build/release_artifacts/benchmark/check.jsonl \
  > build/release_artifacts/benchmark/summary.json
```

## docs_snapshot/

为方便离线审阅和归档，拍摄当前所有 `docs/*.md` 的只读快照。

```
docs_snapshot/
├── 00_idea_plan_zh.md
├── 01_language_design_zh.md
├── 02_rust_compiler_architecture_zh.md
├── 03_llm_generation_contract_zh.md
├── 04_implementation_plan_rust_zh.md
├── 05_evaluation_plan_zh.md
├── 06_related_work_zh.md
├── 07_risks_and_open_questions_zh.md
├── 08_future_extensions_zh.md
├── 09_migration_from_python_to_rust_zh.md
├── 10_mlir_circt_backend_strategy_zh.md
├── project_status_zh.md
├── phase4_backlog_zh.md
├── phase6_entry_criteria_zh.md
├── phase7_control_flow_backlog_zh.md
├── phase8_protocol_memory_backlog_zh.md
├── formatting_contract_zh.md
├── expression_width_policy_zh.md
├── expression_support_matrix_zh.md
├── ast_json_schema.md
├── ast_json_v2_design_zh.md
├── benchmark_jsonl_schema.md
├── benchmark_protocol_v0_zh.md
├── benchmark_graduation_criteria_zh.md
├── seq_control_flow_semantics_zh.md
├── ready_valid_pipeline_slice_plan_zh.md
├── ready_valid_slice_plan_zh.md
├── ready_valid_fifo_slice_plan_zh.md
├── ready_valid_fifo_graduation_policy_zh.md
├── sync_memory_slice_plan_zh.md
├── memory_method_call_slice_plan_zh.md
├── memory_accumulator_latency_policy_zh.md
├── arbiter_fsm_slice_plan_zh.md
├── arbiter_seed_boundary_zh.md
├── memory_backed_fifo_design_freeze_zh.md
├── formal_future_gate_design_zh.md
├── assertion_support_matrix_zh.md
├── trace_coverage_matrix_zh.md
├── diagnostics_coverage_zh.md
├── diagnostics_json_contract.md  (prompts/ 下，但供审阅复用)
├── issue_backlog_zh.md
├── source_notes.md
├── v0_3_artifact_bundle_checklist_zh.md  (本文档自身)
└── ast-json-v2-golden-counter.json       (非 md，但随 docs 归档)
```

注意：`prompts/diagnostics_json_contract.md` 虽然是 `.md` 且属于 prompts/，但它是 LLM repair 的重要契约文件；建议一并复制到 docs_snapshot 以供审阅，但注明其原始位置。

生成方式：

```bash
mkdir -p build/release_artifacts/docs_snapshot
cp docs/*.md build/release_artifacts/docs_snapshot/
cp docs/*.json build/release_artifacts/docs_snapshot/ 2>/dev/null || true
cp prompts/diagnostics_json_contract.md build/release_artifacts/docs_snapshot/
```

## MANIFEST.json

构件包根目录下的 `MANIFEST.json` 记录所有文件的路径、大小和 SHA-256 摘要，以及生成元数据。

```json
{
  "schema": "ravel.release_artifact_manifest.v1",
  "release": "v0.3",
  "generated_at": "<ISO-8601 时间戳>",
  "git_commit": "<git rev-parse HEAD>",
  "compiler_version": "<Cargo.toml version>",
  "total_files": <int>,
  "total_size_bytes": <int>,
  "files": {
    "<相对路径>": {
      "size": <int>,
      "sha256": "<hex>"
    }
  }
}
```

生成方式：

```bash
cd build/release_artifacts
python -c "
import json, hashlib, os
from pathlib import Path
base = Path('.')
entries = {}
for p in sorted(base.rglob('*')):
    if not p.is_file() or p.name == 'MANIFEST.json':
        continue
    data = p.read_bytes()
    entries[str(p.relative_to(base))] = {
        'size': len(data),
        'sha256': hashlib.sha256(data).hexdigest()
    }
total = sum(e['size'] for e in entries.values())
manifest = {
    'schema': 'ravel.release_artifact_manifest.v1',
    'release': 'v0.3',
    'generated_at': '$(date -Iseconds)',
    'git_commit': '$(git rev-parse HEAD)',
    'compiler_version': '',
    'total_files': len(entries),
    'total_size_bytes': total,
    'files': entries
}
Path('MANIFEST.json').write_text(json.dumps(manifest, indent=2))
"
```

## 排除内容

以下内容 **不得** 进入发布构件包：

- **Provider TOML 配置**：`config/llm_provider.toml`（包含 API endpoint、部署名称等敏感信息）。
- **API 密钥**：任何环境变量、文件或内联字符串中的 API key / token。
- **LLM 聊天历史**：未脱敏的 prompt/response 日志。
- **编译器中间产物**：`target/`、`build/*.jsonl`（除本清单规定纳入的文件）、`Cargo.lock` 临时锁定副本。
- **非发布 CVS 内容**：`benchmarks/seed_tasks.csv` 是原始数据，不直接复制；benchmark 子目录中应只包含处理后的 JSONL 和 summary。

## 生成方式

一键生成完整构件包：

```bash
# 1. 确保 ravel-cli 已构建
cargo build -p ravel-cli

# 2. 创建目录
mkdir -p build/release_artifacts/{evidence,sv,trace,benchmark,docs_snapshot}

# 3. evidence
uv run python scripts/sv_lint_current_gates.py --lint iverilog \
  --jsonl build/release_artifacts/evidence/iverilog.jsonl
uv run python scripts/sv_lint_current_gates.py --lint verilator \
  --jsonl build/release_artifacts/evidence/verilator.jsonl
python -c "
import json; from pathlib import Path
iver = [json.loads(l) for l in Path('build/release_artifacts/evidence/iverilog.jsonl').read_text().splitlines() if l.strip()]
ver = [json.loads(l) for l in Path('build/release_artifacts/evidence/verilator.jsonl').read_text().splitlines() if l.strip()]
s = {'schema': 'ravel.evidence.summary.v1', 'total_gates': len(iver),
     'iverilog_ok': sum(1 for r in iver if r.get('ok')),
     'verilator_ok': sum(1 for r in ver if r.get('ok')),
     'all_ok': all(r.get('ok') for r in iver) and all(r.get('ok') for r in ver)}
Path('build/release_artifacts/evidence/summary.json').write_text(json.dumps(s, indent=2))
"

# 4. SV
cp build/sv_lint/*.sv build/release_artifacts/sv/

# 5. trace
for rvl in examples/counter.rvl examples/ready_valid_register_slice.rvl \
           examples/fsm_memory_guarded.rvl examples/fsm_priority_arbiter_2.rvl \
           examples/fsm_round_robin_arbiter_2.rvl examples/single_port_read.rvl; do
  basename=\$(basename "\$rvl" .rvl)
  cargo run -p ravel-cli -- sv-trace-json "\$rvl" \
    > "build/release_artifacts/trace/sv_trace_\${basename}.json"
done

# 6. benchmark
uv run python scripts/run_benchmarks.py --mode check \
  --output build/release_artifacts/benchmark/check.jsonl
uv run python scripts/analyze_results.py \
  build/release_artifacts/benchmark/check.jsonl \
  > build/release_artifacts/benchmark/summary.json

# 7. docs_snapshot
cp docs/*.md build/release_artifacts/docs_snapshot/
cp docs/*.json build/release_artifacts/docs_snapshot/ 2>/dev/null || true
cp prompts/diagnostics_json_contract.md build/release_artifacts/docs_snapshot/

# 8. manifest
cd build/release_artifacts
python -c "
import json, hashlib, os, subprocess
from pathlib import Path
base = Path('.')
entries = {}
for p in sorted(base.rglob('*')):
    if not p.is_file() or p.name == 'MANIFEST.json':
        continue
    data = p.read_bytes()
    entries[str(p.relative_to(base))] = {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
total = sum(e['size'] for e in entries.values())
try:
    git_commit = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, cwd=REPO).stdout.strip()
except: git_commit = 'unknown'
try:
    cargo_toml = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True, cwd=REPO).stdout.strip()
    version = 'unknown'
except: version = 'unknown'
manifest = {
    'schema': 'ravel.release_artifact_manifest.v1', 'release': 'v0.3',
    'generated_at': None, 'git_commit': git_commit,
    'compiler_version': version,
    'total_files': len(entries), 'total_size_bytes': total, 'files': entries
}
from datetime import datetime, timezone
manifest['generated_at'] = datetime.now(timezone.utc).isoformat()
Path('MANIFEST.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
"
cd ../..
```

## 验证

生成完成后，运行以下快速检查：

```bash
# 检查所有子目录非空
for d in release_artifacts/evidence release_artifacts/sv \
         release_artifacts/trace release_artifacts/benchmark \
         release_artifacts/docs_snapshot; do
  count=$(find "build/$d" -type f | wc -l)
  echo "$d: $count files"
done

# 检查 MANIFEST.json
python -c "
import json
m = json.loads(open('build/release_artifacts/MANIFEST.json').read())
assert m['schema'] == 'ravel.release_artifact_manifest.v1'
assert m['release'] == 'v0.3'
assert m['total_files'] > 0
print(f'Total files: {m[\"total_files\"]}, size: {m[\"total_size_bytes\"]} bytes')
"

# 检查排除内容
if grep -r -i 'api_key\|provider.*toml' build/release_artifacts/ > /dev/null 2>&1; then
  echo "WARNING: potential secret content found in artifact bundle!"
else
  echo "No secret content detected."
fi
```

## README 中的引用

项目顶层 `README.md` 的文档引用应指向 `docs/project_status_zh.md`（v0.3 状态页）而非直接指向本核对清单。本清单是发布工程师的内部文档和 CI 参考。

建议 README 的 "Current status" 小节末尾增加一行：

> 发布构件包标准见 `docs/v0_3_artifact_bundle_checklist_zh.md`。完整 release 快照可通过 `build/release_artifacts/MANIFEST.json` 验证文件完整性。
