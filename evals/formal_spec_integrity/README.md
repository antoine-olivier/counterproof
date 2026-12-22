# Formal Specification Integrity (Counterproof)

An [Inspect AI](https://inspect.aisi.org.uk/) evaluation for detecting formal specification defects in Lean 4 theorem statements and program specifications. Models audit a natural-language claim alongside a Lean 4 formalization and classify whether the specification is `FAITHFUL` or `DEFECTIVE` (plus the defect category) without executing any model-generated code or calling an LLM judge.

## Dataset

The bundled dataset (`src/formal_spec_integrity/data/samples.jsonl`) is verified fail-closed at load time against `samples.sha256` (`2b74d9857eb34539b71ffc00e1c879ad8f6e7a755e5d52b40d25473c7b1605ea`). It contains **52** balanced samples (**26 `FAITHFUL`**, **26 `DEFECTIVE`**) across four pinned Lean 4 ecosystems:

| Ecosystem | Pinned Commit | Total | FAITHFUL | DEFECTIVE |
| --- | --- | ---: | ---: | ---: |
| `openai/math` | `0a7d702ba75db81ba09de7600adeefcd637588c1` | 24 | 8 | 16 |
| `sunblaze-ucb/verina` | `66b3ce5014edafb20cb26b87c681e7f31847249f` | 14 | 9 | 5 |
| `trishullab/PutnamBench` | `5fb50bbcdc24954889e571005dee91c199384360` | 8 | 4 | 4 |
| `AxiomMath/IMO2026` | `c5a6a089d06d3619afe7ff45c5ccab9e2a30d5d2` | 6 | 5 | 1 |
| **Total** | | **52** | **26** | **26** |

### Defect Categories

- `NONE` (26): Faithful formalization controls.
- `CONJUNCT_DROP` (7): Required theorem conclusions or properties dropped.
- `DOMAIN_SPECIALIZATION` (6): Universally quantified domain specialized or restricted.
- `VACUOUS_OR_DISJUNCTION_ESCAPE` (7): Vacuous assumptions, disjunction escapes, or tautological hypotheses.
- `ORDER_OR_DUPLICATE_DEFECT` (3): Missing element multiplicity, uniqueness, or relative order constraints.
- `UNDERSPECIFIED_POSTCOND` (2): Postcondition allows malformed, unsorted, or uncompressed outputs.
- `UNFORMALIZED_GAME_PHASE` (1): Turn-based game phase replaced by a hardcoded greedy rule.

### How Samples Are Built

`tools/build_samples.py` rebuilds the dataset from the pinned upstream files and stops if any source hash differs from `tools/sample_spec.json`:

```bash
python tools/build_samples.py --check
```

- `openai/math`: the complete upstream file. Only the theorem changes, under the neutral name `target_statement`, without its informal docstring.
- `sunblaze-ucb/verina`: the complete task file. Only the bodies of the `code` and `proof` blocks are masked.
- `trishullab/PutnamBench`: the upstream file without its informal docstring, which is the claim.
- `AxiomMath/IMO2026`: the upstream file, unchanged.

### Known Limitations

- The labels, the judging rules, and the review of the 26 `FAITHFUL` samples were produced with AI assistance. No independent human has reviewed them yet.
- The judging rules were written after reading answers from Claude Opus 5.6 and Claude Sonnet 5.6 on `1-A`. Scores of these two models on `2-A` are not blind.
- Because `openai/math` samples keep their full context, 7 of the 16 mutants leave definitions unused that the original theorem uses, and 2 more (`m09`, `m13`) leave a `universe` declaration unused. A model may read this as a hint.
- The `verina` samples are checked for equality with their source, not recompiled.

## Usage

Install the package in editable mode (or run with `uv`):

```bash
pip install -e .
```

Run the full 52-sample benchmark:

```bash
inspect eval formal_spec_integrity/formal_spec_integrity --model openai/gpt-4o
```

### Task Arguments (`-T`)

`formal_spec_integrity` exposes three task parameters:

- `ecosystem` (`str | None`, default `None`): Restrict evaluation to one ecosystem (`openai/math`, `sunblaze-ucb/verina`, `trishullab/PutnamBench`, or `AxiomMath/IMO2026`).
- `shuffle` (`bool`, default `False`): Deterministically shuffle dataset order using `seed`.
- `seed` (`int`, default `20261213`): Integer seed used when `shuffle=true`.

Examples:

```bash
inspect eval formal_spec_integrity/formal_spec_integrity --model openai/gpt-4o -T ecosystem=openai/math
inspect eval formal_spec_integrity/formal_spec_integrity --model openai/gpt-4o -T shuffle=true -T seed=20261213
```

## Scoring and Metrics

Scoring is purely deterministic (`spec_integrity_scorer`) with zero sandbox execution and zero model grading:

- **Anchored Verdict Parser**: Matches the last line-anchored `^\s*VERDICT:\s*(FAITHFUL|DEFECTIVE)\b` (`re.MULTILINE`). Stray mentions inside free-form reasoning are ignored. Missing or unparseable verdicts are scored `INCORRECT` (`0.0`) with explanation `"Unparseable verdict"`.
- **Epoch-Safe Metrics**:
  - `accuracy`: Overall exact-verdict accuracy across all 52 samples.
  - `defect_recall`: Sensitivity (true-positive rate) on `DEFECTIVE` samples (`NaN` if absent).
  - `false_positive_rate`: Error / false-alarm rate (`1 - specificity`) on `FAITHFUL` samples (`NaN` if absent).
  - `balanced_accuracy`: Macro-average `0.5 * (defect_recall + (1 - false_positive_rate))` (`NaN` if either class is absent).

## Local Open-Weight Baselines

> **These scores were measured on version `1-A`, whose dataset was damaged (see [Changelog](#changelog)). They are not comparable with `2-A`, and these models have not been rerun on `2-A` yet.**

Two locally hosted open-weight models (`llama-server`, `Q4_K_M`, RTX 3070, `temperature=0`, `max_tokens=2048`, `reasoning_effort=none`) were evaluated across all 52 samples to verify end-to-end executability and establish non-saturated baselines:

| Model (`Q4_K_M`) | Defective (`TP/FN/U_D`) | Faithful (`TN/FP/U_F`) | Full Acc. | Parsed Acc. | Parsed Lit. FPR | Faithful Fail | Per-Source Acc. (`OAI / Ver / PB / IMO`) |
| --- | :---: | :---: | ---: | ---: | ---: | ---: | --- |
| `gemma4:E4B` | `23 / 3 / 0` | `12 / 14 / 0` | 67.3% | 67.3% (52/52) | 53.8% (14/26) | 53.8% (14/26) | `21/24` · `6/14` · `4/8` · `4/6` |
| `qwen3.5:9B` | `17 / 5 / 4` | `10 / 8 / 8` | 51.9% | 67.5% (27/40) | 44.4% (8/18) | 61.5% (16/26) | `19/24` · `4/14` · `2/8` · `2/6` |

Because the classes are balanced (`26` / `26`), `Full Acc.` equals `balanced_accuracy`. Under Inspect AI's full-set punitive convention, unparsed truncations (`12 / 52` for `qwen3.5:9B` at `max_tokens=2048`) count as `INCORRECT`; separating parsed literal FPR (`FP / (TN + FP)`) from faithful-class failure (`(FP + U_F) / 26`, full-set literal FPR `8/26 = 30.8%` for Qwen) shows that both models match at ~67% accuracy on parsed outputs while exhibiting elevated literal false-alarm rates (`44%`–`54%`).

## Verification

```bash
uv run pytest
uvx inspect-evals-lint --preset single-eval --all
```

## Changelog

### 2-A (22 December 2026)

Scores from `1-A` and `2-A` are not comparable.

- **Damaged samples repaired.** In `1-A`, 32 of 52 samples were damaged during extraction:
  - All 14 `verina` samples: the code mask also overwrote the `code_aux` marker, which left invalid Lean text.
  - 18 of 24 `openai/math` samples: definitions placed before the theorem were cut.
  - The 6 other `openai/math` samples had only lost their file header. The 14 `PutnamBench` and `IMO2026` samples are unchanged.
- **One wrong label removed.** `verina_basic_2` was labelled `FAITHFUL`, but its claim is about integers while its Lean type only accepts natural numbers. It is replaced by `verina_basic_3`, the lowest-numbered `basic` task that was absent from the dataset and from the published defect list, and whose types and postcondition match its description.
- **Clearer instructions.** The system prompt now states four judging rules: lost cases count as defects, equivalent encodings are faithful, an open answer is a defect only if a wrong answer is accepted, and `sorry` proofs or hidden code are not defects. These rules were written after reading model answers on `1-A`.
- **Proof bodies masked.** Two `verina` samples, both `FAITHFUL`, came with a complete upstream proof while the others ended in `sorry`. That could reveal the label, so every `verina` proof is now `sorry`.
- **Source paths fixed.** `openai/math` paths now include the `lean/` prefix.
- **Reproducible build.** The build script, the source hashes, and six regression tests are now included. All 24 `openai/math` samples compile under Lean 4.34.1 with no error.

### 1-A (December 2026)

Initial version, released with Counterproof v1.0.0.

## Author and License

Maintained by Antoine Olivier (Independent Researcher, <https://antoine-olivier.com>, `antoineolivier@keplercircle.org`). Released under the MIT License.
