//! Streaming & parallel Lean 4 static scanner (CP001..CP005).
//!
//! Zero global token retention: each file is streamed inside a bounded worker thread
//! (`std::thread::scope`) and immediately reduced to findings, declaration counts,
//! import edges, and its SHA-256 digest.

use crate::policy::{
    CoverageLevel, ExecutionStatus, PolicyProfile, PolicyVerdict, SemanticStatus, SignalClass,
    classify_signal, evaluate_policy,
};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, BTreeSet, VecDeque};
#[cfg(not(target_arch = "wasm32"))]
use std::fs;
#[cfg(not(target_arch = "wasm32"))]
use std::io;
#[cfg(not(target_arch = "wasm32"))]
use std::path::{Path, PathBuf};
#[cfg(not(target_arch = "wasm32"))]
use std::thread;

/// Minimum safe Lean 4 toolchain version (fixes CVE-2026-72844 / CVE-2026-72711).
pub const MIN_SAFE_LEAN_VERSION: (u32, u32, u32) = (4, 32, 2);

/// Attributes that replace or bypass kernel-verified definitions.
const FORBIDDEN_ATTRIBUTES: &[&str] = &["implemented_by", "extern", "csimp", "init"];

/// Identifiers that weaken, bypass, or extend the kernel TCB wherever they appear.
const FORBIDDEN_KEYWORDS: &[&str] = &[
    "sorry",
    "admit",
    "axiom",
    "unsafe",
    "partial",
    "native_decide",
    "sorryAx",
    "ofReduceBool",
    "ofReduceNat",
    "trustCompiler",
    "unsafeCast",
    "unsafeIO",
    "lcProof",
    "skipKernelTC",
    "addDeclWithoutChecking",
    "byAsSorry",
    "initialize",
    "builtin_initialize",
];

/// Commands that can declare custom tokens containing quotes or comment openers.
const SYNTAX_COMMANDS: &[&str] = &[
    "notation",
    "notation3",
    "infix",
    "infixl",
    "infixr",
    "prefix",
    "postfix",
    "syntax",
    "macro",
    "elab",
];

/// Built-in unauthorized / kernel-bypass imports.
#[cfg(not(target_arch = "wasm32"))]
const FORBIDDEN_IMPORTS: &[&str] = &[
    "Lean.Util.Sorry",
    "Lean.Compiler.IR",
    "Lean.Compiler.FFI",
    "Lean.Elab.Tactic.Decide",
];

/// Lean declaration introducers tracked by CP004.
const DECLARATION_KINDS: &[&str] = &[
    "theorem",
    "lemma",
    "def",
    "abbrev",
    "structure",
    "inductive",
    "class",
    "opaque",
    "constant",
    "coinductive",
];

const DECLARATION_MODIFIERS: &[&str] = &[
    "private",
    "protected",
    "noncomputable",
    "partial",
    "unsafe",
    "scoped",
    "local",
    "nonrec",
];

const NON_IMPORT_KEYWORDS: &[&str] = &[
    "open",
    "namespace",
    "section",
    "theorem",
    "lemma",
    "def",
    "abbrev",
    "structure",
    "inductive",
    "class",
    "opaque",
    "constant",
    "coinductive",
    "axiom",
    "set_option",
    "universe",
    "variable",
    "attribute",
    "private",
    "protected",
    "noncomputable",
    "unsafe",
    "partial",
    "end",
    "import",
    "where",
    "by",
    "in",
    "let",
    "have",
    "show",
    "from",
    "match",
    "with",
    "if",
    "then",
    "else",
    "example",
    "instance",
];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Severity {
    Error,
    Warning,
    Note,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Finding {
    pub rule_id: String,
    pub code: String,
    pub severity: Severity,
    pub file: String,
    pub line: usize,
    pub column: usize,
    pub message: String,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct DeclarationInventory {
    pub by_kind: BTreeMap<String, usize>,
    pub total_theorems_and_lemmas: usize,
    pub total: usize,
}

#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct ImportGraph {
    /// Direct imports per local module.
    pub direct: BTreeMap<String, Vec<String>>,
    /// Transitive closure of imports per local module.
    pub transitive: BTreeMap<String, Vec<String>>,
    /// Detected import cycles (each cycle is a sequence of module names).
    pub cycles: Vec<Vec<String>>,
}

#[derive(Debug, Clone)]
pub struct ScanConfig {
    pub policy: PolicyProfile,
    /// Optional allow-list of import prefixes (if `Some`, any import not matching a prefix
    /// and not a local module is flagged as `UNAUTHORIZED_IMPORT`).
    pub allowed_import_prefixes: Option<Vec<String>>,
    pub max_threads: Option<usize>,
}

impl Default for ScanConfig {
    fn default() -> Self {
        Self {
            policy: PolicyProfile::Strict,
            allowed_import_prefixes: None,
            max_threads: None,
        }
    }
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ScanReport {
    pub root: String,
    pub policy_profile: PolicyProfile,
    pub lean_toolchain: Option<String>,
    pub lean_toolchain_sha256: Option<String>,
    pub sources_sha256: String,
    pub files_scanned: usize,
    pub declarations: DeclarationInventory,
    pub imports: ImportGraph,
    pub findings: Vec<Finding>,
    pub verdict: PolicyVerdict,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Kind {
    LineComment,
    BlockComment,
    Str,
    InterpolatedStr,
    Other,
}

struct Lexeme {
    kind: Kind,
    end: usize,
    ambiguous: bool,
}

/// Result of stripping comments and non-interpolated string literals from a Lean source.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LeanScan {
    pub text: String,
    pub ambiguous: bool,
}

fn char_literal_end(src: &str, at: usize) -> Option<usize> {
    let mut chars = src[at..].chars();
    if chars.next() != Some('\'') {
        return None;
    }
    match chars.next()? {
        '\\' => {
            let hex_digits = match chars.next()? {
                'x' => 2,
                'u' => 4,
                _ => 0,
            };
            for _ in 0..hex_digits {
                chars.next().filter(char::is_ascii_hexdigit)?;
            }
        }
        '\'' => return None,
        _ => {}
    }
    (chars.next()? == '\'').then(|| src.len() - chars.as_str().len())
}

fn lex_string(src: &str, at: usize, interpolated: bool) -> Result<Lexeme, &'static str> {
    const HIDES_BRACE: &[&str] = &["'{'", "'}'", "«", "/-", "--"];
    let mut pos = at + 1;
    let mut depth = 0usize;
    let mut ambiguous = false;
    while let Some(c) = src[pos..].chars().next() {
        match c {
            '"' => {
                return Ok(Lexeme {
                    kind: if interpolated {
                        Kind::InterpolatedStr
                    } else {
                        Kind::Str
                    },
                    end: pos + 1,
                    ambiguous: ambiguous || (interpolated && depth > 0),
                });
            }
            '\\' => {
                pos += 1 + src[pos + 1..].chars().next().map_or(0, char::len_utf8);
                continue;
            }
            _ if interpolated
                && depth > 0
                && HIDES_BRACE.iter().any(|h| src[pos..].starts_with(h)) =>
            {
                ambiguous = true;
            }
            '{' if interpolated => depth += 1,
            '}' if interpolated => depth = depth.saturating_sub(1),
            _ => {}
        }
        pos += c.len_utf8();
    }
    Err("unclosed Lean string literal")
}

fn raw_string_end(src: &str, at: usize) -> Result<Option<usize>, &'static str> {
    let after_r = &src[at + 1..];
    let hashes = after_r.bytes().take_while(|&b| b == b'#').count();
    if after_r.as_bytes().get(hashes) != Some(&b'"') {
        return Ok(None);
    }
    let body_start = at + 1 + hashes + 1;
    let close = format!("\"{}", "#".repeat(hashes));
    let Some(len) = src[body_start..].find(&close) else {
        return Err("unclosed Lean raw string literal");
    };
    if hashes == 0 && src[body_start..body_start + len].ends_with('\\') {
        return Err("ambiguous backslash-before-quote in raw string r\"...\"");
    }
    Ok(Some(body_start + len + close.len()))
}

