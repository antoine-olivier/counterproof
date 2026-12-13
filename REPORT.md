# Counterproof: Auditing the Verification Gap in Formal AI

We audited seven public collections of machine-checked mathematics and verified code, built a reusable proof linter, and packaged an Inspect evaluation suite. Proof kernels stayed sound across every built check, yet weakened statements, missing postconditions, and loose verifier settings created real defects across multiple repositories. Passing a proof checker proves internal logic, not faithful match to the intended problem.

## Key Findings at Exact Scale

This v3.0.0 release extends our audit across seven repositories. It adds a zero-dependency linter with SARIF alert output, kernel negative controls, mutant calibration, and a 52-sample Inspect AI evaluation suite. Mechanical checks stay separate from semantic audits.

### 1. DeepMind `formal-papers-2026`

- **Six complete fields:** Across 4829 indexed papers, 570 carry strict refutation keywords, with 148 across six complete fields.
- **Zero false flags:** Ten of 148 flags are scraper errors. Among 138 real flags, 71 are major, 62 minor, 5 drifts, and 0 false refutations.
- **Blind agreement:** Across 80 papers, blind Claude matched Gemini 4 Neon on 72 verdicts, giving 90.0 percent agreement and kappa 0.814.
- **Unflagged audit:** Blind Opus 5.5 audited 40 unflagged papers against Lean, a formal proof checker. Thirty-four are faithful, 4 hide missed errata including `2607.11781`, and 2 carry README errors.

### 2. OpenAI `openai/math`

- **Spotless proof base:** Scans of 211,642 Lean files totaling 38069145 lines found 0 real `admit`, `sorry`, custom axioms, `unsafe`, or `native_decide`, and 3 compiler rewrites.
- **Live dual-kernel replay:** Exactly 454 of 456 configs disable NanoDa, an independent Rust proof checker. Replaying 41 challenges passed all 39 built proofs up to 199,697 lines, yet 19 of 35 small-to-medium proofs weaken claims.
- **All 456 challenges audited:** Revised counts hold 357 faithful, 93 strength drops, 5 vacuity gaps, 1 metatheoretic bypass, and 0 loopholes. On 30 shuffled blind items, Opus 5.5 scored 29 of 30 with kappa 0.935.

### 3. Five Additional Ecosystems, Linter, Calibration, and Eval

- **UC Berkeley `verina` and `vero`:** Across 189 `verina` tasks, 0 remain unsatisfiable, yet 5 postconditions accept wrong outputs and 1 precondition fails its contract. All 7 pure-kernel Lean 4.34.1 witnesses pass. Across 43 `vero` benchmarks, scans count 84 axioms, 21 opaques, and 215 unused-implementation specs.
- **PutnamBench, IMO 2026, and git registries:** Across 672 `PutnamBench` files, 4 unfiled defects carry pure-kernel Lean proofs. In `AxiomMath/IMO2026`, Q3 uses a greedy shortcut and `verify.py` queries cached cloud verdicts. Across 8,353 registry commits, 192 flips move open to solved with 21 reversions.
- **Tooling, calibration, and eval:** `counterproof_lint.py` matches OpenAI counters in 10.0 seconds and caught 5 unused statements. `nanoda_bin 0.4.19` rejected 55 of 55 hostile mutants and accepted 15 of 15 neutral renames. On 18 compiled mutants, blind Claude and Neon hit 16 of 16 recall and 0 of 8 false positives. `evals/formal_spec_integrity` passes 19 of 19 pytest and 24 of 24 official linter checks.

## Full Evidence, Figures, and Verification Details

### Visual Summary of Measured Results

![Multi-ecosystem audit across 7 repositories, NanoDa negative control, and blind kernel calibration](figures/fig4_multi_ecosystem.png)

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

---

### Pillar D: Multi-Ecosystem Expansion Beyond DeepMind and OpenAI — v3.0.0

To test whether the verification gap extends beyond two flagship labs, we audited five additional public Lean 4 ecosystems. Every audit pins an exact 40-character commit, avoids open pull-request duplicates, and certifies defects under pure-kernel Lean 4.34.1.

#### D.1 UC Berkeley `sunblaze-ucb/verina` at `66b3ce5` and `vero` at `0a7325d`

