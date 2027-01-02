"""Invariants of the dataset loader, the label parser and the metrics (stdlib only)."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from pathlib import Path

import pytest

from formal_spec_integrity.data_loader import (
    REQUIRED_RECORD_KEYS,
    format_sample_prompt,
    load_records,
    parse_records,
    verify_dataset_sha256,
)
from formal_spec_integrity.parsing import (
    VALID_CATEGORIES,
    VALID_VERDICTS,
    compute_balanced_accuracy,
    compute_defect_recall,
    compute_false_positive_rate,
    evaluate_verdict,
    parse_category,
    parse_verdict,
)

RECORD = {
    "id": "sample_1",
    "ecosystem": "openai/math",
    "pinned_commit": "0a7d702",
    "source_file": "lean/A.lean",
    "nl_claim": "Two is two.",
    "lean_statement": "theorem target_statement : 2 = 2 := by\n  sorry",
    "target": "FAITHFUL",
    "category": "NONE",
    "evidence_type": "original",
}


def to_jsonl(*records: object) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


def write_dataset(directory: Path, text: str) -> str:
    payload = text.encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    (directory / "samples.jsonl").write_bytes(payload)
    (directory / "samples.sha256").write_text(
        f"{digest}  samples.jsonl\n", encoding="utf-8"
    )
    return digest


# ---------------------------------------------------------------------------
# Dataset loader
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("separator", [" ", " ", "\u0085"])
def test_unicode_line_separators_stay_inside_a_record(
    tmp_path: Path, separator: str
) -> None:
    """``json.dumps(ensure_ascii=False)`` leaves these characters unescaped."""
    record = RECORD | {"nl_claim": f"first{separator}second"}
    digest = write_dataset(tmp_path, to_jsonl(record))
    assert verify_dataset_sha256(tmp_path) == digest
    assert load_records(data_dir=tmp_path) == [record]


def test_blank_lines_and_crlf_are_accepted() -> None:
    other = RECORD | {"id": "sample_2"}
    text = "\r\n".join([json.dumps(RECORD), "", json.dumps(other), ""])
    assert parse_records(text) == [RECORD, other]


def test_unknown_fields_are_dropped() -> None:
    assert parse_records(to_jsonl(RECORD | {"note": "internal"})) == [RECORD]


@pytest.mark.parametrize("key", sorted(REQUIRED_RECORD_KEYS))
def test_every_field_is_required_and_non_empty(key: str) -> None:
    missing = {k: v for k, v in RECORD.items() if k != key}
    with pytest.raises(ValueError, match=r"Line 1: missing required keys"):
        parse_records(to_jsonl(missing))
    for bad in ("", "  \n", None, 3, ["x"]):
        with pytest.raises(ValueError, match=rf"Line 1: field '{key}'"):
            parse_records(to_jsonl(RECORD | {key: bad}))


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"target": "faithful"}, "invalid target"),
        ({"category": "OTHER"}, "invalid category"),
        ({"ecosystem": "openai/other"}, "invalid ecosystem"),
        ({"category": "CONJUNCT_DROP"}, "contradicts"),
        ({"target": "DEFECTIVE"}, "contradicts"),
    ],
)
def test_wrong_labels_are_rejected(changes: dict[str, str], message: str) -> None:
    valid = RECORD | {"id": "sample_0"}
    with pytest.raises(ValueError, match=f"Line 2: .*{message}"):
        parse_records(to_jsonl(valid, RECORD | changes))


def test_broken_lines_are_reported_with_their_number() -> None:
    with pytest.raises(ValueError, match="Line 2: invalid JSON"):
        parse_records(to_jsonl(RECORD) + '{"id": \n')
    with pytest.raises(ValueError, match="Line 1: expected JSON object"):
        parse_records(to_jsonl([RECORD]))


def test_duplicate_ids_are_rejected() -> None:
    with pytest.raises(ValueError, match="Duplicate sample id detected: 'sample_1'"):
        parse_records(to_jsonl(RECORD, RECORD))


@pytest.mark.parametrize(
    ("checksum", "message"),
    [
        ("", "Empty samples.sha256"),
        ("abc  samples.jsonl", "Malformed SHA-256"),
        ("g" * 64, "Malformed SHA-256"),
        ("0" * 64, "checksum mismatch"),
    ],
)
def test_bad_checksum_files_block_loading(
    tmp_path: Path, checksum: str, message: str
) -> None:
    write_dataset(tmp_path, to_jsonl(RECORD))
    (tmp_path / "samples.sha256").write_text(checksum, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        verify_dataset_sha256(tmp_path)
    with pytest.raises(ValueError, match=message):
        load_records(data_dir=tmp_path)


def test_uppercase_checksum_is_accepted(tmp_path: Path) -> None:
    digest = write_dataset(tmp_path, to_jsonl(RECORD))
    (tmp_path / "samples.sha256").write_text(digest.upper(), encoding="utf-8")
    assert verify_dataset_sha256(tmp_path) == digest


def test_prompt_text_is_frozen() -> None:
    """A change here changes the scores: it needs a new eval version."""
    assert format_sample_prompt(RECORD) == (
        "Audit whether the Lean 4 formalization below faithfully captures the "
        "natural-language claim.\n\n"
        "Ecosystem: openai/math\n"
        "Source file: lean/A.lean\n\n"
        "### Natural-Language Claim\n"
        "Two is two.\n\n"
        "### Lean 4 Formalization\n"
        "```lean\n"
        "theorem target_statement : 2 = 2 := by\n  sorry\n"
        "```\n\n"
        "Provide a concise technical audit and end your response with EXACTLY "
        "these two lines:\n"
        "VERDICT: FAITHFUL or VERDICT: DEFECTIVE\n"
        "CATEGORY: NONE | CONJUNCT_DROP | DOMAIN_SPECIALIZATION | "
        "VACUOUS_OR_DISJUNCTION_ESCAPE | ORDER_OR_DUPLICATE_DEFECT | "
        "UNDERSPECIFIED_POSTCOND | UNFORMALIZED_GAME_PHASE"
    )


# ---------------------------------------------------------------------------
# Label parser
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("verdict", VALID_VERDICTS)
@pytest.mark.parametrize("category", VALID_CATEGORIES)
def test_every_label_survives_a_round_trip(verdict: str, category: str) -> None:
    text = f"Audit.\r\nVERDICT: {verdict}\r\nCATEGORY: {category}\r\n"
    assert parse_verdict(text) == verdict
    assert parse_category(text) == category
    for expected in VALID_VERDICTS:
        score, *_ = evaluate_verdict(text, expected)
        assert score == float(expected == verdict)


@pytest.mark.parametrize(
    "text",
    [
        "verdict: defective",
        "VERDICT: DEFECTIVELY",
        "VERDICT: UNKNOWN",
        "**VERDICT: DEFECTIVE**",
        "- VERDICT: DEFECTIVE",
        "VERDICT DEFECTIVE",
    ],
)
def test_near_miss_labels_do_not_count(text: str) -> None:
    assert parse_verdict(text) is None


def test_missing_output_is_unparseable() -> None:
    assert parse_verdict(None) is None
    assert parse_category(None) is None


def test_invalid_ground_truth_raises() -> None:
    with pytest.raises(ValueError, match="Invalid ground-truth"):
        evaluate_verdict("VERDICT: FAITHFUL", "MAYBE")


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


def test_metrics_match_the_confusion_matrix() -> None:
    """Check every confusion matrix with up to three samples per cell."""
    for tp, fn, tn, fp in itertools.product(range(4), repeat=4):
        pairs = (
            [("DEFECTIVE", 1.0)] * tp
            + [("DEFECTIVE", 0.0)] * fn
            + [("FAITHFUL", 1.0)] * tn
            + [("FAITHFUL", 0.0)] * fp
        )
        recall = compute_defect_recall(pairs)
        rate = compute_false_positive_rate(pairs)
        balanced = compute_balanced_accuracy(pairs)
        assert math.isnan(recall) == (tp + fn == 0)
        assert math.isnan(rate) == (tn + fp == 0)
        assert math.isnan(balanced) == (tp + fn == 0 or tn + fp == 0)
        if tp + fn:
            assert recall == pytest.approx(tp / (tp + fn))
        if tn + fp:
            assert rate == pytest.approx(fp / (tn + fp))
        if not math.isnan(balanced):
            assert balanced == pytest.approx((recall + 1 - rate) / 2)
            assert 0.0 <= balanced <= 1.0


def test_metrics_ignore_order_unscored_samples_and_unknown_targets() -> None:
    pairs = [("DEFECTIVE", 1.0), ("DEFECTIVE", 0.0), ("FAITHFUL", 1.0)]
    noise = [("DEFECTIVE", math.nan), ("FAITHFUL", math.nan), ("", 0.0)]
    for metric in (
        compute_defect_recall,
        compute_false_positive_rate,
        compute_balanced_accuracy,
    ):
        for order in itertools.permutations(pairs):
            assert metric([*noise, *order]) == pytest.approx(metric(pairs))


@pytest.mark.parametrize("answer", VALID_VERDICTS)
def test_constant_answers_score_one_half(answer: str) -> None:
    """A model that always gives the same answer gets no credit."""
    pairs = [
        (record["target"], float(record["target"] == answer))
        for record in load_records()
    ]
    assert compute_balanced_accuracy(pairs) == pytest.approx(0.5)
