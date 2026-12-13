# Counterproof-Formal: Independent Audit of AI Math Repositories

We audited two major 2026 collections of computer-checked math from DeepMind and OpenAI. DeepMind covers nearly five thousand papers and flags nearly six hundred as containing false claims. Across thirty-five deeply checked papers, independent reviewers and offline scripts found zero false flags, though many are minor typos. Across four hundred and fifty-six OpenAI challenges, static checks found zero proof shortcuts, yet almost all skip a second checker.

## Key Findings at Exact Scale

This audit examines two pinned public GitHub snapshots from December 2026. Every counter separates mechanical scans from scoped semantic audits. We never rank accuracy across labs, because the two repositories target different tasks.

### 1. DeepMind `formal-papers-2026` at Commit `704d409`

- **Repository census:** Across 4829 indexed 2026 arXiv papers, 570 papers or 11.8 percent carry strict refutation flags. Live arXiv checks matched all 570 entries: 535 match the latest revision, 31 drifted to newer versions, and 4 omit version tags.
- **Deep audit of 35 flagged papers:** We checked 12 cross-domain pilot papers plus all 23 flagged Machine Learning papers. Independent offline Python witness scripts passed all 35 cases in under 13 seconds.
- **Blind agreement:** Blind Claude reviewers defended the human authors and matched Gemini 4 Neon on 31 of 35 labels. That yields 88.6 percent exact match and Cohen's kappa, a score measuring how often two independent reviewers agree beyond chance, of 0.785.
- **Severity and nuance:** Both families found 0 of 35 false paper-level refutations. Blind Claude rated 15 major, 19 minor or repairable, and 1 version drift, while flagging 6 overstated summary files. Informed adjudication by OpenAI's Astra model resolved all 3 severity splits as major errata.

### 2. OpenAI `openai/math` at Commit `0a7d702`

- **Static scan:** We scanned 456 challenges using Comparator, a wrapper tool that checks whether a proof matches the official problem statement. Static checks inspected 715 challenge files and 479 solution files in Lean, a computer program that checks mathematical proofs step by step. They found 0 forbidden tokens and 0 non-standard axioms, without running local compilation.
- **Trust boundaries:** Exactly 454 of 456 challenges omit or disable NanoDa, an independent second checker for mathematical proofs. Exactly 455 leave `definition_names` empty, and 227 are absent from `formalization.yaml`. Another 28 mismatch file paths, 13 drop required theorems, 2 import `OAI.*`, and 1 contains an unused `sorry` inside a definition.
- **Statement fidelity:** Across 27 flagship challenges audited blind by Gemini 4 Neon and Claude, both found 0 definition loopholes. Both independently confirmed 4 real scope drops: `TruncatedVojta`, `LinearProgramming`, `KaplanskyDF`, and `CompleteCrouzeix`.

## Full Evidence, Figures, and Verification Details

### Visual Summary of Measured Results

![DeepMind formal-papers-2026 census across 570 strict-refute papers](figures/fig1_deepmind_570_census.png)

![OpenAI openai/math structural audit across 456 ComparatorChallenges](figures/fig2_openai_456_trust_boundaries.png)

![Cross-family blind agreement across 62 independent audit pairs](figures/fig3_cross_family_audit_matrix.png)

---

### Corpus 1: DeepMind `formal-papers-2026` Multi-Year Census and 35-Paper Audit

#### 1.1 Multi-Year Scale and 2026 Breakdown

At pinned commit `704d409a167f1834d9c4b31e8c03bba27373ed83` dated 11 December 2026, `formal-papers-2020..2026` indexes 23,173 arXiv papers. Early years cover 693 papers in 2020, 2,748 in 2021, 3,048 in 2022, and 3,559 in 2023. Recent years cover 4,075 in 2024, 4,221 in 2025, and 4,829 in 2026.

