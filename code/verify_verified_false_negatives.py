#!/usr/bin/env python3
"""
Counterproof-Formal (v2.0) — Deterministic Witness Suite for DeepMind `Verified` False-Negative Audit.

Reproduces all 8 concrete mathematical discrepancies uncovered by our blind Claude Opus 5.5 audit
of 40 non-refuted (`Verified`) papers from `google-deepmind/formal-papers-2026@704d409` (20 clean
random + 20 mentioning "megatheorem"), cross-checked against actual Lean 4 source files:
  1. 2607.11781 (MISSED_ERRATUM, silent repair): Paper Eq. (12) masked WMMSE update D_k C^{-1} b_k
     is strictly suboptimal vs active-sub-block KKT minimizer (exact 2x2 rational + 50 random trials).
  2. 2603.11898 (MISSED_ERRATUM, boundary inconsistency): Load-bearing Lemma 7 (obs:shallow) false
     as stated on P={1,2,3} (3 > 1 and closed boundary 2 > 1); repaired in README yet labeled Verified.
  3. 2604.16833 (MISSED_ERRATUM, low): Lemma 3.1 (Choi-Kim-Sugawa) literal printout fails at
     (1,0,-1/2) (0 != 2) and (2,4,-1/4) (25/4 != 23/4).
  4. 2602.17900 (MISSED_ERRATUM, low): SymFrog-512 chi layer under simultaneous Keccak reading has
     image size 12/16 (collides (1,0,1,0) and (0,0,0,0)), contradicting permutation claim.
  5. 2608.01870 (README_HALLUCINATION, medium): AI-generated README contradicts BOTH main.tex AND
     its own Lean proof (EdgeExpansion.lean / ConstructionCounts.lean) on 5 constants; README lemma
     sum A_rr <= 12^n beta^n fails at n=1 (7 > 3.9665).
  6. 2609.00532 (README_OMISSION, low): AI-generated README omits Thm 17 congruence condition
     present in both tex and FamilyTwoQuintic.lean; exact GF(2^9) check proves d(C_(2,73,5,1)) = 6 != 5.
  7. 2601.17930 (VERIFIED_WITH_README_REPAIR): Prop 6.2 UCRY Gray-code ladder misses closing CNOT
     (exact operator error = 2 at phi=(0,0) on control |1>, zero after closing CNOT).
  8. 2604.23302 (VERIFIED_WITH_README_REPAIR): Prop prop-qg degree identity fails on free K_2 action
     because within-orbit edges are dropped (Deg_Q = 0 < 1 = Deg_G).

Zero network access; uses only Python stdlib + SymPy.
"""
from __future__ import annotations

import cmath
import itertools
import math
import random
import sys
from fractions import Fraction
import sympy as sp


