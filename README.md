# Counterproof

[![Offline Verification](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml/badge.svg)](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml)
[![Dual License](https://img.shields.io/badge/License-MIT%20%2F%20CC--BY--4.0-blue.svg)](LICENSE)
[![Author Record](https://img.shields.io/badge/ORCID-0009--0009--9710--3682-A6CE39.svg)](https://orcid.org/0009-0009-9710-3682)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25702012.svg)](https://doi.org/10.5281/zenodo.25702012)

Independent audit of **eight public 2026 Lean 4 repositories**. Proof kernels stayed sound on every built check, while weakened statements, missing postconditions, and missed errata broke specification fidelity upstream.

**Code:** `v1.0.0` · **Preprint:** `v1.0` (18 pp.) · **Eval dataset:** `3-A` (`0 / 24` edited `openai/math` samples with unused declarations, SHA-256 `3ee83b68…0382`)

*Quick glossary:* **NanoDa** = independent Rust proof kernel; **kappa** = inter-model agreement (`1.0` = exact); **`sorry`** = placeholder skipping a proof.

| Repository (pinned commit) | Scope | Headline Verified Result |
|---|---|---|
| `google-deepmind/formal-papers-2026` (`704d409`) | 6 selected fields (`148` + `7` pilot) & `40` unflagged | `10/148` lexical errors, `0/138` false refutations; **`1/40` undocumented gap** (`+3` notes, `+2` README-vs-Lean) |
| `openai/math` (`0a7d702`) | `211,642` files (`38,069,145` LOC), `456` challenges | `0` real `sorry`/`axiom` in `OAI/`; **`19/39` built non-faithful** (`19/35` small/med; `0/4` flagships) |
| `sunblaze-ucb/verina` (`66b3ce5`) | `189` code-verification tasks | `5` faulty postconditions + `1` precondition; `7/7` local witnesses, `167/167` PR checks ([`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30)) |
| `trishullab/PutnamBench` (`5fb50bb`) | `672` competition problems | `4` newly filed defects (`4/4` local; `8/8` Mathlib regressions); PR [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379) |
| `AxiomMath/IMO2026` (`c5a6a08`) | `6/6` problem/solution pairs | `4/6` faithful, `1` angle abstraction (`Q4`), `1` disclosed shortcut (`Q3`, `IMO2026#3`) |
| `sunblaze-ucb/vero` (`0a7d25d`) | `43` repo-scale benchmarks (`2,956` specs) | `84` axioms + `21` opaques = **`105`** *(1-item diff vs JSON)*; `215` unused `_impl` bindings |
| `formal-conjectures` & `erdosproblems` (`8d74a57a`/`94ee21c8`) | `8,353` git commits (`1,221` problems) | `192` `open→solved` flips, `21` reversions; `25/25` inspected fixes repaired edge cases |

**Verify archived evidence offline** (~70 s, zero network after install; replays Python witnesses & receipts, not fresh Lean/Rust builds):

```bash
pip install -r requirements.txt
python reproduce.py
```

**Lint any Lean 4 repo** (zero dependencies, JSON + SARIF 2.1.0 security-alert output):

```bash
python code/counterproof_lint.py <path-to-lean-repo> --json report.json --sarif report.sarif
```

Full evidence: **[REPORT.md](REPORT.md)** · Interactive explorer: **[docs/index.html](docs/index.html)** · Preprint (`v1.0`): **[10.5281/zenodo.25702012](https://doi.org/10.5281/zenodo.25702012)** (Concept DOI **[10.5281/zenodo.25158693](https://doi.org/10.5281/zenodo.25158693)**, `v1.0.0` **[10.5281/zenodo.25158694](https://doi.org/10.5281/zenodo.25158694)**).

### 2027-01-02 Extension (`formal-papers-2026` at `1159bbbade0a6fc16bc8f303f95ff344090e204b`, `4,838` entries)
*Status: `POST-CODEX` (adversarial cross-family review `SOUS RÉSERVE`, all 4 targeted reserves applied; published v1.0 counts above remain the peer-frozen baseline).*
- **Rust static scan (`N = 1,000` uniform, Jan–Nov 2026, no Dec)**: `1,000/1,000` scanned (`8,528` `.lean` files, `424,653` Lean 4 declarations), `0` `sorry`/`axiom`/`native_decide`/`unsafe` static alerts, `996/1,000` accepted on initial run; the remaining `4/1,000` (`2602.17900`, `2603.08929`, `2606.29389`, `2607.23443`) were `CP002:AMBIGUOUS_SYNTAX` lexer false positives on standard Lean 4 `BitVec` radix literals (`0x...#64`, `0b...#6`). **Fixed in `src/scan.rs`** (`is_lean_radix_literal`, **`43/43` Rust tests passing**) → **`4/4` re-scanned `indeterminate` (`findings_count = 0`, `EXIT=0`)**.
- **Blind `.tex` audit (`667` unique flagged papers / `2,109` unique units, `0` pairwise overlaps, `638/638 = 100%` of flagged papers in `N = 1,000` + `29` from `audit38`)**:
  - Unbiased pure uniform flagged reference (**`V1_pure100`, Jan–Oct 2026**): **`41/100` (`41.0%`)** papers with ≥ 1 `INVALIDATES_RESULT` unit (`96/319` units post-Codex; the `4` flagged `PaperLib.` papers added outside the stride contribute `2/4 = 50.0%`, `6/12` units).
  - Size/density-selected cohorts (**Wave 2 Top 120**: `92/120 = 76.7%`; **Wave 3 next 120**: `66/120 = 55.0%`; **Wave 4 remaining 231 non-`D_FALLBACK`**: `104/231 = 45.0%`; **`D_FALLBACK` 54**: `0/54 = 0.0%`, `52` benign + `2` `MATHEMATICAL_ERROR`). Do **not** extrapolate size-selected cohort rates to the full repository.
  - Across all **`2,109`** units (`1,902` non-benign, post-Codex targeted adjudications): `664` `INVALIDATES_RESULT` (`326/667 = 48.9%` papers), `1,110` `MATHEMATICAL_ERROR` (`58.4%` non-benign), `373` `IMPLICIT_HYPOTHESIS`, `326` `TYPO_NOTATION`, `91` `PROOF_GAP`, `207` `NOT_A_DISCREPANCY`, **`0` `AI_TRANSLATION_DRIFT`** (`2603.24317#2` reclassified to `MATHEMATICAL_ERROR` per Codex), **`2` `INCONNU`** (`2601.07071`, PDF-only arXiv upload). Units ≠ distinct theorems.
- **Unflagged control (`unflagged30`, deterministic stride over `362` unflagged papers)**: `26/30` (`86.7%`) `CLEAN_NO_FLAG_FOUND`, `3/30` (`10.0%`) local `FALSE_NEGATIVE_DISCREPANCY` (`2605.02988`, `2605.14596`, `2609.37197` — all `LOCAL_FORMULA_OR_SCOPE`, **`0` `INVALIDATES_RESULT` missed**), `1/30` (`3.3%`) `AMBIGUOUS_OR_INCONNU` (`2608.09866`).

---

## Counterproof Engine (Rust CLI & 1-Click Browser WebAssembly)

Counterproof also ships a unified Rust engine (`Cargo.toml`, `src/`) and a zero-backend browser app (`web/index.html`) compiled to WebAssembly (`counterproof.wasm`):

- **1-click local browser app (`web/index.html`)**: open directly in any browser (zero server upload). Combines:
  - **DOI / arXiv retraction check** (OpenAlex + CrossRef notices and cited retracted references),
  - **Local PDF / text Statcheck** (PDF.js extraction + exact `t`, `F`, `chi2`, `r`, `z` p-value interval recomputation + 3-level card),
  - **GRIM & GRIMMER** integer granularity tests (mean and standard deviation),
  - **Lean 4 static scanner** (`sorry`, `native_decide`, escape hatches, 4D policy),
  - **Offline DSSE Ed25519 receipt verifier** (`ed25519-dalek` in WASM, verifying receipts signed by the native CLI).
- **Native Rust CLI** (`cargo build --release`):
  ```bash
  counterproof scan <lean-dir> --sarif report.sarif --receipt receipt.dsse.json --sign-key priv.hex
  counterproof stats <paper.pdf|paper.txt|paper.tex> --sarif stats.sarif --receipt stats.dsse.json --sign-key priv.hex
  counterproof audit <lean-dir> --sandbox-bwrap --sarif audit.sarif --receipt audit.dsse.json --sign-key priv.hex
  counterproof keygen --out-priv priv.hex --out-pub pub.hex
  counterproof verify receipt.dsse.json --pub-key pub.hex
  ```
- **Hard C2 policy invariant**: static scans and statistical checks alone remain at `coverage: static_only` and never emit `T0..T3` (`Indeterminate` when clean, `T4` only on proven blocking defects).

---

## Deep-Dive Counts Across All Eight Repositories

**Deep-dive counts (full lists & commits in [REPORT.md](REPORT.md)):**
- **DeepMind (`4,829` 2026 papers / `23,173` total):** `160/160` 6-strata/pilot witnesses + `8/8` unflagged-audit witnesses pass (`168/168` total; `163` unique papers); `10/148` lexical false positives; `71/138` major errata; blind Claude vs Neon `72/80` (`kappa = 0.814`). On `40` unflagged papers: `34` faithful, `1` undocumented claim-level gap (`arXiv:2607.11781v1`), `3` documented Formalization Notes missed by keyword filter (`2602.17900`, `2603.11898`, `2604.16833`), and `2` README-vs-Lean mismatches (`2608.01870`, `2609.00532`).
- **OpenAI (`0a7d702`):** `454/456` configs disable NanoDa; replaying `41` targets passed `39/39` built proofs up to `199,697` LOC (`2` timed out at `600 s`, `0` kernel failures). Revised `456`-challenge ledger: `357` faithful, `94` strength drops, `4` vacuity gaps, `1` metatheoretic bypass (`99/456` non-faithful). Static linter caught `5` unused statements (`CylinderCovering.RegularTriangularCounterexampleStatement`).
- **`verina` & `PutnamBench` PRs:** `verina#29` / PR [`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30) covers `5` postconditions + `verina_basic_41` (local `7/7` witnesses; CI PR suite runs full kernel checks). `PutnamBench#378` / PR [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379) covers `putnam_1965_b4`, `2012_a3`, `2012_b5`, and `1967_a5` (`4/4` local witnesses).

---

## Reusable Tools & Benchmark

1. **Lean 4 linter (`code/counterproof_lint.py`):** Zero-dependency lexer checking `enable_nanoda`, 8 trust escapes, circular imports, and unused challenge definitions (`12/12` tests, `10.0 s` on `openai/math`).
2. **Kernel negative control:** `70` deterministic mutants of `TruffetCounterexample` tested against `nanoda_bin 0.4.19` → **`55/55` hostile rejected**, **`15/15` alpha-renames passed**, `0` parse errors.
3. **Planted mutant calibration:** `18/18` zero-sorry Lean 4.34.1 weakenings. Across 3 blind waves (`24` items), Claude Sonnet 5.5 and Gemini 4 Neon both hit **`16/16` recall**, **`0/8` FPR**, `kappa = 1.000`.
4. **Cold-replay packets (`cold_packets/`):** `4` standalone stdlib scripts (`< 40` lines, `< 0.06 s` under `python -I`): `2` paper-claim (`2607.11781v1`, `2603.11898`) + `2` README-vs-Lean (`2608.01870`, `2609.00532`).
5. **Inspect AI benchmark (`evals/formal_spec_integrity/`):** `52` balanced samples across 4 pinned Lean 4 repos (`single-eval` layout = one standalone eval package). Current dataset **`3-A`** (SHA-256 `3ee83b68…0382`, **`0 / 24` edited `openai/math` samples retain unused declarations**, **`76` offline pytest tests**). Old `1-A` baselines are archived in the [changelog](evals/formal_spec_integrity/README.md#changelog).

---

## Visual Overview

![Multi-ecosystem audit across 8 repositories and 7 units, NanoDa negative control, and blind kernel calibration](figures/fig4_multi_ecosystem.png)

![DeepMind six selected strata and blind Verified false-negative audit](figures/fig1_deepmind_6strata_and_verified.png)

![OpenAI 211k-file scan, 456-challenge fidelity audit, and live NanoDa replay](figures/fig2_openai_456_and_nanoda.png)

![Cross-family blind agreement across 156 unique pairs and 80-pair DeepMind matrix](figures/fig3_cross_family_audit_matrix.png)

---

## Repository Layout

- `Cargo.toml`, `src/`, `tests/`, `lean/`, `sandbox/` — unified Rust engine (Lean 4 static/AST/dual-kernel audit, `CP008` Statcheck/GRIMMER/tables module, 4D trust policy, SARIF 2.1.0, in-toto DSSE Ed25519 receipts, and `wasm32-unknown-unknown` target).
- `web/` — zero-backend 1-click browser app (`index.html`, `counterproof.wasm`, local PDF.js bundle).
- `reproduce.py` — one-command offline verifier (`168` witnesses, `12` linter tests, `4` cold packets, kernel receipts, eval checksums).
- `REPORT.md` — full publication report with exact line citations, methodology, boundaries, and AI disclosure.
- `code/` — `counterproof_lint.py`, unit tests, `13` witness scripts, `4` figure generators, and `code/verification/` (`31/31` unit tests).
- `cold_packets/` — `4` zero-dependency witness packets with frozen checksums.
- `lean_witnesses/` — `11` pure-kernel Lean 4.34.1 witnesses (`verina` + `PutnamBench`).
- `evals/formal_spec_integrity/` — Inspect AI package (**`3-A`**, `52` balanced samples, `0` leftovers).
- `data/` & `figures/` — sealed JSON datasets and 300 DPI PNG figures.

---

## Key Boundaries

1. **Selected strata ≠ corpus-wide error rates.** Exact denominators stay separate (`1/40`, `3/40`, `2/40`, `19/35`, `0/4`).
2. **Audit dimensions stay separate.** Fidelity, kernel soundness, disclosure, and indexing are never collapsed into one score.
3. **Model agreement ≠ human truth.** Inter-family `kappa` (`0.814` DeepMind, `0.697` OpenAI, `0.935` Wave-2, `1.000` mutants) is not a human gold set; PRs `verina#30`, `PutnamBench#379`, and `IMO2026#3` await maintainer rulings.
4. **Scoped OpenAI kernel replay.** `39/41` attempted (`39/456` total) up to `199,697` LOC plus Lean-only `Price.Global`. `417` challenges stay on static/statement audits.
5. **Version-pin drift.** Findings are pinned to 40-char commit SHAs; re-check upstream `HEAD` before citing as open.

---

## Citation and AI Disclosure

Directed by **Antoine Olivier**, Independent Researcher, [ORCID 0009-0009-9710-3682](https://orcid.org/0009-0009-9710-3682), `antoineolivier@keplercircle.org`. Cite `v1.0` via [10.5281/zenodo.25702012](https://doi.org/10.5281/zenodo.25702012) (Concept [10.5281/zenodo.25158693](https://doi.org/10.5281/zenodo.25158693); `v1.0.0` [10.5281/zenodo.25158694](https://doi.org/10.5281/zenodo.25158694)); see [CITATION.cff](CITATION.cff) and [.zenodo.json](.zenodo.json).

Multi-family orchestration separated **Gemini 4 Neon**, **Claude 5.2–5.5**, **GPT-6.2 Astra**, and **Grok-4.7**. Every witness, Lean/Rust receipt, lint count, and checksum is verified offline via `python reproduce.py` (fresh Lean/Rust builds are documented in [REPORT.md](REPORT.md)).
