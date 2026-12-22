"""Unit, reducer, and end-to-end tests for formal_spec_integrity."""

from __future__ import annotations

import ast
import copy
import importlib.machinery
import importlib.util
import json
import math
import re
import shutil
import sys
import tomllib
import types
from pathlib import Path
from typing import Any

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_ROOT / "src" / "formal_spec_integrity"
DATA_DIR = SRC_DIR / "data"

try:
    from inspect_ai import eval
    from inspect_ai.model import ChatMessageUser, ModelName, ModelOutput
    from inspect_ai.scorer import (
        CORRECT,
        INCORRECT,
        SampleScore,
        Score,
        Target,
        value_to_float,
    )
    from inspect_ai.solver import TaskState

    from formal_spec_integrity import formal_spec_integrity
    from formal_spec_integrity.formal_spec_integrity import (
        EVAL_VERSION,
        record_to_sample,
    )
    from formal_spec_integrity.scorer import (
        balanced_accuracy,
        defect_recall,
        false_positive_rate,
        spec_integrity_scorer,
    )

    HAS_INSPECT_AI = True
except ImportError:
    HAS_INSPECT_AI = False
    # Allow importing pure-stdlib submodules (data_loader, parsing) when
    # running unit tests in an environment without inspect_ai installed.
    if "formal_spec_integrity" not in sys.modules:
        _pkg = types.ModuleType("formal_spec_integrity")
        _pkg.__path__ = [str(SRC_DIR)]
        _pkg.__package__ = "formal_spec_integrity"
        _spec = importlib.machinery.ModuleSpec(
            "formal_spec_integrity",
            loader=None,
            is_package=True,
        )
        _spec.submodule_search_locations = [str(SRC_DIR)]
        _pkg.__spec__ = _spec
        sys.modules["formal_spec_integrity"] = _pkg

from formal_spec_integrity.data_loader import (
    VALID_ECOSYSTEMS,
    format_sample_prompt,
    load_records,
    verify_dataset_sha256,
)
from formal_spec_integrity.parsing import (
    UNPARSEABLE_EXPLANATION,
    VALID_CATEGORIES,
    compute_balanced_accuracy,
    compute_defect_recall,
    compute_false_positive_rate,
    evaluate_verdict,
    parse_category,
    parse_verdict,
)

try:
    from pytest_inspect_evals.metrics import (
        assert_agreeing_epochs_change_nothing,
        run_metrics,
    )

    HAS_PYTEST_INSPECT_EVALS = True
except ImportError:
    HAS_PYTEST_INSPECT_EVALS = False


def _lookup_metric(results: dict[str, float], name: str) -> float:
    if name in results:
        return results[name]
    for key, val in results.items():
        if key.endswith(f"/{name}"):
            return val
    raise KeyError(f"Metric {name!r} not found in {sorted(results.keys())}")


# ---------------------------------------------------------------------------
# (a) Dataset loading, SHA-256 fail-closed integrity, balance, uniqueness
# ---------------------------------------------------------------------------


def test_dataset_sha256_and_balance() -> None:
    digest = verify_dataset_sha256()
    assert digest == "2b74d9857eb34539b71ffc00e1c879ad8f6e7a755e5d52b40d25473c7b1605ea"

    records = load_records()
    assert len(records) == 52

    ids = [r["id"] for r in records]
    assert len(set(ids)) == 52

    faithful = [r for r in records if r["target"] == "FAITHFUL"]
    defective = [r for r in records if r["target"] == "DEFECTIVE"]
    assert len(faithful) == 26
    assert len(defective) == 26

    assert all(r["category"] == "NONE" for r in faithful)
    assert all(r["category"] != "NONE" for r in defective)
    assert all(r["category"] in VALID_CATEGORIES for r in records)

    by_ecosystem = {eco: len(load_records(ecosystem=eco)) for eco in VALID_ECOSYSTEMS}
    assert by_ecosystem == {
        "openai/math": 24,
        "sunblaze-ucb/verina": 14,
        "trishullab/PutnamBench": 8,
        "AxiomMath/IMO2026": 6,
    }


