# RavelHDL Issue Backlog

更新时间：2026-06-04。

本文件是 repo-local backlog，用于把 Phase 1-3 后续工作拆成 issue-sized tasks。它不是当前支持能力清单；当前已支持能力仍以 `docs/project_status_zh.md`、`PROJECT_MANIFEST.json` 和测试为准。

## 使用规则

- 每个条目应能以一个小 PR 或一个原子 commit 完成。
- 每个条目必须包含对应测试或明确说明为什么暂不测试。
- 不把 advanced examples 当作当前 gate。
- 不引入 CIRCT/MLIR、Verilator、Yosys 必需依赖。
- 完成后更新相关 docs、tests、golden fixtures 和 validation 记录。

## Repository Governance

### G-01 校验 `FILE_LIST.json` 与 tracked files 一致（已完成）

范围：

- 用当前 `git ls-files` 结果刷新 `FILE_LIST.json`。
- 新增 Python unittest，校验 `FILE_LIST.json.files` 与 `git ls-files` 完全一致。
- 校验 `FILE_LIST.json.count` 与文件数量一致。
- 不修改 compiler、grammar、examples 或 golden payload 行为。

验收：

- 新增 tracked file 后，如果忘记同步 `FILE_LIST.json`，Python unittest 会失败。
- `FILE_LIST.json` 不再漏列 diagnostics fixtures、goldens 和 coverage matrix test。

验证：

```bash
uv run python -m unittest tests.python.test_file_list
git diff --check
```

### G-02 校验 `PROJECT_MANIFEST.json` 结构和路径引用（已完成）

范围：

- 新增 Python unittest，校验 manifest 的 identity fields、scope lists 和
  development baseline。
- 校验 `phase0_scope_source` 指向当前权威范围文件。
- 校验 manifest 中显式 `docs/...` / `examples/...` 路径存在。
- 校验 limited gate examples 仍在 manifest 中出现，advanced targets 仍被描述为
  design targets / not fully implemented。
- 不修改 compiler、examples 或 manifest 文案含义。

验收：

- manifest 路径引用失效、关键字段缺失或 advanced-target limitation 被误删时，
  Python unittest 会失败。
- `FILE_LIST.json` 同步新增 manifest test。

验证：