In `formal-papers-2026`, 570 of 4,829 papers carry strict refutation markers in their README. Top arXiv categories are `math.CO` with 76, `math.OC` with 50, `math.NT` with 44, `math.NA` with 25, `math.PR` with 23, `cs.LG` with 23, and `quant-ph` with 22.

Across all 570 flagged README files, 446 name explicit Lean refute symbols and 282 mention non-vacuity checks. Another 118 mention unproven `megatheorem` axioms, and 75 mention standing hypotheses. The 4 papers lacking a version tag in their README are `2603.24317`, `2605.15506`, `2606.02926`, and `2607.05701`.

#### 1.2 Highlighted Verified Machine Learning Errata

Every counterexample below was verified against the arXiv LaTeX source, replayed offline in Python, and audited blind by Anthropic Claude Opus 5.5.

| arXiv ID | Verified mathematical defect and source lines | Verdict and downstream impact |
|---|---|---|
| `2605.10671` | Theorem 3 at `Paper.tex:292-296` claims strongly polynomial termination for DPI without restart; on a 2x2 MDP with `gamma = beta = 1/2` and `eps = 3 * 2^-52`, convergence takes 52 iterations vs bound 12. | Major erratum; NPG Theorems 1 and 2 survive. |
| `2606.22406` | Lemma 4 at `AttentionLearningv6.tex:239` and Theorem 1 at `L380-383` drop a correlated signal-noise cross term at `L1034`; Stein integration gives `Psi_inf'(-1) = -0.4112 < 0` and spurious equilibria at `rho0 = -0.4399`. | Major erratum; Opus notes main convergence may survive by repulsion. |
| `2602.18248` | Theorem 2.3 at `arxiv_preprint.tex:313-326` claims exact recovery for `N >= C * sum r_i` independent of dimension `d`; refuted for all `N < d` via a rank-1 nullspace perturbation with zero loss. | Major erratum, high severity. |
| `2605.08170` | Theorem 3 at `main.tex:240-245, 305-308` invokes Yarotsky approximation independent of `N`; refuted by pseudo-dimension counting at `m = 55`, where `2^55 >> 5.92 * 10^14`. | Major erratum, high severity, cited in abstract. |
| `2602.02087` | Lemma 3.5 at `5-combcp.tex:9` bounds minimum eigenvalue above `1 / 4d^3`; exact witness at `d = 20, m = 9` gives `<= 1/74800 < 1/32000`, and Algorithm 2 starts outside the polytope. | Major erratum; breaks proof of Theorem 4.1 for general action sets. |
| `2604.25467` | Theorem 1 and Corollary 1 at `theory.tex:1030-1036` mix incompatible units in `M = Theta(1/L)`, giving `min E[grad^2] = 2^4915.99` versus claimed RHS below `0.70`. | Major erratum; Opus flags README overstatement since a 1-line fix exists. |
| `2602.09127` | Core Assumption 8 in rendered v2 at `theory.tex:117-130` omits an `O(eps^2)` intercept shift, making the model impossible for `p != 1/2` and rendering Theorem 10 and Corollary 11 vacuous; Proposition 12 is off by `sqrt(ln 2)`. | Borderline split resolved as Major erratum by Astra; scaling survives repair. |
| `2602.18297` | Appendix Corollary J.3 part 2 at `appendix.tex:2790-2798` claims per-rollout reward variance decays as `O(1/K)`; exact variance rises from 0 at `K=1` to `0.2157` at `K=16` and converges upward to `0.2263`. | Borderline split resolved as Major erratum by Astra; all Section 2 results survive. |
| `2604.15416` | StoSignSGD has rounding slip 39326 vs 39340 at `arxiv.tex:219-223`, a typo `81/4` vs `441/4` at `L1510`, and an inverted containment phrase at `L1366`. | Minor typo; all main optimization theorems hold intact. |
| `2607.14731` | Local SGD omits a cap `min(H B^2, .)` in Theorems 5 and 11 at `neurips_2026.tex:983-990` and a step-size cap in Lemma 12 at `L1428-1434`. | Minor typo; all 10 core Local SGD theorems survive intact. |

