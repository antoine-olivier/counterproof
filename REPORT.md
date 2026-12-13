# Counterproof: Auditing the Verification Gap in Frontier AI Mathematics

We audited DeepMind and OpenAI's two largest 2026 collections of machine-checked math. DeepMind covers nearly five thousand papers, with zero false flags in one hundred and forty-eight checks, yet forty unchecked papers hid errors. OpenAI spans over thirty-eight million lines across four hundred and fifty-six challenges with clean code, yet many proofs weaken claims. Passing a checker proves logic, not paper match.

## Key Findings at Exact Scale

This v2.0.0 audit examines `google-deepmind/formal-papers-2026` at `704d409` and `openai/math` at `0a7d702`. Mechanical checks stay separate from semantic audits, and no cross-lab accuracy ranking follows.

### 1. DeepMind `formal-papers-2026` Across Six Fields and Unflagged Papers

- **Six complete fields:** Across 4829 indexed 2026 papers, 570 carry strict refutation keywords. Auditing six full arXiv fields covers 148 papers across Optimization, Machine Learning, Quantum Physics, Information Theory, Logic, and Algorithms.
- **Zero false flags and lexical noise:** Exactly 10 of 148 flags are lexical scraper errors, including 5 of 19 in Logic. Among 138 non-lexical flags, 71 are major errata, 62 are minor typos, 5 are drifts, and 0 are false refutations.
- **Blind agreement:** Across 80 unique papers spanning all six fields and our pilot, blind Claude matched Gemini 4 Neon on 72 verdicts. Agreement is 90.0 percent with Cohen's kappa, a score measuring how often two independent reviewers agree beyond chance, of 0.814.
- **Unflagged paper audit:** Blind Claude Opus 5.5 audited 40 unflagged papers against Lean, a computer program that checks mathematical proofs step by step. Exactly 34 are faithful, 4 hide missed errata including `2607.11781`, and 2 carry summary errors contradicting faithful code.

### 2. OpenAI `openai/math` Across 38 Million Lines, 456 Challenges, and Kernel Replay

- **Spotless proof base:** Static checks scanned 211,642 Lean files totaling 38069145 lines across all 210,925 `OAI` proof modules. They found 0 real `admit` tactics, 0 `sorry`, 0 custom axioms, 0 `unsafe`, 0 `native_decide`, and only 3 compiler rewrites.
- **Live dual-kernel replay:** Exactly 454 of 456 configs disable NanoDa, an independent second checker written in Rust for mathematical proofs. We replayed 41 challenges with NanoDa forced on via Comparator, a wrapper tool that checks whether a proof matches the official problem statement. All 39 built proofs passed up to 199,697 lines, yet 19 of 35 small-to-medium proofs weaken claims.
- **All 456 challenges audited:** Primary review rated 353 faithful, 95 strength drops, 6 vacuity gaps, and 2 suspected loopholes. After 76 blind Claude pairs and live Astra rulings, the ledger holds 357 faithful, 93 strength drops, 5 vacuity gaps, 1 metatheoretic bypass, and 0 loopholes.
- **Shuffled blind calibration:** On 15 suspects mixed with 15 random controls, blind Claude Opus 5.5 confirmed 15 of 15 suspects and 15 of 15 controls. Exact four-class match reached 29 of 30 with kappa 0.935.

## Full Evidence, Figures, and Verification Details

### Visual Summary of Measured Results

![DeepMind six complete strata and blind Verified false-negative audit](figures/fig1_deepmind_6strata_and_verified.png)

![OpenAI 211k-file scan, 456-challenge fidelity audit, and live NanoDa replay](figures/fig2_openai_456_and_nanoda.png)

![Cross-family blind agreement across 156 unique pairs and 80-pair DeepMind confusion matrix](figures/fig3_cross_family_audit_matrix.png)

---

### Pillar A: Real Lean 4.34.1 + Rust NanoDa 0.4.19 Replay and 38.07M-LOC Scan

In v1.0.0, OpenAI proof modules were not compiled locally and static scans covered only top-level files. In v2.0.0, we cloned `openai/math` at commit `0a7d702ba75db81ba09de7600adeefcd637588c1` into a local Linux Lean 4.34.1 environment. That environment provides prebuilt Mathlib caches, `comparator`, `lean4export`, and `nanoda_bin 0.4.19`.