fn block_comment_end(src: &str, at: usize) -> Result<usize, &'static str> {
    let bytes = src.as_bytes();
    let mut depth = 1usize;
    let mut i = at + 2;
    while i + 1 < bytes.len() {
        match &bytes[i..i + 2] {
            b"/-" => {
                depth += 1;
                i += 2;
            }
            b"-/" => {
                depth -= 1;
                i += 2;
                if depth == 0 {
                    return Ok(i);
                }
            }
            _ => i += 1,
        }
    }
    Err("unclosed Lean block comment")
}

/// Returns true if `tok` is a standard Lean 4 radix integer literal (`0x...`, `0b...`, `0o...`).
fn is_lean_radix_literal(tok: &str) -> bool {
    let Some(rest) = tok.strip_prefix('0') else {
        return false;
    };
    let mut chars = rest.chars();
    let Some(prefix) = chars.next() else {
        return false;
    };
    let digits = chars.as_str();
    let is_valid_digit = match prefix {
        'x' | 'X' => |c: char| c.is_ascii_hexdigit(),
        'b' | 'B' => |c: char| matches!(c, '0' | '1'),
        'o' | 'O' => |c: char| matches!(c, '0'..='7'),
        _ => return false,
    };
    let mut saw_digit = false;
    for ch in digits.chars() {
        if ch == '_' {
            continue;
        }
        if !is_valid_digit(ch) {
            return false;
        }
        saw_digit = true;
    }
    saw_digit
}

/// Returns true if a char literal at `at..end` encloses a quote or escape (`"` or `\`)
/// that could alter string/comment boundaries if misparsed as non-char syntax.
fn char_literal_affects_boundaries(src: &str, at: usize, end: usize) -> bool {
    let inner = &src[at + 1..end - 1];
    inner.contains('"') || inner.contains('\\')
}

fn next_lexeme(src: &str, at: usize, prev: Option<char>) -> Result<Lexeme, &'static str> {
    let rest = &src[at..];
    let first = rest.chars().next().unwrap_or_default();
    let after_space = prev.is_none_or(char::is_whitespace);
    let (kind, end, ambiguous) = if rest.starts_with("/-") {
        let ambiguous = !after_space || rest.starts_with("/--/");
        (Kind::BlockComment, block_comment_end(src, at)?, ambiguous)
    } else if rest.starts_with("--") {
        let end = rest.find('\n').map_or(src.len(), |n| at + n);
        (Kind::LineComment, end, !after_space)
    } else if first == '«' {
        let len = rest
            .find('»')
            .ok_or("unclosed Lean quoted identifier «...»")?;
        (Kind::Other, at + len + '»'.len_utf8(), false)
    } else if first == '"' {
        let interpolated = prev == Some('!');
        return lex_string(src, at, interpolated);
    } else if let Some(end) = char_literal_end(src, at) {
        let opens_term = after_space || prev.is_some_and(|c| "([{⟨,".contains(c));
        if prev == Some(']') && !char_literal_affects_boundaries(src, at, end) {
            // Lean 4 `GetElem` bounds-proof tick: `xs[i]'h'` starts with `]` followed by `'`.
            (Kind::Other, at + 1, false)
        } else {
            let amb = !opens_term && char_literal_affects_boundaries(src, at, end);
            (Kind::Other, end, amb)
        }
    } else if let Some(after) = rest.strip_prefix("''") {
        (Kind::Other, at + 2, after.starts_with('\''))
    } else if first == 'r'
        && let Some(end) = raw_string_end(src, at)?
    {
        (Kind::Str, end, prev == Some('.'))
    } else if first.is_ascii_digit() {
        let len = rest
            .find(|c: char| !(c.is_ascii_alphanumeric() || c == '_'))
            .unwrap_or(rest.len());
        let tok = &rest[..len];
        let trailing = &rest[len..];
        let is_lean_bitvec = trailing.starts_with('#') && is_lean_radix_literal(tok);
        let ambiguous = !is_lean_bitvec
            && !tok.bytes().all(|b| b.is_ascii_digit())
            && trailing.starts_with(['\'', '"', '#']);
        (Kind::Other, at + len, ambiguous)
    } else if first.is_alphabetic() || first == '_' {
        let mut ambiguous = false;
        let mut end = at;
        for c in rest.chars() {
            if c == '\'' {
                if let Some(cl_end) = char_literal_end(src, end) {
                    ambiguous |= char_literal_affects_boundaries(src, end, cl_end);
                }
            } else if !(c.is_alphanumeric() || matches!(c, '_' | '!' | '?')) {
                break;
            }
            end += c.len_utf8();
        }
        (Kind::Other, end, ambiguous)
    } else {
        (Kind::Other, at + first.len_utf8(), false)
    };
    Ok(Lexeme {
        kind,
        end,
        ambiguous,
    })
}

