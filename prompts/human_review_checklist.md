# Human Review Checklist

For each generated RavelHDL module, review:

- Are all ports declared with expected direction and width?
- Are all registers explicitly declared with reset?
- Does every output have exactly one `drive`?
- Are register updates only inside `seq`?
- Are combinational expressions width-safe?
- Are handshake semantics explicit and plausible?
- Are latency and pipeline claims consistent?
- Are memory ports and read latencies explicit?
- Are assertions present for safety properties?
- Would the generated SystemVerilog be acceptable for simulation/synthesis?
