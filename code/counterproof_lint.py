#!/usr/bin/env python3
"""
counterproof_lint.py — Zero-dependency Python 3.13 stdlib Lean 4 static auditor.

Implements an exact Lean 4 lexer and 4 mechanical verification-gap rules with
JSON and SARIF 2.1.0 outputs:
  - CP001 (enable_nanoda): Comparator JSON/TOML config audit (CP001_FALSE, CP001_ABSENT, stats CP001_TRUE)
  - CP002 (trust_escape): Exact token-level detection of sorry, admit, axiom, unsafe,
    implemented_by, native_decide, extern, csimp (including @[...] and attribute [...])
  - CP003 (circular_challenge_import): Challenge files importing solution modules / prefixes
  - CP004 (unused_challenge_def): Local def/abbrev/structure/inductive in challenge files
    unreachable transitively from any theorem/lemma
"""
from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import sys
import tomllib
import unicodedata
from typing import Any

TOOL_NAME = "counterproof-lint"
TOOL_VERSION = "0.1.0"
SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
SARIF_VERSION = "2.1.0"

SKIP_DIRS = {
    ".git",
    ".lake",
    "lake-packages",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    "build",
    ".cache",
}

STANDARD_LEAN_ROOTS = {
    "Init",
    "Std",
    "Lean",
    "Mathlib",
    "Batteries",
    "Aesop",
    "Qq",
    "ProofWidgets",
    "ImportGraph",
    "Lake",
    "Plausible",
    "Tactic",
}

COMPARATOR_KEYS = {
    "challenge_module",
    "solution_module",
    "theorem_names",
    "definition_names",
    "enable_nanoda",
    "permitted_axioms",
}

DECL_MODIFIERS = {
    "private",
    "protected",
    "noncomputable",
    "unsafe",
    "scoped",
    "local",
    "partial",
    "meta",
    "nonrec",
    "public",
}

TRACKED_DEF_KEYWORDS = {"def", "abbrev", "structure", "inductive"}
THEOREM_KEYWORDS = {"theorem", "lemma"}

ALL_DECL_KEYWORDS = {
    "def",
    "abbrev",
    "structure",
    "inductive",
    "coinductive",
    "theorem",
    "lemma",
    "axiom",
    "opaque",
    "constant",
    "class",
    "instance",
    "example",
    "initialize",
    "builtin_initialize",
}

COMMAND_BOUNDARY_KEYWORDS = ALL_DECL_KEYWORDS | {
    "namespace",
    "section",
    "end",
    "open",
    "variable",
    "variables",
    "universe",
    "universes",
    "attribute",
    "set_option",
    "import",
    "export",
    "notation",
    "infix",
    "infixl",
    "infixr",
    "prefix",
    "postfix",
    "macro",
    "macro_rules",
    "syntax",
    "elab",
    "elab_rules",
    "declare_syntax_cat",
    "mutual",
    "deriving",
}

EXPR_CONTINUATION_TOKENS = {
    ":=",
    "=>",
    "->",
    "→",
    "←",
    "↔",
    "+",
    "-",
    "*",
    "/",
    "%",
    "=",
    "≠",
    "!=",
    "<",
    ">",
    "<=",
    ">=",
    "≤",
    "≥",
    "∧",
    "∨",
    "&&",
    "||",
    "++",
    "::",
    ",",
    "|",
    "<|",
    "|>",
    "fun",
    "λ",
    "let",
    "have",
    "by",
    "in",
    "then",
    "else",
    "do",
    "match",
    "with",
    "return",
    "exact",
    "apply",
    "refine",
    "rw",
    "simp",
    "show",
    "from",
    "if",
    "for",
    "while",
}

BINDER_INTRO_KEYWORDS = {
    "def",
    "abbrev",
    "theorem",
    "lemma",
    "structure",
    "inductive",
    "coinductive",
    "class",
    "opaque",
    "constant",
    "let",
    "have",
    "fun",
    "λ",
    "∀",
    "∃",
    "namespace",
    "open",
    "import",
    "variable",
    "variables",
    "universe",
    "universes",
    "export",
    "field",
}

NON_NAME_AFTER_AXIOM = {
    ":=",
    "=>",
    "where",
    "in",
    "then",
    "else",
    "do",
    "by",
    "with",
    "match",
    "if",
    "fun",
    "let",
    "have",
}

ATTRIBUTE_ESCAPE_KEYWORDS = {"csimp", "implemented_by", "extern"}

MULTI_CHAR_PUNCTS = (
    "@[",
    "#[",
    "...",
    "..",
    ":=",
    "=>",
    "->",
    "<-",
    "<;>",
    "<|",
    "|>",
    "::",
    "!=",
    "<=",
    ">=",
    "&&",
    "||",
    "++",
)

RULE_METADATA: dict[str, dict[str, Any]] = {
    "CP001_FALSE": {
        "name": "ComparatorEnableNanodaFalse",
        "short": "Comparator configuration explicitly disables NanoDa.",
        "full": "enable_nanoda is set to false in a Comparator configuration file, bypassing independent Rust kernel verification.",
        "default_level": "warning",
        "tags": ["verification", "comparator", "nanoda", "CP001"],
    },
    "CP001_ABSENT": {
        "name": "ComparatorEnableNanodaAbsent",
        "short": "Comparator configuration omits enable_nanoda.",
        "full": "enable_nanoda is absent or null in a Comparator configuration file; independent Rust kernel verification is not explicitly enabled.",
        "default_level": "warning",
        "tags": ["verification", "comparator", "nanoda", "CP001"],
    },
    "CP002": {
        "name": "LeanTrustEscapeToken",
        "short": "Trust-boundary escape keyword detected in Lean 4 source.",
        "full": "Detected a Lean 4 proof/kernel/compiler escape token (sorry, admit, axiom, unsafe, implemented_by, native_decide, extern, or csimp).",
        "default_level": "error",
        "tags": ["verification", "soundness", "trust-boundary", "CP002"],
    },
    "CP003": {
        "name": "CircularChallengeImport",
        "short": "Challenge file imports a solution module.",
        "full": "A Comparator challenge Lean file imports a module from the solution namespace, inverting the specification/proof trust boundary.",
        "default_level": "error",
        "tags": ["verification", "comparator", "trust-boundary", "CP003"],
    },
    "CP004": {
        "name": "UnusedChallengeDefinition",
        "short": "Local definition in challenge file is unreachable from any theorem or lemma.",
        "full": "A locally declared def, abbrev, structure, or inductive in a challenge file is not referenced directly or transitively by any theorem or lemma.",
        "default_level": "warning",
        "tags": ["verification", "specification-fidelity", "dead-definition", "CP004"],
    },
}


@dataclass(frozen=True)
class Token:
    kind: str  # IDENT, GUILLEMET_IDENT, STRING, CHAR, NUMBER, NAME_LIT, PUNCT, COMMENT, DOCSTRING
    value: str
    line: int
    col: int
    start: int
    end: int


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    file: str
    line: int
    col: int
    symbol: str
    snippet: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "col": self.col,
            "symbol": self.symbol,
            "snippet": self.snippet,
            "message": self.message,
        }


@dataclass
class ComparatorConfig:
    path: Path
    rel_path: str
    challenge_module: str | None
    solution_module: str | None
    enable_nanoda: bool | None
    has_enable_nanoda_key: bool
    definition_names: list[str] = field(default_factory=list)
    theorem_names: list[str] = field(default_factory=list)


@dataclass
class ChallengeDecl:
    kind: str
    short_name: str
    full_name: str
    namespace: tuple[str, ...]
    line: int
    col: int
    snippet: str
    start_tok_idx: int
    body_start_tok_idx: int
    end_tok_idx: int = 0
    ctor_names: set[str] = field(default_factory=set)


# ---------------------------------------------------------------------------
# Lean 4 Exact Lexer
# ---------------------------------------------------------------------------

def _is_id_first(ch: str) -> bool:
    if ch in ("\u03bb", "\u03a0", "\u03a3"):  # λ, Π, Σ are Lean syntax symbols
        return False
    return ch == "_" or ch.isalpha()


