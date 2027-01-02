# Formal Specification Integrity (Counterproof)

An [Inspect AI](https://inspect.aisi.org.uk/) evaluation for detecting formal specification defects in Lean 4 theorem statements and program specifications. Models audit a natural-language claim alongside a Lean 4 formalization (`FAITHFUL` vs `DEFECTIVE` + defect category) with zero code execution and zero LLM judge.

**Current dataset version:** **`3-A`** (`52` balanced samples · **`0 / 24` edited `openai/math` samples retain unused declarations** · SHA-256 `3ee83b68c9d94839135a1e93c15b70a80c6ebd7922c059dfd403e12b247c0382`).

## Dataset

`src/formal_spec_integrity/data/samples.jsonl` is verified fail-closed at load time against `samples.sha256`. It holds **52** balanced samples (**26 `FAITHFUL`**, **26 `DEFECTIVE`**) across four pinned Lean 4 ecosystems:

| Ecosystem | Pinned Commit | Split (`Total`: D / F) |
| --- | --- | --- |
| `openai/math` | `0a7d702ba75db81ba09de7600adeefcd637588c1` | `24` (`16 D / 8 F`) |
| `sunblaze-ucb/verina` | `66b3ce5014edafb20cb26b87c681e7f31847249f` | `14` (`5 D / 9 F`) |
| `trishullab/PutnamBench` | `5fb50bbcdc24954889e571005dee91c199384360` | `8` (`4 D / 4 F`) |
| `AxiomMath/IMO2026` | `c5a6a089d06d3619afe7ff45c5ccab9e2a30d5d2` | `6` (`1 D / 5 F`) |
| **Total** | | **`52` (`26 D / 26 F`)** |

### Defect Categories

- `NONE` (`26`): Faithful formalization controls.
- `CONJUNCT_DROP` (`7`): Required theorem conclusions or properties dropped.
- `DOMAIN_SPECIALIZATION` (`6`): Universally quantified domain specialized or restricted.
- `VACUOUS_OR_DISJUNCTION_ESCAPE` (`7`): Vacuous assumptions, disjunction escapes, or tautological hypotheses.
- `ORDER_OR_DUPLICATE_DEFECT` (`3`): Missing multiplicity, uniqueness, or relative order constraints.
- `UNDERSPECIFIED_POSTCOND` (`2`): Postcondition allows malformed, unsorted, or uncompressed outputs.
- `UNFORMALIZED_GAME_PHASE` (`1`): Turn-based game phase replaced by a hardcoded greedy rule.

### How Samples Are Built

`tools/build_samples.py` rebuilds `samples.jsonl` from pinned upstream files and fails closed on hash drift against `tools/sample_spec.json`:

Run from `evals/formal_spec_integrity/`:

```bash
python tools/build_samples.py --check
python tools/cue_audit.py
```

- `openai/math`: neutral theorem name `target_statement`, informal docstring removed, unused context declarations trimmed (`0 / 24` leftovers verified by `cue_audit.py`).
- `sunblaze-ucb/verina`: full task file with `code` and `proof` bodies masked (`sorry`).
- `trishullab/PutnamBench`: upstream Lean file with docstring extracted as `nl_claim`.
- `AxiomMath/IMO2026`: upstream file unchanged.

### Known Limitations

- Labels, judging rules, and review of the 26 `FAITHFUL` samples were produced with AI assistance; independent human review is pending.
- Judging rules were finalized after inspecting `1-A` responses from Claude Opus/Sonnet; scores of those models on later versions are not strictly blind.
- `openai/math` edited samples have **`0 / 24` unused declaration/universe leftovers** (enforced by `tests/test_formal_spec_integrity.py::test_openai_samples_have_intact_structure_and_no_leftovers`). Three untouched upstream samples retain upstream helpers (`verina_verina_basic_104`, `imo2026_q1`, `imo2026_q3`).
- `verina` samples are verified against source hashes, not recompiled under Lake in CI.

## Usage

```bash
pip install -e .
inspect eval formal_spec_integrity/formal_spec_integrity --model openai/gpt-4o
```

Task arguments (`-T`): `ecosystem` (filter one repo), `shuffle` (`bool`, default `false`), `seed` (`int`, default `20261213`).

## Scoring and Metrics

Deterministic anchored scoring (`spec_integrity_scorer`), zero execution, zero LLM judge:

- **Anchored Verdict Parser**: Matches the last line-anchored `^\s*VERDICT:\s*(FAITHFUL|DEFECTIVE)\b` (`re.MULTILINE`). Unparseable outputs score `INCORRECT` (`0.0`).
- **Epoch-Safe Metrics**: `accuracy`, `defect_recall`, `false_positive_rate` (`1 - specificity`), and `balanced_accuracy`.

## Verification

```bash
uv run pytest
python tools/cue_audit.py
uvx inspect-evals-lint --preset single-eval --all
```

Offline suite passes **`76 / 76` tests** (`2` online `tiktoken` tests deselected offline) and `cue_audit.py` exits **`0`** (`0` edited leftovers).

## Changelog

### 3-A (31 December 2026)

SHA-256: `3ee83b68c9d94839135a1e93c15b70a80c6ebd7922c059dfd403e12b247c0382`.

- **Zero unused leftovers in `openai/math`.** Trimmed unused context declarations from `oai_m02_projectionvolume_drop_inequality` (`normalHyperplane`, `projectionVolume`, `brightness`, `projectionBody`) and `oai_m03`/`oai_m11` (`coordinateSpan`). `cue_audit.py` reports **`0 / 24`** leftovers (exit `0`).
- **Test contract updated.** Replaced `test_openai_samples_share_the_full_context_of_their_source` with `test_openai_samples_have_intact_structure_and_no_leftovers` (`76 passed, 2 deselected` offline).
- **Lean tooling added.** Added `tools/cue_audit.py`, `tools/lean_receipt.py`, and `tools/lean/{ContextTool,LabelChecks}.lean`.

### 2-A (22 December 2026)

SHA-256: `2b74d9857eb34539b71ffc00e1c879ad8f6e7a755e5d52b40d25473c7b1605ea`.

- Repaired **32 / 52** damaged samples from `1-A` (14 `verina` code masks, 18 `openai/math` cut definitions, 6 headers).
- Replaced mislabeled `verina_basic_2` with `verina_basic_3`; masked `verina` proof bodies; added 4 judging rules and `tools/build_samples.py`.

### 1-A (December 2026)

Initial release with Counterproof `v1.0.0`. SHA-256: `5e246841dc2c76f8474d8bcea19a3014516244b060cc181cce7e2155afda2019`.

<details>
<summary>Archived 1-A open-weight baselines (obsolete — do not cite as 2-A/3-A scores)</summary>

Measured on damaged dataset `1-A` (`llama-server`, `Q4_K_M`, RTX 3070, `temperature=0`, `max_tokens=2048`). Not comparable with `2-A` or `3-A`, and not yet rerun.

| Model | Full Acc. | Parsed Acc. | Parsed Lit. FPR |
| --- | ---: | ---: | ---: |
| `gemma4:E4B` | 67.3% | 67.3% (`52/52`) | 53.8% (`14/26`) |
| `qwen3.5:9B` | 51.9% | 67.5% (`27/40`) | 44.4% (`8/18`) |

</details>

## Author and License

Maintained by Antoine Olivier (Independent Researcher, <https://antoine-olivier.com>, `antoineolivier@keplercircle.org`). MIT License.
