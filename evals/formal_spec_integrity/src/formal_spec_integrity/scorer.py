"""Deterministic anchored-label scorer and epoch-safe metrics for formal_spec_integrity."""

from __future__ import annotations

from inspect_ai.scorer import (
    CORRECT,
    INCORRECT,
    Metric,
    SampleScore,
    Score,
    Scorer,
    Target,
    accuracy,
    metric,
    scorer,
    value_to_float,
)
from inspect_ai.solver import TaskState

from .parsing import (
    CATEGORY_PATTERN,
    UNPARSEABLE_EXPLANATION,
    VALID_CATEGORIES,
    VALID_VERDICTS,
    VERDICT_PATTERN,
    compute_balanced_accuracy,
    compute_defect_recall,
    compute_false_positive_rate,
    evaluate_verdict,
    parse_category,
    parse_verdict,
)

__all__ = [
    "CATEGORY_PATTERN",
    "UNPARSEABLE_EXPLANATION",
    "VALID_CATEGORIES",
    "VALID_VERDICTS",
    "VERDICT_PATTERN",
    "balanced_accuracy",
    "defect_recall",
    "false_positive_rate",
    "parse_category",
    "parse_verdict",
    "spec_integrity_scorer",
]


@metric
def defect_recall() -> Metric:
    """Sensitivity (true-positive rate) on samples with target == DEFECTIVE.

    Reads only reduced numeric score values and immutable ``sample_metadata``;
    never mutates input scores. Returns ``nan`` when no DEFECTIVE samples exist.
    """
    to_float = value_to_float()

    def compute(scores: list[SampleScore]) -> float:
        pairs = tuple(
            (
                str((sample_score.sample_metadata or {}).get("target_verdict", "")),
                to_float(sample_score.score.value),
            )
            for sample_score in scores
        )
        return compute_defect_recall(pairs)

    return compute


@metric
def false_positive_rate() -> Metric:
    """False-alarm rate (``1 - specificity``) on samples with target == FAITHFUL.

    Reads only reduced numeric score values and immutable ``sample_metadata``;
    never mutates input scores. Returns ``nan`` when no FAITHFUL samples exist.
    """
    to_float = value_to_float()

    def compute(scores: list[SampleScore]) -> float:
        pairs = tuple(
            (
                str((sample_score.sample_metadata or {}).get("target_verdict", "")),
                to_float(sample_score.score.value),
            )
            for sample_score in scores
        )
        return compute_false_positive_rate(pairs)

    return compute


@metric
def balanced_accuracy() -> Metric:
    """Macro-average of ``defect_recall`` and faithful specificity (``1 - FPR``).

    Reads only reduced numeric score values and immutable ``sample_metadata``;
    never mutates input scores. Returns ``nan`` if either class is absent.
    """
    to_float = value_to_float()

    def compute(scores: list[SampleScore]) -> float:
        pairs = tuple(
            (
                str((sample_score.sample_metadata or {}).get("target_verdict", "")),
                to_float(sample_score.score.value),
            )
            for sample_score in scores
        )
        return compute_balanced_accuracy(pairs)

    return compute


@scorer(
    metrics=[
        accuracy(),
        defect_recall(),
        false_positive_rate(),
        balanced_accuracy(),
    ]
)
def spec_integrity_scorer() -> Scorer:
    """Deterministic anchored-label scorer for Lean 4 specification integrity.

    Parses the last line-anchored ``VERDICT: FAITHFUL`` or ``VERDICT: DEFECTIVE``
    line without executing model code or invoking an LLM judge.
    """

    async def score(state: TaskState, target: Target) -> Score:
        completion = (
            state.output.completion
            if state.output is not None and state.output.completion is not None
            else ""
        )
        numeric_score, predicted_verdict, predicted_category, explanation = (
            evaluate_verdict(completion, target.text)
        )
        score_metadata = {
            "expected_verdict": target.text.strip().upper(),
            "predicted_verdict": predicted_verdict,
            "expected_category": (state.metadata or {}).get("category"),
            "predicted_category": predicted_category,
        }
        return Score(
            value=CORRECT if numeric_score >= 1.0 else INCORRECT,
            answer=predicted_verdict,
            explanation=explanation,
            metadata=score_metadata,
        )

    return score