#### A.1 Exhaustive 211,642-File Transitive Proof-Graph Scan

- **Full repository scale:** The repository holds `211,642` `.lean` files totaling `38,069,145` lines. That breaks into `210,925` `OAI/` modules with `37,917,704` lines, `715` `ComparatorChallenges/` files, and `2` root files. Median transitive `OAI.*` proof size across all `456` challenges is `25,478` lines, ranging from `271` in `TruffetCounterexample` to over `4.2M`.
- **Zero forbidden kernel tokens inside `OAI/`:** Across all `37,917,704` lines of `OAI/`, static scans found `0` `sorry`, `0` `axiom`, `0` `unsafe`, `0` `implemented_by`, `0` `native_decide`, and `0` `extern`. Raw grep matched `691` lines containing `admit` across `206` files. Exhaustive parsing confirmed **`0` real `admit` tactics** because every match sits in a docstring, comment, or identifier like `admit_step`. Exactly `3` `@[csimp]` attributes exist, all in `OAI.Combinatorics.LowSpaceSubsetSum.Search` at `BudgetedOuterLoop:73` and `BudgetedReplayLoops:69,129`.
- **Challenge templates versus solution modules:** Per Astra's `T4` note, `ComparatorChallenges/*.lean` templates place intentional `sorry` placeholders inside theorem signatures. Examples include `PartitionConsistency.lean:318-320`, `UniformKServer.lean:198-201`, and `ContinuumCoulombHardness.lean:546-550`. Only `NavierStokesVelocity.lean:454` carries an accidental `sorry` inside a definition, `def TapeCodes.half`, outside the `OAI/` solution tree; our live kernel replay proves it is unreachable from `OAI.VelocityDetection.main_result`.

#### A.2 Live Local Lean 4.34.1, Axiom Check, and `nanoda_bin 0.4.19` Replay

Exactly `454` of `456` configurations disable or omit `enable_nanoda`: `444` set `false`, `10` omit it, and only `2` set `true`. Those `2` are `ArtinParabolicIntersections` and `TraceIdealTransportSupport`. We forced `enable_nanoda` to `true` locally across **41 attempted challenges** in two cohorts, where `38` of `39` built proofs originally disabled NanoDa.

The first cohort spans `37` small-to-medium targets from `271` to `40,064` lines, of which `35` compiled within our `600`-second build budget up to `22,754` lines. The second covers `4` December-12 flagships spanning `105,006` to `199,697` canonical lines, plus a standalone `leanchecker --fresh` replay of their shared `F382-2` core `Price.Global`.

- **Kernel soundness across both cohorts:** All **`39 / 39`** built challenges passed `lake build`, `#print axioms`, Lean's kernel, and independent Rust kernel `nanoda_bin 0.4.19` with `0` kernel failures. Every exported theorem depended solely on `[propext, Classical.choice, Quot.sound]`, including `DirectCrouzeix`, `CompleteCrouzeix`, `Hirsch`, and `NavierStokesVelocity`, proving `sorryAx` absent from `OAI.VelocityDetection.main_result`. Only `CharacterVarietiesAllSeamsSupport` at `27,460` lines and `HadwigerCounterexample` at `40,064` lines hit the `600`-second build cap, while `Price.Global` passed `leanchecker --fresh` in `678.59 s`.
- **The Verification Gap proven live:** Among the `39` dual-kernel-verified proofs, **`19 / 39`** post-adjudication carry statement-fidelity drops inside the `35` small-to-medium replays. That primary count was `20 / 39` before blind Opus reclassified `DirectCrouzeix` faithful. Alongside unanimous `CompleteCrouzeix`, seven are `HIGH`-severity gaps independently confirmed blind by Anthropic Claude Opus 5.5:

| Challenge and original NanoDa flag | Transitive LOC | Dual-kernel replay status | Blind-confirmed fidelity gap across Neon and Opus 5.5 |
|---|---:|---|---|
| `FiniteCongruenceGraph`, `false` | 471 | `PASS`, standard axioms | Sole challenge for Result 206; proves graph reformulation only, omitting non-representable lattice and undecidabilities. |
| `PlanarAndersonSpectrum`, `false` | 768 | `PASS` in 89.4 s, standard axioms | Proves deterministic spectrum `[-4-h, 4+h]`; `PurePoint` at `Spectrum.lean:36-45` is unused by any theorem. |
| `HilbertCrouzeix`, `false` | 851 | `PASS`, standard axioms | Proves only `[Subsingleton H]` for `H = {0}`; full operator case lives in sibling `CrouzeixHilbert`. |
| `HoneycombFreeEnergy`, `false` | 986 | `PASS` in 51.4 s, standard axioms | Proves free-energy limit existence only; omits `n^(3/4)` diameter and `4/3` exponents across all 3 family configs. |
| `TraceIdealTransportSupport`, `true` | 1,150 | `PASS` in 159.0 s, standard axioms | Proves closed-ideal transport lemma only; omits the advertised `A tensor W tensor K` classification theorem. |
| `CartierChartCompactnessSupport`, `false` | 1,633 | `PASS` in 104.0 s, standard axioms | Imports statement predicates from solution `OAI.*`; proves compact image of continuous map, listed in `formalization.yaml`. |
| `BogomolovPopInjectivity`, `false` | 3,344 | `PASS` in 126.8 s, standard axioms | Sole challenge for Family 009; proves graph injectivity only, omitting field-isomorphism surjectivity and reconstruction. |

Across the four December-12 flagships rated `FAITHFUL_STATEMENT`, dual-kernel replay also passes cleanly up to `199,697` canonical lines across `14` Comparator theorems and shared core `F382-2`:

| December-12 target and original flag | Transitive LOC | Live kernel replay | Certified theorems and faithful scope |
|---|---:|---|---|
| `F382-2` `Price.Global`, shared core | 70,780 | `leanchecker --fresh` `PASS` in 678.59 s | Shared Adelic Comparison core `ColdPrice.exists_pf`, `localProductFormula`, and `exists_reduction`; standard axioms only. |
| `ClassicalABC`, `false` | 105,006 | `NanoDa 0.4.19` `PASS` in 306.21 s | 3 faithful theorems: `abc`, `lt_constant_mul`, and `quality`; `507` transitive `OAI` modules. |
| `EffectiveABC`, `false` | 117,889 | `NanoDa 0.4.19` `PASS` in 386.85 s | 6 faithful theorems: `log_radical_bound`, `explicit_abc_bound`, `strict_cutoff`, `optimal_multiplier`, `primrec_maximizers`, `primrec_optimum`. |
| `HeckeArtin`, `false` | 199,430 | `NanoDa 0.4.19` `PASS` in 626.83 s | 2 faithful theorems: `exists_heckeLFunction` and `exists_artinLFunction`; `1,075` canonical `OAI` modules. |
| `ExtendedRiemannHypothesis`, `false` | 199,697 | `NanoDa 0.4.19` `PASS` in 680.74 s | 3 faithful theorems: `riemannHypothesis`, `generalized_riemann_hypothesis`, and `extended_riemann_hypothesis`; `1,076` canonical `OAI` modules. |

Canonical line counts above match the repository-wide 211k scanner in `openai-math-456-complete-audit.json` for uniform comparison. An independent `import all`-aware traversal recorded `199,373` lines across `1,079` modules for `ExtendedRiemannHypothesis`, a `0.16 percent` convention difference detailed inside `data/openai-math-dec12-flagships-nanoda-receipt.json`. Dual-kernel acceptance proves formal type-checking under standard axioms inside Lean 4.34.1 and `nanoda_bin 0.4.19`, not human mathematical refereeing of downstream claims.

---

### Pillar B: DeepMind `formal-papers-2026@704d409` — Six Complete Strata and False-Negative Audit

At pinned commit `704d409a167f1834d9c4b31e8c03bba27373ed83` dated 11 December 2026, `formal-papers-2020..2026` indexes `23,173` arXiv papers. The 2026 archive contains `4,829` papers, of which `570` carry strict refutation keywords in their README. Live arXiv metadata splits those `570` into `535` matching the latest revision, `31` drifted to newer revisions, and `4` lacking README version tags.

#### B.1 Full Audit of Six Complete Strict-Refute Disciplines

