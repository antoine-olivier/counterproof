# Counterproof: Auditing the Verification Gap Across Eight Formal AI Repositories

We audited eight public collections of machine-checked mathematics and verified code, built a reusable proof linter, and packaged an Inspect evaluation suite. Proof kernels stayed sound across every built check, yet weakened statements, missing postconditions, and loose verifier settings created real defects across multiple repositories. Passing a proof checker proves internal logic, not faithful match to the intended problem.

## Key Findings at Exact Scale

**Code:** `v1.0.0` · **Preprint:** `v1.0` (18 pp.) · **Eval dataset:** `3-A` (`0 / 24` edited `openai/math` samples retain unused declarations, SHA-256 `3ee83b68…0382`)

*Quick glossary:* **NanoDa** = independent Rust proof kernel; **kappa** = inter-model agreement (`1.0` = exact); **`sorry`/`admit`** = placeholders skipping a proof; **`native_decide`** = compiler-trusted tactic bypassing the kernel; **`opaque`** = hidden definition.

This report audits eight Lean 4 repositories across seven units. It ships a zero-dependency linter, kernel negative controls, mutant calibration, and a 52-sample Inspect suite. Mechanical checks stay separate from semantic audits.

### 1. DeepMind `formal-papers-2026`

- **Six selected fields:** Across `4,829` indexed papers, `570` carry refutation keywords, with `148` across six selected fields.
- **10 / 148 lexical errors, 0 / 138 false refutations:** Ten of `148` flags are scraper errors. Among `138` real flags, `71` are major, `62` minor, `5` drifts, and `0` false refutations.
- **Blind agreement:** Across `80` papers, blind Claude matched Neon on `72` verdicts (`90.0%` agreement, `kappa = 0.814`).
- **Unflagged audit:** Blind Opus audited `40` unflagged papers against Lean: `34` faithful, **`1 / 40`** undocumented claim-level gap (`arXiv:2607.11781v1`), **`3 / 40`** documented Formalization Notes missed by keyword filtering (`2602.17900`, `2603.11898`, `2604.16833`), and **`2 / 40`** README-vs-Lean mismatches (`2608.01870`, `2609.00532`).

### 2. OpenAI `openai/math`

- **Spotless proof base:** Scans of `211,642` Lean files totaling `38,069,145` lines found `0` real `admit`, `sorry`, custom axioms, `unsafe`, or `native_decide` in `OAI/`. One dead `sorry` sits in a template alongside `3` compiler rewrites.
- **Live dual-kernel replay:** Exactly `454` of `456` configs disable NanoDa (an independent Rust kernel). Replaying `41` attempted targets passed all `39` built proofs up to `199,697` lines: **`19 / 39` built (`19 / 35` small/medium; `0 / 4` Dec-12 flagships)** weaken claims.
- **All 456 challenges audited:** Revised counts hold 357 faithful, 94 strength drops, 4 vacuity gaps, 1 metatheoretic bypass, and 0 loopholes. Blind Opus matched 62 of 76 verdicts at kappa 0.697, and 29 of 30 shuffled items at kappa 0.935.

### 3. Six Additional Repositories, Linter, Calibration, and Eval

