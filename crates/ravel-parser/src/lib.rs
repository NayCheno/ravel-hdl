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
    #[error("unsupported parameter constant expression at line {line}: {text}")]
    UnsupportedParamExpression { line: usize, text: String },
    #[error("circular parameter constant expression at line {line}: {text}")]
    UnsupportedParamCycle {
        line: usize,
        text: String,
        name: String,
    },
    #[error("unknown parameter reference at line {line}: {text}")]
    UnknownParamReference {
        line: usize,
        text: String,
        name: String,
    },
    #[error("parameter constant expression overflows at line {line}: {text}")]
    ParamConstOverflow { line: usize, text: String },
    #[error("invalid parameterized type width at line {line}: {text}")]
    InvalidParamWidth {
        line: usize,
        text: String,
        name: String,
        value: u32,
    },
    #[error("pipeline blocks are not supported at line {line}: {text}")]
    UnsupportedPipeline { line: usize, text: String },
    #[error("property blocks are not supported at line {line}: {text}")]
    UnsupportedProperty { line: usize, text: String },
    #[error("qor blocks are not supported at line {line}: {text}")]
    UnsupportedQor { line: usize, text: String },
    #[error("stage blocks are not supported at line {line}: {text}")]
    UnsupportedStage { line: usize, text: String },
    #[error("tune blocks are not supported at line {line}: {text}")]
    UnsupportedTune { line: usize, text: String },
    #[error("unsupported sequential `else` form at line {line}: {text}")]
    UnsupportedSeqWhenElse { line: usize, text: String },
    #[error("sequential `match` block is not supported at line {line}: {text}")]
    UnsupportedSeqMatch { line: usize, text: String },
    #[error("enum declarations are not supported at line {line}: {text}")]
    UnsupportedEnumDecl { line: usize, text: String },
    #[error("memory method-call statements are not supported at line {line}: {text}")]
    UnsupportedMemoryMethodCallStatement { line: usize, text: String },
    #[error("unterminated enum block")]
    UnterminatedEnum,
    #[error("unterminated seq block")]
    UnterminatedSeq,
    #[error("unterminated module")]
    UnterminatedModule,
}