/// Blank a literal string while preserving exact newlines so line numbers never shift.
fn push_blanked_preserving_newlines(raw: &str, out: &mut String) {
    out.push('"');
    for ch in raw.chars().skip(1) {
        if ch == '\n' {
            out.push('\n');
        } else {
            out.push(' ');
        }
    }
    if raw.len() >= 2 {
        out.pop();
        out.push('"');
    }
}

/// For an interpolated string `s!"literal {code} literal"`, blank the literal parts
/// while preserving the `{code}` expressions and all newlines.
fn push_interpolated_code_only(raw: &str, out: &mut String) {
    let mut depth = 0usize;
    let mut chars = raw.chars().peekable();
    while let Some(c) = chars.next() {
        match c {
            '\\' if depth == 0 => {
                out.push(' ');
                if let Some(next_c) = chars.next() {
                    out.push(if next_c == '\n' { '\n' } else { ' ' });
                }
            }
            '{' => {
                depth += 1;
                out.push(' ');
            }
            '}' => {
                depth = depth.saturating_sub(1);
                out.push(' ');
            }
            '\n' => out.push('\n'),
            _ if depth > 0 => out.push(c),
            _ => out.push(' '),
        }
    }
}

/// Strip comments and non-interpolated string literal bodies while preserving line numbers
/// and interpolated `{...}` expressions. Fail-closed on unclosed or ambiguous syntax.
pub fn scan_lean_source(src: &str) -> Result<LeanScan, &'static str> {
    const RISKY_IN_TOKEN: &[&str] = &["--", "/-", "«", "\\\"", "\\x", "\\u"];
    let mut text = String::with_capacity(src.len());
    let mut ambiguous = false;
    let mut risky_literal = false;
    let mut at = 0;
    let mut prev = None;
    while at < src.len() {
        let lexeme = next_lexeme(src, at, prev)?;
        let raw = &src[at..lexeme.end];
        ambiguous |= lexeme.ambiguous;
        match lexeme.kind {
            Kind::LineComment if !ambiguous => text.push(' '),
            Kind::BlockComment if !ambiguous => {
                for ch in raw.chars() {
                    if ch == '\n' {
                        text.push('\n');
                    } else {
                        text.push(' ');
                    }
                }
            }
            Kind::Str if !ambiguous => push_blanked_preserving_newlines(raw, &mut text),
            Kind::InterpolatedStr if !ambiguous => push_interpolated_code_only(raw, &mut text),
            _ => text.push_str(raw),
        }
        risky_literal |= matches!(lexeme.kind, Kind::Str | Kind::InterpolatedStr)
            && RISKY_IN_TOKEN.iter().any(|risky| raw.contains(risky));
        prev = raw.chars().next_back();
        at = lexeme.end;
    }
    if risky_literal && word_tokens(&text).any(|(_, w)| SYNTAX_COMMANDS.contains(&w)) {
        return Ok(LeanScan {
            text: src.to_string(),
            ambiguous: true,
        });
    }
    Ok(LeanScan { text, ambiguous })
}

/// Iterator over `(byte_offset, word)` ASCII identifier tokens.
/// Splits on guillemets (`«`, `»`), dots (`.`), punctuation, and whitespace, so
/// `«sorry»`, `.sorryAx`, and `Lean.ofReduceBool` yield `"sorry"`, `"sorryAx"`, `"ofReduceBool"`,
/// while `sorry_count` stays `"sorry_count"` (0% false positive).
fn word_tokens(text: &str) -> impl Iterator<Item = (usize, &str)> {
    let bytes = text.as_bytes();
    let mut i = 0usize;
    std::iter::from_fn(move || {
        while i < bytes.len() && !(bytes[i].is_ascii_alphanumeric() || bytes[i] == b'_') {
            i += 1;
        }
        if i >= bytes.len() {
            return None;
        }
        let start = i;
        while i < bytes.len() && (bytes[i].is_ascii_alphanumeric() || bytes[i] == b'_') {
            i += 1;
        }
        Some((start, &text[start..i]))
    })
}

fn line_col_at(text: &str, byte_offset: usize) -> (usize, usize) {
    let prefix = &text[..byte_offset.min(text.len())];
    let line = prefix.bytes().filter(|&b| b == b'\n').count() + 1;
    let col = match prefix.rfind('\n') {
        Some(nl) => prefix[nl + 1..].chars().count() + 1,
        None => prefix.chars().count() + 1,
    };
    (line, col)
}

fn attribute_body_start(text: &str) -> Option<usize> {
    let opens = |after: usize| {
        let rest = text[after..].trim_start();
        rest.starts_with('[').then(|| text.len() - rest.len() + 1)
    };
    let word_before = |i: usize| {
        let before = text[..i].chars().next_back();
        before.is_some_and(|c| c.is_ascii_alphanumeric() || c == '_')
    };
    text.char_indices().find_map(|(i, c)| match c {
        '@' => opens(i + 1),
        'a' if text[i..].starts_with("attribute") && !word_before(i) => {
            opens(i + "attribute".len())
        }
        _ => None,
    })
}

fn attribute_body_len(body: &str) -> usize {
    let mut depth = 0usize;
    let mut at = 0;
    let mut prev = None;
    while at < body.len() {
        let end = match next_lexeme(body, at, prev) {
            Ok(lexeme) if !lexeme.ambiguous => lexeme.end,
            _ => return body.len(),
        };
        match &body[at..end] {
            "[" => depth += 1,
            "]" if depth == 0 => return at,
            "]" => depth -= 1,
            _ => {}
        }
        prev = body[at..end].chars().next_back();
        at = end;
    }
    body.len()
}

