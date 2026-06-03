use ravel_ast::*;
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
