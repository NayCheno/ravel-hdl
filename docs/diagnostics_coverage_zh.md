# RavelHDL Diagnostics Coverage Matrix

本文档记录当前 CLI JSON diagnostics 的代表性覆盖关系：diagnostic code、
触发 fixture、golden payload 和 owning test。它是维护索引，不是语言能力
清单；当前支持能力仍以 `docs/project_status_zh.md`、`PROJECT_MANIFEST.json`
和测试结果为准。

除非另有说明，所有 golden payload 都由
`crates/ravel-cli/tests/diagnostics_json.rs::check_json_matches_golden_payloads`
通过相对路径比对。更细的 span/hint 断言放在同一 test file 的命名测试中。
`tests/python/test_diagnostics_coverage_matrix.py` 会检查本矩阵中显式写出的
fixture/golden 路径存在、显式 golden payload 的 diagnostic code 与矩阵一致，
确认这些 fixture/golden pair 已成对注册到 CLI golden test 覆盖，并确认矩阵中的
diagnostic code 已记录在 `prompts/diagnostics_json_contract.md`。本矩阵 owner 栏中反引号标出的
CLI diagnostics test function 也会被检查为真实存在，并且每一行至少需要一个
可机检的 owner function。Non-error payload rows 同样会检查路径、CLI golden
test 覆盖和 ok/empty diagnostics payload shape。所有已签入的
`tests/golden/check_*.json` payload 也必须登记在本矩阵中。
Checker taxonomy smoke test 也会被检查为覆盖本矩阵的 checker code 集合，并且
只使用已签入的 `examples/invalid/` fixtures。
已签入 `check_*.json` 的 payload phase 也会和矩阵分组交叉校验：`phase:
parse` / `RVL000x` payload 必须登记在 Parser Diagnostics；`phase: check`
错误 payload 必须登记在 Checker Diagnostics；`ok: true` payload 必须登记在
Non-Error Payloads。同一个 `tests/golden/check_*.json` 只能登记在一个矩阵
分组中。

## 维护规则

- 新增或修改 diagnostic code 时，同步 parser/checker owning tests。
- 用户可见 JSON payload 变化时，同步 `examples/invalid/` fixture、
  `tests/golden/check_*.json` 和 `check_json_matches_golden_payloads`。
- 本矩阵中同一 row 的 fixture 和 golden payload 按顺序一一对应；新增多
  fixture 行时必须保持数量一致，并在 CLI golden test 覆盖中成对注册。
- 新增 `tests/golden/check_*.json` 时，同步本矩阵；未登记的 check golden 会让
  consistency test 失败。
- 更新本矩阵时，优先写出具体 fixture/golden 路径；只有多 fixture 汇总行才使用
  `check_*` wildcard 说明。
- 改变 code taxonomy 时，同步 `prompts/diagnostics_json_contract.md`。
- 新增矩阵 code 时，确保 prompt contract taxonomy 覆盖该 code 或对应 range。
- owner 栏使用反引号写 CLI test function 时，必须写真实函数名。
- 每个 diagnostics 和 non-error matrix row 至少保留一个反引号标出的 CLI
  owner test function；`check_json_matches_golden_payloads` 只能作为补充说明。
- Non-error payload rows 也需要保持 fixture/golden 路径和 CLI golden test 覆盖同步。
- Parser / Checker / Non-Error 分组必须与 payload 的 `phase`、`ok` 和首个
  diagnostic code 保持一致。
- 同一个 `tests/golden/check_*.json` payload 只能登记在 Parser / Checker /
  Non-Error 中的一个分组。
- `checker_json_covers_current_code_taxonomy` 需要与 Checker Diagnostics code
  集合同步，并复用固定 invalid fixtures。
- advanced examples 的 parse/check goldens 只表示当前 unsupported behavior，
  不表示对应高级功能已经支持。
- 只为稳定工作流增加 fixture；不要把临时调试输入固化为项目接口。

## Parser Diagnostics