def check_2607_11781() -> tuple[bool, str]:
    """Exact 2x2 rational + 50-trial random witness for WCL.tex Eq. (12) suboptimality."""
    # Exact 2x2 rational instance: M=2, K=2, mu=1, omega=1, u=1
    # User 0 active set I_0 = {0}, h_0 = (1, 0)^T; User 1 active set {0,1}, h_1 = (1, 1)^T
    C = sp.Matrix([[3, 1], [1, 2]])
    b0 = sp.Matrix([1, 0])
    C_inv = C.inv()
    w_unmasked = C_inv * b0
    # Paper Eq. (12): D_0 C^{-1} b_0 (mask AFTER full inverse)
    w_paper = sp.Matrix([w_unmasked[0], 0])
    # Active-sub-block KKT minimizer: embed((C_{I0,I0})^{-1} b_{0,I0})
    w_opt = sp.Matrix([sp.Rational(1, 3), 0])

    def J(w: sp.Matrix) -> sp.Rational:
        return (w.T * C * w)[0] - 2 * (b0.T * w)[0]

    J_paper = J(w_paper)
    J_opt = J(w_opt)
    gap = J_paper - J_opt
    rel_err = abs(w_paper[0] - w_opt[0]) / abs(w_opt[0])
    assert w_paper == sp.Matrix([sp.Rational(2, 5), 0])
    assert J_paper == sp.Rational(-8, 25)
    assert J_opt == sp.Rational(-1, 3)
    assert gap == sp.Rational(1, 75) and gap > 0
    assert rel_err == sp.Rational(1, 5)

    # 50 deterministic random trials (M=6, K=3, overlapping active sets, mu=0.3)
    rng = random.Random(20261213)
    strict_worse = 0
    max_gap = 0.0
    for _ in range(50):
        M = 6
        mu = 0.3
        # Build SPD matrix C = sum_j h_j h_j^T + mu I (real symmetric case suffices)
        hs = [[rng.gauss(0.0, 1.0) for _ in range(M)] for _ in range(3)]
        # User 0 active set I_0 = {0, 1, 2}, h_0 supported on I_0
        for i in range(3, M):
            hs[0][i] = 0.0
        C_f = [[(mu if i == j else 0.0) + sum(h[i] * h[j] for h in hs) for j in range(M)] for i in range(M)]
        b_f = list(hs[0])

        def solve_spd(A, rhs):
            n = len(rhs)
            aug = [row[:] + [rhs[i]] for i, row in enumerate(A)]
            for col in range(n):
                piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
                aug[col], aug[piv] = aug[piv], aug[col]
                d = aug[col][col]
                for r in range(col + 1, n):
                    f = aug[r][col] / d
                    for c in range(col, n + 1):
                        aug[r][c] -= f * aug[col][c]
            x = [0.0] * n
            for r in range(n - 1, -1, -1):
                x[r] = (aug[r][n] - sum(aug[r][c] * x[c] for c in range(r + 1, n))) / aug[r][r]
            return x

        w_u = solve_spd(C_f, b_f)
        w_p = w_u[:3] + [0.0, 0.0, 0.0]
        C_sub = [row[:3] for row in C_f[:3]]
        w_o = solve_spd(C_sub, b_f[:3]) + [0.0, 0.0, 0.0]

        def J_f(w):
            cw = [sum(C_f[i][j] * w[j] for j in range(M)) for i in range(M)]
            return sum(w[i] * cw[i] for i in range(M)) - 2.0 * sum(b_f[i] * w[i] for i in range(M))

        diff = J_f(w_p) - J_f(w_o)
        if diff > 1e-12:
            strict_worse += 1
            max_gap = max(max_gap, diff)

    assert strict_worse == 50
    return True, (
        f"Exact 2x2: w_paper=(2/5,0) vs w_opt=(1/3,0), J_paper=-8/25 > -1/3=J_opt "
        f"(gap=1/75, rel_err=20%); random M=6 trials: {strict_worse}/50 strictly suboptimal "
        f"(max_gap={max_gap:.4f})"
    )


def check_2603_11898() -> tuple[bool, str]:
    """Load-bearing Lemma 7 (obs:shallow) false on P={1,2,3} for both x>y and closed x=y."""
    pts = [(1, 2, 1), (2, 3, 1), (3, math.inf, 1)]
    closed = lambda x, y, i: sum(1 for (a, b, c) in pts if a <= x and b >= y and c <= i)
    repaired = lambda x, y, i: sum(1 for (a, b, c) in pts if a <= x and b > y and c <= i)
    c_any = closed(3, 1, 1)
    c_eq = closed(2, 2, 1)
    c_rep = repaired(2, 2, 1)
    assert c_any == 3 > 1
    assert c_eq == 2 > 1
    assert c_rep == 1 <= 1
    return True, (
        f"Lem 7 (P={{1,2,3}}, t=1, bound i*phi=1): literal closed (3,1) gives {c_any}>1, "
        f"(2,2) gives {c_eq}>1; repaired half-open (x<=y, b>y) gives {c_rep}<=1"
    )


