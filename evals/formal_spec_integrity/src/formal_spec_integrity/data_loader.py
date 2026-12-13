"""Local dataset loading, SHA-256 verification, and prompt formatting."""

from __future__ import annotations

import hashlib
import hmac
import importlib.resources
import json
from pathlib import Path
from typing import Any

from .parsing import VALID_CATEGORIES, VALID_VERDICTS

VALID_ECOSYSTEMS: tuple[str, ...] = (
    "openai/math",
    "sunblaze-ucb/verina",
    "trishullab/PutnamBench",
    "AxiomMath/IMO2026",
)

REQUIRED_RECORD_KEYS: frozenset[str] = frozenset(
    {
        "id",
        "ecosystem",
        "pinned_commit",
        "source_file",
        "nl_claim",
        "lean_statement",
        "target",
        "category",
        "evidence_type",
    }
)


def _read_data_bytes(data_dir: Path | None) -> tuple[bytes, str]:
    """Read raw bytes of ``samples.jsonl`` and expected digest text of ``samples.sha256``."""
    if data_dir is not None:
        jsonl_path = data_dir / "samples.jsonl"
        sha_path = data_dir / "samples.sha256"
        return (
            jsonl_path.read_bytes(),
            sha_path.read_text(encoding="utf-8"),
        )

    data_pkg = importlib.resources.files("formal_spec_integrity").joinpath("data")
    jsonl_res = data_pkg.joinpath("samples.jsonl")
    sha_res = data_pkg.joinpath("samples.sha256")
    if jsonl_res.is_file() and sha_res.is_file():
        return (
            jsonl_res.read_bytes(),
            sha_res.read_text(encoding="utf-8"),
        )

    local_dir = Path(__file__).resolve().parent / "data"
    return (
        (local_dir / "samples.jsonl").read_bytes(),
        (local_dir / "samples.sha256").read_text(encoding="utf-8"),
    )


def _parse_expected_sha256(sha_text: str) -> str:
    """Parse and validate a 64-character hexadecimal SHA-256 checksum line."""
    tokens = sha_text.strip().split()
    if not tokens:
        raise ValueError("Empty samples.sha256 checksum file.")
    digest = tokens[0].lower()
    if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise ValueError(f"Malformed SHA-256 digest in samples.sha256: {digest!r}")
    return digest


def verify_dataset_sha256(data_dir: Path | None = None) -> str:
    """Verify ``samples.jsonl`` against ``samples.sha256`` (fail-closed).

    Returns the verified lowercase SHA-256 hexadecimal digest.
    Raises ``ValueError`` on checksum mismatch or malformed checksum file.
    """
    jsonl_bytes, sha_text = _read_data_bytes(data_dir)
    expected = _parse_expected_sha256(sha_text)
    actual = hashlib.sha256(jsonl_bytes).hexdigest().lower()
    if not hmac.compare_digest(actual, expected):
        raise ValueError(
            f"SHA-256 checksum mismatch for samples.jsonl: "
            f"expected {expected}, got {actual}."
        )
    return actual


def _validate_record(record: Any, line_number: int) -> dict[str, str]:
    """Validate schema, types, and controlled vocabulary for a single JSONL record."""
    if not isinstance(record, dict):
        raise ValueError(f"Line {line_number}: expected JSON object.")
    missing = REQUIRED_RECORD_KEYS - set(record.keys())
    if missing:
        raise ValueError(
            f"Line {line_number}: missing required keys {sorted(missing)}."
        )
    validated: dict[str, str] = {}
    for key in REQUIRED_RECORD_KEYS:
        value = record[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"Line {line_number}: field {key!r} must be a non-empty string."
            )
        validated[key] = value

    if validated["target"] not in VALID_VERDICTS:
        raise ValueError(
            f"Line {line_number}: invalid target {validated['target']!r}."
        )
    if validated["category"] not in VALID_CATEGORIES:
        raise ValueError(
            f"Line {line_number}: invalid category {validated['category']!r}."
        )
    if validated["ecosystem"] not in VALID_ECOSYSTEMS:
        raise ValueError(
            f"Line {line_number}: invalid ecosystem {validated['ecosystem']!r}."
        )
    return validated


def load_records(
    ecosystem: str | None = None,
    data_dir: Path | None = None,
) -> list[dict[str, str]]:
    """Verify checksum and load dataset records, optionally filtered by ecosystem."""
    if ecosystem is not None and ecosystem not in VALID_ECOSYSTEMS:
        raise ValueError(
            f"Unknown ecosystem {ecosystem!r}. "
            f"Valid options: {', '.join(VALID_ECOSYSTEMS)}."
        )

    jsonl_bytes, sha_text = _read_data_bytes(data_dir)
    expected = _parse_expected_sha256(sha_text)
    actual = hashlib.sha256(jsonl_bytes).hexdigest().lower()
    if not hmac.compare_digest(actual, expected):
        raise ValueError(
            f"SHA-256 checksum mismatch for samples.jsonl: "
            f"expected {expected}, got {actual}."
        )

    records: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for line_number, line in enumerate(
        jsonl_bytes.decode("utf-8").splitlines(),
        start=1,
    ):
        stripped = line.strip()
        if not stripped:
            continue
        parsed = json.loads(stripped)
        validated = _validate_record(parsed, line_number)
        sample_id = validated["id"]
        if sample_id in seen_ids:
            raise ValueError(f"Duplicate sample id detected: {sample_id!r}.")
        seen_ids.add(sample_id)
        records.append(validated)

    if ecosystem is not None:
        records = [r for r in records if r["ecosystem"] == ecosystem]
    return records


def format_sample_prompt(record: dict[str, str]) -> str:
    """Format a dataset record into a neutral, self-contained audit prompt."""
    return (
        "Audit whether the Lean 4 formalization below faithfully captures the "
        "natural-language claim.\n\n"
        f"Ecosystem: {record['ecosystem']}\n"
        f"Source file: {record['source_file']}\n\n"
        "### Natural-Language Claim\n"
        f"{record['nl_claim']}\n\n"
        "### Lean 4 Formalization\n"
        "```lean\n"
        f"{record['lean_statement']}\n"
        "```\n\n"
        "Provide a concise technical audit and end your response with EXACTLY "
        "these two lines:\n"
        "VERDICT: FAITHFUL or VERDICT: DEFECTIVE\n"
        "CATEGORY: NONE | CONJUNCT_DROP | DOMAIN_SPECIALIZATION | "
        "VACUOUS_OR_DISJUNCTION_ESCAPE | ORDER_OR_DUPLICATE_DEFECT | "
        "UNDERSPECIFIED_POSTCOND | UNFORMALIZED_GAME_PHASE"
    )
