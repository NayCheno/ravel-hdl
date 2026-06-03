# 风险与开放问题

## 风险 1：语言只是 Verilog 换皮

规避：必须让语义改变，而不是只改语法。核心语义包括显式 state、显式 drive、显式 protocol、显式 pipeline、强静态检查。

## 风险 2：语言太像 IR，人类不愿意读

规避：保留 surface syntax；提供 formatter；核心语法接近 Rust/SystemVerilog 混合风格，而不是 JSON/YAML。

## 风险 3：Rust 工程成本过高

规避：第一阶段 parser 不追求完美；先实现 line-based/minimal parser；等语法稳定再切换 chumsky/pest/lalrpop。

## 风险 4：MLIR/CIRCT 集成过早拖慢项目

规避：第一阶段 emit SystemVerilog；第二阶段 emit textual MLIR；第三阶段再考虑 binding/bridge。

## 风险 5：性能提升难归因

规避：实验必须控制模型、prompt、温度、修复轮数、工具链、target。

## 风险 6：LLM 可能倾向生成不支持的语法糖

规避：core profile prompt 必须明确；编译器错误必须给出 machine-readable repair hint；formatter 可把 surface syntax 降到 core syntax。

## 开放问题

1. 类型系统要不要默认禁止隐式截断？
2. reset 是否必须强制，还是允许 `reset none`？
3. `ready_valid` 是否应该展开为命名端口，还是保留 interface-like 形式？
4. pipeline stage 是否应该有 SSA 风格变量？
5. QoR hint 是语义约束，还是 optimization preference？
6. 是否需要形式验证属性作为一等语法？
