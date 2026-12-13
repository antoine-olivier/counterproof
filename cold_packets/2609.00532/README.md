# Cold-Replay Witness — arXiv:2609.00532 (README Theorem 17 Omission)

## Summary
In arXiv:2609.00532, Theorem 17 gives parameters `[n, n - 6s, 5]` for `C_(2,n,5,1)` (`n = 2^{2s} + 2^s + 1`, `s >= 3`) under the congruence condition `s ≡ 2, 4 (mod 6)` or `(5 | s and 15 ∤ s)`. Both the manuscript and Lean retain this condition, whereas the AI-generated README omits it and claims `d = 5` unconditionally for `s >= 3`. Exact `GF(2^9)` search at `s = 3` (`n = 73`) proves `d = 6 != 5` (matching Remark 19). The paper itself is unaffected.

## Exact Source Anchors
- Manuscript (`arXiv:2609.00532`, `Solutions_...BCH_Codes.tex:1366-1381`): Theorem 17 congruence hypothesis; `:1392-1400` Remark 19 (`n = 73`, `d = 6`).
- Formalization (`google-deepmind/formal-papers-2026@704d409`): `FamilyTwoQuintic.lean:25-32` retains the congruence condition; `arxiv/2609.00532/README.md` drops it.

## Exact Witness & Reproduction
Run offline with Python 3 standard library only (zero external packages, `< 1 s`):

```bash
python -I witness.py
```

Expected verified values: `0` codewords of weight `<= 5`, explicit weight-6 codeword `[0, 1, 2, 35, 62, 64]` with zero syndromes, proving `d = 6 != 5`. Verify stdout SHA-256 (LF) against `expected.sha256`.