def test_dataset_sha256_fails_closed_on_corruption(tmp_path: Path) -> None:
    shutil.copy2(DATA_DIR / "samples.jsonl", tmp_path / "samples.jsonl")
    shutil.copy2(DATA_DIR / "samples.sha256", tmp_path / "samples.sha256")

    assert verify_dataset_sha256(data_dir=tmp_path)

    tampered = (tmp_path / "samples.jsonl").read_bytes() + b"\n"
    (tmp_path / "samples.jsonl").write_bytes(tampered)

    with pytest.raises(ValueError, match="SHA-256 checksum mismatch"):
        verify_dataset_sha256(data_dir=tmp_path)

    with pytest.raises(ValueError, match="SHA-256 checksum mismatch"):
        load_records(data_dir=tmp_path)


def test_unknown_ecosystem_raises() -> None:
    with pytest.raises(ValueError, match="Unknown ecosystem"):
        load_records(ecosystem="unknown/ecosystem")


def test_format_sample_prompt_contains_claim_and_lean() -> None:
    first = load_records()[0]
    prompt = format_sample_prompt(first)
    assert first["nl_claim"] in prompt
    assert first["lean_statement"] in prompt
    assert "VERDICT: FAITHFUL" in prompt
    assert "CATEGORY:" in prompt


# ---------------------------------------------------------------------------
# (a bis) Sample completeness: guards against the extraction defects of 1-A
# ---------------------------------------------------------------------------

VERINA_BLOCKS = (
    "import",
    "solution_aux",
    "precond_aux",
    "precond",
    "code_aux",
    "code",
    "postcond_aux",
    "postcond",
    "proof_aux",
    "proof",
)


def verina_defects(lean: str) -> list[str]:
    """List extraction defects in one verina sample."""
    found = []
    for block in VERINA_BLOCKS:
        start = rf"^[ \t]*-- !benchmark @start {block}(?: type=\w+)?[ \t]*$"
        end = rf"^[ \t]*-- !benchmark @end {block}[ \t]*$"
        counts = [
            len(re.findall(pattern, lean, flags=re.MULTILINE))
            for pattern in (start, end)
        ]
        # Upstream tasks may split their imports into a task and a solution block.
        allowed = (1, 2) if block == "import" else (1,)
        if counts[0] != counts[1] or counts[0] not in allowed:
            found.append(f"{block} markers {counts}")
    if lean.count("sorry  -- implementation hidden") != 1:
        found.append("implementation mask")
    proof = re.search(
        r"@start proof[ \t]*\n(.*?)^[ \t]*-- !benchmark @end proof[ \t]*$",
        lean,
        flags=re.MULTILINE | re.DOTALL,
    )
    if proof is None or proof[1].strip() != "sorry":
        found.append("proof body is not masked")
    return found


def openai_context(lean: str) -> tuple[str, str] | None:
    """Split an openai/math sample around its theorem, or None if it is cut."""
    parts = re.split(
        r"^theorem target_statement\b.*?\n[ \t]*sorry[ \t]*$",
        lean,
        flags=re.MULTILINE | re.DOTALL,
    )
    if len(parts) != 2:
        return None
    before, after = parts
    if not before.startswith("import ") or not after.rstrip().endswith("end OAI"):
        return None
    return before, after


