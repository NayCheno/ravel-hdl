# 风险与开放问题

## 风险 1：语言只是 Verilog 换皮

规避：必须让语义改变，而不是只改语法。核心语义包括显式 state、显式 drive、显式 protocol、显式 pipeline、property、QoR intent、traceability 和强静态检查。

## 风险 2：新语言几乎没有预训练语料

规避：不要声称“LLM 天然更容易生成 RavelHDL”。论文和 benchmark 必须把 RavelHDL 当作 cold-start target，控制 example budget、prompt budget、constrained decoding 和 repair budget；把问题表述为低熵语法、compiler feedback 和短修复路径是否能抵消预训练语料劣势。

## 风险 3：语言太像 IR，人类不愿意读

规避：保留 surface syntax；提供 formatter；核心语法接近 Rust/SystemVerilog 混合风格，而不是 JSON/YAML。

## 风险 4：Rust 工程成本过高

规避：第一阶段 parser 不追求完美；先实现 line-based/minimal parser；等语法稳定再切换 chumsky/pest/lalrpop。

## 风险 5：MLIR/CIRCT 集成过早拖慢项目

规避：第一阶段 emit SystemVerilog；第二阶段 emit textual MLIR；第三阶段再考虑 binding/bridge。

## 风险 6：QoR 提升难归因

规避：实验必须控制模型、prompt、温度、修复轮数、工具链、target。QoR 相关主张只用 area、Fmax、latency、throughput、resource binding target satisfaction 等数据表达，不把“性能会更好”写成先验结论。

## 风险 7：验证制品和 traceability 被过早宣传

规避：当前 `assert` 已有可解析属性的 SVA lowering 实现（不支持的语法降级保留注释），trace map 已在 ravel-ir 实现库级 API，但 SVA/monitor/coverage 和 trace map 的 CLI 暴露和 golden tests 仍待后续补齐。

## 风险 8：LLM 可能倾向生成不支持的语法糖

规避：canonical profile prompt 必须明确；编译器错误必须给出 machine-readable repair hint；formatter 可把 surface syntax 降到 core syntax。

## 开放问题

1. 类型系统要不要默认禁止隐式截断？
2. reset 是否必须强制，还是允许 `reset none`？
3. `ready_valid` 是否应该展开为命名端口，还是保留 interface-like 形式？
4. pipeline stage 是否应该有 SSA 风格变量？
5. QoR hint 是语义约束、optimization preference，还是 benchmark target？
6. 形式验证属性应使用 `assert` 语法、`property` block，还是两者共存？
7. `IntentId` 和 trace map 应由 parser 分配、IR pass 分配，还是 lowering pass 分配？→ 已在 ravel-ir canonicalization 中分配，以 IntentId 为 key 构建 TraceMap。
8. design-space exploration 的 tunable parameter 是否属于源语言，还是属于外部 experiment harness？