#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum ExprParseError {
    #[error("empty expression")]
    Empty,
    #[error("unexpected token `{token}`")]
    UnexpectedToken { token: String },
    #[error("unexpected end of expression")]
    UnexpectedEof,
    #[error("trailing token `{token}`")]
    TrailingToken { token: String },
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ExprParseReport {
    pub expr: Option<Expr>,
    pub span: Span,
    pub diagnostics: Vec<ExprDiagnostic>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ExprDiagnostic {
    pub code: String,
    pub message: String,
    pub span: Span,
    pub recovery: String,
}

#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum LexError {
    #[error("unexpected character `{ch}` at line {line}, column {column}")]
    UnexpectedCharacter {
        ch: char,
        line: usize,
        column: usize,
    },
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum TokenKind {
    Keyword(String),
    Ident(String),
    Literal(String),
    Operator(String),
    Delimiter(char),
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Token {
    pub kind: TokenKind,
    pub text: String,
    pub span: Span,
}

impl Token {
    fn new(
        kind: TokenKind,
        text: &str,
        file: &str,
        start: usize,
        end: usize,
        line: usize,
        column: usize,
    ) -> Self {
        Self {
            kind,
            text: text.to_string(),
            span: Span {
                file: file.to_string(),
                start,
                end,
                line,
                column,
            },
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BlockKind {
    Module,
    Enum,
    Comb,
    Seq,
    When,
    Else,
    Match,
    MatchArm,
    Instance,
    Property,
    Qor,
    Pipeline,
    Stage,
    Tune,
    Unknown,
}

#[derive(Clone, Debug, Error, PartialEq, Eq)]
pub enum BlockParseError {
    #[error(transparent)]
    Lex(#[from] LexError),
    #[error("unexpected `}}` at line {line}, column {column}")]
    UnexpectedClose { line: usize, column: usize },
    #[error("unterminated {kind:?} block starting at line {line}, column {column}")]
    UnterminatedBlock {
        kind: BlockKind,
        line: usize,
        column: usize,
    },
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BlockTree {
    pub items: Vec<BlockItem>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum BlockItem {
    Block(BlockNode),
    Statement(StatementNode),
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BlockNode {
    pub kind: BlockKind,
    pub name: Option<String>,
    pub header: Vec<Token>,
    pub items: Vec<BlockItem>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct StatementNode {
    pub tokens: Vec<Token>,
    pub span: Span,
}

#[derive(Clone, Debug, PartialEq, Eq)]
enum ExprToken {
    Ident(String),
    Int(String),
    Symbol(&'static str),
}

impl ExprToken {
    fn text(&self) -> String {
        match self {
            ExprToken::Ident(text) | ExprToken::Int(text) => text.clone(),
            ExprToken::Symbol(text) => (*text).to_string(),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
struct SpannedExprToken {
    token: ExprToken,
    span: Span,
}

impl SpannedExprToken {
    fn text(&self) -> String {
        self.token.text()
    }
}

/// Tokenize RavelHDL source without changing the current line-oriented parser.
///
/// This is the first parser-v1 building block: it classifies keywords,
/// identifiers, literals, operators, and delimiters while preserving byte and
/// line/column spans for later recovery diagnostics.
pub fn lex_tokens(src: &str, file: &str) -> Result<Vec<Token>, LexError> {
    let bytes = src.as_bytes();
    let mut tokens = Vec::new();
    let mut i = 0;
    let mut line = 1;
    let mut column = 1;

    while i < bytes.len() {
        let c = bytes[i] as char;
        if c == '\n' {
            i += 1;
            line += 1;
            column = 1;
            continue;
        }
        if c.is_ascii_whitespace() {
            i += 1;
            column += 1;
            continue;
        }
        if c == '/' && i + 1 < bytes.len() && bytes[i + 1] as char == '/' {
            while i < bytes.len() && bytes[i] as char != '\n' {
                i += 1;
                column += 1;
            }
            continue;
        }

        let start = i;
        let start_line = line;
        let start_column = column;

        if c.is_ascii_digit() {
            i += 1;
            column += 1;
            while i < bytes.len() {
                let next = bytes[i] as char;
                if next.is_ascii_alphanumeric() || next == '_' || next == '\'' {
                    i += 1;
                    column += 1;
                } else {
                    break;
                }
            }
            let text = &src[start..i];
            tokens.push(Token::new(
                TokenKind::Literal(text.to_string()),
                text,
                file,
                start,
                i,
                start_line,
                start_column,
            ));
            continue;
        }

        if is_ident_start(c) {
            i += 1;
            column += 1;
            while i < bytes.len() && is_ident_continue(bytes[i] as char) {
                i += 1;
                column += 1;
            }
            let text = &src[start..i];
            let kind = if is_bool_literal(text) {
                TokenKind::Literal(text.to_string())
            } else if is_keyword(text) {
                TokenKind::Keyword(text.to_string())
            } else {
                TokenKind::Ident(text.to_string())
            };
            tokens.push(Token::new(
                kind,
                text,
                file,
                start,
                i,
                start_line,
                start_column,
            ));
            continue;
        }

        if let Some(op) = lex_multi_char_operator(&src[start..]) {
            i += op.len();
            column += op.len();
            tokens.push(Token::new(
                TokenKind::Operator(op.to_string()),
                op,
                file,
                start,
                i,
                start_line,
                start_column,
            ));
            continue;
        }

        if is_single_char_operator(c) {
            i += 1;
            column += 1;
            let text = &src[start..i];
            tokens.push(Token::new(
                TokenKind::Operator(text.to_string()),
                text,
                file,
                start,
                i,
                start_line,
                start_column,
            ));
            continue;
        }

        if is_delimiter(c) {
            i += 1;
            column += 1;
            let text = &src[start..i];
            tokens.push(Token::new(
                TokenKind::Delimiter(c),
                text,
                file,
                start,
                i,
                start_line,
                start_column,
            ));
            continue;
        }

        return Err(LexError::UnexpectedCharacter {
            ch: c,
            line,
            column,
        });
    }

    Ok(tokens)
}

/// Parse tokenized source into a nested block tree for the parser-v1 path.
///
/// This structural parser deliberately does not build semantic AST nodes yet.
/// It establishes block boundaries, classifications, names, and spans for the
/// grammar-driven parser while the legacy parser remains the public module AST
/// path.
pub fn parse_block_tree(src: &str, file: &str) -> Result<BlockTree, BlockParseError> {
    let tokens = lex_tokens(src, file)?;
    let mut parser = BlockParser { tokens, pos: 0 };
    Ok(BlockTree {
        items: parser.parse_items(false)?,
    })
}

/// Parse the first `module Name {` header with the Parser v1 chumsky path.
///
/// This is a deliberately narrow rollout hook: it proves the parser-combinator
/// dependency is wired and keeps legacy module AST parsing as the compatibility
/// path until block/expression parity is complete.
pub fn parse_module_header_v1(src: &str) -> Result<String, Vec<String>> {
    use chumsky::prelude::*;

    type Extra<'src> = chumsky::extra::Err<chumsky::error::Rich<'src, char>>;

    let whitespace = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_whitespace())
        .ignored();
    let line_comment = just("//")
        .then_ignore(
            any::<_, Extra<'_>>()
                .filter(|c: &char| *c != '\n')
                .repeated(),
        )
        .ignored();
    let leading_trivia = choice((whitespace, line_comment)).repeated().ignored();
    let required_ws = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_whitespace())
        .repeated()
        .at_least(1)
        .ignored();
    let optional_ws = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_whitespace())
        .repeated()
        .ignored();
    let ident_start = any::<_, Extra<'_>>().filter(|c: &char| c.is_ascii_alphabetic() || *c == '_');
    let ident_rest = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_alphanumeric() || *c == '_')
        .repeated()
        .collect::<String>();
    let ident = ident_start.then(ident_rest).map(|(first, rest)| {
        let mut name = String::new();
        name.push(first);
        name.push_str(&rest);
        name
    });

    leading_trivia
        .ignore_then(just("module"))
        .then_ignore(required_ws)
        .ignore_then(ident)
        .then_ignore(optional_ws)
        .then_ignore(just('{'))
        .then_ignore(any::<_, Extra<'_>>().repeated())
        .parse(src)
        .into_result()
        .map_err(|errors| errors.into_iter().map(|error| error.to_string()).collect())
}

struct BlockParser {
    tokens: Vec<Token>,
    pos: usize,
}

impl BlockParser {
    fn parse_items(&mut self, stop_on_close: bool) -> Result<Vec<BlockItem>, BlockParseError> {
        let mut items = Vec::new();
        while self.pos < self.tokens.len() {
            if self.is_delimiter_at(self.pos, '}') {
                if stop_on_close {
                    break;
                }
                let close = &self.tokens[self.pos];
                return Err(BlockParseError::UnexpectedClose {
                    line: close.span.line,
                    column: close.span.column,
                });
            }

            if let Some(open_idx) = self.find_block_open(self.pos) {
                items.push(BlockItem::Block(self.parse_block(open_idx)?));
            } else {
                items.push(BlockItem::Statement(self.parse_statement()));
            }
        }
        Ok(items)
    }

    fn parse_block(&mut self, open_idx: usize) -> Result<BlockNode, BlockParseError> {
        let header_start = self.pos;
        let header = self.tokens[header_start..open_idx].to_vec();
        let kind = classify_block(&header);
        let name = block_name(kind, &header);
        let start_span = header
            .first()
            .expect("block headers are non-empty because open_idx is after pos")
            .span
            .clone();

        self.pos = open_idx + 1;
        let items = self.parse_items(true)?;
        if self.pos >= self.tokens.len() {
            return Err(BlockParseError::UnterminatedBlock {
                kind,
                line: start_span.line,
                column: start_span.column,
            });
        }
        let close = self.tokens[self.pos].clone();
        self.pos += 1;

        Ok(BlockNode {
            kind,
            name,
            header,
            items,
            span: span_from_bounds(&start_span, close.span.end),
        })
    }

    fn parse_statement(&mut self) -> StatementNode {
        let start = self.pos;
        while self.pos < self.tokens.len() {
            if self.is_delimiter_at(self.pos, '}') {
                break;
            }
            self.pos += 1;
            if self.is_delimiter_at(self.pos - 1, ';') {
                break;
            }
        }
        let tokens = self.tokens[start..self.pos].to_vec();
        let first = tokens
            .first()
            .expect("statement parser is only called when a token is available");
        let last = tokens
            .last()
            .expect("statement parser is only called when a token is available");
        StatementNode {
            span: span_from_bounds(&first.span, last.span.end),
            tokens,
        }
    }

    fn find_block_open(&self, start: usize) -> Option<usize> {
        let mut paren_depth = 0usize;
        let mut bracket_depth = 0usize;
        for idx in start..self.tokens.len() {
            let token = &self.tokens[idx];
            match token.kind {
                TokenKind::Delimiter('(') => paren_depth += 1,
                TokenKind::Delimiter(')') => paren_depth = paren_depth.saturating_sub(1),
                TokenKind::Delimiter('[') => bracket_depth += 1,
                TokenKind::Delimiter(']') => bracket_depth = bracket_depth.saturating_sub(1),
                TokenKind::Delimiter(';') if paren_depth == 0 && bracket_depth == 0 => return None,
                TokenKind::Delimiter('}') if paren_depth == 0 && bracket_depth == 0 => return None,
                TokenKind::Delimiter('{') if paren_depth == 0 && bracket_depth == 0 => {
                    return (idx > start).then_some(idx);
                }
                _ => {}
            }
        }
        None
    }

    fn is_delimiter_at(&self, idx: usize, delimiter: char) -> bool {
        matches!(
            self.tokens.get(idx).map(|token| &token.kind),
            Some(TokenKind::Delimiter(ch)) if *ch == delimiter
        )
    }
}

fn classify_block(header: &[Token]) -> BlockKind {
    let Some(first) = header.first() else {
        return BlockKind::Unknown;
    };
    match first.text.as_str() {
        "module" => BlockKind::Module,
        "enum" => BlockKind::Enum,
        "comb" => BlockKind::Comb,
        "seq" => BlockKind::Seq,
        "when" => BlockKind::When,
        "else" => BlockKind::Else,
        "match" => BlockKind::Match,
        "instance" => BlockKind::Instance,
        "property" => BlockKind::Property,
        "qor" => BlockKind::Qor,
        "pipeline" => BlockKind::Pipeline,
        "stage" => BlockKind::Stage,
        "tune" => BlockKind::Tune,
        _ if header.iter().any(|token| token.text == "=>") => BlockKind::MatchArm,
        _ => BlockKind::Unknown,
    }
}

fn block_name(kind: BlockKind, header: &[Token]) -> Option<String> {
    match kind {
        BlockKind::Module
        | BlockKind::Enum
        | BlockKind::Instance
        | BlockKind::Match
        | BlockKind::Property
        | BlockKind::Stage => header.get(1).map(|token| token.text.clone()),
        BlockKind::MatchArm => header.first().map(|token| token.text.clone()),
        _ => None,
    }
}

fn span_from_bounds(start: &Span, end: usize) -> Span {
    Span {
        file: start.file.clone(),
        start: start.start,
        end,
        line: start.line,
        column: start.column,
    }
}

fn is_keyword(text: &str) -> bool {
    matches!(
        text,
        "module"
            | "input"
            | "output"
            | "stream"
            | "ready_valid"
            | "enum"
            | "param"
            | "reg"
            | "wire"
            | "memory"
            | "sync_mem"
            | "depth"
            | "read_latency"
            | "ports"
            | "instance"
            | "connect"
            | "drive"
            | "comb"
            | "seq"
            | "on"
            | "rising"
            | "reset"
            | "when"
            | "else"
            | "if"
            | "match"
            | "default"
            | "write"
            | "read"
            | "assert"
            | "never"
            | "always"
            | "property"
            | "qor"
            | "pipeline"
            | "latency"
            | "initiation"
            | "stage"
            | "tune"
            | "objective"
            | "in"
            | "bit"
            | "bool"
            | "clock"
            | "eventually"
            | "after"
            | "stable"
            | "past"
    )
}

fn is_bool_literal(text: &str) -> bool {
    matches!(text, "true" | "false")
}

fn lex_multi_char_operator(src: &str) -> Option<&'static str> {
    [
        ":=", "->", "=>", "==", "!=", "<=", ">=", "&&", "||", "<<", ">>",
    ]
    .into_iter()
    .find(|op| src.starts_with(op))
}

fn is_single_char_operator(c: char) -> bool {
    matches!(
        c,
        '=' | '+' | '-' | '*' | '/' | '%' | '!' | '~' | '&' | '|' | '^' | '<' | '>' | '?'
    )
}

fn is_delimiter(c: char) -> bool {
    matches!(c, '{' | '}' | '(' | ')' | '[' | ']' | ';' | ':' | ',' | '.')
}

struct ExprParser {
    tokens: Vec<SpannedExprToken>,
    pos: usize,
}

pub fn parse_expr(src: &str) -> Result<Expr, ExprParseError> {
    parse_expr_with_span(src, "<expr>")
        .map(|(expr, _)| expr)
        .map_err(|(err, _)| err)
}

/// Parse an expression with the Parser v1 chumsky path.
///
/// The legacy `parse_expr` entrypoint remains the public compatibility path.
/// This rollout hook uses chumsky for expression tokenization and keeps the
/// existing precedence parser as the AST lowering oracle during rollout.
pub fn parse_expr_v1(src: &str) -> Result<Expr, ExprParseError> {
    let tokens = lex_expr_v1(src, "<expr>")?;
    if tokens.is_empty() {
        return Err(ExprParseError::Empty);
    }

    let mut parser = ExprParser { tokens, pos: 0 };
    let expr = parser.parse_ternary()?;
    if let Some(token) = parser.peek() {
        return Err(ExprParseError::TrailingToken {
            token: token.text(),
        });
    }
    Ok(expr)
}

pub fn parse_expr_report(src: &str, file: &str) -> ExprParseReport {
    match parse_expr_with_span(src, file) {
        Ok((expr, span)) => ExprParseReport {
            expr: Some(expr),
            span,
            diagnostics: Vec::new(),
        },
        Err((err, span)) => ExprParseReport {
            expr: None,
            span: span.clone(),
            diagnostics: vec![expr_diagnostic(err, span)],
        },
    }
}

fn parse_expr_with_span(src: &str, file: &str) -> Result<(Expr, Span), (ExprParseError, Span)> {
    let tokens = lex_expr(src, file)?;
    if tokens.is_empty() {
        let span = Span {
            file: file.to_string(),
            start: 0,
            end: 0,
            line: 1,
            column: 1,
        };
        return Err((ExprParseError::Empty, span));
    }
    let span = expression_span(&tokens);
    let mut parser = ExprParser { tokens, pos: 0 };
    let expr = parser
        .parse_ternary()
        .map_err(|err| (err, parser.error_span().unwrap_or_else(|| span.clone())))?;
    if let Some(token) = parser.peek() {
        return Err((
            ExprParseError::TrailingToken {
                token: token.text(),
            },
            token.span.clone(),
        ));
    }
    Ok((expr, span))
}

fn lex_expr(src: &str, file: &str) -> Result<Vec<SpannedExprToken>, (ExprParseError, Span)> {
    let tokens = lex_tokens(src, file).map_err(|err| {
        let span = match err {
            LexError::UnexpectedCharacter { line, column, .. } => Span {
                file: file.to_string(),
                start: 0,
                end: 0,
                line,
                column,
            },
        };
        (
            ExprParseError::UnexpectedToken {
                token: expr_error_token_from_lex_error(&err),
            },
            span,
        )
    })?;
    tokens.into_iter().map(expr_token_from_token).collect()
}

fn lex_expr_v1(src: &str, file: &str) -> Result<Vec<SpannedExprToken>, ExprParseError> {
    use chumsky::prelude::*;

    type Extra<'src> = chumsky::extra::Err<chumsky::error::Rich<'src, char>>;

    let ident_start = any::<_, Extra<'_>>().filter(|c: &char| c.is_ascii_alphabetic() || *c == '_');
    let ident_rest = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_alphanumeric() || *c == '_')
        .repeated()
        .collect::<String>();
    let ident = ident_start.then(ident_rest).map(|(first, rest)| {
        let mut name = String::new();
        name.push(first);
        name.push_str(&rest);
        ExprToken::Ident(name)
    });
    let literal = any::<_, Extra<'_>>()
        .filter(|c: &char| c.is_ascii_digit())
        .then(
            any::<_, Extra<'_>>()
                .filter(|c: &char| c.is_ascii_alphanumeric() || *c == '_' || *c == '\'')
                .repeated()
                .collect::<String>(),
        )
        .map(|(first, rest)| {
            let mut value = String::new();
            value.push(first);
            value.push_str(&rest);
            ExprToken::Int(value)
        });
    let multi_symbol = choice((
        just("==").to(ExprToken::Symbol("==")),
        just("!=").to(ExprToken::Symbol("!=")),
        just("<=").to(ExprToken::Symbol("<=")),
        just(">=").to(ExprToken::Symbol(">=")),
        just("&&").to(ExprToken::Symbol("&&")),
        just("||").to(ExprToken::Symbol("||")),
        just("<<").to(ExprToken::Symbol("<<")),
        just(">>").to(ExprToken::Symbol(">>")),
        just(":=").to(ExprToken::Symbol(":=")),
        just("->").to(ExprToken::Symbol("->")),
        just("=>").to(ExprToken::Symbol("=>")),
    ));
    let single_symbol = any::<_, Extra<'_>>()
        .filter(|c: &char| {
            matches!(
                c,
                '!' | '~'
                    | '.'
                    | '+'
                    | '-'
                    | '*'
                    | '/'
                    | '%'
                    | '&'
                    | '|'
                    | '^'
                    | '<'
                    | '>'
                    | '?'
                    | ':'
                    | '('
                    | ')'
                    | '['
                    | ']'
                    | ','
                    | ';'
            )
        })
        .map(|c| match c {
            '!' => ExprToken::Symbol("!"),
            '~' => ExprToken::Symbol("~"),
            '.' => ExprToken::Symbol("."),
            '+' => ExprToken::Symbol("+"),
            '-' => ExprToken::Symbol("-"),
            '*' => ExprToken::Symbol("*"),
            '/' => ExprToken::Symbol("/"),
            '%' => ExprToken::Symbol("%"),
            '&' => ExprToken::Symbol("&"),
            '|' => ExprToken::Symbol("|"),
            '^' => ExprToken::Symbol("^"),
            '<' => ExprToken::Symbol("<"),
            '>' => ExprToken::Symbol(">"),
            '?' => ExprToken::Symbol("?"),
            ':' => ExprToken::Symbol(":"),
            '(' => ExprToken::Symbol("("),
            ')' => ExprToken::Symbol(")"),
            '[' => ExprToken::Symbol("["),
            ']' => ExprToken::Symbol("]"),
            ',' => ExprToken::Symbol(","),
            ';' => ExprToken::Symbol(";"),
            _ => unreachable!("single-symbol filter accepted an unsupported character"),
        });

    choice((multi_symbol, literal, ident, single_symbol))
        .padded()
        .map_with(|token, extra| {
            let span: chumsky::span::SimpleSpan<usize> = extra.span();
            SpannedExprToken {
                token,
                span: span_from_offsets(src, file, span.start(), span.end()),
            }
        })
        .repeated()
        .collect::<Vec<_>>()
        .then_ignore(end())
        .parse(src)
        .into_result()
        .map_err(|errors| {
            let token = errors
                .into_iter()
                .next()
                .map(|error| error.to_string())
                .unwrap_or_else(|| "expression".to_string());
            ExprParseError::UnexpectedToken { token }
        })
}

fn expr_token_from_token(token: Token) -> Result<SpannedExprToken, (ExprParseError, Span)> {
    let expr_token = match &token.kind {
        TokenKind::Ident(text) | TokenKind::Keyword(text) => ExprToken::Ident(text.clone()),
        TokenKind::Literal(text) if is_bool_literal(text) => ExprToken::Ident(text.clone()),
        TokenKind::Literal(text) => ExprToken::Int(text.clone()),
        TokenKind::Operator(text) => ExprToken::Symbol(expr_symbol(text).ok_or_else(|| {
            (
                ExprParseError::UnexpectedToken {
                    token: text.clone(),
                },
                token.span.clone(),
            )
        })?),
        TokenKind::Delimiter(ch) => {
            let text = ch.to_string();
            ExprToken::Symbol(expr_symbol(&text).ok_or_else(|| {
                (
                    ExprParseError::UnexpectedToken { token: text },
                    token.span.clone(),
                )
            })?)
        }
    };
    Ok(SpannedExprToken {
        token: expr_token,
        span: token.span,
    })
}

fn expr_symbol(text: &str) -> Option<&'static str> {
    match text {
        "==" => Some("=="),
        "!=" => Some("!="),
        "<=" => Some("<="),
        ">=" => Some(">="),
        "&&" => Some("&&"),
        "||" => Some("||"),
        "<<" => Some("<<"),
        ">>" => Some(">>"),
        ":=" => Some(":="),
        "->" => Some("->"),
        "=>" => Some("=>"),
        "!" => Some("!"),
        "~" => Some("~"),
        "." => Some("."),
        "+" => Some("+"),
        "-" => Some("-"),
        "*" => Some("*"),
        "/" => Some("/"),
        "%" => Some("%"),
        "&" => Some("&"),
        "|" => Some("|"),
        "^" => Some("^"),
        "<" => Some("<"),
        ">" => Some(">"),
        "?" => Some("?"),
        ":" => Some(":"),
        "(" => Some("("),
        ")" => Some(")"),
        "[" => Some("["),
        "]" => Some("]"),
        "," => Some(","),
        ";" => Some(";"),
        _ => None,
    }
}

fn expression_span(tokens: &[SpannedExprToken]) -> Span {
    let first = tokens
        .first()
        .expect("expression_span requires at least one token");
    let last = tokens
        .last()
        .expect("expression_span requires at least one token");
    span_from_bounds(&first.span, last.span.end)
}

fn span_from_offsets(src: &str, file: &str, start: usize, end: usize) -> Span {
    let mut line = 1usize;
    let mut column = 1usize;
    for (idx, ch) in src.char_indices() {
        if idx >= start {
            break;
        }
        if ch == '\n' {
            line += 1;
            column = 1;
        } else {
            column += 1;
        }
    }

    Span {
        file: file.to_string(),
        start,
        end,
        line,
        column,
    }
}

fn expr_error_token_from_lex_error(err: &LexError) -> String {
    match err {
        LexError::UnexpectedCharacter { ch, .. } => ch.to_string(),
    }
}

fn expr_diagnostic(err: ExprParseError, span: Span) -> ExprDiagnostic {
    let (code, message, recovery) = match err {
        ExprParseError::Empty => (
            "RVL_EXPR_EMPTY",
            "empty expression".to_string(),
            "Provide an expression before the statement terminator or block boundary.".to_string(),
        ),
        ExprParseError::UnexpectedToken { token } => (
            "RVL_EXPR_UNEXPECTED_TOKEN",
            format!("unexpected token `{token}` in expression"),
            "Remove the token or rewrite the expression using the supported precedence grammar."
                .to_string(),
        ),
        ExprParseError::UnexpectedEof => (
            "RVL_EXPR_UNEXPECTED_EOF",
            "unexpected end of expression".to_string(),
            "Close any open call or parenthesized expression before the statement terminator."
                .to_string(),
        ),
        ExprParseError::TrailingToken { token } => (
            "RVL_EXPR_TRAILING_TOKEN",
            format!("trailing token `{token}` after expression"),
            "Use an operator supported by the expression grammar or split the statement."
                .to_string(),
        ),
    };

    ExprDiagnostic {
        code: code.to_string(),
        message,
        span,
        recovery,
    }
}

impl ExprParser {
    fn parse_ternary(&mut self) -> Result<Expr, ExprParseError> {
        let cond = self.parse_or()?;
        if !self.take_symbol("?") {
            return Ok(cond);
        }

        let when_true = self.parse_ternary()?;
        self.expect_symbol(":")?;
        let when_false = self.parse_ternary()?;
        Ok(Expr::Ternary {
            cond: Box::new(cond),
            when_true: Box::new(when_true),
            when_false: Box::new(when_false),
        })
    }

    fn parse_or(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(Self::parse_and, &[("||", BinaryOp::Or)])
    }

    fn parse_and(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(Self::parse_bit_or, &[("&&", BinaryOp::And)])
    }

    fn parse_bit_or(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(Self::parse_bit_xor, &[("|", BinaryOp::BitOr)])
    }

    fn parse_bit_xor(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(Self::parse_bit_and, &[("^", BinaryOp::BitXor)])
    }

    fn parse_bit_and(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(Self::parse_equality, &[("&", BinaryOp::BitAnd)])
    }

    fn parse_equality(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(
            Self::parse_comparison,
            &[("==", BinaryOp::Eq), ("!=", BinaryOp::NotEq)],
        )
    }

    fn parse_comparison(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(
            Self::parse_shift,
            &[
                ("<", BinaryOp::Lt),
                ("<=", BinaryOp::Le),
                (">", BinaryOp::Gt),
                (">=", BinaryOp::Ge),
            ],
        )
    }

    fn parse_shift(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(
            Self::parse_additive,
            &[("<<", BinaryOp::Shl), (">>", BinaryOp::Shr)],
        )
    }

    fn parse_additive(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(
            Self::parse_multiplicative,
            &[("+", BinaryOp::Add), ("-", BinaryOp::Sub)],
        )
    }

    fn parse_multiplicative(&mut self) -> Result<Expr, ExprParseError> {
        self.parse_binary(
            Self::parse_unary,
            &[
                ("*", BinaryOp::Mul),
                ("/", BinaryOp::Div),
                ("%", BinaryOp::Mod),
            ],
        )
    }

    fn parse_binary(
        &mut self,
        parse_operand: fn(&mut Self) -> Result<Expr, ExprParseError>,
        ops: &[(&'static str, BinaryOp)],
    ) -> Result<Expr, ExprParseError> {
        let mut lhs = parse_operand(self)?;
        while let Some((_, op)) = ops
            .iter()
            .find(|(symbol, _)| self.check_symbol(symbol))
            .copied()
        {
            self.pos += 1;
            let rhs = parse_operand(self)?;
            lhs = Expr::Binary {
                op,
                lhs: Box::new(lhs),
                rhs: Box::new(rhs),
            };
        }
        Ok(lhs)
    }

    fn parse_unary(&mut self) -> Result<Expr, ExprParseError> {
        if self.take_symbol("!") {
            return Ok(Expr::Unary {
                op: UnaryOp::Not,
                expr: Box::new(self.parse_unary()?),
            });
        }
        if self.take_symbol("~") {
            return Ok(Expr::Unary {
                op: UnaryOp::BitNot,
                expr: Box::new(self.parse_unary()?),
            });
        }
        self.parse_postfix()
    }

    fn parse_postfix(&mut self) -> Result<Expr, ExprParseError> {
        let mut expr = self.parse_primary()?;
        while self.take_symbol(".") {
            let Some(token) = self.take() else {
                return Err(ExprParseError::UnexpectedEof);
            };
            let ExprToken::Ident(field) = token.token else {
                return Err(ExprParseError::UnexpectedToken {
                    token: token.text(),
                });
            };
            if self.take_symbol("(") {
                let args = self.parse_argument_list()?;
                expr = Expr::MethodCall {
                    receiver: Box::new(expr),
                    method: field,
                    args,
                };
            } else {
                expr = Expr::FieldAccess {
                    base: Box::new(expr),
                    field,
                };
            }
        }
        Ok(expr)
    }

    fn parse_primary(&mut self) -> Result<Expr, ExprParseError> {
        let Some(token) = self.take() else {
            return Err(ExprParseError::UnexpectedEof);
        };

        match token.token {
            ExprToken::Ident(name) if name == "true" => Ok(Expr::BoolLiteral(true)),
            ExprToken::Ident(name) if name == "false" => Ok(Expr::BoolLiteral(false)),
            ExprToken::Ident(name) => {
                if self.take_symbol("(") {
                    let args = self.parse_argument_list()?;
                    Ok(Expr::Call { callee: name, args })
                } else {
                    Ok(Expr::Ident(name))
                }
            }
            ExprToken::Int(value) => Ok(Expr::IntLiteral(value)),
            ExprToken::Symbol("(") => {
                let expr = self.parse_ternary()?;
                self.expect_symbol(")")?;
                Ok(expr)
            }
            other => Err(ExprParseError::UnexpectedToken {
                token: other.text(),
            }),
        }
    }

    fn parse_argument_list(&mut self) -> Result<Vec<Expr>, ExprParseError> {
        let mut args = Vec::new();
        if !self.check_symbol(")") {
            loop {
                args.push(self.parse_ternary()?);
                if !self.take_symbol(",") {
                    break;
                }
            }
        }
        self.expect_symbol(")")?;
        Ok(args)
    }

    fn peek(&self) -> Option<&SpannedExprToken> {
        self.tokens.get(self.pos)
    }

    fn take(&mut self) -> Option<SpannedExprToken> {
        let token = self.peek()?.clone();
        self.pos += 1;
        Some(token)
    }

    fn check_symbol(&self, expected: &str) -> bool {
        matches!(self.peek().map(|token| &token.token), Some(ExprToken::Symbol(actual)) if *actual == expected)
    }

    fn take_symbol(&mut self, expected: &str) -> bool {
        if self.check_symbol(expected) {
            self.pos += 1;
            true
        } else {
            false
        }
    }

    fn expect_symbol(&mut self, expected: &str) -> Result<(), ExprParseError> {
        if self.take_symbol(expected) {
            Ok(())
        } else if let Some(token) = self.peek() {
            Err(ExprParseError::UnexpectedToken {
                token: token.text(),
            })
        } else {
            Err(ExprParseError::UnexpectedEof)
        }
    }

    fn error_span(&self) -> Option<Span> {
        self.tokens
            .get(self.pos)
            .or_else(|| self.pos.checked_sub(1).and_then(|idx| self.tokens.get(idx)))
            .map(|token| token.span.clone())
    }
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
                "Use the current module/port/stream/reg/seq/drive subset.",
            ),
            ParseError::UnsupportedParamExpression { line, text } => diagnostic_with_hint(
                "RVL0011",
                format!(
                    "unsupported parameter constant expression at line {}: {}",
                    line, text
                ),
                Some(Span::line(file, *line)),
                "Parameter values may use decimal, 0b/0x, or sized based integer literals, earlier parameters, +, -, *, /, %, log2ceil, or clog2; forward references, negative signed literals, and division by zero are not supported.",
            ),
            ParseError::UnsupportedParamCycle { line, text, name } => diagnostic_with_hint(
                "RVL0011",
                format!(
                    "circular parameter constant expression at line {}: parameter `{}` references itself in `{}`",
                    line, name, text
                ),
                Some(Span::line(file, *line)),
                "Parameter constant expressions cannot reference themselves; split the expression into earlier acyclic parameters.",
            ),
            ParseError::UnknownParamReference { line, text, name } => diagnostic_with_hint(
                "RVL0011",
                format!(
                    "unknown parameter reference at line {}: parameter `{}` is not declared before `{}`",
                    line, name, text
                ),
                Some(Span::line(file, *line)),
                "Declare the parameter earlier in the module or replace the reference with a supported constant.",
            ),
            ParseError::ParamConstOverflow { line, text } => diagnostic_with_hint(
                "RVL0011",
                format!(
                    "parameter constant expression overflows at line {}: {}",
                    line, text
                ),
                Some(Span::line(file, *line)),
                "Keep parameter constant expressions within the current unsigned 32-bit range.",
            ),
            ParseError::InvalidParamWidth {
                line,
                text,
                name,
                value,
            } => diagnostic_with_hint(
                "RVL0011",
                format!(
                    "invalid parameterized type width at line {}: parameter `{}` has width value {} in `{}`",
                    line, name, value, text
                ),
                Some(Span::line(file, *line)),
                "Use a previously declared parameter with a positive width value.",
            ),
            ParseError::UnsupportedPipeline { line, text } => diagnostic_with_hint(
                "RVL0005",
                format!("pipeline blocks are not supported at line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Keep pipeline/stage scheduling as a design target; use explicit stream drives and seq logic in current slices.",
            ),
            ParseError::UnsupportedProperty { line, text } => diagnostic_with_hint(
                "RVL0012",
                format!("property blocks are not supported at line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Keep property blocks as a reserved syntax target; use supported immediate or clocked `assert` statements in current gates.",
            ),
            ParseError::UnsupportedQor { line, text } => diagnostic_with_hint(
                "RVL0013",
                format!("qor blocks are not supported at line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Keep QoR constraints as a reserved syntax target until synthesis feedback and QoR lowering are supported.",
            ),
            ParseError::UnsupportedStage { line, text } => diagnostic_with_hint(
                "RVL0014",
                format!("stage blocks are not supported at line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Keep stage scheduling inside the reserved pipeline surface until Parser v1 and pipeline lowering support it.",
            ),
            ParseError::UnsupportedTune { line, text } => diagnostic_with_hint(
                "RVL0015",
                format!("tune blocks are not supported at line {}: {}", line, text),
                Some(Span::line(file, *line)),
                "Keep tune directives as reserved QoR syntax until QoR constraints are checked and lowered.",
            ),
            ParseError::UnsupportedSeqWhenElse { line, text } => diagnostic_with_hint(
                "RVL0006",
                format!(
                    "unsupported sequential `else` form at line {}: {}",
                    line, text
                ),
                Some(Span::line(file, *line)),
                "Place `else { ... }` or `else if ... { ... }` immediately after a supported sequential `when` block.",
            ),
            ParseError::UnsupportedSeqMatch { line, text } => diagnostic_with_hint(
                "RVL0007",
                format!(
                    "sequential `match` block is not supported at line {}: {}",
                    line, text
                ),
                Some(Span::line(file, *line)),
                "Keep FSM and match-style control flow as design targets until parser/checker/emitter support exists.",
            ),
            ParseError::UnsupportedEnumDecl { line, text } => diagnostic_with_hint(
                "RVL0008",
                format!(
                    "enum declarations are not supported at line {}: {}",
                    line, text
                ),
                Some(Span::line(file, *line)),
                "Keep enum/state declarations as match/FSM design targets until parser/checker/emitter support exists.",
            ),
            ParseError::UnsupportedMemoryMethodCallStatement { line, text } => {
                diagnostic_with_hint(
                    "RVL0010",
                    format!(
                        "memory method-call statements are not supported at line {}: {}",
                        line, text
                    ),
                    Some(Span::line(file, *line)),
                    "Use core-style `write memory[addr] := data when enable;` or `read memory[addr] -> reg;` inside `seq`.",
                )
            }
            ParseError::UnterminatedEnum => diagnostic_with_hint(
                "RVL0009",
                "unterminated enum block",
                None,
                "Close the current `enum` block with `}`.",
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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum SeqWhenBranch {
    Then,
    Else,
}

struct SeqWhenFrame {
    when: SeqWhen,
    branch: SeqWhenBranch,
    synthetic_else: bool,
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
    parse_module_legacy(src, file)
}

pub fn parse_modules(src: &str, file: &str) -> Result<Vec<Module>, ParseError> {
    let mut modules = Vec::new();
    let mut current: Option<ModuleSourceSlice> = None;

    for (idx, raw_line) in src.lines().enumerate() {
        let line_no = idx + 1;
        let line = strip_comment(raw_line).trim().to_string();

        if current
            .as_ref()
            .is_some_and(ModuleSourceSlice::can_start_next_module)
            && parse_module_header(&line).is_some()
        {
            let slice = current.take().expect("slice was checked above");
            modules.push(parse_module_legacy(&slice.to_source(), file)?);

            let mut slice = ModuleSourceSlice::new(line_no);
            slice.push(raw_line, &line);
            current = Some(slice);
            continue;
        }

        if let Some(slice) = current.as_mut() {
            slice.push(raw_line, &line);
            continue;
        }

        if line.is_empty() {
            continue;
        }
        if parse_module_header(&line).is_some() {
            let mut slice = ModuleSourceSlice::new(line_no);
            slice.push(raw_line, &line);
            current = Some(slice);
            continue;
        }
        if let Some(error) = unsupported_enum_decl_error(&line, line_no) {
            return Err(error);
        }
        return Err(ParseError::ExpectedModule { line: line_no });
    }

    if let Some(slice) = current.take() {
        modules.push(parse_module_legacy(&slice.to_source(), file)?);
    }

    if modules.is_empty() {
        return Err(ParseError::ExpectedModule { line: 1 });
    }
    Ok(modules)
}

pub fn parse_module_legacy(src: &str, file: &str) -> Result<Module, ParseError> {
    let mut module: Option<Module> = None;
    let mut current_seq: Option<SeqBlock> = None;
    let mut current_match: Option<SeqMatch> = None;
    let mut current_match_arm: Option<SeqMatchArm> = None;
    let mut when_stack: Vec<SeqWhenFrame> = Vec::new();
    let mut pending_when: Option<SeqWhen> = None;
    let mut current_comb: Option<CombBlock> = None;
    let mut current_enum: Option<EnumDecl> = None;
    let mut current_instance: Option<ModuleInstance> = None;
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
            if let Some(error) = unsupported_enum_decl_error(&line, line_no) {
                return Err(error);
            }
            return Err(ParseError::ExpectedModule { line: line_no });
        }

        if current_enum.is_some() {
            if line == "}" {
                module
                    .as_mut()
                    .unwrap()
                    .enums
                    .push(current_enum.take().expect("current_enum checked above"));
                continue;
            }
            let variant = parse_enum_variant(&line, file, line_no)?;
            current_enum
                .as_mut()
                .expect("current_enum checked above")
                .variants
                .push(variant);
            continue;
        }

        if current_instance.is_some() {
            if line == "}" {
                module.as_mut().unwrap().instances.push(
                    current_instance
                        .take()
                        .expect("current_instance checked above"),
                );
                continue;
            }
            if let Some(param) = parse_instance_param_override(&line, file, line_no)? {
                current_instance
                    .as_mut()
                    .expect("current_instance checked above")
                    .param_overrides
                    .push(param);
                continue;
            }
            if let Some(connection) = parse_instance_connection(&line, file, line_no)? {
                current_instance
                    .as_mut()
                    .expect("current_instance checked above")
                    .connections
                    .push(connection);
                continue;
            }
            return Err(ParseError::BadLine {
                line: line_no,
                text: line,
            });
        }

        if let Some(mut when) = pending_when.take() {
            if line == "else {" {
                when.has_else = true;
                when_stack.push(SeqWhenFrame {
                    when,
                    branch: SeqWhenBranch::Else,
                    synthetic_else: false,
                });
                continue;
            }
            if let Some(condition) = parse_else_if_header(&line) {
                when.has_else = true;
                when_stack.push(SeqWhenFrame {
                    when,
                    branch: SeqWhenBranch::Else,
                    synthetic_else: true,
                });
                when_stack.push(SeqWhenFrame {
                    when: new_seq_when(condition, file, line_no),
                    branch: SeqWhenBranch::Then,
                    synthetic_else: false,
                });
                continue;
            }
            if line.starts_with("else ") {
                return Err(ParseError::UnsupportedSeqWhenElse {
                    line: line_no,
                    text: line,
                });
            }
            append_when_to_current_parent(
                &mut current_seq,
                &mut current_match_arm,
                &mut when_stack,
                when,
            );
        }

        if !when_stack.is_empty() {
            if line == "}" {
                let frame = when_stack.pop().expect("when_stack checked above");
                match frame.branch {
                    SeqWhenBranch::Then => {
                        pending_when = Some(frame.when);
                    }
                    SeqWhenBranch::Else => {
                        append_when_to_current_parent(
                            &mut current_seq,
                            &mut current_match_arm,
                            &mut when_stack,
                            frame.when,
                        );
                    }
                }
                continue;
            }
            if line == "} else {" {
                let frame = when_stack.last_mut().expect("when_stack checked above");
                match frame.branch {
                    SeqWhenBranch::Then => {
                        frame.when.has_else = true;
                        frame.branch = SeqWhenBranch::Else;
                        frame.synthetic_else = false;
                    }
                    SeqWhenBranch::Else => {
                        return Err(ParseError::UnsupportedSeqWhenElse {
                            line: line_no,
                            text: line,
                        });
                    }
                }
                continue;
            }
            if let Some(condition) = parse_closing_else_if_header(&line) {
                {
                    let frame = when_stack.last_mut().expect("when_stack checked above");
                    match frame.branch {
                        SeqWhenBranch::Then => {
                            frame.when.has_else = true;
                            frame.branch = SeqWhenBranch::Else;
                            frame.synthetic_else = true;
                        }
                        SeqWhenBranch::Else => {
                            return Err(ParseError::UnsupportedSeqWhenElse {
                                line: line_no,
                                text: line,
                            });
                        }
                    }
                }
                when_stack.push(SeqWhenFrame {
                    when: new_seq_when(condition, file, line_no),
                    branch: SeqWhenBranch::Then,
                    synthetic_else: false,
                });
                continue;
            }
            if line.starts_with("} else ") {
                return Err(ParseError::UnsupportedSeqWhenElse {
                    line: line_no,
                    text: line,
                });
            }
            if let Some(condition) = parse_when_header(&line) {
                when_stack.push(SeqWhenFrame {
                    when: new_seq_when(condition, file, line_no),
                    branch: SeqWhenBranch::Then,
                    synthetic_else: false,
                });
                continue;
            }
            if let Some(error) = unsupported_seq_control_error(&line, line_no) {
                return Err(error);
            }
            let frame = when_stack.last_mut().expect("when_stack checked above");
            match frame.branch {
                SeqWhenBranch::Then => parse_seq_statement_into(
                    &line,
                    file,
                    line_no,
                    &mut frame.when.assigns,
                    &mut frame.when.memory_writes,
                    &mut frame.when.memory_reads,
                )?,
                SeqWhenBranch::Else => parse_seq_statement_into(
                    &line,
                    file,
                    line_no,
                    &mut frame.when.else_assigns,
                    &mut frame.when.else_memory_writes,
                    &mut frame.when.else_memory_reads,
                )?,
            }
            continue;
        }

        if current_match_arm.is_some() {
            if line == "}" {
                current_match
                    .as_mut()
                    .expect("match block exists while parsing match arm")
                    .arms
                    .push(
                        current_match_arm
                            .take()
                            .expect("current_match_arm checked above"),
                    );
                continue;
            }
            if let Some(condition) = parse_when_header(&line) {
                when_stack.push(SeqWhenFrame {
                    when: new_seq_when(condition, file, line_no),
                    branch: SeqWhenBranch::Then,
                    synthetic_else: false,
                });
                continue;
            }
            if let Some(error) = unsupported_seq_control_error(&line, line_no) {
                return Err(error);
            }
            let arm = current_match_arm
                .as_mut()
                .expect("current_match_arm checked above");
            parse_seq_statement_into(
                &line,
                file,
                line_no,
                &mut arm.assigns,
                &mut arm.memory_writes,
                &mut arm.memory_reads,
            )?;
            continue;
        }

        if current_match.is_some() {
            if line == "}" {
                current_seq
                    .as_mut()
                    .expect("seq block exists while parsing match")
                    .matches
                    .push(current_match.take().expect("current_match checked above"));
                continue;
            }
            if let Some(arm) = parse_match_arm_header(&line, file, line_no)? {
                current_match_arm = Some(arm);
                continue;
            }
            return Err(ParseError::UnsupportedSeqMatch {
                line: line_no,
                text: line,
            });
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
            if let Some(condition) = parse_when_header(&line) {
                when_stack.push(SeqWhenFrame {
                    when: new_seq_when(condition, file, line_no),
                    branch: SeqWhenBranch::Then,
                    synthetic_else: false,
                });
            } else if let Some(subject) = parse_match_header(&line) {
                current_match = Some(SeqMatch {
                    subject: subject.to_string(),
                    subject_expr: parse_module_rhs_expr(subject),
                    arms: Vec::new(),
                    span: Span::line(file, line_no),
                });
            } else {
                if let Some(error) = unsupported_seq_control_error(&line, line_no) {
                    return Err(error);
                }
                parse_seq_statement_into(
                    &line,
                    file,
                    line_no,
                    &mut seq.assigns,
                    &mut seq.memory_writes,
                    &mut seq.memory_reads,
                )?;
            }
            continue;
        }

        if let Some(comb) = current_comb.as_mut() {
            let assign = parse_comb_assign(&line, file, line_no)?;
            comb.assigns.push(assign);
            continue;
        }

        let m = module.as_mut().unwrap();
        if let Some(enum_name) = parse_enum_header(&line) {
            current_enum = Some(EnumDecl {
                name: enum_name,
                variants: Vec::new(),
                span: Span::line(file, line_no),
            });
        } else if line.starts_with("enum ") {
            return Err(ParseError::BadLine {
                line: line_no,
                text: line,
            });
        } else if let Some(error) = unsupported_reserved_block_error(&line, line_no) {
            return Err(error);
        } else if let Some(param) = parse_param(&line, file, line_no, &m.params)? {
            m.params.push(param);
        } else if let Some(port) = parse_port(&line, file, line_no, &m.params)? {
            m.ports.push(port);
        } else if let Some(stream) = parse_stream(&line, file, line_no, &m.params)? {
            m.streams.push(stream);
        } else if let Some(reg) = parse_reg(&line, file, line_no, &m.params)? {
            m.regs.push(reg);
        } else if let Some(wire) = parse_wire(&line, file, line_no, &m.params)? {
            m.wires.push(wire);
        } else if let Some(memory) = parse_memory(&line, file, line_no, &m.params)? {
            m.memories.push(memory);
        } else if let Some((name, module_name)) = parse_instance_header(&line) {
            current_instance = Some(ModuleInstance {
                name: name.to_string(),
                module: module_name.to_string(),
                param_overrides: Vec::new(),
                connections: Vec::new(),
                span: Span::line(file, line_no),
            });
        } else if let Some(drive) = parse_drive(&line, file, line_no)? {
            m.drives.push(drive);
        } else if let Some(assertion) = parse_assert(&line, file, line_no)? {
            m.assertions.push(assertion);
        } else if let Some((clock, reset)) = parse_seq_header(&line) {
            current_seq = Some(SeqBlock {
                clock,
                reset,
                assigns: Vec::new(),
                memory_writes: Vec::new(),
                memory_reads: Vec::new(),
                whens: Vec::new(),
                matches: Vec::new(),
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

    if current_enum.is_some() {
        return Err(ParseError::UnterminatedEnum);
    }
    if current_instance.is_some() {
        return Err(ParseError::UnterminatedModule);
    }
    if current_seq.is_some()
        || current_match.is_some()
        || current_match_arm.is_some()
        || !when_stack.is_empty()
        || pending_when.is_some()
    {
        return Err(ParseError::UnterminatedSeq);
    }
    if !module_closed {
        return Err(ParseError::UnterminatedModule);
    }
    Ok(module.expect("module was checked above"))
}

struct ModuleSourceSlice<'a> {
    start_line: usize,
    lines: Vec<&'a str>,
    brace_depth: isize,
}

impl<'a> ModuleSourceSlice<'a> {
    fn new(start_line: usize) -> Self {
        Self {
            start_line,
            lines: Vec::new(),
            brace_depth: 0,
        }
    }

    fn push(&mut self, raw_line: &'a str, stripped_line: &str) {
        self.lines.push(raw_line);
        self.brace_depth += brace_delta(stripped_line);
    }

    fn can_start_next_module(&self) -> bool {
        self.brace_depth <= 0
    }

    fn to_source(&self) -> String {
        let mut source = "\n".repeat(self.start_line.saturating_sub(1));
        source.push_str(&self.lines.join("\n"));
        source.push('\n');
        source
    }
}

fn brace_delta(line: &str) -> isize {
    let opens = line.chars().filter(|ch| *ch == '{').count() as isize;
    let closes = line.chars().filter(|ch| *ch == '}').count() as isize;
    opens - closes
}

fn new_seq_when(condition: &str, file: &str, line_no: usize) -> SeqWhen {
    SeqWhen {
        condition: condition.to_string(),
        condition_expr: parse_module_rhs_expr(condition),
        has_else: false,
        assigns: Vec::new(),
        memory_writes: Vec::new(),
        memory_reads: Vec::new(),
        whens: Vec::new(),
        else_assigns: Vec::new(),
        else_memory_writes: Vec::new(),
        else_memory_reads: Vec::new(),
        else_whens: Vec::new(),
        span: Span::line(file, line_no),
    }
}

fn append_when_to_current_parent(
    current_seq: &mut Option<SeqBlock>,
    current_match_arm: &mut Option<SeqMatchArm>,
    when_stack: &mut Vec<SeqWhenFrame>,
    when: SeqWhen,
) {
    append_when_to_parent_slot(current_seq, current_match_arm, when_stack, when);
    close_synthetic_else_frames(current_seq, current_match_arm, when_stack);
}

fn append_when_to_parent_slot(
    current_seq: &mut Option<SeqBlock>,
    current_match_arm: &mut Option<SeqMatchArm>,
    when_stack: &mut [SeqWhenFrame],
    when: SeqWhen,
) {
    if let Some(parent) = when_stack.last_mut() {
        match parent.branch {
            SeqWhenBranch::Then => parent.when.whens.push(when),
            SeqWhenBranch::Else => parent.when.else_whens.push(when),
        }
    } else if let Some(arm) = current_match_arm.as_mut() {
        arm.whens.push(when);
    } else {
        current_seq
            .as_mut()
            .expect("seq block exists while parsing sequential when")
            .whens
            .push(when);
    }
}

fn close_synthetic_else_frames(
    current_seq: &mut Option<SeqBlock>,
    current_match_arm: &mut Option<SeqMatchArm>,
    when_stack: &mut Vec<SeqWhenFrame>,
) {
    while matches!(when_stack.last(), Some(frame) if frame.synthetic_else) {
        let frame = when_stack.pop().expect("synthetic frame checked above");
        append_when_to_parent_slot(current_seq, current_match_arm, when_stack, frame.when);
    }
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

fn parse_port(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<Port>, ParseError> {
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
    let (ty, type_param_refs) = parse_type_with_param_refs(ty, params, line, line_no)?;
    Ok(Some(Port {
        name: name.to_string(),
        direction,
        ty,
        type_param_refs,
        span: Span::line(file, line_no),
    }))
}

fn parse_stream(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<StreamPort>, ParseError> {
    let Some(rest) = line.strip_prefix("stream ") else {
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
    let name = name.trim();
    if !is_ident(name) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }

    let after_name = after_name.trim();
    let (direction, ty) = if let Some(rest) = after_name.strip_prefix("input ") {
        (Direction::Input, rest)
    } else if let Some(rest) = after_name.strip_prefix("output ") {
        (Direction::Output, rest)
    } else {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    };
    let (payload_ty, payload_type_param_refs) =
        parse_ready_valid_payload(ty, params, line, line_no)?.ok_or_else(|| {
            ParseError::BadLine {
                line: line_no,
                text: line.to_string(),
            }
        })?;

    Ok(Some(StreamPort {
        name: name.to_string(),
        direction,
        payload_ty,
        payload_type_param_refs,
        span: Span::line(file, line_no),
    }))
}

fn parse_enum_header(line: &str) -> Option<String> {
    let name = line.strip_prefix("enum ")?.strip_suffix(" {")?.trim();
    is_ident(name).then(|| name.to_string())
}

fn parse_param(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<ParamDecl>, ParseError> {
    let Some(rest) = line.strip_prefix("param ") else {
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
    let (ty, value) = after_name
        .split_once('=')
        .ok_or_else(|| ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        })?;
    let name = name.trim();
    let value = value.trim();
    if !is_ident(name) || value.is_empty() {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    let value_expr = parse_expr(value).ok();
    if value_expr
        .as_ref()
        .is_some_and(|expr| expr.identifier_refs().contains(&name))
    {
        return Err(ParseError::UnsupportedParamCycle {
            line: line_no,
            text: line.to_string(),
            name: name.to_string(),
        });
    }
    let const_value = match value_expr.as_ref() {
        Some(expr) => match eval_const_param_expr(expr, params) {
            Ok(value) => Some(value),
            Err(ConstParamEvalError::Overflow) => {
                return Err(ParseError::ParamConstOverflow {
                    line: line_no,
                    text: line.to_string(),
                });
            }
            Err(ConstParamEvalError::Unsupported) => None,
        },
        None => None,
    };
    if value_expr.is_none() || const_value.is_none() {
        return Err(ParseError::UnsupportedParamExpression {
            line: line_no,
            text: line.to_string(),
        });
    }

    Ok(Some(ParamDecl {
        name: name.to_string(),
        ty: Type::parse(ty),
        value: value.to_string(),
        value_expr,
        const_value,
        span: Span::line(file, line_no),
    }))
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum ConstParamEvalError {
    Unsupported,
    Overflow,
}

fn eval_const_param_expr(expr: &Expr, params: &[ParamDecl]) -> Result<u32, ConstParamEvalError> {
    match expr {
        Expr::IntLiteral(value) => eval_const_param_literal(value),
        Expr::Ident(name) => {
            param_const_value(name, params).ok_or(ConstParamEvalError::Unsupported)
        }
        Expr::Binary { op, lhs, rhs } => eval_const_param_binary(*op, lhs, rhs, params),
        Expr::Call { callee, args } if matches!(callee.as_str(), "log2ceil" | "clog2") => {
            let [arg] = args.as_slice() else {
                return Err(ConstParamEvalError::Unsupported);
            };
            log2ceil(eval_const_param_expr(arg, params)?).ok_or(ConstParamEvalError::Unsupported)
        }
        _ => Err(ConstParamEvalError::Unsupported),
    }
}

fn eval_const_param_literal(value: &str) -> Result<u32, ConstParamEvalError> {
    let text = value.trim();
    if text.is_empty() || text.starts_with('-') {
        return Err(ConstParamEvalError::Unsupported);
    }

    if let Some((width, rest)) = text.split_once('\'') {
        return eval_sized_const_param_literal(width, rest);
    }

    let lower = text.to_ascii_lowercase();
    let (digits, radix) = if let Some(digits) = lower.strip_prefix("0b") {
        (digits, 2)
    } else if let Some(digits) = lower.strip_prefix("0x") {
        (digits, 16)
    } else {
        (text, 10)
    };
    u32_from_const_param_digits(digits, radix)
}

fn eval_sized_const_param_literal(
    width_text: &str,
    rest: &str,
) -> Result<u32, ConstParamEvalError> {
    let width = width_text
        .parse::<u32>()
        .map_err(|_| ConstParamEvalError::Unsupported)?;
    if width == 0 || width > 128 {
        return Err(ConstParamEvalError::Unsupported);
    }

    let rest = rest.to_ascii_lowercase();
    let (rest, signed) = rest
        .strip_prefix('s')
        .map_or((rest.as_str(), false), |rest| (rest, true));
    let mut chars = rest.chars();
    let Some(base) = chars.next() else {
        return Err(ConstParamEvalError::Unsupported);
    };
    let radix = match base {
        'b' => 2,
        'd' => 10,
        'h' => 16,
        _ => return Err(ConstParamEvalError::Unsupported),
    };
    let magnitude = const_param_digits_u128(chars.as_str(), radix)?;
    if !const_param_literal_fits_width(magnitude, width) {
        return Err(ConstParamEvalError::Unsupported);
    }
    if signed && const_param_signed_literal_is_negative(magnitude, width) {
        return Err(ConstParamEvalError::Unsupported);
    }

    u32::try_from(magnitude).map_err(|_| ConstParamEvalError::Overflow)
}

fn u32_from_const_param_digits(digits: &str, radix: u32) -> Result<u32, ConstParamEvalError> {
    let value = const_param_digits_u128(digits, radix)?;
    u32::try_from(value).map_err(|_| ConstParamEvalError::Overflow)
}

fn const_param_digits_u128(digits: &str, radix: u32) -> Result<u128, ConstParamEvalError> {
    let normalized: String = digits.chars().filter(|ch| *ch != '_').collect();
    if normalized.is_empty() {
        return Err(ConstParamEvalError::Unsupported);
    }
    u128::from_str_radix(&normalized, radix).map_err(|_| ConstParamEvalError::Unsupported)
}

fn const_param_literal_fits_width(magnitude: u128, width: u32) -> bool {
    width == 128 || magnitude < (1u128 << width)
}

fn const_param_signed_literal_is_negative(magnitude: u128, width: u32) -> bool {
    magnitude & (1u128 << (width - 1)) != 0
}

fn eval_const_param_binary(
    op: BinaryOp,
    lhs: &Expr,
    rhs: &Expr,
    params: &[ParamDecl],
) -> Result<u32, ConstParamEvalError> {
    let lhs = eval_const_param_expr(lhs, params)?;
    let rhs = eval_const_param_expr(rhs, params)?;
    match op {
        BinaryOp::Add => lhs.checked_add(rhs).ok_or(ConstParamEvalError::Overflow),
        BinaryOp::Sub => lhs.checked_sub(rhs).ok_or(ConstParamEvalError::Overflow),
        BinaryOp::Mul => lhs.checked_mul(rhs).ok_or(ConstParamEvalError::Overflow),
        BinaryOp::Div => lhs.checked_div(rhs).ok_or(ConstParamEvalError::Unsupported),
        BinaryOp::Mod => lhs.checked_rem(rhs).ok_or(ConstParamEvalError::Unsupported),
        _ => Err(ConstParamEvalError::Unsupported),
    }
}

fn log2ceil(value: u32) -> Option<u32> {
    (value > 0).then(|| u32::BITS - (value - 1).leading_zeros())
}

fn param_const_value(name: &str, params: &[ParamDecl]) -> Option<u32> {
    params
        .iter()
        .find(|param| param.name == name)
        .and_then(|param| {
            param
                .const_value
                .or_else(|| eval_const_param_literal(&param.value).ok())
        })
}

fn parse_type_with_param_refs(
    raw: &str,
    params: &[ParamDecl],
    line: &str,
    line_no: usize,
) -> Result<(Type, Vec<String>), ParseError> {
    let raw = raw.trim();
    if let Some((signed, name)) = param_width_ref(raw) {
        let Some(width) = param_const_value(name, params) else {
            return Err(ParseError::UnknownParamReference {
                line: line_no,
                text: line.to_string(),
                name: name.to_string(),
            });
        };
        if width == 0 {
            return Err(ParseError::InvalidParamWidth {
                line: line_no,
                text: line.to_string(),
                name: name.to_string(),
                value: width,
            });
        }
        let ty = if signed {
            Type::Int(width)
        } else {
            Type::UInt(width)
        };
        return Ok((ty, vec![name.to_string()]));
    }
    Ok((Type::parse(raw), Vec::new()))
}

fn param_width_ref(raw: &str) -> Option<(bool, &str)> {
    let (signed, rest) = if let Some(rest) = raw.strip_prefix('u') {
        (false, rest)
    } else if let Some(rest) = raw.strip_prefix('i') {
        (true, rest)
    } else {
        return None;
    };
    if !is_param_width_ident(rest) {
        return None;
    }
    Some((signed, rest))
}

fn is_param_width_ident(s: &str) -> bool {
    let mut chars = s.chars();
    let Some(first) = chars.next() else {
        return false;
    };
    (first == '_' || first.is_ascii_uppercase())
        && chars.all(|ch| ch == '_' || ch.is_ascii_uppercase() || ch.is_ascii_digit())
}

fn parse_enum_variant(line: &str, file: &str, line_no: usize) -> Result<EnumVariant, ParseError> {
    let name = line.strip_suffix(',').unwrap_or(line).trim();
    if !is_ident(name) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    Ok(EnumVariant {
        name: name.to_string(),
        span: Span::line(file, line_no),
    })
}

fn parse_ready_valid_payload(
    ty: &str,
    params: &[ParamDecl],
    line: &str,
    line_no: usize,
) -> Result<Option<(Type, Vec<String>)>, ParseError> {
    let Some(payload) = ty
        .trim()
        .strip_prefix("ready_valid<")
        .and_then(|ty| ty.strip_suffix('>'))
    else {
        return Ok(None);
    };
    Ok(Some(parse_type_with_param_refs(
        payload, params, line, line_no,
    )?))
}

fn parse_reg(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<Reg>, ParseError> {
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
    let (ty, type_param_refs) = parse_type_with_param_refs(ty, params, line, line_no)?;
    Ok(Some(Reg {
        name: name.to_string(),
        ty,
        type_param_refs,
        reset: reset.trim().to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_wire(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<Wire>, ParseError> {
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
    let (ty, type_param_refs) = parse_type_with_param_refs(ty, params, line, line_no)?;
    Ok(Some(Wire {
        name: name.to_string(),
        ty,
        type_param_refs,
        span: Span::line(file, line_no),
    }))
}

fn parse_memory(
    line: &str,
    file: &str,
    line_no: usize,
    params: &[ParamDecl],
) -> Result<Option<MemoryDecl>, ParseError> {
    let Some(rest) = line.strip_prefix("memory ") else {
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

    let parsed_ty =
        parse_sync_mem_type(ty, params, line, line_no)?.ok_or_else(|| ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        })?;

    Ok(Some(MemoryDecl {
        name: name.to_string(),
        elem_ty: parsed_ty.elem_ty,
        elem_type_param_refs: parsed_ty.elem_type_param_refs,
        depth: parsed_ty.depth,
        depth_param_ref: parsed_ty.depth_param_ref,
        read_latency: parsed_ty.read_latency,
        ports: parsed_ty.ports,
        span: Span::line(file, line_no),
    }))
}

struct ParsedSyncMemType {
    elem_ty: Type,
    elem_type_param_refs: Vec<String>,
    depth: u32,
    depth_param_ref: Option<String>,
    read_latency: u32,
    ports: u32,
}

fn parse_sync_mem_type(
    ty: &str,
    params: &[ParamDecl],
    line: &str,
    line_no: usize,
) -> Result<Option<ParsedSyncMemType>, ParseError> {
    let Some(body) = ty
        .trim()
        .strip_prefix("sync_mem<")
        .and_then(|ty| ty.strip_suffix('>'))
    else {
        return Ok(None);
    };
    let mut parts = body.split(',').map(str::trim);
    let Some(elem) = parts.next() else {
        return Ok(None);
    };
    let (elem_ty, elem_type_param_refs) = parse_type_with_param_refs(elem, params, line, line_no)?;
    let mut depth = None;
    let mut depth_param_ref = None;
    let mut read_latency = None;
    let mut ports = None;

    for part in parts {
        let Some((key, value)) = part.split_once('=') else {
            return Ok(None);
        };
        let key = key.trim();
        let value = value.trim();
        match key {
            "depth" => {
                let (parsed_depth, parsed_depth_param_ref) =
                    parse_sync_mem_depth_value(value, params).ok_or_else(|| {
                        if is_ident(value) {
                            ParseError::UnknownParamReference {
                                line: line_no,
                                text: line.to_string(),
                                name: value.to_string(),
                            }
                        } else {
                            ParseError::BadLine {
                                line: line_no,
                                text: line.to_string(),
                            }
                        }
                    })?;
                depth = Some(parsed_depth);
                depth_param_ref = parsed_depth_param_ref;
            }
            "read_latency" => {
                let Some(value) = value.parse::<u32>().ok() else {
                    return Ok(None);
                };
                read_latency = Some(value);
            }
            "ports" => {
                let Some(value) = value.parse::<u32>().ok() else {
                    return Ok(None);
                };
                ports = Some(value);
            }
            _ => return Ok(None),
        }
    }

    let Some(depth) = depth else {
        return Ok(None);
    };
    let Some(read_latency) = read_latency else {
        return Ok(None);
    };
    let Some(ports) = ports else {
        return Ok(None);
    };
    Ok(Some(ParsedSyncMemType {
        elem_ty,
        elem_type_param_refs,
        depth,
        depth_param_ref,
        read_latency,
        ports,
    }))
}

fn parse_sync_mem_depth_value(value: &str, params: &[ParamDecl]) -> Option<(u32, Option<String>)> {
    if let Ok(depth) = value.parse::<u32>() {
        return Some((depth, None));
    }
    if !is_ident(value) {
        return None;
    }
    param_const_value(value, params).map(|depth| (depth, Some(value.to_string())))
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
    let lhs = lhs.trim();
    let rhs = rhs.trim();
    Ok(Some(Drive {
        lhs: lhs.to_string(),
        lhs_target: parse_target_ref(lhs),
        rhs: rhs.to_string(),
        rhs_expr: parse_module_rhs_expr(rhs),
        span: Span::line(file, line_no),
    }))
}

fn parse_instance_header(line: &str) -> Option<(&str, &str)> {
    let rest = line.strip_prefix("instance ")?.strip_suffix(" {")?;
    let (name, module) = rest.split_once(':')?;
    let name = name.trim();
    let module = module.trim();
    (is_ident(name) && is_ident(module)).then_some((name, module))
}

fn parse_instance_param_override(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<InstanceParamOverride>, ParseError> {
    let Some(rest) = line.strip_prefix("param ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (name, value) = rest.split_once('=').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let name = name.trim();
    let value = value.trim();
    if !is_ident(name) || value.is_empty() {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }

    Ok(Some(InstanceParamOverride {
        name: name.to_string(),
        value: value.to_string(),
        value_expr: parse_module_rhs_expr(value),
        span: Span::line(file, line_no),
    }))
}

fn parse_instance_connection(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<InstanceConnection>, ParseError> {
    let Some(rest) = line.strip_prefix("connect ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (port, signal) = rest.split_once('=').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let port = port.trim();
    let signal = signal.trim();
    let signal_target = parse_target_ref(signal);
    if !is_ident(port) || signal_target.is_none() {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }

    Ok(Some(InstanceConnection {
        port: port.to_string(),
        signal: signal.to_string(),
        signal_target,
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
    let property = rest.trim().to_string();
    let property_expr = parse_assert_property_expr(&property);
    Ok(Some(Assertion {
        property,
        property_expr,
        span: Span::line(file, line_no),
    }))
}

fn parse_assert_property_expr(property: &str) -> Option<Expr> {
    if let Some(expr) = property.strip_prefix("never ") {
        let expr = parse_expr(expr.trim()).ok()?;
        return Some(Expr::Unary {
            op: UnaryOp::Not,
            expr: Box::new(expr),
        });
    }
    if let Some(expr) = property.strip_prefix("always ") {
        return parse_expr(expr.trim()).ok();
    }
    parse_expr(property).ok()
}

fn parse_seq_header(line: &str) -> Option<(String, String)> {
    let rest = line.strip_prefix("seq on rising(")?;
    let (clock, rest) = rest.split_once(") reset ")?;
    let reset = rest.strip_suffix(" {")?;
    Some((clock.trim().to_string(), reset.trim().to_string()))
}

fn parse_when_header(line: &str) -> Option<&str> {
    let condition = line.strip_prefix("when ")?.strip_suffix(" {")?.trim();
    (!condition.is_empty()).then_some(condition)
}

fn parse_else_if_header(line: &str) -> Option<&str> {
    let condition = line.strip_prefix("else if ")?.strip_suffix(" {")?.trim();
    (!condition.is_empty()).then_some(condition)
}

fn parse_closing_else_if_header(line: &str) -> Option<&str> {
    let condition = line.strip_prefix("} else if ")?.strip_suffix(" {")?.trim();
    (!condition.is_empty()).then_some(condition)
}

fn parse_match_header(line: &str) -> Option<&str> {
    let subject = line.strip_prefix("match ")?.strip_suffix(" {")?.trim();
    is_ident(subject).then_some(subject)
}

fn parse_match_arm_header(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<SeqMatchArm>, ParseError> {
    let Some(label) = line.strip_suffix(" => {").map(str::trim) else {
        return Ok(None);
    };
    if label == "default" {
        return Ok(Some(new_seq_match_arm(label, true, file, line_no)));
    }
    if !is_ident(label) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    Ok(Some(new_seq_match_arm(label, false, file, line_no)))
}

fn new_seq_match_arm(label: &str, is_default: bool, file: &str, line_no: usize) -> SeqMatchArm {
    SeqMatchArm {
        label: label.to_string(),
        is_default,
        assigns: Vec::new(),
        memory_writes: Vec::new(),
        memory_reads: Vec::new(),
        whens: Vec::new(),
        span: Span::line(file, line_no),
    }
}

fn unsupported_seq_control_error(line: &str, line_no: usize) -> Option<ParseError> {
    if line == "else {" || line.starts_with("else ") {
        return Some(ParseError::UnsupportedSeqWhenElse {
            line: line_no,
            text: line.to_string(),
        });
    }
    if line.starts_with("match ") {
        return Some(ParseError::UnsupportedSeqMatch {
            line: line_no,
            text: line.to_string(),
        });
    }
    None
}

fn unsupported_reserved_block_error(line: &str, line_no: usize) -> Option<ParseError> {
    if line.starts_with("pipeline ") {
        return Some(ParseError::UnsupportedPipeline {
            line: line_no,
            text: line.to_string(),
        });
    }
    if line.starts_with("property ") {
        return Some(ParseError::UnsupportedProperty {
            line: line_no,
            text: line.to_string(),
        });
    }
    if line == "qor {" || line.starts_with("qor ") {
        return Some(ParseError::UnsupportedQor {
            line: line_no,
            text: line.to_string(),
        });
    }
    if line.starts_with("stage ") {
        return Some(ParseError::UnsupportedStage {
            line: line_no,
            text: line.to_string(),
        });
    }
    if line == "tune {" || line.starts_with("tune ") {
        return Some(ParseError::UnsupportedTune {
            line: line_no,
            text: line.to_string(),
        });
    }
    None
}

fn unsupported_enum_decl_error(line: &str, line_no: usize) -> Option<ParseError> {
    line.starts_with("enum ")
        .then(|| ParseError::UnsupportedEnumDecl {
            line: line_no,
            text: line.to_string(),
        })
}

fn parse_seq_statement_into(
    line: &str,
    file: &str,
    line_no: usize,
    assigns: &mut Vec<SeqAssign>,
    memory_writes: &mut Vec<MemoryWrite>,
    memory_reads: &mut Vec<MemoryRead>,
) -> Result<(), ParseError> {
    if let Some(write) = parse_memory_write(line, file, line_no)? {
        memory_writes.push(write);
    } else if let Some(write) = parse_memory_write_method_call(line, file, line_no)? {
        memory_writes.push(write);
    } else if let Some(read) = parse_memory_read_method_call(line, file, line_no)? {
        memory_reads.push(read);
    } else if let Some(read) = parse_memory_read(line, file, line_no)? {
        memory_reads.push(read);
    } else if is_memory_method_call_statement(line) {
        return Err(ParseError::UnsupportedMemoryMethodCallStatement {
            line: line_no,
            text: line.to_string(),
        });
    } else {
        let assign = parse_seq_assign(line, file, line_no)?;
        assigns.push(assign);
    }
    Ok(())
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
    let lhs = lhs.trim();
    let rhs = rhs.trim();
    Ok(SeqAssign {
        lhs: lhs.to_string(),
        lhs_target: parse_target_ref(lhs),
        rhs: rhs.to_string(),
        rhs_expr: parse_module_rhs_expr(rhs),
        span: Span::line(file, line_no),
    })
}

fn parse_memory_write(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<MemoryWrite>, ParseError> {
    let Some(rest) = line.strip_prefix("write ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (write_body, enable) = match rest.rsplit_once(" when ") {
        Some((write_body, enable)) => (write_body.trim(), Some(enable.trim())),
        None => (rest.trim(), None),
    };
    let (target, data) = write_body
        .split_once(":=")
        .ok_or_else(|| ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        })?;
    let (memory, addr) = parse_memory_ref(target.trim()).ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let data = data.trim();
    let enable = enable.map(str::to_string);

    Ok(Some(MemoryWrite {
        memory,
        addr: addr.to_string(),
        addr_expr: parse_module_rhs_expr(addr),
        data: data.to_string(),
        data_expr: parse_module_rhs_expr(data),
        enable_expr: enable.as_deref().and_then(parse_module_rhs_expr),
        enable,
        span: Span::line(file, line_no),
    }))
}

fn parse_memory_write_method_call(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<MemoryWrite>, ParseError> {
    let Some(expr_src) = line.strip_suffix(';') else {
        return Ok(None);
    };
    let expr_src = expr_src.trim();
    let Some((memory, addr, data)) = parse_memory_write_method_call_source(expr_src) else {
        return Ok(None);
    };
    let Some(Expr::MethodCall {
        receiver,
        method,
        args,
    }) = parse_module_rhs_expr(expr_src)
    else {
        return Ok(None);
    };
    if method != "write"
        || args.len() != 2
        || !matches!(*receiver, Expr::Ident(ref name) if name == memory)
    {
        return Ok(None);
    }

    Ok(Some(MemoryWrite {
        memory: memory.to_string(),
        addr: addr.to_string(),
        addr_expr: parse_module_rhs_expr(addr),
        data: data.to_string(),
        data_expr: parse_module_rhs_expr(data),
        enable: None,
        enable_expr: None,
        span: Span::line(file, line_no),
    }))
}

fn parse_memory_write_method_call_source(expr_src: &str) -> Option<(&str, &str, &str)> {
    let (memory, rest) = expr_src.split_once(".write(")?;
    let memory = memory.trim();
    if !is_ident(memory) {
        return None;
    }
    let args = rest.strip_suffix(')')?;
    let (addr, data) = split_top_level_comma(args)?;
    let addr = addr.trim();
    let data = data.trim();
    if addr.is_empty() || data.is_empty() {
        return None;
    }
    Some((memory, addr, data))
}

fn split_top_level_comma(input: &str) -> Option<(&str, &str)> {
    let mut depth = 0usize;
    for (index, ch) in input.char_indices() {
        match ch {
            '(' | '[' | '{' => depth += 1,
            ')' | ']' | '}' => {
                depth = depth.checked_sub(1)?;
            }
            ',' if depth == 0 => return Some((&input[..index], &input[index + 1..])),
            _ => {}
        }
    }
    None
}

fn parse_memory_read_method_call(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<MemoryRead>, ParseError> {
    let Some(rest) = line.strip_suffix(';') else {
        return Ok(None);
    };
    // Expect: ram.read(addr) -> target
    let Some((expr_src, target_reg)) = rest.split_once("->") else {
        return Ok(None);
    };
    let expr_src = expr_src.trim();
    let target_reg = target_reg.trim();
    if !is_ident(target_reg) {
        return Ok(None);
    }
    let Some((memory, addr)) = parse_memory_read_method_call_source(expr_src) else {
        return Ok(None);
    };

    Ok(Some(MemoryRead {
        memory: memory.to_string(),
        addr: addr.to_string(),
        addr_expr: parse_module_rhs_expr(addr),
        target_reg: target_reg.to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_memory_read_method_call_source(expr_src: &str) -> Option<(&str, &str)> {
    let (memory, rest) = expr_src.split_once(".read(")?;
    let memory = memory.trim();
    if !is_ident(memory) {
        return None;
    }
    let addr = rest.strip_suffix(')')?.trim();
    if addr.is_empty() {
        return None;
    }
    Some((memory, addr))
}

fn parse_memory_read(
    line: &str,
    file: &str,
    line_no: usize,
) -> Result<Option<MemoryRead>, ParseError> {
    let Some(rest) = line.strip_prefix("read ") else {
        return Ok(None);
    };
    let rest = rest.strip_suffix(';').ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let (source, target_reg) = rest.split_once("->").ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;
    let target_reg = target_reg.trim();
    if !is_ident(target_reg) {
        return Err(ParseError::BadLine {
            line: line_no,
            text: line.to_string(),
        });
    }
    let (memory, addr) = parse_memory_ref(source.trim()).ok_or_else(|| ParseError::BadLine {
        line: line_no,
        text: line.to_string(),
    })?;

    Ok(Some(MemoryRead {
        memory,
        addr: addr.to_string(),
        addr_expr: parse_module_rhs_expr(addr),
        target_reg: target_reg.to_string(),
        span: Span::line(file, line_no),
    }))
}

fn parse_memory_ref(target: &str) -> Option<(String, &str)> {
    let (memory, addr) = target.split_once('[')?;
    let memory = memory.trim();
    if !is_ident(memory) {
        return None;
    }
    let addr = addr.strip_suffix(']')?.trim();
    if addr.is_empty() {
        return None;
    }
    Some((memory.to_string(), addr))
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
    let lhs = lhs.trim();
    let rhs = rhs.trim();
    Ok(CombAssign {
        lhs: lhs.to_string(),
        lhs_target: parse_target_ref(lhs),
        rhs: rhs.to_string(),
        rhs_expr: parse_module_rhs_expr(rhs),
        span: Span::line(file, line_no),
    })
}

fn parse_module_rhs_expr(rhs: &str) -> Option<Expr> {
    parse_expr(rhs).ok()
}

fn is_memory_method_call_statement(line: &str) -> bool {
    let Some(expr_src) = line.strip_suffix(';') else {
        return false;
    };
    matches!(
        parse_expr(expr_src.trim()).ok(),
        Some(Expr::MethodCall { method, .. }) if method == "read" || method == "write"
    )
}

fn parse_target_ref(target: &str) -> Option<TargetRef> {
    let mut parts = target.split('.');
    let first = parts.next()?.trim();
    if !is_ident(first) {
        return None;
    }

    let mut target = TargetRef::Ident(first.to_string());
    for field in parts {
        let field = field.trim();
        if !is_ident(field) {
            return None;
        }
        target = TargetRef::FieldAccess {
            base: Box::new(target),
            field: field.to_string(),
        };
    }
    Some(target)
}

fn is_ident(s: &str) -> bool {
    let mut chars = s.chars();
    matches!(chars.next(), Some(c) if is_ident_start(c)) && chars.all(is_ident_continue)
}

fn is_ident_start(c: char) -> bool {
    c.is_ascii_alphabetic() || c == '_'
}

fn is_ident_continue(c: char) -> bool {
    c.is_ascii_alphanumeric() || c == '_'
}

#[cfg(test)]
mod tests {
    use super::*;

    fn boxed(expr: Expr) -> Box<Expr> {
        Box::new(expr)
    }

    #[test]
    fn token_layer_classifies_core_tokens_and_spans() {
        let src = "\
module Counter {
  input clk: clock;
  stream in: input ready_valid<u32>;
  drive out = count + 1;
}
";
        let tokens = lex_tokens(src, "test.rvl").expect("tokenization should pass");

        assert_eq!(
            tokens.first().map(|token| &token.kind),
            Some(&TokenKind::Keyword("module".into()))
        );
        assert_eq!(
            tokens.get(1).map(|token| &token.kind),
            Some(&TokenKind::Ident("Counter".into()))
        );
        assert!(tokens
            .iter()
            .any(|token| token.kind == TokenKind::Keyword("ready_valid".into())));
        assert!(tokens
            .iter()
            .any(|token| token.kind == TokenKind::Operator("+".into())));
        assert!(tokens
            .iter()
            .any(|token| token.kind == TokenKind::Delimiter(';')));

        let count = tokens
            .iter()
            .find(|token| token.text == "count")
            .expect("count token should exist");
        assert_eq!(count.kind, TokenKind::Ident("count".into()));
        assert_eq!(count.span.file, "test.rvl");
        assert_eq!(count.span.line, 4);
        assert_eq!(count.span.column, 15);

        let literal = tokens
            .iter()
            .find(|token| token.text == "1")
            .expect("literal token should exist");
        assert_eq!(literal.kind, TokenKind::Literal("1".into()));
    }

    #[test]
    fn token_layer_skips_comments_and_recognizes_compound_operators() {
        let src = "\
// comment-only line
seq on rising(clk) reset rst {
  r := a && !b;
  read ram[addr] -> r;
  Idle => {
}
";
        let tokens = lex_tokens(src, "ops.rvl").expect("tokenization should pass");
        let token_texts: Vec<&str> = tokens.iter().map(|token| token.text.as_str()).collect();

        assert!(!token_texts.contains(&"comment-only"));
        for expected in [":=", "&&", "!", "->", "=>"] {
            assert!(
                token_texts.contains(&expected),
                "missing token {expected} in {token_texts:?}"
            );
        }

        let read = tokens
            .iter()
            .find(|token| token.text == "read")
            .expect("read token should exist");
        assert_eq!(read.kind, TokenKind::Keyword("read".into()));
        assert_eq!(read.span.line, 4);
        assert_eq!(read.span.column, 3);
    }

    #[test]
    fn token_layer_recognizes_bool_and_sized_literals() {
        let src = "drive y = true ? 8'hff : 0;";
        let tokens = lex_tokens(src, "literals.rvl").expect("tokenization should pass");

        assert!(tokens
            .iter()
            .any(|token| token.kind == TokenKind::Literal("true".into())));
        assert!(tokens
            .iter()
            .any(|token| token.kind == TokenKind::Literal("8'hff".into())));
    }

    #[test]
    fn token_layer_reports_unexpected_characters_with_span() {
        let err = lex_tokens("module Bad {\n  @\n}", "bad.rvl")
            .expect_err("unexpected character should fail tokenization");

        assert_eq!(
            err,
            LexError::UnexpectedCharacter {
                ch: '@',
                line: 2,
                column: 3,
            }
        );
    }

    #[test]
    fn chumsky_module_header_parser_accepts_ravel_identifier() {
        let name = parse_module_header_v1("module Stage_12 {\n  input x: u8;\n}\n")
            .expect("module header should parse");

        assert_eq!(name, "Stage_12");
    }

    #[test]
    fn chumsky_module_header_parser_skips_leading_line_comments() {
        let name = parse_module_header_v1("// design note\n\nmodule WithComment {\n}\n")
            .expect("module header should parse after comments");

        assert_eq!(name, "WithComment");
    }

    #[test]
    fn chumsky_module_header_parser_rejects_missing_keyword_boundary() {
        let err = parse_module_header_v1("moduleStage {")
            .expect_err("module keyword must be followed by whitespace");

        assert!(
            !err.is_empty(),
            "chumsky parser should report at least one error"
        );
    }

    #[test]
    fn chumsky_expr_parser_matches_legacy_expression_ast() {
        let cases = [
            "en ? count + 1 : count",
            "a &&\n  b ? zext(x, 9) : trunc(y, 8)",
            "8'hff",
            "zext(a, 9) + zext(b, 9)",
            "sum > 255",
            "overflow ? 255 : trunc(sum, 8)",
            "!busy && count != 0 || done",
            "~a & b | c ^ d << 1 + e * 2",
            "!in.valid || out.ready",
            "ram.read(addr, idx + 1)",
            "(a + b) * c",
        ];

        for src in cases {
            assert_eq!(
                parse_expr_v1(src),
                parse_expr(src),
                "Parser v1 expression AST mismatch for `{src}`"
            );
        }
    }

    fn item_block(item: &BlockItem) -> Option<&BlockNode> {
        match item {
            BlockItem::Block(block) => Some(block),
            BlockItem::Statement(_) => None,
        }
    }

    fn child_blocks(block: &BlockNode) -> Vec<&BlockNode> {
        block.items.iter().filter_map(item_block).collect()
    }

    fn child_block(block: &BlockNode, kind: BlockKind) -> &BlockNode {
        child_blocks(block)
            .into_iter()
            .find(|child| child.kind == kind)
            .unwrap_or_else(|| panic!("expected child block kind {kind:?} in {block:?}"))
    }

    #[test]
    fn block_parser_recognizes_core_and_future_block_shapes() {
        let src = "\
module Blocks {
  comb {
    y = a;
  }
  seq on rising(clk) reset rst {
    when fire {
      r := x;
    } else {
      r := y;
    }
    match state {
      Idle => {
        r := 0;
      }
      default => {
        r := 1;
      }
    }
  }
  property hold {
    always out.valid
  }
  qor {
    target_fmax: 200;
  }
  instance stage0: Stage {
    connect clk = clk;
  }
  pipeline latency 2 initiation 1 {
    stage s0 when in.fire {
      x = in.data;
    }
  }
}
";
        let tree = parse_block_tree(src, "blocks.rvl").expect("block tree should parse");
        assert_eq!(tree.items.len(), 1);

        let module = item_block(&tree.items[0]).expect("root item should be module block");
        assert_eq!(module.kind, BlockKind::Module);
        assert_eq!(module.name.as_deref(), Some("Blocks"));
        assert_eq!(module.span.line, 1);
        assert_eq!(module.span.column, 1);

        let module_kinds: Vec<BlockKind> = child_blocks(module)
            .iter()
            .map(|block| block.kind)
            .collect();
        assert!(module_kinds.contains(&BlockKind::Comb));
        assert!(module_kinds.contains(&BlockKind::Seq));
        assert!(module_kinds.contains(&BlockKind::Property));
        assert!(module_kinds.contains(&BlockKind::Qor));
        assert!(module_kinds.contains(&BlockKind::Instance));
        assert!(module_kinds.contains(&BlockKind::Pipeline));

        let instance = child_block(module, BlockKind::Instance);
        assert_eq!(instance.name.as_deref(), Some("stage0"));

        let seq = child_block(module, BlockKind::Seq);
        let seq_kinds: Vec<BlockKind> = child_blocks(seq).iter().map(|block| block.kind).collect();
        assert_eq!(
            seq_kinds,
            vec![BlockKind::When, BlockKind::Else, BlockKind::Match,]
        );

        let match_block = child_block(seq, BlockKind::Match);
        assert_eq!(match_block.name.as_deref(), Some("state"));
        let arm_names: Vec<&str> = child_blocks(match_block)
            .iter()
            .map(|block| block.name.as_deref().expect("match arms are named"))
            .collect();
        assert_eq!(arm_names, vec!["Idle", "default"]);

        let pipeline = child_block(module, BlockKind::Pipeline);
        let stage = child_block(pipeline, BlockKind::Stage);
        assert_eq!(stage.name.as_deref(), Some("s0"));
        assert!(matches!(stage.items[0], BlockItem::Statement(_)));
    }

    #[test]
    fn block_parser_keeps_multiline_headers_as_one_block_header() {
        let src = "\
module MultiLine {
  seq on rising(clk) reset rst {
    when a &&
      b {
      r := 1;
    }
  }
}
";
        let tree = parse_block_tree(src, "multiline.rvl").expect("block tree should parse");
        let module = item_block(&tree.items[0]).expect("root item should be module");
        let seq = child_block(module, BlockKind::Seq);
        let when = child_block(seq, BlockKind::When);
        let header_text: Vec<&str> = when
            .header
            .iter()
            .map(|token| token.text.as_str())
            .collect();

        assert_eq!(when.span.line, 3);
        assert_eq!(header_text, vec!["when", "a", "&&", "b"]);
    }

    #[test]
    fn block_parser_reports_unmatched_close_at_root() {
        let err = parse_block_tree("module Bad {\n}\n}", "bad.rvl")
            .expect_err("extra closing brace should fail");

        assert_eq!(err, BlockParseError::UnexpectedClose { line: 3, column: 1 });
    }

    #[test]
    fn block_parser_reports_unterminated_block() {
        let err = parse_block_tree("module Bad {\n  comb {\n    y = a;\n", "bad.rvl")
            .expect_err("unterminated block should fail");

        assert_eq!(
            err,
            BlockParseError::UnterminatedBlock {
                kind: BlockKind::Comb,
                line: 2,
                column: 3,
            }
        );
    }

    fn assert_seq_when_exprs_are_parsed(when: &SeqWhen) {
        assert!(
            when.condition_expr.is_some(),
            "seq when condition `{}` should carry parsed Expr",
            when.condition
        );
        for assign in &when.assigns {
            assert!(
                assign.rhs_expr.is_some(),
                "seq when assignment `{}` RHS `{}` should carry parsed Expr",
                assign.lhs,
                assign.rhs
            );
        }
        for assign in &when.else_assigns {
            assert!(
                assign.rhs_expr.is_some(),
                "seq when else assignment `{}` RHS `{}` should carry parsed Expr",
                assign.lhs,
                assign.rhs
            );
        }
        for write in &when.memory_writes {
            assert!(
                write.addr_expr.is_some(),
                "memory write `{}` addr `{}` should carry parsed Expr",
                write.memory,
                write.addr
            );
            assert!(
                write.data_expr.is_some(),
                "memory write `{}` data `{}` should carry parsed Expr",
                write.memory,
                write.data
            );
            if write.enable.is_some() {
                assert!(
                    write.enable_expr.is_some(),
                    "memory write `{}` enable should carry parsed Expr",
                    write.memory
                );
            }
        }
        for write in &when.else_memory_writes {
            assert!(
                write.addr_expr.is_some() && write.data_expr.is_some(),
                "else memory write `{}` should carry parsed addr/data Exprs",
                write.memory
            );
            if write.enable.is_some() {
                assert!(
                    write.enable_expr.is_some(),
                    "else memory write `{}` enable should carry parsed Expr",
                    write.memory
                );
            }
        }
        for read in &when.memory_reads {
            assert!(
                read.addr_expr.is_some(),
                "memory read `{}` addr `{}` should carry parsed Expr",
                read.memory,
                read.addr
            );
        }
        for read in &when.else_memory_reads {
            assert!(
                read.addr_expr.is_some(),
                "else memory read `{}` addr `{}` should carry parsed Expr",
                read.memory,
                read.addr
            );
        }
        for nested in &when.whens {
            assert_seq_when_exprs_are_parsed(nested);
        }
        for nested in &when.else_whens {
            assert_seq_when_exprs_are_parsed(nested);
        }
    }

    fn assert_seq_exprs_are_parsed(seq: &SeqBlock) {
        for assign in &seq.assigns {
            assert!(
                assign.rhs_expr.is_some(),
                "seq assignment `{}` RHS `{}` should carry parsed Expr",
                assign.lhs,
                assign.rhs
            );
        }
        for write in &seq.memory_writes {
            assert!(
                write.addr_expr.is_some(),
                "memory write `{}` addr `{}` should carry parsed Expr",
                write.memory,
                write.addr
            );
            assert!(
                write.data_expr.is_some(),
                "memory write `{}` data `{}` should carry parsed Expr",
                write.memory,
                write.data
            );
            if write.enable.is_some() {
                assert!(
                    write.enable_expr.is_some(),
                    "memory write `{}` enable should carry parsed Expr",
                    write.memory
                );
            }
        }
        for read in &seq.memory_reads {
            assert!(
                read.addr_expr.is_some(),
                "memory read `{}` addr `{}` should carry parsed Expr",
                read.memory,
                read.addr
            );
        }
        for when in &seq.whens {
            assert_seq_when_exprs_are_parsed(when);
        }
    }

    #[test]
    fn parses_counter_mvp_subset() {
        let module = parse_module(
            include_str!("../../../examples/counter.rvl"),
            "examples/counter.rvl",
        )
        .expect("counter example should parse");

        assert_eq!(module.name, "Counter");
        assert_eq!(module.ports.len(), 4);
        assert!(module.streams.is_empty());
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
        assert_eq!(
            seq.assigns[0].rhs_expr,
            Some(Expr::Ternary {
                cond: boxed(Expr::Ident("en".to_string())),
                when_true: boxed(Expr::Binary {
                    op: BinaryOp::Add,
                    lhs: boxed(Expr::Ident("count".to_string())),
                    rhs: boxed(Expr::IntLiteral("1".to_string())),
                }),
                when_false: boxed(Expr::Ident("count".to_string())),
            })
        );

        assert_eq!(module.drives[0].lhs, "value");
        assert_eq!(module.drives[0].rhs, "count");
        assert_eq!(
            module.drives[0].rhs_expr,
            Some(Expr::Ident("count".to_string()))
        );
    }

    #[test]
    fn parses_multiple_top_level_modules_with_original_spans() {
        let modules = parse_modules(
            r#"module First {
  output y: u1;
  drive y = 0;
}

module Second {
  output z: u1;
  drive z = 0;
}
"#,
            "multi.rvl",
        )
        .expect("two modules should parse");

        assert_eq!(modules.len(), 2);
        assert_eq!(modules[0].name, "First");
        assert_eq!(modules[0].span.line, 1);
        assert_eq!(modules[1].name, "Second");
        assert_eq!(modules[1].span.line, 6);
        assert_eq!(modules[1].drives[0].span.line, 8);
    }

    #[test]
    fn parse_modules_preserves_legacy_trailing_module_items() {
        let modules = parse_modules(
            r#"module WithTrailingAssert {
  output y: u1;
  drive y = 0;
}

assert y == 0;
"#,
            "trailing_assert.rvl",
        )
        .expect("trailing module items should preserve legacy parser behavior");

        assert_eq!(modules.len(), 1);
        assert_eq!(modules[0].name, "WithTrailingAssert");
        assert_eq!(modules[0].assertions.len(), 1);
        assert_eq!(modules[0].assertions[0].property, "y == 0");
        assert_eq!(modules[0].assertions[0].span.line, 6);
    }

    #[test]
    fn parse_modules_reports_errors_with_original_line_numbers() {
        let err = parse_modules(
            r#"module First {
  output y: u1;
  drive y = 0;
}

module Broken {
  not valid;
}
"#,
            "multi_bad.rvl",
        )
        .expect_err("second module bad line should fail");

        match err {
            ParseError::BadLine { line, text } => {
                assert_eq!(line, 7);
                assert_eq!(text, "not valid;");
            }
            other => panic!("expected bad line from second module, got {other:?}"),
        }
    }

    #[test]
    fn parses_ready_valid_stream_ports() {
        let module = parse_module(
            "module ReadyValidPass {\n  stream in: input ready_valid<u32>;\n  stream out: output ready_valid<u32>;\n\n  drive in.ready = out.ready;\n  drive out.valid = in.valid;\n  drive out.data = in.data;\n}\n",
            "ready_valid_pass.rvl",
        )
        .expect("minimal ready/valid stream ports should parse");

        assert_eq!(module.streams.len(), 2);
        assert_eq!(module.streams[0].name, "in");
        assert_eq!(module.streams[0].direction, Direction::Input);
        assert_eq!(module.streams[0].payload_ty, Type::UInt(32));
        assert_eq!(module.streams[1].name, "out");
        assert_eq!(module.streams[1].direction, Direction::Output);
        assert_eq!(module.streams[1].payload_ty, Type::UInt(32));
    }

    #[test]
    fn parses_single_port_sync_memory() {
        let module = parse_module(
            include_str!("../../../examples/single_port_mem.rvl"),
            "examples/single_port_mem.rvl",
        )
        .expect("single-port sync memory should parse");

        assert_eq!(module.memories.len(), 1);
        assert_eq!(module.memories[0].name, "ram");
        assert_eq!(module.memories[0].elem_ty, Type::UInt(32));
        assert_eq!(module.memories[0].depth, 16);
        assert_eq!(module.memories[0].read_latency, 1);
        assert_eq!(module.memories[0].ports, 1);

        let seq = &module.seqs[0];
        assert!(seq.assigns.is_empty());
        assert_eq!(seq.memory_writes.len(), 1);
        assert_eq!(seq.memory_writes[0].memory, "ram");
        assert_eq!(seq.memory_writes[0].addr, "addr");
        assert_eq!(seq.memory_writes[0].data, "wdata");
        assert_eq!(seq.memory_writes[0].enable.as_deref(), Some("wen"));
        assert!(seq.memory_writes[0].addr_expr.is_some());
        assert!(seq.memory_writes[0].data_expr.is_some());
        assert!(seq.memory_writes[0].enable_expr.is_some());

        assert_eq!(seq.memory_reads.len(), 1);
        assert_eq!(seq.memory_reads[0].memory, "ram");
        assert_eq!(seq.memory_reads[0].addr, "addr");
        assert_eq!(seq.memory_reads[0].target_reg, "rdata");
        assert!(seq.memory_reads[0].addr_expr.is_some());
    }

    #[test]
    fn parses_constant_param_sync_memory_depth() {
        let module = parse_module(
            r#"module ParamDepthMemory {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u8;

  param BASE: u32 = 15;
  param DEPTH: u32 = BASE + 1;
  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=DEPTH, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[addr] -> rdata;
  }

  drive y = rdata;
}
"#,
            "param_depth_memory.rvl",
        )
        .expect("constant param memory depth should parse");

        assert_eq!(module.params.len(), 2);
        assert_eq!(module.params[1].name, "DEPTH");
        assert_eq!(module.params[1].const_value, Some(16));
        assert_eq!(module.memories.len(), 1);
        assert_eq!(module.memories[0].depth, 16);
        assert_eq!(module.memories[0].read_latency, 1);
        assert_eq!(module.memories[0].ports, 1);
    }

    #[test]
    fn parses_module_instance_surface() {
        let module = parse_module(
            r#"module Top {
  input clk: clock;
  input rst: reset;
  stream in: input ready_valid<u8>;
  stream out: output ready_valid<u8>;

  instance stage0: Stage {
    param WIDTH = 8;
    connect clk = clk;
    connect rst = rst;
    connect in = in;
    connect out = out;
  }
}
"#,
            "instance_surface.rvl",
        )
        .expect("instance surface should parse");

        assert_eq!(module.instances.len(), 1);
        let instance = &module.instances[0];
        assert_eq!(instance.name, "stage0");
        assert_eq!(instance.module, "Stage");
        assert_eq!(instance.span.line, 7);
        assert_eq!(instance.param_overrides.len(), 1);
        assert_eq!(instance.param_overrides[0].name, "WIDTH");
        assert_eq!(instance.param_overrides[0].value, "8");
        assert_eq!(
            instance.param_overrides[0].value_expr,
            Some(Expr::IntLiteral("8".to_string()))
        );
        assert_eq!(instance.connections.len(), 4);
        assert_eq!(instance.connections[2].port, "in");
        assert_eq!(instance.connections[2].signal, "in");
        assert_eq!(
            instance.connections[2].signal_target,
            Some(TargetRef::Ident("in".to_string()))
        );
    }

    #[test]
    fn rejects_unknown_param_sync_memory_depth() {
        let err = parse_module(
            r#"module UnknownParamDepth {
  input clk: clock;
  input rst: reset;
  output y: u8;

  reg rdata: u8 reset 0;
  memory ram: sync_mem<u8, depth=DEPTH, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    read ram[0] -> rdata;
  }

  drive y = rdata;
}
"#,
            "unknown_param_depth.rvl",
        )
        .expect_err("unknown param memory depth should remain unsupported");

        assert!(matches!(
            err,
            ParseError::UnknownParamReference {
                line: 7,
                ref name,
                ..
            } if name == "DEPTH"
        ));
    }

    #[test]
    fn parses_ready_valid_pipeline_current_gate_surface() {
        let module = parse_module(
            include_str!("../../../examples/ready_valid_pipeline.rvl"),
            "examples/ready_valid_pipeline.rvl",
        )
        .expect("ready_valid_pipeline current gate should parse");

        assert_eq!(module.name, "ReadyValidPipeline");
        assert_eq!(module.streams.len(), 2);
        assert_eq!(module.streams[0].name, "in");
        assert_eq!(module.streams[0].direction, Direction::Input);
        assert_eq!(module.streams[0].payload_ty, Type::UInt(32));
        assert_eq!(module.streams[1].name, "out");
        assert_eq!(module.streams[1].direction, Direction::Output);
        assert_eq!(module.streams[1].payload_ty, Type::UInt(32));
        assert_eq!(
            module
                .regs
                .iter()
                .map(|reg| reg.name.as_str())
                .collect::<Vec<_>>(),
            vec!["valid_reg", "data_reg"]
        );
        assert_eq!(
            module
                .wires
                .iter()
                .map(|wire| wire.name.as_str())
                .collect::<Vec<_>>(),
            vec!["fire", "stall"]
        );

        let comb = &module.combs[0];
        assert_eq!(comb.assigns.len(), 2);
        assert!(comb.assigns.iter().all(|assign| assign.rhs_expr.is_some()));
        assert_eq!(comb.assigns[0].lhs, "fire");
        assert_eq!(comb.assigns[0].rhs, "in.valid ? in.ready : 0");
        assert_eq!(comb.assigns[1].lhs, "stall");
        assert_eq!(comb.assigns[1].rhs, "out.valid ? (out.ready ? 0 : 1) : 0");
        assert!(
            matches!(comb.assigns[1].rhs_expr, Some(Expr::Ternary { .. })),
            "stall expression should parse as nested ternary"
        );

        let seq = &module.seqs[0];
        assert_eq!(seq.assigns.len(), 2);
        assert_eq!(seq.assigns[0].lhs, "valid_reg");
        assert_eq!(seq.assigns[0].rhs, "fire ? 1 : (stall ? valid_reg : 0)");
        assert_eq!(seq.assigns[1].lhs, "data_reg");
        assert_eq!(seq.assigns[1].rhs, "fire ? in.data : data_reg");
        assert_seq_exprs_are_parsed(seq);

        assert_eq!(
            module
                .drives
                .iter()
                .map(|drive| drive.lhs.as_str())
                .collect::<Vec<_>>(),
            vec!["in.ready", "out.valid", "out.data"]
        );
        assert!(module.drives.iter().all(|drive| drive.lhs_target.is_some()));
        assert!(module.drives.iter().all(|drive| drive.rhs_expr.is_some()));
    }

    #[test]
    fn parses_sync_fifo_current_gate_surface() {
        let module = parse_module(
            include_str!("../../../examples/sync_fifo.rvl"),
            "examples/sync_fifo.rvl",
        )
        .expect("sync_fifo current gate should parse");

        assert_eq!(module.name, "SyncFifo");
        assert_eq!(module.streams.len(), 2);
        assert_eq!(module.params.len(), 2);
        assert_eq!(module.params[0].name, "BASE_DEPTH");
        assert_eq!(module.params[0].value, "4");
        assert_eq!(module.params[0].const_value, Some(4));
        assert_eq!(module.params[1].name, "DEPTH");
        assert_eq!(module.params[1].value, "BASE_DEPTH");
        assert_eq!(module.params[1].const_value, Some(4));
        assert_eq!(module.memories.len(), 1);
        assert_eq!(module.memories[0].name, "data");
        assert_eq!(module.memories[0].elem_ty, Type::UInt(32));
        assert_eq!(module.memories[0].depth, 4);
        assert_eq!(module.memories[0].read_latency, 1);
        assert_eq!(module.memories[0].ports, 2);
        assert_eq!(
            module
                .regs
                .iter()
                .map(|reg| reg.name.as_str())
                .collect::<Vec<_>>(),
            vec![
                "rptr",
                "wptr",
                "count",
                "full_reg",
                "empty_reg",
                "read_data_reg"
            ]
        );

        assert_eq!(
            module
                .drives
                .iter()
                .map(|drive| drive.lhs.as_str())
                .collect::<Vec<_>>(),
            vec!["in.ready", "out.valid", "out.data"]
        );
        assert_eq!(module.drives[0].rhs, "count < DEPTH ? 1 : 0");
        assert!(module.drives.iter().all(|drive| drive.lhs_target.is_some()));
        assert!(module.drives.iter().all(|drive| drive.rhs_expr.is_some()));

        let seq = &module.seqs[0];
        assert_eq!(seq.whens.len(), 2);
        assert_eq!(seq.whens[0].condition, "in.fire");
        assert_eq!(seq.whens[1].condition, "out.fire");
        assert_eq!(seq.whens[0].memory_writes.len(), 1);
        assert_eq!(seq.whens[0].memory_writes[0].memory, "data");
        assert_eq!(seq.whens[0].memory_writes[0].addr, "wptr");
        assert_eq!(seq.whens[0].memory_writes[0].data, "in.data");
        assert_eq!(seq.whens[0].assigns[0].lhs, "wptr");
        assert_eq!(seq.whens[1].assigns[0].lhs, "rptr");
        assert_eq!(seq.assigns.len(), 1);
        assert_eq!(
            seq.assigns[0].rhs,
            "count + (in.fire ? 1 : 0) - (out.fire ? 1 : 0)"
        );
        assert_eq!(seq.memory_reads.len(), 1);
        assert_eq!(seq.memory_reads[0].memory, "data");
        assert_eq!(seq.memory_reads[0].addr, "rptr");
        assert_eq!(seq.memory_reads[0].target_reg, "read_data_reg");
        assert_seq_exprs_are_parsed(seq);
    }

    #[test]
    fn parses_seq_when_guard() {
        let module = parse_module(
            include_str!("../../../examples/ready_valid_when.rvl"),
            "examples/ready_valid_when.rvl",
        )
        .expect("ready/valid when example should parse");

        let seq = &module.seqs[0];
        assert!(seq.assigns.is_empty());
        assert_eq!(seq.whens.len(), 1);
        assert_eq!(seq.whens[0].condition, "in.fire");
        assert!(seq.whens[0].condition_expr.is_some());
        assert_eq!(seq.whens[0].assigns.len(), 1);
        assert_eq!(seq.whens[0].assigns[0].lhs, "seen");
        assert_eq!(seq.whens[0].assigns[0].rhs, "1");
    }

    #[test]
    fn parses_seq_when_else() {
        let module = parse_module(
            include_str!("../../../examples/seq_when_else.rvl"),
            "examples/seq_when_else.rvl",
        )
        .expect("seq_when_else example should parse");

        let seq = &module.seqs[0];
        assert!(seq.assigns.is_empty());
        assert_eq!(seq.whens.len(), 1);
        let when = &seq.whens[0];
        assert_eq!(when.condition, "cond");
        assert!(when.condition_expr.is_some());
        assert!(when.has_else);
        assert_eq!(when.assigns.len(), 1);
        assert_eq!(when.assigns[0].lhs, "state");
        assert_eq!(when.assigns[0].rhs, "a");
        assert_eq!(when.else_assigns.len(), 1);
        assert_eq!(when.else_assigns[0].lhs, "state");
        assert_eq!(when.else_assigns[0].rhs, "b");
    }

    #[test]
    fn parses_seq_else_if_as_nested_else_when() {
        let module = parse_module(
            include_str!("../../../examples/seq_else_if.rvl"),
            "examples/seq_else_if.rvl",
        )
        .expect("seq_else_if example should parse");

        let seq = &module.seqs[0];
        assert_eq!(seq.whens.len(), 1);
        let when = &seq.whens[0];
        assert_eq!(when.condition, "cond");
        assert!(when.has_else);
        assert_eq!(when.assigns.len(), 1);
        assert_eq!(when.else_whens.len(), 1);
        let else_if = &when.else_whens[0];
        assert_eq!(else_if.condition, "alt");
        assert_eq!(else_if.assigns.len(), 1);
        assert!(else_if.has_else);
        assert_eq!(else_if.else_assigns.len(), 1);
        assert_eq!(else_if.else_assigns[0].rhs, "fallback");
    }

    #[test]
    fn parses_seq_when_else_on_closing_line() {
        let module = parse_module(
            r#"
module SameLineElse {
  input clk: clock;
  input rst: reset;
  input cond: bit;
  output y: bit;

  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    when cond {
      r := 1;
    } else {
      r := 0;
    }
  }

  drive y = r;
}
"#,
            "same_line_else.rvl",
        )
        .expect("same-line else should parse");

        let when = &module.seqs[0].whens[0];
        assert!(when.has_else);
        assert_eq!(when.else_assigns.len(), 1);
    }

    #[test]
    fn parses_seq_else_if_on_closing_line() {
        let module = parse_module(
            r#"
module SameLineElseIf {
  input clk: clock;
  input rst: reset;
  input cond: bit;
  input alt: bit;
  output y: bit;

  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    when cond {
      r := 1;
    } else if alt {
      r := 0;
    }
  }

  drive y = r;
}
"#,
            "same_line_else_if.rvl",
        )
        .expect("same-line else-if should parse");

        let when = &module.seqs[0].whens[0];
        assert!(when.has_else);
        assert_eq!(when.else_whens.len(), 1);
        assert_eq!(when.else_whens[0].condition, "alt");
        assert_eq!(when.else_whens[0].assigns.len(), 1);
    }

    #[test]
    fn parses_nested_seq_when() {
        let module = parse_module(
            include_str!("../../../examples/nested_seq_when.rvl"),
            "examples/nested_seq_when.rvl",
        )
        .expect("nested_seq_when example should parse");

        let seq = &module.seqs[0];
        assert!(seq.assigns.is_empty());
        assert_eq!(seq.whens.len(), 1);
        let outer = &seq.whens[0];
        assert_eq!(outer.condition, "cond");
        assert!(outer.assigns.is_empty());
        assert_eq!(outer.whens.len(), 1);
        let inner = &outer.whens[0];
        assert_eq!(inner.condition, "en");
        assert_eq!(inner.assigns.len(), 1);
        assert_eq!(inner.assigns[0].lhs, "state");
        assert_eq!(inner.assigns[0].rhs, "next_value");
    }

    #[test]
    fn parses_seq_match_skeleton() {
        let module = parse_module(
            include_str!("../../../examples/fsm_minimal.rvl"),
            "examples/fsm_minimal.rvl",
        )
        .expect("fsm_minimal match skeleton should parse");

        let seq = &module.seqs[0];
        assert_eq!(seq.matches.len(), 1);
        let seq_match = &seq.matches[0];
        assert_eq!(seq_match.subject, "state");
        assert_eq!(seq_match.arms.len(), 3);
        assert_eq!(seq_match.arms[0].label, "Idle");
        assert!(!seq_match.arms[0].is_default);
        assert_eq!(seq_match.arms[0].assigns.len(), 1);
        assert_eq!(seq_match.arms[0].whens.len(), 1);
        assert_eq!(seq_match.arms[1].label, "Busy");
        assert_eq!(seq_match.arms[1].whens.len(), 1);
        assert_eq!(seq_match.arms[2].label, "default");
        assert!(seq_match.arms[2].is_default);
        assert_eq!(seq_match.arms[2].assigns.len(), 2);
    }

    #[test]
    fn parses_seq_match_branch_memory_operations() {
        let module = parse_module(
            r#"
module MatchMemory {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u32;
  output y: u32;
  enum State {
    Idle,
    Busy,
  }
  reg state: State reset Idle;
  reg rdata: u32 reset 0;
  memory ram: sync_mem<u32, depth=16, read_latency=1, ports=1>;

  seq on rising(clk) reset rst {
    match state {
      Idle => {
        write ram[addr] := wdata when 1;
        read ram[addr] -> rdata;
        state := Busy;
      }
      default => {
        state := Idle;
      }
    }
  }

  drive y = rdata;
}
"#,
            "match_memory.rvl",
        )
        .expect("match branch memory operations should parse as skeleton statements");

        let arm = &module.seqs[0].matches[0].arms[0];
        assert_eq!(arm.memory_writes.len(), 1);
        assert_eq!(arm.memory_reads.len(), 1);
        assert_eq!(arm.assigns.len(), 1);
    }

    #[test]
    fn parses_seq_match_branch_guarded_memory_operations() {
        let module = parse_module(
            include_str!("../../../examples/fsm_memory_guarded.rvl"),
            "examples/fsm_memory_guarded.rvl",
        )
        .expect("guarded match branch memory operations should parse");

        let seq_match = &module.seqs[0].matches[0];
        let idle = &seq_match.arms[0];
        assert_eq!(idle.assigns.len(), 1);
        assert!(idle.memory_writes.is_empty());
        assert!(idle.memory_reads.is_empty());
        assert_eq!(idle.whens.len(), 1);
        assert_eq!(idle.whens[0].condition, "fire");
        assert_eq!(idle.whens[0].memory_writes.len(), 1);
        assert_eq!(idle.whens[0].memory_writes[0].memory, "ram");
        assert_eq!(idle.whens[0].memory_writes[0].addr, "addr");
        assert_eq!(idle.whens[0].memory_writes[0].data, "wdata");
        assert_eq!(
            idle.whens[0].memory_writes[0].enable.as_deref(),
            Some("wen")
        );

        let busy = &seq_match.arms[1];
        assert_eq!(busy.assigns.len(), 1);
        assert_eq!(busy.whens.len(), 1);
        assert_eq!(busy.whens[0].memory_reads.len(), 1);
        assert_eq!(busy.whens[0].memory_reads[0].memory, "ram");
        assert_eq!(busy.whens[0].memory_reads[0].addr, "addr");
        assert_eq!(busy.whens[0].memory_reads[0].target_reg, "rdata");
    }

    #[test]
    fn parses_seq_when_guard_with_memory_operations() {
        let module = parse_module(
            include_str!("../../../examples/guarded_sync_memory.rvl"),
            "examples/guarded_sync_memory.rvl",
        )
        .expect("guarded sync memory example should parse");

        let seq = &module.seqs[0];
        assert!(seq.assigns.is_empty());
        assert!(seq.memory_writes.is_empty());
        assert!(seq.memory_reads.is_empty());
        assert_eq!(seq.whens.len(), 1);
        let when = &seq.whens[0];
        assert_eq!(when.condition, "fire");
        assert!(when.condition_expr.is_some());
        assert!(when.assigns.is_empty());
        assert_eq!(when.memory_writes.len(), 1);
        assert_eq!(when.memory_writes[0].memory, "ram");
        assert_eq!(when.memory_writes[0].addr, "addr");
        assert_eq!(when.memory_writes[0].data, "wdata");
        assert_eq!(when.memory_writes[0].enable.as_deref(), Some("wen"));
        assert_eq!(when.memory_reads.len(), 1);
        assert_eq!(when.memory_reads[0].memory, "ram");
        assert_eq!(when.memory_reads[0].addr, "addr");
        assert_eq!(when.memory_reads[0].target_reg, "rdata");
    }

    #[test]
    fn reports_unsupported_pipeline_syntax_after_stream_ports() {
        let src = "module PipeTest {\n  input clk: clock;\n  input rst: reset;\n  stream in: input ready_valid<u32>;\n  stream out: output ready_valid<u32>;\n  pipeline latency 2 initiation 1 {\n    stage s0 when in.fire { x0 = in.data; }\n  }\n}";
        let err = parse_module(src, "test").expect_err("advanced pipeline syntax should not parse");

        match err {
            ParseError::UnsupportedPipeline { line, text } => {
                assert_eq!(line, 6);
                assert_eq!(text, "pipeline latency 2 initiation 1 {");
            }
            other => panic!("expected UnsupportedPipeline, got {other:?}"),
        }
    }

    #[test]
    fn reports_unsupported_memory_method_call_statement() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_memory_method_statement.rvl"),
            "examples/invalid/unsupported_memory_method_statement.rvl",
        )
        .expect_err("memory method-call statement should be rejected");

        assert!(matches!(
            err,
            ParseError::UnsupportedMemoryMethodCallStatement { .. }
        ));
    }

    #[test]
    fn parses_memory_read_method_call_statement_as_core_read() {
        let module = parse_module(
            r#"module MemoryReadMethodSugar {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  output y: u8;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;

  reg rdata: u8 reset 0;

  seq on rising(clk) reset rst {
    ram.read(addr) -> rdata;
  }

  drive y = rdata;
}
"#,
            "memory_read_method_sugar.rvl",
        )
        .expect("statement-level memory read method should parse as core read");

        let seq = &module.seqs[0];
        assert_eq!(seq.memory_reads.len(), 1);
        assert_eq!(seq.memory_reads[0].memory, "ram");
        assert_eq!(seq.memory_reads[0].addr, "addr");
        assert_eq!(seq.memory_reads[0].target_reg, "rdata");
    }

    #[test]
    fn read_method_rejected_without_target_arrow() {
        let result = parse_module(
            r#"module BadReadMethod {
  input clk: clock;
  input rst: reset;
  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;
  reg rdata: u8 reset 0;
  output y: u8;
  seq on rising(clk) reset rst {
    ram.read(addr);
  }
  drive y = rdata;
}
"#,
            "bad_read_method.rvl",
        );
        assert!(
            result.is_err(),
            "read method without -> target should be rejected"
        );
    }

    #[test]
    fn parses_memory_write_method_call_statement_as_core_write() {
        let module = parse_module(
            r#"module MemoryWriteMethodSugar {
  input clk: clock;
  input rst: reset;
  input addr: u4;
  input wdata: u8;
  output y: u8;

  memory ram: sync_mem<u8, depth=16, read_latency=1, ports=1>;
  reg out: u8 reset 0;

  seq on rising(clk) reset rst {
    ram.write(addr, wdata);
    read ram[addr] -> out;
  }

  drive y = out;
}
"#,
            "memory_write_method_sugar.rvl",
        )
        .expect("statement-level memory write method should parse as core write");

        let seq = &module.seqs[0];
        assert_eq!(seq.memory_writes.len(), 1);
        assert_eq!(seq.memory_writes[0].memory, "ram");
        assert_eq!(seq.memory_writes[0].addr, "addr");
        assert_eq!(seq.memory_writes[0].data, "wdata");
        assert_eq!(seq.memory_writes[0].enable, None);
        assert!(seq.memory_writes[0].addr_expr.is_some());
        assert!(seq.memory_writes[0].data_expr.is_some());
        assert_eq!(seq.memory_reads.len(), 1);
    }

    #[test]
    fn parses_deep_nested_seq_when() {
        let module = parse_module(
            include_str!("../../../examples/deep_nested_seq_when.rvl"),
            "examples/deep_nested_seq_when.rvl",
        )
        .expect("deep nested seq when should parse");

        let seq = &module.seqs[0];
        let outer = &seq.whens[0];
        let middle = &outer.whens[0];
        let inner = &middle.whens[0];
        assert_eq!(outer.condition, "cond");
        assert_eq!(middle.condition, "en");
        assert_eq!(inner.condition, "gate");
        assert_eq!(inner.assigns.len(), 1);
        assert_eq!(inner.assigns[0].lhs, "r");
        assert_eq!(inner.assigns[0].rhs, "1");
    }

    #[test]
    fn parses_nested_seq_when_memory_operations() {
        let module = parse_module(
            include_str!("../../../examples/nested_sync_memory.rvl"),
            "examples/nested_sync_memory.rvl",
        )
        .expect("nested sync memory example should parse");

        let seq = &module.seqs[0];
        let nested = &seq.whens[0].whens[0];
        assert_eq!(nested.condition, "gate");
        assert_eq!(nested.memory_writes.len(), 1);
        assert_eq!(nested.memory_writes[0].memory, "ram");
        assert_eq!(nested.memory_writes[0].addr, "addr");
        assert_eq!(nested.memory_writes[0].data, "wdata");
        assert_eq!(nested.memory_writes[0].enable.as_deref(), Some("wen"));
        assert_eq!(nested.memory_reads.len(), 1);
        assert_eq!(nested.memory_reads[0].memory, "ram");
        assert_eq!(nested.memory_reads[0].addr, "addr");
        assert_eq!(nested.memory_reads[0].target_reg, "rdata");
    }

    #[test]
    fn reports_unsupported_seq_when_else() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_seq_when_else.rvl"),
            "examples/invalid/unsupported_seq_when_else.rvl",
        )
        .expect_err("dangling seq else form should remain unsupported");

        match err {
            ParseError::UnsupportedSeqWhenElse { line, text } => {
                assert_eq!(line, 9);
                assert_eq!(text, "else {");
            }
            other => panic!("expected UnsupportedSeqWhenElse, got {other:?}"),
        }
    }

    #[test]
    fn reports_unsupported_seq_else_if_missing_condition() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_seq_else_if_missing_condition.rvl"),
            "examples/invalid/unsupported_seq_else_if_missing_condition.rvl",
        )
        .expect_err("malformed seq else-if form should remain unsupported");

        match err {
            ParseError::UnsupportedSeqWhenElse { line, text } => {
                assert_eq!(line, 13);
                assert_eq!(text, "else if {");
            }
            other => panic!("expected UnsupportedSeqWhenElse, got {other:?}"),
        }
    }

    #[test]
    fn reports_unsupported_seq_closing_else_if_missing_condition() {
        let err = parse_module(
            include_str!(
                "../../../examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl"
            ),
            "examples/invalid/unsupported_seq_closing_else_if_missing_condition.rvl",
        )
        .expect_err("malformed same-line seq else-if form should remain unsupported");

        match err {
            ParseError::UnsupportedSeqWhenElse { line, text } => {
                assert_eq!(line, 12);
                assert_eq!(text, "} else if {");
            }
            other => panic!("expected UnsupportedSeqWhenElse, got {other:?}"),
        }
    }

    #[test]
    fn reports_malformed_seq_match_arm_as_unsupported_match() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_seq_match.rvl"),
            "examples/invalid/unsupported_seq_match.rvl",
        )
        .expect_err("malformed seq match arm should remain unsupported");

        match err {
            ParseError::UnsupportedSeqMatch { line, text } => {
                assert_eq!(line, 11);
                assert_eq!(text, "0 { r := 0; }");
            }
            other => panic!("expected UnsupportedSeqMatch, got {other:?}"),
        }
    }

    #[test]
    fn reports_malformed_seq_match_as_unsupported_match() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_seq_match_missing_brace.rvl"),
            "examples/invalid/unsupported_seq_match_missing_brace.rvl",
        )
        .expect_err("malformed seq match should remain an unsupported match diagnostic");

        match err {
            ParseError::UnsupportedSeqMatch { line, text } => {
                assert_eq!(line, 10);
                assert_eq!(text, "match state");
            }
            other => panic!("expected UnsupportedSeqMatch, got {other:?}"),
        }
    }

    #[test]
    fn reports_seq_match_expression_subject_as_unsupported_match() {
        let err = parse_module(
            r#"
module BadMatchSubject {
  input clk: clock;
  input rst: reset;
  input state: u2;
  output y: bit;
  reg r: bit reset 0;

  seq on rising(clk) reset rst {
    match state + 1 {
    }
  }

  drive y = r;
}
"#,
            "bad_match_subject.rvl",
        )
        .expect_err("non-ident match subject should remain unsupported");

        match err {
            ParseError::UnsupportedSeqMatch { line, text } => {
                assert_eq!(line, 10);
                assert_eq!(text, "match state + 1 {");
            }
            other => panic!("expected UnsupportedSeqMatch, got {other:?}"),
        }
    }

    #[test]
    fn parses_module_scope_enum_decl_skeleton() {
        let module = parse_module(
            r#"module EnumSkeleton {
  enum State {
    Idle,
    Busy,
  }

  output y: bit;
  drive y = 0;
}
"#,
            "enum_skeleton.rvl",
        )
        .expect("module-scope enum declaration skeleton should parse");

        assert_eq!(module.enums.len(), 1);
        assert_eq!(module.enums[0].name, "State");
        assert_eq!(
            module.enums[0]
                .variants
                .iter()
                .map(|variant| variant.name.as_str())
                .collect::<Vec<_>>(),
            vec!["Idle", "Busy"]
        );
    }

    #[test]
    fn parses_module_scope_param_decl_skeleton() {
        let module = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 16;

  output y: bit;
  drive y = 0;
}
"#,
            "param_skeleton.rvl",
        )
        .expect("module-scope param declaration skeleton should parse");

        assert_eq!(module.params.len(), 1);
        assert_eq!(module.params[0].name, "DEPTH");
        assert_eq!(module.params[0].ty, Type::UInt(32));
        assert_eq!(module.params[0].value, "16");
        assert_eq!(
            module.params[0].value_expr,
            Some(Expr::IntLiteral("16".to_string()))
        );
        assert_eq!(module.params[0].const_value, Some(16));
    }

    #[test]
    fn parses_param_expression_decl_skeleton() {
        let module = parse_module(
            r#"module ParamExpressionSkeleton {
  param BASE: u32 = 3;
  param DEPTH: u32 = BASE + 1;

  output y: bit;
  drive y = 0;
}
"#,
            "param_expression_skeleton.rvl",
        )
        .expect("limited param expression declarations should parse");

        assert_eq!(module.params.len(), 2);
        assert_eq!(module.params[1].name, "DEPTH");
        assert_eq!(module.params[1].value, "BASE + 1");
        assert!(matches!(
            module.params[1].value_expr,
            Some(Expr::Binary {
                op: BinaryOp::Add,
                ..
            })
        ));
        assert_eq!(module.params[1].const_value, Some(4));
    }

    #[test]
    fn parses_multiplicative_param_expression_decl_skeleton() {
        let module = parse_module(
            r#"module ParamExpressionSkeleton {
  param BASE: u32 = 6;
  param PRODUCT: u32 = BASE * 4;
  param QUOTIENT: u32 = PRODUCT / 3;
  param REMAINDER: u32 = PRODUCT % 5;
  param MIXED: u32 = BASE + 2 * 3;

  output y: bit;
  drive y = 0;
}
"#,
            "param_expression_skeleton.rvl",
        )
        .expect("limited multiplicative param expression declarations should parse");

        assert_eq!(module.params.len(), 5);
        assert_eq!(module.params[1].const_value, Some(24));
        assert_eq!(module.params[2].const_value, Some(8));
        assert_eq!(module.params[3].const_value, Some(4));
        assert_eq!(module.params[4].const_value, Some(12));
        assert!(matches!(
            module.params[4].value_expr,
            Some(Expr::Binary {
                op: BinaryOp::Add,
                ..
            })
        ));
    }

    #[test]
    fn parses_based_param_literal_expression_decl_skeleton() {
        let module = parse_module(
            r#"module ParamLiteralSkeleton {
  param HEX: u32 = 8'h0f;
  param BIN: u32 = 0b1010;
  param UNSIZED_HEX: u32 = 0x10;
  param SIGNED_POS: u32 = 8'sh7f;
  param MIXED: u32 = HEX + BIN + UNSIZED_HEX;

  output y: bit;
  drive y = 0;
}
"#,
            "param_literal_skeleton.rvl",
        )
        .expect("based param literal declarations should parse");

        assert_eq!(module.params.len(), 5);
        assert_eq!(module.params[0].const_value, Some(15));
        assert_eq!(
            module.params[0].value_expr,
            Some(Expr::IntLiteral("8'h0f".to_string()))
        );
        assert_eq!(module.params[1].const_value, Some(10));
        assert_eq!(module.params[2].const_value, Some(16));
        assert_eq!(module.params[3].const_value, Some(127));
        assert_eq!(module.params[4].const_value, Some(41));
    }

    #[test]
    fn parses_param_vector_width_types() {
        let module = parse_module(
            r#"module ParamVectorWidth {
  param WIDTH: u32 = 8;
  param DEPTH: u32 = 4;
  input a: uWIDTH;
  output y: iWIDTH;
  stream in: input ready_valid<uWIDTH>;
  reg acc: uWIDTH reset 0;
  wire tmp: iWIDTH;
  memory ram: sync_mem<uWIDTH, depth=DEPTH, read_latency=1, ports=1>;

  drive y = tmp;
}
"#,
            "param_vector_width.rvl",
        )
        .expect("prior constant params should resolve vector widths");

        assert_eq!(module.ports[0].ty, Type::UInt(8));
        assert_eq!(module.ports[1].ty, Type::Int(8));
        assert_eq!(module.streams[0].payload_ty, Type::UInt(8));
        assert_eq!(module.regs[0].ty, Type::UInt(8));
        assert_eq!(module.wires[0].ty, Type::Int(8));
        assert_eq!(module.memories[0].elem_ty, Type::UInt(8));
        assert_eq!(module.memories[0].depth, 4);
    }

    #[test]
    fn preserves_custom_type_names_that_look_like_unsigned_prefixes() {
        let module = parse_module(
            r#"module CustomTypePrefix {
  input a: uPayload;
}
"#,
            "custom_type_prefix.rvl",
        )
        .expect("custom type identifiers should not be forced into param width syntax");

        assert_eq!(module.ports[0].ty, Type::Custom("uPayload".to_string()));
    }

    #[test]
    fn rejects_forward_param_expression_decl_skeleton() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = BASE + 1;
  param BASE: u32 = 3;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("param expressions should only reference earlier params");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamExpression { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_zero_param_vector_width_type() {
        let err = parse_module(
            r#"module ParamBadVectorWidth {
  param WIDTH: u32 = 0;
  input a: uWIDTH;
}
"#,
            "param_bad_vector_width.rvl",
        )
        .expect_err("param vector widths must be positive");

        assert!(matches!(
            err,
            ParseError::InvalidParamWidth {
                line: 3,
                ref name,
                value: 0,
                ..
            } if name == "WIDTH"
        ));
    }

    #[test]
    fn rejects_self_referential_param_expression_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = DEPTH + 1;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("param expressions should reject self references");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamCycle {
                line: 2,
                ref name,
                ..
            } if name == "DEPTH"
        ));
    }

    #[test]
    fn rejects_overflowing_param_expression_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 4294967295 + 1;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("param expressions should reject u32 overflow");

        assert!(matches!(
            err,
            ParseError::ParamConstOverflow { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_overflowing_multiplicative_param_expression_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 65536 * 65536;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("multiplicative param expressions should reject u32 overflow");

        assert!(matches!(
            err,
            ParseError::ParamConstOverflow { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_negative_signed_param_literal_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param BAD: u32 = 8'shff;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("negative signed param literals should stay unsupported");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamExpression { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_param_literal_that_exceeds_declared_width() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param BAD: u32 = 4'hff;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("param literals should respect their declared literal width");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamExpression { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_overflowing_based_param_literal_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param BAD: u32 = 33'h1_0000_0000;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("based param literals should reject u32 overflow");

        assert!(matches!(
            err,
            ParseError::ParamConstOverflow { line: 2, .. }
        ));
    }

    #[test]
    fn rejects_divide_by_zero_param_expression_decl() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 8 / 0;
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("param expressions should reject division by zero");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamExpression { line: 2, .. }
        ));
    }

    #[test]
    fn parses_log2ceil_param_expression_decl_skeleton() {
        let module = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 16;
  param ADDR_W: u32 = log2ceil(DEPTH);
  param ALT_W: u32 = clog2(DEPTH);
}
"#,
            "param_skeleton.rvl",
        )
        .expect("limited log2ceil param expression should parse");

        assert_eq!(module.params.len(), 3);
        assert_eq!(module.params[1].name, "ADDR_W");
        assert_eq!(module.params[1].const_value, Some(4));
        assert!(matches!(
            module.params[1].value_expr,
            Some(Expr::Call { ref callee, .. }) if callee == "log2ceil"
        ));
        assert_eq!(module.params[2].name, "ALT_W");
        assert_eq!(module.params[2].const_value, Some(4));
    }

    #[test]
    fn rejects_zero_log2ceil_param_expression_decl_skeleton() {
        let err = parse_module(
            r#"module ParamSkeleton {
  param DEPTH: u32 = 0;
  param ADDR_W: u32 = log2ceil(DEPTH);
}
"#,
            "param_skeleton.rvl",
        )
        .expect_err("log2ceil(0) should remain invalid");

        assert!(matches!(
            err,
            ParseError::UnsupportedParamExpression { line: 3, .. }
        ));
    }

    #[test]
    fn reports_unsupported_enum_decl() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unsupported_enum_decl.rvl"),
            "examples/invalid/unsupported_enum_decl.rvl",
        )
        .expect_err("enum declarations should remain unsupported");

        match err {
            ParseError::UnsupportedEnumDecl { line, text } => {
                assert_eq!(line, 2);
                assert_eq!(text, "enum State {");
            }
            other => panic!("expected UnsupportedEnumDecl, got {other:?}"),
        }
    }

    #[test]
    fn reports_unterminated_enum_decl() {
        let err = parse_module(
            include_str!("../../../examples/invalid/unterminated_enum_decl.rvl"),
            "examples/invalid/unterminated_enum_decl.rvl",
        )
        .expect_err("unterminated enum declarations should be diagnosed");

        assert!(matches!(err, ParseError::UnterminatedEnum));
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
        assert!(matches!(
            module.assertions[0].property_expr,
            Some(Expr::Unary {
                op: UnaryOp::Not,
                ..
            })
        ));
        assert_eq!(module.drives[0].lhs, "y");
        assert_eq!(module.drives[0].rhs, "tmp");
    }

    #[test]
    fn parsed_module_carries_internal_rhs_exprs_when_supported() {
        let module = parse_module(
            include_str!("../../../examples/saturating_add.rvl"),
            "examples/saturating_add.rvl",
        )
        .expect("saturating_add example should parse");

        let comb = &module.combs[0];
        assert!(comb.assigns.iter().all(|assign| assign.rhs_expr.is_some()));
        assert!(module.drives.iter().all(|drive| drive.rhs_expr.is_some()));

        let sum = &comb.assigns[0];
        assert_eq!(
            sum.rhs_expr,
            Some(Expr::Binary {
                op: BinaryOp::Add,
                lhs: boxed(Expr::Call {
                    callee: "zext".to_string(),
                    args: vec![
                        Expr::Ident("a".to_string()),
                        Expr::IntLiteral("9".to_string())
                    ],
                }),
                rhs: boxed(Expr::Call {
                    callee: "zext".to_string(),
                    args: vec![
                        Expr::Ident("b".to_string()),
                        Expr::IntLiteral("9".to_string())
                    ],
                }),
            })
        );
    }

    #[test]
    fn parsed_module_carries_field_access_rhs_expr() {
        let module = parse_module(
            "module FieldAccess {\n  input in_valid: bit;\n  output y: bit;\n\n  drive y = in.ready;\n}\n",
            "field_access.rvl",
        )
        .expect("module parser should preserve field access AST");

        assert_eq!(module.drives[0].rhs, "in.ready");
        assert_eq!(
            module.drives[0].rhs_expr,
            Some(Expr::FieldAccess {
                base: boxed(Expr::Ident("in".to_string())),
                field: "ready".to_string(),
            })
        );
    }

    #[test]
    fn parsed_module_carries_method_call_rhs_expr() {
        let module = parse_module(
            "module MethodCall {\n  input ram: u8;\n  input addr: u4;\n  output y: u8;\n\n  drive y = ram.read(addr);\n}\n",
            "method_call.rvl",
        )
        .expect("module parser should preserve method call AST");

        assert_eq!(module.drives[0].rhs, "ram.read(addr)");
        assert_eq!(
            module.drives[0].rhs_expr,
            Some(Expr::MethodCall {
                receiver: boxed(Expr::Ident("ram".to_string())),
                method: "read".to_string(),
                args: vec![Expr::Ident("addr".to_string())],
            })
        );
    }

    #[test]
    fn parsed_module_carries_field_access_lhs_target() {
        let module = parse_module(
            "module FieldTarget {\n  input ready: bit;\n\n  drive in.ready = ready;\n}\n",
            "field_target.rvl",
        )
        .expect("module parser should preserve field target AST");

        assert_eq!(module.drives[0].lhs, "in.ready");
        assert_eq!(
            module.drives[0].lhs_target,
            Some(TargetRef::FieldAccess {
                base: Box::new(TargetRef::Ident("in".to_string())),
                field: "ready".to_string(),
            })
        );
    }

    #[test]
    fn parses_counter_rhs_expression_ast() {
        let expr = parse_expr("en ? count + 1 : count").expect("counter RHS should parse");

        assert_eq!(
            expr,
            Expr::Ternary {
                cond: boxed(Expr::Ident("en".to_string())),
                when_true: boxed(Expr::Binary {
                    op: BinaryOp::Add,
                    lhs: boxed(Expr::Ident("count".to_string())),
                    rhs: boxed(Expr::IntLiteral("1".to_string())),
                }),
                when_false: boxed(Expr::Ident("count".to_string())),
            }
        );
    }

    #[test]
    fn expression_report_parses_multiline_expression_with_source_span() {
        let report = parse_expr_report("a &&\n  b ? zext(x, 9) : trunc(y, 8)", "expr_report.rvl");

        assert!(report.diagnostics.is_empty());
        assert_eq!(report.span.file, "expr_report.rvl");
        assert_eq!(report.span.line, 1);
        assert_eq!(report.span.column, 1);
        assert!(matches!(report.expr, Some(Expr::Ternary { .. })));
    }

    #[test]
    fn expression_report_uses_token_layer_for_sized_literals() {
        let report = parse_expr_report("8'hff", "literal.rvl");

        assert!(report.diagnostics.is_empty());
        assert_eq!(report.expr, Some(Expr::IntLiteral("8'hff".to_string())));
    }

    #[test]
    fn expression_report_recovers_trailing_operator_with_span() {
        let report = parse_expr_report("a := b", "bad_expr.rvl");

        assert!(report.expr.is_none());
        assert_eq!(report.diagnostics.len(), 1);
        let diagnostic = &report.diagnostics[0];
        assert_eq!(diagnostic.code, "RVL_EXPR_TRAILING_TOKEN");
        assert_eq!(diagnostic.span.line, 1);
        assert_eq!(diagnostic.span.column, 3);
        assert!(diagnostic.message.contains("`:=`"));
    }

    #[test]
    fn expression_report_recovers_unexpected_token_across_lines() {
        let report = parse_expr_report("a +\n;", "bad_multiline_expr.rvl");

        assert!(report.expr.is_none());
        assert_eq!(report.diagnostics.len(), 1);
        let diagnostic = &report.diagnostics[0];
        assert_eq!(diagnostic.code, "RVL_EXPR_UNEXPECTED_TOKEN");
        assert_eq!(diagnostic.span.line, 2);
        assert_eq!(diagnostic.span.column, 1);
        assert!(diagnostic.message.contains("`;`"));
    }

    #[test]
    fn parses_width_helper_calls_and_comparisons() {
        let sum = parse_expr("zext(a, 9) + zext(b, 9)").expect("helper calls should parse");
        assert_eq!(
            sum,
            Expr::Binary {
                op: BinaryOp::Add,
                lhs: boxed(Expr::Call {
                    callee: "zext".to_string(),
                    args: vec![
                        Expr::Ident("a".to_string()),
                        Expr::IntLiteral("9".to_string())
                    ],
                }),
                rhs: boxed(Expr::Call {
                    callee: "zext".to_string(),
                    args: vec![
                        Expr::Ident("b".to_string()),
                        Expr::IntLiteral("9".to_string())
                    ],
                }),
            }
        );

        let overflow = parse_expr("sum > 255").expect("comparison should parse");
        assert_eq!(
            overflow,
            Expr::Binary {
                op: BinaryOp::Gt,
                lhs: boxed(Expr::Ident("sum".to_string())),
                rhs: boxed(Expr::IntLiteral("255".to_string())),
            }
        );

        let truncated =
            parse_expr("overflow ? 255 : trunc(sum, 8)").expect("ternary helper should parse");
        assert_eq!(
            truncated,
            Expr::Ternary {
                cond: boxed(Expr::Ident("overflow".to_string())),
                when_true: boxed(Expr::IntLiteral("255".to_string())),
                when_false: boxed(Expr::Call {
                    callee: "trunc".to_string(),
                    args: vec![
                        Expr::Ident("sum".to_string()),
                        Expr::IntLiteral("8".to_string()),
                    ],
                }),
            }
        );
    }

    #[test]
    fn parses_boolean_operators_with_expected_precedence() {
        let expr = parse_expr("!busy && count != 0 || done").expect("boolean RHS should parse");

        assert_eq!(
            expr,
            Expr::Binary {
                op: BinaryOp::Or,
                lhs: boxed(Expr::Binary {
                    op: BinaryOp::And,
                    lhs: boxed(Expr::Unary {
                        op: UnaryOp::Not,
                        expr: boxed(Expr::Ident("busy".to_string())),
                    }),
                    rhs: boxed(Expr::Binary {
                        op: BinaryOp::NotEq,
                        lhs: boxed(Expr::Ident("count".to_string())),
                        rhs: boxed(Expr::IntLiteral("0".to_string())),
                    }),
                }),
                rhs: boxed(Expr::Ident("done".to_string())),
            }
        );
    }

    #[test]
    fn parses_arithmetic_shift_and_bitwise_precedence() {
        let expr = parse_expr("~a & b | c ^ d << 1 + e * 2")
            .expect("extended operator expression should parse");

        assert_eq!(
            expr,
            Expr::Binary {
                op: BinaryOp::BitOr,
                lhs: boxed(Expr::Binary {
                    op: BinaryOp::BitAnd,
                    lhs: boxed(Expr::Unary {
                        op: UnaryOp::BitNot,
                        expr: boxed(Expr::Ident("a".to_string())),
                    }),
                    rhs: boxed(Expr::Ident("b".to_string())),
                }),
                rhs: boxed(Expr::Binary {
                    op: BinaryOp::BitXor,
                    lhs: boxed(Expr::Ident("c".to_string())),
                    rhs: boxed(Expr::Binary {
                        op: BinaryOp::Shl,
                        lhs: boxed(Expr::Ident("d".to_string())),
                        rhs: boxed(Expr::Binary {
                            op: BinaryOp::Add,
                            lhs: boxed(Expr::IntLiteral("1".to_string())),
                            rhs: boxed(Expr::Binary {
                                op: BinaryOp::Mul,
                                lhs: boxed(Expr::Ident("e".to_string())),
                                rhs: boxed(Expr::IntLiteral("2".to_string())),
                            }),
                        }),
                    }),
                }),
            }
        );
    }

    #[test]
    fn parses_field_access_expression_ast() {
        let expr = parse_expr("!in.valid || out.ready").expect("field access should parse");

        assert_eq!(
            expr,
            Expr::Binary {
                op: BinaryOp::Or,
                lhs: boxed(Expr::Unary {
                    op: UnaryOp::Not,
                    expr: boxed(Expr::FieldAccess {
                        base: boxed(Expr::Ident("in".to_string())),
                        field: "valid".to_string(),
                    }),
                }),
                rhs: boxed(Expr::FieldAccess {
                    base: boxed(Expr::Ident("out".to_string())),
                    field: "ready".to_string(),
                }),
            }
        );
    }

    #[test]
    fn parses_method_call_expression_ast() {
        let expr = parse_expr("ram.read(addr, idx + 1)").expect("method call should parse");

        assert_eq!(
            expr,
            Expr::MethodCall {
                receiver: boxed(Expr::Ident("ram".to_string())),
                method: "read".to_string(),
                args: vec![
                    Expr::Ident("addr".to_string()),
                    Expr::Binary {
                        op: BinaryOp::Add,
                        lhs: boxed(Expr::Ident("idx".to_string())),
                        rhs: boxed(Expr::IntLiteral("1".to_string())),
                    },
                ],
            }
        );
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
    fn reports_reserved_property_and_qor_blocks_as_specific_parse_errors() {
        let property_err = parse_module(
            "module ReservedProperty {\n  input clk: clock;\n  property hold {\n    always clk;\n  }\n}\n",
            "reserved_property.rvl",
        )
        .expect_err("property block should stay reserved in the public parser");
        assert!(matches!(
            property_err,
            ParseError::UnsupportedProperty { line: 3, .. }
        ));

        let qor_err = parse_module(
            "module ReservedQor {\n  input clk: clock;\n  qor {\n    target_fmax: 200;\n  }\n}\n",
            "reserved_qor.rvl",
        )
        .expect_err("qor block should stay reserved in the public parser");
        assert!(matches!(
            qor_err,
            ParseError::UnsupportedQor { line: 3, .. }
        ));
    }

    #[test]
    fn reports_reserved_stage_and_tune_blocks_as_specific_parse_errors() {
        let stage_err = parse_module(
            "module ReservedStage {\n  input clk: clock;\n  stage s0 {\n    x = clk;\n  }\n}\n",
            "reserved_stage.rvl",
        )
        .expect_err("stage block should stay reserved in the public parser");
        assert!(matches!(
            stage_err,
            ParseError::UnsupportedStage { line: 3, .. }
        ));

        let tune_err = parse_module(
            "module ReservedTune {\n  input clk: clock;\n  tune {\n    area: 10;\n  }\n}\n",
            "reserved_tune.rvl",
        )
        .expect_err("tune block should stay reserved in the public parser");
        assert!(matches!(
            tune_err,
            ParseError::UnsupportedTune { line: 3, .. }
        ));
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
                ParseError::UnsupportedPipeline {
                    line: 9,
                    text: "pipeline latency 2 initiation 1 {".to_string(),
                },
                "RVL0005",
                "pipeline blocks are not supported at line 9: pipeline latency 2 initiation 1 {",
                Some(9),
            ),
            (
                ParseError::UnsupportedProperty {
                    line: 10,
                    text: "property hold {".to_string(),
                },
                "RVL0012",
                "property blocks are not supported at line 10: property hold {",
                Some(10),
            ),
            (
                ParseError::UnsupportedQor {
                    line: 11,
                    text: "qor {".to_string(),
                },
                "RVL0013",
                "qor blocks are not supported at line 11: qor {",
                Some(11),
            ),
            (
                ParseError::UnsupportedStage {
                    line: 12,
                    text: "stage s0 {".to_string(),
                },
                "RVL0014",
                "stage blocks are not supported at line 12: stage s0 {",
                Some(12),
            ),
            (
                ParseError::UnsupportedTune {
                    line: 13,
                    text: "tune {".to_string(),
                },
                "RVL0015",
                "tune blocks are not supported at line 13: tune {",
                Some(13),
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
            (
                ParseError::UnsupportedEnumDecl {
                    line: 7,
                    text: "enum State {".to_string(),
                },
                "RVL0008",
                "enum declarations are not supported at line 7: enum State {",
                Some(7),
            ),
            (
                ParseError::UnsupportedMemoryMethodCallStatement {
                    line: 12,
                    text: "ram.read(addr);".to_string(),
                },
                "RVL0010",
                "memory method-call statements are not supported at line 12: ram.read(addr);",
                Some(12),
            ),
            (
                ParseError::UnterminatedEnum,
                "RVL0009",
                "unterminated enum block",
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
            Some("Use the current module/port/stream/reg/seq/drive subset.")
        );
        assert_eq!(
            diagnostic.span.expect("BadLine should include a span").line,
            6
        );
    }
}