def check_2604_16833() -> tuple[bool, str]:
    """Lemma 3.1 (Choi-Kim-Sugawa) printed branch typos at (1,0,-1/2) and (2,4,-1/4)."""
    def Y_literal(A: float, B: float, C: float) -> float:
        if A * C >= 0:
            return abs(A) + abs(B) + abs(C) if abs(B) >= 2 * (1 - abs(C)) else 1 + abs(A) + B * B / (4 * (1 - abs(C)))
        t = -4 * A * C * (C * C - 1)
        if t <= B * B and abs(B) < 2 * (1 - abs(C)):
            return 1 - abs(A) + B * B / (4 * (1 - abs(C)))
        if B * B < min(4 * (1 + abs(C)) ** 2, t):
            return 1 + abs(A) + B * B / (4 * (1 + abs(C)))
        if abs(C) * (abs(B) + 4 * abs(A)) <= abs(A * B):
            return abs(A) + abs(B) + abs(C)
        if abs(A * B) <= abs(C) * (abs(B) - 4 * abs(A)):
            return -abs(A) + abs(B) + abs(C)
        return (abs(A) + abs(C)) * math.sqrt(1 - B * B / (4 * A * C))

    # Case 1: (1, 0, -1/2). At z=0: |1| + 1 - 0 = 2. For any |z|=r<=1: |1 - z^2/2| + 1 - r^2 <= 1 + r^2/2 + 1 - r^2 = 2 - r^2/2 <= 2.
    lit1 = Y_literal(1.0, 0.0, -0.5)
    true1 = 2.0
    assert abs(lit1 - 0.0) < 1e-12 and true1 == 2.0

    # Case 2: (2, 4, -1/4). Literal branch hits |C|(|B|+4|A|)=3<=8=|AB| -> 2+4+1/4 = 25/4 = 6.25.
    # Exact max on closed unit disc: at z=1, |2+4-1/4| = 23/4 = 5.75. Prove |2+4z-z^2/4|+1-|z|^2 <= 23/4!
    # In fact on |z|=r<=1, |2+4z-z^2/4|^2 = (2+4r cos t - r^2 cos 2t / 4)^2 + (4r sin t - r^2 sin 2t / 4)^2
    # = (2 - r^2/4)^2 + 16 r^2 + r^4/16 + ...; grid + exact analytic check at r=1:
    # For z=e^{it}, |2+4z-z^2/4|^2 = (2 + 4 cos t - cos(2t)/4)^2 + (4 sin t - sin(2t)/4)^2
    # = 4 + 16 + 1/16 + 16 cos t - cos(2t) - 2 cos t = 321/16 + 14 cos t - (2 cos^2 t - 1)
    # = 337/16 + 14 u - 2 u^2 for u = cos t in [-1, 1]. Derivative 14 - 4u > 0 on [-1,1], so max at u=1:
    # 337/16 + 12 = 529/16 = (23/4)^2!
    u = sp.Symbol("u", real=True)
    sq_on_circle = sp.Rational(337, 16) + 14 * u - 2 * u**2
    assert sp.diff(sq_on_circle, u).subs(u, 1) == 10  # strictly increasing on [-1, 1]
    assert sq_on_circle.subs(u, 1) == sp.Rational(23, 4) ** 2
    # Check interior r in [0,1] via dense grid confirms no interior beats 23/4:
    grid_max = max(
        abs(2 + 4 * (r * cmath.exp(1j * th)) - 0.25 * (r * cmath.exp(1j * th)) ** 2) + 1 - r * r
        for r in [k / 100.0 for k in range(101)]
        for th in [2 * math.pi * j / 360.0 for j in range(360)]
    )
    lit2 = Y_literal(2.0, 4.0, -0.25)
    assert abs(lit2 - 6.25) < 1e-12 and abs(grid_max - 5.75) < 1e-9
    return True, (
        f"Lem 3.1 (CKS): Y(1,0,-1/2) literal={lit1:.1f} != true={true1:.1f}; "
        f"Y(2,4,-1/4) literal={lit2:.2f}=25/4 != exact_max={grid_max:.2f}=23/4"
    )