#### 1.3 Cross-Family Agreement and Informed Third-Family Adjudication

Across all 35 deeply audited DeepMind papers, Gemini 4 Neon and blind Anthropic Claude agreed verbatim on 31 of 35 cases. That corresponds to 88.6 percent exact match and Cohen's kappa of 0.785. On the complete 23-paper Machine Learning stratum, agreement reached 21 of 23 cases, or 91.3 percent with kappa 0.819.

The 4 verbatim differences fall cleanly into two groups:

1. **Schema granularity on 1 case:** For `2601.04490`, both auditors found the exact same `v1` to `v2` arXiv revision drift. Neon labeled it `AMBIGUOUS` while Fable used `VERSION_DRIFT`.
2. **Severity threshold on 3 cases:** For `2601.07116`, `2602.09127`, and `2602.18297`, both auditors verified the mathematical error with zero false refutations. They disagreed only on whether the defect cleared the journal erratum bar.

OpenAI **GPT-6.2 Astra** then ran an informed third-family adjudication while live-reading `Errata.lean`, `formalization.yaml`, and the rendered arXiv PDFs. Astra voted `TRUE_MAJOR_ERRATUM` on all 3 cases while noting that main results survive in `2601.07116` and `2602.18297`. Astra also caught that rendered arXiv v2 of `2602.09127` uses shared numbering: Assumption 8, Theorem 10, Corollary 11, and Proposition 12.

Blind Claude reviewers flagged 6 of 35 cases, or 17.1 percent, where DeepMind's README overstated severity or scope. Those 6 papers are `2601.03330`, `2601.07116`, `2601.12165`, `2604.25467`, `2605.05967`, and `2610.13631`. In `2610.13631`, the README counterexample uses `eps = 5` and `delta = 0.5`, whereas every experiment in the paper runs at `eps <= 0.5`.

---

### Corpus 2: OpenAI `openai/math` Structural and Statement-Fidelity Audit

#### 2.1 Exhaustive Static Scan of All 456 Configurations

At pinned commit `0a7d702ba75db81ba09de7600adeefcd637588c1` dated 12 December 2026, our static scanner checked all 456 Comparator configurations, 715 challenge files, and 479 top-level solution files:

- **Core hygiene within static scope:** All 456 configurations permit only standard axioms: `propext`, `Quot.sound`, and `Classical.choice`. All 456 declare every target theorem in their challenge file. Zero of 479 top-level solution files contain `sorry`, `axiom`, `unsafe`, `implemented_by`, `native_decide`, `csimp`, `admit`, or `extern`.
- **External kernel disabled on 99.6 percent:** Exactly 444 configs set `enable_nanoda` to `false`, 10 omit it, and 0 configure `external_kernels`. Only 2 configs enable NanoDa: `ArtinParabolicIntersections` and `TraceIdealTransportSupport`. Because `leanprover/comparator` defaults omitted `enable_nanoda` to `false` via `getD false`, 454 of 456 rely solely on Lean's native kernel.
- **Pinning and isolation:** Exactly 455 of 456 leave `definition_names` empty; `ElementaryPositivity.json` is the lone exception, matching its intentional witness `sorry` at line 61. Two support challenges import `OAI.*` directly: `CartierChartCompactnessSupport.json` and `CharacterVarietiesAllSeamsSupport.json`. One challenge file contains an accidental `sorry` inside a definition: `NavierStokesVelocity.lean:454`, where `def TapeCodes.half` feeds only unused `TapeCodes.tape`.
- **Metaprogramming and catalog sync:** Exactly 24 challenge files and 4 top-level solution files use metaprogramming commands, mostly benign `run_cmd Lean.modifyEnv` cache resets on `auxLemmasExt`. In `formalization.yaml` with 291 entries, 227 configs are absent, 28 mismatch file paths, and 13 omit required theorems.
- **Definition complexity:** Custom definitions per challenge have median 12, 90th percentile 46, and maximum 1,140 in `EditApproximation.json` at 1.41 MB. Next heaviest are `SnakyCertificate.json` with 668 and `ThorpRouting.json` with 330.