We scanned all `189` tasks in `sunblaze-ucb/verina`, comprising `108` basic and `81` advanced tasks on Lean `v4.18.0`. After the April 17 repair at `75c4669`, `0 / 189` tasks remain unsatisfiable. In particular, `verina_advanced_76`, previously refuted with `native_decide +revert`, now passes on `[4, 1, 2, 1, 4]` with `k = 2`. We verified that repair without `native_decide` in `lean_witnesses/verina/verina_advanced_76_witness.lean`.

However, **5 postconditions still admit provably wrong outputs** and **1 precondition contradicts its prose contract**. All `7 / 7` standalone witnesses in `lean_witnesses/verina/` pass Lean 4.34.1 pure kernel checking with `0` `native_decide` and `0` `sorry`:

| Task and source lines | Certified counterexample: input to accepted wrong output | Root cause and axioms |
|---|---|---|
| `verina_basic_34`, `task.lean:38-47` | `#[2, 4, 2]` → `#[2, 2, 4]`, expected `#[2, 4, 2]` | `List.idxOf` checks first occurrence only; `[propext, Classical.choice, Quot.sound]`. |
| `verina_basic_104`, `task.lean:57-73` | `m1=⟨[(1,100)]⟩, m2=⟨[(1,200)]⟩` → `⟨[(1,200),(1,200)]⟩` | Non-strict `≤` omits key uniqueness `Nodup`; `0` axioms. |
| `verina_advanced_10`, `task.lean:79-84` | `n = 4, primes = [2]` → `[(2, 1), (2, 1)]` | Missing `Nodup` on prime keys allows split exponents; standard axioms. |
| `verina_advanced_47`, `task.lean:60-82` | `[(1,2),(3,4),(5,6)]` → `[(1,2),(5,2),(3,4),(5,6)]` | Missing `rs ≤ re` admits inverted pair `(5, 2)` and unsorted starts; `0` axioms. |
| `verina_advanced_68`, `task.lean:74-144` | `"aa"` → `"a1a1"` and `"z0a2"`, expected `"a2"` | Omits consecutive distinctness and `count > 0`; trivial non-compressing stub passes every input. |
| `verina_basic_41`, `task.lean:14-17` | `#[]` rejected by `precond := a.size > 0` | Contradicts `description.txt:2,10` requiring `true` on empty array; `[propext]`. |

Across `sunblaze-ucb/vero`, covering `640` Lean files, `66,818` lines, `43` benchmarks, and `2,956` frozen `spec_*` definitions, `counterproof-lint` counted `84` `axiom` and `21` `opaque` declarations. They cluster in six benchmarks: `DedekindReals` at 24, `VerifiedBitmasks` at 23, `Flocq` at 20, `piggybank` at 11 axioms and 5 opaques, `Huffman` at 6, and `verdict` at 11 opaques.

Exactly `215 / 2,956`, or `7.3 percent`, of `vero` specs take `_impl` without referencing `impl`. Examples include `137 / 191` lemmas in `Arithmetic` and `30 / 119` helper lemmas in `verdict`. In `benchmarks/base58/Base58/Spec/Codec.lean:149-150`, `spec_decode_int_invalid_char` strictly narrows Python `keis/base58` by rejecting trailing whitespace `'1 '`.

#### D.2 `trishullab/PutnamBench` at `5fb50bb` and `AxiomMath/IMO2026` at `c5a6a08`

We scanned all `672` Lean 4 files in `trishullab/PutnamBench`, omitted from the ICML 2026 Table 1 audit `Shashi456/atp-checkers`. Static checks found `0` unauthorized axioms or escapes outside `1,018` standard `sorry` placeholders. We replicated `5` defects already covered by open pull requests `#362`, `#364`, `#369`, `#370`, and `#372`. We also certified **4 unfiled defects** in `lean_witnesses/putnam/`, all `4 / 4` pure-kernel Lean 4.34.1 PASS with `0` `native_decide` and `0` `sorry`:

- **`putnam_1965_b4.lean:18`:** Setting `p := fun _ _ => 0` and `q := fun _ _ => 0` vacuously discharges the rational-recurrence conjunct via `absurd rfl hq`.
- **`putnam_2012_a3.lean:26`:** The existential `∃ y : ℝ, leftLim ... 1 = y` is a tautology `⟨_, rfl⟩` because `Function.leftLim` is total, dropping Putnam condition iii.
- **`putnam_2012_b5.lean:12`:** The statement uses unattained `sSup` instead of attained `max` via `IsGreatest`, certified on `-(1 / (1 + t^2))` whose supremum `0` is unattained.
- **`putnam_1967_a5.lean:10`:** Checking `(MeasureTheory.volume R).toReal > Real.pi / 4` silently excludes `Set.univ` and every infinite-area convex region because `ENNReal.toReal ⊤ = 0`.

On `AxiomMath/IMO2026`, line-by-line review against official IMO 2026 statements verified `4 / 6` faithful on `Q1`, `Q2`, `Q5`, and `Q6`. Problem `Q4` uses an exact similarity-invariant angle abstraction. Problem `Q3` applies a moderate specification shortcut at `IMO2026/Q3/problem.lean:20-27`, replacing Phase 2 turn-based claiming with hardcoded greedy `firstPlayerShare`, as acknowledged in `formalization.yaml:171-181`.

All `6` solution files contain `0` static trust escapes. However, `lean-toolchain` pins `leanprover/lean4:v4.31.0`, predating Lean FRO kernel bug-hunt fixes in `v4.33.1`. In `verify.py:8-30`, the script calls Axiom's remote Axle API with cached responses enabled, `use_def_eq=True`, `verify_negation=False`, `ignore_imports=True`, and no `enable_nanoda`. No local Comparator script or receipt is committed despite `README.md:67`.

#### D.3 Longitudinal Git Outcome-Switching Registry Audit `C1-05`

We audited `8,353` commits across `google-deepmind/formal-conjectures` at `8d74a57a` with `3,927` commits and `2,236` Lean files, plus `teorth/erdosproblems` at `94ee21c8` with `4,426` commits and `1,221` problems:

- `teorth/erdosproblems` records `192` flips from `open` to solved, proved, or disproved across `176` unique problems, plus `54` open Lean targets. It logs **`21` status reversions or downgrades**, including `#488`, `#1033`, `#125`, `#987`, `#635`, and `#1147`, and `90` cross-referenced problems with both status flips and `formal-conjectures` statement edits.
- In `formal-conjectures`, `25 / 25` inspected historical solve-plus-fix commits repaired genuine vacuous or misstated edge cases, including `#488`, `#274`, `#480`, `#694`, `#318`, `#40`, `Poincare`, and `Falconer`. Recent top-80 transitions maintained strong hygiene: `61` pure status flips, `31` pure negations, and `1` clean split keeping `erdos_857.variants.asymptotic` open.

---

### Pillar E: Reusable Tooling, Kernel Negative Control, Blind Calibration, and Inspect Eval

#### E.1 Zero-Dependency Linter `code/counterproof_lint.py` and 5-Ecosystem Scan

`counterproof_lint.py` uses Python 3.13 stdlib only, emits JSON and SARIF 2.1.0, and passes `12 / 12` unit tests in `code/test_counterproof_lint.py`. It implements an exact Lean 4 lexer and four deterministic rules. They cover `CP001` for `enable_nanoda`, `CP002` for 8 trust escapes, `CP003` for circular imports, and `CP004` for unused local definitions.

Scanning `openai/math@0a7d702` `ComparatorChallenges/` covers `715` files, `149,413` lines, and `456` configs in `10.0 s`. It matches every published v2.0.0 counter to the exact digit: `444` false, `10` absent, `2` true, `3` `csimp` at lines `73, 69, 129`, `0` real `admit`, and `4` circular imports. Rule `CP004` also surfaced **5 newly documented unused `Prop` or statement definitions**, notably `CylinderCovering.lean:347 RegularTriangularCounterexampleStatement` omitted from `fourPaperMain` and `GaussianFiniteEntropy.lean:95 MainStatement`.

#### E.2 External Kernel Negative Control `C2-04` on `nanoda_bin 0.4.19`

To confirm that our `39 / 39` `nanoda_bin 0.4.19` passes reflect real typechecking rather than rubber-stamping, we exported `OAI.Optimization.Tropical.TruffetCounterexample`. That export contains `8,072` declarations via `lean4export 3.1.0`. We tested **70 well-formed deterministic NDJSON mutants** recorded in `data/nanoda-negative-control.json` with `0` parse errors:

- **`30 / 30` ill-typed proof-term swaps rejected:** failed at `src/tc.rs:955` with `self.def_eq(u, v)`.
- **`10 / 10` well-formed smuggled axioms rejected:** marked `isUnsafe: false` and blocked by `permitted_axioms` as an unpermitted axiom.
- **`8 / 8` theorem types corrupted to `Sort 0` rejected:** failed with `Theorem type must be Prop; found type 1`.
- **`7 / 7` dropped transitive dependencies rejected:** failed with `declaration not found in infer_const`.
- **`15 / 15` neutral alpha-renames accepted:** passed all `8,072` declarations with zero typechecker errors.

#### E.3 Kernel-Compiled Planted Mutant Calibration `C2-05` and Cold Packets `C2-01`

To calibrate blind auditor recall beyond inter-family kappa under `R3`, we built **18 weakened-statement mutants** from 6 built `FAITHFUL_STATEMENT` OpenAI challenges. We used three operators: `CONJUNCT_DROP`, `DOMAIN_SPECIALIZATION`, and `VACUOUS_OR_DISJUNCTION_ESCAPE`. All **`18 / 18` compiled zero-sorry in Lean 4.34.1** under standard axioms proving `Original ⇒ Mutant`.

We evaluated **3 independent, zero-sibling-overlap blind waves** totaling `24` anonymized items: `16` mutants plus `8` intact controls in `data/planted-mutants-calibration.json`:

- **Anthropic Claude Sonnet 5.5, blind:** `16 / 16` recall at `100.0 percent`, 95% Wilson CI `[80.6%, 100.0%]`, `0 / 8` FPR `[0.0%, 32.4%]`, `14 / 16` exact operators.
- **Gemini 4 Neon, blind:** `16 / 16` recall at `100.0 percent`, CI `[80.6%, 100.0%]`, `0 / 8` FPR `[0.0%, 32.4%]`, `15 / 16` exact operators.
- **Cross-family agreement:** `24 / 24` with `kappa = 1.000`. Synthetic mutants are cleaner than subtle real omissions, so `16 / 16` is an upper bound on recall; `counterproof_lint.py` caught `CylinderCovering.RegularTriangularCounterexampleStatement` where LLM passes did not.
- **Cold-replay packets in `cold_packets/`:** Four exact-arithmetic v2.0.0 defects—`2607.11781`, `2603.11898`, `2608.01870`, and `2609.00532`—live in standalone stdlib scripts of `<= 38` lines with `17`-line READMEs. Each replays via `python -I witness.py` in `< 0.06 s` with `4 / 4` SHA-256 verification.

#### E.4 UK AISI Inspect Evals Register Package `evals/formal_spec_integrity/`

We packaged `formal_spec_integrity` in the official Inspect Evals `single-eval` layout with `pyproject.toml`, `src/formal_spec_integrity/`, `eval.yaml`, `README.md`, and `tests/test_formal_spec_integrity.py`. It bundles **52 balanced, pinned-commit samples**—`26 FAITHFUL` and `26 DEFECTIVE`—verified fail-closed by SHA-256 checksum. Samples span `4` Lean ecosystems: `openai/math` 24, `sunblaze-ucb/verina` 14, `trishullab/PutnamBench` 8, and `AxiomMath/IMO2026` 6.

Scoring uses anchored regex verdict parsing under `IEBP015`, epoch-safe custom metrics under `IEBP014`—`accuracy`, `defect_recall`, `false_positive_rate`, `balanced_accuracy`—zero LLM judge, and zero host code execution under `IESC002`. Local verification passed **`19 / 19` pytest tests**, including E2E `mockllm/model`, and **`24 / 24` official `inspect-evals-lint` checks**.

---

### Methodological Boundaries and Open Threats — v3.0.0

Five explicit boundaries govern v3.0.0:

1. **R1 — Denominators and selected strata:** The six DeepMind strata and 40 unflagged papers are structured cohorts, not corpus-wide probability estimates. Exact denominators stay separate: `10 / 148` lexical flags, `71 / 138` major errata with drift, `71 / 133` without drift, `4 / 40` missed errata, and `0` observed false refutations.
2. **R2 — Distinct audit dimensions:** Statement fidelity, proof foundations, author disclosure, and catalog indexing are reported separately rather than merged into one error score. Catalog omissions are never interpreted as concealment.
3. **R3 — Calibration bounds and external closure `T3`:** Cohen's kappa measures agreement: `0.814` on DeepMind, `0.935` on OpenAI, and `1.000` on planted mutants, where `16 / 16` recall is an upper bound. External human closure `T3` stays `OPEN` until upstream pull requests for `verina`, `PutnamBench`, `IMO2026`, and the Inspect Register receive third-party rulings.
4. **R4 — Scoped OpenAI kernel replay and sharing ceiling:** Live Lean 4.34.1 and NanoDa 0.4.19 verified `39 / 456` built OpenAI challenges up to `199,697` lines plus `F382-2 Price.Global`. Our `70 / 70` negative control backs those passes. Global transitive `OAI.*` sharing across all `456` challenges measured `53,218,983 / 37,917,704 = 1.40x`, below the `2.0x` threshold, leaving `417` challenges on static scans and statement audits.
5. **R5 — Version-pin drift on live benchmarks:** External benchmarks evolve continuously; `verina_advanced_76` was repaired before commit `66b3ce5`, and `PutnamBench` already carries open pull requests `#362`–`#372`. Every finding is pinned to a 40-character commit SHA and must be re-checked against upstream `HEAD`.

---

### Offline One-Command Reproduction and AI Disclosure

Run the entire deterministic verification suite offline with zero network calls and zero model calls in roughly 80 seconds:

```bash
python reproduce.py
```

#### Sealed Artifact Manifest

| Deliverable artifact | Exact scope verified | Notes |
|---|---|---|
| [Offline verification runner script](reproduce.py) | Replays `168/168` witnesses, `12/12` lint tests, `4/4` cold packets, `11/11` Lean receipts, `70/70` NanoDa control, `52`-sample Inspect Eval | Emits SHA-256 `reproduce-receipt.json` |
| [Zero-dependency Lean 4 linter](code/counterproof_lint.py) | Rules `CP001`–`CP004`, exact Lean 4 lexer, JSON and SARIF 2.1.0 output | `12/12` unit tests PASS; `10.0 s` on `openai/math` |
| [Cold-replay exact defect packets](cold_packets/2607.11781/witness.py) | `4` standalone stdlib scripts: `2607.11781`, `2603.11898`, `2608.01870`, `2609.00532` | `python -I` `< 0.06 s`, `4/4` SHA-256 match |
| [Pure-kernel Lean 4.34.1 witnesses](lean_witnesses/kernel_verification_receipt.json) | `7/7` `sunblaze-ucb/verina` + `4/4` unfiled `trishullab/PutnamBench` proofs | `0` `native_decide`, `0` `sorry`, standard axioms |
| [UK AISI Inspect Eval package](evals/formal_spec_integrity/README.md) | `52` balanced samples across `4` pinned Lean 4 ecosystems | `19/19` pytest PASS; `24/24` `inspect-evals-lint` PASS |
| [NanoDa 0.4.19 negative control](data/nanoda-negative-control.json) | `70` deterministic NDJSON export mutants on `TruffetCounterexample` | `55/55` hostile rejected, `15/15` neutral accepted |
| [Planted-mutant blind calibration](data/planted-mutants-calibration.json) | `18/18` compiled Lean mutants + `3` zero-sibling blind waves, `48` verdicts | Claude & Neon `16/16` recall, `0/8` FPR, `κ = 1.0` |
| [Multi-ecosystem v3 audits](data/verina-spec-audit.json) | `verina` 189, `IMO2026` 6, `PutnamBench` 672, `vero` 43, git registries 8,353 commits | Paired with `data/lint-five-ecosystems.json` |
| [Multi-Ecosystem Figure 4](figures/fig4_multi_ecosystem.png) | 7-ecosystem scorecard, `70/70` NanoDa control, and blind mutant calibration at 300 DPI | Visually inspected via PNG review |
| [DeepMind 6-strata + pilot verifiers](code/verify_mathoc_part1.py) | 12 scripts covering pilot and 6 complete arXiv strata | `160/160` deterministic witnesses `PASS` |
| [Verified false-negative verifiers](code/verify_verified_false_negatives.py) | All 6 `Verified` discrepancies plus 2 README-repaired `Verified` papers | `8/8` exact and symbolic witnesses `PASS` |
| [DeepMind 6-strata unified audit](data/deepmind-6strata-plus-pilot-complete-audit.json) | `148` papers across 6 complete strata plus `7` extra pilot | `71` major, `62` minor, `5` drift, `10` FP |
| [DeepMind 40 blind Verified audits](data/dm-verified-clean-20-opus.json) | `20` clean and `20` megatheorem-hit unflagged papers by Opus 5.5 | `34` faithful, `4` missed, `2` README errors |
| [OpenAI 211k-file transitive scan](data/openai-math-211k-transitive-scan.json) | `211,642` `.lean` files and `38,069,145` lines at `0a7d702` | `0` real `admit`, `sorry`, or `axiom` in `OAI/` |
| [OpenAI 456/456 exhaustive audit](data/openai-math-456-complete-audit.json) | `456/456` ComparatorChallenges primary statement-fidelity ledger | Paired with `76` unique blind Claude pairs |
| [Live Lean 4.34.1 and NanoDa 0.4.19 log](data/openai-math-real-nanoda-results.json) | `39/39` built `PASS` out of `41` attempted, `2` `600s` timeouts, up to `199,697` LOC | `19/35` small/med post-adj. non-faithful, `NavierStokesVelocity` sorry dead, `4/4` Dec-12 flagships passed |
| [December-12 flagships dual-kernel receipt](data/openai-math-dec12-flagships-nanoda-receipt.json) | `4` Dec-12 flagships with `14` theorems plus `F382-2 Price.Global` `leanchecker --fresh` | All `4` originally disabled NanoDa; standard axioms only |
| [GPT-6.2 Astra v2.0 adjudication](data/adjudication-astra-monument.json) | 4 live-source rulings, `T1`–`T4` regrade, and `R1`–`R4` boundaries | Extends v1.0 `tiebreaker-3rd-family.json` |
| [DeepMind Figure 1](figures/fig1_deepmind_6strata_and_verified.png) | 6 complete strata and 40 blind `Verified` audits at 300 DPI | Visually inspected via PNG review |
| [OpenAI Figure 2](figures/fig2_openai_456_and_nanoda.png) | `38.07M`-line distribution, `456/456` split, and live NanoDa passes | Visually inspected via PNG review |
| [Cross-Family Figure 3](figures/fig3_cross_family_audit_matrix.png) | All blind cross-family cohorts and 80-pair DeepMind matrix | Visually inspected via PNG review |