| Code | Meaning | Representative fixture | Golden payload | Additional owning tests |
| --- | --- | --- | --- | --- |
| `RVL0001` | source does not start with `module Name {` | `examples/invalid/expected_module.rvl` | `tests/golden/check_expected_module_parse_error.json` | `expected_module_json_reports_parse_phase_diagnostic` |
| `RVL0002` | unrecognized or malformed source line | `examples/invalid/bad_line.rvl` | `tests/golden/check_bad_line_parse_error.json` | `check_json_matches_golden_payloads` |
| `RVL0003` | unterminated `seq` block | `examples/invalid/unterminated_seq.rvl` | `tests/golden/check_unterminated_seq_parse_error.json` | `unterminated_seq_json_reports_parse_phase_diagnostic` |
| `RVL0004` | unterminated `module` block | `examples/invalid/unterminated_module.rvl` | `tests/golden/check_unterminated_module_parse_error.json` | `unterminated_module_json_reports_parse_phase_diagnostic` |
| `RVL0005` | pipeline/stage scheduling block is unsupported | `examples/invalid/unsupported_pipeline_block.rvl` | `tests/golden/check_unsupported_pipeline_block_parse_error.json` | `unsupported_pipeline_block_reports_parse_diagnostic`; `check_json_matches_golden_payloads` |
| `RVL0006` | dangling or malformed sequential `else` form | `examples/invalid/unsupported_seq_when_else.rvl`; `examples/invalid/unsupported_seq_else_if_missing_condition.rvl`; `examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl` | `tests/golden/check_unsupported_seq_when_else_parse_error.json`; `tests/golden/check_unsupported_seq_else_if_missing_condition_parse_error.json`; `tests/golden/check_unsupported_seq_closing_else_if_missing_condition_parse_error.json` | `unsupported_seq_control_blocks_report_parse_diagnostics` |
| `RVL0007` | malformed or unsupported sequential `match` syntax | `examples/invalid/unsupported_seq_match.rvl`; `examples/invalid/unsupported_seq_match_missing_brace.rvl` | `tests/golden/check_unsupported_seq_match_parse_error.json`; `tests/golden/check_unsupported_seq_match_missing_brace_parse_error.json` | `unsupported_seq_control_blocks_report_parse_diagnostics` |
| `RVL0008` | top-level enum declarations are unsupported | `examples/invalid/unsupported_enum_decl.rvl` | `tests/golden/check_unsupported_enum_decl_parse_error.json` | `unsupported_future_state_syntax_reports_parse_diagnostics` |
| `RVL0009` | unterminated enum block | `examples/invalid/unterminated_enum_decl.rvl` | `tests/golden/check_unterminated_enum_decl_parse_error.json` | `unterminated_enum_json_reports_parse_phase_diagnostic` |
| `RVL0010` | statement-level memory method-call syntax is unsupported outside `.write(addr, data)` sugar | `examples/invalid/unsupported_memory_method_statement.rvl` | `tests/golden/check_unsupported_memory_method_statement_parse_error.json` | `unsupported_memory_method_statement_reports_parse_diagnostic` |
| `RVL0011` | parameter constant expression is unsupported, including forward, unknown, overflow, divide-by-zero, bad width, and self/circular references | `examples/invalid/forward_param_reference.rvl`; `examples/invalid/circular_param_reference.rvl`; `examples/invalid/unknown_param_memory_depth.rvl`; `examples/invalid/param_expression_overflow.rvl`; `examples/invalid/param_divide_by_zero.rvl`; `examples/invalid/param_bad_vector_width.rvl` | `tests/golden/check_forward_param_reference_parse_error.json`; `tests/golden/check_circular_param_reference_parse_error.json`; `tests/golden/check_unknown_param_memory_depth_parse_error.json`; `tests/golden/check_param_expression_overflow_parse_error.json`; `tests/golden/check_param_divide_by_zero_parse_error.json`; `tests/golden/check_param_bad_vector_width_parse_error.json` | `forward_param_reference_json_reports_parse_phase_diagnostic`; `circular_param_reference_json_reports_parse_phase_diagnostic`; `unknown_param_memory_depth_json_reports_parse_phase_diagnostic`; `param_expression_overflow_json_reports_parse_phase_diagnostic`; `param_divide_by_zero_json_reports_parse_phase_diagnostic`; `param_bad_vector_width_json_reports_parse_phase_diagnostic` |
| `RVL0012` | reserved `property` block syntax is unsupported outside current immediate / clocked assertion statements | `examples/invalid/unsupported_property_block.rvl` | `tests/golden/check_unsupported_property_block_parse_error.json` | `check_json_matches_golden_payloads` |
| `RVL0013` | reserved `qor` block syntax is unsupported until QoR lowering and synthesis feedback are implemented | `examples/invalid/unsupported_qor_block.rvl` | `tests/golden/check_unsupported_qor_block_parse_error.json` | `check_json_matches_golden_payloads` |
| `RVL0014` | reserved `stage` block syntax is unsupported outside future pipeline scheduling | `examples/invalid/unsupported_stage_block.rvl` | `tests/golden/check_unsupported_stage_block_parse_error.json` | `check_json_matches_golden_payloads` |
| `RVL0015` | reserved `tune` block syntax is unsupported outside future QoR directives | `examples/invalid/unsupported_tune_block.rvl` | `tests/golden/check_unsupported_tune_block_parse_error.json` | `check_json_matches_golden_payloads` |

## Checker Diagnostics

