# Counterproof

[![Offline Verification](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml/badge.svg)](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml)
[![Dual License](https://img.shields.io/badge/License-MIT%20%2F%20CC--BY--4.0-blue.svg)](LICENSE)
[![Author Record](https://img.shields.io/badge/ORCID-0009--0009--9710--3682-A6CE39.svg)](https://orcid.org/0009-0009-9710-3682)

Independent, offline-reproducible v2.0.0 audit of the two largest 2026 collections of AI-formalized mathematics: **DeepMind's `formal-papers-2026`** and **OpenAI's `openai/math`**.

Passing a proof kernel checks internal logic, not match to the original paper. Across both repositories, kernel hygiene is spotless while statement fidelity, lexical scraping, and silent repairs drive real errors.

Run one offline command with zero network or model calls. It replays all 168 mathematical witnesses, census totals, and cross-family scores in roughly 80 seconds:

```bash
pip install -r requirements.txt
python reproduce.py
```

Read the complete three-level scientific report with exact file and line citations in **[REPORT.md](REPORT.md)**.

---

## Headline Measured Results

| Corpus and pinned commit | Exhaustive mechanical verification | Multi-family blind semantic audit |
|---|---|---|
| `google-deepmind/formal-papers-2026`<br>`704d409` on 2026-12-11 | **570 / 4,829** papers flagged strict-refute across **23,173** indexed 2020–2026 entries. **100 percent** of six full arXiv fields audited: `148` papers plus `7` pilot, backed by **168 / 168** passing offline witnesses across **163** unique papers. | **0 / 138** false refutations, **10 / 148** lexical scraper false positives including `5 / 19` in Logic, and **71 / 138** major errata. Blind Claude matched **72 / 80** at `kappa = 0.814`. Among **40** unflagged `Verified` papers, **4** hide missed errata including `2607.11781` confirmed `HIGH` by Astra, and **2** carry summary errors contradicting faithful Lean. |
| `github.com/openai/math`<br>`0a7d702` on 2026-12-12 | **211,642** `.lean` files totaling **38,069,145** lines scanned: **0** real `sorry`, `admit`, `axiom`, `unsafe`, or `native_decide` in `OAI/`, and only **3** compiler rewrites. Live local Lean 4.34.1 and Rust `nanoda_bin 0.4.19` replayed **26 / 26 PASS** up to **199,697** lines across `22` small targets and `4` December-12 flagships — `ClassicalABC`, `EffectiveABC`, `HeckeArtin`, and `ExtendedRiemannHypothesis`, `14` theorems — plus `leanchecker --fresh` on shared `F382-2 Price.Global`, with `25 / 26` originally disabling NanoDa. | All **456 / 456** challenges audited: post-adjudication ledger holds **357** faithful, **93** strength drops, **5** vacuity gaps, **1** metatheoretic bypass in `PartitionConsistency`, and **0** confirmed loopholes. **13 / 26** NanoDa-verified proofs, all among the `22` small targets, carry fidelity drops including **7** blind-confirmed `HIGH` cases, while **4 / 4** verified December-12 flagships are rated `FAITHFUL_STATEMENT`. Shuffled blind calibration reached **30 / 30** binary agreement: `15 / 15` suspects and `15 / 15` random controls, 4-class `kappa = 0.935`. |

---

## Visual Overview

![DeepMind six complete strata and blind Verified false-negative audit](figures/fig1_deepmind_6strata_and_verified.png)

![OpenAI 211k-file scan, 456-challenge fidelity audit, and live NanoDa replay](figures/fig2_openai_456_and_nanoda.png)

![Cross-family blind agreement across 156 unique pairs and 80-pair DeepMind matrix](figures/fig3_cross_family_audit_matrix.png)

---

## Repository Layout

- `reproduce.py` — one-command offline verifier replaying all 168 witnesses and writing `data/reproduce-receipt.json`.
- `REPORT.md` — full three-level publication report with exact line citations, methodology, and AI disclosure.
- `code/` — 13 standalone offline witness verifiers and 3 portable 300 DPI figure generators using `requirements-figures.txt`.
- `data/` — 36 sealed JSON datasets covering censuses, all six DeepMind strata, and 40 blind Verified audits. Includes the 211k-file scan, 456/456 audit, 26/26 live NanoDa logs, December-12 flagship dual-kernel receipt, 156 blind pairs, and two Astra adjudications.
- `figures/` — publication-grade 300 DPI PNG figures visually inspected prior to release.

---

## Key Boundaries and Limitations

Every conclusion respects four explicit boundaries detailed inside [REPORT.md](REPORT.md):

1. **Selected strata are not corpus-wide error rates.** The six complete DeepMind fields and 40 unflagged papers are structured cohorts. Exact denominators stay separate rather than extrapolated across all of arXiv.
2. **Audit dimensions stay separate.** Statement fidelity, proof foundations, author disclosure, and `formalization.yaml` indexing are reported independently. Uncataloged challenges are never treated as concealment.
3. **Cross-family agreement is not human ground truth.** Offline witnesses verify counterexamples mathematically, while Cohen's kappa measures inter-family agreement. Suspects and random controls stay separate, and Astra acted as an informed adjudicator.
4. **Scoped kernel replay versus static checks.** Live Lean 4.34.1 and Rust NanoDa 0.4.19 replay covers `26 / 456` challenges up to `199,697` lines. That spans `22` small targets, `4` December-12 flagships, and shared core `F382-2 Price.Global` via `leanchecker --fresh`. The remaining `430`, including `Schanuel` and `EffectiveZilberPink`, rely on our `38.07M`-line static scan and statement audit.

---

## Citation and AI Disclosure

Directed by **Antoine Olivier**, Independent Researcher, [ORCID 0009-0009-9710-3682](https://orcid.org/0009-0009-9710-3682). See [CITATION.cff](CITATION.cff) and [.zenodo.json](.zenodo.json) for citation metadata.

Multi-family AI orchestration enforced strict cross-family separation. **Gemini 4 Neon** wrote deterministic scanners, 13 witness scripts, and primary audits.

**Anthropic Claude Opus 5.5 and Fable 5.2** ran blind audits across 156 unique pairs plus 40 unflagged papers without seeing Gemini outputs. **OpenAI GPT-6.2 Astra** ran two live-source adjudications against pinned commits `704d409`, `0a7d702`, and `mathlib4@d13f23b7`. Every quantitative claim replays offline via `python reproduce.py`.
