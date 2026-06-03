use ravel_ast::*;
use ravel_diagnostics::Diagnostic;
use ravel_span::Span;
use thiserror::Error;

#[derive(Clone, Debug, Error)]
pub enum ParseError {
    #[error("expected `module Name {{` at line {line}")]
    ExpectedModule { line: usize },
    #[error("could not parse line {line}: {text}")]
    BadLine { line: usize, text: String },
    #[error("unterminated seq block")]
    UnterminatedSeq,
    #[error("unterminated module")]
    UnterminatedModule,
}

impl ParseError {
    pub fn to_diagnostic(&self, file: &str) -> Diagnostic {
        match self {
            ParseError::ExpectedModule { line } => diagnostic_with_hint(
                "RVL0001",
                "expected `module Name {` before any module items",
                Some(Span::line(file, *line)),
                "Start the file with `module Name {`.",
            ),
            ParseError::BadLine { line, text } => diagnostic_with_hint(
                "RVL0002",
                format!("could not parse line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Use the Phase 0 module/port/reg/seq/drive subset.",
            ),
            ParseError::UnterminatedSeq => diagnostic_with_hint(
                "RVL0003",
                "unterminated seq block",
                None,
                "Close the current `seq` block with `}`.",
            ),
            ParseError::UnterminatedModule => diagnostic_with_hint(
                "RVL0004",
                "unterminated module",
                None,
                "Close the module with `}`.",
            ),
        }
    }
}

fn diagnostic_with_hint(
    code: impl Into<String>,
    message: impl Into<String>,
    span: Option<Span>,
    hint: impl Into<String>,
) -> Diagnostic {
    let mut diagnostic = Diagnostic::error(code, message, span);
    diagnostic.with_hint(hint);
    diagnostic
}

pub fn parse_module(src: &str, file: &str) -> Result<Module, ParseError> {
    let mut module: Option<Module> = None;
    let mut current_seq: Option<SeqBlock> = None;
    let mut current_comb: Option<CombBlock> = None;
    let mut module_closed = false;

    for (idx, raw_line) in src.lines().enumerate() {
        let line_no = idx + 1;
        let line = strip_comment(raw_line).trim().to_string();
        if line.is_empty() {
            continue;
        }

        if module.is_none() {
            if let Some(name) = parse_module_header(&line) {
                module = Some(Module::new(name, Span::line(file, line_no)));
                continue;
            }
            return Err(ParseError::ExpectedModule { line: line_no });
        }

        if line == "}" {
            if let Some(seq) = current_seq.take() {
                module.as_mut().unwrap().seqs.push(seq);
                continue;
            }
            if let Some(comb) = current_comb.take() {
                module.as_mut().unwrap().combs.push(comb);
                continue;
            }
            module_closed = true;
            continue;
        }

        if let Some(seq) = current_seq.as_mut() {
            let assign = parse_seq_assign(&line, file, line_no)?;
            seq.assigns.push(assign);
            continue;
        }

        if let Some(comb) = current_comb.as_mut() {
            let assign = parse_comb_assign(&line, file, line_no)?;
            comb.assigns.push(assign);
            continue;
        }

        let m = module.as_mut().unwrap();
        if let Some(port) = parse_port(&line, file, line_no)? {
            m.ports.push(port);
        } else if let Some(reg) = parse_reg(&line, file, line_no)? {
            m.regs.push(reg);
        } else if let Some(wire) = parse_wire(&line, file, line_no)? {
            m.wires.push(wire);
        } else if let Some(drive) = parse_drive(&line, file, line_no)? {
            m.drives.push(drive);
        } else if let Some(assertion) = parse_assert(&line, file, line_no)? {
            m.assertions.push(assertion);
        } else if let Some((clock, reset)) = parse_seq_header(&line) {
            current_seq = Some(SeqBlock {
                clock,
                reset,
                assigns: Vec::new(),
                span: Span::line(file, line_no),
            });
        } else if line == "comb {" {
            current_comb = Some(CombBlock {
                assigns: Vec::new(),
                span: Span::line(file, line_no),
            });
        } else {
            return Err(ParseError::BadLine {
                line: line_no,
                text: line,
            });
        }
    }

    if current_seq.is_some() {
        return Err(ParseError::UnterminatedSeq);
    }
    if !module_closed {
        return Err(ParseError::UnterminatedModule);
    }
    Ok(module.expect("module was checked above"))
}

fn strip_comment(line: &str) -> &str {
    line.split_once("//")
        .map(|(before, _)| before)
        .unwrap_or(line)
}

fn parse_module_header(line: &str) -> Option<String> {
    let rest = line.strip_prefix("module ")?;
    let name = rest.strip_suffix(" {")?.trim();
    if is_ident(name) {
        Some(name.to_string())
    } else {
        None
    }
}

fn parse_port(line: &str, file: &str, line_no: usize) -> Result<Option<Port>, ParseError> {
    let (direction, rest) = if let Some(rest) = line.strip_prefix("input ") {
        (Direction::Input, rest)
    } else if let Some(rest) = line.strip_prefix("output ") {
        (Direction::Output, rest)
    } else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (name, ty) = rest.split_once(':').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let name = name.trim();
    if !is_ident(name) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    Ok(Some(Port {
        name: name.to_string(),
        direction,
        ty: Type::parse(ty),
        span: Span::line(file, line_no),
    }))
}

fn parse_reg(line: &str, file: &str, line_no: usize) -> Result<Option<Reg>, ParseError> {
    let Some(rest) = line.strip_prefix("reg ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (name, after_name) = rest.split_once(':').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (ty, reset) = after_name
        .split_once(" reset ")
        .ok_or_else(|| ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        })?;
    let name = name.trim();
    if !is_ident(name) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    Ok(Some(Reg {
        name: name.to_string(),
        ty: Type::parse(ty),
        reset: reset.trim().to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_wire(line: &str, file: &str, line_no: usize) -> Result<Option<Wire>, ParseError> {
    let Some(rest) = line.strip_prefix("wire ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (name, ty) = rest.split_once(':').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let name = name.trim();
    if !is_ident(name) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    Ok(Some(Wire {
        name: name.to_string(),
        ty: Type::parse(ty),
        span: Span::line(file, line_no),
    }))
}

fn parse_drive(line: &str, file: &str, line_no: usize) -> Result<Option<Drive>, ParseError> {
    let Some(rest) = line.strip_prefix("drive ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (lhs, rhs) = rest.split_once('=').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    Ok(Some(Drive {
        lhs: lhs.trim().to_string(),
        rhs: rhs.trim().to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_assert(line: &str, file: &str, line_no: usize) -> Result<Option<Assertion>, ParseError> {
    let Some(rest) = line.strip_prefix("assert ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    Ok(Some(Assertion {
        property: rest.trim().to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_seq_header(line: &str) -> Option<(String, String)> {
    let rest = line.strip_prefix("seq on rising(")?;
    let (clock, rest) = rest.split_once(") reset ")?;
    let reset = rest.strip_suffix(" {")?;
    Some((clock.trim().to_string(), reset.trim().to_string()))
}

fn parse_seq_assign(line: &str, file: &str, line_no: usize) -> Result<SeqAssign, ParseError> {
    let rest = line.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (lhs, rhs) = rest.split_once(":=").ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    Ok(SeqAssign {
        lhs: lhs.trim().to_string(),
        rhs: rhs.trim().to_string(),
        span: Span::line(file, line_no),
    })
}

fn parse_comb_assign(line: &str, file: &str, line_no: usize) -> Result<CombAssign, ParseError> {
    let rest = line.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (lhs, rhs) = rest.split_once('=').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    Ok(CombAssign {
        lhs: lhs.trim().to_string(),
        rhs: rhs.trim().to_string(),
        span: Span::line(file, line_no),
    })
}

fn is_ident(s: &str) -> bool {
    let mut chars = s.chars();
    matches!(chars.next(), Some(c) if c.is_ascii_alphabetic() || c == '_')
        && chars.all(|c| c.is_ascii_alphanumeric() || c == '_')
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_counter_mvp_subset() {
        let module = parse_module(
            include_str!("../../../examples/counter.rvl"),
            "examples/counter.rvl",
        )
        .expect("counter example should parse");

        assert_eq!(module.name, "Counter");
        assert_eq!(module.ports.len(), 4);
        assert_eq!(module.regs.len(), 1);
        assert_eq!(module.seqs.len(), 1);
        assert_eq!(module.drives.len(), 1);

        assert_eq!(module.ports[0].name, "clk");
        assert_eq!(module.ports[0].direction, Direction::Input);
        assert_eq!(module.ports[0].ty, Type::Clock);
        assert_eq!(module.ports[3].name, "value");
        assert_eq!(module.ports[3].direction, Direction::Output);
        assert_eq!(module.ports[3].ty, Type::UInt(8));

        assert_eq!(module.regs[0].name, "count");
        assert_eq!(module.regs[0].ty, Type::UInt(8));
        assert_eq!(module.regs[0].reset, "0");

        let seq = &module.seqs[0];
        assert_eq!(seq.clock, "clk");
        assert_eq!(seq.reset, "rst");
        assert_eq!(seq.assigns.len(), 1);
        assert_eq!(seq.assigns[0].lhs, "count");
        assert_eq!(seq.assigns[0].rhs, "en ? count + 1 : count");

        assert_eq!(module.drives[0].lhs, "value");
        assert_eq!(module.drives[0].rhs, "count");
    }

    #[test]
    fn reports_bad_line_for_unsupported_stream_syntax() {
        let err = parse_module(
            include_str!("../../../examples/ready_valid_pipeline.rvl"),
            "examples/ready_valid_pipeline.rvl",
        )
        .expect_err("advanced stream syntax is not in the Phase 0 parser");

        match err {
            ParseError::BadLine { line, text } => {
                assert_eq!(line, 6);
                assert_eq!(text, "stream in: input ready_valid<u32>;");
            }
            other => panic!("expected BadLine, got {other:?}"),
        }
    }

    #[test]
    fn parses_limited_wire_comb_seq_and_assert_skeleton() {
        let module = parse_module(
            "module Skeleton {\n  input clk: clock;\n  input rst: reset;\n  input a: u8;\n  output y: u8;\n\n  wire tmp: u8;\n  reg acc: i9 reset -1;\n\n  comb {\n    tmp = a;\n  }\n\n  seq on rising(clk) reset rst {\n    acc := tmp;\n  }\n\n  assert never tmp == 9'h1ff;\n  drive y = tmp;\n}\n",
            "skeleton.rvl",
        )
        .expect("limited skeleton source should parse");

        assert_eq!(module.name, "Skeleton");
        assert_eq!(module.ports.len(), 4);
        assert_eq!(module.wires.len(), 1);
        assert_eq!(module.regs.len(), 1);
        assert_eq!(module.combs.len(), 1);
        assert_eq!(module.seqs.len(), 1);
        assert_eq!(module.assertions.len(), 1);
        assert_eq!(module.drives.len(), 1);

        assert_eq!(module.wires[0].name, "tmp");
        assert_eq!(module.wires[0].ty, Type::UInt(8));
        assert_eq!(module.regs[0].name, "acc");
        assert_eq!(module.regs[0].ty, Type::Int(9));
        assert_eq!(module.regs[0].reset, "-1");

        let comb = &module.combs[0];
        assert_eq!(comb.assigns.len(), 1);
        assert_eq!(comb.assigns[0].lhs, "tmp");
        assert_eq!(comb.assigns[0].rhs, "a");

        let seq = &module.seqs[0];
        assert_eq!(seq.clock, "clk");
        assert_eq!(seq.reset, "rst");
        assert_eq!(seq.assigns.len(), 1);
        assert_eq!(seq.assigns[0].lhs, "acc");
        assert_eq!(seq.assigns[0].rhs, "tmp");

        assert_eq!(module.assertions[0].property, "never tmp == 9'h1ff");
        assert_eq!(module.drives[0].lhs, "y");
        assert_eq!(module.drives[0].rhs, "tmp");
    }

    #[test]
    fn reports_expected_module_after_leading_comment() {
        let err = parse_module("// generated by a model\ninput a: bit;\n", "bad.rvl")
            .expect_err("module header should be required before items");

        match err {
            ParseError::ExpectedModule { line } => assert_eq!(line, 2),
            other => panic!("expected ExpectedModule, got {other:?}"),
        }
    }

    #[test]
    fn reports_unterminated_module_after_seq_close() {
        let err = parse_module(
            "module BrokenSeq {\n  input clk: clock;\n  input rst: reset;\n  reg r: u1 reset 0;\n  seq on rising(clk) reset rst {\n    r := r;\n}\n",
            "broken_seq.rvl",
        )
        .expect_err("module should require its own closing brace after seq closes");

        assert!(matches!(err, ParseError::UnterminatedModule));
    }

    #[test]
    fn reports_unterminated_seq_at_eof() {
        let err = parse_module(
            "module BrokenSeq {\n  input clk: clock;\n  input rst: reset;\n  reg r: u1 reset 0;\n  seq on rising(clk) reset rst {\n    r := r;\n",
            "broken_seq.rvl",
        )
        .expect_err("open seq block should be reported before module termination");

        assert!(matches!(err, ParseError::UnterminatedSeq));
    }

    #[test]
    fn maps_parse_error_kinds_to_repairable_diagnostics() {
        let cases = [
            (
                ParseError::ExpectedModule { line: 2 },
                "RVL0001",
                "expected `module Name {` before any module items",
                Some(2),
            ),
            (
                ParseError::BadLine {
                    line: 6,
                    text: "stream in: input ready_valid<u32>;".to_string(),
                },
                "RVL0002",
                "could not parse line 6: stream in: input ready_valid<u32>;",
                Some(6),
            ),
            (
                ParseError::UnterminatedSeq,
                "RVL0003",
                "unterminated seq block",
                None,
            ),
            (
                ParseError::UnterminatedModule,
                "RVL0004",
                "unterminated module",
                None,
            ),
        ];

        for (err, expected_code, expected_message, expected_line) in cases {
            let diagnostic = err.to_diagnostic("example.rvl");

            assert_eq!(diagnostic.code, expected_code);
            assert_eq!(diagnostic.message, expected_message);
            assert_eq!(
                diagnostic.span.as_ref().map(|span| span.line),
                expected_line
            );
            assert!(
                diagnostic
                    .hint
                    .as_deref()
                    .is_some_and(|hint| !hint.is_empty()),
                "{expected_code} should include a repair hint"
            );
        }
    }

    #[test]
    fn maps_bad_line_parse_error_to_subset_hint() {
        let diagnostic = ParseError::BadLine {
            line: 6,
            text: "stream in: input ready_valid<u32>;".to_string(),
        }
        .to_diagnostic("examples/ready_valid_pipeline.rvl");

        assert_eq!(
            diagnostic.hint.as_deref(),
            Some("Use the Phase 0 module/port/reg/seq/drive subset.")
        );
        assert_eq!(
            diagnostic.span.expect("BadLine should include a span").line,
            6
        );
    }
}
