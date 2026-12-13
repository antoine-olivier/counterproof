# Cold-Replay Witness — arXiv:2608.01870 (README Constant Hallucination)

## Summary
For arXiv:2608.01870, both the manuscript and the Lean formalization match (`|V_1| = 24`, `|E_1| = 73`, `beta = (1 + sqrt(6))^2 / 12`), whereas the AI-generated README prints 5 altered constants (including `beta = ((1 + sqrt(6))/6)^2`, `|V_1| = 12`, `|E_1| = 26`). At `n = 1`, the README's own stated lemma `sum_r A_{r,r} <= 12^n beta^n` is strictly false: `7 > (7 + 2*sqrt(6))/3 ≈ 3.9663` (exact rational proof `196/9 > 8/3`). The paper itself is unaffected.

## Exact Source Anchors
- Manuscript (`arXiv:2608.01870`, `main.tex:615,622,689,770,897,907-909`): exact vertex/edge counts, cut size, `beta`, and Hellinger affinity.
- Formalization (`google-deepmind/formal-papers-2026@704d409`): `EdgeExpansion.lean:60-62` and `ConstructionCounts.lean:167-168` match `main.tex`; `arxiv/2608.01870/README.md` contradicts both.

## Exact Witness & Reproduction
Run offline with Python 3 standard library only (zero external packages, `< 1 s`):

```bash
python -I witness.py
```

Expected verified values: `sum(A_rr) = 7 > 3.9663` (`196/9 > 8/3`), true `12*beta ≈ 11.8990`, and `(|V|, |E|) = (24, 73)` vs README `(12, 26)`. Verify stdout SHA-256 (LF) against `expected.sha256`.