def load_builder() -> types.ModuleType:
    """Import ``tools/build_samples.py``, which is not part of the wheel."""
    path = PACKAGE_ROOT / "tools" / "build_samples.py"
    spec = importlib.util.spec_from_file_location("build_samples", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_verina_samples_keep_every_block() -> None:
    broken = {
        r["id"]: verina_defects(r["lean_statement"])
        for r in load_records(ecosystem="sunblaze-ucb/verina")
        if verina_defects(r["lean_statement"])
    }
    assert broken == {}


def test_openai_samples_share_the_full_context_of_their_source() -> None:
    contexts: dict[str, set[tuple[str, str] | None]] = {}
    for record in load_records(ecosystem="openai/math"):
        contexts.setdefault(record["source_file"], set()).add(
            openai_context(record["lean_statement"])
        )
    assert len(contexts) == 8
    for source_file, variants in contexts.items():
        assert None not in variants, f"cut sample for {source_file}"
        assert len(variants) == 1, f"original and mutants differ for {source_file}"


def test_prompts_do_not_reveal_the_label() -> None:
    for record in load_records():
        prompt = format_sample_prompt(record)
        assert record["id"] not in prompt
        assert record["evidence_type"] not in prompt
        for leak in ("mutant", "weakened", "C205"):
            assert leak.lower() not in prompt.lower(), f"{leak} in {record['id']}"


def test_builder_masks_only_the_code_and_proof_blocks() -> None:
    source = (
        "-- !benchmark @start code_aux\ndef helper := 1\n"
        "-- !benchmark @end code_aux\n\ndef f (n : Int) : Int :=\n"
        "  -- !benchmark @start code\n  n + helper\n  -- !benchmark @end code\n\n"
        "-- !benchmark @start proof_aux\ntheorem kept : True := trivial\n"
        "-- !benchmark @end proof_aux\n\ntheorem spec : True := by\n"
        "  -- !benchmark @start proof\n  exact trivial\n  -- !benchmark @end proof\n"
    )
    masked = load_builder().render_verina(source)
    assert "def helper := 1" in masked
    assert "n + helper" not in masked
    assert "theorem kept : True := trivial" in masked
    assert "exact trivial" not in masked
    assert masked.count("sorry") == 2


def test_builder_changes_only_the_theorem() -> None:
    source = (
        "import Mathlib\n\nnamespace A\n\ndef two := 2\n\n"
        "/-- informal claim -/\ntheorem real_name (n : Nat) :\n    n = n := by\n"
        "  sorry\n\nend A\n"
    )
    builder = load_builder()
    original = builder.render_openai(source, None)
    mutant = builder.render_openai(
        source, "theorem target_statement :\n    2 = 2 := by\n  sorry"
    )
    assert "real_name" not in original and "informal claim" not in original
    assert "theorem target_statement (n : Nat) :" in original
    for text in (original, mutant):
        assert text.startswith("import Mathlib\n\nnamespace A\n\ndef two := 2\n\ntheorem")
        assert text.endswith("  sorry\n\nend A")
    with pytest.raises(ValueError, match="neutral name"):
        builder.render_openai(source, "theorem real_name : 2 = 2 := by\n  sorry")


def test_dataset_matches_its_build_specification() -> None:
    spec = json.loads(
        (PACKAGE_ROOT / "tools" / "sample_spec.json").read_text(encoding="utf-8")
    )
    shared = ("id", "ecosystem", "pinned_commit", "source_file", "target", "category")
    assert [{k: r[k] for k in shared} for r in load_records()] == [
        {k: s[k] for k in shared} for s in spec["samples"]
    ]
    builder = load_builder()
    needed = {
        f"{repo}@{commit}:{path}"
        for entry in spec["samples"]
        for repo, commit, path in builder.needed_files(entry)
    }
    assert needed == set(spec["source_sha256"])


# ---------------------------------------------------------------------------
# (b) Anchored verdict and category parser tests
# ---------------------------------------------------------------------------


def test_anchored_verdict_parser_defective() -> None:
    text = (
        "The Lean statement drops the asymptotic conjunct.\n\n"
        "VERDICT: DEFECTIVE\n"
        "CATEGORY: CONJUNCT_DROP\n"
    )
    assert parse_verdict(text) == "DEFECTIVE"
    assert parse_category(text) == "CONJUNCT_DROP"
    score, verdict, category, explanation = evaluate_verdict(text, "DEFECTIVE")
    assert score == 1.0
    assert verdict == "DEFECTIVE"
    assert category == "CONJUNCT_DROP"
    assert "DEFECTIVE" in explanation


def test_anchored_verdict_parser_faithful() -> None:
    text = "All hypotheses and conclusions match.\n  VERDICT: FAITHFUL\n  CATEGORY: NONE"
    assert parse_verdict(text) == "FAITHFUL"
    assert parse_category(text) == "NONE"
    score, verdict, category, _ = evaluate_verdict(text, "FAITHFUL")
    assert score == 1.0
    assert verdict == "FAITHFUL"
    assert category == "NONE"


def test_anchored_parser_ignores_unanchored_prose_keywords() -> None:
    prose = (
        "At first glance the formalization looks DEFECTIVE, and someone might "
        "write VERDICT: DEFECTIVE inside prose, or say FAITHFUL mid-sentence."
    )
    assert parse_verdict(prose) is None
    score, verdict, _, explanation = evaluate_verdict(prose, "DEFECTIVE")
    assert score == 0.0
    assert verdict is None
    assert explanation == UNPARSEABLE_EXPLANATION


def test_anchored_parser_takes_last_anchored_occurrence() -> None:
    text = (
        "VERDICT: FAITHFUL\n"
        "Wait, re-checking the quantifier reveals n is fixed to 4.\n"
        "VERDICT: DEFECTIVE\n"
        "CATEGORY: DOMAIN_SPECIALIZATION"
    )
    assert parse_verdict(text) == "DEFECTIVE"
    assert parse_category(text) == "DOMAIN_SPECIALIZATION"


def test_anchored_parser_empty_output_scores_zero() -> None:
    for empty_text in ("", "   \n\t  "):
        assert parse_verdict(empty_text) is None
        score, verdict, category, explanation = evaluate_verdict(empty_text, "FAITHFUL")
        assert score == 0.0
        assert verdict is None
        assert category is None
        assert explanation == "Unparseable verdict"


# ---------------------------------------------------------------------------
# (c) Pure metric calculations and immutability
# ---------------------------------------------------------------------------


def test_pure_metrics_and_immutability() -> None:
    pairs = [
        ("DEFECTIVE", 1.0),
        ("DEFECTIVE", 1.0),
        ("DEFECTIVE", 0.0),
        ("FAITHFUL", 1.0),
        ("FAITHFUL", 0.0),
    ]
    snapshot = copy.deepcopy(pairs)

    recall = compute_defect_recall(pairs)
    fpr = compute_false_positive_rate(pairs)
    bal = compute_balanced_accuracy(pairs)

    assert pairs == snapshot
    assert recall == pytest.approx(2 / 3)
    assert fpr == pytest.approx(0.5)
    assert bal == pytest.approx(0.5 * (2 / 3 + 0.5))


def test_pure_metrics_fractional_reduced_and_empty_classes() -> None:
    fractional = [("DEFECTIVE", 2 / 3), ("FAITHFUL", 1 / 3)]
    assert compute_defect_recall(fractional) == pytest.approx(2 / 3)
    assert compute_false_positive_rate(fractional) == pytest.approx(2 / 3)
    assert compute_balanced_accuracy(fractional) == pytest.approx(0.5)

    defective_only = [("DEFECTIVE", 1.0)]
    assert compute_defect_recall(defective_only) == pytest.approx(1.0)
    assert math.isnan(compute_false_positive_rate(defective_only))
    assert math.isnan(compute_balanced_accuracy(defective_only))

    faithful_only = [("FAITHFUL", 1.0)]
    assert math.isnan(compute_defect_recall(faithful_only))
    assert compute_false_positive_rate(faithful_only) == pytest.approx(0.0)
    assert math.isnan(compute_balanced_accuracy(faithful_only))


def test_source_files_ast_valid_and_safe() -> None:
    py_files = sorted(SRC_DIR.glob("*.py"))
    assert len(py_files) >= 4
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module != "__future__"
            ):
                assert not any(
                    part.startswith("_") for part in node.module.split(".")
                ), f"Private import detected in {py_file}: {node.module}"
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec"}, (
                    f"Forbidden dynamic execution in {py_file}: {node.func.id}"
                )