#### Full AI Assistance Disclosure

This independent research audit was directed by **Antoine Olivier**, Independent Researcher, ORCID `0009-0009-9710-3682`, under strict cross-family separation:

- **Gemini 4 Neon:** Built deterministic fetchers, static scanners, `counterproof_lint.py`, `evals/formal_spec_integrity/`, and all 13 offline witness scripts totaling `168` witnesses. Executed primary passes across 6 DeepMind strata, `456` OpenAI challenges, `189` Verina tasks, `672` PutnamBench files, `6` IMO 2026 problems, `8,353` commits, and `3` blind mutant waves.
- **Anthropic Claude Opus 5.5, Sonnet 5.5, and Fable 5.2:** Executed strictly blind cross-family audits on raw arXiv LaTeX and pinned Lean snapshots. Covered `80` DeepMind pairs, `40` unflagged `Verified` papers, `76` OpenAI pairs, and `3` zero-sibling planted-mutant waves totaling `24` items.
- **OpenAI GPT-6.2 Astra and xAI Grok-4.7 via Antinuous:** Executed two live-source third-family adjudication and hostile review rounds on `704d409`, `0a7d702`, and `mathlib4@d13f23b7`. Also ran targeted expansion scouting on `verina_basic_34`, `AxiomMath/IMO2026`, `PutnamBench`, and `vero`.
- **Deterministic and kernel verification:** All `168` witnesses, `12/12` linter tests, `4/4` cold packets, `52`-sample eval checksums, census totals, and SHA-256 receipts replay offline via `reproduce.py`. Locally under Lean 4.34.1 and Rust `nanoda_bin 0.4.19`, we verified `39` OpenAI challenges up to `199,697` lines, `F382-2 Price.Global`, `70/70` negative-control mutants, `18/18` planted Lean mutants, and `11/11` Verina and PutnamBench witnesses.