| Code | Meaning | Representative fixture | Golden payload | Additional owning tests |
| --- | --- | --- | --- | --- |
| `RVL0101` | duplicate declaration | `examples/invalid/duplicate_symbol.rvl`; `examples/invalid/duplicate_enum_decl.rvl`; `examples/invalid/duplicate_enum_variant.rvl` | `tests/golden/check_duplicate_symbol.json`; `tests/golden/check_duplicate_enum_decl.json`; `tests/golden/check_duplicate_enum_variant.json` | `duplicate_symbol_json_preserves_source_span_and_hint`; `enum_declaration_diagnostics_json_preserve_spans_and_hints`; checker duplicate-symbol and enum declaration unit tests |
| `RVL0102` | register reset value is empty | `examples/invalid/empty_reset.rvl` | `tests/golden/check_empty_reset.json` | `empty_reset_json_preserves_source_span_and_hint` |
| `RVL0103` | register uses unknown enum type | `examples/invalid/unknown_enum_reg_type.rvl` | `tests/golden/check_unknown_enum_reg_type.json` | `enum_declaration_diagnostics_json_preserve_spans_and_hints`; checker enum declaration unit tests |
| `RVL0104` | enum register reset value is not a declared variant | `examples/invalid/bad_enum_reset_variant.rvl` | `tests/golden/check_bad_enum_reset_variant.json` | `enum_declaration_diagnostics_json_preserve_spans_and_hints`; checker enum declaration unit tests |
| `RVL0105` | enum register assignment value is not a declared variant or same enum-typed signal | `examples/invalid/bad_enum_assignment_variant.rvl`; `examples/invalid/unsupported_seq_match_bad_enum_assignment.rvl` | `tests/golden/check_bad_enum_assignment_variant.json`; `tests/golden/check_unsupported_seq_match_bad_enum_assignment.json` | `enum_declaration_diagnostics_json_preserve_spans_and_hints`; checker enum assignment and match branch assignment unit tests |
| `RVL0201` | output is not driven | `examples/invalid/missing_drive.rvl` | `tests/golden/check_missing_drive.json` | `missing_drive_json_uses_spanless_diagnostic_shape` |
| `RVL0202` | module-scope `drive` targets an input | `examples/invalid/drive_input.rvl` | `tests/golden/check_drive_input.json` | `drive_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0203` | module-scope target is driven more than once | `examples/invalid/duplicate_drive.rvl` | `tests/golden/check_duplicate_drive.json` | `drive_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0204` | module-scope `drive` targets a register or read-only parameter | `examples/invalid/drive_register.rvl`; `examples/invalid/drive_param.rvl` | `tests/golden/check_drive_register.json`; `tests/golden/check_drive_param.json` | `drive_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0205` | module-scope `drive` target is undeclared | `examples/invalid/drive_undeclared.rvl` | `tests/golden/check_drive_undeclared.json` | `drive_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0301` | sequential clock is not `clock` | `examples/invalid/bad_clock_type.rvl` | `tests/golden/check_bad_clock_type.json` | `seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints`; checker clock/reset unit test |
| `RVL0302` | sequential clock is undeclared | `examples/invalid/missing_clock.rvl` | `tests/golden/check_missing_clock.json` | `seq_missing_symbol_diagnostics_json_preserve_spans_and_hints` |
| `RVL0303` | `seq` assignment target is not a register or is a read-only parameter | `examples/invalid/bad_reg_assignment.rvl`; `examples/invalid/seq_param_assignment.rvl` | `tests/golden/check_bad_reg_assignment.json`; `tests/golden/check_seq_param_assignment.json` | `bad_reg_assignment_json_preserves_source_span` |
| `RVL0304` | `seq` assignment target is undeclared | `examples/invalid/seq_undeclared_target.rvl` | `tests/golden/check_seq_undeclared_target.json` | `seq_missing_symbol_diagnostics_json_preserve_spans_and_hints` |
| `RVL0305` | duplicate assignment in one `seq` block | `examples/invalid/duplicate_seq_assignment.rvl`; `examples/invalid/seq_when_else_duplicate_assignment.rvl`; `examples/invalid/nested_seq_when_duplicate_assignment.rvl`; `examples/invalid/unsupported_seq_match_duplicate_assignment.rvl` | `tests/golden/check_duplicate_seq_assignment.json`; `tests/golden/check_seq_when_else_duplicate_assignment.json`; `tests/golden/check_nested_seq_when_duplicate_assignment.json`; `tests/golden/check_unsupported_seq_match_duplicate_assignment.json` | `seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints`; `seq_match_semantic_diagnostics_json_preserve_spans_and_hints`; checker duplicate-seq and match branch owner unit tests |
| `RVL0306` | register assigned in multiple `seq` blocks | `examples/invalid/multi_seq_assignment.rvl` | `tests/golden/check_multi_seq_assignment.json` | `seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints`; checker duplicate-seq unit test |
| `RVL0307` | sequential reset is not `reset` | `examples/invalid/bad_reset_type.rvl` | `tests/golden/check_bad_reset_type.json` | `seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints`; checker clock/reset unit test |
| `RVL0308` | sequential reset is undeclared | `examples/invalid/missing_reset.rvl` | `tests/golden/check_missing_reset.json` | `seq_missing_symbol_diagnostics_json_preserve_spans_and_hints` |
| `RVL0309` | module uses more than one `seq` clock/reset domain | `examples/invalid/bad_clock_domain.rvl` | `tests/golden/check_bad_clock_domain.json` | `seq_clock_reset_and_duplicate_diagnostics_json_preserve_spans_and_hints`; checker clock/reset unit test |
| `RVL0310` | sequential `when` / `else if` / match-branch `when` condition is not bool or one-bit | `examples/invalid/bad_seq_when_condition.rvl`; `examples/invalid/bad_seq_else_if_condition.rvl`; `examples/invalid/bad_seq_match_when_condition.rvl` | `tests/golden/check_bad_seq_when_condition.json`; `tests/golden/check_bad_seq_else_if_condition.json`; `tests/golden/check_bad_seq_match_when_condition.json` | `bad_seq_when_condition_json_preserves_span_and_hint` |
| `RVL0311` | sequential `match` subject is not a declared enum register | `examples/invalid/unsupported_seq_match_bad_subject.rvl` | `tests/golden/check_unsupported_seq_match_bad_subject.json` | `seq_match_semantic_diagnostics_json_preserve_spans_and_hints`; checker match subject/label unit test |
| `RVL0312` | sequential `match` case label is not a variant of the subject enum | `examples/invalid/unsupported_seq_match_unknown_label.rvl` | `tests/golden/check_unsupported_seq_match_unknown_label.json` | `seq_match_semantic_diagnostics_json_preserve_spans_and_hints`; checker match subject/label unit test |
| `RVL0313` | sequential `match` has duplicate case or default labels | `examples/invalid/unsupported_seq_match_duplicate_label.rvl` | `tests/golden/check_unsupported_seq_match_duplicate_label.json` | `seq_match_semantic_diagnostics_json_preserve_spans_and_hints`; checker match subject/label unit test |
| `RVL0314` | sequential `match` is non-exhaustive and has no default branch | `examples/invalid/unsupported_seq_match_non_exhaustive.rvl` | `tests/golden/check_unsupported_seq_match_non_exhaustive.json` | `seq_match_semantic_diagnostics_json_preserve_spans_and_hints`; checker match exhaustiveness unit test |
| `RVL0401` | `comb` assignment targets an output | `examples/invalid/comb_output_target.rvl` | `tests/golden/check_comb_output_target.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0402` | `comb` assignment targets a register or read-only parameter | `examples/invalid/comb_register_target.rvl`; `examples/invalid/comb_param_target.rvl` | `tests/golden/check_comb_register_target.json`; `tests/golden/check_comb_param_target.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0403` | `comb` assignment targets an input | `examples/invalid/comb_input_target.rvl` | `tests/golden/check_comb_input_target.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0404` | `comb` assignment target is undeclared | `examples/invalid/comb_undeclared_target.rvl` | `tests/golden/check_comb_undeclared_target.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0405` | `comb` wire target is assigned more than once | `examples/invalid/comb_duplicate_wire_target.rvl` | `tests/golden/check_comb_duplicate_wire_target.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints` |
| `RVL0406` | `comb` wire assignment directly or indirectly forms a dependency cycle | `examples/invalid/comb_self_dependency.rvl`; `examples/invalid/comb_indirect_dependency_cycle.rvl` | `tests/golden/check_comb_self_dependency.json`; `tests/golden/check_comb_indirect_dependency_cycle.json` | `comb_target_diagnostics_json_preserve_assignment_spans_and_hints`; checker comb dependency-cycle unit test |
| `RVL0407` | declared wire has no explicit driver; conservative latch / partial-driver coverage for the flat `comb` profile | `examples/invalid/comb_partial_assignment.rvl`; `examples/invalid/comb_latch_inference.rvl` | `tests/golden/check_comb_partial_assignment.json`; `tests/golden/check_comb_latch_inference.json` | `wire_driver_diagnostics_json_preserve_spans_and_hints`; checker wire driver unit test |
| `RVL0408` | declared wire has both `comb` and module-scope `drive` drivers | `examples/invalid/comb_multi_driver.rvl` | `tests/golden/check_comb_multi_driver.json` | `wire_driver_diagnostics_json_preserve_spans_and_hints`; checker wire driver unit test |
| `RVL0501` | RHS references an undeclared symbol | `examples/invalid/undeclared_rhs_symbol.rvl`; `examples/invalid/comb_undeclared_rhs_symbol.rvl`; `examples/invalid/seq_undeclared_rhs_symbol.rvl` | `tests/golden/check_undeclared_rhs_symbol.json`; `tests/golden/check_comb_undeclared_rhs_symbol.json`; `tests/golden/check_seq_undeclared_rhs_symbol.json` | `undeclared_rhs_symbol_json_preserves_assignment_span`; checker RHS reference tests |
| `RVL0601` | width helper call shape is invalid | `examples/invalid/bad_width_helper.rvl` | `tests/golden/check_bad_width_helper.json` | `bad_width_helper_json_preserves_assignment_span_and_hint` |
| `RVL0602` | width helper operand type is invalid | `examples/invalid/helper_operand_type_mismatch.rvl` | `tests/golden/check_helper_operand_type_mismatch.json` | `helper_operand_type_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0603` | unsupported non-stream RHS field access | `examples/invalid/unsupported_field_access.rvl` | `tests/golden/check_unsupported_field_access.json` | `unsupported_field_access_json_preserves_assignment_span_and_hint` |
| `RVL0604` | unsupported non-stream LHS field target | `examples/invalid/unsupported_field_target.rvl` | `tests/golden/check_unsupported_field_target.json` | `unsupported_field_target_json_preserves_assignment_span_and_hint` |
| `RVL0605` | unsupported RHS method call | `examples/invalid/unsupported_method_call.rvl` | `tests/golden/check_unsupported_method_call.json` | `unsupported_method_call_json_preserves_assignment_span_and_hint` |
| `RVL0606` | unsupported RHS call / arbitrary cast | `examples/invalid/unsupported_call.rvl` | `tests/golden/check_unsupported_call.json` | `unsupported_call_json_preserves_assignment_span_and_hint`; checker unsupported call unit test |
| `RVL0610` | integer literal does not fit known context | `examples/invalid/int_literal_overflow.rvl`; `examples/invalid/signed_int_literal_overflow.rvl`; `examples/invalid/reset_literal_overflow.rvl`; `examples/invalid/signed_reset_literal_overflow.rvl`; `examples/invalid/comparison_literal_overflow.rvl`; `examples/invalid/ternary_literal_overflow.rvl` | `tests/golden/check_int_literal_overflow.json`; `tests/golden/check_signed_int_literal_overflow.json`; `tests/golden/check_reset_literal_overflow.json`; `tests/golden/check_signed_reset_literal_overflow.json`; `tests/golden/check_comparison_literal_overflow.json`; `tests/golden/check_ternary_literal_overflow.json` | `int_literal_overflow_json_preserves_assignment_span_and_hint`; `signed_int_literal_overflow_json_preserves_assignment_span_and_hint`; `reset_literal_overflow_json_preserves_register_span_and_hint`; `signed_reset_literal_overflow_json_preserves_register_span_and_hint`; `comparison_literal_overflow_json_preserves_assignment_span_and_hint`; `ternary_literal_overflow_json_preserves_assignment_span_and_hint` |
| `RVL0611` | width helper direction is invalid | `examples/invalid/helper_width_direction_mismatch.rvl` | `tests/golden/check_helper_width_direction_mismatch.json` | `helper_width_direction_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0612` | binary arithmetic operands mismatch | `examples/invalid/binary_arithmetic_operand_mismatch.rvl` | `tests/golden/check_binary_arithmetic_operand_mismatch.json` | `binary_arithmetic_operand_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0613` | comparison operands mismatch, including enum comparison operand mismatch | `examples/invalid/comparison_operand_mismatch.rvl` | `tests/golden/check_comparison_operand_mismatch.json` | `comparison_operand_mismatch_json_preserves_assignment_span_and_hint`; checker enum comparison unit test |
| `RVL0614` | ternary condition is not bool or one-bit | `examples/invalid/ternary_condition_type_mismatch.rvl` | `tests/golden/check_ternary_condition_type_mismatch.json` | `ternary_condition_type_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0615` | ternary branches mismatch, including enum branch mismatch | `examples/invalid/ternary_branch_type_mismatch.rvl` | `tests/golden/check_ternary_branch_type_mismatch.json` | `ternary_branch_type_mismatch_json_preserves_assignment_span_and_hint`; checker enum ternary unit test |
| `RVL0616` | boolean operator operand is not bool or one-bit | `examples/invalid/boolean_unary_operand_mismatch.rvl`; `examples/invalid/boolean_binary_operand_mismatch.rvl` | `tests/golden/check_boolean_unary_operand_mismatch.json`; `tests/golden/check_boolean_binary_operand_mismatch.json` | `boolean_unary_operand_mismatch_json_preserves_assignment_span_and_hint`; `boolean_binary_operand_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0617` | bitwise operator operand is not a matching integer signal type | `examples/invalid/bitwise_operand_mismatch.rvl` | `tests/golden/check_bitwise_operand_mismatch.json` | `bitwise_operand_mismatch_json_preserves_assignment_span_and_hint`; checker bitwise operator unit test |
| `RVL0618` | shift amount is not unsigned integer-like or shifted value is not integer-like | `examples/invalid/shift_amount_type_mismatch.rvl` | `tests/golden/check_shift_amount_type_mismatch.json` | `shift_amount_type_mismatch_json_preserves_assignment_span_and_hint`; checker shift operator unit test |
| `RVL0620` | inferred assignment result does not match target | `examples/invalid/identifier_width_mismatch.rvl`; `examples/invalid/helper_result_width_mismatch.rvl`; `examples/invalid/boolean_result_assignment_mismatch.rvl` | `tests/golden/check_identifier_width_mismatch.json`; `tests/golden/check_helper_result_width_mismatch.json`; `tests/golden/check_boolean_result_assignment_mismatch.json` | `identifier_width_mismatch_json_preserves_assignment_span_and_hint`; `helper_result_width_mismatch_json_preserves_assignment_span_and_hint`; `boolean_result_assignment_mismatch_json_preserves_assignment_span_and_hint` |
| `RVL0630` | non-trivial RHS did not parse and would require raw fallback | `examples/invalid/raw_rhs_operator_fallback.rvl` | `tests/golden/check_raw_rhs_operator_fallback.json` | `raw_rhs_operator_fallback_json_preserves_assignment_span_and_hint` |
| `RVL0632` | assertion property did not parse and is rejected before emission | `examples/invalid/unsupported_assert_property.rvl` | `tests/golden/check_unsupported_assert_property.json` | `unsupported_assert_property_json_preserves_assignment_span_and_hint`; checker assertion property unit test |
| `RVL0701` | ready/valid stream field name is unknown | `examples/invalid/unknown_ready_valid_field.rvl` | `tests/golden/check_unknown_ready_valid_field.json` | `ready_valid_field_diagnostics_json_preserve_assignment_spans_and_hints`; checker ready/valid unit test |
| `RVL0702` | ready/valid stream field driven from wrong direction | `examples/invalid/ready_valid_wrong_direction_drive.rvl` | `tests/golden/check_ready_valid_wrong_direction_drive.json` | `ready_valid_field_diagnostics_json_preserve_assignment_spans_and_hints`; checker ready/valid unit test |
| `RVL0703` | module-owned ready/valid stream field is missing a drive | `examples/invalid/missing_ready_valid_drive.rvl` | `tests/golden/check_missing_ready_valid_drive.json` | `missing_ready_valid_drive_json_uses_spanless_diagnostic_shape` |
| `RVL0704` | bare ready/valid stream used where scalar field is required | `examples/invalid/bare_ready_valid_stream_rhs.rvl` | `tests/golden/check_bare_ready_valid_stream_rhs.json` | `bare_ready_valid_stream_rhs_json_preserves_assignment_span_and_hint` |
| `RVL0705` | ready/valid stream field is driven more than once | `examples/invalid/duplicate_ready_valid_drive.rvl` | `tests/golden/check_duplicate_ready_valid_drive.json` | `duplicate_ready_valid_drive_json_preserves_assignment_span_and_hint` |
| `RVL0706` | ready/valid `.fire` helper used in unsupported target/context | `examples/invalid/unsupported_ready_valid_fire.rvl` | `tests/golden/check_unsupported_ready_valid_fire.json` | `ready_valid_fire_target_json_preserves_assignment_span_and_hint` |
| `RVL0707` | registered ready/valid output field lacks an explicit self-hold branch | `examples/invalid/ready_valid_pipeline_data_not_held.rvl`; `examples/invalid/ready_valid_pipeline_valid_not_held.rvl` | `tests/golden/check_ready_valid_pipeline_data_not_held.json`; `tests/golden/check_ready_valid_pipeline_valid_not_held.json` | `ready_valid_registered_hold_json_preserves_assignment_span_and_hint`; checker ready/valid unit tests |
| `RVL0708` | ready/valid `.ready` dependency graph has a combinational cycle | `examples/invalid/ready_valid_ready_cycle.rvl` | `tests/golden/check_ready_valid_ready_cycle.json` | `ready_valid_ready_cycle_json_preserves_assignment_span_and_hint`; checker ready/valid unit test |
| `RVL0801` | sync memory declaration parameter or element type is invalid | `examples/invalid/bad_sync_memory.rvl` | `tests/golden/check_bad_sync_memory.json` | `bad_sync_memory_json_preserves_declaration_span_and_hint` |
| `RVL0802` | memory operation target is missing or not a memory | `examples/invalid/unknown_sync_memory.rvl`; `examples/invalid/bad_seq_match_guarded_memory_unknown.rvl` | `tests/golden/check_unknown_sync_memory.json`; `tests/golden/check_bad_seq_match_guarded_memory_unknown.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory and guarded match branch memory unit tests |
| `RVL0803` | sync memory address is too narrow or wrong type | `examples/invalid/sync_memory_address_too_narrow.rvl`; `examples/invalid/bad_seq_match_guarded_memory_address.rvl` | `tests/golden/check_sync_memory_address_too_narrow.json`; `tests/golden/check_bad_seq_match_guarded_memory_address.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory and guarded match branch memory unit tests |
| `RVL0804` | sync memory write data type does not match element type | `examples/invalid/sync_memory_write_data_mismatch.rvl`; `examples/invalid/unsupported_seq_match_memory_write_data_mismatch.rvl`; `examples/invalid/bad_seq_match_guarded_memory_write_data.rvl` | `tests/golden/check_sync_memory_write_data_mismatch.json`; `tests/golden/check_unsupported_seq_match_memory_write_data_mismatch.json`; `tests/golden/check_bad_seq_match_guarded_memory_write_data.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory, match branch memory, and guarded match branch memory unit tests |
| `RVL0805` | sync memory write enable is not bool or one-bit | `examples/invalid/sync_memory_write_enable_mismatch.rvl`; `examples/invalid/bad_seq_match_guarded_memory_enable.rvl` | `tests/golden/check_sync_memory_write_enable_mismatch.json`; `tests/golden/check_bad_seq_match_guarded_memory_enable.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory and guarded match branch memory unit tests |
| `RVL0806` | sync memory read target is not a matching register | `examples/invalid/sync_memory_read_target_error.rvl`; `examples/invalid/bad_seq_match_guarded_memory_read_target.rvl` | `tests/golden/check_sync_memory_read_target_error.json`; `tests/golden/check_bad_seq_match_guarded_memory_read_target.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory and guarded match branch memory unit tests |
| `RVL0807` | sync memory has duplicate read or write operation in one `seq` block | `examples/invalid/duplicate_sync_memory_operation.rvl`; `examples/invalid/unsupported_seq_match_duplicate_memory_write.rvl`; `examples/invalid/bad_seq_match_guarded_duplicate_memory_write.rvl` | `tests/golden/check_duplicate_sync_memory_operation.json`; `tests/golden/check_unsupported_seq_match_duplicate_memory_write.json`; `tests/golden/check_bad_seq_match_guarded_duplicate_memory_write.json` | `sync_memory_operation_diagnostics_json_preserve_spans_and_hints`; checker sync memory, match branch memory, and guarded match branch memory unit tests |
| `RVL0810` | fixed-depth FIFO structural policy is violated | `examples/invalid/fifo_bad_full_condition.rvl`; `examples/invalid/fifo_bad_empty_condition.rvl`; `examples/invalid/fifo_push_missing_memory_write.rvl`; `examples/invalid/fifo_pop_missing_rptr_advance.rvl` | `tests/golden/check_fifo_bad_full_condition.json`; `tests/golden/check_fifo_bad_empty_condition.json`; `tests/golden/check_fifo_push_missing_memory_write.json`; `tests/golden/check_fifo_pop_missing_rptr_advance.json` | `check_json_matches_golden_payloads`; checker FIFO structural unit tests |
| `RVL0903` | hierarchy instance is missing a required child endpoint connection | `examples/invalid/instance_missing_connection.rvl` | `tests/golden/check_instance_missing_connection.json` | `check_json_matches_golden_payloads`; checker hierarchy unit test |
| `RVL0906` | hierarchy instance connection has incompatible child/parent directions | `examples/invalid/instance_direction_mismatch.rvl` | `tests/golden/check_instance_direction_mismatch.json` | `check_json_matches_golden_payloads`; checker hierarchy unit test |
| `RVL0907` | hierarchy instance connection shape or type mismatches | `examples/invalid/instance_type_mismatch.rvl` | `tests/golden/check_instance_type_mismatch.json` | `check_json_matches_golden_payloads`; checker hierarchy unit test |
| `RVL0909` | hierarchy parameter override value is not compatible with the child parameter type | `examples/invalid/instance_param_type_mismatch.rvl` | `tests/golden/check_instance_param_type_mismatch.json` | `check_json_matches_golden_payloads`; checker hierarchy unit test |

## Non-Error Payloads

| Payload | Fixture | Golden payload | Owner |
| --- | --- | --- | --- |
| ok check payload | `examples/counter.rvl` | `tests/golden/check_counter.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid ok check payload | `examples/ready_valid_pass.rvl` | `tests/golden/check_ready_valid_pass.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| saturating-add ok check payload | `examples/saturating_add.rvl` | `tests/golden/check_saturating_add.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid `.fire` ok check payload | `examples/ready_valid_fire.rvl` | `tests/golden/check_ready_valid_fire.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid `when` ok check payload | `examples/ready_valid_when.rvl` | `tests/golden/check_ready_valid_when.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid register-slice ok check payload | `examples/ready_valid_register_slice.rvl` | `tests/golden/check_ready_valid_register_slice.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid two-slot buffer ok check payload | `examples/ready_valid_two_slot_buffer.rvl` | `tests/golden/check_ready_valid_two_slot_buffer.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| one-level `when/else` ok check payload | `examples/seq_when_else.rvl` | `tests/golden/check_seq_when_else.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| one-level `when/else` sync-memory ok check payload | `examples/seq_when_else_memory.rvl` | `tests/golden/check_seq_when_else_memory.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| sequential `else if` sugar ok check payload | `examples/seq_else_if.rvl` | `tests/golden/check_seq_else_if.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| one-level nested `when` ok check payload | `examples/nested_seq_when.rvl` | `tests/golden/check_nested_seq_when.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| recursive nested `when` ok check payload | `examples/deep_nested_seq_when.rvl` | `tests/golden/check_deep_nested_seq_when.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| nested sync-memory ok check payload | `examples/nested_sync_memory.rvl` | `tests/golden/check_nested_sync_memory.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| minimal enum-state FSM ok check payload | `examples/fsm_minimal.rvl` | `tests/golden/check_fsm_minimal.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| match branch sync-memory ok check payload | `examples/fsm_memory.rvl` | `tests/golden/check_fsm_memory.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| guarded match branch sync-memory ok check payload | `examples/fsm_memory_guarded.rvl` | `tests/golden/check_fsm_memory_guarded.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| guarded sync-memory ok check payload | `examples/guarded_sync_memory.rvl` | `tests/golden/check_guarded_sync_memory.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| single-port memory ok check payload | `examples/single_port_mem.rvl` | `tests/golden/check_single_port_mem.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| dual-port memory ok check payload | `examples/dual_port_mem.rvl` | `tests/golden/check_dual_port_mem.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| edge detection ok check payload | `examples/edge_detect.rvl` | `tests/golden/check_edge_detect.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| three-state enum FSM ok check payload | `examples/fsm_3state.rvl` | `tests/golden/check_fsm_3state.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| traffic-light counter FSM ok check payload | `examples/fsm_traffic.rvl` | `tests/golden/check_fsm_traffic.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| C3 canonical FSM arbiter ok check payload | `examples/fsm_arbiter.rvl` | `tests/golden/check_fsm_arbiter.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| pulse-stretch ok check payload | `examples/pulse_stretch.rvl` | `tests/golden/check_pulse_stretch.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| simple adder ok check payload | `examples/simple_adder.rvl` | `tests/golden/check_simple_adder.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| single-port sync-memory read ok check payload | `examples/single_port_read.rvl` | `tests/golden/check_single_port_read.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| FSM arbiter match-seed ok check payload | `examples/fsm_arbiter_match_seed.rvl` | `tests/golden/check_fsm_arbiter_match_seed.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| read method sugar ok check payload | `examples/read_method_sugar.rvl` | `tests/golden/check_read_method_sugar.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| FSM priority arbiter 2 ok check payload | `examples/fsm_priority_arbiter_2.rvl` | `tests/golden/check_fsm_priority_arbiter_2.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| FSM priority arbiter 4 ok check payload | `examples/fsm_priority_arbiter_4.rvl` | `tests/golden/check_fsm_priority_arbiter_4.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| FSM priority arbiter 8 ok check payload | `examples/fsm_priority_arbiter_8.rvl` | `tests/golden/check_fsm_priority_arbiter_8.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| FSM round-robin arbiter 2 ok check payload | `examples/fsm_round_robin_arbiter_2.rvl` | `tests/golden/check_fsm_round_robin_arbiter_2.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| Memory accumulator ok check payload | `examples/memory_accumulator.rvl` | `tests/golden/check_memory_accumulator.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| Memory accumulator seed ok check payload | `examples/memory_accumulator_seed.rvl` | `tests/golden/check_memory_accumulator_seed.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| Ready/Valid FIFO4 register seed ok check payload | `examples/ready_valid_fifo4_register_seed.rvl` | `tests/golden/check_ready_valid_fifo4_register_seed.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| sync FIFO ok check payload | `examples/sync_fifo.rvl` | `tests/golden/check_sync_fifo.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| parameterized FIFO depth ok check payload | `examples/param_fifo_depth.rvl` | `tests/golden/check_param_fifo_depth.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| ready/valid pipeline ok check payload | `examples/ready_valid_pipeline.rvl` | `tests/golden/check_ready_valid_pipeline.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| C1 two-module counter hierarchy ok check payload | `examples/two_module_counter_top.rvl` | `tests/golden/check_two_module_counter_top.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| C1 two-stage instance pipeline ok check payload | `examples/rv_pipeline_two_stage_by_instance.rvl` | `tests/golden/check_rv_pipeline_two_stage_by_instance.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| C1 FIFO stream wrapper ok check payload | `examples/fifo_wrapper.rvl` | `tests/golden/check_fifo_wrapper.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |
| C1 parameter override hierarchy ok check payload | `examples/param_instance_override.rvl` | `tests/golden/check_param_instance_override.json` | `current_gate_check_json_ok_payloads_have_empty_diagnostics`; `check_json_matches_golden_payloads` |

## Known Coverage Notes

- `RVL0501` has fixed drive-RHS, comb-RHS, and seq-RHS fixtures/goldens; keep
  all three surfaces covered before changing RHS reference diagnostics.
- `RVL0610` and `RVL0620` intentionally have multiple representative fixtures
  because one code covers several expression-context checks.
- `examples/memory_accumulator.rvl` is a limited latency-aware FSM current gate;
  expression-level `ram.read(addr)` remains covered by
  `examples/invalid/unsupported_method_call.rvl`.