#### 2.2 Cross-Family Statement-Fidelity Audit of 27 Flagship Challenges

We double-audited 27 flagship challenges: 12 from the 12 December Number Theory wave plus 15 Heavy-Definition and Pilot targets. Gemini 4 Neon and blind Anthropic Claude audited every target independently.

- **Zero definition loopholes:** Both families found 0 of 27 tautological or trivialized statements. Headline targets including `Schanuel`, `ExtendedRiemannHypothesis`, `ClassicalABC`, `SmoothPoincare`, `VPVNP`, `SubexponentialSAT`, `BalancedThreeStack`, and `HodgeConjectureCMAbelianVarieties` carry faithful statements.
- **Four unanimously confirmed scope drops:** Both families independently flagged the exact same 4 scope reductions below.
- **Rubric sensitivity on `run_cmd`:** Exact label match across 27 challenges is 20 of 27, or 74.1 percent with kappa 0.476. Five of the 7 splits stem purely from Claude flagging challenge-file `run_cmd Lean.modifyEnv` resets as low-severity trust gaps while agreeing the math statement is faithful.
- **One scope split and one pilot self-correction:** On `RiemannZetaValues`, Claude flagged missing algebraic independence that lives in companion challenge `HoffmanBasis.json`. On `DirectCrouzeix`, our pilot wrongly flagged `uniform_sharpness` as missing; fetching `OAI/Analysis/DirectCrouzeix/Sharpness.lean:75` proved the theorem exists and is imported by `Main.lean:9`, while only `formalization.yaml` omits it.

| Challenge | Confirmed scope drop between prose and Lean statement |
|---|---|
| `TruncatedVojta` | `overview.tex:142` and `CONTENTS.md:9423` announce Geometric Lang for proper closed exceptional locus `E`, omitted from Lean theorems. |
| `LinearProgramming` | `overview.tex:373` and `CONTENTS.md:9249` announce arbitrary real coefficients `R`; `LinearProgramming.lean:149,159` quantify strictly over rationals `Q`. |
| `KaplanskyDF` | `overview.tex:481` headlines a torsion-free nonsofic group over `F_2`; Lean formalizes odd-prime torsion with `orderOf g = l` and only `Group.FG G` at line 9. |
| `CompleteCrouzeix` | `overview.tex:760` and `CONTENTS.md:7956` claim bounded operators on complex Hilbert spaces; `CompleteCrouzeix.lean:27-31` quantify only over finite complex matrices. |

---

### Methodological Limitations and Threats to Validity

Following hostile methodology review by GPT-6.2 Astra, four strict boundaries govern every conclusion in this report.

#### T1 — Repository flags are not an arXiv error rate

The 570 of 4,829 ratio is a flag rate inside one pinned repository at commit `704d409`, not an arXiv error rate. Our 35 audited DeepMind papers form a purposive sample covering a 12-paper pilot plus all 23 Machine Learning flags. Auditing flagged positives cannot measure missed errors. The 27 OpenAI challenges test statement fidelity, so cross-lab accuracy rankings are invalid.

#### T2 — Paper-level verdicts differ from allegation-level precision

Confirming one genuine defect does not validate every secondary bullet in a README, as our 6 of 35 overstatement flags show. Version drift on 31 of 570 papers proves neither a false flag nor an author repair; `2601.00418v2` kept its broken hash. Our live arXiv check partitions all 570 papers cleanly: 535 matched, 31 drifted, and 4 without version tags.