/// Scan a single Lean 4 source string for CP002 and CP005 findings, declarations, and imports.
pub fn scan_single_lean_source(
    rel_path: &str,
    raw_source: &str,
    policy: PolicyProfile,
) -> (Vec<Finding>, DeclarationInventory, Vec<String>) {
    let mut findings = Vec::new();
    let mut decls = DeclarationInventory::default();

    let scan = match scan_lean_source(raw_source) {
        Ok(s) => s,
        Err(reason) => {
            findings.push(Finding {
                rule_id: "CP002".to_string(),
                code: "UNCLOSED_SYNTAX".to_string(),
                severity: Severity::Error,
                file: rel_path.to_string(),
                line: 1,
                column: 1,
                message: format!("Fail-closed: {reason}"),
            });
            return (findings, decls, Vec::new());
        }
    };

    if scan.ambiguous {
        findings.push(Finding {
            rule_id: "CP002".to_string(),
            code: "AMBIGUOUS_SYNTAX".to_string(),
            severity: Severity::Error,
            file: rel_path.to_string(),
            line: 1,
            column: 1,
            message: "Fail-closed: ambiguous Lean syntax (interpolated string, macro, or custom token affects comment/string boundaries)".to_string(),
        });
    }

    let text = &scan.text;

    // 1. Forbidden attributes (@[implemented_by], @[extern], @[csimp], @[init], including «extern»).
    let mut offset = 0usize;
    while let Some(rel_start) = attribute_body_start(&text[offset..]) {
        let abs_start = offset + rel_start;
        let body = &text[abs_start..];
        let len = attribute_body_len(body);
        let slice = &body[..len];
        for (tok_off, word) in word_tokens(slice) {
            if FORBIDDEN_ATTRIBUTES.contains(&word) {
                let (line, col) = line_col_at(text, abs_start + tok_off);
                findings.push(Finding {
                    rule_id: "CP002".to_string(),
                    code: format!("attr:{word}"),
                    severity: Severity::Error,
                    file: rel_path.to_string(),
                    line,
                    column: col,
                    message: format!("Forbidden Lean attribute `@[{word}]` detected"),
                });
            }
        }
        offset = abs_start + len;
    }

    // 2. Forbidden keywords / kernel bypass identifiers (including «...» and qualified names).
    for (tok_off, word) in word_tokens(text) {
        if FORBIDDEN_KEYWORDS.contains(&word) {
            let (line, col) = line_col_at(text, tok_off);
            let severity = if word == "axiom" && policy == PolicyProfile::Standard {
                Severity::Warning
            } else {
                Severity::Error
            };
            findings.push(Finding {
                rule_id: "CP002".to_string(),
                code: word.to_string(),
                severity,
                file: rel_path.to_string(),
                line,
                column: col,
                message: format!("Forbidden Lean escape hatch `{word}` detected"),
            });
        }
    }

    // 3. CP005 pre-build RCE patterns inside Lean sources (extern_lib, IO.Process).
    scan_rce_patterns(rel_path, text, policy, &mut findings);

    // 4. CP004 declaration inventory.
    count_declarations(text, &mut decls);

    // 5. CP003 imports (including multi-line imports).
    let imports = parse_imports(text);

    (findings, decls, imports)
}