We audited 100 percent of six entire arXiv disciplines, totaling `148` papers, plus `7` extra cross-domain pilot papers for `155` unique papers. Every paper was audited against its raw arXiv LaTeX source and backed by an offline deterministic Python, SymPy, Z3, mpmath, or NumPy verifier. All `160` witnesses across those 12 scripts pass locally:

| Complete strict-refute arXiv stratum | Flagged `N` | Non-lexical | `TRUE_MAJOR` | `TRUE_MINOR` | `VERSION_DRIFT` | Lexical FP | Gemini false | Major share |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `math.OC`, Optimization and Control | 50 | 46 | 24 | 19 | 3 | 4 | **0** | 52.2% |
| `cs.LG`, Machine Learning | 23 | 23 | 10 | 13 | 0 | 0 | **0** | 43.5% |
| `quant-ph`, Quantum Physics | 22 | 22 | 10 | 12 | 0 | 0 | **0** | 45.5% |
| `cs.IT`, Information Theory | 19 | 18 | 11 | 6 | 1 | 1 | **0** | 61.1% |
| `cs.LO`, Logic in Computer Science | 19 | 14 | 6 | 7 | 1 | 5 | **0** | 42.9% |
| `cs.DS`, Data Structures and Algorithms | 15 | 15 | 10 | 5 | 0 | 0 | **0** | 66.7% |
| **Six-Stratum Total** | **148** | **138** | **71** | **62** | **5** | **10** | **0** | **51.45% / 53.38%** |

- **Lexical scraper false positives:** Exactly `10 / 148`, or `6.76 percent`, contain zero DeepMind refutation claims against the paper. Five sit in `cs.LO`: `2603.15876`, `2606.04016`, `2606.15437`, `2607.05701`, and `2608.04835`, triggered by terms like clausal refutation and Kripke countermodel. Four sit in `math.OC`: `2606.19663`, `2607.22620`, `2608.04451`, and `2609.09449`, plus `2608.08478` in `cs.IT`, where authors refute conjectures themselves.
- **Consistent version drift:** Across all `148` papers, `132` match the latest arXiv revision, `13` have newer arXiv revisions, and `3` omit README version tags. Direct LaTeX checks confirmed defects persist on newer revisions in `2604.12410v4`, `2602.11035v2`, `2604.16489v2`, and `2610.38871v2`. Authors withdrew or commented out the refuted material in `2603.13525v2` and `2605.15506v2`.
- **Flagship quantum and physics errata:** Paper `2601.00266` in PRX 2026 fails on product eigenbases for Theorem 9, while `2604.01507` fails on 41 isospectral `srg(29,14,6,7)` graphs including `Paley(29)` versus `nonVT29`. Paper `2605.16518` in Physics Letters A 590 violates box bounds in Equations 23, 28, and 35.

Representative CS counterexamples and blind cross-family checks reinforce the same picture:

- **Flagship CS and optimization errata:** Paper `2602.06514` fails on 4-job scheduling where `ILP_1` is feasible while `ILP_0` is infeasible. Paper `2609.15709` achieves `7 > 6` bits on a deterministic relay channel, refuting Theorem 4. Paper `2601.03330` exhibits a 6-world causal cycle refuting Lemmas 1–2 and Theorems 1 and 5, while `2610.33836` returns `LB = 8 > 0 = min f`.
- **Blind cross-family agreement:** Across `80` unique papers spanning all six fields and our pilot, blind Claude matched Gemini 4 Neon on `72 / 80` verdicts. Exact agreement is `90.0 percent` with Cohen's kappa of `0.814` and `0 / 80` false paper-level refutations. Cohort matches reach `21 / 23` on `cs.LG`, `21 / 22` with kappa `0.908` on `quant-ph`, and `21 / 24` with kappa `0.784` on the 4-stratum sample.
- **Allegation-level precision and overstatements:** Blind Claude flagged README overstatements on `6 / 35` v1 papers and `4 / 22` `quant-ph` papers: `2601.00266`, `2604.09957`, `2605.08259`, and `2606.24572`. In the 4-stratum sample, Claude also caught `3` single-allegation Gemini slips where paper-level verdicts stayed valid: `2604.26019`, `2604.06657`, and `2608.16761`.

#### B.2 First Blind False-Negative Audit of Unflagged `Verified` Papers