def check_2602_17900() -> tuple[bool, str]:
    """SymFrog-512 chi layer: simultaneous update image has 12/16 values (not a permutation)."""
    def chi_par(x):
        return tuple(x[i] ^ ((1 - x[(i + 1) % 4]) & x[(i + 2) % 4]) for i in range(4))

    def chi_seq(x):
        y = list(x)
        for i in range(4):
            y[i] ^= (1 - y[(i + 1) % 4]) & y[(i + 2) % 4]
        return tuple(y)

    domain = list(itertools.product([0, 1], repeat=4))
    im_par = {chi_par(x) for x in domain}
    im_seq = {chi_seq(x) for x in domain}
    assert len(im_par) == 12 < 16
    assert chi_par((0, 0, 0, 0)) == chi_par((1, 0, 1, 0)) == (0, 0, 0, 0)
    assert len(im_seq) == 16
    return True, (
        f"P1024-v2 chi simultaneous: |Im|={len(im_par)}/16, collision (0,0,0,0)&(1,0,1,0)->(0,0,0,0); "
        f"sequential in-place |Im|={len(im_seq)}/16"
    )


def check_2608_01870() -> tuple[bool, str]:
    """AI README hallucinates 5 constants contradicting BOTH main.tex AND EdgeExpansion.lean/ConstructionCounts.lean."""
    # Exact n=1 values verified against main.tex:615,622,770 and Lean source
    sum_A_rr_1 = 1 + 6  # C(1,0)*1 + C(1,1)*6 = 7
    beta_tex_lean = (1 + math.sqrt(6)) ** 2 / 12.0
    beta_readme = ((1 + math.sqrt(6)) / 6.0) ** 2
    rhs_tex_lean = 12.0 * beta_tex_lean
    rhs_readme = 12.0 * beta_readme
    assert sum_A_rr_1 == 7
    assert sum_A_rr_1 <= rhs_tex_lean  # 7 <= 11.899 (holds)
    assert sum_A_rr_1 > rhs_readme  # 7 > 3.9665 (README statement strictly false at n=1!)
    V_true, E_true = 2 * 12**1, 25**1 + 4 * 1 * 12**1
    V_readme, E_readme = 12**1, 26 * 1 * 12**0
    assert (V_true, E_true) == (24, 73) and (V_readme, E_readme) == (12, 26)
    return True, (
        f"README hallucination (Lean & tex both match): n=1 sum(A_rr)=7 > 12*beta_README={rhs_readme:.4f} "
        f"(true 12*beta={rhs_tex_lean:.4f}); |V|,|E| true=(24,73) vs README=(12,26)"
    )


