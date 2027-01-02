# Counterproof

[![Offline Verification](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml/badge.svg)](https://github.com/antoine-olivier/counterproof/actions/workflows/verify.yml)
[![Dual License](https://img.shields.io/badge/License-MIT%20%2F%20CC--BY--4.0-blue.svg)](LICENSE)
[![Author Record](https://img.shields.io/badge/ORCID-0009--0009--9710--3682-A6CE39.svg)](https://orcid.org/0009-0009-9710-3682)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25158694.svg)](https://doi.org/10.5281/zenodo.25158694)

Independent, offline-reproducible **v1.0.0** audit of **eight public 2026 Lean 4 repositories across seven audit units**. Includes a zero-dependency Lean 4 linter, a kernel negative control, and an **Inspect AI** benchmark with two local open-weight baselines.

Passing a proof kernel checks internal logic, not match to the intended problem. Across frontier repositories, proof kernels stay sound while weakened statements and loose postconditions create real discrepancies.

Run one offline command with zero network or model calls. It replays all 168 mathematical witnesses, 12 linter tests, 4 cold packets, kernel receipt checks, and benchmark checksums in roughly 72 seconds. Fresh Linux Lean 4.34.1 kernel builds are documented separately in the report:

```bash
pip install -r requirements.txt
python reproduce.py
```

Run the zero-dependency Lean 4 linter on any repository:

```bash
python code/counterproof_lint.py <path-to-lean-repo> --json report.json --sarif report.sarif
```

Read the complete three-level scientific report in **[REPORT.md](REPORT.md)** or the 19-page technical preprint on Zenodo at **[10.5281/zenodo.25158694](https://doi.org/10.5281/zenodo.25158694)**.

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

## Multi-Ecosystem Results Across Eight 2026 Repositories

| Repository and pinned commit | Scope audited | Certified mechanical and semantic findings |
|---|---|---|
| `google-deepmind/formal-papers-2026`<br>`704d409` on 2026-12-11 | **4,829** 2026 papers across **23,173** indexed entries, **6** selected arXiv fields with `148` papers plus `7` pilot, and **40** unflagged `Verified` papers | **168 / 168** passing offline witnesses across **163** unique papers; **0 / 138** false non-lexical refutations; **10 / 148** lexical false positives; **71 / 138** major errata. Blind Claude matched **72 / 80** at `kappa = 0.814`. Among **40** unflagged papers, **4** hide missed errata including `2607.11781`, and **2** have README errors contradicting faithful Lean. |
| `github.com/openai/math`<br>`0a7d702` on 2026-12-12 | **211,642** `.lean` files totaling **38,069,145** lines, **456 / 456** challenges, and **41** live dual-kernel replays | **0** real `sorry`, `admit`, `axiom`, `unsafe`, or `native_decide` inside `OAI/`, plus `1` dead `sorry` in `ComparatorChallenges/NavierStokesVelocity.lean` and **3** compiler rewrites. Live Lean 4.34.1 and Rust `nanoda_bin 0.4.19` passed **39 / 39** built proofs of `41` attempted up to **199,697** lines plus Lean-only `F382-2 Price.Global`, with `2` build timeouts and `0` kernel failures. Revised ledger holds **357** faithful, **94** strength drops, **4** vacuity gaps, **1** metatheoretic bypass, and **0** loopholes, or `99 / 456` non-faithful. Zero-LLM `counterproof-lint` flagged **5** unused statement leads including `CylinderCovering.RegularTriangularCounterexampleStatement`. |
| `sunblaze-ucb/verina`<br>`66b3ce5` on 2026-12-13 | All **189** Lean 4 code-verification tasks after April repair `75c4669` | **0 / 189** targeted unsatisfiable-pattern hits, and `verina_advanced_76` is confirmed repaired without `native_decide`. Yet **5** postconditions accept provably wrong outputs — `verina_basic_34`, `verina_basic_104`, `verina_advanced_10`, `verina_advanced_47`, `verina_advanced_68` — and `verina_basic_41` contradicts its prose spec, disclosed in `verina#29` with open fix PR [`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30). All **7 / 7** standalone Lean 4.34.1 witnesses — `5` postcondition, `1` precondition, `1` repaired control — pass pure kernel with `0` `native_decide` and `0` `sorry`. |
| `trishullab/PutnamBench`<br>`5fb50bb` on 2026-12-13 | All **672** Lean 4 competition problems omitted from ICML 2026 Table 1 | `0` unauthorized axioms alongside `1,018` unsolved theorem and stub `sorry` placeholders. Replicated **5** open pull-request bugs and certified **4** defects absent from open issues or PRs as of December 13, disclosed in `PutnamBench#378` with open fix PR [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379): `putnam_1965_b4` zero denominator, `putnam_2012_a3` tautological `leftLim`, `putnam_2012_b5` unattained `sSup`, and `putnam_1967_a5` `ENNReal.toReal` dropping infinite area. All **4 / 4** pass pure-kernel Lean 4.34.1 proofs. |
| `AxiomMath/IMO2026`<br>`c5a6a08` on 2026-12-13 | All **6 / 6** self-formalized `problem.lean` and `solution.lean` pairs plus `verify.py` | **4 / 6** directly faithful on `Q1`, `Q2`, `Q5`, and `Q6`, **1** exact angle abstraction on `Q4`, and **1** disclosed greedy shortcut on `Q3`, replacing Phase 2 claiming with `firstPlayerShare` as noted in `formalization.yaml` and `IMO2026#3`. `0` trust escapes appear in `solution.lean`. While the README notes local Comparator and `--no-cache`, `verify.py` defaults to cached remote Axle checks without a committed Comparator receipt, and `lean-toolchain` pins `v4.31.0` before `v4.33.1` kernel fixes with no known impact on IMO2026 solutions. |
| `sunblaze-ucb/vero`<br>`0a7325d` on 2026-12-13 | All **43** repository-scale Lean benchmarks totaling **640** files and **2,956** frozen specs | Static inventory counts **84** `axiom` declarations across five benchmarks and **21** `opaque` declarations, or `105` total; Vero's grader enforces an axiom allowlist and documents its own formal audit. Exactly **215 / 2,956** specs bind `_impl` without referencing `impl`, and `Base58.decodeInt` rejects trailing whitespace accepted by pinned Python `keis/base58`. |
| `formal-conjectures` & `teorth/erdosproblems`<br>`8d74a57a` & `94ee21c8` | **8,353** git commits, combining `3,927` and `4,426` commits across `1,221` Erdős problems | **192** `open` to `solved` transitions and **21** recorded status reversions including `#488`, `#1033`, `#125`, `#987`, `#635`, and `#1147`. Exactly **90** cross-referenced problems show both status flips and statement edits, and **25 / 25** inspected `formal-conjectures` solve-plus-fix commits repaired real edge cases. Across `105` Lean file transitions in the `80` most recent status commits: `61` pure flips, `31` negations, `1` clean split, and `12` auxiliary edits. |

---

## Reusable Tools, Kernel Calibration, and Inspect Benchmark

1. **Zero-dependency Lean 4 linter:** `code/counterproof_lint.py` uses an exact Lean 4 lexer and exports JSON plus SARIF 2.1.0 alerts. It checks `enable_nanoda`, eight trust escapes, circular imports, and unused challenge definitions. It passes `12 / 12` unit tests and matches `openai/math` counters to the exact digit in `10.0 s`.
2. **External kernel negative control:** We tested `70` deterministic export mutants of `TruffetCounterexample` against Rust `nanoda_bin 0.4.19`. Exactly **`55 / 55`** hostile or smuggled-axiom mutants were rejected and **`15 / 15`** neutral alpha-renames passed, with `0` parse errors.
3. **Kernel-compiled planted mutant calibration:** We compiled **`18 / 18`** weakened OpenAI statements zero-sorry in Lean 4.34.1 across three weakening operators. Across three independent blind waves of `24` items, Claude Sonnet 5.5 and Gemini 4 Neon both reached **`16 / 16` recall**, **`0 / 8` false positives**, and `kappa = 1.000`.
4. **Cold-replay exact defect packets:** Directory `cold_packets/` extracts our four exact arithmetic defects into standalone Python scripts under `40` lines each. Every script replays under `python -I` in under `0.06 s` with exact checksum verification.
5. **Inspect Evals Register package and local baselines:** Directory `evals/formal_spec_integrity/` ships a `single-eval` package with **52 balanced samples** across four pinned Lean 4 ecosystems. It uses anchored deterministic scoring with zero host execution of model-generated code, passing **`19 / 19` pytest tests** and **`24 / 24` official `inspect-evals-lint` checks**. Local baselines reach **`67.3%`** accuracy for `gemma4:E4B` on `52 / 52` parsed outputs with `53.8%` literal FPR, and **`51.9%`** full or **`67.5%`** parsed accuracy on `40 / 52` outputs for `qwen3.5:9B`.

---

## Visual Overview

![Multi-ecosystem audit across 8 repositories and 7 units, NanoDa negative control, and blind kernel calibration](figures/fig4_multi_ecosystem.png)

![DeepMind six selected strata and blind Verified false-negative audit](figures/fig1_deepmind_6strata_and_verified.png)

![OpenAI 211k-file scan, 456-challenge fidelity audit, and live NanoDa replay](figures/fig2_openai_456_and_nanoda.png)

![Cross-family blind agreement across 156 unique pairs and 80-pair DeepMind matrix](figures/fig3_cross_family_audit_matrix.png)

---

## Repository Layout

### Core Verification, Engine, and Reports

- `Cargo.toml`, `src/`, `tests/`, `lean/`, `sandbox/` — unified Rust engine (Lean 4 static/AST/dual-kernel audit, `CP008` Statcheck/GRIMMER/tables module, 4D trust policy, SARIF 2.1.0, in-toto DSSE Ed25519 receipts, and `wasm32-unknown-unknown` target).
- `web/` — zero-backend 1-click browser app (`index.html`, `counterproof.wasm`, local PDF.js bundle).
- `reproduce.py` — one-command offline verifier replaying all 168 v1.0.0 witnesses, linter tests, cold packets, kernel receipt checks, and benchmark checksums.
- `REPORT.md` — full three-level publication report with exact line citations, methodology, honest boundaries, related work, and AI disclosure.
- `code/` — `counterproof_lint.py`, 12 linter unit tests, 13 offline witness scripts, and 4 portable 300 DPI figure generators.
- `figures/` — 4 publication-grade 300 DPI PNG figures visually inspected prior to release.

### Multi-Ecosystem Artifacts and Benchmark

- `cold_packets/` — 4 standalone zero-dependency exact-arithmetic defect packets with frozen checksums.
- `lean_witnesses/` — 11 pure-kernel Lean 4.34.1 witnesses covering `verina` and newly filed `PutnamBench` defects.
- `evals/formal_spec_integrity/` — Register-ready Inspect AI evaluation package spanning 52 balanced samples across four repositories.
- `data/` — sealed JSON datasets covering all eight audited 2026 repositories, negative controls, and cross-family audits.

---

## Key Boundaries and Limitations

Every conclusion respects five explicit boundaries detailed inside [REPORT.md](REPORT.md):

1. **Selected strata are not corpus-wide error rates.** Exact denominators stay separate rather than extrapolated across all of arXiv or across laboratories.
2. **Audit dimensions stay separate.** Statement fidelity, kernel soundness, author disclosure, and catalog indexing are reported independently.
3. **Model consistency versus external human truth.** Inter-family kappa — `0.814` DeepMind, `0.697` full OpenAI, `0.935` Wave-2 OpenAI, `1.000` planted mutants — measures model agreement, not human ground truth. Synthetic mutant recall of `16 / 16` is not a population recall bound. Third-party maintainer rulings on `verina#29` / `verina#30`, `PutnamBench#378` / `PutnamBench#379`, `IMO2026#3`, and the Inspect Register submission remain pending.
4. **Scoped OpenAI kernel replay.** Live Lean 4.34.1 and NanoDa 0.4.19 verified `39 / 41` attempted OpenAI challenges, or `39 / 456` total, up to `199,697` lines plus Lean-only `F382-2 Price.Global`. Global transitive module sharing across `openai/math` measured `1.40x`, leaving `417` challenges on static scans and statement audits.
5. **Version-pin drift on live benchmarks.** Every finding is pinned to an exact 40-character commit hash. Re-check upstream `HEAD` before citing any defect as still open.

---

## Citation and AI Disclosure

Directed by **Antoine Olivier**, Independent Researcher, [ORCID 0009-0009-9710-3682](https://orcid.org/0009-0009-9710-3682), scientific contact `antoineolivier@keplercircle.org`. Cite the `v1.0.0` preprint via [10.5281/zenodo.25158694](https://doi.org/10.5281/zenodo.25158694) and see [CITATION.cff](CITATION.cff) or [.zenodo.json](.zenodo.json).

Multi-family orchestration separated **Gemini 4 Neon**, **Claude 5.2–5.5**, **GPT-6.2 Astra**, and **Grok-4.7**. Every witness, Lean proof, Rust check, lint count, and checksum replays offline via `python reproduce.py`.