Auditing flagged positives alone cannot uncover missed errata. From a seeded pool of `200` unflagged papers, we sampled `20` clean entries and `20` mentioning `"megatheorem"`. Anthropic Claude Opus 5.5 audited all `40` strictly blind.

We then fetched and read the Lean 4 source files at `704d409` for all flagged cases plus `2610.34273`. All `8` witnesses replay offline in `code/verify_verified_false_negatives.py`:

| arXiv ID and group | Blind Opus and Lean-source finding verified offline |
|---|---|
| `2607.11781`, clean | **Claim-level false negative, confirmed `HIGH` by Astra:** `WCL.tex:276-280` Eq. 12 masks after full inversion `D_k C^-1 b_k`. Exact 2x2 rational witness `C=[[3,1],[1,2]]`, `b=(1,0)` yields `x_paper = 2/5` and `J = -8/25` versus optimal `x_opt = 1/3` and `J = -1/3`, with excess `1/75` and 20 percent coordinate error. `MaskedWMMSE.lean:218-246` proves only idempotence on Eq. 12 and proves KKT optimality on `activeMaskedWMMSEUpdate` without disclosing their inequivalence. Proposition 1 for disjoint visibility regions survives. |
| `2603.11898`, mega-hit | **Missed erratum and boundary inconsistency:** Load-bearing Lemma 7 at `main.tex:810-815` fails on `P={1,2,3}` with `3 > 1` and closed `x=y=2` giving `2 > 1`. The README repaired it with half-open `(y, inf)` yet kept the paper unflagged. |
| `2604.16833`, mega-hit | **Missed erratum, low:** Printed Lemma 3.1 at `GEN_CON_H.tex:586-619` gives `Y(1,0,-1/2) = 0 != 2` and `Y(2,4,-1/4) = 25/4 != 23/4`. Main Hankel bounds survive. |
| `2602.17900`, mega-hit | **Missed erratum, low:** Under simultaneous Keccak reading, the `P1024-v2` chi layer collides `(0,0,0,0)` and `(1,0,1,0)` with image size `12/16`, contradicting permutation wording. |
| `2608.01870`, clean | **AI README hallucination versus faithful Lean:** `EdgeExpansion.lean:60-62` and `ConstructionCounts.lean:167-168` match `main.tex` with `|V|=24`, `|E|=73`, and `beta=(1+sqrt 6)^2/12`. The AI-generated README printed 5 wrong constants making its stated lemma false at `n=1`, where `7 > 3.9663`. |
| `2609.00532`, clean | **AI README omission versus faithful Lean:** `FamilyTwoQuintic.lean:25-32` retains the congruence condition, while the README dropped it. Exact `GF(2^9)` search proves `d = 6 != 5` at `s=3` via weight-6 codeword `[0,1,2,35,62,64]`. |
| `2601.17930`, `2604.23302` | **Porous `Refuted` versus `Verified` boundary:** Both READMEs document genuine LaTeX errata while staying unflagged: a missing closing CNOT on the UCRY ladder with error `2.0`, and dropped within-orbit `K_2` quotient edges. |
| `2607.15010`, `2610.34273` | **Megatheorem text artifact:** Exactly `19 / 20` `"megatheorem"` README hits merely assert zero megatheorems. Only `2607.15010` invokes Feit–Thompson from CFSG, matching the paper. Direct inspection of `2610.34273/CompleteGraph.lean:637-643` confirmed `thm_main`, giving `omega_F <= 9/4` at `n=3`, is sorry-free and axiom-free. |

---

### Pillar C: Exhaustive `456 / 456` Statement-Fidelity Audit of `openai/math@0a7d702`

#### C.1 Complete Pre-Adjudication and Post-Adjudication Ledger

Every one of the `456` Comparator configurations was audited against `challenges/*.lean`, `mains/*.lean`, `overview.tex`, `CONTENTS.md`, and `formalization.yaml`:

- **Frozen primary pass:** Across all `456` configs, primary review logged `353` `FAITHFUL_STATEMENT`, `95` `STRENGTH_DROP`, `6` `VACUITY_OR_TRUST_GAP`, and `2` `DEFINITION_LOOPHOLE`. The `95` strength drops split into `23` high, `37` medium, and `35` low severity.
- **Post-adjudication revised ledger:** After `76` unique blind Claude pairs and live GPT-6.2 Astra source adjudication, the revised ledger holds **`357` `FAITHFUL_STATEMENT`**, **`93` `STRENGTH_DROP`**, **`5` `VACUITY_OR_TRUST_GAP`**, **`1` `METATHEORETIC_PROOF_BYPASS`**, and **`0` `DEFINITION_LOOPHOLE`**.
- **Catalog indexing split:** Matching named targets in `formalization.yaml` gives `216` fully cataloged configs, `13` partial, and `227` uncataloged. Line `1136-1142` explicitly marks scope as `"Partial progress."`. Pre-adjudication faithful rates are `188 / 229` inside `formalization.yaml` versus `165 / 227` outside.
- **Stronger uncataloged companions:** At least `9` families catalog a weaker milestone while omitting a stronger companion in `ComparatorChallenges/`. Examples include `BinaryMatching` vs `MatchingFPRAS`, `Laughlin` vs `LaughlinGap`, `SignedFiniteBand` vs `DiskMaximal`, `ThorpWeightedCompatibility` vs `ThorpRouting`, `PlanarFalconer` vs `FalconerAllDimensions`, `RadialTransition` vs `RadialDensityInterval`, `MatchingEntropy` vs `MatchingEntropyBounds`, `KaplanskyQuasitrace` vs `KaplanskyStableFiniteness`, and `InfiniteMatroid` vs `InfiniteMatroidCorollaries`.

#### C.2 Blind Cross-Family Calibration Across `76` Unique OpenAI Pairs

Across `76` unique blind pairs combining `12` Dec-12 NT, `15` Heavy, `20` Top Suspects, and `30` Shuffled Mixed Calibration, exact 4-class match reached **`62 / 76`**, or `81.6 percent` with Cohen's kappa of `0.697`. On the shuffled blind 30-challenge Wave-2 batch, we randomly interleaved `15` suspects from shards `S05`–`S15` with `15` seeded random `FAITHFUL_STATEMENT` controls without hints:

- **Suspect stratum:** Blind Claude Opus 5.5 confirmed **`15 / 15`** suspects as non-faithful, with `14 / 15` exact `STRENGTH_DROP`. On `SurfaceConeCandidateSupport`, blind Opus was stricter and rated it `VACUITY_OR_TRUST_GAP` high severity because `C[[x,y,z]]` satisfies every conjunct at `challenges/SurfaceConeCandidateSupport.lean:8-13`.
- **Random faithful control stratum:** Blind Claude Opus 5.5 confirmed **`15 / 15`** random controls as `FAITHFUL_STATEMENT`, with `0 / 15` missed deficits. Verified controls include `CrouzeixHilbert`, `GeneralMahler`, `ContingencyTables`, `HoffmanBasis`, `ZagierMZV`, `BenjaminiSchramm`, `EditDistance`, and `ThorpRouting`.
- **Combined shuffled batch:** Exact 4-class match reached `29 / 30` with Cohen's kappa of `0.935`, and binary faithful versus non-faithful agreement reached `30 / 30` with kappa `1.000`. Per Astra's `R3`, suspects and controls are reported separately because a 50/50 enriched sample is not a corpus-wide probability estimate.
- **Blind self-corrections and Top-20 confirmations:** Blind Opus corrected two Neon overcalls, `DirectCrouzeix` and `MemoryPrecision` at `challenges/MemoryPrecision.lean:794-801`. Across Top-20 suspects, Opus independently confirmed `16 / 20` non-faithful targets including `CoarseAssembly` at `L5783-5785` and `L6226-6230`, `BoltzmannNonuniqueness` at `L185-186,194`, `EinsteinFour` at `L81`, `PartitionPrinciple` at `L269`, `CKSBondiPenrose` at `L3538`, `VertexAlgebraNet` at `L822`, `LogKodairaFiberNegative` at `L237`, `SKValue` at `L163`, and `EditApproximation` at `L18172`.

---

### Live Third-Family Adjudication and Threat-to-Validity Regrade

OpenAI **GPT-6.2 Astra** inspected raw pinned files live on GitHub and arXiv. It adjudicated four disputes and regraded v1.0 validity threats in `data/adjudication-astra-monument.json`:

| Disputed case | Neon versus blind Opus | Live GPT-6.2 Astra ruling and exact honest framing |
|---|---|---|
| `openai/math`: `PartitionConsistency` | `VACUITY` high vs `FAITHFUL` | **`FAITHFUL_STATEMENT_WITH_METATHEORETIC_PROOF_BYPASS`, high:** `Main.lean:154-184` executes `intro _; exact ConcreteSystem.consistent_target` via well-founded `ZFSet` names, while `metatheory.tex:362-394` asserts no external well-foundedness and describes finite-proof translation in `ZF`. Substantive proof-scope gap, not a false implication or kernel defect. |
| `openai/math`: `UniformKServer` | `LOOPHOLE` high vs `FAITHFUL` | **`FAITHFUL_STATEMENT_WITH_DISCLOSED_STARTUP_SLACK`, info:** `RawControllerCost.lean:101-121` and `04-uniform-computation.tex:199-233` explicitly disclose startup delay `2^(T_P)-1` absorbed by `B`. Reclassified as faithful; not a hidden loophole or trivialization. |
| `openai/math`: `ContinuumCoulombHardness` | `LOOPHOLE` med vs `FAITHFUL` | **`FAITHFUL_ON_DISPUTED_POINT_FINITE_REACHABLE_ALPHABET`, info:** Live inspection of `mathlib4@d13f23b7` at `Computable.lean:46-70` and `StackTuringMachine.lean:127-134` proves reachable symbols stay in fixed finite sets despite omitting `Finite (tm.Γ k)`. Reclassified as faithful, leaving `0 / 456` confirmed definition loopholes. |
| DeepMind `2607.11781v1` | Blind Opus missed erratum | **`MISSED_ERRATUM_UNFLAGGED_REPAIR_OF_GENERAL_WMMSE_UPDATE`, high:** Independently recomputed `x_paper = 2/5`, `J = -8/25` versus `x_opt = 1/3`, `J = -1/3` with excess `1/75` and 20 percent coordinate error. `MaskedWMMSE.lean` names both updates without disclosing Eq. 12 suboptimality; Proposition 1 survives. |

#### Regrade of v1.0 Threats and Residual v2.0 Boundaries

GPT-6.2 Astra regraded our four v1.0 threats: `T1`, `T2`, and `T4` moved to `PARTIALLY_CLOSED`, while `T3` stays `OPEN` until external human review. Four residual boundaries govern v2.0.0:

1. **R1 — Denominators and selected strata:** The six DeepMind strata and 40 unflagged papers are structured cohorts, not corpus-wide probability estimates. Exact denominators stay separate: `10 / 148` lexical flags, `71 / 138` major errata with drift, `71 / 133` without drift, `4 / 40` missed errata, and `0` observed false refutations.
2. **R2 — Distinct audit dimensions:** Statement fidelity, proof foundations, author disclosure, and catalog indexing are reported separately rather than merged into one error score. Catalog omissions are never interpreted as concealment.
3. **R3 — Enriched cross-checks and agreement:** Cohen's kappa measures cross-family agreement, not external human truth. Suspect-enriched batches report suspects and random controls separately. Astra performed informed adjudication after seeing rationales rather than a blind third vote.
4. **R4 — Scoped kernel replay:** Live Lean 4.34.1 and NanoDa 0.4.19 replay verified `39 / 456` built challenges up to `199,697` lines, plus `F382-2 Price.Global`. Two of `41` attempted targets hit `600`-second build timeouts with `0` kernel failures, and `417` including `Schanuel` at `1.41M` lines and `EffectiveZilberPink` at `2.55M` lines rely on static scans and statement audits. Symbolic witnesses stay separated from numerical checks, and Astra inspected pinned sources without re-running our Lean toolchain.

---

### Offline One-Command Reproduction and AI Disclosure

Run the entire deterministic verification suite offline with zero network calls and zero model calls in roughly 80 seconds:

```bash
python reproduce.py
```

#### Sealed Artifact Manifest

