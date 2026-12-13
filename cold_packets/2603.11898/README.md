# Cold-Replay Witness — arXiv:2603.11898 (Lemma 7, `obs:shallow`)

## Summary
In arXiv:2603.11898, load-bearing Lemma 7 (`obs:shallow`) states that for *any* `x, y`, the closed lifted quadrant `(-inf, x] x [y, +inf) x (-inf, i]` contains at most `i * phi` points. On `P = {1, 2, 3}` with one color (`t = 1`, `phi = 1`, `i = 1`), the literal claim fails both for `x > y` (`3 > 1`) and on the closed diagonal `x = y` (`2 > 1`).

## Exact Source Anchors
- Manuscript (`arXiv:2603.11898`, `main.tex:810-815`): Lemma 7 (`obs:shallow`), stated for arbitrary `x, y` with closed `[y, +inf)`.
- Formalization (`google-deepmind/formal-papers-2026@704d409`): `arxiv/2603.11898/README.md:75` repairs Lemma 7 with `x <= y` and half-open `(y, +inf)` while leaving the paper unflagged.

## Exact Witness & Reproduction
Run offline with Python 3 standard library only (zero external packages, `< 1 s`):

```bash
python -I witness.py
```

Expected verified values: literal closed count `3 > 1` at `(3, 1)` and `2 > 1` at `(2, 2)`; repaired half-open count `1 <= 1` at `(2, 2)`. Verify stdout SHA-256 (LF) against `expected.sha256`.
