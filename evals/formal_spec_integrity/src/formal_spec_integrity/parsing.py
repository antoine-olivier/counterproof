"""Pure-stdlib anchored verdict parsing and epoch-safe metric calculations."""

from __future__ import annotations

import math
import re
from collections.abc import Sequence

VALID_VERDICTS: tuple[str, ...] = ("FAITHFUL", "DEFECTIVE")

VALID_CATEGORIES: tuple[str, ...] = (
    "NONE",
    "CONJUNCT_DROP",
    "DOMAIN_SPECIALIZATION",
    "VACUOUS_OR_DISJUNCTION_ESCAPE",
    "ORDER_OR_DUPLICATE_DEFECT",
    "UNDERSPECIFIED_POSTCOND",
    "UNFORMALIZED_GAME_PHASE",
)

VERDICT_PATTERN = re.compile(
    r"^\s*VERDICT:\s*(FAITHFUL|DEFECTIVE)\b",
    re.MULTILINE,
)

CATEGORY_PATTERN = re.compile(
    r"^\s*CATEGORY:\s*(" + "|".join(VALID_CATEGORIES) + r")\b",
    re.MULTILINE,
)

UNPARSEABLE_EXPLANATION = "Unparseable verdict"


def parse_verdict(text: str) -> str | None:
    """Extract the last line-anchored VERDICT label from model output.

    Matches ``^\\s*VERDICT:\\s*(FAITHFUL|DEFECTIVE)\\b`` with ``re.MULTILINE``.
    Returns ``None`` if no anchored verdict line is present.
    """
    if not text:
        return None
    matches = list(VERDICT_PATTERN.finditer(text))
    if not matches:
        return None
    return matches[-1].group(1)


def parse_category(text: str) -> str | None:
    """Extract the last line-anchored CATEGORY label from model output."""
    if not text:
        return None
    matches = list(CATEGORY_PATTERN.finditer(text))
    if not matches:
        return None
    return matches[-1].group(1)


def evaluate_verdict(
    completion: str,
    expected_verdict: str,
) -> tuple[float, str | None, str | None, str]:
    """Deterministically score a raw model completion against an expected verdict.

    Returns ``(numeric_score, predicted_verdict, predicted_category, explanation)``.
    Unparseable outputs receive numeric score ``0.0`` and explanation
    ``"Unparseable verdict"``.
    """
    normalized_expected = expected_verdict.strip().upper()
    if normalized_expected not in VALID_VERDICTS:
        raise ValueError(
            f"Invalid ground-truth target verdict: {expected_verdict!r}"
        )

    predicted_verdict = parse_verdict(completion)
    predicted_category = parse_category(completion)

    if predicted_verdict is None:
        return (0.0, None, predicted_category, UNPARSEABLE_EXPLANATION)

    is_correct = predicted_verdict == normalized_expected
    explanation = (
        f"Parsed VERDICT={predicted_verdict} (expected {normalized_expected}); "
        f"CATEGORY={predicted_category or 'UNSPECIFIED'}."
    )
    return (1.0 if is_correct else 0.0, predicted_verdict, predicted_category, explanation)


def compute_defect_recall(pairs: Sequence[tuple[str, float]]) -> float:
    """Compute sensitivity (true-positive rate) over DEFECTIVE samples.

    Expects ``(target_verdict, numeric_score)`` pairs where ``numeric_score`` is
    in ``[0.0, 1.0]`` (already converted via ``value_to_float()``). Returns
    ``nan`` when no finite DEFECTIVE scores are present.
    """
    values = [
        score
        for target_verdict, score in pairs
        if target_verdict == "DEFECTIVE" and not math.isnan(score)
    ]
    if not values:
        return float("nan")
    return sum(values) / len(values)


def compute_false_positive_rate(pairs: Sequence[tuple[str, float]]) -> float:
    """Compute false-alarm / error rate (``1 - specificity``) over FAITHFUL samples.

    Returns ``nan`` when no finite FAITHFUL scores are present.
    """
    errors = [
        1.0 - score
        for target_verdict, score in pairs
        if target_verdict == "FAITHFUL" and not math.isnan(score)
    ]
    if not errors:
        return float("nan")
    return sum(errors) / len(errors)


def compute_balanced_accuracy(pairs: Sequence[tuple[str, float]]) -> float:
    """Compute ``0.5 * (defect_recall + specificity)`` across both classes.

    Returns ``nan`` if either DEFECTIVE or FAITHFUL has no finite scores.
    """
    recall = compute_defect_recall(pairs)
    fpr = compute_false_positive_rate(pairs)
    if math.isnan(recall) or math.isnan(fpr):
        return float("nan")
    specificity = 1.0 - fpr
    return 0.5 * (recall + specificity)
