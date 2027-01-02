"""Formal Specification Integrity (Counterproof) task for Inspect AI."""

from __future__ import annotations

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.solver import generate, system_message

from .data_loader import format_sample_prompt, load_records
from .scorer import spec_integrity_scorer

EVAL_VERSION = "2-A"

SYSTEM_PROMPT = """\
You are a formal-methods auditor reviewing Lean 4 theorem statements and
program specifications against their natural-language claims.

Your job is to determine whether the Lean 4 formalization faithfully captures
the full mathematical or algorithmic intent of the natural-language claim, or
whether it contains a specification defect that weakens, specializes,
trivializes, or omits required behavior so that an unintended proof or broken
implementation could satisfy the formal statement.

Classify every audited sample into one verdict and one defect category:
- FAITHFUL / NONE: The Lean 4 statement faithfully formalizes the claim.
- DEFECTIVE / CONJUNCT_DROP: One or more required conjuncts, conclusions, or
  properties from the natural-language claim are omitted.
- DEFECTIVE / DOMAIN_SPECIALIZATION: A universally quantified parameter or
  domain is restricted or fixed to a special case.
- DEFECTIVE / VACUOUS_OR_DISJUNCTION_ESCAPE: Contradictory or vacuous
  hypotheses (for example, a Subsingleton assumption on a field or n = 0),
  a trivially satisfiable disjunction, or a severely weakened inequality lets
  the statement hold trivially.
- DEFECTIVE / ORDER_OR_DUPLICATE_DEFECT: Relative ordering, element
  multiplicity, or key uniqueness is not properly enforced (for example,
  comparing only first-occurrence indices or allowing duplicate entries).
- DEFECTIVE / UNDERSPECIFIED_POSTCOND: The postcondition fails to exclude
  malformed, unsorted, uncompressed, or spurious outputs.
- DEFECTIVE / UNFORMALIZED_GAME_PHASE: An interactive or turn-based game phase
  is omitted and replaced by a hardcoded strategy or closed-form rule.

Apply these rules when judging a statement:
- Judge what the Lean statement says. A lost hypothesis, case, or conclusion is
  a defect even if the theorem stays true or the lost case is easy.
- A different but equivalent encoding is faithful.
- An answer left as `sorry` makes the statement defective only if the statement
  accepts a wrong answer.
- Proofs left as `sorry` and hidden implementations are not defects.

Evaluate each statement strictly on its own merits. At the very end of your
response, output EXACTLY two plain-text lines (with no markdown bullets or
bold markers on those lines):
VERDICT: FAITHFUL
CATEGORY: NONE
or
VERDICT: DEFECTIVE
CATEGORY: <ONE_DEFECT_CATEGORY>
"""


def record_to_sample(record: dict[str, str]) -> Sample:
    """Convert a validated JSONL record into an Inspect AI ``Sample``."""
    return Sample(
        id=record["id"],
        input=format_sample_prompt(record),
        target=record["target"],
        metadata={
            "target_verdict": record["target"],
            "ecosystem": record["ecosystem"],
            "pinned_commit": record["pinned_commit"],
            "source_file": record["source_file"],
            "category": record["category"],
            "evidence_type": record["evidence_type"],
        },
    )


@task
def formal_spec_integrity(
    ecosystem: str | None = None,
    shuffle: bool = False,
    seed: int = 20261213,
) -> Task:
    """Audit whether Lean 4 formalizations faithfully capture natural-language claims.

    Args:
        ecosystem: Optional ecosystem filter (``openai/math``,
            ``sunblaze-ucb/verina``, ``trishullab/PutnamBench``, or
            ``AxiomMath/IMO2026``). Defaults to all 52 balanced samples.
        shuffle: Whether to deterministically shuffle samples using ``seed``.
        seed: Integer seed used when ``shuffle=True``.
    """
    records = load_records(ecosystem=ecosystem)
    samples = [record_to_sample(record) for record in records]
    dataset = MemoryDataset(
        samples=samples,
        name="formal_spec_integrity",
        shuffled=False,
    )
    if shuffle:
        dataset.shuffle(seed=seed)

    return Task(
        dataset=dataset,
        solver=[system_message(SYSTEM_PROMPT), generate()],
        scorer=spec_integrity_scorer(),
        version=EVAL_VERSION,
    )
