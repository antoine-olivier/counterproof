# Cold-Replay Witness — arXiv:2607.11781v1 (Masked WMMSE Eq. 12)

## Summary
In arXiv:2607.11781v1, Eq. (12) masks the beamforming vector *after* inverting the full matrix `C` (`w_k = D_k C^{-1} b_k`), whereas the constrained WMMSE KKT minimizer solves on the active sub-block (`w_k = embed((C_{I,I})^{-1} b_{k,I})`). For overlapping visibility regions, the two vectors differ and Eq. (12) is strictly suboptimal. Proposition 1 (pairwise disjoint, mutually invisible sets) is unaffected.

## Exact Source Anchors
- Manuscript (`arXiv:2607.11781v1`, `WCL.tex:276-280`): Eq. (12) post-inversion masking; `WCL.tex:362-366` active-block complexity claim.
- Formalization (`google-deepmind/formal-papers-2026@704d409`): `arxiv/2607.11781/Papers/arxiv_2607_11781/MaskedWMMSE.lean:218-246` (support lemma on Eq. 12) vs `:275-285,307-319,342-350,586-596` (KKT optimality on `activeMaskedWMMSEUpdate`); `README.md:34-44` omits their inequivalence.

## Exact Witness & Reproduction
Run offline with Python 3 standard library only (zero external packages, `< 1 s`):

```bash
python -I witness.py
```

Expected verified values (`fractions.Fraction`): `w_paper = (2/5, 0)` vs `w_opt = (1/3, 0)` (20% active-coordinate error), `J_paper = -8/25 > -1/3 = J_opt` (excess `1/75`). Verify stdout SHA-256 (LF) against `expected.sha256`.
