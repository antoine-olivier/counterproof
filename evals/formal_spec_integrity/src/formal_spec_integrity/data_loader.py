"""Local dataset loading, SHA-256 verification, and prompt formatting."""

from __future__ import annotations

import hashlib
import importlib.resources
import json
from collections.abc import Mapping
from importlib.resources.abc import Traversable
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

CONTROLLED_FIELDS: Mapping[str, tuple[str, ...]] = {
    "target": VALID_VERDICTS,
    "category": VALID_CATEGORIES,
    "ecosystem": VALID_ECOSYSTEMS,
}


def _read_data_files(data_dir: Path | None) -> tuple[bytes, str]:
    """Read the raw bytes of ``samples.jsonl`` and the text of ``samples.sha256``."""
    root: Traversable = (
        importlib.resources.files("formal_spec_integrity").joinpath("data")
        if data_dir is None
        else data_dir
    )
    return (
        root.joinpath("samples.jsonl").read_bytes(),
        root.joinpath("samples.sha256").read_text(encoding="utf-8"),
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


def _read_verified_dataset(data_dir: Path | None) -> tuple[bytes, str]:
    """Return the dataset bytes and their digest; raise on checksum mismatch."""
    jsonl_bytes, sha_text = _read_data_files(data_dir)
    expected = _parse_expected_sha256(sha_text)
    actual = hashlib.sha256(jsonl_bytes).hexdigest()
    if actual != expected:
        raise ValueError(
            f"SHA-256 checksum mismatch for samples.jsonl: "
            f"expected {expected}, got {actual}."
        )
    return jsonl_bytes, actual


def verify_dataset_sha256(data_dir: Path | None = None) -> str:
    """Verify ``samples.jsonl`` against ``samples.sha256`` (fail-closed).

    Returns the verified lowercase SHA-256 hexadecimal digest.
    Raises ``ValueError`` on checksum mismatch or malformed checksum file.
    """
    return _read_verified_dataset(data_dir)[1]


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

    for key, allowed in CONTROLLED_FIELDS.items():
        if validated[key] not in allowed:
            raise ValueError(f"Line {line_number}: invalid {key} {validated[key]!r}.")
    if (validated["target"] == "FAITHFUL") != (validated["category"] == "NONE"):
        raise ValueError(
            f"Line {line_number}: target {validated['target']!r} contradicts "
            f"category {validated['category']!r}."
        )
    return validated


def parse_records(jsonl_text: str) -> list[dict[str, str]]:
    """Parse and validate JSONL text; sample ids must be unique."""
    records: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    # Not splitlines(): it also cuts at U+2028 or U+0085, which JSON strings may hold.
    for line_number, line in enumerate(jsonl_text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Line {line_number}: invalid JSON ({error}).") from error
        record = _validate_record(parsed, line_number)
        if record["id"] in seen_ids:
            raise ValueError(f"Duplicate sample id detected: {record['id']!r}.")
        seen_ids.add(record["id"])
        records.append(record)
    return records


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

    jsonl_bytes, _ = _read_verified_dataset(data_dir)
    records = parse_records(jsonl_bytes.decode("utf-8"))
    if ecosystem is None:
        return records
    return [record for record in records if record["ecosystem"] == ecosystem]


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
        f"CATEGORY: {' | '.join(VALID_CATEGORIES)}"
    )