| Deliverable artifact | Exact scope verified | Notes |
|---|---|---|
| [Offline verification runner script](reproduce.py) | Replays `168/168` witnesses, `4,829` DM, `211k`-file OAI, `156` blind pairs | Emits SHA-256 `reproduce-receipt.json` |
| [DeepMind 6-strata + pilot verifiers](code/verify_mathoc_part1.py) | 12 scripts covering pilot and 6 complete arXiv strata | `160/160` deterministic witnesses `PASS` |
| [Verified false-negative verifiers](code/verify_verified_false_negatives.py) | All 6 `Verified` discrepancies plus 2 README-repaired `Verified` papers | `8/8` exact and symbolic witnesses `PASS` |
| [DeepMind 6-strata unified audit](data/deepmind-6strata-plus-pilot-complete-audit.json) | `148` papers across 6 complete strata plus `7` extra pilot | `71` major, `62` minor, `5` drift, `10` FP |
| [DeepMind 40 blind Verified audits](data/dm-verified-clean-20-opus.json) | `20` clean and `20` megatheorem-hit unflagged papers by Opus 5.5 | `34` faithful, `4` missed, `2` README errors |
| [OpenAI 211k-file transitive scan](data/openai-math-211k-transitive-scan.json) | `211,642` `.lean` files and `38,069,145` lines at `0a7d702` | `0` real `admit`, `sorry`, or `axiom` in `OAI/` |
| [OpenAI 456/456 exhaustive audit](data/openai-math-456-complete-audit.json) | `456/456` ComparatorChallenges primary statement-fidelity ledger | Paired with `76` unique blind Claude pairs |
| [Live Lean 4.34.1 and NanoDa 0.4.19 log](data/openai-math-real-nanoda-results.json) | `39/39` built `PASS` (`41` attempted, `2` `600s` timeouts, up to `199,697` LOC) | `19/35` small/med post-adj. non-faithful, `NavierStokesVelocity` sorry dead, and `4/4` Dec-12 flagships passed |
| [December-12 flagships dual-kernel receipt](data/openai-math-dec12-flagships-nanoda-receipt.json) | `4` Dec-12 flagships with `14` theorems plus `F382-2 Price.Global` `leanchecker --fresh` | All `4` originally disabled NanoDa; standard axioms only |
| [GPT-6.2 Astra v2.0 adjudication](data/adjudication-astra-monument.json) | 4 live-source rulings, `T1`–`T4` regrade, and `R1`–`R4` boundaries | Extends v1.0 `tiebreaker-3rd-family.json` |
| [DeepMind Figure 1](figures/fig1_deepmind_6strata_and_verified.png) | 6 complete strata and 40 blind `Verified` audits at 300 DPI | Visually inspected via PNG review |
| [OpenAI Figure 2](figures/fig2_openai_456_and_nanoda.png) | `38.07M`-line distribution, `456/456` split, and live NanoDa passes | Visually inspected via PNG review |
| [Cross-Family Figure 3](figures/fig3_cross_family_audit_matrix.png) | All blind cross-family cohorts and 80-pair DeepMind matrix | Visually inspected via PNG review |

#### Full AI Assistance Disclosure

This independent research audit was directed by **Antoine Olivier**, Independent Researcher, ORCID `0009-0009-9710-3682`, under strict cross-family separation:

- **Gemini 4 Neon:** Built deterministic fetchers, static scanners, and all 13 offline Python witness scripts totaling `168` witnesses. Executed primary-pass audits across 6 complete DeepMind strata and all `456/456` OpenAI challenges.
- **Anthropic Claude Opus 5.5 and Fable 5.2:** Executed strictly blind cross-family audits restricted to raw arXiv LaTeX and pinned Lean snapshots. Covered `80` unique DeepMind strict-refute pairs, `40` unflagged `Verified` papers, and `76` unique OpenAI pairs including the shuffled 30-challenge batch.
- **OpenAI GPT-6.2 Astra via Antinuous:** Executed two rounds of live-source third-family adjudication and hostile methodological review against pinned GitHub commits `704d409`, `0a7d702`, and `mathlib4@d13f23b7`.
- **Deterministic and kernel verification:** All `168` mathematical witnesses, census totals, agreement scores, and SHA-256 receipts replay offline without AI calls via `reproduce.py`. Thirty-nine built OpenAI challenges up to `199,697` lines out of `41` attempted, plus `F382-2 Price.Global` via `leanchecker --fresh`, were verified locally under Lean 4.34.1 and Rust `nanoda_bin 0.4.19`.