#### T3 — Model agreement is not human ground truth

Cross-family model agreement can still share systematic blind spots. Offline Python witnesses ground the mathematical counterexamples, not the severity rubric. The GPT-6.2 Astra step was informed adjudication because it saw anonymized rationales from both auditors, not a blind third replication. Pilot and Machine Learning cohorts also used different Claude versions due to a mid-run Fable quota limit.

#### T4 — Static scans are not Lean kernel replays

Corpus 2 was not rebuilt locally with Lean 4.29 and Comparator, marked `NO_TOOLCHAIN`. Zero bad tokens and zero non-standard axioms cover only the 715 challenge and 479 top-level solution files, not transitive proof modules. Disabled NanoDa, empty `definition_names`, YAML gaps, and unused `TapeCodes.half` are trust-boundary findings, not disproofs of formalized theorems. Exact `Fraction`, `SymPy`, and `Z3` checks stay separated from `mpmath` numerical checks.

---

### Offline One-Command Reproduction and AI Disclosure

Run the entire deterministic verification suite offline with zero network calls and zero model calls in roughly 13 seconds:

```bash
python reproduce.py
```

#### Sealed Artifact Manifest

| Deliverable artifact | Exact scope verified | SHA-256 prefix |
|---|---|---|
| [Offline verification runner script](reproduce.py) | Replays 35/35 witnesses, 4,829 DeepMind, 456 OpenAI, 62 pairs | Sealed at runtime |
| [Pilot 12 witness verifier](code/verify_pilot_12.py) | 12/12 cross-domain DeepMind counterexamples pass | `762305d72dc6` |
| [Machine learning witness part 1](code/verify_cslg_part1.py) | 12/12 `cs.LG` 2026 counterexamples pass | `b88783900d9f` |
| [Machine learning witness part 2](code/verify_cslg_part2.py) | 11/11 `cs.LG` 2026 counterexamples pass | `8960a1a67e20` |
| [DeepMind 570 census dataset](data/fp26-570-refuted-census.json) | 570/4,829 strict-refute plus live arXiv API | `20f2a7d96e13` |
| [OpenAI 456 deterministic audit](data/openai-math-deterministic-audit.json) | 456 configs, 715 challenge and 479 solution files | `e9f80758c3e6` |
| [Astra third-family adjudication](data/tiebreaker-3rd-family.json) | 3 borderline votes plus 4 validity threats | `bff2b3aa7142` |
| [DeepMind census bar figure](figures/fig1_deepmind_570_census.png) | 570 categories and structural indicators at 300 DPI | `a29126d676f9` |
| [OpenAI structural audit figure](figures/fig2_openai_456_trust_boundaries.png) | 456 trust boundaries and complete definition histogram | `dab99c494a2f` |
| [Cross-family agreement figure](figures/fig3_cross_family_audit_matrix.png) | 62 blind pairs across DeepMind and OpenAI | `a6dc77b83659` |

#### Full AI Assistance Disclosure

This independent research audit was directed by Antoine Olivier, independent researcher, under strict cross-family separation:

- **Gemini 4 Neon:** Built deterministic fetch scripts and all 35 offline Python witness verifiers. Ran first-pass audits across 35 DeepMind papers and 36 OpenAI challenges.
- **Anthropic Claude Fable 5.2 and Opus 5.5:** Executed strictly blind cross-family audits with read access restricted to raw arXiv LaTeX and Lean snapshots. Covered 35 DeepMind papers with 14 independent Claude-written scripts, plus 27 OpenAI challenges.
- **OpenAI GPT-6.2 Astra via Antinuous:** Executed informed third-family adjudication on the 3 DeepMind severity splits. Delivered the hostile methodological review against pinned commits `704d409` and `0a7d702`.
- **Deterministic replay:** Every numerical summary, witness counterexample, agreement score, and SHA-256 hash is replayed offline without model calls by `reproduce.py`.
