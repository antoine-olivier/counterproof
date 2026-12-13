# Counterproof-Formal

[![Offline Verification](https://github.com/antoine-olivier/counterproof-formal/actions/workflows/verify.yml/badge.svg)](https://github.com/antoine-olivier/counterproof-formal/actions/workflows/verify.yml)
[![Dual License](https://img.shields.io/badge/License-MIT%20%2F%20CC--BY--4.0-blue.svg)](LICENSE)
[![Author Record](https://img.shields.io/badge/ORCID-0009--0009--9710--3682-A6CE39.svg)](https://orcid.org/0009-0009-9710-3682)

Independent, offline-reproducible audit of the two largest 2026 repositories of AI-formalized mathematics: **DeepMind's `formal-papers-2026`** and **OpenAI's `openai/math`**.

Run one command with zero network calls and zero model calls. It replays all 35 mathematical counterexamples, census totals, and cross-family agreement scores in roughly 13 seconds:

```bash
pip install -r requirements.txt
python reproduce.py
```

Read the complete three-level publication report in **[REPORT.md](REPORT.md)**.

---

## Headline Measured Results

| Corpus and pinned commit | Exhaustive mechanical census | Scoped cross-family blind audit |
|---|---|---|
| `google-deepmind/formal-papers-2026`<br>`704d409` on 2026-12-11 | **570 / 4,829** papers flagged strict-refute; **23,173** indexed across 2020–2026; live arXiv matches **535**, drift **31**, no version tag **4**. | **35 / 35** offline Python witnesses pass, including **23 / 23 `cs.LG`** Machine Learning papers; **31 / 35** exact match with blind Claude (`kappa = 0.785`), **0 / 35** false refutations, **6 / 35** overstated READMEs. |
| `github.com/openai/math`<br>`0a7d702` on 2026-12-12 | **456** Comparator configs, **715** challenge files, **479** top-level solutions; **0** forbidden tokens, **0** non-standard axioms, **454 / 456** without NanoDa, **227** absent from `formalization.yaml`, **1** dead `sorry` in a definition. | **27 / 27** flagship challenges audited blind outside OpenAI; **0 / 27** definition loopholes; **4 / 4** unanimous scope drops: `TruncatedVojta`, `LinearProgramming`, `KaplanskyDF`, `CompleteCrouzeix`. |

---

## Visual Overview

![DeepMind formal-papers-2026 census across 570 strict-refute papers](figures/fig1_deepmind_570_census.png)

![OpenAI openai/math structural audit across 456 ComparatorChallenges](figures/fig2_openai_456_trust_boundaries.png)

![Cross-family blind agreement across 62 independent audit pairs](figures/fig3_cross_family_audit_matrix.png)

---

## Repository Layout

- `reproduce.py` — one-command offline verifier replaying all 35 witnesses and writing `data/reproduce-receipt.json`.
- `REPORT.md` — full three-level report with exact line citations, methodology, and AI disclosure.
- `code/` — standalone witness verifiers for Pilot 12 and Machine Learning 23, plus figure generators.
- `data/` — sealed censuses, blind cross-family audit records, third-family adjudication, and cryptographic receipts.
- `figures/` — publication-grade 300 DPI PNG figures visually inspected prior to release.

---

## Key Boundaries and Limitations

Every conclusion respects four strict boundaries documented inside [REPORT.md](REPORT.md):

1. **Repository flag rate is not an arXiv error rate.** The 570 of 4,829 ratio measures one pinned repository. Our 35 audited papers form a purposive stratum rather than a random sample.
2. **Paper-level verdicts differ from allegation precision.** Confirming one genuine erratum does not validate every summary bullet, reflected in our 6 of 35 overstatement flags.
3. **Cross-family model agreement is not human ground truth.** Offline witnesses check the counterexamples mathematically. OpenAI Astra performed informed adjudication rather than a blind third replication.
4. **Static scans are not local Lean replays.** Corpus 2 was not recompiled locally with Lean 4.29 and Comparator, marked `NO_TOOLCHAIN`. Static checks cover top-level files only, and trust-boundary gaps never disprove theorems.

---

## Citation and AI Disclosure

Directed by **Antoine Olivier**, Independent Researcher; see [ORCID 0009-0009-9710-3682](https://orcid.org/0009-0009-9710-3682) and [How I work](https://github.com/antoine-olivier/antoine-olivier/blob/main/how-i-work.md). Citation metadata lives in [CITATION.cff](CITATION.cff) and [.zenodo.json](.zenodo.json).

Multi-family orchestration enforced strict cross-family separation. **Gemini 4 Neon** built witness scripts and first-pass audits. **Anthropic Claude Fable 5.2 and Opus 5.5** ran strictly blind cross-family audits.

**OpenAI GPT-6.2 Astra** ran informed third-family adjudication and hostile methodological review. Every quantitative claim replays offline without model calls via `python reproduce.py`.