def _is_id_rest(ch: str) -> bool:
    if _is_id_first(ch) or ch.isdigit() or ch in ("'", "!", "?"):
        return True
    if "\u2070" <= ch <= "\u209f":  # superscripts & subscripts
        return True
    return unicodedata.category(ch) in ("Mn", "Mc", "No")


def _is_hex(ch: str) -> bool:
    return ch in "0123456789abcdefABCDEF"


def _match_char_literal(text: str, pos: int) -> int | None:
    """Return end index after closing quote if text[pos:] is a valid Lean 4 char literal."""
    n = len(text)
    if pos + 2 >= n or text[pos] != "'":
        return None
    nxt = text[pos + 1]
    if nxt in ("\n", "\r", "'"):
        return None
    if nxt != "\\":
        if pos + 2 < n and text[pos + 2] == "'":
            return pos + 3
        return None
    # Escape sequence inside char literal
    if pos + 3 >= n:
        return None
    esc = text[pos + 2]
    if esc == "x":
        if pos + 5 < n and _is_hex(text[pos + 3]) and _is_hex(text[pos + 4]) and text[pos + 5] == "'":
            return pos + 6
        return None
    if esc == "u":
        if pos + 3 < n and text[pos + 3] == "{":
            j = pos + 4
            while j < n and _is_hex(text[j]):
                j += 1
            if j > pos + 4 and j + 1 < n and text[j] == "}" and text[j + 1] == "'":
                return j + 2
            return None
        if pos + 7 < n and all(_is_hex(text[pos + 3 + k]) for k in range(4)) and text[pos + 7] == "'":
            return pos + 8
        return None
    if pos + 3 < n and text[pos + 3] == "'" and esc not in ("\n", "\r"):
        return pos + 4
    return None


def _match_raw_string(text: str, pos: int) -> int | None:
    """Return end index if text[pos:] is a Lean 4 raw string r\"...\" or r#\"...\"#."""
    n = len(text)
    if text[pos] != "r":
        return None
    j = pos + 1
    hashes = 0
    while j < n and text[j] == "#":
        hashes += 1
        j += 1
    if j >= n or text[j] != '"':
        return None
    j += 1
    closing = '"' + ("#" * hashes)
    end = text.find(closing, j)
    if end == -1:
        return n
    return end + len(closing)


def tokenize_lean(text: str, include_trivia: bool = False) -> list[Token]:
    """Tokenize Lean 4 source accurately.

    Handles line comments (--), nested block comments (/- ... -/), docstrings (/-- ... -/, /-! ... -/),
    string literals (including escapes and raw strings), char literals (without breaking identifier
    primes like x'), French guillemet identifiers («...»), name literals (`foo), numbers, and punctuation.
    """
    tokens: list[Token] = []
    n = len(text)
    i = 0
    line = 1
    col = 1

    def advance_chunk(end_pos: int) -> None:
        nonlocal i, line, col
        while i < end_pos:
            ch = text[i]
            if ch == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1

    while i < n:
        ch = text[i]

        # Whitespace
        if ch in (" ", "\t", "\r", "\n"):
            if ch == "\n":
                line += 1
                col = 1
            else:
                col += 1
            i += 1
            continue

        start = i
        start_line = line
        start_col = col

        # Nested block comment / docstring: /- ... -/
        if ch == "/" and i + 1 < n and text[i + 1] == "-":
            is_doc = i + 2 < n and text[i + 2] in ("-", "!") and not (i + 3 < n and text[i + 2] == "-" and text[i + 3] == "/")
            advance_chunk(i + 2)
            depth = 1
            while i < n and depth > 0:
                if text[i] == "/" and i + 1 < n and text[i + 1] == "-":
                    depth += 1
                    advance_chunk(i + 2)
                elif text[i] == "-" and i + 1 < n and text[i + 1] == "/":
                    depth -= 1
                    advance_chunk(i + 2)
                else:
                    advance_chunk(i + 1)
            if include_trivia:
                kind = "DOCSTRING" if is_doc else "COMMENT"
                tokens.append(Token(kind, text[start:i], start_line, start_col, start, i))
            continue

        # Line comment: -- ...
        if ch == "-" and i + 1 < n and text[i + 1] == "-":
            nl = text.find("\n", i + 2)
            end_pos = n if nl == -1 else nl
            advance_chunk(end_pos)
            if include_trivia:
                tokens.append(Token("COMMENT", text[start:i], start_line, start_col, start, i))
            continue

        # Raw string literal: r"..." or r#"..."#
        if ch == "r":
            raw_end = _match_raw_string(text, i)
            if raw_end is not None:
                advance_chunk(raw_end)
                tokens.append(Token("STRING", text[start:i], start_line, start_col, start, i))
                continue

        # Standard string literal: "..."
        if ch == '"':
            advance_chunk(i + 1)
            while i < n:
                if text[i] == "\\" and i + 1 < n:
                    advance_chunk(i + 2)
                elif text[i] == '"':
                    advance_chunk(i + 1)
                    break
                else:
                    advance_chunk(i + 1)
            tokens.append(Token("STRING", text[start:i], start_line, start_col, start, i))
            continue

        # Char literal: 'a', '\n', '\'' (primes inside identifiers are handled in IDENT branch)
        if ch == "'":
            char_end = _match_char_literal(text, i)
            if char_end is not None:
                advance_chunk(char_end)
                tokens.append(Token("CHAR", text[start:i], start_line, start_col, start, i))
                continue
            advance_chunk(i + 1)
            tokens.append(Token("PUNCT", "'", start_line, start_col, start, i))
            continue

        # French guillemet identifier: «...»
        if ch == "«":
            close = text.find("»", i + 1)
            end_pos = n if close == -1 else close + 1
            advance_chunk(end_pos)
            tokens.append(Token("GUILLEMET_IDENT", text[start:i], start_line, start_col, start, i))
            continue

        # Name literal: `foo or ``Foo.bar (do NOT swallow syntax quotations `( ... ))
        if ch == "`":
            j = i + 1
            if j < n and text[j] == "`":
                j += 1
            if j < n and (_is_id_first(text[j]) or text[j] == "«"):
                while j < n:
                    if text[j] == "«":
                        close = text.find("»", j + 1)
                        j = n if close == -1 else close + 1
                    elif _is_id_first(text[j]):
                        j += 1
                        while j < n and _is_id_rest(text[j]):
                            j += 1
                    else:
                        break
                    if j + 1 < n and text[j] == "." and (_is_id_first(text[j + 1]) or text[j + 1] == "«"):
                        j += 1
                        continue
                    break
                advance_chunk(j)
                tokens.append(Token("NAME_LIT", text[start:i], start_line, start_col, start, i))
                continue
            # Syntax quotation or bare backtick
            if i + 1 < n and text[i + 1] == "`":
                advance_chunk(i + 2)
                tokens.append(Token("PUNCT", "``", start_line, start_col, start, i))
            else:
                advance_chunk(i + 1)
                tokens.append(Token("PUNCT", "`", start_line, start_col, start, i))
            continue

        # Numbers
        if ch.isdigit():
            j = i + 1
            if ch == "0" and j < n and text[j] in ("x", "X", "b", "B", "o", "O"):
                j += 1
                while j < n and (text[j].isalnum() or text[j] == "_"):
                    j += 1
            else:
                while j < n and (text[j].isdigit() or text[j] == "_"):
                    j += 1
                if j + 1 < n and text[j] == "." and text[j + 1].isdigit():
                    j += 1
                    while j < n and (text[j].isdigit() or text[j] == "_"):
                        j += 1
                if j < n and text[j] in ("e", "E"):
                    k = j + 1
                    if k < n and text[k] in ("+", "-"):
                        k += 1
                    if k < n and text[k].isdigit():
                        j = k + 1
                        while j < n and (text[j].isdigit() or text[j] == "_"):
                            j += 1
            advance_chunk(j)
            tokens.append(Token("NUMBER", text[start:i], start_line, start_col, start, i))
            continue

        # Identifiers / Keywords
        if _is_id_first(ch):
            j = i + 1
            while j < n and _is_id_rest(text[j]):
                j += 1
            advance_chunk(j)
            tokens.append(Token("IDENT", text[start:i], start_line, start_col, start, i))
            continue

        # Multi-character punctuation
        matched_punct: str | None = None
        for mp in MULTI_CHAR_PUNCTS:
            if text.startswith(mp, i):
                matched_punct = mp
                break
        if matched_punct is not None:
            advance_chunk(i + len(matched_punct))
            tokens.append(Token("PUNCT", matched_punct, start_line, start_col, start, i))
            continue

        # Single-character punctuation / symbol
        advance_chunk(i + 1)
        tokens.append(Token("PUNCT", ch, start_line, start_col, start, i))

    return tokens