/// Strip `# ...` comments from TOML content while preserving strings (`"..."`,
/// `"""..."""`, `'...'`, `'''...'''`) and line numbers (newlines are kept intact).
#[cfg(not(target_arch = "wasm32"))]
fn strip_toml_comments(src: &str) -> String {
    let bytes = src.as_bytes();
    let len = bytes.len();
    let mut out = String::with_capacity(len);
    let mut i = 0;

    while i < len {
        // Multi-line basic string: """..."""
        if i + 2 < len && &bytes[i..i + 3] == b"\"\"\"" {
            out.push_str("\"\"\"");
            i += 3;
            while i < len {
                if bytes[i] == b'\\' && i + 1 < len {
                    let ch = src[i..].chars().next().unwrap();
                    out.push(ch);
                    i += ch.len_utf8();
                    if i < len {
                        let next_ch = src[i..].chars().next().unwrap();
                        out.push(next_ch);
                        i += next_ch.len_utf8();
                    }
                    continue;
                }
                if i + 2 < len && &bytes[i..i + 3] == b"\"\"\"" {
                    out.push_str("\"\"\"");
                    i += 3;
                    break;
                }
                let ch = src[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
            }
            continue;
        }
        // Multi-line literal string: '''...'''
        if i + 2 < len && &bytes[i..i + 3] == b"'''" {
            out.push_str("'''");
            i += 3;
            while i < len {
                if i + 2 < len && &bytes[i..i + 3] == b"'''" {
                    out.push_str("'''");
                    i += 3;
                    break;
                }
                let ch = src[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
            }
            continue;
        }
        // Basic string: "..."
        if bytes[i] == b'"' {
            out.push('"');
            i += 1;
            while i < len {
                if bytes[i] == b'\\' && i + 1 < len {
                    out.push('\\');
                    i += 1;
                    let next_ch = src[i..].chars().next().unwrap();
                    out.push(next_ch);
                    i += next_ch.len_utf8();
                    continue;
                }
                let ch = src[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
                if ch == '"' || ch == '\n' {
                    break;
                }
            }
            continue;
        }
        // Literal string: '...'
        if bytes[i] == b'\'' {
            out.push('\'');
            i += 1;
            while i < len {
                let ch = src[i..].chars().next().unwrap();
                out.push(ch);
                i += ch.len_utf8();
                if ch == '\'' || ch == '\n' {
                    break;
                }
            }
            continue;
        }
        // TOML comment: `# ...` until newline
        if bytes[i] == b'#' {
            while i < len && bytes[i] != b'\n' {
                i += 1;
            }
            continue;
        }
        let ch = src[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

fn scan_rce_patterns(rel_path: &str, text: &str, policy: PolicyProfile, findings: &mut Vec<Finding>) {
    let sev = match policy {
        PolicyProfile::Strict => Severity::Error,
        PolicyProfile::Standard => Severity::Warning,
    };
    for (tok_off, word) in word_tokens(text) {
        if word == "extern_lib" {
            let (line, col) = line_col_at(text, tok_off);
            findings.push(Finding {
                rule_id: "CP005".to_string(),
                code: "EXTERN_LIB".to_string(),
                severity: sev,
                file: rel_path.to_string(),
                line,
                column: col,
                message: "Pre-build RCE surface: `extern_lib` native build hook detected"
                    .to_string(),
            });
        }
    }
    let mut search_from = 0;
    while let Some(pos) = text[search_from..].find("IO.Process") {
        let abs = search_from + pos;
        let before_ok = abs == 0
            || !text.as_bytes()[abs - 1].is_ascii_alphanumeric()
                && text.as_bytes()[abs - 1] != b'_';
        let after_idx = abs + "IO.Process".len();
        let after_ok = after_idx >= text.len()
            || !text.as_bytes()[after_idx].is_ascii_alphanumeric()
                && text.as_bytes()[after_idx] != b'_';
        if before_ok && after_ok {
            let (line, col) = line_col_at(text, abs);
            findings.push(Finding {
                rule_id: "CP005".to_string(),
                code: "IO_PROCESS".to_string(),
                severity: sev,
                file: rel_path.to_string(),
                line,
                column: col,
                message: "Pre-build RCE surface: `IO.Process` command execution detected"
                    .to_string(),
            });
        }
        search_from = abs + "IO.Process".len();
    }
}

fn count_declarations(text: &str, inv: &mut DeclarationInventory) {
    for raw_line in text.lines() {
        let mut rest = raw_line.trim_start();
        if rest.is_empty() {
            continue;
        }
        // Skip leading `@[...]` attributes on the same line.
        while rest.starts_with("@[") {
            if let Some(end) = rest.find(']') {
                rest = rest[end + 1..].trim_start();
            } else {
                break;
            }
        }
        // Handle `open ... in <decl>` on the same line.
        if rest.starts_with("open ")
            && let Some(in_pos) = rest.find(" in ")
        {
            rest = rest[in_pos + 4..].trim_start();
        }
        // Skip declaration modifiers (`private`, `protected`, `noncomputable`, ...).
        loop {
            let mut advanced = false;
            for m in DECLARATION_MODIFIERS {
                if let Some(after) = rest.strip_prefix(m)
                    && after.starts_with(char::is_whitespace)
                {
                    rest = after.trim_start();
                    advanced = true;
                    break;
                }
            }
            if !advanced {
                break;
            }
        }
        let first_word = rest
            .split(|c: char| !(c.is_ascii_alphanumeric() || c == '_'))
            .next()
            .unwrap_or("");
        if DECLARATION_KINDS.contains(&first_word) {
            *inv.by_kind.entry(first_word.to_string()).or_insert(0) += 1;
            inv.total += 1;
            if first_word == "theorem" || first_word == "lemma" {
                inv.total_theorems_and_lemmas += 1;
            }
        }
    }
}

fn is_valid_module_token(tok: &str) -> bool {
    if tok.is_empty() || NON_IMPORT_KEYWORDS.contains(&tok) {
        return false;
    }
    let first = tok.chars().next().unwrap_or_default();
    if !(first.is_ascii_alphabetic() || first == '_') {
        return false;
    }
    tok.chars()
        .all(|c| c.is_ascii_alphanumeric() || matches!(c, '_' | '.' | '\''))
        && !tok.ends_with('.')
        && !tok.contains("..")
}

/// Parse direct imports from comment/string-stripped Lean source, supporting:
/// - `import Mod1`
/// - `import Mod1 Mod2`
/// - `public import Mod1` / `meta import Mod1` / `import all Mod1`
/// - multi-line indented continuations:
///   ```lean
///   import
///     Foo.Bar
///     Baz.Qux
///   ```
pub fn parse_imports(text: &str) -> Vec<String> {
    let mut imports = Vec::new();
    let mut in_import_block = false;

    for raw_line in text.lines() {
        let trimmed = raw_line.trim();
        if trimmed.is_empty() {
            in_import_block = false;
            continue;
        }
        let is_indented = raw_line.starts_with([' ', '\t']);

        // Check if this line starts an `import` command.
        let mut after_prefix = trimmed;
        for prefix in ["public ", "private ", "meta "] {
            if let Some(rest) = after_prefix.strip_prefix(prefix) {
                after_prefix = rest.trim_start();
            }
        }
        if after_prefix == "import"
            || after_prefix
                .strip_prefix("import")
                .is_some_and(|r| r.starts_with(char::is_whitespace))
        {
            in_import_block = true;
            let rest = after_prefix["import".len()..].trim();
            for (idx, tok) in rest.split_whitespace().enumerate() {
                if idx == 0 && tok == "all" {
                    continue;
                }
                if is_valid_module_token(tok) {
                    imports.push(tok.to_string());
                }
            }
            continue;
        }

        if in_import_block && is_indented {
            let mut matched_any = false;
            for tok in trimmed.split_whitespace() {
                if is_valid_module_token(tok) {
                    imports.push(tok.to_string());
                    matched_any = true;
                } else {
                    in_import_block = false;
                    break;
                }
            }
            if !matched_any {
                in_import_block = false;
            }
        } else {
            in_import_block = false;
        }
    }

    imports.sort();
    imports.dedup();
    imports
}

/// Parse `(major, minor, patch)` from a `lean-toolchain` file string.
pub fn parse_lean_toolchain_version(raw: &str) -> Option<(u32, u32, u32)> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return None;
    }
    let after_colon = trimmed.rsplit(':').next().unwrap_or(trimmed);
    let stripped = after_colon.trim_start_matches('v');
    let core = stripped.split('-').next().unwrap_or(stripped);
    let mut parts = core.split('.');
    let major = parts.next()?.parse::<u32>().ok()?;
    let minor = parts.next()?.parse::<u32>().ok()?;
    let patch = parts.next()?.parse::<u32>().ok()?;
    Some((major, minor, patch))
}

fn module_name_from_rel_path(rel_path: &str) -> String {
    let norm = rel_path.replace('\\', "/");
    norm.strip_suffix(".lean")
        .unwrap_or(&norm)
        .replace('/', ".")
}

#[cfg(not(target_arch = "wasm32"))]
fn collect_files(root: &Path) -> io::Result<Vec<PathBuf>> {
    const SKIP_DIRS: &[&str] = &[".git", ".lake", "target", "build", "node_modules"];
    let mut out = Vec::new();
    let mut stack = vec![root.to_path_buf()];
    while let Some(dir) = stack.pop() {
        for entry in fs::read_dir(&dir)? {
            let entry = entry?;
            let path = entry.path();
            let file_type = entry.file_type()?;
            if file_type.is_dir() {
                if let Some(name) = path.file_name().and_then(|n| n.to_str())
                    && SKIP_DIRS.contains(&name)
                {
                    continue;
                }
                stack.push(path);
            } else if file_type.is_file() {
                out.push(path);
            }
        }
    }
    out.sort();
    Ok(out)
}

#[cfg(not(target_arch = "wasm32"))]
struct FileScanOutput {
    rel_path: String,
    module_name: String,
    file_sha256: [u8; 32],
    findings: Vec<Finding>,
    declarations: DeclarationInventory,
    imports: Vec<String>,
}

fn build_import_graph(direct: BTreeMap<String, Vec<String>>) -> ImportGraph {
    let mut transitive = BTreeMap::new();
    for start in direct.keys() {
        let mut visited = BTreeSet::new();
        let mut queue = VecDeque::new();
        if let Some(neighbors) = direct.get(start) {
            for n in neighbors {
                if visited.insert(n.clone()) {
                    queue.push_back(n.clone());
                }
            }
        }
        while let Some(curr) = queue.pop_front() {
            if let Some(nexts) = direct.get(&curr) {
                for n in nexts {
                    if visited.insert(n.clone()) {
                        queue.push_back(n.clone());
                    }
                }
            }
        }
        transitive.insert(start.clone(), visited.into_iter().collect());
    }

    // 3-color DFS cycle detection (0 = unvisited, 1 = visiting, 2 = done).
    let mut color: BTreeMap<&str, u8> = BTreeMap::new();
    let mut path_stack: Vec<String> = Vec::new();
    let mut cycles: Vec<Vec<String>> = Vec::new();

    fn dfs<'a>(
        node: &'a str,
        direct: &'a BTreeMap<String, Vec<String>>,
        color: &mut BTreeMap<&'a str, u8>,
        stack: &mut Vec<String>,
        cycles: &mut Vec<Vec<String>>,
    ) {
        color.insert(node, 1);
        stack.push(node.to_string());
        if let Some(neighbors) = direct.get(node) {
            for n in neighbors {
                match color.get(n.as_str()).copied().unwrap_or(0) {
                    0 => {
                        if direct.contains_key(n) {
                            dfs(n.as_str(), direct, color, stack, cycles);
                        }
                    }
                    1 => {
                        if let Some(pos) = stack.iter().position(|x| x == n) {
                            let mut cycle = stack[pos..].to_vec();
                            cycle.push(n.clone());
                            cycles.push(cycle);
                        }
                    }
                    _ => {}
                }
            }
        }
        stack.pop();
        color.insert(node, 2);
    }

    for node in direct.keys() {
        if color.get(node.as_str()).copied().unwrap_or(0) == 0 {
            dfs(node.as_str(), &direct, &mut color, &mut path_stack, &mut cycles);
        }
    }

    ImportGraph {
        direct,
        transitive,
        cycles,
    }
}

/// Scan a directory of Lean 4 sources in parallel with bounded memory (streaming per file).
/// Scan a single Lean 4 source file in memory (zero filesystem, zero threads — native & WASM).
pub fn scan_lean_memory(filename: &str, raw_source: &str, policy: PolicyProfile) -> ScanReport {
    let (mut findings, decls, imports_vec) = scan_single_lean_source(filename, raw_source, policy);

    if decls.total == 0 {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_DECLARATIONS".to_string(),
            severity: Severity::Error,
            file: filename.to_string(),
            line: 0,
            column: 0,
            message: "Target contains zero Lean declarations".to_string(),
        });
    } else if decls.total_theorems_and_lemmas == 0 {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_THEOREMS".to_string(),
            severity: Severity::Error,
            file: filename.to_string(),
            line: 0,
            column: 0,
            message: "Target contains zero theorems or lemmas".to_string(),
        });
    }

    let signals: Vec<(SignalClass, String)> = findings
        .iter()
        .map(|f| {
            (
                classify_signal(&f.rule_id, &f.code, policy),
                format!("{}:{}:{}", f.rule_id, f.code, f.file),
            )
        })
        .collect();

    let verdict = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::StaticOnly,
        SemanticStatus::Unknown,
        policy,
        &signals,
        vec![
            "CP002_static_escape_hatches".to_string(),
            "CP004_declaration_inventory".to_string(),
        ],
        vec![
            "cp_extract_lean4_ast".to_string(),
            "independent_kernel_replay:nanoda_bin".to_string(),
        ],
    );

    let mut hasher = Sha256::new();
    hasher.update(raw_source.as_bytes());
    let sources_sha256 = hex::encode(hasher.finalize());

    let mut direct = BTreeMap::new();
    direct.insert(module_name_from_rel_path(filename), imports_vec);
    let imports = build_import_graph(direct);

    ScanReport {
        root: filename.to_string(),
        policy_profile: policy,
        lean_toolchain: None,
        lean_toolchain_sha256: None,
        sources_sha256,
        files_scanned: 1,
        declarations: decls,
        imports,
        findings,
        verdict,
    }
}