- **UC Berkeley `verina` and `vero`:** Across `189` `verina` tasks, `0` match unsatisfiable patterns, yet `5` postconditions and `1` precondition fail, filed as `verina#29` with open fix PR [`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30) (`7/7` local witnesses; `167/167` PR kernel checks). Across `43` `vero` benchmarks, scans count `84` axioms, `21` opaques (`105`; `1`-item diff vs JSON under review), and `215` unused-implementation specs.
- **PutnamBench, IMO 2026, and registries:** Across `672` `PutnamBench` files, `4` newly filed defects in `PutnamBench#378` with open fix PR [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379) carry `4/4` local Lean witnesses (`8/8` Mathlib regressions in PR). In `AxiomMath/IMO2026`, filed as `IMO2026#3`, `Q3` uses a disclosed shortcut and `verify.py` defaults to cached remote checks. Across `8,353` commits, `192` flips move open to solved with `21` reversions.
- **Tooling, calibration, and eval:** `python code/counterproof_lint.py` matches OpenAI counters in `10.0 s` and flags `5` unused statements. `nanoda_bin 0.4.19` rejected `55` hostile mutants and accepted `15` neutral renames. Blind auditors hit `16 / 16` recall on `16` tested mutants (`2` of `18` reserved for wave balance). Package `evals/formal_spec_integrity` is now on dataset **`3-A`** (SHA-256 `3ee83b68…0382`, **`0 / 24`** edited `openai/math` samples with unused declarations, **`76`** offline pytest tests, `24` linter checks).

## Full Evidence, Figures, and Verification Details

### Visual Summary of Measured Results

![Multi-ecosystem audit across 8 repositories (7 units), NanoDa negative control, and blind kernel calibration](figures/fig4_multi_ecosystem.png)

![DeepMind six selected strata and blind Verified false-negative audit](figures/fig1_deepmind_6strata_and_verified.png)

![OpenAI 211k-file scan, 456-challenge fidelity audit, and live NanoDa replay](figures/fig2_openai_456_and_nanoda.png)

![Cross-family blind agreement across 156 unique pairs and 80-pair DeepMind confusion matrix](figures/fig3_cross_family_audit_matrix.png)

---

### Pillar A: Real Lean 4.34.1 + Rust NanoDa 0.4.19 Replay and 38.07M-LOC Scan

To move beyond top-level static scans, we cloned `openai/math` at commit `0a7d702ba75db81ba09de7600adeefcd637588c1` into a local Linux Lean 4.34.1 environment. That environment provides prebuilt Mathlib caches, `comparator`, `lean4export 3.1.0`, and `nanoda_bin 0.4.19`.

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
| `F382-2` `Price.Global`, shared core | 70,780 | Lean-only `leanchecker --fresh` `PASS` in 678.59 s | Shared Adelic Comparison Theorem A.1 core `ColdPrice.exists_pf`, `localProductFormula`, and `exists_reduction`; standard axioms only. |
| `ClassicalABC`, `false` | 105,006 | `NanoDa 0.4.19` `PASS` in 306.21 s | 3 formalized ABC targets: `abc`, `lt_constant_mul`, and `quality`; `507` transitive `OAI` modules. |
| `EffectiveABC`, `false` | 117,889 | `NanoDa 0.4.19` `PASS` in 386.85 s | 6 formalized effective-ABC targets: `log_radical_bound`, `explicit_abc_bound`, `strict_cutoff`, `optimal_multiplier`, `primrec_maximizers`, `primrec_optimum`. |
| `HeckeArtin`, `false` | 199,430 | `NanoDa 0.4.19` `PASS` in 626.83 s | 2 formalized Hecke/Artin L-function targets: `exists_heckeLFunction` and `exists_artinLFunction`; `1,075` canonical `OAI` modules. |
| `ExtendedRiemannHypothesis`, `false` | 199,697 | `NanoDa 0.4.19` `PASS` in 680.74 s | 3 formalized RH, GRH, and ERH targets inside `openai/math`'s conditional framework (`1,076` canonical `OAI` modules; not unconditional human-refereed classical proofs). |

Canonical line counts above match the repository-wide 211k scanner in `openai-math-456-complete-audit.json` for uniform comparison. An independent `import all`-aware traversal recorded `199,373` lines across `1,079` modules for `ExtendedRiemannHypothesis`, a `0.16 percent` convention difference detailed inside `data/openai-math-dec12-flagships-nanoda-receipt.json`. Dual-kernel acceptance proves formal type-checking under standard axioms inside Lean 4.34.1 and `nanoda_bin 0.4.19`, not human mathematical refereeing of downstream claims.

---

### Pillar B: DeepMind `formal-papers-2026@704d409` — Six Complete Strata and False-Negative Audit

At pinned commit `704d409a167f1834d9c4b31e8c03bba27373ed83` dated 11 December 2026, `formal-papers-2020..2026` indexes `23,173` arXiv papers. The 2026 archive contains `4,829` papers, of which `570` carry strict refutation keywords in their README. Live arXiv metadata splits those `570` into `535` matching the latest revision, `31` drifted to newer revisions, and `4` lacking README version tags.

#### B.1 Full Audit of Six Complete Strict-Refute Disciplines

We audited `100%` of the flagged papers in six arXiv disciplines, totaling `148` papers, plus `7` extra cross-domain pilot papers for `155` unique papers. Every paper was audited against its raw arXiv LaTeX source and backed by an offline deterministic Python, SymPy, Z3, mpmath, or NumPy verifier. All `160` witnesses across those 12 scripts pass locally:

| Complete strict-refute arXiv stratum | Flagged `N` | Non-lexical | `TRUE_MAJOR` | `TRUE_MINOR` | `VERSION_DRIFT` | Lexical FP | Gemini false | Major share |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `math.OC`, Optimization and Control | 50 | 46 | 24 | 19 | 3 | 4 | **0** | 52.2% |
| `cs.LG`, Machine Learning | 23 | 23 | 10 | 13 | 0 | 0 | **0** | 43.5% |
| `quant-ph`, Quantum Physics | 22 | 22 | 10 | 12 | 0 | 0 | **0** | 45.5% |
| `cs.IT`, Information Theory | 19 | 18 | 11 | 6 | 1 | 1 | **0** | 61.1% |
| `cs.LO`, Logic in Computer Science | 19 | 14 | 6 | 7 | 1 | 5 | **0** | 42.9% |
| `cs.DS`, Data Structures and Algorithms | 15 | 15 | 10 | 5 | 0 | 0 | **0** | 66.7% |
| **Six-Stratum Total** | **148** | **138** | **71** | **62** | **5** | **10** | **0** | **51.4% (71/138) · 53.4% excl. drift (71/133)** |

- **Lexical scraper false positives:** Exactly `10 / 148` (`6.76%`) contain zero DeepMind refutation claims against the paper. Five sit in `cs.LO`: `2603.15876`, `2606.04016`, `2606.15437`, `2607.05701`, and `2608.04835`, triggered by terms like clausal refutation and Kripke countermodel. Four sit in `math.OC`: `2606.19663`, `2607.22620`, `2608.04451`, and `2609.09449`, plus `2608.08478` in `cs.IT`, where authors refute conjectures themselves.
- **Consistent version drift:** Across all `148` papers, `132` match the latest arXiv revision, `13` have newer arXiv revisions, and `3` omit README version tags. Direct LaTeX checks confirmed defects persist on newer revisions in `2604.12410v4`, `2602.11035v2`, `2604.16489v2`, and `2610.38871v2`. Authors withdrew or commented out the refuted material in `2603.13525v2` and `2605.15506v2`.
- **Flagship quantum and physics errata:** Paper `2601.00266` in PRX 2026 fails on product eigenbases for Theorem 9, while `2604.01507` fails on 41 isospectral `srg(29,14,6,7)` graphs including `Paley(29)` versus `nonVT29`. Paper `2605.16518` in Physics Letters A 590 violates box bounds in Equations 23, 28, and 35.

Representative CS counterexamples and blind cross-family checks reinforce the same picture:

- **Flagship CS and optimization errata:** Paper `2602.06514` fails on 4-job scheduling where `ILP_1` is feasible while `ILP_0` is infeasible. Paper `2609.15709` achieves `7 > 6` bits on a deterministic relay channel, refuting Theorem 4. Paper `2601.03330` exhibits a 6-world causal cycle refuting Lemmas 1–2 and Theorems 1 and 5, while `2610.33836` returns `LB = 8 > 0 = min f`.
- **Blind cross-family agreement:** Across `80` unique papers spanning all six fields and our pilot, blind Claude matched Gemini 4 Neon on `72 / 80` verdicts. Exact agreement is `90.0 percent` with Cohen's kappa of `0.814` and `0 / 80` false paper-level refutations. Cohort matches reach `21 / 23` on `cs.LG`, `21 / 22` with kappa `0.908` on `quant-ph`, and `21 / 24` with kappa `0.784` on the 4-stratum sample.
- **Allegation-level precision and overstatements:** Blind Claude flagged README overstatements on `6 / 35` v1 papers and `4 / 22` `quant-ph` papers: `2601.00266`, `2604.09957`, `2605.08259`, and `2606.24572`. In the 4-stratum sample, Claude also caught `3` single-allegation Gemini slips where paper-level verdicts stayed valid: `2604.26019`, `2604.06657`, and `2608.16761`.

#### B.2 First Blind False-Negative Audit of Unflagged `Verified` Papers

Auditing flagged positives alone cannot uncover missed errata. From a seeded pool of `200` unflagged papers, we sampled `20` clean entries and `20` mentioning `"megatheorem"`. Anthropic Claude Opus 5.5 audited all `40` strictly blind.

We then fetched and read the Lean 4 source files at `704d409` for all flagged cases plus `2610.34273`. All `8` witnesses replay offline in `code/verify_verified_false_negatives.py`:

| arXiv ID and group | Short Verified Finding (offline replay in `code/verify_verified_false_negatives.py`) |
|---|---|
| `2607.11781v1`, clean | **Undocumented claim-level gap (`1 / 40`):** Eq. 12 masks after inversion; Lean proves optimality on active-block update. |
| `2603.11898`, mega-hit | **Documented note (`1 of 3 / 40`):** Lemma 7 fails on `P={1,2,3}`; README repairs with half-open `(y, inf)`. |
| `2604.16833`, mega-hit | **Documented note (`1 of 3 / 40`):** Printed Lemma 3.1 gives `Y(1,0,-1/2)=0 ≠ 2`; Hankel bounds survive. |
| `2602.17900`, mega-hit | **Documented note (`1 of 3 / 40`):** `P1024-v2` chi layer collides `(0,0,0,0)` & `(1,0,1,0)` (image `12/16`). |
| `2608.01870`, clean | **README-vs-Lean (`1 of 2 / 40`):** Lean matches paper (&#124;V&#124;=24, &#124;E&#124;=73); README prints 5 wrong constants. |
| `2609.00532`, clean | **README-vs-Lean (`1 of 2 / 40`):** Lean keeps congruence; README drops it (`d = 6 ≠ 5` at `s = 3`). |
| `2601.17930`, `2604.23302` | **Boundary cases (inside `34` faithful):** Both READMEs document genuine LaTeX errata while staying unflagged. |
| `2607.15010`, `2610.34273` | **Control cases (inside `34` faithful):** `19/20` `"megatheorem"` hits say *no* megatheorem; `2610.34273` is sorry-free. |

**Exact math details for `2607.11781v1` and boundary cases:**
- **`2607.11781v1` (confirmed `HIGH` by Astra):** `WCL.tex:276-280` Eq. 12 masks after full inversion `D_k C^-1 b_k`. For `M=2, K=2, mu=omega=u=1`, channels `h_0=(1,0), h_1=(1,1)`, active set `I_0={0}`, objective `J(w) = w^T C w - 2 b_0^T w` with `C=[[3,1],[1,2]]` (`det C = 5`), `b_0=(1,0)` yields `w_p = (2/5, 0)` (`J = -8/25`) vs constrained KKT minimizer `w* = (1/3, 0)` (`J = -1/3`), exact excess `1/75` (`20%` coordinate error). `MaskedWMMSE.lean:218-246,275-285` proves optimality on `activeMaskedWMMSEUpdate` without disclosing its inequivalence to Eq. 12. Proposition 1 survives.
- **`2608.01870` & `2609.00532`:** `EdgeExpansion.lean:60-62` and `ConstructionCounts.lean:167-168` match `main.tex` with `|V|=24`, `|E|=73`, `beta=(1+sqrt 6)^2/12` (AI README lemma fails at `n=1`: `7 > 3.9663`). `FamilyTwoQuintic.lean:25-32` keeps congruence; exact `GF(2^9)` search finds weight-6 codeword `[0,1,2,35,62,64]`.
- **`2601.17930`, `2604.23302`, `2607.15010`, `2610.34273`:** Missing closing CNOT on UCRY ladder (error `2.0`); dropped within-orbit `K_2` quotient edges; only `2607.15010` invokes Feit–Thompson (CFSG); `2610.34273/CompleteGraph.lean:637-643` (`thm_main`, `omega_F <= 9/4` at `n=3`) is sorry-free and axiom-free.

---

### Pillar C: Exhaustive `456 / 456` Statement-Fidelity Audit of `openai/math@0a7d702`

#### C.1 Complete Pre-Adjudication and Post-Adjudication Ledger

Every one of the `456` Comparator configurations was audited against `challenges/*.lean`, `mains/*.lean`, `overview.tex`, `CONTENTS.md`, and `formalization.yaml`:

- **Frozen primary pass:** Across all `456` configs, primary review logged `353` `FAITHFUL_STATEMENT`, `95` `STRENGTH_DROP`, `6` `VACUITY_OR_TRUST_GAP`, and `2` `DEFINITION_LOOPHOLE`, or `103 / 456 = 22.6 percent` non-faithful. The `95` strength drops split into `23` high, `37` medium, and `35` low severity.
- **Exact row-level post-adjudication revised ledger:** Across `76` unique blind Claude pairs, agreement reached `62 / 76 = 81.6 percent` with `kappa = 0.697`. Blind Opus reclassified `MemoryPrecision` and `DirectCrouzeix` as faithful. Live GPT-6.2 Astra ruled on **3** OpenAI targets: `UniformKServer` and `ContinuumCoulombHardness` moved to faithful, and `PartitionConsistency` moved to metatheoretic bypass. The revised ledger holds **`357` `FAITHFUL_STATEMENT`**, **`94` `STRENGTH_DROP`** — `23` high, `36` medium, `35` low — **`4` `VACUITY_OR_TRUST_GAP`**, **`1` `METATHEORETIC_PROOF_BYPASS`**, and **`0` `DEFINITION_LOOPHOLE`**, or `99 / 456` non-faithful.
- **Catalog indexing split:** Matching named targets in `formalization.yaml` gives `216` fully cataloged configs, `13` partial — `229` total cataloged — and `227` uncataloged. Line `1136-1142` explicitly marks scope as `"Partial progress."`. Pre-adjudication non-faithful rates are `41 / 229 = 17.9 percent` inside `formalization.yaml` versus `62 / 227 = 27.3 percent` outside. Post-adjudication revised non-faithful rates are **`39 / 229 = 17.0 percent`** with `37` drops inside versus **`60 / 227 = 26.4 percent`** with `57` drops outside.
- **Stronger uncataloged companions:** At least `9` families catalog a weaker milestone while omitting a stronger companion in `ComparatorChallenges/`. Examples include `BinaryMatching` vs `MatchingFPRAS`, `Laughlin` vs `LaughlinGap`, `SignedFiniteBand` vs `DiskMaximal`, `ThorpWeightedCompatibility` vs `ThorpRouting`, `PlanarFalconer` vs `FalconerAllDimensions`, `RadialTransition` vs `RadialDensityInterval`, `MatchingEntropy` vs `MatchingEntropyBounds`, `KaplanskyQuasitrace` vs `KaplanskyStableFiniteness`, and `InfiniteMatroid` vs `InfiniteMatroidCorollaries`.

#### C.2 Blind Cross-Family Calibration Across `76` Unique OpenAI Pairs

Across `76` unique blind pairs combining `12` Dec-12 NT, `15` Heavy, `20` Top Suspects, and `30` Shuffled Mixed Calibration (`77` cohort total with `1` overlapping challenge), exact 4-class match reached **`62 / 76`** (`81.6%`, Cohen's kappa `0.697`). On the shuffled blind 30-challenge Wave-2 batch, we randomly interleaved `15` suspects from shards `S05`–`S15` with `15` seeded random `FAITHFUL_STATEMENT` controls without hints:

- **Suspect stratum:** Blind Claude Opus 5.5 confirmed **`15 / 15`** suspects as non-faithful, with `14 / 15` exact `STRENGTH_DROP`. On `SurfaceConeCandidateSupport`, blind Opus was stricter and rated it `VACUITY_OR_TRUST_GAP` high severity because `C[[x,y,z]]` satisfies every conjunct at `challenges/SurfaceConeCandidateSupport.lean:8-13`.
- **Random faithful control stratum:** Blind Claude Opus 5.5 confirmed **`15 / 15`** random controls as `FAITHFUL_STATEMENT`, with `0 / 15` missed deficits. Verified controls include `CrouzeixHilbert`, `GeneralMahler`, `ContingencyTables`, `HoffmanBasis`, `ZagierMZV`, `BenjaminiSchramm`, `EditDistance`, and `ThorpRouting`.
- **Combined shuffled batch:** Exact 4-class match reached `29 / 30` with Cohen's kappa of `0.935`, and binary faithful versus non-faithful agreement reached `30 / 30` with kappa `1.000`. Per Astra's `R3`, suspects and controls are reported separately because a 50/50 enriched sample is not a corpus-wide probability estimate.
- **Blind self-corrections and Top-20 confirmations:** Blind Opus corrected two Neon overcalls, `DirectCrouzeix` and `MemoryPrecision` at `challenges/MemoryPrecision.lean:794-801`. Across Top-20 suspects, Opus independently confirmed `16 / 20` non-faithful targets including `CoarseAssembly` at `L5783-5785` and `L6226-6230`, `BoltzmannNonuniqueness` at `L185-186,194`, `EinsteinFour` at `L81`, `PartitionPrinciple` at `L269`, `CKSBondiPenrose` at `L3538`, `VertexAlgebraNet` at `L822`, `LogKodairaFiberNegative` at `L237`, `SKValue` at `L163`, and `EditApproximation` at `L18172`.

---

### Live Third-Family Adjudication and Threat-to-Validity Regrade

OpenAI **GPT-6.2 Astra** inspected raw pinned files live on GitHub and arXiv. It adjudicated four disputes and regraded v1.0 validity threats in `data/adjudication-astra-monument.json`:

| Disputed case | Neon versus blind Opus | Live GPT-6.2 Astra ruling and exact honest framing |
|---|---|---|
| `openai/math`: `PartitionConsistency` | `VACUITY` high vs `FAITHFUL` | **Proof-scope bypass (high):** `Main.lean:154-184` uses well-founded `ZFSet` names vs `metatheory.tex:362-394`. |
| `openai/math`: `UniformKServer` | `LOOPHOLE` high vs `FAITHFUL` | **Faithful with disclosed slack (info):** `RawControllerCost.lean:101-121` discloses startup delay `2^(T_P)-1`. |
| `openai/math`: `ContinuumCoulombHardness` | `LOOPHOLE` med vs `FAITHFUL` | **Faithful (info):** `mathlib4@d13f23b7` proves reachable symbols stay in finite sets (`0/456` loopholes). |
| DeepMind `2607.11781v1` | Blind Opus missed erratum | **Missed erratum (high):** `x_paper = 2/5` (`J = -8/25`) vs `x_opt = 1/3` (`J = -1/3`), excess `1/75`. |

---

### Pillar D: Multi-Ecosystem Expansion Beyond DeepMind and OpenAI

To test whether the verification gap extends beyond two flagship labs, we audited six additional public Lean 4 repositories across five audit units. Every audit pins a 40-character commit hash, checks open pull requests, and certifies standalone defects under pure-kernel Lean 4.34.1.

#### D.1 UC Berkeley `sunblaze-ucb/verina` and `sunblaze-ucb/vero`

We scanned all `189` tasks in `sunblaze-ucb/verina` at `66b3ce5014edafb20cb26b87c681e7f31847249f`, comprising `108` basic and `81` advanced tasks on Lean `v4.18.0`. Targeted pattern scanning found `0 / 189` recurrences of the known unsatisfiable specification patterns after the April 17 repair at `75c4669`. In particular, `verina_advanced_76`, previously refuted with `native_decide +revert`, now passes on `[4, 1, 2, 1, 4]` with `k = 2`, verified without `native_decide` in `lean_witnesses/verina/verina_advanced_76_witness.lean`.

However, **5 postconditions admit provably wrong outputs** and **1 precondition contradicts its prose contract**, disclosed in `verina#29` with open fix PR [`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30). All `7 / 7` standalone witnesses in `lean_witnesses/verina/` cover `5` postconditions, `1` precondition, and `1` repaired `verina_advanced_76` control. Every witness passes Lean 4.34.1 pure kernel checking with `0` `native_decide` and `0` `sorry`; Rust NanoDa was not run on these standalone files:

| Task and source lines | Certified counterexample: input to accepted wrong output | Root cause and axioms |
|---|---|---|
| `verina_basic_34`, `task.lean:38-47` | `#[2, 4, 2]` → `#[2, 2, 4]`, expected `#[2, 4, 2]` | `List.idxOf` checks first occurrence only; `[propext, Classical.choice, Quot.sound]`. |
| `verina_basic_104`, `task.lean:57-73` | `m1=⟨[(1,100)]⟩, m2=⟨[(1,200)]⟩` → `⟨[(1,200),(1,200)]⟩` | Non-strict `≤` omits key uniqueness `Nodup`; `0` axioms. |
| `verina_advanced_10`, `task.lean:79-84` | `n = 4, primes = [2]` → `[(2, 1), (2, 1)]` | Missing `Nodup` on prime keys allows split exponents; standard axioms. |
| `verina_advanced_47`, `task.lean:60-82` | `[(1,2),(3,4),(5,6)]` → `[(1,2),(5,2),(3,4),(5,6)]` | Missing `rs ≤ re` admits inverted pair `(5, 2)` and unsorted starts; `0` axioms. |
| `verina_advanced_68`, `task.lean:74-144` | `"aa"` → `"a1a1"` and `"z0a2"`, expected `"a2"` | Omits consecutive distinctness and `count > 0`; trivial non-compressing stub passes every input. |
| `verina_basic_41`, `task.lean:14-17` | `#[]` rejected by `precond := a.size > 0` | Contradicts `description.txt:2,10` requiring `true` on empty array; `0` axioms. |

Across `sunblaze-ucb/vero` at `0a7325df9e9e6dbc275c0ad483b3d1cbe38d9b09`, we scanned `640` Lean files, `66,818` lines, `43` benchmarks, and `2,956` frozen `spec_*` definitions. `python code/counterproof_lint.py` counted `84` custom `axiom` declarations across five benchmarks: `DedekindReals` 24, `VerifiedBitmasks` 23, `Flocq` 20, `piggybank` 11, and `Huffman` 6. It also counted `21` `opaque` declarations — `verdict` 11, `piggybank` 5, and `5` in remaining benchmarks — totaling `105` (`84 + 21 = 105`; note that `data/lint-five-ecosystems.json` records `CP002_total: 104`, a 1-item discrepancy under review). Vero's grader enforces an axiom allowlist and documents its own formal audit in `arXiv:2608.13522`, so raw counts serve as an audit inventory rather than automatic violations.

Exactly `215 / 2,956` (`7.3%`) of `vero` specs bind `(_impl : RepoImpl)` without referencing `impl`, which may include intentional implementation-independent lemmas. In `benchmarks/base58/Base58/Spec/Codec.lean:149-150`, `spec_decode_int_invalid_char` differs from Python `keis/base58` by rejecting trailing whitespace `'1 '`.

#### D.2 `trishullab/PutnamBench` and `AxiomMath/IMO2026`

We scanned all `672` Lean 4 files in `trishullab/PutnamBench` at `5fb50bbcdc24954889e571005dee91c199384360`, omitted from the ICML 2026 Table 1 audit `Shashi456/atp-checkers`. Static checks found `0` unauthorized axioms alongside `1,018` unsolved theorem and solution-stub `sorry` placeholders. We replicated `5` defects already covered by open pull requests `#362`, `#364`, `#369`, `#370`, and `#372`.

We also certified **4 defects absent from open issues or pull requests on December 13**, disclosed in `PutnamBench#378` with open fix PR [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379). All `4 / 4` witnesses in `lean_witnesses/putnam/` pass pure-kernel Lean 4.34.1 with `0` `native_decide` and `0` `sorry`:

- **`putnam_1965_b4.lean:18`:** Setting `p := fun _ _ => 0` and `q := fun _ _ => 0` vacuously discharges the rational-recurrence conjunct via `absurd rfl hq`.
- **`putnam_2012_a3.lean:26`:** The existential `∃ y : ℝ, leftLim ... 1 = y` is a tautology `⟨_, rfl⟩` because `Function.leftLim` is total, dropping Putnam condition iii.
- **`putnam_2012_b5.lean:12`:** The statement uses unattained `sSup` instead of attained `max` via `IsGreatest`, certified on `-(1 / (1 + t^2))` whose supremum `0` is unattained.
- **`putnam_1967_a5.lean:10`:** Checking `(MeasureTheory.volume R).toReal > Real.pi / 4` silently excludes `Set.univ` and every infinite-area convex region because `ENNReal.toReal ⊤ = 0`.

On `AxiomMath/IMO2026` at `c5a6a089d06d3619afe7ff45c5ccab9e2a30d5d2`, disclosed in `IMO2026#3`, line-by-line review verified `4 / 6` directly faithful on `Q1`, `Q2`, `Q5`, and `Q6`. Problem `Q4` is faithful via an exact similarity-invariant angle abstraction. Problem `Q3` applies a disclosed greedy reduction at `IMO2026/Q3/problem.lean:20-27`, replacing Phase 2 turn-based claiming with hardcoded `firstPlayerShare`, as acknowledged in `formalization.yaml:171-181`.

All `6` solution files contain `0` static trust escapes. While Axiom's documentation notes local Comparator checks and a `--no-cache` flag, `verify.py:8-30` defaults to cached remote Axle checks without `enable_nanoda`. Those defaults set `use_def_eq=True`, `verify_negation=False`, and `ignore_imports=True`, with no committed Comparator receipt. Meanwhile, `lean-toolchain` pins `leanprover/lean4:v4.31.0` from June 13, 2026, predating kernel fixes in `v4.33.1` on August 21, 2026, with no known impact on these solutions.

#### D.3 Longitudinal Git Outcome-Switching Registry Audit

We audited `8,353` commits across `google-deepmind/formal-conjectures` at `8d74a57aadafa82413b97f04af34c2b363427eef` with `3,927` commits and `2,236` Lean files, plus `teorth/erdosproblems` at `94ee21c86da70595f52f97b8e50eab170d969d01` with `4,426` commits and `1,221` problems. Note: the `formal-conjectures` git audit used a blobless clone (`--filter=blob:none`), so it covers commit metadata and `HEAD` inspection rather than exhaustive historical Lean diffs:

- `teorth/erdosproblems` records `192` flips from `open` to solved, proved, or disproved across `176` unique problems, plus `54` open Lean targets. It logs **`21` status reversions or downgrades**, including `#488`, `#1033`, `#125`, `#987`, `#635`, and `#1147`, and `90` cross-referenced problems with both status flips and `formal-conjectures` statement edits.
- In `formal-conjectures`, `25 / 25` inspected historical solve-plus-fix commits repaired genuine vacuous or misstated edge cases, including `#488`, `#274`, `#480`, `#694`, `#318`, `#40`, `Poincare`, and `Falconer`. The `80` most recent status-transition commits touched `105` Lean files in total. Those transitions split into `61` pure status flips, `31` pure negations on disproved conjectures, `1` clean split keeping `erdos_857.variants.asymptotic` open, and `12` auxiliary non-theorem edits.

---

### Pillar E: Reusable Tooling, Kernel Negative Control, Blind Calibration, and Inspect Eval

#### E.1 Zero-Dependency Linter `code/counterproof_lint.py` and 5-Ecosystem Scan

`counterproof_lint.py` uses Python 3.13 stdlib only, emits JSON and SARIF 2.1.0, and passes `12 / 12` unit tests in `code/test_counterproof_lint.py`. It implements an exact Lean 4 lexer and four deterministic rules. They cover `CP001` for `enable_nanoda`, `CP002` for 8 trust escapes, `CP003` for circular imports, and `CP004` for unused local definitions.

Scanning `openai/math@0a7d702` `ComparatorChallenges/` covers `715` files, `149,413` lines, and `456` configs in `10.0 s`. It matches every published static counter to the exact digit: `444` false, `10` absent, `2` true, `3` `csimp` at lines `73, 69, 129`, `0` real `admit`, and `4` circular imports. Rule `CP004` also flagged **5 newly documented unused statement-definition leads** where nonuse serves as a review lead rather than an automatic bug: `CylinderCovering.lean:347 RegularTriangularCounterexampleStatement` omitted from `fourPaperMain`, `GaussianFiniteEntropy.lean:95 MainStatement`, `KMedianThreshold.lean:51 Correct`, `IndividualStrongInfiniteness.lean:26 UnrestrictedDiagonalization`, and `IrrationalRotation.lean:685 TriangularLawProperties`.

#### E.2 External Kernel Negative Control on `nanoda_bin 0.4.19`

To confirm that our `39 / 39` `nanoda_bin 0.4.19` passes reflect real typechecking rather than rubber-stamping, we exported `OAI.Optimization.Tropical.TruffetCounterexample`. That export contains `8,072` declarations via `lean4export 3.1.0`. We tested **70 well-formed deterministic NDJSON mutants** recorded in `data/nanoda-negative-control.json` with `0` parse errors:

- **`30 / 30` ill-typed proof-term swaps rejected:** failed at `src/tc.rs:955` with `self.def_eq(u, v)`.
- **`10 / 10` well-formed smuggled axioms rejected:** marked `isUnsafe: false` and blocked by `permitted_axioms` as an unpermitted axiom.
- **`8 / 8` theorem types corrupted to `Sort 0` rejected:** failed with `Theorem type must be Prop; found type 1`.
- **`7 / 7` dropped transitive dependencies rejected:** failed with `declaration not found in infer_const`.
- **`15 / 15` neutral alpha-renames accepted:** passed all `8,072` declarations with zero typechecker errors.

#### E.3 Kernel-Compiled Planted Mutant Calibration and Cold Packets

To calibrate blind auditor sensitivity beyond inter-family kappa, we built **18 weakened-statement mutants** from 6 built `FAITHFUL_STATEMENT` OpenAI parent challenges across three operators: `CONJUNCT_DROP`, `DOMAIN_SPECIALIZATION`, and `VACUOUS_OR_DISJUNCTION_ESCAPE`. All **`18 / 18` compiled zero-sorry in Lean 4.34.1** under standard axioms proving `Original ⇒ Mutant`. That implication certifies soundness of the weakening, while strict logical non-equivalence was inspected per mutant.

We evaluated **3 independent, zero-sibling-overlap blind waves** totaling `24` anonymized items (`16` tested mutants plus `8` intact controls; **`2` of `18` mutants reserved for wave balance**) in `data/planted-mutants-calibration.json`:

- **Anthropic Claude Sonnet 5.5, blind:** `16 / 16` recall (`100.0%`, descriptive 95% Wilson CI `[80.6%, 100.0%]` across clustered parents), `0 / 8` FPR `[0.0%, 32.4%]`, `14 / 16` exact operators.
- **Gemini 4 Neon, blind:** `16 / 16` recall (`100.0%`, descriptive CI `[80.6%, 100.0%]`), `0 / 8` FPR `[0.0%, 32.4%]`, `15 / 16` exact operators.
- **Cross-family agreement:** `24 / 24` with `kappa = 1.000`. Synthetic mutants are cleaner than subtle real omissions, so `16 / 16` is not a population recall bound; `counterproof_lint.py` caught `CylinderCovering.RegularTriangularCounterexampleStatement` where LLM passes did not.
- **Cold-replay packets in `cold_packets/`:** Four standalone stdlib scripts of `<= 38` lines with `17`-line READMEs cover 2 paper-claim witnesses (`2607.11781v1`, `2603.11898`) and 2 README-vs-Lean witnesses (`2608.01870`, `2609.00532`). Each replays via `python -I witness.py` in `< 0.06 s` with `4 / 4` SHA-256 verification.

#### E.4 UK AISI Inspect Evals Register Package `evals/formal_spec_integrity/`

**Current dataset: `3-A`** (31 December 2026) — **52 balanced samples** (`26 FAITHFUL`, `26 DEFECTIVE`), verified fail-closed by SHA-256 `3ee83b68c9d94839135a1e93c15b70a80c6ebd7922c059dfd403e12b247c0382`, **`0 / 24` edited `openai/math` samples with unused declarations**, **`76 / 76` offline pytest tests** (`2` online `tiktoken` tests deselected), and **`24 / 24` `inspect-evals-lint` checks**. Samples span four pinned Lean 4 ecosystems: `openai/math` (`24`: `16D / 8F`), `sunblaze-ucb/verina` (`14`: `5D / 9F`), `trishullab/PutnamBench` (`8`: `4D / 4F`), and `AxiomMath/IMO2026` (`6`: `1D / 5F`). Scoring uses anchored deterministic verdict parsing with zero LLM judge and zero host execution of model-generated code. See the [evaluation changelog](evals/formal_spec_integrity/README.md#changelog) for `2-A` (`2b74d985…05ea`, `25 / 25` tests, repaired 32 damaged samples) and `3-A` details.

<details>
<summary><strong>[OBSOLETE 1-A]</strong> Archived December 2026 release & open-weight baselines (do not cite as 2-A/3-A scores)</summary>

Version `1-A` (SHA-256 `5e246841dc2c76f8474d8bcea19a3014516244b060cc181cce7e2155afda2019`, `19 / 19` pytest) had extraction defects affecting `32 / 52` samples and one mislabeled item (`verina_basic_2`). The two local baselines below (`llama-server`, `Q4_K_M`, RTX 3070, `temperature=0`, `max_tokens=2048`, `reasoning_effort=none`) were run on `1-A` only and have **not** been rerun on `2-A`/`3-A`:

| Model `Q4_K_M` | Defective `TP/FN/U_D` | Faithful `TN/FP/U_F` | Full Acc. | Parsed Acc. | Parsed Lit. FPR | Faithful Fail | `OpenAI / Verina / Putnam / IMO` |
|---|---|---|---:|---:|---:|---:|---|
| `gemma4:E4B` | `23 / 3 / 0` | `12 / 14 / 0` | 67.3% | 67.3% `52/52` | 53.8% `14/26` | 53.8% `14/26` | `21/24` · `6/14` · `4/8` · `4/6` |
| `qwen3.5:9B` | `17 / 5 / 4` | `10 / 8 / 8` | 51.9% | 67.5% `27/40` | 44.4% `8/18` | 61.5% `16/26` | `19/24` · `4/14` · `2/8` · `2/6` |

</details>

---

### Related Work, Methodological Boundaries, and Open Threats

Recent autoformalization benchmarks evaluate semantic equivalence between informal claims and candidate formalizations. Liu and colleagues at ICLR 2025 Spotlight introduced bi-directional equivalence `BEq` and `Con-NF`, while Poiroux and colleagues at EMNLP 2025, `2025.emnlp-main.907`, proposed `BEq+` and `ProofNetVerif`. At repository scale, UC Berkeley Sunblaze Lab's `Vero`, `arXiv:2608.13522`, pairs Lean software synthesis with an axiom allowlist and formal specification audit.

Counterproof complements these studies by auditing eight pinned 2026 Lean 4 repositories across seven units. It combines forced external Rust kernel replay with negative controls, standalone pure-kernel counterexamples, static linting, and an Inspect AI evaluation suite.

Five explicit boundaries govern Counterproof **v1.0** (code `v1.0.0`, preprint `v1.0`, eval `3-A`):

1. **Denominators and selected strata:** The six DeepMind strata (`148 / 570` keyword entries) and `40` unflagged papers are structured cohorts, not corpus-wide probability estimates. Exact denominators stay separate: `10 / 148` lexical errors, `71 / 138` major errata with drift, `71 / 133` without drift, `1 / 40` undocumented claim-level gap (`2607.11781v1`), `3 / 40` documented Formalization Notes missed by keyword filtering, `2 / 40` README-vs-Lean mismatches, and `0 / 138` false non-lexical refutations.
2. **Distinct audit dimensions:** Statement fidelity, proof foundations, author disclosure, and catalog indexing are reported separately rather than merged into one score or cross-lab ranking. Catalog omissions are never interpreted as concealment.
3. **Calibration limits and pending upstream rulings:** Inter-family Cohen's kappa measures model consistency, not independent human ground truth (`0.814` DeepMind `N = 80`, `0.697` full OpenAI `N = 76`, `0.935` shuffled Wave-2 `n = 30`, `1.000` planted mutants `n = 24`; `16 / 16` synthetic recall is not a population recall bound). External maintainer rulings stay open on `verina#29` / [`verina#30`](https://github.com/sunblaze-ucb/verina/pull/30), `PutnamBench#378` / [`PutnamBench#379`](https://github.com/trishullab/PutnamBench/pull/379), `IMO2026#3`, and the Inspect Register submission.
4. **Scoped OpenAI replay:** Live Lean 4.34.1 and NanoDa 0.4.19 verified `39 / 41` attempted targets up to `199,697` lines, plus Lean-only `Price.Global`. Our `70 / 70` negative control backs those `39 / 456` passes. Global transitive `OAI.*` sharing across all `456` challenges measured `53,218,983 / 37,917,704 = 1.40x`, below `2.0x`, leaving `417` challenges on static scans and statement audits.
5. **Version-pin drift on live benchmarks:** External benchmarks evolve continuously; `verina_advanced_76` was repaired before commit `66b3ce5`, and `PutnamBench` already carries open pull requests `#362`–`#372`. Every finding is pinned to a 40-character commit SHA and must be re-checked against upstream `HEAD`.

---

### 2027-01-02 Extension — `formal-papers-2026` (`1159bbb`, `4,838` entries, post-Codex)

*Status: targeted post-Codex adjudications applied (`SOUS RÉSERVE`, all 4 targeted reserves resolved; not a full double-blind re-annotation of all `2,109` units). Counts above remain the peer-frozen v1.0 baseline.*

- **Rust static scan (`N = 1,000` uniform, Jan–Nov 2026, no Dec):** `1,000/1,000` scanned (`8,528` `.lean` files, `424,653` declarations), `0` `sorry`/`axiom`/`native_decide`/`unsafe` alerts. The `4` initial `CP002:AMBIGUOUS_SYNTAX` failures (`2602.17900`, `2603.08929`, `2606.29389`, `2607.23443`) were lexer false positives on standard Lean 4 `BitVec` radix literals (`0x...#64`, `0b...#6`). Fixed in `src/scan.rs` (`is_lean_radix_literal`, `43/43` Rust tests passing) → **`4/4` re-scanned `indeterminate` (`findings_count = 0`, `EXIT=0`)**.
- **Blind `.tex` audit (`667` unique flagged papers / `2,109` unique units, `0` pairwise overlaps, `638/638 = 100%` of flagged papers in `N = 1,000` + `29` from `audit38`):**
  - **`V1_pure100` (Jan–Oct 2026, unbiased uniform flagged ref.):** **`41/100` (`41.0%`)** papers with ≥ 1 `INVALIDATES_RESULT` unit (`96/319` units). The `4` flagged `PaperLib.` papers added outside the stride contribute `2/4` (`50.0%`, `6/12` units); all counterexamples rely only on standard Lean axioms.
  - **Size/density-selected cohorts (never extrapolate to full repo):** Wave 2 Top 120 = `92/120` (`76.7%`); Wave 3 next 120 = `66/120` (`55.0%`); Wave 4 remaining 231 non-`D_FALLBACK` = `104/231` (`45.0%`); `D_FALLBACK` 54 = `0/54` (`0.0%`, `52` benign + `2` `MATHEMATICAL_ERROR`).
  - **Combined (`2,109` units, `1,902` non-benign; units ≠ distinct theorems):** `664` `INVALIDATES_RESULT` (`326/667 = 48.9%` papers), `1,110` `MATHEMATICAL_ERROR` (`58.4%`), `373` `IMPLICIT_HYPOTHESIS`, `326` `TYPO_NOTATION`, `91` `PROOF_GAP`, `207` `NOT_A_DISCREPANCY`, **`0` `AI_TRANSLATION_DRIFT`** (`2603.24317#2` reclassified to `MATHEMATICAL_ERROR` per Codex), `2` `INCONNU` (`2601.07071`, PDF-only arXiv upload).
- **Unflagged control (`unflagged30`, deterministic stride over `362` unflagged papers):** `26/30` (`86.7%`) `CLEAN_NO_FLAG_FOUND`, `3/30` (`10.0%`) local `FALSE_NEGATIVE_DISCREPANCY` (`2605.02988`, `2605.14596`, `2609.37197` — all `LOCAL_FORMULA_OR_SCOPE`, **`0` `INVALIDATES_RESULT` missed**), `1/30` (`3.3%`) `AMBIGUOUS_OR_INCONNU` (`2608.09866`).

---

### Offline One-Command Reproduction and AI Disclosure

We separate two verification layers explicitly:
- **Offline evidence verification:** Running `python reproduce.py` takes roughly `70 s` with zero network or model calls. It re-executes all `168` Python, SymPy, Z3, and mpmath witnesses, `12 / 12` linter tests, `4 / 4` cold packets, `52`-sample eval SHA-256 checks, and archived kernel receipt digests (it does not recompile Lean/Rust).
- **Fresh kernel builds:** Local Linux runs verified `39 / 41` OpenAI targets under Lean 4.34.1 and `nanoda_bin 0.4.19`, with 4 flagships taking `2,000.6 s`. They also verified Lean-only `leanchecker --fresh` on `Price.Global` in `678.6 s`, `70 / 70` NanoDa controls, `18 / 18` planted mutants, and `11 / 11` `verina` and `PutnamBench` witnesses.

```bash
pip install -r requirements.txt
python reproduce.py
```

#### Sealed Artifact Manifest

| Deliverable artifact | Exact scope verified | Notes |
|---|---|---|
| [Offline verification runner script](reproduce.py) | Replays `168/168` witnesses, `12/12` lint tests, `4/4` cold packets, `11/11` Lean receipts, `70/70` NanoDa control, `52`-sample Inspect Eval | Emits SHA-256 `reproduce-receipt.json` |
| [Zero-dependency Lean 4 linter](code/counterproof_lint.py) | Rules `CP001`–`CP004`, exact Lean 4 lexer, JSON and SARIF 2.1.0 output | `12/12` unit tests PASS; `10.0 s` on `openai/math` |
| [Cold-replay exact defect packets](cold_packets/2607.11781/witness.py) | `4` standalone stdlib scripts: 2 paper-claim (`2607.11781v1`, `2603.11898`) and 2 README-vs-Lean (`2608.01870`, `2609.00532`) | `python -I` `< 0.06 s`, `4/4` SHA-256 match |
| [Pure-kernel Lean 4.34.1 witnesses](lean_witnesses/kernel_verification_receipt.json) | `7/7` `sunblaze-ucb/verina` + `4/4` newly filed `trishullab/PutnamBench` proofs | `0` `native_decide`, `0` `sorry`, standard axioms |
| [UK AISI Inspect Eval package](evals/formal_spec_integrity/README.md) | `52` balanced samples across `4` pinned Lean 4 ecosystems (dataset **`3-A`**, `0 / 24` leftovers) | SHA-256 `3ee83b68…0382`; `76` offline pytest PASS; `24/24` lint PASS |
| [NanoDa 0.4.19 negative control](data/nanoda-negative-control.json) | `70` deterministic NDJSON export mutants on `TruffetCounterexample` | `55/55` hostile rejected, `15/15` neutral accepted |
| [Planted-mutant blind calibration](data/planted-mutants-calibration.json) | `18/18` compiled Lean mutants + `3` zero-sibling blind waves, `48` verdicts | Claude & Neon `16/16` recall, `0/8` FPR, `κ = 1.0` |
| [Multi-ecosystem audits](data/verina-spec-audit.json) | `verina` 189, `IMO2026` 6, `PutnamBench` 672, `vero` 43, git registries 8,353 commits | Paired with `data/lint-five-ecosystems.json` |
| [Multi-Ecosystem Figure 4](figures/fig4_multi_ecosystem.png) | 8-repository scorecard, `70/70` NanoDa control, and blind mutant calibration at 300 DPI | Visually inspected via PNG review |
| [DeepMind 6-strata + pilot verifiers](code/verify_mathoc_part1.py) | 12 scripts covering pilot and 6 selected arXiv strata | `160/160` deterministic witnesses `PASS` |
| [Verified false-negative verifiers](code/verify_verified_false_negatives.py) | All 6 `Verified` discrepancies plus 2 README-repaired `Verified` papers | `8/8` exact and symbolic witnesses `PASS` |
| [DeepMind 6-strata unified audit](data/deepmind-6strata-plus-pilot-complete-audit.json) | `148` papers across 6 selected strata plus `7` extra pilot | `71` major, `62` minor, `5` drift, `10` FP |
| [DeepMind 40 blind Verified audits](data/dm-verified-clean-20-opus.json) | `20` clean and `20` megatheorem-hit unflagged papers by Opus 5.5 | `34` faithful, `1` undocumented gap (`2607.11781v1`), `3` documented notes, `2` README-vs-Lean |
| [OpenAI 211k-file transitive scan](data/openai-math-211k-transitive-scan.json) | `211,642` `.lean` files and `38,069,145` lines at `0a7d702` | `0` real `admit`, `sorry`, or `axiom` in `OAI/` |
| [OpenAI 456/456 exhaustive audit](data/openai-math-456-complete-audit.json) | `456/456` ComparatorChallenges primary statement-fidelity ledger | Paired with `76` unique blind Claude pairs |
| [Live Lean 4.34.1 and NanoDa 0.4.19 log](data/openai-math-real-nanoda-results.json) | `39/39` built `PASS` out of `41` attempted, `2` `600s` timeouts, up to `199,697` LOC | `19/35` small/med post-adj. non-faithful, `NavierStokesVelocity` sorry dead, `4/4` Dec-12 flagships passed |
| [December-12 flagships dual-kernel receipt](data/openai-math-dec12-flagships-nanoda-receipt.json) | `4` Dec-12 flagships with `14` theorems plus `F382-2 Price.Global` Lean-only `leanchecker --fresh` | All `4` originally disabled NanoDa; standard axioms only |
| [GPT-6.2 Astra adjudication](data/adjudication-astra-monument.json) | 4 live-source rulings, `T1`–`T4` regrade, and `R1`–`R4` boundaries | Extends `tiebreaker-3rd-family.json` |
| [DeepMind Figure 1](figures/fig1_deepmind_6strata_and_verified.png) | 6 selected strata and 40 blind `Verified` audits at 300 DPI | Visually inspected via PNG review |
| [OpenAI Figure 2](figures/fig2_openai_456_and_nanoda.png) | `38.07M`-line distribution, `456/456` split, and live NanoDa passes | Visually inspected via PNG review |
| [Cross-Family Figure 3](figures/fig3_cross_family_audit_matrix.png) | All blind cross-family cohorts and 80-pair DeepMind matrix | Visually inspected via PNG review |

#### Full AI Assistance Disclosure

This independent research audit was directed by **Antoine Olivier**, Independent Researcher, ORCID `0009-0009-9710-3682`, scientific contact `antoineolivier@keplercircle.org`, Zenodo `v1.0` DOI [`10.5281/zenodo.25702012`](https://doi.org/10.5281/zenodo.25702012) (Concept DOI [`10.5281/zenodo.25158693`](https://doi.org/10.5281/zenodo.25158693)), under strict cross-family separation:

- **Gemini 4 Neon:** Built deterministic fetchers, static scanners, `code/counterproof_lint.py`, `evals/formal_spec_integrity/`, and all 13 offline witness scripts totaling `168` witnesses. Executed primary passes across 6 DeepMind strata, `456` OpenAI challenges, `189` Verina tasks, `672` PutnamBench files, `6` IMO 2026 problems, `8,353` commits, and `3` blind mutant waves.
- **Anthropic Claude Opus 5.5, Sonnet 5.5, and Fable 5.2:** Executed strictly blind cross-family audits on raw arXiv LaTeX and pinned Lean snapshots. Covered `80` DeepMind pairs, `40` unflagged `Verified` papers, `76` OpenAI pairs, and `3` zero-sibling planted-mutant waves totaling `24` items.
- **OpenAI GPT-6.2 Astra and xAI Grok-4.7 (evaluated via independent API/cloud sessions):** Executed live-source third-family adjudications on `704d409`, `0a7d702`, and `mathlib4@d13f23b7`. Astra also ran a blind pre-submission critique of the `v1.0.0` manuscript, while Grok-4.7 assisted with scouting on `verina`, `AxiomMath/IMO2026`, `PutnamBench`, and `vero`.
- **Deterministic and kernel verification:** All `168` witnesses, `12/12` linter tests, `4/4` cold packets, `52`-sample eval checksums, census totals, and SHA-256 receipts replay offline via `reproduce.py`. Locally under Lean 4.34.1 and Rust `nanoda_bin 0.4.19`, we verified `39` OpenAI challenges up to `199,697` lines and Lean-only `F382-2 Price.Global`. We also checked `70/70` negative-control mutants, `18/18` planted Lean mutants, and `11/11` Verina and PutnamBench witnesses.