# ---------------------------------------------------------------------------
# File Discovery & Comparator Config Parsing (CP001)
# ---------------------------------------------------------------------------

def _rel_posix(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _line_snippet(lines: list[str], line_no: int) -> str:
    if 1 <= line_no <= len(lines):
        return lines[line_no - 1].strip()
    return ""


def _walk_files(root: Path, suffixes: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    if root.is_file():
        if root.suffix.lower() in suffixes:
            found.append(root)
        return found
    stack = [root]
    while stack:
        cur = stack.pop()
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name in SKIP_DIRS:
                    continue
                stack.append(entry)
            elif entry.is_file() and entry.suffix.lower() in suffixes:
                found.append(entry)
    return sorted(found, key=lambda p: p.as_posix())


def _is_in_comparator_dir(path: Path, comparator_dirs: list[Path]) -> bool:
    rp = path.resolve()
    for cdir in comparator_dirs:
        try:
            rp.relative_to(cdir.resolve())
            return True
        except ValueError:
            pass
    return "ComparatorChallenges" in path.parts


def _find_key_location(raw_text: str, key: str) -> tuple[int, int, str]:
    lines = raw_text.splitlines()
    pattern = re.compile(rf'(?:"{re.escape(key)}"|\b{re.escape(key)}\b)\s*[:=]')
    for idx, line_text in enumerate(lines, start=1):
        m = pattern.search(line_text)
        if m:
            return idx, m.start() + 1, line_text.strip()
    return 1, 1, lines[0].strip() if lines else ""


def _parse_comparator_config(path: Path, root: Path, forced: bool) -> ComparatorConfig | None:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None

    data: Any = None
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return None
    elif path.suffix.lower() == ".toml":
        try:
            data = tomllib.loads(raw)
        except tomllib.TOMLDecodeError:
            return None
    if not isinstance(data, dict):
        return None

    # Support either top-level Comparator keys or nested [comparator] table in TOML
    cfg_dict = data
    if not (set(data.keys()) & COMPARATOR_KEYS):
        nested = data.get("comparator")
        if isinstance(nested, dict) and (set(nested.keys()) & COMPARATOR_KEYS):
            cfg_dict = nested
        elif not forced:
            return None

    has_key = "enable_nanoda" in cfg_dict
    en_val = cfg_dict.get("enable_nanoda")
    enable_nanoda: bool | None = en_val if isinstance(en_val, bool) else None

    ch_mod = cfg_dict.get("challenge_module")
    sol_mod = cfg_dict.get("solution_module")
    def_names = cfg_dict.get("definition_names")
    thm_names = cfg_dict.get("theorem_names")

    return ComparatorConfig(
        path=path,
        rel_path=_rel_posix(path, root),
        challenge_module=ch_mod if isinstance(ch_mod, str) else None,
        solution_module=sol_mod if isinstance(sol_mod, str) else None,
        enable_nanoda=enable_nanoda,
        has_enable_nanoda_key=has_key and en_val is not None,
        definition_names=[x for x in def_names if isinstance(x, str)] if isinstance(def_names, list) else [],
        theorem_names=[x for x in thm_names if isinstance(x, str)] if isinstance(thm_names, list) else [],
    )


def audit_cp001(
    target_dir: Path,
    comparator_dirs: list[Path],
) -> tuple[list[ComparatorConfig], list[Finding], dict[str, int]]:
    candidate_paths: dict[Path, bool] = {}
    for cdir in comparator_dirs:
        if cdir.exists():
            for p in _walk_files(cdir, (".json", ".toml")):
                candidate_paths[p.resolve()] = True

    if target_dir.exists():
        for p in _walk_files(target_dir, (".json", ".toml")):
            rp = p.resolve()
            if rp not in candidate_paths:
                in_comp = _is_in_comparator_dir(p, comparator_dirs)
                if in_comp or p.parent.resolve() == target_dir.resolve():
                    candidate_paths[rp] = in_comp

    configs: list[ComparatorConfig] = []
    findings: list[Finding] = []
    stats = {"CP001_TRUE": 0, "CP001_FALSE": 0, "CP001_ABSENT": 0, "total_configs": 0}

    for path in sorted(candidate_paths.keys(), key=lambda p: p.as_posix()):
        cfg = _parse_comparator_config(path, target_dir, forced=candidate_paths[path])
        if cfg is None:
            continue
        configs.append(cfg)
        stats["total_configs"] += 1
        raw = path.read_text(encoding="utf-8", errors="replace")
        if cfg.enable_nanoda is True:
            stats["CP001_TRUE"] += 1
        elif cfg.enable_nanoda is False:
            stats["CP001_FALSE"] += 1
            line, col, snip = _find_key_location(raw, "enable_nanoda")
            findings.append(
                Finding(
                    rule_id="CP001_FALSE",
                    severity="warning",
                    file=cfg.rel_path,
                    line=line,
                    col=col,
                    symbol="enable_nanoda",
                    snippet=snip,
                    message="Comparator config explicitly sets enable_nanoda = false.",
                )
            )
        else:
            stats["CP001_ABSENT"] += 1
            line, col, snip = _find_key_location(raw, "enable_nanoda") if cfg.has_enable_nanoda_key else (1, 1, raw.splitlines()[0].strip() if raw.splitlines() else "")
            findings.append(
                Finding(
                    rule_id="CP001_ABSENT",
                    severity="warning",
                    file=cfg.rel_path,
                    line=line,
                    col=col,
                    symbol="enable_nanoda",
                    snippet=snip,
                    message="Comparator config omits enable_nanoda (or sets it to null).",
                )
            )

    return configs, findings, stats


# ---------------------------------------------------------------------------
# Rule CP002: Trust-Escape Token Scanner
# ---------------------------------------------------------------------------

def _is_dot_preceded(tokens: list[Token], idx: int) -> bool:
    return idx > 0 and tokens[idx - 1].kind == "PUNCT" and tokens[idx - 1].value == "."


def _skip_balanced(tokens: list[Token], idx: int, open_val: str, close_val: str) -> int:
    """Given tokens[idx].value == open_val, return index immediately after matching close_val."""
    depth = 0
    n = len(tokens)
    j = idx
    while j < n:
        v = tokens[j].value
        if v == open_val:
            depth += 1
        elif v == close_val:
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1
    return n


def _collect_attribute_escapes(
    tokens: list[Token], lines: list[str], rel_file: str
) -> tuple[list[Finding], set[int], set[int]]:
    """Scan @[...] and `attribute [...]` blocks for csimp, implemented_by, extern.

    Returns (findings, attr_token_indices, attr_end_indices_at_cmd).
    """
    findings: list[Finding] = []
    attr_indices: set[int] = set()
    attr_end_indices: set[int] = set()
    n = len(tokens)
    bracket_depth = 0
    i = 0

    while i < n:
        tok = tokens[i]
        is_at_bracket = tok.kind == "PUNCT" and tok.value == "@["
        is_attr_cmd = (
            bracket_depth == 0
            and tok.kind == "IDENT"
            and tok.value == "attribute"
            and i + 1 < n
            and tokens[i + 1].kind == "PUNCT"
            and tokens[i + 1].value == "["
            and not _is_dot_preceded(tokens, i)
        )

        if is_at_bracket or is_attr_cmd:
            started_at_cmd = bracket_depth == 0
            open_idx = i if is_at_bracket else i + 1
            j = open_idx + 1
            inner_depth = 1
            item_start = True
            skip_item = False
            attr_indices.add(open_idx)

            while j < n and inner_depth > 0:
                t = tokens[j]
                attr_indices.add(j)
                if t.kind == "PUNCT" and t.value in ("[", "@[", "#["):
                    inner_depth += 1
                elif t.kind == "PUNCT" and t.value == "]":
                    inner_depth -= 1
                    if inner_depth == 0:
                        if started_at_cmd:
                            attr_end_indices.add(j)
                        j += 1
                        break
                elif inner_depth == 1:
                    if t.kind == "PUNCT" and t.value == ",":
                        item_start = True
                        skip_item = False
                    elif item_start:
                        if t.kind == "PUNCT" and t.value == "-":
                            # Attribute erasure like @[-csimp]
                            skip_item = True
                            item_start = False
                        elif t.kind == "IDENT" and t.value in ("local", "scoped"):
                            pass
                        else:
                            if not skip_item and t.kind == "IDENT" and t.value in ATTRIBUTE_ESCAPE_KEYWORDS:
                                sev = "warning" if t.value == "csimp" else "error"
                                findings.append(
                                    Finding(
                                        rule_id="CP002",
                                        severity=sev,
                                        file=rel_file,
                                        line=t.line,
                                        col=t.col,
                                        symbol=t.value,
                                        snippet=_line_snippet(lines, t.line),
                                        message=f"Trust-escape attribute `{t.value}` detected.",
                                    )
                                )
                            item_start = False
                j += 1
            i = j
            continue

        if tok.kind == "PUNCT":
            if tok.value in ("(", "[", "{", "⦃", "#["):
                bracket_depth += 1
            elif tok.value in (")", "]", "}", "⦄"):
                bracket_depth = max(0, bracket_depth - 1)
        i += 1

    return findings, attr_indices, attr_end_indices


def _looks_like_axiom_decl(
    tokens: list[Token],
    idx: int,
    attr_end_indices: set[int],
    local_binders: set[str],
) -> bool:
    """Distinguish Lean 4 `axiom <name> ... : <type>` declaration from a local variable named `axiom`."""
    n = len(tokens)
    tok = tokens[idx]

    # Must be followed by a valid declaration name
    if idx + 1 >= n:
        return False
    nxt = tokens[idx + 1]
    if nxt.kind not in ("IDENT", "GUILLEMET_IDENT"):
        return False
    if nxt.kind == "IDENT" and nxt.value in NON_NAME_AFTER_AXIOM:
        return False

    # Check preceding context (command / modifier boundary)
    if idx > 0:
        prev = tokens[idx - 1]
        if prev.kind == "PUNCT" and prev.value == ".":
            return False
        if idx - 1 in attr_end_indices:
            at_cmd = True
        elif prev.kind == "IDENT" and prev.value in DECL_MODIFIERS and not _is_dot_preceded(tokens, idx - 1):
            at_cmd = True
        elif tok.line > prev.line:
            if prev.value in EXPR_CONTINUATION_TOKENS:
                return False
            if prev.kind == "PUNCT" and prev.value in ("(", "[", "{", "⦃", ",", ":") and prev.value != "]":
                return False
            if tok.col > 1 and "axiom" in local_binders:
                return False
            at_cmd = True
        else:
            return False
    else:
        at_cmd = True

    if not at_cmd:
        return False

    # Verify Lean 4 axiom signature shape: name (optional .name)* (optional .{...}) (binders)* :
    j = idx + 2
    # Dotted declaration name
    while j + 1 < n and tokens[j].kind == "PUNCT" and tokens[j].value == "." and tokens[j + 1].kind in ("IDENT", "GUILLEMET_IDENT"):
        j += 2
    # Optional universe parameters .{u, v}
    if j + 1 < n and tokens[j].kind == "PUNCT" and tokens[j].value == "." and tokens[j + 1].kind == "PUNCT" and tokens[j + 1].value == "{":
        j = _skip_balanced(tokens, j + 1, "{", "}")

    # Skip binders up to `:`
    while j < n:
        t = tokens[j]
        if t.kind == "PUNCT" and t.value == ":":
            return True
        if t.kind == "PUNCT" and t.value == ":=":
            return False
        if t.kind == "PUNCT" and t.value == "(":
            j = _skip_balanced(tokens, j, "(", ")")
            continue
        if t.kind == "PUNCT" and t.value == "{":
            j = _skip_balanced(tokens, j, "{", "}")
            continue
        if t.kind == "PUNCT" and t.value == "[":
            j = _skip_balanced(tokens, j, "[", "]")
            continue
        if t.kind == "PUNCT" and t.value == "⦃":
            j = _skip_balanced(tokens, j, "⦃", "⦄")
            continue
        if t.kind in ("IDENT", "GUILLEMET_IDENT") and t.value not in (COMMAND_BOUNDARY_KEYWORDS | DECL_MODIFIERS | EXPR_CONTINUATION_TOKENS):
            # Bare binder identifier like `axiom foo x y : P x y`
            j += 1
            continue
        # Hit an unexpected operator/keyword before `:` (e.g. `axiom x` in a function call)
        return False

    return False


def _is_command_start(tokens: list[Token], idx: int, bracket_depth: int, attr_end_indices: set[int]) -> bool:
    if bracket_depth != 0:
        return False
    if idx == 0:
        return True
    prev = tokens[idx - 1]
    if prev.kind == "PUNCT" and prev.value == ".":
        return False
    if idx - 1 in attr_end_indices:
        return True
    if prev.kind == "IDENT" and prev.value in DECL_MODIFIERS and not _is_dot_preceded(tokens, idx - 1):
        return True
    if (
        prev.kind == "IDENT"
        and prev.value == "in"
        and tokens[idx].kind == "IDENT"
        and tokens[idx].value in (TRACKED_DEF_KEYWORDS | THEOREM_KEYWORDS | {"axiom", "instance", "class", "opaque", "example", "namespace", "section"})
        and not _is_dot_preceded(tokens, idx - 1)
    ):
        return True
    if tokens[idx].line > prev.line and prev.value not in EXPR_CONTINUATION_TOKENS:
        return True
    return False


def audit_cp002(tokens: list[Token], lines: list[str], rel_file: str) -> list[Finding]:
    findings, attr_indices, attr_end_indices = _collect_attribute_escapes(tokens, lines, rel_file)

    n = len(tokens)
    bracket_depth = 0
    local_binders: set[str] = set()
    in_by_block = False

    for i, tok in enumerate(tokens):
        if i in attr_indices:
            continue

        # Track bracket depth
        if tok.kind == "PUNCT":
            if tok.value in ("(", "[", "{", "⦃", "#["):
                bracket_depth += 1
                # Collect typed binder names right after (, {, ⦃: e.g. `(admit : Bool)` or `(a b : Nat)`
                if tok.value in ("(", "{", "⦃"):
                    k = i + 1
                    names: list[str] = []
                    while k < n and tokens[k].kind == "IDENT":
                        names.append(tokens[k].value)
                        k += 1
                    if names and k < n and tokens[k].kind == "PUNCT" and tokens[k].value == ":":
                        local_binders.update(names)
            elif tok.value in (")", "]", "}", "⦄"):
                bracket_depth = max(0, bracket_depth - 1)
            continue

        if tok.kind != "IDENT":
            continue

        val = tok.value

        # Reset declaration scope at new top-level declaration / boundary
        if (
            bracket_depth == 0
            and val in COMMAND_BOUNDARY_KEYWORDS
            and _is_command_start(tokens, i, bracket_depth, attr_end_indices)
        ):
            local_binders = set()
            in_by_block = False

        # Track `by` tactic blocks
        if val == "by" and not _is_dot_preceded(tokens, i):
            in_by_block = True

        # Track inline local binders: `fun x =>`, `let x :=`, `have x :`
        if val in ("fun", "let", "have") and not _is_dot_preceded(tokens, i):
            k = i + 1
            while k < n and tokens[k].kind == "IDENT" and tokens[k].value not in ("=>", ":=", ":"):
                local_binders.add(tokens[k].value)
                k += 1

        if _is_dot_preceded(tokens, i):
            continue

        prev_val = tokens[i - 1].value if i > 0 else ""
        next_val = tokens[i + 1].value if i + 1 < n else ""

        # 1. sorry
        if val == "sorry":
            findings.append(
                Finding(
                    rule_id="CP002",
                    severity="error",
                    file=rel_file,
                    line=tok.line,
                    col=tok.col,
                    symbol="sorry",
                    snippet=_line_snippet(lines, tok.line),
                    message="Trust-escape keyword `sorry` detected.",
                )
            )
            continue

        # 2. native_decide
        if val == "native_decide":
            if prev_val in BINDER_INTRO_KEYWORDS or next_val in (":", ":="):
                continue
            if val in local_binders and not in_by_block:
                continue
            findings.append(
                Finding(
                    rule_id="CP002",
                    severity="error",
                    file=rel_file,
                    line=tok.line,
                    col=tok.col,
                    symbol="native_decide",
                    snippet=_line_snippet(lines, tok.line),
                    message="Trust-escape tactic `native_decide` detected.",
                )
            )
            continue

        # 3. admit
        if val == "admit":
            if prev_val in BINDER_INTRO_KEYWORDS or next_val in (":", ":="):
                continue
            if val in local_binders:
                at_tactic_pos = in_by_block and (
                    prev_val in ("by", ";", "<;>", "=>", "·", "|")
                    or (i > 0 and tok.line > tokens[i - 1].line and prev_val not in EXPR_CONTINUATION_TOKENS)
                )
                if not at_tactic_pos:
                    continue
            findings.append(
                Finding(
                    rule_id="CP002",
                    severity="error",
                    file=rel_file,
                    line=tok.line,
                    col=tok.col,
                    symbol="admit",
                    snippet=_line_snippet(lines, tok.line),
                    message="Trust-escape tactic `admit` detected.",
                )
            )
            continue

        # 4. axiom (declaration keyword only)
        if val == "axiom":
            if bracket_depth == 0 and _looks_like_axiom_decl(tokens, i, attr_end_indices, local_binders):
                findings.append(
                    Finding(
                        rule_id="CP002",
                        severity="error",
                        file=rel_file,
                        line=tok.line,
                        col=tok.col,
                        symbol="axiom",
                        snippet=_line_snippet(lines, tok.line),
                        message="Custom `axiom` declaration detected.",
                    )
                )
            continue

        # 5. unsafe (declaration modifier)
        if val == "unsafe":
            if (
                bracket_depth == 0
                and _is_command_start(tokens, i, bracket_depth, attr_end_indices)
                and i + 1 < n
                and (
                    (tokens[i + 1].kind == "IDENT" and tokens[i + 1].value in (ALL_DECL_KEYWORDS | DECL_MODIFIERS | {"mutual"}))
                    or (tokens[i + 1].kind == "PUNCT" and tokens[i + 1].value == "@[")
                )
            ):
                findings.append(
                    Finding(
                        rule_id="CP002",
                        severity="error",
                        file=rel_file,
                        line=tok.line,
                        col=tok.col,
                        symbol="unsafe",
                        snippet=_line_snippet(lines, tok.line),
                        message="Trust-escape modifier `unsafe` detected.",
                    )
                )
            continue

        # 6. implemented_by / extern / csimp outside attributes (only at command position)
        if val in ATTRIBUTE_ESCAPE_KEYWORDS:
            if (
                bracket_depth == 0
                and _is_command_start(tokens, i, bracket_depth, attr_end_indices)
                and prev_val not in BINDER_INTRO_KEYWORDS
                and next_val not in (":", ":=")
                and val not in local_binders
            ):
                sev = "warning" if val == "csimp" else "error"
                findings.append(
                    Finding(
                        rule_id="CP002",
                        severity=sev,
                        file=rel_file,
                        line=tok.line,
                        col=tok.col,
                        symbol=val,
                        snippet=_line_snippet(lines, tok.line),
                        message=f"Trust-escape keyword `{val}` detected.",
                    )
                )

    return findings


# ---------------------------------------------------------------------------
# Rule CP003: Circular Challenge Imports
# ---------------------------------------------------------------------------

def _module_to_rel_lean(module_name: str) -> Path:
    parts = module_name.split(".")
    return Path(*parts[:-1], f"{parts[-1]}.lean") if len(parts) > 1 else Path(f"{parts[0]}.lean")


def _resolve_module_path(module_name: str, search_roots: list[Path]) -> Path | None:
    rel = _module_to_rel_lean(module_name)
    for root in search_roots:
        cand = root / rel
        if cand.is_file():
            return cand.resolve()
    return None


def _extract_imports(tokens: list[Token]) -> list[tuple[str, int, int]]:
    """Extract (module_name, line, col) for every top-level Lean 4 `import` statement."""
    imports: list[tuple[str, int, int]] = []
    n = len(tokens)
    bracket_depth = 0
    i = 0

    while i < n:
        tok = tokens[i]
        if tok.kind == "PUNCT":
            if tok.value in ("(", "[", "{", "⦃", "@[", "#["):
                bracket_depth += 1
            elif tok.value in (")", "]", "}", "⦄"):
                bracket_depth = max(0, bracket_depth - 1)
            i += 1
            continue

        if (
            bracket_depth == 0
            and tok.kind == "IDENT"
            and tok.value == "import"
            and not _is_dot_preceded(tokens, i)
        ):
            at_start = (
                i == 0
                or tokens[i - 1].line < tok.line
                or (tokens[i - 1].kind == "IDENT" and tokens[i - 1].value in ("public", "private", "meta"))
            )
            if at_start:
                j = i + 1
                if j < n and tokens[j].kind == "IDENT" and tokens[j].value == "all" and tokens[j].line == tok.line:
                    j += 1
                if j < n and tokens[j].kind in ("IDENT", "GUILLEMET_IDENT") and tokens[j].line == tok.line:
                    mod_line, mod_col = tokens[j].line, tokens[j].col
                    parts = [tokens[j].value]
                    j += 1
                    while (
                        j + 1 < n
                        and tokens[j].kind == "PUNCT"
                        and tokens[j].value == "."
                        and tokens[j + 1].kind in ("IDENT", "GUILLEMET_IDENT")
                        and tokens[j + 1].line == mod_line
                    ):
                        parts.append(tokens[j + 1].value)
                        j += 2
                    imports.append((".".join(parts), mod_line, mod_col))
                    i = j
                    continue
        i += 1

    return imports


def _derive_solution_rules(
    configs: list[ComparatorConfig], cli_prefixes: list[str]
) -> tuple[set[str], set[str], set[str]]:
    challenge_modules: set[str] = set()
    challenge_roots: set[str] = set()
    solution_modules: set[str] = set()
    solution_prefixes: set[str] = set()

    for cfg in configs:
        if cfg.challenge_module:
            challenge_modules.add(cfg.challenge_module)
            challenge_roots.add(cfg.challenge_module.split(".")[0])
        if cfg.solution_module:
            solution_modules.add(cfg.solution_module)

    for sol in solution_modules:
        segs = sol.split(".")
        root = segs[0]
        if root not in STANDARD_LEAN_ROOTS and root not in challenge_roots:
            solution_prefixes.add(root)
        elif len(segs) >= 2:
            # Shared root with challenges (e.g., Proj.Challenge.* vs Proj.Solution.*)
            prefix2 = f"{segs[0]}.{segs[1]}"
            if not any(cm == prefix2 or cm.startswith(prefix2 + ".") for cm in challenge_modules):
                solution_prefixes.add(prefix2)

    for p in cli_prefixes:
        cleaned = p.strip().rstrip(".")
        if cleaned:
            solution_prefixes.add(cleaned)

    if not solution_modules and not solution_prefixes:
        solution_prefixes.add("OAI")

    return challenge_modules, solution_modules, solution_prefixes


def _is_solution_import(
    mod: str,
    challenge_modules: set[str],
    solution_modules: set[str],
    solution_prefixes: set[str],
) -> bool:
    if mod in challenge_modules:
        return False
    if mod in solution_modules:
        return True
    for pref in solution_prefixes:
        if mod == pref or mod.startswith(pref + "."):
            return True
    return False


def audit_cp003(
    challenge_files: list[Path],
    tokens_by_file: dict[Path, list[Token]],
    lines_by_file: dict[Path, list[str]],
    target_dir: Path,
    configs: list[ComparatorConfig],
    cli_prefixes: list[str],
) -> list[Finding]:
    challenge_modules, solution_modules, solution_prefixes = _derive_solution_rules(configs, cli_prefixes)
    findings: list[Finding] = []

    for fpath in challenge_files:
        tokens = tokens_by_file[fpath]
        lines = lines_by_file[fpath]
        rel = _rel_posix(fpath, target_dir)
        for mod, line, col in _extract_imports(tokens):
            if _is_solution_import(mod, challenge_modules, solution_modules, solution_prefixes):
                findings.append(
                    Finding(
                        rule_id="CP003",
                        severity="error",
                        file=rel,
                        line=line,
                        col=col,
                        symbol=mod,
                        snippet=_line_snippet(lines, line),
                        message=f"Challenge file imports solution module `{mod}`.",
                    )
                )
    return findings


# ---------------------------------------------------------------------------
# Rule CP004: Unused Challenge Definitions
# ---------------------------------------------------------------------------

def _read_dotted_name(tokens: list[Token], idx: int) -> tuple[str, int]:
    """Read a possibly dotted Lean identifier starting at idx; return (name, next_idx)."""
    n = len(tokens)
    parts = [tokens[idx].value]
    j = idx + 1
    while (
        j + 1 < n
        and tokens[j].kind == "PUNCT"
        and tokens[j].value == "."
        and tokens[j + 1].kind in ("IDENT", "GUILLEMET_IDENT")
        and tokens[j].start == tokens[j - 1].end
        and tokens[j + 1].start == tokens[j].end
    ):
        parts.append(tokens[j + 1].value)
        j += 2
    return ".".join(parts), j


def _extract_inductive_ctors(tokens: list[Token], body_start: int, end_idx: int) -> set[str]:
    ctors: set[str] = set()
    depth = 0
    for k in range(body_start, end_idx):
        t = tokens[k]
        if t.kind == "PUNCT":
            if t.value in ("(", "[", "{", "⦃", "@[", "#["):
                depth += 1
            elif t.value in (")", "]", "}", "⦄"):
                depth = max(0, depth - 1)
            elif t.value == "|" and depth == 0 and k + 1 < end_idx:
                nxt = tokens[k + 1]
                if nxt.kind in ("IDENT", "GUILLEMET_IDENT"):
                    ctors.add(nxt.value)
    return ctors


def _parse_challenge_decls(tokens: list[Token], lines: list[str]) -> list[ChallengeDecl]:
    """Parse top-level declarations and their token spans in a challenge .lean file."""
    _, attr_indices, attr_end_indices = _collect_attribute_escapes(tokens, lines, "")
    n = len(tokens)
    bracket_depth = 0
    scope_stack: list[tuple[str, list[str]]] = []  # ("namespace" | "section", parts)
    decls: list[ChallengeDecl] = []
    # Track all command start positions to bound declaration bodies
    cmd_starts: list[tuple[int, ChallengeDecl | None]] = []

    def current_ns() -> tuple[str, ...]:
        parts: list[str] = []
        for kind, segs in scope_stack:
            if kind == "namespace":
                parts.extend(segs)
        return tuple(parts)

    i = 0
    while i < n:
        if i in attr_indices:
            i += 1
            continue
        tok = tokens[i]
        if tok.kind == "PUNCT":
            if tok.value in ("(", "[", "{", "⦃", "#["):
                bracket_depth += 1
            elif tok.value in (")", "]", "}", "⦄"):
                bracket_depth = max(0, bracket_depth - 1)
            i += 1
            continue

        if (
            bracket_depth == 0
            and tok.kind == "IDENT"
            and tok.value in COMMAND_BOUNDARY_KEYWORDS
            and _is_command_start(tokens, i, bracket_depth, attr_end_indices)
        ):
            kw = tok.value
            if kw == "namespace":
                cmd_starts.append((i, None))
                if i + 1 < n and tokens[i + 1].kind in ("IDENT", "GUILLEMET_IDENT"):
                    ns_name, next_i = _read_dotted_name(tokens, i + 1)
                    scope_stack.append(("namespace", ns_name.split(".")))
                    i = next_i
                    continue
            elif kw == "section":
                cmd_starts.append((i, None))
                if i + 1 < n and tokens[i + 1].kind in ("IDENT", "GUILLEMET_IDENT") and tokens[i + 1].line == tok.line:
                    sec_name, next_i = _read_dotted_name(tokens, i + 1)
                    scope_stack.append(("section", sec_name.split(".")))
                    i = next_i
                    continue
                scope_stack.append(("section", []))
            elif kw == "end":
                cmd_starts.append((i, None))
                if i + 1 < n and tokens[i + 1].kind in ("IDENT", "GUILLEMET_IDENT") and tokens[i + 1].line == tok.line:
                    end_name, next_i = _read_dotted_name(tokens, i + 1)
                    end_segs = end_name.split(".")
                    if scope_stack:
                        top_kind, top_segs = scope_stack[-1]
                        if len(end_segs) < len(top_segs) and top_segs[-len(end_segs) :] == end_segs:
                            scope_stack[-1] = (top_kind, top_segs[: -len(end_segs)])
                        else:
                            scope_stack.pop()
                    i = next_i
                    continue
                if scope_stack:
                    scope_stack.pop()
            elif kw in (TRACKED_DEF_KEYWORDS | THEOREM_KEYWORDS):
                if i + 1 < n and tokens[i + 1].kind in ("IDENT", "GUILLEMET_IDENT"):
                    name_tok = tokens[i + 1]
                    raw_name, next_i = _read_dotted_name(tokens, i + 1)
                    ns = current_ns()
                    short_name = raw_name.split(".")[-1]
                    full_name = ".".join((*ns, raw_name)) if ns else raw_name
                    decl = ChallengeDecl(
                        kind=kw,
                        short_name=short_name,
                        full_name=full_name,
                        namespace=ns,
                        line=name_tok.line,
                        col=name_tok.col,
                        snippet=_line_snippet(lines, name_tok.line),
                        start_tok_idx=i,
                        body_start_tok_idx=next_i,
                    )
                    decls.append(decl)
                    cmd_starts.append((i, decl))
                    i = next_i
                    continue
                cmd_starts.append((i, None))
            elif kw in ("instance", "axiom", "example", "notation", "infix", "infixl", "infixr", "prefix", "postfix", "macro", "elab"):
                decl = ChallengeDecl(
                    kind="root_ref",
                    short_name=f"__{kw}_{tok.line}",
                    full_name=f"__{kw}_{tok.line}",
                    namespace=current_ns(),
                    line=tok.line,
                    col=tok.col,
                    snippet=_line_snippet(lines, tok.line),
                    start_tok_idx=i,
                    body_start_tok_idx=i + 1,
                )
                decls.append(decl)
                cmd_starts.append((i, decl))
            else:
                cmd_starts.append((i, None))
        i += 1

    # Assign end_tok_idx for each declaration using the next command boundary
    for idx, (start_pos, decl) in enumerate(cmd_starts):
        if decl is None:
            continue
        end_pos = cmd_starts[idx + 1][0] if idx + 1 < len(cmd_starts) else n
        decl.end_tok_idx = end_pos
        if decl.kind == "inductive":
            decl.ctor_names = _extract_inductive_ctors(tokens, decl.body_start_tok_idx, end_pos)

    return decls


def _extract_referenced_names(tokens: list[Token], start_idx: int, end_idx: int) -> tuple[set[str], set[str]]:
    """Extract (bare_names, dotted_chains) referenced in tokens[start_idx:end_idx]."""
    bare_names: set[str] = set()
    dotted_chains: set[str] = set()
    i = start_idx
    while i < end_idx:
        tok = tokens[i]
        if tok.kind in ("IDENT", "GUILLEMET_IDENT"):
            name, next_i = _read_dotted_name(tokens, i)
            if "." in name:
                dotted_chains.add(name)
            else:
                bare_names.add(name)
            i = next_i
            continue
        if tok.kind == "PUNCT" and tok.value == "." and i + 1 < end_idx and tokens[i + 1].kind in ("IDENT", "GUILLEMET_IDENT"):
            name, next_i = _read_dotted_name(tokens, i + 1)
            dotted_chains.add("." + name)
            i = next_i
            continue
        i += 1
    return bare_names, dotted_chains


def _decl_matches_refs(
    decl: ChallengeDecl, bare_names: set[str], dotted_chains: set[str], opened_namespaces: set[str]
) -> bool:
    if decl.short_name in bare_names or decl.full_name in bare_names:
        return True
    # Check constructors for inductive types when opened or unqualified
    if decl.ctor_names and (decl.short_name in opened_namespaces or decl.full_name in opened_namespaces):
        if decl.ctor_names & bare_names:
            return True

    full_parts = decl.full_name.split(".")
    for chain in dotted_chains:
        cparts = [p for p in chain.split(".") if p]
        if not cparts:
            continue
        # Exact full name or qualified prefix (e.g. `NS.MyStruct.field`, `MyStruct.mk`, `MyInd.ctor`)
        if chain == decl.full_name or chain.startswith(decl.full_name + "."):
            return True
        if cparts[0] == decl.short_name:
            return True
        # Leading-dot constructor or projection (e.g. `.halt`, `(f x).step`)
        if chain.startswith(".") and (cparts[0] == decl.short_name or decl.short_name in cparts or (decl.ctor_names and cparts[0] in decl.ctor_names)):
            return True
        # Suffix match for partial namespace qualification (e.g. `Sub.MyDef` matching `Root.Sub.MyDef`)
        for k in range(1, len(cparts) + 1):
            prefix_seg = cparts[:k]
            if len(prefix_seg) <= len(full_parts) and full_parts[-len(prefix_seg) :] == prefix_seg:
                if k >= 2:
                    return True
        # Lean 4 generalized field dot-notation on any variable (lowercase `x.foo` OR uppercase `G.cut`, `M.step`)
        if len(cparts) >= 2 and decl.short_name in cparts[1:]:
            return True
    return False


def _extract_opened_namespaces(tokens: list[Token]) -> set[str]:
    opened: set[str] = set()
    n = len(tokens)
    i = 0
    while i < n:
        if tokens[i].kind == "IDENT" and tokens[i].value == "open" and not _is_dot_preceded(tokens, i):
            line = tokens[i].line
            j = i + 1
            while j < n and tokens[j].line == line:
                if tokens[j].kind in ("IDENT", "GUILLEMET_IDENT"):
                    if tokens[j].value in ("scoped", "in", "hiding", "renaming"):
                        if tokens[j].value != "scoped":
                            break
                        j += 1
                        continue
                    name, j = _read_dotted_name(tokens, j)
                    opened.add(name)
                    opened.add(name.split(".")[-1])
                else:
                    break
            i = j
            continue
        i += 1
    return opened


def audit_cp004(
    challenge_files: list[Path],
    tokens_by_file: dict[Path, list[Token]],
    lines_by_file: dict[Path, list[str]],
    target_dir: Path,
    configs: list[ComparatorConfig],
    module_search_roots: list[Path],
) -> list[Finding]:
    decls_by_file: dict[Path, list[ChallengeDecl]] = {}
    opened_by_file: dict[Path, set[str]] = {}
    imports_by_file: dict[Path, set[Path]] = {}
    importers_of: dict[Path, list[Path]] = {f: [] for f in challenge_files}
    challenge_set = set(challenge_files)

    # Collect explicit Comparator definition_names per challenge file
    explicit_def_roots: dict[Path, set[str]] = {f: set() for f in challenge_files}
    for cfg in configs:
        if cfg.challenge_module and cfg.definition_names:
            resolved = _resolve_module_path(cfg.challenge_module, module_search_roots)
            if resolved in explicit_def_roots:
                explicit_def_roots[resolved].update(cfg.definition_names)

    for fpath in challenge_files:
        toks = tokens_by_file[fpath]
        decls_by_file[fpath] = _parse_challenge_decls(toks, lines_by_file[fpath])
        opened_by_file[fpath] = _extract_opened_namespaces(toks)
        imp_paths: set[Path] = set()
        for mod, _, _ in _extract_imports(toks):
            mp = _resolve_module_path(mod, module_search_roots)
            if mp is not None and mp in challenge_set:
                imp_paths.add(mp)
                importers_of[mp].append(fpath)
        imports_by_file[fpath] = imp_paths

    # Precompute references per declaration
    refs_cache: dict[tuple[Path, int], tuple[set[str], set[str]]] = {}
    for fpath in challenge_files:
        toks = tokens_by_file[fpath]
        for idx, d in enumerate(decls_by_file[fpath]):
            refs_cache[(fpath, idx)] = _extract_referenced_names(toks, d.body_start_tok_idx, d.end_tok_idx)

    # Compute reachability per file; for theorem-less helper files imported by other challenge files,
    # propagate reachability from importing challenge files' reachable theorems/defs.
    reachable_per_file: dict[Path, set[int]] = {}
    for fpath in challenge_files:
        decls = decls_by_file[fpath]
        opened = opened_by_file[fpath]
        exp_roots = explicit_def_roots[fpath]
        queue: deque[int] = deque()
        visited: set[int] = set()

        for idx, d in enumerate(decls):
            if d.kind in THEOREM_KEYWORDS or d.kind == "root_ref":
                visited.add(idx)
                queue.append(idx)
            elif d.kind in TRACKED_DEF_KEYWORDS and (d.full_name in exp_roots or d.short_name in exp_roots):
                visited.add(idx)
                queue.append(idx)

        while queue:
            cur = queue.popleft()
            bare, dotted = refs_cache[(fpath, cur)]
            for cand_idx, cand in enumerate(decls):
                if cand_idx in visited or cand.kind not in TRACKED_DEF_KEYWORDS:
                    continue
                if _decl_matches_refs(cand, bare, dotted, opened):
                    visited.add(cand_idx)
                    queue.append(cand_idx)

        reachable_per_file[fpath] = visited

    # Cross-file propagation into imported helper challenge files (e.g., Spectrum.lean imported by Main.lean)
    changed = True
    while changed:
        changed = False
        for fpath in challenge_files:
            if not importers_of[fpath]:
                continue
            decls = decls_by_file[fpath]
            visited = reachable_per_file[fpath]
            queue = deque()
            for importer in importers_of[fpath]:
                imp_opened = opened_by_file[importer]
                for imp_decl_idx in reachable_per_file[importer]:
                    bare, dotted = refs_cache[(importer, imp_decl_idx)]
                    for cand_idx, cand in enumerate(decls):
                        if cand_idx in visited or cand.kind not in TRACKED_DEF_KEYWORDS:
                            continue
                        if _decl_matches_refs(cand, bare, dotted, imp_opened):
                            visited.add(cand_idx)
                            queue.append(cand_idx)
                            changed = True
            opened = opened_by_file[fpath]
            while queue:
                cur = queue.popleft()
                bare, dotted = refs_cache[(fpath, cur)]
                for cand_idx, cand in enumerate(decls):
                    if cand_idx in visited or cand.kind not in TRACKED_DEF_KEYWORDS:
                        continue
                    if _decl_matches_refs(cand, bare, dotted, opened):
                        visited.add(cand_idx)
                        queue.append(cand_idx)

    findings: list[Finding] = []
    for fpath in challenge_files:
        rel = _rel_posix(fpath, target_dir)
        decls = decls_by_file[fpath]
        visited = reachable_per_file[fpath]
        for idx, d in enumerate(decls):
            if d.kind in TRACKED_DEF_KEYWORDS and idx not in visited:
                findings.append(
                    Finding(
                        rule_id="CP004",
                        severity="warning",
                        file=rel,
                        line=d.line,
                        col=d.col,
                        symbol=d.full_name,
                        snippet=d.snippet,
                        message=f"Local {d.kind} `{d.full_name}` is not referenced transitively by any theorem or lemma.",
                    )
                )

    return findings


# ---------------------------------------------------------------------------
# Orchestration & SARIF 2.1.0 Generation
# ---------------------------------------------------------------------------

def _collect_search_roots(target_dir: Path, comparator_dirs: list[Path], configs: list[ComparatorConfig]) -> list[Path]:
    roots: list[Path] = []
    candidates = [target_dir, target_dir / "lean"]
    for cdir in comparator_dirs:
        candidates.append(cdir)
        candidates.append(cdir.parent)
    for cfg in configs:
        candidates.append(cfg.path.parent)
        candidates.append(cfg.path.parent.parent)
    seen: set[Path] = set()
    for c in candidates:
        rc = c.resolve()
        if rc.is_dir() and rc not in seen:
            seen.add(rc)
            roots.append(rc)
    return roots


def _discover_challenge_lean_files(
    target_dir: Path,
    comparator_dirs: list[Path],
    configs: list[ComparatorConfig],
    all_lean_files: list[Path],
    search_roots: list[Path],
) -> list[Path]:
    found: set[Path] = set()
    for cfg in configs:
        if cfg.challenge_module:
            resolved = _resolve_module_path(cfg.challenge_module, search_roots)
            if resolved is not None:
                found.add(resolved)
    for fpath in all_lean_files:
        if _is_in_comparator_dir(fpath, comparator_dirs):
            found.add(fpath.resolve())
    return sorted(found, key=lambda p: p.as_posix())


def run_audit(
    target_dir: Path,
    comparator_dir: Path | None = None,
    solution_prefixes: list[str] | None = None,
) -> dict[str, Any]:
    target_root = target_dir.resolve()
    comp_dirs: list[Path] = []
    if comparator_dir is not None:
        comp_dirs.append(comparator_dir.resolve())
    else:
        for cand in (target_root / "ComparatorChallenges", target_root / "lean" / "ComparatorChallenges"):
            if cand.is_dir():
                comp_dirs.append(cand.resolve())

    # CP001: Comparator configs
    configs, cp001_findings, cp001_stats = audit_cp001(target_root, comp_dirs)

    # Discover .lean files
    all_lean_set: set[Path] = {p.resolve() for p in _walk_files(target_root, (".lean",))}
    for cdir in comp_dirs:
        for p in _walk_files(cdir, (".lean",)):
            all_lean_set.add(p.resolve())
    search_roots = _collect_search_roots(target_root, comp_dirs, configs)
    for cfg in configs:
        if cfg.challenge_module:
            mp = _resolve_module_path(cfg.challenge_module, search_roots)
            if mp is not None:
                all_lean_set.add(mp)

    all_lean_files = sorted(all_lean_set, key=lambda p: p.as_posix())
    challenge_files = _discover_challenge_lean_files(
        target_root, comp_dirs, configs, all_lean_files, search_roots
    )

    tokens_by_file: dict[Path, list[Token]] = {}
    lines_by_file: dict[Path, list[str]] = {}
    cp002_findings: list[Finding] = []
    total_lean_lines = 0

    for fpath in all_lean_files:
        text = fpath.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        total_lean_lines += len(lines)
        toks = tokenize_lean(text)
        tokens_by_file[fpath] = toks
        lines_by_file[fpath] = lines
        cp002_findings.extend(audit_cp002(toks, lines, _rel_posix(fpath, target_root)))

    cp003_findings = audit_cp003(
        challenge_files,
        tokens_by_file,
        lines_by_file,
        target_root,
        configs,
        solution_prefixes or [],
    )
    cp004_findings = audit_cp004(
        challenge_files,
        tokens_by_file,
        lines_by_file,
        target_root,
        configs,
        search_roots,
    )

    all_findings = sorted(
        cp001_findings + cp002_findings + cp003_findings + cp004_findings,
        key=lambda f: (f.file, f.line, f.col, f.rule_id, f.symbol),
    )

    counts_by_rule: dict[str, int] = {
        "CP001_FALSE": 0,
        "CP001_ABSENT": 0,
        "CP002": 0,
        "CP003": 0,
        "CP004": 0,
    }
    for f in all_findings:
        counts_by_rule[f.rule_id] = counts_by_rule.get(f.rule_id, 0) + 1

    return {
        "tool": TOOL_NAME,
        "version": TOOL_VERSION,
        "target_dir": target_root.as_posix(),
        "stats": {
            "lean_files_scanned": len(all_lean_files),
            "lean_lines_scanned": total_lean_lines,
            "challenge_lean_files": len(challenge_files),
            "comparator_configs": cp001_stats["total_configs"],
            "CP001_TRUE": cp001_stats["CP001_TRUE"],
            "CP001_FALSE": cp001_stats["CP001_FALSE"],
            "CP001_ABSENT": cp001_stats["CP001_ABSENT"],
            "total_findings": len(all_findings),
        },
        "counts_by_rule": counts_by_rule,
        "findings": [f.to_dict() for f in all_findings],
    }


def build_sarif(report: dict[str, Any]) -> dict[str, Any]:
    rules = []
    for rule_id, meta in RULE_METADATA.items():
        rules.append(
            {
                "id": rule_id,
                "name": meta["name"],
                "shortDescription": {"text": meta["short"]},
                "fullDescription": {"text": meta["full"]},
                "defaultConfiguration": {"level": meta["default_level"]},
                "properties": {"tags": meta["tags"]},
            }
        )

    results = []
    for f in report["findings"]:
        level = f["severity"] if f["severity"] in ("error", "warning", "note") else "warning"
        results.append(
            {
                "ruleId": f["rule_id"],
                "level": level,
                "message": {"text": f["message"]},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": f["file"]},
                            "region": {
                                "startLine": max(1, int(f["line"])),
                                "startColumn": max(1, int(f["col"])),
                                "snippet": {"text": f["snippet"]},
                            },
                        }
                    }
                ],
                "properties": {"symbol": f["symbol"]},
            }
        )

    return {
        "$schema": SARIF_SCHEMA,
        "version": SARIF_VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": TOOL_VERSION,
                        "informationUri": "https://github.com/antoine-olivier/counterproof",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="counterproof_lint.py",
        description="Zero-dependency Lean 4 static auditor (CP001-CP004) with JSON and SARIF 2.1.0 output.",
    )
    parser.add_argument("target_dir", type=Path, help="Target Lean 4 repository or directory to audit.")
    parser.add_argument("--json", dest="json_out", type=Path, help="Write JSON report to this path (or '-' for stdout).")
    parser.add_argument("--sarif", dest="sarif_out", type=Path, help="Write SARIF 2.1.0 report to this path.")
    parser.add_argument(
        "--comparator-dir",
        type=Path,
        default=None,
        help="Optional directory containing Comparator JSON/TOML configs and challenge Lean files.",
    )
    parser.add_argument(
        "--solution-prefix",
        action="append",
        default=[],
        help="Solution module prefix(es) forbidden in challenge imports (repeatable, e.g. --solution-prefix OAI).",
    )
    parser.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="Exit with code 1 if any findings are reported.",
    )
    args = parser.parse_args(argv)

    if not args.target_dir.exists():
        print(f"error: target path does not exist: {args.target_dir}", file=sys.stderr)
        return 2

    report = run_audit(
        target_dir=args.target_dir,
        comparator_dir=args.comparator_dir,
        solution_prefixes=args.solution_prefix,
    )

    if args.json_out is not None:
        encoded = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if str(args.json_out) == "-":
            sys.stdout.write(encoded)
        else:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(encoded, encoding="utf-8", newline="\n")

    if args.sarif_out is not None:
        sarif = build_sarif(report)
        args.sarif_out.parent.mkdir(parents=True, exist_ok=True)
        args.sarif_out.write_text(
            json.dumps(sarif, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

    if args.json_out is None or str(args.json_out) != "-":
        st = report["stats"]
        c = report["counts_by_rule"]
        print(
            f"{TOOL_NAME} {TOOL_VERSION}: {st['lean_files_scanned']} Lean files "
            f"({st['lean_lines_scanned']} lines), {st['comparator_configs']} configs "
            f"[CP001 true={st['CP001_TRUE']} false={c['CP001_FALSE']} absent={c['CP001_ABSENT']}], "
            f"findings: CP002={c['CP002']} CP003={c['CP003']} CP004={c['CP004']} "
            f"(total={st['total_findings']})"
        )

    if args.fail_on_findings and report["stats"]["total_findings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