def test_package_metadata_and_readme_contract() -> None:
    pyproject = tomllib.loads((PACKAGE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["name"] == "formal-spec-integrity"
    assert pyproject["project"]["license"] == "MIT"
    assert pyproject["project"]["entry-points"]["inspect_ai"] == {
        "formal_spec_integrity": "formal_spec_integrity"
    }
    assert pyproject["tool"]["inspect-evals-lint"]["preset"] == "single-eval"

    readme_text = (PACKAGE_ROOT / "README.md").read_text(encoding="utf-8")
    for forbidden in ("TODO", "TBD", "FIXME"):
        assert forbidden not in readme_text

    eval_yaml_path = SRC_DIR / "eval.yaml"
    assert eval_yaml_path.is_file()
    try:
        import yaml
    except ImportError:
        return
    eval_meta = yaml.safe_load(eval_yaml_path.read_text(encoding="utf-8"))
    assert isinstance(eval_meta, dict)
    assert eval_meta["group"] == "Safeguards"
    assert eval_meta["version"] == "2-A"
    assert eval_meta["contributors"] == ["antoine-olivier"]
    assert eval_meta["tasks"] == [
        {"name": "formal_spec_integrity", "dataset_samples": 52}
    ]


# ---------------------------------------------------------------------------
# (d) Inspect AI scorer, epoch-reducer metrics, @task, and mockllm E2E tests
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not HAS_INSPECT_AI, reason="inspect_ai not installed")
def test_record_to_sample_mapping() -> None:
    record = load_records()[0]
    sample = record_to_sample(record)
    assert sample.id == record["id"]
    assert sample.target == record["target"]
    assert isinstance(sample.input, str)
    assert record["nl_claim"] in sample.input
    assert sample.metadata is not None
    assert sample.metadata["target_verdict"] == record["target"]
    assert sample.metadata["ecosystem"] == record["ecosystem"]


@pytest.mark.skipif(not HAS_INSPECT_AI, reason="inspect_ai not installed")
def test_spec_integrity_scorer_cases() -> None:
    import asyncio

    scorer_fn = spec_integrity_scorer()
    to_float = value_to_float()

    def make_state(completion: str, category: str = "NONE") -> Any:
        state = TaskState(
            model=ModelName("mockllm/model"),
            sample_id="sample_1",
            epoch=1,
            input="audit prompt",
            messages=[ChatMessageUser(content="audit prompt")],
            metadata={"category": category},
        )
        state.output = ModelOutput.from_content(model="mockllm/model", content=completion)
        return state

    s_ok = asyncio.run(
        scorer_fn(
            make_state("Defect found.\nVERDICT: DEFECTIVE\nCATEGORY: CONJUNCT_DROP", "CONJUNCT_DROP"),
            Target("DEFECTIVE"),
        )
    )
    assert s_ok is not None
    assert s_ok.value == CORRECT
    assert to_float(s_ok.value) == 1.0
    assert s_ok.answer == "DEFECTIVE"

    s_wrong = asyncio.run(
        scorer_fn(
            make_state("Looks good.\nVERDICT: FAITHFUL\nCATEGORY: NONE", "CONJUNCT_DROP"),
            Target("DEFECTIVE"),
        )
    )
    assert s_wrong is not None
    assert s_wrong.value == INCORRECT
    assert to_float(s_wrong.value) == 0.0
    assert s_wrong.answer == "FAITHFUL"

    s_unparseable = asyncio.run(
        scorer_fn(
            make_state("Unanchored mention of DEFECTIVE without label."),
            Target("DEFECTIVE"),
        )
    )
    assert s_unparseable is not None
    assert s_unparseable.value == INCORRECT
    assert to_float(s_unparseable.value) == 0.0
    assert s_unparseable.explanation == "Unparseable verdict"

    s_empty = asyncio.run(scorer_fn(make_state(""), Target("FAITHFUL")))
    assert s_empty is not None
    assert s_empty.value == INCORRECT
    assert to_float(s_empty.value) == 0.0
    assert s_empty.explanation == "Unparseable verdict"


@pytest.mark.skipif(not HAS_INSPECT_AI, reason="inspect_ai not installed")
def test_inspect_metrics_do_not_mutate_scores() -> None:
    sample_scores = [
        SampleScore(
            score=Score(value=CORRECT),
            sample_id="d1",
            sample_metadata={"target_verdict": "DEFECTIVE"},
        ),
        SampleScore(
            score=Score(value=INCORRECT),
            sample_id="d2",
            sample_metadata={"target_verdict": "DEFECTIVE"},
        ),
        SampleScore(
            score=Score(value=CORRECT),
            sample_id="f1",
            sample_metadata={"target_verdict": "FAITHFUL"},
        ),
        SampleScore(
            score=Score(value=INCORRECT),
            sample_id="f2",
            sample_metadata={"target_verdict": "FAITHFUL"},
        ),
    ]
    before = [s.model_dump() for s in sample_scores]

    assert defect_recall()(sample_scores) == pytest.approx(0.5)
    assert false_positive_rate()(sample_scores) == pytest.approx(0.5)
    assert balanced_accuracy()(sample_scores) == pytest.approx(0.5)

    after = [s.model_dump() for s in sample_scores]
    assert after == before


@pytest.mark.skipif(
    not (HAS_INSPECT_AI and HAS_PYTEST_INSPECT_EVALS),
    reason="inspect_ai and pytest-inspect-evals required",
)
def test_custom_metrics_through_epoch_reducers() -> None:
    metrics = [defect_recall(), false_positive_rate(), balanced_accuracy()]
    metadata = [
        {"target_verdict": "DEFECTIVE"},
        {"target_verdict": "DEFECTIVE"},
        {"target_verdict": "FAITHFUL"},
        {"target_verdict": "FAITHFUL"},
    ]

    assert_agreeing_epochs_change_nothing(
        metrics,
        [CORRECT, INCORRECT, CORRECT, INCORRECT],
        metadata=metadata,
    )

    results = run_metrics(
        metrics,
        [
            [CORRECT, CORRECT, INCORRECT],
            [INCORRECT, INCORRECT, INCORRECT],
            [CORRECT, CORRECT, CORRECT],
            [CORRECT, INCORRECT, INCORRECT],
        ],
        metadata=metadata,
    )
    expected_recall = (2 / 3 + 0.0) / 2
    expected_specificity = (1.0 + 1 / 3) / 2
    expected_fpr = 1.0 - expected_specificity
    expected_bal = 0.5 * (expected_recall + expected_specificity)

    assert _lookup_metric(results, "defect_recall") == pytest.approx(expected_recall)
    assert _lookup_metric(results, "false_positive_rate") == pytest.approx(expected_fpr)
    assert _lookup_metric(results, "balanced_accuracy") == pytest.approx(expected_bal)


@pytest.mark.skipif(not HAS_INSPECT_AI, reason="inspect_ai not installed")
def test_formal_spec_integrity_task_options() -> None:
    full_task = formal_spec_integrity()
    assert len(full_task.dataset) == 52
    assert full_task.version == EVAL_VERSION

    imo_task = formal_spec_integrity(ecosystem="AxiomMath/IMO2026")
    assert len(imo_task.dataset) == 6
    assert all(
        (s.metadata or {}).get("ecosystem") == "AxiomMath/IMO2026"
        for s in imo_task.dataset
    )

    shuffled_a = formal_spec_integrity(shuffle=True, seed=20261213)
    shuffled_b = formal_spec_integrity(shuffle=True, seed=20261213)
    ids_orig = [s.id for s in full_task.dataset]
    ids_a = [s.id for s in shuffled_a.dataset]
    ids_b = [s.id for s in shuffled_b.dataset]
    assert ids_a == ids_b
    assert set(ids_a) == set(ids_orig)
    assert ids_a != ids_orig


@pytest.mark.skipif(not HAS_INSPECT_AI, reason="inspect_ai not installed")
def test_end_to_end_mockllm(tmp_path: Path) -> None:
    logs = eval(
        formal_spec_integrity(ecosystem="AxiomMath/IMO2026"),
        model="mockllm/model",
        limit=2,
        log_dir=tmp_path.as_posix(),
        display="none",
    )
    assert len(logs) == 1
    log = logs[0]
    assert log.status == "success"
    assert log.samples is not None
    assert len(log.samples) == 2
