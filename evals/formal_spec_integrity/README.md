# Formal Specification Integrity (Counterproof)

An [Inspect AI](https://inspect.aisi.org.uk/) evaluation for detecting formal specification defects in Lean 4 theorem statements and program specifications. Models audit a natural-language claim alongside a Lean 4 formalization and classify whether the specification is `FAITHFUL` or `DEFECTIVE` (plus the defect category) without executing any model-generated code or calling an LLM judge.

## Dataset

The bundled dataset (`src/formal_spec_integrity/data/samples.jsonl`) is verified fail-closed at load time against `samples.sha256` (`5e246841dc2c76f8474d8bcea19a3014516244b060cc181cce7e2155afda2019`). It contains **52** balanced samples (**26 `FAITHFUL`**, **26 `DEFECTIVE`**) across four pinned Lean 4 ecosystems:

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

## Verification

```bash
uv run pytest
uvx inspect-evals-lint --preset single-eval --all
```

## Author and License

Maintained by Antoine Olivier (Independent Researcher, <https://antoine-olivier.com>). Released under the MIT License.