#[cfg(not(target_arch = "wasm32"))]
pub fn scan_directory(root: &Path, config: &ScanConfig) -> io::Result<ScanReport> {
    let all_files = collect_files(root)?;
    let mut lean_files: Vec<(String, PathBuf)> = Vec::new();
    let mut lean_toolchain_paths: Vec<(String, PathBuf)> = Vec::new();
    let mut lakefile_lean_path: Option<PathBuf> = None;
    let mut lakefile_toml_path: Option<PathBuf> = None;

    for path in all_files {
        let rel = path
            .strip_prefix(root)
            .unwrap_or(&path)
            .to_string_lossy()
            .replace('\\', "/");
        if rel == "lean-toolchain"
            || (path.file_name().and_then(|n| n.to_str()) == Some("lean-toolchain")
                && rel.matches('/').count() <= 3)
        {
            lean_toolchain_paths.push((rel, path));
        } else if rel == "lakefile.lean" {
            lakefile_lean_path = Some(path);
        } else if rel == "lakefile.toml" {
            lakefile_toml_path = Some(path);
        } else if path.extension().and_then(|e| e.to_str()) == Some("lean") {
            lean_files.push((rel, path));
        }
    }

    // Deterministic ordering: root `lean-toolchain` first, then nested sorted lexicographically.
    lean_toolchain_paths.sort_by(|a, b| {
        (a.0 != "lean-toolchain", &a.0).cmp(&(b.0 != "lean-toolchain", &b.0))
    });

    let mut findings: Vec<Finding> = Vec::new();
    let mut checks_run = vec![
        "CP002_static_escape_hatches".to_string(),
        "CP003_transitive_import_graph".to_string(),
        "CP004_declaration_inventory".to_string(),
        "CP005_prebuild_rce_prefilter".to_string(),
    ];
    let mut checks_missing = vec![
        "lean4_kernel_replay".to_string(),
        "independent_kernel_replay".to_string(),
        "semantic_audit".to_string(),
    ];

    // CP001: lean-toolchain check (root + nested up to depth 3).
    let mut lean_toolchain: Option<String> = None;
    let mut lean_toolchain_sha256: Option<String> = None;
    let mut extra_hashed_files: Vec<(String, [u8; 32])> = Vec::new();
    if !lean_toolchain_paths.is_empty() {
        checks_run.push("CP001_toolchain_cve_check".to_string());
        let mut distinct_toolchains: Vec<String> = Vec::new();
        for (rel, tc_path) in &lean_toolchain_paths {
            let raw = fs::read_to_string(tc_path)?;
            let trimmed = raw.trim().to_string();
            let mut h = Sha256::new();
            h.update(raw.as_bytes());
            let digest: [u8; 32] = h.finalize().into();
            if lean_toolchain_sha256.is_none() {
                lean_toolchain_sha256 = Some(hex::encode(digest));
            }
            extra_hashed_files.push((rel.clone(), digest));
            if !distinct_toolchains.contains(&trimmed) {
                distinct_toolchains.push(trimmed.clone());
            }
            match parse_lean_toolchain_version(&trimmed) {
                Some(ver) if ver < MIN_SAFE_LEAN_VERSION => {
                    findings.push(Finding {
                        rule_id: "CP001".to_string(),
                        code: "VULNERABLE_KERNEL".to_string(),
                        severity: Severity::Error,
                        file: rel.clone(),
                        line: 1,
                        column: 1,
                        message: format!(
                            "Lean toolchain {}.{}.{} < 4.32.2 is vulnerable (CVE-2026-72844 / CVE-2026-72711)",
                            ver.0, ver.1, ver.2
                        ),
                    });
                }
                Some(_) => {}
                None => {
                    findings.push(Finding {
                        rule_id: "CP001".to_string(),
                        code: "UNPARSEABLE_TOOLCHAIN".to_string(),
                        severity: Severity::Error,
                        file: rel.clone(),
                        line: 1,
                        column: 1,
                        message: format!("Unable to parse Lean version from `{rel}`: `{trimmed}`"),
                    });
                }
            }
        }
        lean_toolchain = Some(distinct_toolchains.join(", "));
    } else {
        checks_missing.push("CP001_toolchain_cve_check".to_string());
    }

    // CP005: lakefile.lean executable pre-build RCE check.
    if let Some(lf_path) = &lakefile_lean_path {
        let raw = fs::read_to_string(lf_path)?;
        let mut h = Sha256::new();
        h.update(raw.as_bytes());
        extra_hashed_files.push(("lakefile.lean".to_string(), h.finalize().into()));
        let sev = match config.policy {
            PolicyProfile::Strict => Severity::Error,
            PolicyProfile::Standard => Severity::Warning,
        };
        findings.push(Finding {
            rule_id: "CP005".to_string(),
            code: "EXECUTABLE_LAKEFILE".to_string(),
            severity: sev,
            file: "lakefile.lean".to_string(),
            line: 1,
            column: 1,
            message: "Pre-build RCE surface: executable `lakefile.lean` detected; migrate to declarative `lakefile.toml`".to_string(),
        });
        let stripped = scan_lean_source(&raw).map(|s| s.text).unwrap_or(raw);
        scan_rce_patterns("lakefile.lean", &stripped, config.policy, &mut findings);
    }
    if let Some(lt_path) = &lakefile_toml_path {
        let raw = fs::read_to_string(lt_path)?;
        let mut h = Sha256::new();
        h.update(raw.as_bytes());
        extra_hashed_files.push(("lakefile.toml".to_string(), h.finalize().into()));
        let stripped_toml = strip_toml_comments(&raw);
        scan_rce_patterns("lakefile.toml", &stripped_toml, config.policy, &mut findings);
    }

    // Parallel streaming scan of `.lean` files using std::thread::scope.
    let worker_count = config
        .max_threads
        .unwrap_or_else(|| {
            thread::available_parallelism()
                .map(|n| n.get())
                .unwrap_or(4)
        })
        .clamp(1, lean_files.len().max(1));

    let chunk_size = lean_files.len().div_ceil(worker_count).max(1);
    let policy = config.policy;

    let mut per_file_outputs: Vec<FileScanOutput> = Vec::with_capacity(lean_files.len());
    if !lean_files.is_empty() {
        let results: Vec<io::Result<Vec<FileScanOutput>>> = thread::scope(|s| {
            let mut handles = Vec::new();
            for chunk in lean_files.chunks(chunk_size) {
                handles.push(s.spawn(move || -> io::Result<Vec<FileScanOutput>> {
                    let mut local = Vec::with_capacity(chunk.len());
                    for (rel, path) in chunk {
                        let raw = fs::read_to_string(path)?;
                        let mut hasher = Sha256::new();
                        hasher.update(raw.as_bytes());
                        let digest: [u8; 32] = hasher.finalize().into();
                        let (file_findings, decls, imports) =
                            scan_single_lean_source(rel, &raw, policy);
                        local.push(FileScanOutput {
                            rel_path: rel.clone(),
                            module_name: module_name_from_rel_path(rel),
                            file_sha256: digest,
                            findings: file_findings,
                            declarations: decls,
                            imports,
                        });
                    }
                    Ok(local)
                }));
            }
            handles
                .into_iter()
                .map(|h| h.join().expect("scanner worker panicked"))
                .collect()
        });

        for res in results {
            per_file_outputs.extend(res?);
        }
    }

    per_file_outputs.sort_by(|a, b| a.rel_path.cmp(&b.rel_path));

    // Deterministic tree digest over all scanned sources + lakefiles + lean-toolchain.
    let mut tree_hasher = Sha256::new();
    let mut combined_decls = DeclarationInventory::default();
    let mut direct_imports: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut module_to_file: BTreeMap<String, String> = BTreeMap::new();
    let mut tainted_modules: BTreeSet<String> = BTreeSet::new();

    for out in &per_file_outputs {
        tree_hasher.update(out.rel_path.as_bytes());
        tree_hasher.update([0u8]);
        tree_hasher.update(out.file_sha256);
        tree_hasher.update([0u8]);

        if out
            .findings
            .iter()
            .any(|f| f.rule_id == "CP002" && f.severity == Severity::Error)
        {
            tainted_modules.insert(out.module_name.clone());
        }
        findings.extend(out.findings.clone());

        for (kind, count) in &out.declarations.by_kind {
            *combined_decls.by_kind.entry(kind.clone()).or_insert(0) += count;
        }
        combined_decls.total += out.declarations.total;
        combined_decls.total_theorems_and_lemmas += out.declarations.total_theorems_and_lemmas;

        module_to_file.insert(out.module_name.clone(), out.rel_path.clone());
        direct_imports.insert(out.module_name.clone(), out.imports.clone());
    }

    for (rel, digest) in &extra_hashed_files {
        tree_hasher.update(rel.as_bytes());
        tree_hasher.update([0u8]);
        tree_hasher.update(digest);
        tree_hasher.update([0u8]);
    }
    let sources_sha256 = hex::encode(tree_hasher.finalize());

    // CP003: Transitive import graph, cycles, unauthorized imports, transitive taint.
    let import_graph = build_import_graph(direct_imports);

    for cycle in &import_graph.cycles {
        let first_mod = cycle.first().cloned().unwrap_or_default();
        let file = module_to_file
            .get(&first_mod)
            .cloned()
            .unwrap_or_else(|| first_mod.clone());
        findings.push(Finding {
            rule_id: "CP003".to_string(),
            code: "IMPORT_CYCLE".to_string(),
            severity: Severity::Error,
            file,
            line: 1,
            column: 1,
            message: format!("Circular import detected: {}", cycle.join(" -> ")),
        });
    }

    for (module, trans_list) in &import_graph.transitive {
        let file = module_to_file
            .get(module)
            .cloned()
            .unwrap_or_else(|| module.clone());
        for dep in trans_list {
            let forbidden_builtin = FORBIDDEN_IMPORTS
                .iter()
                .any(|f| dep == f || dep.starts_with(&format!("{f}.")));
            let forbidden_by_allowlist = config
                .allowed_import_prefixes
                .as_ref()
                .is_some_and(|allowed| {
                    !module_to_file.contains_key(dep)
                        && !allowed
                            .iter()
                            .any(|p| dep == p || dep.starts_with(&format!("{p}.")))
                });
            if forbidden_builtin || forbidden_by_allowlist {
                findings.push(Finding {
                    rule_id: "CP003".to_string(),
                    code: "UNAUTHORIZED_IMPORT".to_string(),
                    severity: Severity::Error,
                    file: file.clone(),
                    line: 1,
                    column: 1,
                    message: format!(
                        "Module `{module}` transitively imports unauthorized module `{dep}`"
                    ),
                });
            }
            if tainted_modules.contains(dep) && dep != module {
                findings.push(Finding {
                    rule_id: "CP003".to_string(),
                    code: "TRANSITIVE_IMPORT_VIOLATION".to_string(),
                    severity: Severity::Error,
                    file: file.clone(),
                    line: 1,
                    column: 1,
                    message: format!(
                        "Module `{module}` transitively depends on tainted module `{dep}`"
                    ),
                });
            }
        }
    }

    // CP004: NO_DECLARATIONS / NO_THEOREMS check (arXiv:2612.19369).
    if combined_decls.total == 0 {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_DECLARATIONS".to_string(),
            severity: Severity::Error,
            file: ".".to_string(),
            line: 0,
            column: 0,
            message: "Empty target: 0 Lean declarations found (arXiv:2612.19369)"
                .to_string(),
        });
    } else if combined_decls.total_theorems_and_lemmas == 0 {
        findings.push(Finding {
            rule_id: "CP004".to_string(),
            code: "NO_THEOREMS".to_string(),
            severity: Severity::Error,
            file: ".".to_string(),
            line: 0,
            column: 0,
            message: format!(
                "Empty target: 0 Lean theorems/lemmas found across {} declaration(s) (arXiv:2612.19369)",
                combined_decls.total
            ),
        });
    }

    findings.sort_by(|a, b| {
        a.file
            .cmp(&b.file)
            .then_with(|| a.line.cmp(&b.line))
            .then_with(|| a.column.cmp(&b.column))
            .then_with(|| a.rule_id.cmp(&b.rule_id))
            .then_with(|| a.code.cmp(&b.code))
    });

    // Build 4-dimension policy verdict (CoverageLevel::StaticOnly).
    let signals: Vec<(SignalClass, String)> = findings
        .iter()
        .map(|f| {
            let class = classify_signal(&f.rule_id, &f.code, config.policy);
            (class, format!("{}:{}:{}", f.rule_id, f.code, f.file))
        })
        .collect();

    checks_run.sort();
    checks_missing.sort();

    let verdict = evaluate_policy(
        ExecutionStatus::Complete,
        CoverageLevel::StaticOnly,
        SemanticStatus::Unknown,
        config.policy,
        &signals,
        checks_run,
        checks_missing,
    );

    Ok(ScanReport {
        root: root.to_string_lossy().to_string(),
        policy_profile: config.policy,
        lean_toolchain,
        lean_toolchain_sha256,
        sources_sha256,
        files_scanned: per_file_outputs.len(),
        declarations: combined_decls,
        imports: import_graph,
        findings,
        verdict,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bitvec_radix_literals_are_not_ambiguous() {
        let src = r#"
def goldenConst : BitVec 64 := 0x9E3779B97F4A7C15#64
def f175 : BitVec 6 := 0b001111#6
def oct : BitVec 12 := 0o755#12
def grouped : BitVec 16 := 0xFF_00#16
theorem t : True := trivial
"#;
        let scan = scan_lean_source(src).expect("valid Lean source");
        assert!(!scan.ambiguous, "standard BitVec radix literals must not set ambiguous");
    }

    #[test]
    fn non_radix_hash_and_quote_suffixes_stay_fail_closed() {
        assert!(scan_lean_source("def x := 12foo#bar").unwrap().ambiguous);
        assert!(scan_lean_source("def x := 12foo\"bar\"").unwrap().ambiguous);
        assert!(scan_lean_source("def x := 0x#8").unwrap().ambiguous);
    }
}