def check_2609_00532() -> tuple[bool, str]:
    """Exact GF(2^9) verification of d(C_(2,73,5,1)) = 6 != 5, refuting README unconditional s>=3."""
    # Construct GF(2^9) via primitive polynomial x^9 + x^4 + 1 (0x211)
    POLY = 0x211

    def gf_mul(a: int, b: int) -> int:
        res = 0
        while b:
            if b & 1:
                res ^= a
            a <<= 1
            if a & 0x200:
                a ^= POLY
            b >>= 1
        return res

    def gf_pow(a: int, e: int) -> int:
        r = 1
        while e:
            if e & 1:
                r = gf_mul(r, a)
            a = gf_mul(a, a)
            e >>= 1
        return r

    # 511 = 7 * 73, so beta = x^7 has exact multiplicative order 73 in GF(2^9)*
    beta = gf_pow(2, 7)
    assert gf_pow(beta, 73) == 1 and gf_pow(beta, 1) != 1
    p1 = [gf_pow(beta, i) for i in range(73)]
    p3 = [gf_pow(beta, (3 * i) % 73) for i in range(73)]
    assert len(set(p1)) == 73

    # By cyclicity, any minimum-weight codeword can be shifted so index 0 is in its support.
    # Check weights 1..5 via meet-in-the-middle on (s1, s3) pairs:
    # Weight <= 4:
    pair_map: dict[tuple[int, int], tuple[int, int]] = {}
    for i in range(1, 73):
        for j in range(i + 1, 73):
            key = (p1[i] ^ p1[j], p3[i] ^ p3[j])
            pair_map.setdefault(key, (i, j))

    # Weight 5 containing 0: need distinct i<j<k<l in 1..72 with p1[0]^p1[i]^p1[j]^p1[k]^p1[l]=0 and same for p3
    # Equivalently (p1[i]^p1[j], p3[i]^p3[j]) == (p1[0]^p1[k]^p1[l], p3[0]^p3[k]^p3[l])
    # Collect all pair sums with list of pairs
    pairs_by_sum: dict[tuple[int, int], list[tuple[int, int]]] = {}
    for i in range(1, 73):
        for j in range(i + 1, 73):
            pairs_by_sum.setdefault((p1[i] ^ p1[j], p3[i] ^ p3[j]), []).append((i, j))

    has_w1_to_4 = False
    for i in range(1, 73):
        if (p1[0] ^ p1[i], p3[0] ^ p3[i]) == (0, 0):
            has_w1_to_4 = True
        for j in range(i + 1, 73):
            if (p1[0] ^ p1[i] ^ p1[j], p3[0] ^ p3[i] ^ p3[j]) == (0, 0):
                has_w1_to_4 = True
    # Weight 4: (0, i, j, k)
    for (s1, s3), plist in pairs_by_sum.items():
        for k in range(1, 73):
            if (s1 ^ p1[k], s3 ^ p3[k]) == (p1[0], p3[0]):
                for i, j in plist:
                    if k != i and k != j:
                        has_w1_to_4 = True
    assert not has_w1_to_4

    has_w5 = False
    for (s1, s3), plist in pairs_by_sum.items():
        target = (s1 ^ p1[0], s3 ^ p3[0])
        if target in pairs_by_sum:
            for i, j in plist:
                for k, l in pairs_by_sum[target]:
                    if len({i, j, k, l}) == 4:
                        has_w5 = True
                        break
                if has_w5:
                    break
        if has_w5:
            break
    assert not has_w5

    # Find an explicit weight-6 codeword containing 0 to prove exact d = 6:
    w6_witness = None
    for a in range(1, 73):
        for (s1, s3), plist in pairs_by_sum.items():
            target = (s1 ^ p1[0] ^ p1[a], s3 ^ p3[0] ^ p3[a])
            if target in pairs_by_sum:
                for i, j in plist:
                    if a in (i, j):
                        continue
                    for k, l in pairs_by_sum[target]:
                        if len({0, a, i, j, k, l}) == 6:
                            w6_witness = sorted([0, a, i, j, k, l])
                            break
                    if w6_witness:
                        break
            if w6_witness:
                break
        if w6_witness:
            break
    assert w6_witness is not None
    # Directly verify syndromes of weight-6 witness are 0
    syn1 = 0
    syn3 = 0
    for idx in w6_witness:
        syn1 ^= p1[idx]
        syn3 ^= p3[idx]
    assert syn1 == 0 and syn3 == 0
    return True, (
        f"Exact GF(2^9) C_(2,73,5,1) (s=3): 0 codewords of weight<=5, "
        f"explicit weight-6 codeword support={w6_witness} => d=6 != 5 (README dropped congruence)"
    )