```bash
uv run python -m unittest tests.python.test_project_manifest
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-03 校验 manifest limited gates 具备 SV golden 测试资产（已完成）

范围：

- 扩展 `PROJECT_MANIFEST.json` Python unittest，校验 manifest 中声明的 limited
  gate examples 都有 `tests/golden/<stem>.sv`。
- 校验这些 example 和 SV golden 均被 `crates/ravel-cli/tests/cli.rs` 引用。
- 不修改 compiler、examples、golden payload 或 manifest 文案。

验收：

- 如果 manifest 声称某 example 有 checked SystemVerilog golden gate，但 CLI
  golden test 或 golden asset 缺失，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_project_manifest
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-04 校验 manifest limited gates 纳入 `make validate`（已完成）

范围：

- 扩展 `PROJECT_MANIFEST.json` Python unittest，校验 manifest 中声明的 limited
  gate examples 都出现在 `Makefile` 的 `make validate` check commands 中。
- 校验这些 examples 也出现在 `make validate` emit-sv commands 中。
- 不修改 compiler、Makefile 命令、examples 或 golden payload。

验收：

- 如果 manifest 声称某 example 是 checked gate，但 `make validate` 未覆盖
  `check` 或 `emit-sv`，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_project_manifest
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-05 从 manifest 派生 limited gate consistency checks（已完成）

范围：

- 将 manifest limited gate consistency tests 从手写 gate list 改为解析
  `PROJECT_MANIFEST.json` 的 `implemented_but_limited` 字段。
- 保留当前 expected gate baseline，防止已支持 gate 被误删。
- 对 manifest 新增的 `examples/*.rvl` gate 自动套用 SV golden 和
  `make validate` 覆盖检查。

验收：

- 新增 manifest limited gate 时，如果缺少 SV golden、CLI golden test 或
  `make validate` 命令，Python unittest 会失败。
- 当前 gate 集合被误删时，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_project_manifest
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-06 校验 project status 文档的 Phase 0 状态声明（已完成）

范围：

- 新增 Python unittest，校验 `docs/project_status_zh.md` 仍命名 Phase 0
  scope authorities。
- 校验 current gate examples、unsupported advanced targets、Docker/Windows
  baseline、external-toolchain non-gates 和 LLM provider placeholder schema。
- 不修改 compiler、examples、golden payload 或项目状态文案含义。

验收：

- 如果 project status 误删 current validation gate、把 advanced example 写成当前
  支持、移除 Docker/Windows 基线或把真实模型 API 写成 Phase 0 能力，Python
  unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_project_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-07 校验 README 入口状态声明（已完成）

范围：

- 新增 Python unittest，校验 `README.md` 的 project identity 与 manifest 对齐。
- 校验 Phase 0 quick-start commands、Windows Docker baseline、limited gates、
  advanced targets 和 authoritative docs 链接仍存在。
- 不修改 compiler、examples、golden payload 或 README 文案含义。

验收：

- 如果 README 删除 Docker 推荐流程、误删 current quick-start entrypoint、把
  advanced examples 写成当前支持，或移除 status/manifest 链接，Python unittest
  会失败。

验证：

```bash
uv run python -m unittest tests.python.test_readme_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-08 建立顶层 examples 状态索引（已完成）

范围：

- 新增 `examples/status.json`，把顶层 `.rvl` 示例分为 `phase0_mvp_gate`、
  `limited_current_gate` 和 `advanced_design_target`。
- 新增 Python unittest，校验顶层 examples 全部登记且只登记一次。
- 校验 limited current gates 与 `PROJECT_MANIFEST.json` 对齐，validation
  commands 与 `Makefile` 的 `make validate` 对齐，advanced targets 不进入 gate。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 新增顶层 example 后，如果没有明确分类，Python unittest 会失败。
- 如果 advanced target 被误加入 `make validate`，或 manifest limited gate 与索引
  分歧，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-09 校验 CI workflow 使用稳定验证入口（已完成）

范围：

- 新增 Python unittest，校验 `.github/workflows/ci.yml` 安装 Rust stable 和 uv。
- 校验 CI 使用单一稳定入口 `make validate`。
- 校验 Phase 0 CI 不安装 Verilator、Icarus、Yosys、firtool、circt-opt 或 MLIR
  后续工具链。
- 不修改 CI workflow 行为。

验收：

- 如果 CI 被削弱为不跑 `make validate`，或把后续 EDA/CIRCT 工具变成 Phase 0
  必需依赖，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_ci_workflow
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-10 校验 validation 文档与 Makefile gate 一致（已完成）

范围：

- 新增 Python unittest，解析 `Makefile` 中 `validate` 的依赖 target 和命令。
- 校验 `VALIDATION.md` 的 container command block 与展开后的 `make validate`
  命令完全一致。
- 校验 host Docker commands 和 future-toolchain non-gate 说明仍存在。
- 不修改 Makefile、compiler、examples 或 golden payload。

验收：

- 如果 `make validate` 增删命令但 `VALIDATION.md` 未同步，Python unittest 会失败。
- 如果 validation 文档把 Verilator/Yosys/CIRCT/MLIR 写成 Phase 0 gate，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_validation_doc
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-11 校验 Docker Ubuntu 24.04 baseline（已完成）

范围：

- 新增 Python unittest，校验 `Dockerfile` 使用 `ubuntu:24.04`。
- 校验 Rust stable、rustfmt、clippy、uv 和 Phase 0 apt package baseline。
- 校验 Dockerfile 不安装 Verilator、Icarus、Yosys、firtool、CIRCT 或 MLIR。
- 校验 `.dockerignore` 排除 host artifacts、waveforms、JSONL 和真实 provider
  secret config，同时保留 checked-in SV goldens。
- 不修改 Dockerfile、compiler、examples 或 golden payload。

验收：

- 如果 Docker baseline 偏离 Ubuntu 24.04 / Rust stable / uv，Python unittest 会失败。
- 如果真实 LLM provider config 可能进入 Docker build context，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_docker_baseline
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-12 校验 TOOLCHAIN 文档与工程入口一致（已完成）

范围：

- 新增 Python unittest，校验 `TOOLCHAIN.md` 中的 Windows host commands、Make
  host commands 和 container command。
- 校验 Docker install baseline 与 `Dockerfile` 对齐。
- 校验 uv / Python harness 命令、LLM provider example config 字段和真实 config
  ignore 规则。
- 校验 Verilator/Icarus/Yosys/firtool/circt-opt 仍是 optional future hardware
  tools，不是 Phase 0 gates。
- 不修改 compiler、Dockerfile、Makefile 或 provider config。

验收：

- 如果 TOOLCHAIN 命令与 Makefile/Docker baseline 漂移，Python unittest 会失败。
- 如果真实 provider config 不再被 gitignore/dockerignore，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_toolchain_doc
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-13 暴露 examples 状态索引到入口文档（已完成）

范围：

- 在 `README.md` 中链接 `examples/status.json`。
- 明确 `examples/invalid/` 是 diagnostics fixtures，不是功能支持示例。
- 扩展 Python unittest，校验 README 和 `docs/project_status_zh.md` 都能发现
  `examples/status.json` 和 `examples/invalid/` 边界。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 如果入口文档无法指向机器可读 examples 状态索引，Python unittest 会失败。
- 如果入口文档丢失 invalid fixture 边界说明，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-14 同步 formatter coverage 状态声明（已完成）

范围：

- 更新 `docs/project_status_zh.md`，把 formatter coverage 从 counter-only 状态
  同步到 current limited gate examples。
- 扩展 Python unittest，校验 formatter golden 文件和 CLI stdout preview 边界。
- 不修改 formatter、CLI、examples 或 golden payload。

验收：

- 如果 project status 丢失 current limited gate format golden 说明，Python
  unittest 会失败。
- 如果文档把 format 写成写回文件或 advanced example gate，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_project_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-15 校验 examples 状态索引与 format golden 覆盖一致（已完成）

范围：

- 扩展 Python unittest，从 `examples/status.json` 推导 current gates。
- 校验 `phase0_mvp_gate` 和 `limited_current_gate` 均有
  `tests/golden/format_<stem>.rvl`。
- 校验 current gates 已被 `ravel-cli` format stdout tests 和 `ravel-format`
  crate tests 引用。
- 校验 `advanced_design_target` 不存在 format golden，也不进入 CLI format gate。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 如果新增 current gate 但忘记补 format golden / CLI format test，Python
  unittest 会失败。
- 如果 advanced target 被误加入 format gate，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-16 校验 examples 状态索引与 AST JSON golden 覆盖一致（已完成）

范围：

- 扩展 Python unittest，从 `examples/status.json` 推导 current gates。
- 校验 `phase0_mvp_gate` 和 `limited_current_gate` 均有
  `tests/golden/ast_<stem>.json`。
- 校验 current gates 已被 `ravel-cli` `ast-json` golden tests 引用。
- 校验 `advanced_design_target` 不存在 AST JSON golden，也不进入 CLI
  `ast-json` gate。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 如果新增 current gate 但忘记补 AST JSON golden / CLI `ast-json` test，Python
  unittest 会失败。
- 如果 advanced target 被误加入 AST JSON gate，测试会失败。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-17 校验 examples 状态索引与 `check --json` ok golden 覆盖一致（已完成）

范围：

- 扩展 Python unittest，从 `examples/status.json` 推导 current gates。
- 校验 `phase0_mvp_gate` 和 `limited_current_gate` 均有
  `tests/golden/check_<stem>.json` ok payload。
- 校验 current gates 已登记到 `ravel-cli` diagnostics JSON golden table 和
  diagnostics coverage matrix 的 Non-Error Payloads 表。
- 校验 `advanced_design_target` 不存在同名 ok payload golden。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 如果新增 current gate 但忘记补 `check --json` ok golden / CLI golden table /
  diagnostics matrix，Python unittest 会失败。
- advanced target 仍可以有 unsupported parse/check golden，但不能有同名 ok
  payload golden。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-18 校验 examples 状态索引与 SystemVerilog golden 覆盖一致（已完成）

范围：

- 扩展 Python unittest，从 `examples/status.json` 推导 current gates。
- 校验 `phase0_mvp_gate` 和 `limited_current_gate` 均有
  `tests/golden/<stem>.sv`。
- 校验 current gates 已被 `ravel-cli` `emit-sv` golden tests 引用。
- 校验 `advanced_design_target` 不存在同名 SV golden，也不进入 CLI `emit-sv`
  gate。
- 不修改 compiler、examples 源码或 golden payload。

验收：

- 如果新增 current gate 但忘记补 SV golden / CLI `emit-sv` test，Python
  unittest 会失败。
- `examples/counter.rvl` 作为 `phase0_mvp_gate` 也受该检查保护。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-19 从 examples 状态索引派生入口文档测试（已完成）

范围：

- 将 `tests/python/test_project_status.py` 的 current gate、advanced target 和
  format golden 集合改为从 `examples/status.json` 派生。
- 将 `tests/python/test_readme_status.py` 的 limited gate 和 advanced target
  集合改为从 `examples/status.json` 派生。
- 保留 `tests/python/test_project_manifest.py` 的 expected baseline subset，
  防止 manifest 中已有 gate 被误删。
- 不修改 compiler、examples、golden payload 或项目状态语义。

验收：

- 新增或调整顶层 example 状态时，README/project status 测试自动跟随
  `examples/status.json` 的分类。
- 入口文档测试仍会检查每个 current gate 和 advanced target 被实际写入文档。

验证：

```bash
uv run python -m unittest tests.python.test_project_status tests.python.test_readme_status
uv run python -m unittest discover -s tests/python
git diff --check
```

### G-20 校验 checked-in formatter golden inventory（已完成）

范围：

- 扩展 `examples/status.json` Python unittest，扫描
  `tests/golden/format_*.rvl`。
- 校验每个 checked-in formatter golden 都被 `ravel-format` crate-local golden
  test 引用。
- 校验每个 checked-in formatter golden 在 `tests/README.md` 中有明确路径说明。
- 不修改 formatter 行为、examples 或 golden payload。

验收：

- 新增 formatter golden 后，如果没有对应 `ravel-format` test 引用或测试文档
  说明，Python unittest 会失败。
- current gate formatter coverage 和 limited `wire` / `comb` / `assert` formatter
  contract 都进入库存检查。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
git diff --check
```

### G-21 校验 checked-in AST JSON golden inventory（已完成）

范围：

- 扩展 `examples/status.json` Python unittest，扫描 `tests/golden/ast_*.json`。
- 校验每个 checked-in AST JSON golden 都被 `ravel-cli` `ast-json` golden test
  引用。
- 校验每个 checked-in AST JSON golden 在 `docs/ast_json_schema.md` 中有明确
  路径说明。
- 不修改 AST JSON schema、examples 或 golden payload。

验收：

- 新增 AST JSON golden 后，如果没有对应 CLI `ast-json` test 引用或 schema
  文档说明，Python unittest 会失败。
- advanced examples 仍不能获得同名 passing AST JSON golden。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
git diff --check
```

### G-22 覆盖 `format` parse-error 不输出（已完成）

范围：

- 为 advanced target parse error 增加 CLI integration test：
  `format examples/ready_valid_pipeline.rvl`。
- 验证命令失败、stdout 为空，stderr 保留 parse diagnostic 关键字段。
- 不修改 parser、checker、formatter 或 advanced example 状态。

验收：

- `format` 的 checker-error 和 parse-error failure paths 均有测试。
- advanced target 仍作为 unsupported parse diagnostic 覆盖，不进入 format pass gate。

验证：

```bash
cargo test -p ravel-cli --test cli format_parse_error_fails_without_output
git diff --check
```

### G-23 覆盖 `ast-json` parse-error 不输出 JSON（已完成）

范围：

- 为 advanced target parse error 增加 CLI integration test：
  `ast-json examples/ready_valid_pipeline.rvl`。
- 验证命令失败、stdout 为空，stderr 保留 parse diagnostic 关键字段。
- 不修改 parser、AST JSON schema 或 advanced example 状态。

验收：

- `ast-json` 的 passing current-gate goldens 和 parse-error failure path 均有
  CLI 测试。
- advanced target 仍作为 unsupported parse diagnostic 覆盖，不进入 AST JSON
  pass gate。

验证：

```bash
cargo test -p ravel-cli --test cli ast_json_parse_error_fails_without_output
git diff --check
```

### G-24 校验 diagnostics golden payload 分组（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，扫描所有 checked-in
  `tests/golden/check_*.json`。
- 校验 `phase: parse` / `RVL000x` payload 只登记在 Parser Diagnostics 分组。
- 校验 `phase: check` error payload 登记在 Checker Diagnostics 分组。
- 校验 `ok: true` payload 登记在 Non-Error Payloads 分组。
- 不修改 diagnostics payload、fixtures 或 compiler 行为。

验收：

- 新增或移动 check JSON golden 时，如果矩阵分组和 payload phase/code/ok 状态
  不一致，Python unittest 会失败。
- diagnostics matrix 更明确区分 parse error、checker error 和 ok payload
  inventory。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### G-25 校验 diagnostics golden payload 分组唯一性（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，校验同一个
  `tests/golden/check_*.json` 只能登记在 Parser Diagnostics、Checker
  Diagnostics 或 Non-Error Payloads 中的一个分组。
- 同步 diagnostics coverage matrix 维护规则和 tests docs。
- 不修改 diagnostics payload、fixtures、parser、checker 或 CLI 行为。

验收：

- 如果同一个 checked-in check JSON golden 被重复登记到多个矩阵分组，Python
  unittest 会失败。
- parser/checker/non-error 分组继续由 payload phase、ok shape 和 diagnostic code
  共同约束。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### G-26 覆盖非 JSON `check` parse-error 不输出 stdout（已完成）

范围：

- 扩展已有 CLI integration test：
  `check examples/ready_valid_pipeline.rvl`。
- 验证命令失败时 stdout 为空，stderr 仍保留 parse diagnostic 关键字段。
- 不修改 parser、checker、CLI 行为或 advanced example 状态。

验收：

- `check`、`format`、`ast-json` 和 `emit-sv --output` 的 parse-error output
  safety 均有测试覆盖。
- advanced target 仍作为 unsupported parse diagnostic 覆盖，不进入 pass gate。

验证：

```bash
cargo test -p ravel-cli --test cli check_advanced_example_without_json_returns_parse_error
git diff --check
```

### G-27 覆盖非 JSON `check` checker-error 不输出 stdout（已完成）

范围：

- 新增 CLI integration test：
  `check examples/invalid/missing_drive.rvl`。
- 验证命令失败时 stdout 为空，stderr 保留 `RVL0201` checker diagnostic
  关键字段。
- 不修改 checker、CLI 行为或 missing-drive diagnostic payload。

验收：

- 非 JSON `check` 的 parse-error 和 checker-error failure paths 都有 stdout
  safety 覆盖。
- `check --json` 的 structured diagnostics contract 保持由既有 test/golden 覆盖。

验证：

```bash
cargo test -p ravel-cli --test cli check_missing_drive_without_json_fails_without_output
git diff --check
```

### G-28 覆盖 `check --json` parse-error 输出通道（已完成）

范围：

- 新增 diagnostics JSON CLI test：
  `check --json examples/ready_valid_pipeline.rvl`。
- 验证 parse diagnostic 以 JSON 写入 stdout，stderr 为空，进程仍成功返回。
- 不修改 parser、diagnostics payload、CLI 行为或 advanced example 状态。

验收：

- JSON 模式 parse-error 与非 JSON 模式 parse-error 的输出通道契约都被测试覆盖。
- advanced target 仍作为 unsupported parse diagnostic 覆盖，不进入 pass gate。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json check_json_parse_errors_write_json_to_stdout_only
git diff --check
```

### G-29 覆盖 `check --json` checker-error 输出通道（已完成）

范围：

- 新增 diagnostics JSON CLI test：
  `check --json examples/invalid/missing_drive.rvl`。
- 验证 checker diagnostic 以 JSON 写入 stdout，stderr 为空，进程仍成功返回。
- 不修改 checker、diagnostics payload、CLI 行为或 missing-drive fixture。

验收：

- JSON 模式 parse-error 和 checker-error 的输出通道契约都被测试覆盖。
- 非 JSON 模式 failure paths 继续由 G-26 / G-27 覆盖。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json check_json_checker_errors_write_json_to_stdout_only
git diff --check
```

### G-30 覆盖 `ravelc check` failure-path parity（已完成）

范围：

- 新增 CLI integration tests：
  `ravelc check examples/invalid/missing_drive.rvl` 和
  `ravelc check examples/ready_valid_pipeline.rvl`。
- 验证 `ravelc check` 的 checker-error / parse-error failure paths 与
  `ravel check` 一样保持 stdout 为空并通过 stderr 报告 diagnostic。
- 不修改 `ravelc` 入口、CLI 行为、parser/checker 或 diagnostics payload。

验收：

- `ravelc check` 不只覆盖 counter success path，也覆盖两个主要失败阶段。
- `ravelc` 继续作为 `ravel` CLI library entrypoint 的 alias/parity binary。

验证：

```bash
cargo test -p ravel-cli --test cli ravelc_check_
git diff --check
```

### G-31 收敛 CLI failure-path stdout 断言 helper（已完成）

范围：

- 在 `crates/ravel-cli/tests/cli.rs` 中新增小型 test helper，统一断言命令失败且
  stdout 为空。
- 将 `check`、`ravelc check`、`emit-sv --output`、`ast-json` 和 `format` 的
  failure-path tests 复用该 helper。
- 不修改 CLI 行为、diagnostics payload、fixtures 或测试覆盖范围。

验收：

- 失败路径测试仍覆盖 checker-error 和 parse-error 两类 stderr 关键字段。
- 后续新增 CLI failure-path test 不需要重复手写 status/stdout 两行断言。

验证：

```bash
cargo test -p ravel-cli --test cli
git diff --check
```

### G-32 校验 issue backlog 条目结构（已完成）

范围：

- 新增 Python unittest，校验 `docs/issue_backlog_zh.md` 中每个 issue-sized
  条目都有唯一 ID。
- 校验每个条目保留 `范围`、`验收`、`验证` 三段结构。
- 校验已完成条目包含 fenced bash validation command block。
- 校验 backlog validation commands 不把 Verilator、Yosys、CIRCT/MLIR 等
  future toolchain 写成当前 gate。
- 不修改 compiler、examples、golden payload 或 backlog 条目语义。

验收：

- 新增或调整 backlog 条目时，如果缺少可执行验证说明，Python unittest 会失败。
- 后续 issue 仍保持小 PR / 原子 commit 可 review 的文档结构。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog
uv run python -m unittest tests.python.test_file_list
git diff --check
```

### G-33 校验 repo-local backlog 路径引用（已完成）

范围：

- 扩展 backlog Python unittest，校验 repo-local backlog 文档中显式引用的
  `docs/`、`examples/` 和 `tests/golden/` 路径存在。
- 覆盖 `docs/issue_backlog_zh.md`、`docs/phase4_backlog_zh.md`、
  `docs/phase6_entry_criteria_zh.md`、
  `docs/phase7_control_flow_backlog_zh.md` 和
  `docs/phase8_protocol_memory_backlog_zh.md`。
- 忽略通配符和省略号形式的模板路径。
- 修正 Phase 4 formatter backlog 中已过期的 counter format golden 路径。
- 不修改 compiler、examples、golden payload 或 backlog 条目语义。

验收：

- 如果 backlog 引用了不存在的已确定 repo 路径，Python unittest 会失败。
- Phase 4 formatter backlog 与当前 `format_counter` golden 命名保持一致。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-34 校验 project status 文档路径别名（已完成）

范围：

- 将文档中的旧 status 别名替换为真实权威路径
  `docs/project_status_zh.md`。
- 扩展 project status Python unittest，扫描 `docs/*.md`，禁止重新引入
  不存在的 status 路径别名。
- 不修改 compiler、examples、golden payload 或当前支持能力声明。

验收：

- 后续文档如果引用旧 status 路径别名而不是
  `docs/project_status_zh.md`，Python unittest 会失败。
- benchmark graduation、Phase 4 backlog 和 ready/valid slice plan 都指向同一个
  project status 权威文件。

验证：

```bash
uv run python -m unittest tests.python.test_project_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-35 校验 Phase 6 entry criteria 使用示例状态索引（已完成）

范围：

- 更新 `docs/phase6_entry_criteria_zh.md`，明确当前示例状态以
  `examples/status.json` 为机器可读索引。
- 扩展 project status Python unittest，校验 Phase 6 entry criteria 指向
  `docs/project_status_zh.md` 和 `examples/status.json`。
- 从 `examples/status.json` 派生 advanced target examples，校验 Phase 6 entry
  criteria 仍把它们写为 design targets。
- 不修改 compiler、examples、golden payload 或 Phase 6 支持能力声明。

验收：

- 如果新增 advanced top-level example 后 Phase 6 entry criteria 没有同步边界说明，
  Python unittest 会失败。
- Phase 6 文档不再只依赖手写叙述来表达 current gate / design target 边界。

验证：

```bash
uv run python -m unittest tests.python.test_project_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-36 校验 Phase 4/7/8 backlog 条目结构（已完成）

范围：

- 扩展 backlog Python unittest，把 `docs/phase4_backlog_zh.md`、
  `docs/phase7_control_flow_backlog_zh.md` 和
  `docs/phase8_protocol_memory_backlog_zh.md` 纳入 issue-style 条目结构检查。
- 校验 Phase 4/7/8 条目 ID 唯一、保留 `范围` / `验收` / `验证` 段落，且已完成
  条目包含 fenced bash validation command block。
- 补齐 Phase 7 nested `when` 后续切片中缺失的 validation command blocks。
- 不修改 compiler、examples、golden payload 或 current support 声明。

验收：

- 后续 Phase 4/7/8 backlog 条目如果缺少验证块，Python unittest 会失败。
- Phase 7 P7C-04 / P7C-05 已完成条目拥有可复制的验证命令记录。

验证：

```bash
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-37 覆盖 `ravelc check --json` 输出通道 parity（已完成）

范围：

- 新增 CLI integration tests，覆盖 `ravelc check --json` 的 checker-error 和
  parse-error paths。
- 验证 `ravelc check --json` 与 `ravel check --json` 一样：进程成功返回，
  diagnostics JSON 写入 stdout，stderr 为空。
- 同步 `tests/README.md` 的 CLI coverage 声明。
- 不修改 `ravelc` 入口、CLI 行为、diagnostics payload、fixtures 或 golden。

验收：

- `ravelc check` 非 JSON 与 JSON failure paths 都有 parse/check 两类 parity
  测试。
- JSON 模式不会把 diagnostics 写入 stderr，也不会以 failure exit status 返回。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli ravelc_check_json_
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-38 更新 validation 记录格式并防止 stale commit hash（已完成）

范围：

- 更新 `VALIDATION.md` 的 latest Docker / host validation 记录，移除过期 commit
  hash 和旧 Python unittest 数量。
- 将记录格式改为由 validation-status commit 自身记录，避免文档试图引用尚未
  创建的最终 commit hash。
- 扩展 validation doc Python unittest，校验 latest validation record 不再使用
  `after commit` hash 口径，并记录 `make docker-validate`。
- 不修改 Makefile、Dockerfile、compiler、examples 或 validation gate 命令。

验收：

- `VALIDATION.md` 不再声明旧 commit 的 Docker/host validation 是最新结果。
- 后续如果重新引入 self-referential `after commit` validation 口径，Python
  unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_validation_doc
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-39 避免 validation 记录依赖精确 unittest 数量（已完成）

范围：

- 更新 `VALIDATION.md` 的 observed latest run 记录，把 Python unittest 结果描述为
  discovery passed，而不是写入会随测试增长变旧的精确数量。
- 扩展 validation doc Python unittest，禁止重新引入 `N tests passed` 这类脆弱
  计数字段。
- 不修改 Makefile、Dockerfile、compiler、examples 或 validation gate 命令。

验收：

- `VALIDATION.md` 不再因为新增 Python 文档治理测试而出现过期测试数量。
- 后续如果重新写入精确 unittest pass count，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_validation_doc
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-40 从 examples 状态索引派生 CLI check current-gate 成功测试（已完成）

范围：

- 将 `crates/ravel-cli/tests/cli.rs` 中手写的 `ravel check` current-gate
  success list 收敛为读取 `examples/status.json`。
- 只派生 `phase0_mvp_gate` / `limited_current_gate` 且声明 `check` validation
  command 的示例；advanced design targets 不进入 pass gate。
- 保留 `ravelc check` counter/parity 测试，不修改 CLI 行为、examples、golden
  payload 或 validation commands。
- 同步 `tests/README.md` 的 CLI coverage 描述。

验收：

- 新增 current gate 并在 `examples/status.json` 声明 `check` 后，CLI success
  test 自动覆盖该 example。
- advanced examples 仍只作为 unsupported parse/check diagnostics 或 future
  targets，不被派生成 passing `check` gate。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli ravel_check_current_gate_examples_return_ok
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-41 从 examples 状态索引派生 diagnostics JSON current-gate ok 测试（已完成）

范围：

- 将 `crates/ravel-cli/tests/diagnostics_json.rs` 中 counter、ready/valid pass 和
  limited gates 的 `check --json` ok-payload 空 diagnostics 测试收敛为读取
  `examples/status.json`。
- 只派生 `phase0_mvp_gate` / `limited_current_gate` 且声明 `check` validation
  command 的示例；advanced design targets 不进入 ok payload pass gate。
- 同步 `docs/diagnostics_coverage_zh.md` 的 Non-Error Payloads owner test 名称、
  `tests/README.md` 覆盖描述和 Phase 4 backlog 中的测试名引用。
- 不修改 diagnostics JSON payload、goldens、checker/parser 行为或 validation
  commands。

验收：

- 新增 current gate 并在 `examples/status.json` 声明 `check` 后，
  diagnostics JSON ok-payload empty diagnostics test 自动覆盖该 example。
- diagnostics coverage matrix 不再引用已删除的分散 ok-payload owner tests。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json current_gate_check_json_ok_payloads_have_empty_diagnostics
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-42 抽出 ravel-cli integration test 的 example-status support helper（已完成）

范围：

- 新增 `crates/ravel-cli/tests/support/mod.rs`，集中提供 workspace path helpers
  和 `examples/status.json` current-gate 解析 helper。
- 将 `crates/ravel-cli/tests/cli.rs` 与
  `crates/ravel-cli/tests/diagnostics_json.rs` 改为复用同一 helper，避免继续维护
  两份解析逻辑。
- 同步 `FILE_LIST.json`，不修改 CLI、diagnostics payload、examples、goldens 或
  validation commands。

验收：

- CLI integration tests 和 diagnostics JSON integration tests 仍从同一个
  `examples/status.json` helper 派生 current `check` gates。
- 新增 support module 被 `FILE_LIST.json` 管理测试覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli ravel_check_current_gate_examples_return_ok
cargo test -p ravel-cli --test diagnostics_json current_gate_check_json_ok_payloads_have_empty_diagnostics
uv run python -m unittest tests.python.test_file_list
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-43 冻结 examples 状态索引的 validation command 词表（已完成）

范围：

- 扩展 `tests/python/test_example_status.py`，显式校验
  `examples/status.json` 的 `validation_commands` 只允许 `check`、`ast-json`
  和 `emit-sv`。
- 校验 command list 不重复，current gates 至少声明 `check`，advanced design
  targets 仍必须为空。
- 同步 `tests/README.md` 覆盖描述。
- 不修改 examples、Makefile、compiler、goldens 或 validation commands。

验收：

- 后续如果向 `examples/status.json` 写入临时命令、重复命令，或让 advanced
  target 获得 pass-gate command，Python unittest 会失败。
- 当前 status index 仍只表达 Phase 0/limited gate 的稳定验证入口。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-44 校验 examples 状态索引与 Makefile example gates 双向一致（已完成）

范围：

- 扩展 `tests/python/test_example_status.py`，把 `examples/status.json` 中的
  `(validation_command, example_path)` 集合与 `Makefile` 中的 example validation
  commands 做精确集合比较。
- 保留 command vocabulary guard，避免 `Makefile` 绕过状态索引加入 advanced
  design target 或临时 example gate。
- 同步 `tests/README.md` 覆盖描述。
- 不修改 Makefile、examples、compiler、goldens 或 validation commands。

验收：

- 如果 `make validate` 新增、删除或改写 example gate，但
  `examples/status.json` 未同步，Python unittest 会失败。
- 如果 advanced design target 被直接加入 `make validate`，Python unittest 会失败。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-45 从 examples 状态索引派生 current-gate check JSON golden 比对（已完成）

范围：

- 将 `crates/ravel-cli/tests/diagnostics_json.rs::check_json_matches_golden_payloads`
  中 current-gate ok payload 部分改为读取 `examples/status.json` 和
  `tests/golden/check_<stem>.json`。
- 保留 checker/parser/advanced target error payload 的显式 `include_str!` 表，
  便于 review diagnostics fixture coverage。
- 更新 Python consistency tests，使 diagnostics matrix 的 current-gate ok pairs
  由动态 current-gate helper 证明，error pairs 仍由显式 `include_str!`
  entries 证明。
- 不修改 diagnostics payload、goldens、examples、checker/parser 行为或 validation
  commands。

验收：

- 新增 current gate 的 `check` command 和 `check_<stem>.json` 后，CLI golden
  payload 比对自动覆盖该 gate。
- advanced design targets 和 invalid fixtures 仍必须显式登记到 diagnostics
  golden test 覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-46 收敛 diagnostics golden 覆盖术语（已完成）

范围：

- 将 diagnostics coverage consistency helper 从 `cli_golden_table_pairs` 重命名为
  `cli_golden_test_pairs`，反映 current-gate ok payload 已由动态 helper 加入
  CLI golden test 覆盖。
- 将 `docs/diagnostics_coverage_zh.md` 中维护规则和 non-error owner 从
  `golden table` 收敛为真实 owner test
  `check_json_matches_golden_payloads`。
- 不修改 diagnostics payload、goldens、examples、checker/parser 行为或 CLI
  validation commands。

验收：

- diagnostics coverage 文档不再把 current-gate ok payload 覆盖描述为手写
  golden table。
- Python consistency tests 仍能校验 matrix fixture/golden pair 已进入 CLI
  golden test 覆盖。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-47 从 examples 状态索引派生 current-gate AST JSON golden 比对（已完成）

范围：

- 将 `crates/ravel-cli/tests/cli.rs` 中 current-gate `ast-json` golden 比对收敛为
  `ast_json_current_gate_examples_match_goldens`，由
  `examples/status.json` 的 current-gate status 派生覆盖。
- 保留 `ast_json_counter_is_valid_json` 和
  `ast_json_ready_valid_pass_includes_stream_ports` 这类结构性 smoke tests。
- 更新 `tests/python/test_example_status.py`，允许 AST JSON golden 通过动态
  current-gate helper 证明，同时继续要求 schema docs 列出 checked-in
  `ast_*.json` golden。
- 不修改 AST JSON payload、goldens、examples、parser/AST 行为或 CLI
  validation commands。

验收：

- 新增 current gate 和 `ast_<stem>.json` 后，CLI golden payload 比对自动覆盖
  该 gate；`validation_commands` 仍只表示 `make validate` gate。
- checked-in AST JSON golden 仍必须被 CLI ast-json golden test 覆盖，并在
  `docs/ast_json_schema.md` 中记录。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli ast_json_current_gate_examples_match_goldens
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-48 从 examples 状态索引派生 CLI emit-sv current-gate golden 比对（已完成）

范围：

- 将 `crates/ravel-cli/tests/cli.rs` 中 current-gate `emit-sv` stdout golden
  比对收敛为 `emit_sv_current_gate_examples_match_goldens`，由
  `examples/status.json` 的 current-gate status 派生覆盖。
- 保留 direct helper-call、binary helper-call、comparison、ternary、boolean
  lowering 等专项 CLI golden tests，以及 `emit-sv --output` 文件路径测试。
- 保留 `ravel-emit-sv` crate-local 显式 golden tests；本切片只收敛 CLI
  integration test 层的 current-gate 枚举。
- 不修改 SV payload、goldens、examples、checker/parser/emitter 行为或
  validation commands。

验收：

- 新增 current gate 和 `<stem>.sv` 后，CLI `emit-sv` stdout golden 比对自动覆盖
  该 gate。
- checked-in SV golden 仍必须被 CLI 或 `ravel-emit-sv` crate golden test 引用，
  并在 `tests/README.md` 中记录。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli emit_sv_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-49 从 examples 状态索引派生 CLI format current-gate golden 比对（已完成）

范围：

- 将 `crates/ravel-cli/tests/cli.rs` 中 current-gate `format` stdout golden
  比对收敛为 `format_current_gate_examples_match_goldens`，由
  `examples/status.json` 的 current-gate status 派生覆盖。
- 保留 `format` checker-error / parse-error failure-path tests。
- 保留 `ravel-format` crate-local 显式 source/golden round-trip tests；本切片只
  收敛 CLI integration test 层的 current-gate 枚举。
- 不修改 formatter output、goldens、examples、parser/checker/formatter 行为或
  validation commands。

验收：

- 新增 current gate 和 `format_<stem>.rvl` 后，CLI `format` stdout golden 比对
  自动覆盖该 gate。
- checked-in format golden 仍必须被 `ravel-format` crate golden test 引用，并在
  `tests/README.md` 中记录。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test cli format_current_gate_examples_match_goldens
cargo test -p ravel-cli --test cli
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-50 从 examples 状态索引派生 ravel-format current-gate golden 比对（已完成）

范围：

- 将 `crates/ravel-format/src/lib.rs` 中 current-gate formatter source/golden
  比对和 format/parse idempotence test 收敛为读取 `examples/status.json`。
- 保留 limited `wire` / `comb` / `assert` 和 enum skeleton 的显式 formatter
  tests，因为它们不是顶层 current-gate example inventory。
- 更新 `tests/python/test_example_status.py`，允许 current-gate format goldens
  由 `ravel-format` crate-local dynamic status test 证明，同时继续要求
  checked-in format goldens 在 `tests/README.md` 中记录。
- 不修改 formatter output、goldens、examples、parser/checker/formatter 行为或
  validation commands。

验收：

- 新增 current gate 和 `format_<stem>.rvl` 后，`ravel-format` crate-local
  source/golden 比对自动覆盖该 gate。
- `format_limited_wire_comb_assert.rvl` 这类非 current-gate formatter golden
  仍必须显式登记到 formatter crate tests。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-format formats_current_gate_examples_from_status
cargo test -p ravel-format round_trips_current_gate_examples_through_format_and_parse
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-51 从 examples 状态索引派生 ravel-emit-sv current-gate golden 比对（已完成）

范围：

- 将 `crates/ravel-emit-sv/src/lib.rs` 中 current-gate source/SV golden 比对收敛为
  读取 `examples/status.json`。
- 保留 limited `wire` / `comb` / `assert`、direct helper-call、binary helper-call、
  comparison、ternary、boolean lowering 等专项 emitter tests 的显式 fixtures。
- 更新 `tests/python/test_example_status.py`，允许 current-gate SV goldens 由
  `ravel-emit-sv` crate-local dynamic status test 证明，同时继续要求 checked-in
  SV goldens 在 `tests/README.md` 中记录。
- 不修改 SystemVerilog output、goldens、examples、parser/checker/emitter 行为或
  validation commands。

验收：

- 新增 current gate 和 `<stem>.sv` 后，`ravel-emit-sv` crate-local source/SV
  比对自动覆盖该 gate。
- helper-lowering / limited-surface 等非 current-gate emitter goldens 仍必须显式
  登记到 emitter crate tests。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-emit-sv emits_current_gate_examples_from_status
cargo test -p ravel-emit-sv
uv run python -m unittest tests.python.test_example_status
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

### G-52 校验 check golden error 文件名与 payload phase 一致（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，扫描所有 checked-in
  `tests/golden/check_*.json`。
- 校验 `*_parse_error.json` 文件必须是 `phase: parse` 且不是 ok payload。
- 校验 `*_check_error.json` 文件必须是 `phase: check` 且是 error payload。
- 同步 tests README 的 diagnostics coverage consistency 说明。
- 不修改 parser、checker、CLI 行为或 golden payload 内容。

验收：

- 后续如果 checker-phase advanced target golden 被误命名为 parse-error，Python
  consistency test 会失败。
- parser/checker error payload 的文件名继续反映真实 diagnostics phase。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
uv run python -m unittest tests.python.test_issue_backlog
git diff --check
```

## Phase 1：Parser / AST Hardening

### P1-01 明确 `wire` / `comb` / `assert` 的 v0.1 状态（已完成）

范围：

- 决定它们是 v0.1 supported limited surface，还是继续标为 parser skeleton。
- 同步 `grammar/`、`docs/project_status_zh.md`、`tests/README.md`。
- 不扩展新语法。

决策：

- `wire` / `comb` 是 v0.1 limited seed surface：parser/AST 接收，checker 只检查 LHS target class 和重复赋值，emitter 生成 wire declaration 与简单 `always_comb`。
- `assert` 保持 parser/AST skeleton；emitter 只保留注释，不进入 formal assertion lowering 或当前 validation gate。
- RHS expression 继续是 raw string；不在此 issue 引入 RHS 符号检查、位宽/类型检查或函数 lower。

验收：

- 文档中没有把未验证能力写成当前功能。
- 现有 parser/checker/emitter tests 仍能证明对应状态。

验证：

```bash
git diff --check
cargo test -p ravel-parser
cargo test -p ravel-check
cargo test -p ravel-emit-sv
```

### P1-02 补 CLI parse-error golden fixtures（已完成）

范围：

- 为 `RVL0001` expected module 和 `RVL0003` unterminated seq 增加 `check --json` golden fixtures。
- 保持相对路径，避免 Windows/Linux path 差异。
- 不改变 parser 行为。

验收：

- `tests/golden/` 覆盖 parser code `RVL0001`-`RVL0010` 的代表性 CLI JSON payload。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P1-03 文档化 AST JSON schema（已完成）

范围：

- 新增或更新一个小文档，说明当前 `ast-json` 输出字段、span 形态、raw expression 限制。
- 链接 `tests/golden/ast_counter.json` 作为 contract fixture。

验收：

- repair / analysis harness 不需要阅读 Rust AST 源码也能理解当前 JSON shape。
- 文档明确 schema 仍是 Phase 0 seed contract，不是稳定长期 ABI。

验证：

```bash
git diff --check
cargo test -p ravel-cli --test cli
```

### P1-04 锁定 unterminated module parse diagnostic golden（已完成）

范围：

- 为 parser diagnostic `RVL0004` 增加固定 invalid fixture 和 CLI JSON
  golden。
- 将原有临时文件断言改为复用固定 fixture，保持 parse behavior 不变。

验收：

- `tests/golden/` 对 `RVL0004` 有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对该 payload。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P1-05 补 parser diagnostics 命名 CLI owner tests（已完成）

范围：

- 为 `RVL0001` expected-module parse diagnostic 增加命名 CLI JSON payload
  test。
- 为 `RVL0003` unterminated `seq` parse diagnostic 增加命名 CLI JSON payload
  test。
- 将 diagnostics coverage matrix 中对应 owner 从泛化描述改为真实 test function。
- 不修改 parser 行为，不新增 golden。

验收：

- `RVL0001` 和 `RVL0003` 的 code、phase、message、hint 和 span/null span
  形态有直接断言。
- matrix owner-name consistency test 能检查这两行 owner 是否真实存在。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P1-06 补 current gate AST JSON golden 覆盖（已完成）

范围：

- 为 `examples/ready_valid_fire.rvl` 增加 `ast-json` golden。
- 为 `examples/guarded_sync_memory.rvl` 增加 `ast-json` golden。
- 在 CLI integration tests 中比对这两个 golden。
- 同步 `docs/ast_json_schema.md` 和 `tests/README.md`。
- 不修改 AST schema、parser 行为、checker 行为或 golden 以外的 payload。

验收：

- ready/valid `.fire` helper gate 和 guarded sync memory gate 的 AST JSON
  contract 有 checked-in fixture。
- schema 文档列出当前 current gate AST JSON fixtures。

验证：

```bash
cargo test -p ravel-cli --test cli
uv run python -m unittest discover -s tests/python
git diff --check
```

## Phase 2：Checker Hardening

### P2-01 定义 RHS symbol reference policy（已完成）

范围：

- 明确 raw expression 下 RHS undeclared symbol 是否在 v0.1 检查。
- 如果实现，只做保守 scanner，不引入完整表达式 parser。
- 同步 diagnostics code taxonomy 和 invalid-input tests。

决策：

- v0.1 对 `drive`、`seq :=`、limited `comb =` 的 RHS 做保守未声明标识符扫描。
- 该检查只识别普通 identifier token，忽略 `zext` / `sext` / `trunc`、布尔字面量和数值字面量。
- 新增 diagnostic code `RVL0501`；不检查 reset expression、assert property、位宽、类型或函数语义。

验收：

- 对 `drive y = missing;`、`r := missing;` 的行为有明确测试和文档。
- 没有把位宽检查、类型推导混入此 issue。
- `examples/saturating_add.rvl` 继续证明 helper-style raw expressions 不被当作未声明符号。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-02 强化 reset value 检查（已完成）

范围：

- 当前已有 empty reset diagnostic；补更明确的 fixtures 和 CLI JSON/golden 覆盖。
- 不做 reset expression 类型检查。

验收：

- 空 reset、缺 reset、格式错误 reset 的行为边界清楚。
- `reg name: type reset value;` 仍是唯一推荐形态。
- `examples/invalid/empty_reset.rvl` 和 `tests/golden/check_empty_reset.json` 锁定当前 `RVL0102` CLI JSON payload。

验证：

```bash
cargo test -p ravel-check
make validate
```

### P2-03 稳定 diagnostics code policy（已完成）

范围：

- 记录何时可以新增 code、何时不能重编号、repair prompt 如何消费 code。
- 将 `prompts/diagnostics_json_contract.md` 与 checker/parser tests 对齐。

验收：

- 新增 diagnostics 时有明确更新 checklist。
- 现有 `RVL0001`-`RVL0501` 不被无理由重编号。
- `prompts/diagnostics_json_contract.md` 记录 code stability policy 和新增/修改 diagnostics checklist。

验证：

```bash
git diff --check
cargo test --workspace
```

### P2-04 锁定 module-scope `drive` diagnostics goldens（已完成）

范围：

- 为 module-scope `drive` diagnostics `RVL0201`-`RVL0205` 增加或复用
  representative invalid fixtures 和 CLI JSON golden。
- 不修改 `drive` checker 语义，不改变 ready/valid stream field diagnostics
  `RVL0702` / `RVL0705` 的归属。

验收：

- `tests/golden/` 对 `RVL0201`-`RVL0205` 均有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对这些 payload。
- tests docs 同步当前 drive diagnostics coverage。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-05 锁定 seq / clock / reset diagnostics goldens（已完成）

范围：

- 为 `RVL0301`-`RVL0308` 增加 representative invalid fixtures 和 CLI JSON
  golden，并复用已有 `RVL0310` bad `seq when` condition golden。
- 修正同一 `seq` block 内重复赋值同时误报跨 block `RVL0306` 的 diagnostics
  噪声；同块重复只报告 `RVL0305`，跨 block 赋值继续报告 `RVL0306`。
- 不修改 `seq` 语法，不引入 `else`、nested `when` 或 `match`。

验收：

- `tests/golden/` 对 `RVL0301`-`RVL0308` 和 `RVL0310` 均有 representative
  CLI JSON payload。
- checker unit test 覆盖同块 duplicate assignment 不再误报 `RVL0306`。
- tests docs 同步当前 seq diagnostics coverage。

验证：

```bash
cargo test -p ravel-check
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-06 锁定 declaration/reset diagnostics goldens（已完成）

范围：

- 为 duplicate declaration diagnostic `RVL0101` 增加 representative invalid
  fixture 和 CLI JSON golden。
- 复用已有 empty reset `RVL0102` fixture/golden，不修改 reset checker 语义。
- 不扩展 declaration syntax，也不改变 symbol table ownership rules。

验收：

- `tests/golden/` 对 `RVL0101`-`RVL0102` 均有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对这些 payload。
- tests docs 和 project status 同步 declaration/reset diagnostics coverage。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-07 文档化 diagnostics coverage matrix（已完成）

范围：

- 新增一个轻量矩阵，记录当前 diagnostic code 到 representative fixture、
  golden payload 和 owning test 的关系。
- 明确 advanced example goldens 只锁定 unsupported behavior。
- 不修改 parser/checker/emitter 行为。

验收：

- 后续新增 diagnostic code 时有明确的 fixture/golden/test 更新入口。
- tests docs 链接该矩阵。

验证：

```bash
git diff --check
```

### P2-08 锁定 RHS undeclared symbol diagnostic golden（已完成）

范围：

- 为 `RVL0501` 增加 fixed drive-RHS invalid fixture 和 CLI JSON golden。
- seq-RHS coverage 已升级为 fixed invalid fixture 和 CLI JSON golden，不改变 RHS
  reference checker 语义。
- 同步 diagnostics coverage matrix、tests docs 和 project status。

验收：

- `tests/golden/` 对 drive-RHS 和 seq-RHS `RVL0501` 有 representative CLI JSON
  payload。
- `undeclared_rhs_symbol_json_preserves_assignment_span` 同时覆盖 fixed drive
  fixture 和 fixed seq fixture。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-09 锁定 `comb` RHS undeclared symbol diagnostic golden（已完成）

范围：

- 为 `RVL0501` 增加 fixed comb-RHS invalid fixture 和 CLI JSON golden。
- 保留已有 fixed drive-RHS fixture 和 fixed seq-RHS fixture 覆盖，不改变 RHS
  reference checker 语义。
- 同步 diagnostics coverage matrix、tests docs 和 project status。

验收：

- `RVL0501` 在 CLI diagnostics test 中覆盖 drive、comb 和 seq 三个当前 RHS
  检查入口。
- `tests/golden/` 对 fixed drive-RHS、comb-RHS 和 seq-RHS payload 均有
  representative JSON。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-10 强化 module-scope `drive` diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0202`-`RVL0205` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 `drive` checker 语义。
- 同步 diagnostics coverage matrix 和 tests docs。

验收：

- `RVL0202`-`RVL0205` 不再只依赖 checker taxonomy test 作为命名 owner。
- 每个 module-scope drive target error 的 code、message、hint、span line/column
  都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-11 强化 seq missing-symbol diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0302`、`RVL0304` 和 `RVL0308` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 `seq` / clock / reset checker 语义。
- 同步 diagnostics coverage matrix 和 tests docs。

验收：

- 这三个 missing-symbol diagnostics 不再只依赖 checker taxonomy test 作为命名 owner。
- 每个 payload 的 code、message、hint、span line/column 都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-12 强化 bare ready/valid stream RHS diagnostic span/hint test（已完成）

范围：

- 为 `RVL0704` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 ready/valid checker 语义。
- 同步 diagnostics coverage matrix 和 tests docs。

验收：

- `RVL0704` 不再只依赖 checker taxonomy test 作为命名 owner。
- bare stream RHS diagnostic 的 code、message、hint、span line/column 均有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-13 强化 ready/valid field diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0701` 和 `RVL0702` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 ready/valid checker 语义。
- 同步 diagnostics coverage matrix。

验收：

- unknown stream field 和 wrong-direction field drive diagnostics 不再只依赖
  checker unit test 作为命名 owner。
- 每个 payload 的 code、message、hint、span line/column 都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-14 强化 sync memory operation diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0802`-`RVL0807` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 sync memory checker 语义。
- 同步 diagnostics coverage matrix。

验收：

- memory target、address width、write data、write enable、read target 和
  duplicate operation diagnostics 不再只依赖 checker unit test 作为命名 owner。
- 每个 payload 的 code、message、hint、span line/column 都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-15 强化 seq clock/reset/duplicate diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0301`、`RVL0305`、`RVL0306` 和 `RVL0307` 增加命名 CLI JSON
  span/hint test。
- 不新增 fixtures 或 golden，不修改 seq checker 语义。
- 同步 diagnostics coverage matrix。

验收：

- bad clock type、duplicate same-block assignment、multi-block assignment 和 bad
  reset type diagnostics 不再只依赖 checker unit test 作为命名 owner。
- 每个 payload 的 code、message、hint、span line/column 都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P2-16 增加 diagnostics coverage matrix consistency test（已完成）

范围：

- 增加 Python unittest，检查 `docs/diagnostics_coverage_zh.md` 中显式列出的
  fixture/golden 路径存在。
- 检查显式 golden payload 的 diagnostic code 与矩阵 code 一致。
- 检查显式 golden payload 已注册到 CLI golden table。
- 不解析 wildcard 汇总行，不新增 Makefile target。

验收：

- `uv run python -m unittest discover -s tests/python` 覆盖该一致性检查。
- diagnostics matrix 的维护规则说明自动检查边界。

验证：

```bash
uv run python -m unittest discover -s tests/python
make validate
```

### P2-17 展开 diagnostics matrix wildcard golden entries（已完成）

范围：

- 将 `RVL0610` 和 `RVL0620` 的 wildcard golden 描述展开为显式 golden 路径。
- 不新增 fixtures/goldens，不改变 diagnostics 行为。
- 让 diagnostics coverage matrix consistency test 覆盖这些多 fixture 行。

验收：

- `tests/python/test_diagnostics_coverage_matrix.py` 能验证展开后的 golden 路径
  存在、code 匹配并已注册到 CLI golden table。

验证：

```bash
uv run python -m unittest discover -s tests/python
```

### P2-18 校验 diagnostics matrix 与 prompt contract taxonomy 一致性（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，检查矩阵中的 diagnostic
  code 已记录在 `prompts/diagnostics_json_contract.md` 的 code taxonomy 或 range。
- 不改变 prompt contract 文本含义，不新增 diagnostics code。
- 不新增 Makefile target。

验收：

- 新增或删除矩阵 code 时，如果 prompt contract 未同步，Python unittest 会失败。
- tests docs 和 matrix 维护规则说明该检查。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P2-19 校验 diagnostics matrix 中的 CLI owner test 名称（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，检查 owner 栏中反引号标出的
  CLI diagnostics test function 真实存在于 `diagnostics_json.rs`。
- 只校验显式 function owner，不强制自动解析 `parser unit tests` 或
  `checker unit test` 这类泛化说明。
- 同步 matrix 维护规则和 tests docs。

验收：

- 如果 matrix 中 backticked owner function 拼错或被重命名，Python unittest 会失败。
- 不新增项目命令入口。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P2-20 具体化 diagnostics matrix 中的多 fixture CLI owner（已完成）

范围：

- 将 `RVL0605` advanced target owner、`RVL0610` overflow owner、`RVL0616`
  boolean operand owner 和 `RVL0620` assignment mismatch owner 改为显式 CLI
  test function 名。
- 不改变 fixtures/goldens，不改变 diagnostics 行为。
- 让 owner-name consistency test 覆盖这些多 fixture 行。

验收：

- `tests/python/test_diagnostics_coverage_matrix.py` 能验证新增 owner function
  names 存在。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P2-21 校验 diagnostics matrix non-error payload rows（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，解析 `Non-Error Payloads`
  表。
- 校验 non-error fixture/golden 路径存在，golden 已注册到 CLI golden table。
- 校验 non-error golden payload 为 `ok: true`、`phase: check` 且 diagnostics
  为空。
- 同步 matrix 维护规则和 tests docs。

验收：

- `check_counter.json` 和 `check_ready_valid_pass.json` 等 ok payload 行受
  consistency test 保护。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P2-22 固定化 checker code taxonomy smoke test（已完成）

范围：

- 将 `checker_json_covers_current_code_taxonomy` 从 inline temporary
  RavelHDL source 改为复用 `examples/invalid/` 固定 fixtures。
- 删除 CLI diagnostics test 中的临时 `.rvl` 文件写入 helper。
- 不新增 fixtures/goldens，不改变 diagnostics 行为。

验收：

- taxonomy smoke test 覆盖当前 checker code range，但输入来源和
  diagnostics matrix/golden assets 对齐。
- `crates/ravel-cli/tests/diagnostics_json.rs` 不再包含临时 RavelHDL fixture
  写入 helper。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json
```

### P2-23 校验 checker taxonomy smoke 与 coverage matrix 一致（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，解析
  `checker_json_covers_current_code_taxonomy` 的 fixture/code table。
- 校验 taxonomy smoke 覆盖 Checker Diagnostics 矩阵中的 code 集合，且没有矩阵外
  checker code。
- 校验 taxonomy smoke 只引用已签入的 `examples/invalid/` fixed fixtures。

验收：

- 新增 checker diagnostic code 时，如果只更新矩阵而忘记 taxonomy smoke，Python
  consistency test 会失败。
- taxonomy smoke 不会退回 inline temporary source 或未签入输入。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P2-24 要求 diagnostics matrix 每行有可机检 owner（已完成）

范围：

- 为 ready/valid ok payload 增加命名 CLI JSON owner test。
- 扩展 diagnostics coverage matrix Python unittest，要求 diagnostics rows 和
  non-error rows 至少包含一个反引号标出的 CLI test function。
- 更新 non-error payload matrix owner；`golden table` 只保留为补充说明。
- 不修改 compiler 行为，不新增 golden。

验收：

- 新增 matrix row 时，如果只有泛化 owner 描述，Python consistency test 会失败。
- `examples/ready_valid_pass.rvl` 的 ok `check --json` payload 有直接空
  diagnostics 断言。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
```

### P2-25 校验 check golden payload 全部登记到 diagnostics matrix（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，扫描
  `tests/golden/check_*.json`。
- 校验每个已签入 check golden payload 都出现在 diagnostics matrix 或
  non-error payload table。
- 不修改 compiler 行为，不新增 golden。

验收：

- 新增 `tests/golden/check_*.json` 后，如果忘记更新 diagnostics coverage
  matrix，Python consistency test 会失败。
- matrix 维护规则明确 check golden 需要登记。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P2-26 校验 diagnostics matrix fixture/golden pair 注册（已完成）

范围：

- 扩展 diagnostics coverage matrix Python unittest，解析
  `check_json_matches_golden_payloads` 中的 `(fixture, golden)` table。
- 校验 diagnostics matrix 和 non-error table 中显式写出的 fixture/golden pair
  均已成对注册到 CLI golden table。
- 对多 fixture row 要求 fixture 和 golden 数量一致，按顺序一一对应。
- 不修改 compiler 行为，不新增 golden。

验收：

- 如果 matrix 中 fixture/golden 路径各自存在但配对错误，Python consistency
  test 会失败。
- matrix 维护规则明确多 fixture row 的一一对应约束。

验证：

```bash
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
git diff --check
```

### P2-27 锁定 current gate `check --json` ok payload goldens（已完成）

范围：

- 为 `examples/saturating_add.rvl`、`examples/ready_valid_fire.rvl`、
  `examples/ready_valid_when.rvl`、`examples/seq_when_else.rvl`、
  `examples/seq_when_else_memory.rvl`、`examples/seq_else_if.rvl`、`examples/nested_seq_when.rvl`、`examples/deep_nested_seq_when.rvl`、
  `examples/nested_sync_memory.rvl`、
  `examples/guarded_sync_memory.rvl` 和
  `examples/single_port_mem.rvl` 增加 `check --json` ok golden。
- 在 `crates/ravel-cli/tests/diagnostics_json.rs` 中登记这些 fixture/golden pair。
- 在 diagnostics coverage matrix 的 Non-Error Payloads 表中登记对应 owner。
- 不修改 checker 行为，不把 advanced examples 加入 pass gate。

验收：

- current limited gates 的 `check --json` empty diagnostics contract 有固定
  golden。
- coverage matrix consistency test 会阻止新增 `check_*.json` 后忘记登记。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-cli --test diagnostics_json
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix
uv run python -m unittest discover -s tests/python
git diff --check
```

### P2-28 覆盖 `else if` condition diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_else_if_condition.rvl`，覆盖 `else if` 条件不是
  `bool` 或 one-bit signal 的错误路径。
- 新增 `tests/golden/check_bad_seq_else_if_condition.json`，锁定 `RVL0310`
  diagnostics JSON payload 和 `else if` 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、diagnostics
  coverage matrix 和 prompt contract。
- 不修改 parser/checker 语义；该切片只补齐刚毕业的 `else if` sugar 错误路径。

验收：

- `RVL0310` 同时覆盖 ordinary `when` 和 canonicalized `else if` condition。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json bad_seq_when_condition_json_preserves_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

### P2-29 覆盖 malformed `else if` parse diagnostics（已完成）

范围：

- 新增 `examples/invalid/unsupported_seq_else_if_missing_condition.rvl`，覆盖
  `else if { ... }` 缺少 condition 的 malformed sequential else form。
- 新增 `tests/golden/check_unsupported_seq_else_if_missing_condition_parse_error.json`，
  锁定 `RVL0006` parse-phase diagnostics JSON payload 和 source span。
- 扩展 parser unit test、CLI diagnostics JSON table、`RVL0006` owner test 和
  diagnostics coverage matrix。
- 不修改 parser 行为；合法 `else if cond { ... }` 仍是 current support，malformed
  forms 继续走 `RVL0006`。

验收：

- `RVL0006` 同时覆盖 dangling `else` 和 malformed `else if` fixture。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo test -p ravel-parser unsupported_seq_else_if
cargo test -p ravel-cli --test diagnostics_json unsupported_seq_control_blocks_report_parse_diagnostics
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

### P2-30 收敛 same-line malformed `else if` diagnostics（已完成）

范围：

- 修正 `} else if { ... }` 缺少 condition 时的 parser diagnostic，使其使用
  `RVL0006`，而不是泛化 `RVL0002` bad-line diagnostic。
- 新增 `examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl`
  和对应 `check_*.json` parse error golden。
- 扩展 parser unit test、CLI diagnostics JSON table、`RVL0006` owner test 和
  diagnostics coverage matrix。
- 不改变合法 same-line `} else if cond { ... }` 支持，也不扩大 control-flow 语义。

验收：

- 分行 malformed `else if {` 和 same-line malformed `} else if {` 都走
  repairable `RVL0006`。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo test -p ravel-parser unsupported_seq_closing_else_if
cargo test -p ravel-cli --test diagnostics_json unsupported_seq_control_blocks_report_parse_diagnostics
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list
git diff --check
```

### P2-31 覆盖 match-branch `when` condition diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_when_condition.rvl`，覆盖 minimal
  enum-state `match` branch 内 `when` 条件不是 `bool` 或 one-bit signal 的错误路径。
- 新增 `tests/golden/check_bad_seq_match_when_condition.json`，锁定 `RVL0310`
  diagnostics JSON payload 和 branch-local `when` 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、diagnostics
  coverage matrix 和 tests README。
- 不修改 parser/checker 语义；该切片只补齐已支持 match branch guard 的错误路径。

验收：

- `RVL0310` 同时覆盖 ordinary `when`、canonicalized `else if` 和
  match-branch `when` condition。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json bad_seq_when_condition_json_preserves_span_and_hint
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-32 覆盖 guarded match branch memory enable diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_guarded_memory_enable.rvl`，覆盖 minimal
  enum-state `match` branch 内 guarded sync memory write enable 不是 `bool` 或
  one-bit signal 的错误路径。
- 新增 `tests/golden/check_bad_seq_match_guarded_memory_enable.json`，锁定
  `RVL0805` diagnostics JSON payload 和 nested memory write 行 span。
- 扩展 diagnostics JSON CLI owner test、diagnostics coverage matrix、tests README
  和 `FILE_LIST.json`。
- 不修改 memory semantics；该切片只补齐已支持 guarded match branch memory
  operation 的错误路径。

验收：

- `RVL0805` 同时覆盖 flat sync memory write enable 和 guarded match branch memory
  write enable。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-33 覆盖 guarded match branch memory address diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_guarded_memory_address.rvl`，覆盖 minimal
  enum-state `match` branch 内 guarded sync memory read/write 地址位宽不足的错误路径。
- 新增 `tests/golden/check_bad_seq_match_guarded_memory_address.json`，锁定
  `RVL0803` diagnostics JSON payload 和 nested memory read/write 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、checker unit test、
  diagnostics coverage matrix、tests README 和 `FILE_LIST.json`。
- 不修改 memory semantics；该切片只补齐已支持 guarded match branch memory
  operation 的地址错误路径。

验收：

- `RVL0803` 同时覆盖 flat sync memory address 和 guarded match branch memory
  address。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-check reports_seq_match_guarded_branch_memory_address_error
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-34 修正 guarded match branch memory read-target diagnostics（已完成）

范围：

- 修正 checker，使 minimal enum-state `match` branch 内的 sync memory read target
  kind 检查复用 flat seq 的 `RVL0806` non-reg / undeclared target policy。
- 新增 `examples/invalid/bad_seq_match_guarded_memory_read_target.rvl`，覆盖
  guarded match branch 内 `read ram[addr] -> output` 不能静默通过。
- 新增 `tests/golden/check_bad_seq_match_guarded_memory_read_target.json`，锁定
  `RVL0806` diagnostics JSON payload 和 nested memory read 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、checker unit test、
  diagnostics coverage matrix、tests README 和 `FILE_LIST.json`。
- 不新增 memory syntax 或 scheduling semantics；该切片只让已有 read target
  diagnostic policy 在 match branch 内一致生效。

验收：

- `RVL0806` 同时覆盖 flat sync memory read target 和 guarded match branch memory
  read target。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-check reports_seq_match_guarded_branch_memory_read_target_error
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-35 覆盖 guarded match branch unknown memory diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_guarded_memory_unknown.rvl`，覆盖 minimal
  enum-state `match` branch 内 guarded sync memory write target 未声明的错误路径。
- 新增 `tests/golden/check_bad_seq_match_guarded_memory_unknown.json`，锁定
  `RVL0802` diagnostics JSON payload 和 nested memory write 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、checker unit test、
  diagnostics coverage matrix、tests README 和 `FILE_LIST.json`。
- 不新增 memory syntax；该切片只补齐已支持 guarded match branch memory operation
  的 unknown target diagnostics。

验收：

- `RVL0802` 同时覆盖 flat sync memory unknown target 和 guarded match branch
  memory unknown target。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-check reports_seq_match_guarded_branch_unknown_memory_error
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-36 覆盖 guarded match branch memory write-data diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_guarded_memory_write_data.rvl`，覆盖
  minimal enum-state `match` branch 内 guarded sync memory write data 类型不匹配的错误路径。
- 新增 `tests/golden/check_bad_seq_match_guarded_memory_write_data.json`，锁定
  `RVL0804` diagnostics JSON payload 和 nested memory write 行 span。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、checker unit test、
  diagnostics coverage matrix、tests README 和 `FILE_LIST.json`。
- 不新增 memory syntax；该切片只补齐已支持 guarded match branch memory operation
  的 write-data diagnostics。

验收：

- `RVL0804` 同时覆盖 flat sync memory write data、direct match branch memory
  write data 和 guarded match branch memory write data。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-check reports_seq_match_guarded_branch_memory_write_data_error
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

### P2-37 覆盖 guarded match branch duplicate memory operation diagnostics（已完成）

范围：

- 新增 `examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl`，覆盖
  minimal enum-state `match` branch 内同一个 guarded block 对同一 sync memory 重复写入的错误路径。
- 新增 `tests/golden/check_bad_seq_match_guarded_duplicate_memory_write.json`，锁定
  `RVL0807` diagnostics JSON payload、当前写入行 span 和 previous-write hint。
- 扩展 diagnostics JSON CLI owner test、checker code taxonomy、checker unit test、
  diagnostics coverage matrix、tests README 和 `FILE_LIST.json`。
- 不新增 scheduling semantics；该切片只补齐已支持 guarded match branch memory
  operation 的 duplicate-owner diagnostics。

验收：

- `RVL0807` 同时覆盖 flat sync memory duplicate operation、direct match branch
  duplicate operation 和 guarded match branch duplicate operation。
- 新增 fixture/golden 被 `FILE_LIST.json` 和 diagnostics matrix consistency tests
  覆盖。

验证：

```bash
cargo fmt --all --check
cargo test -p ravel-check reports_seq_match_guarded_branch_duplicate_memory_write_error
cargo test -p ravel-cli --test diagnostics_json sync_memory_operation_diagnostics_json_preserve_spans_and_hints
cargo test -p ravel-cli --test diagnostics_json check_json_matches_golden_payloads
uv run python -m unittest tests.python.test_diagnostics_coverage_matrix tests.python.test_file_list tests.python.test_readme_status
git diff --check
```

## Phase 3：SystemVerilog Emitter Hardening

### P3-01 覆盖 `emit-sv -o` CLI 行为（已完成）

范围：

- 为 `cargo run -p ravel-cli -- emit-sv examples/counter.rvl -o <tmp>` 增加 CLI integration test。
- 验证输出文件内容与 `tests/golden/counter.sv` 一致。

验收：

- stdout 模式和 `-o` 文件模式都被测试覆盖。
- 测试使用临时目录，不写入 repo build artifacts。

验证：

```bash
cargo test -p ravel-cli --test cli
make validate
```

### P3-02 覆盖 invalid input 阻止 SV emission（已完成）

范围：

- 为 missing drive 或 bad reg assignment 增加 `emit-sv` 失败测试。
- 验证 stderr 包含结构化 diagnostic text 的关键字段。

验收：

- checker error 不会生成 SystemVerilog。
- CLI exit status 为失败。

验证：

```bash
cargo test -p ravel-cli --test cli
make validate
```

### P3-03 决定 limited `wire` / `comb` / `assert` emitter contract（已完成）

范围：

- 基于 P1-01 的状态决策：`wire` / `comb` 是 limited seed surface，`assert` 是 parseable-property SVA lowering skeleton。
- 为 `wire` / `comb` 增加对应 SV golden，并明确 RHS raw string 不代表宽度或函数 lowering。
- 为 `assert` SVA lowering 增加 golden 或 CLI fixture，并明确它不是 synthesizable/formal gate。

验收：

- `assert` limited SVA 输出不被宣传为 formal proof flow。
- `comb` / `wire` 的 golden test 不暗示表达式宽度检查。
- `tests/golden/limited_wire_comb_assert.sv` 锁定 wire declaration、`always_comb` 和 limited assertion lowering 的当前输出契约。

验证：

```bash
cargo test -p ravel-emit-sv
cargo test -p ravel-cli --test cli
make validate
```

### P3-04 锁定 limited `comb` diagnostics goldens（已完成）

范围：

- 为 limited `comb` assignment target diagnostics `RVL0401`-`RVL0405` 增加
  per-code invalid fixtures 和 CLI JSON golden。
- 不修改 `comb` checker 语义，不引入完整 RHS 类型/位宽检查，也不扩大
  `wire` / `comb` / `assert` 的 limited seed surface。

验收：

- `tests/golden/` 对 `RVL0401`-`RVL0405` 均有 representative CLI JSON payload。
- `crates/ravel-cli/tests/diagnostics_json.rs` 通过相对路径比对这些 payload。
- tests docs 同步当前 limited `comb` diagnostics coverage。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P3-05 强化 limited `comb` diagnostics span/hint tests（已完成）

范围：

- 为 `RVL0401`-`RVL0405` 增加命名 CLI JSON span/hint test。
- 不新增 fixtures 或 golden，不修改 `comb` checker 语义，也不扩大 limited
  `wire` / `comb` / `assert` seed surface。
- 同步 diagnostics coverage matrix 和 tests docs。

验收：

- `RVL0401`-`RVL0405` 不再只依赖 checker taxonomy test 作为命名 owner。
- 每个 limited `comb` target error 的 code、message、hint、span line/column
  都有直接断言。

验证：

```bash
cargo test -p ravel-cli --test diagnostics_json
make validate
```

### P3-06 校验 emitter crate current-gate golden 覆盖（已完成）

范围：

- 扩展 `examples/status.json` Python unittest，从 current gate 状态派生
  `ravel-emit-sv` crate golden 覆盖检查。
- 校验每个 `phase0_mvp_gate` / `limited_current_gate` example 都被
  `crates/ravel-emit-sv/src/lib.rs` 的 crate-local golden test 引用。
- 校验 advanced design targets 不被 emitter crate 当作 pass-gate fixture。
- 不修改 emitter 行为、examples 或 golden payload。

验收：

- 新增 current gate 时，如果只补 CLI `emit-sv` golden test、但漏掉
  `ravel-emit-sv` crate-local golden test，Python unittest 会失败。
- advanced examples 仍不能进入 emitter pass gate。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
git diff --check
```

### P3-07 校验 checked-in SV golden inventory（已完成）

范围：

- 扩展 `examples/status.json` Python unittest，扫描 `tests/golden/*.sv`。
- 校验每个 checked-in SV golden 至少被 CLI 或 `ravel-emit-sv` Rust golden test
  引用。
- 校验每个 checked-in SV golden 在 `tests/README.md` 中有明确路径说明。
- 不修改 SystemVerilog emitter 行为或 golden payload。

验收：

- 新增 SV golden 后，如果没有对应 Rust test 引用或测试文档说明，Python
  unittest 会失败。
- counter 和 single-port memory 的 SV golden 路径在 tests docs 中明确可见。

验证：

```bash
uv run python -m unittest tests.python.test_example_status
git diff --check
```

### P3-08 覆盖 `emit-sv --output` parse-error 不写文件（已完成）

范围：

- 为 advanced target parse error 增加 CLI integration test：
  `emit-sv examples/ready_valid_pipeline.rvl --output <tmp>`。
- 验证命令失败、stdout 为空、stderr 保留 parse diagnostic 关键字段，且目标
  `.sv` 文件没有被创建。
- 不修改 parser、checker、emitter 或 advanced example 状态。

验收：

- `emit-sv --output` 的 checker-error 和 parse-error 文件安全路径均有测试。
- advanced target 仍作为 unsupported parse diagnostic 覆盖，不进入 emit pass gate。

验证：

```bash
cargo test -p ravel-cli --test cli emit_sv_parse_error_fails_without_writing_output_file
git diff --check
```

## Parking Lot：Phase 4+

Phase 4+ 和 Phase 6 readiness 的下一批 issue-sized tasks 已拆到
`docs/phase4_backlog_zh.md`；剩余 advanced protocol / memory / arbiter-scale
FSM targets 已拆到 `docs/phase8_protocol_memory_backlog_zh.md`。
`examples/ready_valid_pass.rvl`、
`examples/ready_valid_fire.rvl`、`examples/ready_valid_when.rvl`、
`examples/seq_when_else.rvl`、`examples/seq_else_if.rvl`、`examples/nested_seq_when.rvl`、
`examples/deep_nested_seq_when.rvl`、
`examples/seq_when_else_memory.rvl`、
`examples/nested_sync_memory.rvl`、
`examples/fsm_memory_guarded.rvl`、
`examples/single_port_mem.rvl` 和
`examples/guarded_sync_memory.rvl`
已经是 limited gates；以下仍是后续 advanced targets：

- ready/valid pipeline / FIFO / registered backpressure scheduling；
- advanced `match` / enum-state control-flow follow-up 已拆到
  `docs/phase7_control_flow_backlog_zh.md`，但 arbiter-scale forms 仍是 unsupported design targets；
- memory accumulator、memory method-call surface、ready-valid memory integration；
- pipeline/QoR hints；
- Verilator/Yosys gates；
- CIRCT/MLIR backend。
- real model client integration。