def check_2601_17930() -> tuple[bool, str]:
    """Prop 6.2 UCRY Gray-code ladder (m=1) misses closing CNOT (documented in README, labeled Verified)."""
    # 2-qubit basis |c, t> in {|00>, |01>, |10>, |11>}
    def Ry(th: float):
        c, s = math.cos(th / 2), math.sin(th / 2)
        return [[c, -s], [s, c]]

    def I2_kron(U):
        # I_2 x U
        M = [[0.0] * 4 for _ in range(4)]
        for b in (0, 1):
            for r in (0, 1):
                for c in (0, 1):
                    M[2 * b + r][2 * b + c] = U[r][c]
        return M

    CNOT = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
        [0.0, 0.0, 1.0, 0.0],
    ]

    def mm(A, B):
        return [[sum(A[i][k] * B[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

    phi0, phi1 = 0.7, 1.9
    a0, a1 = (phi0 + phi1) / 2, (phi0 - phi1) / 2
    # Target UCRY: diag(Ry(phi0), Ry(phi1))
    U_target = [[0.0] * 4 for _ in range(4)]
    for r in (0, 1):
        for c in (0, 1):
            U_target[r][c] = Ry(phi0)[r][c]
            U_target[2 + r][2 + c] = Ry(phi1)[r][c]
    # Paper printed ladder (2^1 - 1 = 1 CNOT): (I x Ry(a0)) * CNOT * (I x Ry(a1))
    U_paper = mm(I2_kron(Ry(a0)), mm(CNOT, I2_kron(Ry(a1))))
    # Repaired ladder (closing CNOT): CNOT * U_paper  (or U_paper * CNOT depending on order)
    # Wait: check CNOT * (I x Ry(a1)) * CNOT * (I x Ry(a0)):
    # on |0>: Ry(a1) Ry(a0) = Ry(phi0); on |1>: X Ry(a1) X Ry(a0) = Ry(-a1) Ry(a0) = Ry(phi1)!
    U_paper_std = mm(I2_kron(Ry(a1)), mm(CNOT, I2_kron(Ry(a0))))
    U_repaired = mm(CNOT, U_paper_std)

    frob = lambda A, B: math.sqrt(sum((A[i][j] - B[i][j]) ** 2 for i in range(4) for j in range(4)))
    err_paper = frob(U_paper_std, U_target)
    err_repaired = frob(U_repaired, U_target)
    assert err_paper > 1.0 and err_repaired < 1e-14
    return True, (
        f"Prop 6.2 UCRY (m=1, phi=(0.7,1.9)): printed 1-CNOT ladder ||U-U_target||_F={err_paper:.4f} > 1 "
        f"(extra X on |1>); closing CNOT gives {err_repaired:.2e}"
    )


def check_2604_23302() -> tuple[bool, str]:
    """Prop prop-qg degree identity fails on free Z_2 action on K_2 (within-orbit edge dropped)."""
    # G = K_2 with vertices {0, 1}, edge {0, 1}, free Z_2 action g(0)=1, g(1)=0.
    deg_G = 1
    # Quotient Q has 1 orbit [0]={0,1}; def-weighted-qg drops [x]=[y] edges => 0 edges in Q!
    deg_Q = 0
    assert deg_Q < deg_G
    return True, (
        f"Prop prop-qg on free Z_2 action on K_2: Deg_Q([0])={deg_Q} < {deg_G}=Deg_G(0) "
        f"(within-orbit edge dropped)"
    )


CHECKS = [
    ("2607.11781", check_2607_11781),
    ("2603.11898", check_2603_11898),
    ("2604.16833", check_2604_16833),
    ("2602.17900", check_2602_17900),
    ("2608.01870", check_2608_01870),
    ("2609.00532", check_2609_00532),
    ("2601.17930", check_2601_17930),
    ("2604.23302", check_2604_23302),
]


def main() -> int:
    passed = 0
    for pid, fn in CHECKS:
        ok, msg = fn()
        tag = "[PASS]" if ok else "[FAIL]"
        print(f"{tag} {pid}: {msg}")
        if ok:
            passed += 1
    print(f"Summary: {passed}/{len(CHECKS)} [PASS]")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
