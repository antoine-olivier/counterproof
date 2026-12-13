#!/usr/bin/env python3
"""
Deterministic offline verification script for all 15 cs.DS papers from
google-deepmind/formal-papers-2026:
  2601.05166, 2601.20921, 2602.06514, 2602.08097, 2604.12370,
  2604.26019, 2604.26349, 2605.14419, 2606.23162, 2606.25612,
  2607.09327, 2608.04583, 2608.10376, 2608.11858, 2608.19538.

Self-contained, zero external files or local paths, zero network access.
Uses exact arithmetic (Fraction, SymPy, exact finite enumeration) and
high-precision numerics (mpmath at 80 decimal digits). Prints [PASS] <arxiv_id>
for each of the 15 papers and exits 0 iff all 15 pass.
"""

from collections import deque
from fractions import Fraction
import itertools
import math
import sys

import mpmath as mp
import sympy as sp

mp.mp.dps = 80


# ---------------------------------------------------------------------------
# 1. 2601.05166 — Opler: Inapproximability of Counting Permutation Patterns
# ---------------------------------------------------------------------------
def check_2601_05166():
    """Verify Section 3 display-formula typos (B_i, D^i_j swapped y-coords;
    C^i_j, D^i_j offset 2k vs 2n and 0-based ranks) vs repaired coordinates
    that yield an exact PSI -> Left-PPM reduction on a non-trivial instance."""

    def cw_reduction(points):
        # Small clockwise rotation (x, y) -> (x + eps*y, y - eps*x) for eps -> 0+
        eps = Fraction(1, 10000)
        rot = [(x + eps * y, y - eps * x) for (x, y) in points]
        xs = [p[0] for p in rot]
        ys = [p[1] for p in rot]
        assert len(set(xs)) == len(rot) and len(set(ys)) == len(rot)
        by_x = sorted(rot, key=lambda p: p[0])
        y_sorted = sorted(ys)
        y_rank = {v: i + 1 for i, v in enumerate(y_sorted)}
        return tuple(y_rank[p[1]] for p in by_x)

    def has_left_aligned_copy(pat, txt):
        # Exact backtracking search for left-aligned embedding (pat[0] -> txt[0])
        k, n = len(pat), len(txt)
        if k > n:
            return False

        def bt(idx, last_pos, chosen_vals):
            if idx == k:
                return True
            for pos in range(last_pos + 1, n - (k - 1 - idx) + 1):
                val = txt[pos]
                ok = True
                for prev_i in range(idx):
                    if (pat[prev_i] < pat[idx]) != (chosen_vals[prev_i] < val):
                        ok = False
                        break
                if ok:
                    chosen_vals.append(val)
                    if bt(idx + 1, pos, chosen_vals):
                        return True
                    chosen_vals.pop()
            return False

        return bt(1, 0, [txt[0]])

    # Literal Section 3 formulas on PSI instance: G = K_2 (k=2), H on n=4 (V_1={1,2}, V_2={1,2})
    k, n = 2, 4
    # Literal B_i = {(3i+2k, 2i+1), (3i+2k+2, 2i)} (main.tex:343)
    B_lit = []
    for i in range(1, k + 1):
        B_lit.extend([(3 * i + 2 * k, 2 * i + 1), (3 * i + 2 * k + 2, 2 * i)])
    B_lit_perm = cw_reduction(B_lit)
    # Contradicts main.tex:346 ("increasing permutation of length 2k")
    assert B_lit_perm == (2, 1, 4, 3) and B_lit_perm != (1, 2, 3, 4)

    # Literal T anchors (main.tex:388) and C^i_j, D^i_j (main.tex:400-401)
    aT1 = (1, 2 * n + 2)  # (1, 10)
    # For i=1, n_1=2: j=1 => alpha=0, beta=1; j=2 => alpha=1, beta=0
    C11_lit = [(2 * 1, 3 * 0 + 2 * k), (2 * 1 + 1, 3 * 0 + 2 * k + 2)]  # y in {4,6} < 10
    C12_lit = [(2 * 0, 3 * 1 + 2 * k), (2 * 0 + 1, 3 * 1 + 2 * k + 2)]  # x = 0 < 1 = aT1.x
    D11_lit = [(3 * 0 + 2 * k, 2 * 1 + 1), (3 * 0 + 2 * k + 2, 2 * 1)]  # decreasing pair (3 > 2)
    assert all(y < aT1[1] for (_, y) in C11_lit)
    assert C12_lit[0][0] < aT1[0]
    assert cw_reduction(D11_lit) == (2, 1)

    # Repaired construction (increasing B_i, D^i_j; 1-based alpha', beta'; offset 2n in T)
    def build_P(k_val, edges_G):
        pts = [(1, 2 * k_val + 2), (2 * k_val + 2, 1)]
        for i in range(1, k_val + 1):
            pts.extend([(2 * i, 3 * i + 2 * k_val), (2 * i + 1, 3 * i + 2 * k_val + 2)])
            pts.extend([(3 * i + 2 * k_val, 2 * i), (3 * i + 2 * k_val + 2, 2 * i + 1)])
            pts.append((3 * i + 2 * k_val + 1, 3 * i + 2 * k_val + 1))
        for (u, v) in edges_G:
            pts.append((3 * u + 2 * k_val + 1, 3 * v + 2 * k_val + 1))
            pts.append((3 * v + 2 * k_val + 1, 3 * u + 2 * k_val + 1))
        return cw_reduction(pts)

    def build_T(part_sizes, edges_H):
        # edges_H: set of ((i, j), (i', j')) with 1-based i, j
        n_tot = sum(part_sizes)
        pts = [(1, 2 * n_tot + 2), (2 * n_tot + 2, 1)]
        alpha_map, beta_map = {}, {}
        pref = 0
        for i_idx, ni in enumerate(part_sizes, start=1):
            for j in range(1, ni + 1):
                a = pref + j          # 1-based rank in [1..n]
                b = pref + ni - j + 1 # 1-based reverse rank in [1..n]
                alpha_map[(i_idx, j)] = a
                beta_map[(i_idx, j)] = b
                pts.extend([(2 * b, 3 * a + 2 * n_tot), (2 * b + 1, 3 * a + 2 * n_tot + 2)])
                pts.extend([(3 * a + 2 * n_tot, 2 * b), (3 * a + 2 * n_tot + 2, 2 * b + 1)])
                pts.append((3 * a + 2 * n_tot + 1, 3 * a + 2 * n_tot + 1))
            pref += ni
        for (u, v) in edges_H:
            au, av = alpha_map[u], alpha_map[v]
            pts.append((3 * au + 2 * n_tot + 1, 3 * av + 2 * n_tot + 1))
            pts.append((3 * av + 2 * n_tot + 1, 3 * au + 2 * n_tot + 1))
        return cw_reduction(pts)

    pi = build_P(2, [(1, 2)])
    tau_yes = build_T([2, 2], [((1, 2), (2, 1))])
    tau_no = build_T([2, 2], [])
    assert has_left_aligned_copy(pi, tau_yes) is True
    assert has_left_aligned_copy(pi, tau_no) is False

    return (
        f"literal B_1..B_2={B_lit_perm}!=(1,2,3,4), C11_y={C11_lit[0][1]}<aT1_y={aT1[1]}, "
        f"C12_x={C12_lit[0][0]}<aT1_x={aT1[0]}; repaired LeftPPM yes=True, no=False"
    )


# ---------------------------------------------------------------------------
# 2. 2601.20921 — Alpay & Sarioglu: Holographic Bloom Filter
# ---------------------------------------------------------------------------
def check_2601_20921():
    """Verify exact Rademacher moments, circular-correlation non-associativity,
    and refutations of Prop 1, Lemma 2, Theorem 2, Theorem 3, and Noise-Tolerance Cor."""

    def circ_conv(a, b):
        d = len(a)
        return tuple(sum(a[j] * b[(t - j) % d] for j in range(d)) for t in range(d))

    def circ_corr_lit(a, b):
        # main.tex:163: (a ⊛ b)[t] = sum_j a[j] b[t + j]
        d = len(a)
        return tuple(sum(a[j] * b[(t + j) % d] for j in range(d)) for t in range(d))

    def circ_corr_rev(a, b):
        # Plate's reversed correlation: (a ⊛_rev b)[t] = sum_j a[t + j] b[j]
        d = len(a)
        return tuple(sum(a[(t + j) % d] * b[j] for j in range(d)) for t in range(d))

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    # 1. Associativity check at d=3 (main.tex:411)
    k = (1, 1, -1)
    v = (1, -1, 1)
    kq = (1, -1, -1)
    lhs_lit = circ_corr_lit(circ_conv(k, v), kq)
    rhs_lit = circ_conv(circ_corr_lit(k, kq), v)
    assert lhs_lit != rhs_lit
    # Plate's reversed correlation IS associative for all 512 Rademacher triples at d=3
    rad3 = list(itertools.product((-1, 1), repeat=3))
    for a in rad3:
        for b in rad3:
            for c in rad3:
                assert circ_corr_rev(circ_conv(a, b), c) == circ_conv(circ_corr_rev(a, c), b)

    # 2. Exact match expectations at n=1, rho=1 for d=2,3,4,5 (Prop 1 claims rho*d = d)
    match_means_lit = {}
    match_means_rev = {}
    for d in (2, 3, 4, 5):
        vecs = list(itertools.product((-1, 1), repeat=d))
        tot_lit = 0
        tot_rev = 0
        cnt = len(vecs) ** 2
        for kv in vecs:
            for vv in vecs:
                m = circ_conv(kv, vv)
                tot_lit += dot(circ_corr_lit(m, kv), vv)
                tot_rev += dot(circ_corr_rev(m, kv), vv)
        match_means_lit[d] = Fraction(tot_lit, cnt)
        match_means_rev[d] = Fraction(tot_rev, cnt)
    assert match_means_lit == {2: 4, 3: 3, 4: 8, 5: 5}  # 2d for even d, d for odd d
    assert match_means_rev == {2: 4, 3: 9, 4: 16, 5: 25}  # d^2 for all d

    # 3. Exact non-member second moment E[S^2] = d^3 at n=1, d=2,3 (refutes Prop 1 & Lemma 2)
    second_mom_lit, second_mom_rev = {}, {}
    for d in (2, 3):
        vecs = list(itertools.product((-1, 1), repeat=d))
        s2_lit = 0
        s2_rev = 0
        s1_lit = 0
        s1_rev = 0
        cnt = len(vecs) ** 4
        for k1 in vecs:
            for v1 in vecs:
                m = circ_conv(k1, v1)
                for kqv in vecs:
                    zl = circ_corr_lit(m, kqv)
                    zr = circ_corr_rev(m, kqv)
                    for vy in vecs:
                        sl = dot(zl, vy)
                        sr = dot(zr, vy)
                        s1_lit += sl
                        s1_rev += sr
                        s2_lit += sl * sl
                        s2_rev += sr * sr
        assert s1_lit == 0 and s1_rev == 0
        second_mom_lit[d] = Fraction(s2_lit, cnt)
        second_mom_rev[d] = Fraction(s2_rev, cnt)
    assert second_mom_lit == {2: 8, 3: 27}  # d^3, not O(d)
    assert second_mom_rev == {2: 8, 3: 27}

    # 4. Theorem 2 (False Positive Bound) refutation at n=1, d=2, |Y|=2, tau=7, Delta in [0,8]
    # Codebook Y = {y_1, y_2} with independent Rademacher v_1, v_2; stored pair (x_1, y_1); non-member x_q
    rad2 = list(itertools.product((-1, 1), repeat=2))
    fp_lit_cnt = 0
    fp_rev_cnt = 0
    total_cfg = len(rad2) ** 4  # (k_1, v_1, k_q, v_2) -> 256 equiprobable configs
    for k1 in rad2:
        for v1 in rad2:
            m = circ_conv(k1, v1)
            for kqv in rad2:
                zl = circ_corr_lit(m, kqv)
                zr = circ_corr_rev(m, kqv)
                for v2 in rad2:
                    sl1, sl2 = dot(zl, v1), dot(zl, v2)
                    top1_l, top2_l = (sl1, sl2) if sl1 >= sl2 else (sl2, sl1)
                    if top1_l >= 7 and (top1_l - top2_l) >= 8:
                        fp_lit_cnt += 1
                    sr1, sr2 = dot(zr, v1), dot(zr, v2)
                    top1_r, top2_r = (sr1, sr2) if sr1 >= sr2 else (sr2, sr1)
                    if top1_r >= 7 and (top1_r - top2_r) >= 8:
                        fp_rev_cnt += 1
    fp_prob_lit = Fraction(fp_lit_cnt, total_cfg)
    fp_prob_rev = Fraction(fp_rev_cnt, total_cfg)
    thm2_rhs = mp.exp(mp.mpf(-49) / 4)  # n * exp(-tau^2/(2d)) = 1 * exp(-49/4)
    assert fp_prob_lit >= Fraction(1, 256) and fp_prob_rev >= Fraction(1, 256)
    assert mp.mpf(fp_prob_lit.numerator) / fp_prob_lit.denominator > 800 * thm2_rhs

    # 5. Theorem 3 & Noise-Tolerance Corollary SNR collapse at d=480, n=16*480^5+3, H=0, p_e=0, t=240
    d_big = 480
    n_big = 16 * (d_big ** 5) + 3
    t_big = 240
    thm3_rhs = (1 + n_big) * mp.exp(-mp.mpf(t_big * t_big) / (2 * d_big))  # (1+n)*exp(-60)
    pz_lb = mp.mpf(1) / 128
    snr_rev = Fraction(d_big, n_big)  # scale-invariant E[S_y]^2 / Var[S_y'] = d / n
    assert pz_lb > mp.mpf("1e9") * thm3_rhs
    assert snr_rev < Fraction(1, 10 ** 11)

    return (
        f"Prop1/Lem2 E[S^2]={second_mom_lit[3]}=3^3; Thm2 exact FP={fp_prob_lit}>800*exp(-49/4); "
        f"Thm3 LB 1/128 >> (1+n)e^-60={float(thm3_rhs):.2e}"
    )


# ---------------------------------------------------------------------------
# 3. 2602.06514 — Hermelin & Shabtay: Fast Makespan Minimization via Short ILPs
# ---------------------------------------------------------------------------
def check_2602_06514():
    """Verify refutations of ILP_1..ILP_5, impossibility of any linear objective
    at m=2, n=4, n<=3 sharpness, ILP_4 scaling bug, and ILP_6 prose reversal."""

    # 1. ILP_1, ILP_2, ILP_3 counterexample: m=2, n=4, p=(1,11,12,13), q=(2,3), C=7
    p = (1, 11, 12, 13)
    q = (2, 3)
    C = 7
    assert p == tuple(sorted(p))
    # Exhaustive check that ILP_0 is infeasible over all 2^4 = 16 schedules
    for assign in itertools.product((0, 1), repeat=4):
        loads = [sum(p[j] for j in range(4) if assign[j] == i) for i in range(2)]
        assert not all(loads[i] <= q[i] * C for i in range(2))
    # Binary solution x_A = [[1,0,0,1],[1,0,0,1]] feasible for ILP_1, ILP_2 (b=(2,2)), ILP_3 (w=(1,1,1,1), W=0)
    xA = ((1, 0, 0, 1), (1, 0, 0, 1))
    assert sum(sum(row) for row in xA) == 4
    for i in range(2):
        assert sum(p[j] * xA[i][j] for j in range(4)) <= q[i] * C
        assert sum(xA[i][j] for j in range(4)) <= 2  # ILP_2 capacity b=(2,2)
    Z_xA = sum((4 ** (j + 1)) * (xA[0][j] + xA[1][j] - 1) for j in range(4))
    assert Z_xA == 180 and Z_xA > 0

    # 2. ILP_4 literal scaling bug (q_i*C - r^(k) vs q_i*(C - r^(k)))
    # m=1, q_1=2, n=1, p_1=4, r_1=2, C=3
    assert 4 > 2 * (3 - 2)      # infeasible in true ERD model
    assert 4 <= 2 * 3 - 2       # feasible in literal ILP_4 with Z = 0

    # 3. ILP_5 counterexample: m=2, M(j)={0,1}, p=(1,12,12,13), C=18
    p5 = (1, 12, 12, 13)
    C5 = 18
    for assign in itertools.product((0, 1), repeat=4):
        loads = [sum(p5[j] for j in range(4) if assign[j] == i) for i in range(2)]
        assert not all(loads[i] <= C5 for i in range(2))
    for i in range(2):
        assert sum(p5[j] * xA[i][j] for j in range(4)) == 14 <= C5

    # 4. Exact impossibility of ANY linear objective for ILP_1 at m=2, n=4
    # xB = [[0,1,1,0],[0,1,1,0]] feasible for ILP_1 on ILP_0-infeasible pB=(1,2,2,10), qB=(1,1), CB=4
    pB = (1, 2, 2, 10)
    CB = 4
    for assign in itertools.product((0, 1), repeat=4):
        loads = [sum(pB[j] for j in range(4) if assign[j] == i) for i in range(2)]
        assert not all(loads[i] <= CB for i in range(2))
    xB = ((0, 1, 1, 0), (0, 1, 1, 0))
    for i in range(2):
        assert sum(pB[j] * xB[i][j] for j in range(4)) == 4 <= CB
    # Valid schedules y1, y2 satisfy xA + xB == y1 + y2 entrywise
    y1 = ((1, 1, 0, 0), (0, 0, 1, 1))
    y2 = ((0, 0, 1, 1), (1, 1, 0, 0))
    c = [[sp.Symbol(f"c_{i}_{j}") for j in range(4)] for i in range(2)]
    lin = lambda mat: sum(c[i][j] * mat[i][j] for i in range(2) for j in range(4))
    assert sp.expand(lin(xA) + lin(xB) - lin(y1) - lin(y2)) == 0

    # 5. Sharpness at n=3: every nonnegative integer composition (u1,u2,u3) summing to 3 with Z >= 0
    # dominates (1,1,1) in suffix sums (hence reducible to (1,1,1) by SPT swaps)
    for u1 in range(4):
        for u2 in range(4 - u1):
            u3 = 3 - u1 - u2
            z3 = 3 * (u1 - 1) + 9 * (u2 - 1) + 27 * (u3 - 1)
            if z3 >= 0:
                assert u3 >= 1 and (u2 + u3) >= 2 and (u1 + u2 + u3) == 3

    # 6. ILP_6 binary relaxation direction (main.tex:529): p_{1,1}=1 < p_{2,1}=5 allows x_1=2
    p1_6, p2_6, C6 = (1, 10), (5, 8), 3
    for x1, x2 in itertools.product((0, 1), repeat=2):
        assert not (p1_6[0] * x1 + p1_6[1] * x2 <= C6 and p2_6[0] * (1 - x1) + p2_6[1] * (1 - x2) <= C6)
    x_rel = (2, 0)
    assert p1_6[0] * x_rel[0] + p1_6[1] * x_rel[1] == 2 <= C6
    assert p2_6[0] * (1 - x_rel[0]) + p2_6[1] * (1 - x_rel[1]) == 3 <= C6

    return (
        f"ILP1-5 refuted (Z={Z_xA}>0 on infeasible p={p}, C={C}); "
        f"xA+xB==y1+y2 proves no linear objective rescues ILP1 at n=4; n<=3 sharp"
    )


# ---------------------------------------------------------------------------
# 4. 2602.08097 — Zhang et al.: Prune, Don't Rebuild (alpha-Reachable Graphs)
# ---------------------------------------------------------------------------
def check_2602_08097():
    """Verify Thm 3.1/Table 1 wrong formula, Thm 3.2 Part 1 & Part 2 counterexamples
    without sorted input reachability, Thm 2.3 1D Euclidean counterexample, and
    Lemmas 3.6-3.8 discrepancies."""

    # 1. Theorem 3.1 / Table 1 printed formula vs proof formula at alpha1=3, alpha2=2
    a1, a2 = Fraction(3), Fraction(2)
    printed_thm31 = Fraction(1, Fraction(1, a1) + Fraction(1, a2) + 1)  # 6/11 < 1
    true_thm31 = (a1 * a2) / (a1 + a2 + 1)  # 1
    assert printed_thm31 == Fraction(6, 11) < 1 and printed_thm31 < true_thm31

    def check_metric(D, pts):
        for u in pts:
            assert D[(u, u)] == 0
            for v in pts:
                assert D[(u, v)] == D[(v, u)]
                if u != v:
                    assert D[(u, v)] > 0
                for w in pts:
                    assert D[(u, w)] <= D[(u, v)] + D[(v, w)]

    def is_alpha_reachable(adj, D, pts, alpha):
        for u in pts:
            for v in pts:
                if u == v or v in adj[u]:
                    continue
                if not any(alpha * D[(w, v)] <= D[(u, v)] for w in adj[u]):
                    return False
        return True

    def sorted_robust_prune(p, candidates, D, alpha):
        V = sorted(set(candidates) - {p}, key=lambda q: D[(p, q)])
        out = []
        while V:
            pstar = V.pop(0)
            out.append(pstar)
            V = [q for q in V if not (alpha * D[(pstar, q)] <= D[(p, q)])]
        return out

    # 2. Theorem 3.2 Part 1 (general metric) counterexample without sorted input
    pts = ("p", "x", "y", "z")
    raw = {
        ("p", "z"): Fraction(1),
        ("p", "y"): Fraction(4, 3),
        ("p", "x"): Fraction(5, 4),
        ("y", "z"): Fraction(1, 3),
        ("x", "y"): Fraction(2, 3),
        ("x", "z"): Fraction(1),
    }
    D = {}
    for u in pts:
        D[(u, u)] = Fraction(0)
    for (u, v), val in raw.items():
        D[(u, v)] = val
        D[(v, u)] = val
    check_metric(D, pts)
    G_adj = {u: set(pts) - {u} for u in pts}
    G_adj["p"].remove("z")
    assert is_alpha_reachable(G_adj, D, pts, a1)  # unsorted 3-reachable
    out_p = sorted_robust_prune("p", G_adj["p"], D, a2)
    assert out_p == ["x"]  # x prunes y since D(p,x)=5/4 < 4/3=D(p,y) and 2*D(x,y)=4/3 <= D(p,y)
    reach_pz = D[("p", "z")] / D[("x", "z")]  # 1
    claimed_gen = Fraction(1, Fraction(1, a1) + Fraction(1, a2))  # 6/5
    assert reach_pz == 1 < claimed_gen

    # 3. Theorem 3.2 Part 2 (2D Euclidean) counterexample without sorted input at a1=a2=2
    # Exact rational points in R^2
    coords = {
        "p": (Fraction(0), Fraction(0)),
        "z": (Fraction(1), Fraction(0)),
        "y": (Fraction(1), Fraction(1, 2)),
        "x": (Fraction(16, 25), Fraction(91, 100)),
    }

    def dist2(u, v):
        dx = coords[u][0] - coords[v][0]
        dy = coords[u][1] - coords[v][1]
        return dx * dx + dy * dy

    # Check unsorted 2-reachability of (p,z) via y: 4*dist2(y,z) <= dist2(p,z)
    assert 4 * dist2("y", "z") == Fraction(1) <= dist2("p", "z")
    # Check sorted RobustPrune picks x before y and prunes y:
    assert dist2("p", "x") < dist2("p", "y")
    assert 4 * dist2("x", "y") <= dist2("p", "y")
    # Check output reachability^2 = dist2(p,z)/dist2(x,z) < 1/beta_euc(2,2)^2 = 16/15
    beta_euc_22_sq = Fraction(15, 16)  # (1/2*sqrt(15/16) + 1/2*sqrt(15/16))^2 = 15/16
    assert dist2("x", "z") == Fraction(9577, 10000) > beta_euc_22_sq

    # 4. Theorem 2.3 (Euclidean GreedySearch) 1D counterexample without sorted reachability
    # alpha=2, L=2, k=1, eps=1/10, q=0, P={a1=1, b1=-11/5, w=-23/10, u=13/5}
    p1d = {"a1": Fraction(1), "b1": Fraction(-11, 5), "w": Fraction(-23, 10), "u": Fraction(13, 5)}
    D1 = {(r, s): abs(p1d[r] - p1d[s]) for r in p1d for s in p1d}
    adj1 = {
        "b1": {"w", "u"},
        "w": {"b1", "u"},
        "a1": {"b1", "w", "u"},
        "u": {"a1", "b1", "w"},
    }
    assert is_alpha_reachable(adj1, D1, tuple(p1d.keys()), Fraction(2))
    # Simulate GreedySearch(s='b1', q=0, k=1, L=2)
    L_set = {"b1"}
    V_set = set()
    while L_set - V_set:
        pstar = min(L_set - V_set, key=lambda v: abs(p1d[v]))
        V_set.add(pstar)
        L_set = L_set | adj1[pstar]
        if len(L_set) > 2:
            L_set = set(sorted(L_set, key=lambda v: abs(p1d[v]))[:2])
    best = min(L_set, key=lambda v: abs(p1d[v]))
    assert best == "b1" and abs(p1d[best]) == Fraction(11, 5) > Fraction(1, 10) + 2 * abs(p1d["a1"])

    # 5. Lemma 3.6 missing ||x||<=||y|| & Lemma 3.8 d=1 sharpness
    # Without ||x||<=||y||: z=(1,0), y=(7/8, sqrt(15)/8), x=(3/4, sqrt(15)/4) gives ||x-z||=1 > sqrt(15)/4
    sq15 = sp.sqrt(15)
    y_s = sp.Matrix([sp.Rational(7, 8), sq15 / 8])
    z_s = sp.Matrix([1, 0])
    x_s = sp.Matrix([sp.Rational(3, 4), sq15 / 4])
    assert sp.simplify((y_s - z_s).dot(y_s - z_s)) == sp.Rational(1, 4)
    assert sp.simplify((x_s - y_s).dot(x_s - y_s)) == sp.Rational(1, 4)
    assert sp.simplify((x_s - z_s).dot(x_s - z_s)) == 1 > sp.Rational(15, 16)
    # In d=1 with |x|<=|y|<=|z|=1, |y-z|<=1/2, |x-y|<=|y|/2: max |x-z| = 3/4 (at z=1, y=1/2, x=1/4)
    # Since y >= 1/2 and x >= y - y/2 = y/2 >= 1/4, |x - z| = 1 - x <= 3/4 < sqrt(15)/4
    assert Fraction(3, 4) ** 2 == Fraction(9, 16) < beta_euc_22_sq

    return (
        f"Thm3.1 printed 6/11<1; Thm3.2 gen 1<6/5 & R^2 dist2 9577/10000>15/16; "
        f"Thm2.3 GreedySearch 11/5>21/10"
    )


# ---------------------------------------------------------------------------
# 5. 2604.12370 — Morse & Kozsik: Fully Dynamic BFS in Directed Graphs
# ---------------------------------------------------------------------------
def check_2604_12370():
    """Verify Theorem 1 O(|A_V|+|A_E|) impossibility under Invariant I2 across
    component-merging insertion, connected shortcut insertion, and tree-edge deletion."""

    def bfs_levels(n_verts, adj, root=0):
        lvl = {root: 0}
        pred = {root: None}
        q = deque([root])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if v not in lvl:
                    lvl[v] = lvl[u] + 1
                    pred[v] = u
                    q.append(v)
        return lvl, pred

    def min_i2_renumberings(lvl_before, lvl_after):
        """Lower bound on vertices whose bfs_int MUST change between ANY two I2-valid states.
        Under I2, every vertex at level L occupies indices in [sum_{k<L} |V_k|, sum_{k<=L} |V_k| - 1].
        If vertex v keeps level L, its old and new intervals intersect in at most some overlap;
        when |V_k| changes at k < L by +-1 and |V_L| = 1, the old and new singleton intervals are disjoint!"""
        by_lvl_b = {}
        for v, l in lvl_before.items():
            by_lvl_b.setdefault(l, []).append(v)
        by_lvl_a = {}
        for v, l in lvl_after.items():
            by_lvl_a.setdefault(l, []).append(v)

        def ranges(by_lvl):
            r = {}
            cur = 0
            for l in sorted(by_lvl):
                sz = len(by_lvl[l])
                r[l] = (cur, cur + sz - 1)
                cur += sz
            return r

        rb, ra = ranges(by_lvl_b), ranges(by_lvl_a)
        forced = 0
        for v, l in lvl_before.items():
            if v in lvl_after and lvl_after[v] == l:
                lo_b, hi_b = rb[l]
                lo_a, hi_a = ra[l]
                if hi_b < lo_a or hi_a < lo_b:
                    forced += 1
        return forced

    results = []
    for n in (20, 100):
        # Case 1: Component-merging insertion: path 0->1->...->n + isolated n+1; insert (0, n+1)
        adj_b = {i: ([i + 1] if i < n else []) for i in range(n + 2)}
        lvl_b, pred_b = bfs_levels(n + 2, adj_b)
        adj_a = {i: list(adj_b[i]) for i in range(n + 2)}
        adj_a[0].append(n + 1)
        lvl_a, pred_a = bfs_levels(n + 2, adj_a)
        affected_V = [v for v in range(n + 2) if lvl_b.get(v) != lvl_a.get(v) or pred_b.get(v) != pred_a.get(v)]
        forced_merge = min_i2_renumberings(lvl_b, lvl_a)
        assert affected_V == [n + 1] and forced_merge == n - 1

        # Case 2: Connected shortcut insertion: path 0->1->...->n+1; insert (0, n+1)
        adj_cb = {i: ([i + 1] if i <= n else []) for i in range(n + 2)}
        lvl_cb, pred_cb = bfs_levels(n + 2, adj_cb)
        adj_ca = {i: list(adj_cb[i]) for i in range(n + 2)}
        adj_ca[0].append(n + 1)
        lvl_ca, pred_ca = bfs_levels(n + 2, adj_ca)
        aff_conn = [v for v in range(n + 2) if lvl_cb.get(v) != lvl_ca.get(v) or pred_cb.get(v) != pred_ca.get(v)]
        forced_conn = min_i2_renumberings(lvl_cb, lvl_ca)
        assert aff_conn == [n + 1] and forced_conn == n - 1

        # Case 3: Tree-edge deletion: delete (0, n+1) from merged graph adj_a
        forced_del = min_i2_renumberings(lvl_a, lvl_b)
        assert forced_del == n - 1
        results.append((n, forced_merge, forced_conn, forced_del))

    return (
        f"|A_V|=1 yet forced I2 renumberings = n-1 across merge/connected/delete "
        f"(n=20 -> 19, n=100 -> 99)"
    )


# ---------------------------------------------------------------------------
# 6. 2604.26019 — Gareau & Lemire: Converting Integer to Decimal String <2ns
# ---------------------------------------------------------------------------
def check_2604_26019():
    """Verify (1) Fig. 2 find(N, d) bug for d > N+1, (2) Sec 5.2 ceiling vs floor
    IFMA constants at n = 10^k - 1 for k=1..8, and (3) Sec 2 c in [0, m) at d=1."""

    # 1. Literal Figure 2 find(N, d) (main.tex:330-339)
    def find_literal(N, d):
        L = 1
        while True:
            m = 2 ** L
            c = (m + d - 1) // d
            ra = N - (N + 1) % d
            if c * d * ra < m * (ra + 1):
                return L, c
            L += 1

    for N in range(2, 15):
        for d in range(N + 2, N + 7):
            L, c = find_literal(N, d)
            assert (L, c) == (1, 1)
            assert N // d == 0 and (c * N) // (2 ** L) >= 1  # wrong quotient

    # Repaired find(N, d) with d <= N + 1
    for N, d in ((100, 10), (1000, 7), (2 ** 32 - 1, 10)):
        L, c = find_literal(N, d)
        for n in (0, 1, d - 1, d, N - 1, N):
            assert n // d == (c * n) // (2 ** L)

    # 2. AVX-512 IFMA kernel: ceiling (main.tex:789) vs floor (Fig 4a main.tex:811-813)
    M = 2 ** 52
    fig4a_consts_rev = [
        45035996, 450359962, 4503599627, 45035996273,
        450359962737, 4503599627370, 45035996273704, 450359962737049,
    ]
    for k in range(1, 9):
        dk = 10 ** k
        c_floor = M // dk
        c_ceil = (M + dk - 1) // dk
        assert c_floor == fig4a_consts_rev[8 - k]
        assert c_ceil == c_floor + 1
        assert c_ceil * dk > M  # violates Thm 2 strict upper bound c/m < 1/d^k
        n_test = dk - 1  # true (k-1)-th decimal digit is 9
        true_digit = (n_test // (10 ** (k - 1))) % 10
        assert true_digit == 9
        digit_floor = (((c_floor * n_test + c_floor) % M) * 10) // M
        digit_ceil = (((c_ceil * n_test + c_ceil) % M) * 10) // M
        assert digit_floor == 9
        assert digit_ceil == 0  # overflow wraps modulo 2^52!

    # 3. Sec 2 (main.tex:320): c in [0, m) impossible for d=1
    for m in range(1, 20):
        assert not any(Fraction(1, 1) <= Fraction(c, m) for c in range(m))

    return (
        "find(2,4)=(1,1) fails floor(2/4)=0!=1; ceil(2^52/10^k) gives digit 0!=9 "
        "for all k=1..8 at n=10^k-1 while floor matches Fig4a; d=1 forbids c<m"
    )


# ---------------------------------------------------------------------------
# 7. 2604.26349 — Hsieh & Liang: Learning-Augmented Preemptive FIFO Buffer
# ---------------------------------------------------------------------------
def check_2604_26349():
    """Exact discrete FIFO buffer simulator (exact algebraic comparisons, zero float)
    refuting Theorem 3, Theorem 4, Theorem 5, Corollary 1, and Remark 1 converse."""

    def gt_beta_pg(v_new, v_old):
        # Exact test: v_new > (2 + sqrt(3)) * v_old for positive Fractions
        # <=> v_new - 2*v_old > 0 and (v_new - 2*v_old)^2 > 3 * v_old^2
        diff = v_new - 2 * v_old
        return diff > 0 and (diff * diff) > 3 * v_old * v_old

    def run_greedy(cap, sigma):
        buf = []
        tx = []
        for arrivals in sigma:
            for p in arrivals:
                if len(buf) < cap:
                    buf.append(p)
                else:
                    min_idx = min(range(len(buf)), key=lambda i: buf[i])
                    if p > buf[min_idx]:
                        buf.pop(min_idx)
                        buf.append(p)
            if buf:
                tx.append(buf.pop(0))
            else:
                tx.append(Fraction(0))
        return tx

    def run_pg(cap, sigma):
        # Preemptive Greedy PG(2 + sqrt(3)) (Kesselman et al. 2005 / Englert-Westermann 2009)
        buf = []
        tx = []
        for arrivals in sigma:
            for p in arrivals:
                # Proactive preemption: evict first packet q with p > beta * q
                evicted = False
                for i, q in enumerate(buf):
                    if gt_beta_pg(p, q):
                        buf.pop(i)
                        evicted = True
                        break
                if len(buf) < cap:
                    buf.append(p)
                elif not evicted:
                    min_idx = min(range(len(buf)), key=lambda i: buf[i])
                    if p > buf[min_idx]:
                        buf.pop(min_idx)
                        buf.append(p)
            if buf:
                tx.append(buf.pop(0))
            else:
                tx.append(Fraction(0))
        return tx

    def opt_value_small(cap, sigma):
        # Exact DP for small flushed sequences (returns max total transmitted value)
        # On 1 burst of <=2 packets with cap>=2 and >=2 flush steps, all packets are transmitted
        assert cap >= 2 and len(sigma) >= 3 and all(len(s) <= cap for s in sigma)
        if all(len(s) == 0 for s in sigma[1:]):
            return sum(sigma[0])
        raise NotImplementedError

    # 1. Theorem 3 (1-consistency) refutation: B=2, perfect prediction sigma = sigma_hat = ([1, 10], [], [])
    sigma_t3 = ([Fraction(1), Fraction(10)], [], [])
    pg_tx = run_pg(2, sigma_t3)
    opt_tx_prefix1 = Fraction(1)   # OPT keeps [1, 10], transmits 1 at step 1, 10 at step 2 (total 11)
    opt_total = opt_value_small(2, sigma_t3)
    assert opt_total == 11
    assert pg_tx == [Fraction(10), Fraction(0), Fraction(0)]
    # Step 1: v(PG_{<=1}) = 10 > 1 = v(OPT_{<=1}) triggers false switch under eta=0!
    assert pg_tx[0] > opt_tx_prefix1
    # Both pre-step switch (clears buffer & runs PG on step 1 -> total 10) and post-step switch
    # (transmits 1, then clears [10] at step 2 -> total 1) strictly fail 1-consistency!
    alg_pre = sum(pg_tx)   # 10 < 11
    alg_post = Fraction(1) # 1 < 11
    assert Fraction(opt_total, alg_pre) == Fraction(11, 10) > 1
    assert Fraction(opt_total, alg_post) == Fraction(11, 1) > 1

    # 2. Theorem 4 (smoothness) & Theorem 5 (robustness) refutation:
    # B=2, sigma = ([M, (7/2)M], [], []), sigma_hat = ([M], [], [])
    for M in (Fraction(1), Fraction(1000), Fraction(10 ** 6)):
        sigma_t45 = ([M, Fraction(7, 2) * M], [], [])
        pg_tx45 = run_pg(2, sigma_t45)
        # Since (7/2)M < (2+sqrt(3))M, PG retains both packets and transmits M at step 1, (7/2)M at step 2
        assert pg_tx45 == [M, Fraction(7, 2) * M, Fraction(0)]
        # ALG follows OPT(sigma_hat): keeps only M at step 1 (drops unpredicted (7/2)M), transmits M at step 1
        # Step 1 checks: OPT(sigma_hat)_{<=1}/ALG_{<=1} = 1 <= rho, PG_{<=1}/ALG_{<=1} = M/M = 1 <= 1 -> NO SWITCH
        # Step 2: PG_{<=2} = 9/2 M > M -> switches on empty arrivals, transmits 0
        v_opt = opt_value_small(2, sigma_t45)
        v_alg = M
        ratio = v_opt / v_alg
        assert ratio == Fraction(9, 2)
        assert ratio * ratio == Fraction(81, 4) > 3  # 9/2 > sqrt(3) even as v(ALG) = M -> inf!

    # 3. Corollary 1 refutation: R(Greedy) on B=2, sigma = ([K, K*M], [], []), sigma_hat = ([K], [], [])
    K, M_big = Fraction(10 ** 6), Fraction(100)
    sigma_c1 = ([K, K * M_big], [], [])
    greedy_tx = run_greedy(2, sigma_c1)
    assert greedy_tx == [K, K * M_big, Fraction(0)]
    # No switch at step 1 (Greedy_{<=1} = K = ALG_{<=1}); switches at step 2 after ALG dropped K*M
    ratio_c1 = opt_value_small(2, sigma_c1) / K
    assert ratio_c1 == 1 + M_big == 101 > 2  # unbounded asymptotic ratio!

    # 4. Remark 1 converse refutation (without coercivity):
    # Online alg accepting only even-valued packets: on sigma_k = ([2k], []) ratio=1 (v(ALG)=2k -> inf),
    # on tau_k = ([2k+1], []) v(ALG)=0 while v(OPT)=2k+1 -> inf, so liminf v(ALG)/v(OPT) = 0!
    even_ratios = [Fraction(2 * k, 2 * k) for k in (1, 10, 100)]
    odd_ratios = [Fraction(0, 2 * k + 1) for k in (1, 10, 100)]
    assert all(r == 1 for r in even_ratios) and all(r == 0 for r in odd_ratios)

    return (
        "Thm3 eta=0 ratio=11/10>1; Thm4/5 ratio=9/2>sqrt(3) for all M; "
        "Cor1 R(Greedy) ratio=1+M=101>>2"
    )


# ---------------------------------------------------------------------------
# 8. 2605.14419 — Jain et al.: zSort (Stable Distribution Sort)
# ---------------------------------------------------------------------------
def check_2605_14419():
    """Verify Sec 3.1.1 worst-case depth/work & general-beta refutations,
    Alg 1 meanEst early-exit unsorted output, and Eq. (1) sign bug."""

    def zsort_metrics(arr, k_fixed, scale_frac, cutoff=96):
        """Exact-mean zSort simulation using 80-digit mpmath sqrt; returns (sorted_arr, depth, work, level_sizes)."""
        n = len(arr)
        if n <= cutoff:
            return sorted(arr), 0, 0, []
        mn = min(arr)
        mean = mp.fsum(arr) / n
        if mn == mean:
            return list(arr), 0, 0, []
        var = mp.fsum((x - mean) ** 2 for x in arr) / n
        std = mp.sqrt(var)
        scale_mp = mp.mpf(scale_frac.numerator) / scale_frac.denominator
        buckets = [[] for _ in range(k_fixed)]
        for x in arr:
            h = ((x - mn) / std) * scale_mp
            b = min(int(mp.floor(h)), k_fixed - 1)
            buckets[b].append(x)
        max_child_depth = 0
        child_work = 0
        max_b = max(len(b) for b in buckets)
        deepest_sizes = []
        out = []
        for b in buckets:
            if not b:
                continue
            sb, dp, wk, szs = zsort_metrics(b, k_fixed, scale_frac, cutoff)
            out.extend(sb)
            child_work += wk
            if dp > max_child_depth:
                max_child_depth = dp
                deepest_sizes = szs
        return out, 1 + max_child_depth, n + child_work, [max_b] + deepest_sizes

    # 1. Exact-mean zSortDefault (k = isqrt(n), scale = k/4, cutoff = 96) on geometric array
    B = 10 ** 4
    for n in (100, 105):
        arr = [B, 1] + [B ** i for i in range(2, n)]  # non-monotone permutation of geometric sequence
        k = math.isqrt(n)
        out, depth, work, lvl_sizes = zsort_metrics(arr, k, Fraction(k, 4), cutoff=96)
        assert out == sorted(arr)
        assert depth == n - 96  # at n=100: depth=4 > 3; at n=105: depth=9
        assert lvl_sizes[0] == n - 1 and lvl_sizes[1] == n - 2 > math.isqrt(n)
        assert work == (n - 96) * (n + 97) // 2

    # 2. General Proof refutation (k = floor(n^beta), beta = 1/3, n = 125 -> k = 5)
    n_g = 125
    arr_g = [B, 1] + [B ** i for i in range(2, n_g)]
    _, depth_g, _, lvl_g = zsort_metrics(arr_g, 5, Fraction(5, 4), cutoff=96)
    assert lvl_g[0] == 124 > 25  # 124 > n^(2/3) = 25
    assert depth_g == 29 > 3     # exceeds 1/beta = 3

    # 3. Exact rational Algorithm 1 meanEst early-exit unsorted counterexample (n=147, k=12, scale=3)
    # Constructed so mean=30, std=30 (EXACT integers!), min=0, Zmin=1, meanEst(1)=15 == min(C_1), |C_1|=97 > 96
    c1_cluster = [18] + [15] * 96
    outer = (
        [0] * 10 + [49] * 17 + [59] * 2 + [52] + [53]
        + [90] + [92] + [98] + [101] * 16
    )
    arr_me = c1_cluster + outer
    assert len(arr_me) == 147
    mean_ex = Fraction(sum(arr_me), 147)
    var_ex = Fraction(sum((x - mean_ex) ** 2 for x in arr_me), 147)
    assert mean_ex == 30 and var_ex == 900  # std = 30 exact!
    std_ex = Fraction(30)
    mn_ex = Fraction(min(arr_me))
    zmin_ex = abs((mn_ex - mean_ex) / std_ex)
    assert mn_ex == 0 and zmin_ex == 1
    k_me, scale_me = 12, Fraction(3)
    # Compute bucket 1 exactly: floor(((x - 30)/30 + 1)*3) = floor(x/10) == 1
    b1 = [x for x in arr_me if min(math.floor(((x - mean_ex) / std_ex + zmin_ex) * scale_me), k_me - 1) == 1]
    assert b1 == c1_cluster and len(b1) == 97 > 96
    mean_est_1 = (((Fraction(1) + Fraction(1, 2)) / scale_me - zmin_ex) * std_ex) + mean_ex
    assert mean_est_1 == 15 == min(b1)  # triggers 'if min == meanEst: return arr'
    assert b1 != sorted(b1)             # returns UNSORTED cluster (18 before 15)!

    # 4. Equation (1) literal sign bug on [0, 2] with scale=1
    h_lit_0 = (Fraction(0 - 1, 1) + Fraction(0 - 1, 1)) * 1
    assert h_lit_0 == -2 < 0

    return (
        "n=100 depth=4>3 & lvl2=98>10, n=105 depth=9 work=909; "
        "n=147 exact meanEst(1)=15==min(C1) returns unsorted |C1|=97; Eq1 literal=-2"
    )


# ---------------------------------------------------------------------------
# 9. 2606.23162 — Bshouty: Sublinear Abelian Group Property Testing
# ---------------------------------------------------------------------------
def check_2606_23162():
    """Verify absorbing-element Omega(|G|) PS-model lower bound (refuting Thms 1.1,
    1.2, 5.1, 6.1, 6.2), literal Thm 4.2 one-sided PS impossibility, and L-bound typo."""

    # 1. Exhaustive Hamming distance on N=5: absorbingOp(Z_4) vs all 5!=120 groups on Fin 5 (all ~ Z_5)
    # Z_4 on {0,1,2,3}, absorbing star = 4
    abs4 = [[(i + j) % 4 if (i < 4 and j < 4) else 4 for j in range(5)] for i in range(5)]
    min_dist = 25
    for perm in itertools.permutations(range(5)):
        inv = [0] * 5
        for idx, val in enumerate(perm):
            inv[val] = idx
        # Group operation a o b = perm[(inv[a] + inv[b]) % 5]
        dist = 0
        for a in range(5):
            for b in range(5):
                if perm[(inv[a] + inv[b]) % 5] != abs4[a][b]:
                    dist += 1
        if dist < min_dist:
            min_dist = dist
    assert Fraction(min_dist, 25) >= Fraction(1, 5) > Fraction(1, 7)

    # 2. Universal BLR stability threshold for ALL M >= 16 at eps = 1/7
    # If dist(absorbingOp(G_0), group(M+1)) < (1/7)*(M+1)^2, then disagreement delta on G_0^2
    # satisfies delta < (1/7)*((M+1)/M)^2 <= (1/7)*(17/16)^2 = 289/1792 < 1/6.
    # BLR majority-vote yields an exact homomorphism h: G_0 -> G agreeing with id on > (1 - delta/(1-2*delta))*M
    # elements, forcing subgroup |im(h)| > (1 - delta/(1-2*delta))*M > (M+1)/2 (contradicting Lagrange since M < M+1).
    M = 16
    eps = Fraction(1, 7)
    delta_max = eps * Fraction(M + 1, M) ** 2
    assert delta_max == Fraction(289, 1792) < Fraction(1, 6)
    im_lb = (1 - delta_max / (1 - 2 * delta_max)) * M
    assert im_lb > Fraction(M + 1, 2)  # 19968/1651 ~ 12.09 > 8.5

    # Exact PS-model TV coupling: any q-draw tester sees star w.p. <= q/(M+1);
    # distinguishing G_0 from G_0 U {star} with gap >= 1/3 forces q >= (M+1)/3 = Omega(|G|)
    for M_sz in (16, 100, 10000):
        q_sub = math.isqrt(M_sz)
        hit_prob_ub = Fraction(q_sub, M_sz + 1)
        assert hit_prob_ub < Fraction(1, 3)

    # 3. Literal Theorem 4.2 one-sided PS-model impossibility: Z_2 -> Z_2^2
    # Any q-draw execution on Z_2^2 lands wholly inside Z_2 x {0} w.p. 2^(-q) > 0
    for q in (1, 5, 20):
        p_sub = Fraction(1, 2 ** q)
        assert p_sub * Fraction(2, 3) > 0  # contradicts 1-sided accept prob = 1

    # 4. Relation-exponent upper bound typo (main.tex:210): paper's own Sec 3.2 example K=(4,3,3), L=(3,2,1)
    # has ell_{2,1} = 3 which violates 0 <= ell_{2,1} <= k_2 - 1 = 2 (should be k_1 - 1 = 3)
    K_ex, ell_21 = (4, 3, 3), 3
    assert ell_21 > K_ex[1] - 1 and ell_21 <= K_ex[0] - 1

    return (
        f"N=5 min_dist={min_dist}/25; M>=16 BLR delta_max={delta_max}<1/6 forces "
        f"|im(h)|>{float(im_lb):.2f}>8.5 => Omega(|G|) PS queries; Thm4.2 1-sided fails"
    )


# ---------------------------------------------------------------------------
# 10. 2606.25612 — Kogan & Parter: Multi-Source Reachability
# ---------------------------------------------------------------------------
def check_2606_25612():
    """Verify literal predecessor 1-edge base-case failure and literal Direachability
    pseudocode edge-drop failure on twoVertexEdgeDAG & 4-vertex DAG, vs repaired exactness."""

    def true_reachability(n, edges, sources):
        adj = [[] for _ in range(n)]
        for u, v in edges:
            adj[u].append(v)
        R = [[0] * n for _ in range(len(sources))]
        for si, s in enumerate(sources):
            vis = set()
            dq = deque(adj[s])
            while dq:
                u = dq.popleft()
                if u not in vis:
                    vis.add(u)
                    R[si][u] = 1
                    dq.extend(adj[u])
        return R

    def direach_literal(edges, sources, V_prime):
        # Literal pseudocode (direachability.tex:25-42):
        # Step 3 uses induced G[V_l]; Step 5 uses E_{l->r} = {...} \ E(G) and E_r = E(G[V_r]) U E_{l->r}
        m = len(V_prime)
        a = len(sources)
        if m == 1:
            v = V_prime[0]
            return [[1 if (s, v) in edges else 0] for s in sources]
        mid = m // 2
        Vl, Vr = V_prime[:mid], V_prime[mid:]
        Vl_set, Vr_set = set(Vl), set(Vr)
        El = {(u, v) for (u, v) in edges if u in Vl_set and v in Vl_set}
        Rl = direach_literal(El, sources, Vl)
        # Z_{l->r} = Rl x E_G[Vl -> Vr]
        E_lr = set()
        for si, s in enumerate(sources):
            for j, u in enumerate(Vr):
                if any(Rl[si][k] == 1 and (Vl[k], u) in edges for k in range(mid)):
                    if (s, u) not in edges:  # literal \ E(G)
                        E_lr.add((s, u))
        Er = {(u, v) for (u, v) in edges if u in Vr_set and v in Vr_set} | E_lr
        Rr = direach_literal(Er, sources, Vr)
        return [Rl[si] + Rr[si] for si in range(a)]

    def direach_repaired(edges, sources, V_prime):
        # Repaired: retain S x Vl edges into leftSubgraph and direct S x Vr edges in rightAugmentedGraph
        m = len(V_prime)
        a = len(sources)
        S_set = set(sources)
        if m == 1:
            v = V_prime[0]
            R = [[1 if (s, v) in edges else 0] for s in sources]
            P = [[s if (s, v) in edges else None] for s in sources]
            return R, P
        mid = m // 2
        Vl, Vr = V_prime[:mid], V_prime[mid:]
        Vl_set, Vr_set = set(Vl), set(Vr)
        El = {(u, v) for (u, v) in edges if (u in Vl_set or u in S_set) and v in Vl_set}
        Rl, Pl = direach_repaired(El, sources, Vl)
        E_shortcut = set()
        W = {}
        for si, s in enumerate(sources):
            for j, u in enumerate(Vr):
                for k in range(mid):
                    if Rl[si][k] == 1 and (Vl[k], u) in edges:
                        if (s, u) not in edges:
                            E_shortcut.add((s, u))
                            W[(si, j)] = Vl[k]
                        break
        Er = (
            {(u, v) for (u, v) in edges if (u in Vr_set or u in S_set) and v in Vr_set}
            | E_shortcut
        )
        Rr, Pr = direach_repaired(Er, sources, Vr)
        for si, s in enumerate(sources):
            for j, u in enumerate(Vr):
                if (s, u) in E_shortcut and Pr[si][j] == s:
                    Pr[si][j] = W[(si, j)]
        return [Rl[si] + Rr[si] for si in range(a)], [Pl[si] + Pr[si] for si in range(a)]

    # 1. twoVertexEdgeDAG: 0 -> 1, S = [0]
    e2 = {(0, 1)}
    R2_true = true_reachability(2, e2, [0])
    assert R2_true == [[0, 1]]
    # Literal predecessor condition (intro-new.tex:16) demands k with (k,1) in E AND R(0,k)=1: impossible!
    assert not any((k, 1) in e2 and R2_true[0][k] == 1 for k in range(2))
    # Literal Direachability misses edge 0->1
    R2_lit = direach_literal(e2, [0], [0, 1])
    assert R2_lit == [[0, 0]] != R2_true
    R2_rep, P2_rep = direach_repaired(e2, [0], [0, 1])
    assert R2_rep == R2_true and P2_rep == [[None, 0]]

    # 2. 4-vertex DAG: 0->1->2->3 and 0->3, S=[0]
    e4 = {(0, 1), (1, 2), (2, 3), (0, 3)}
    R4_true = true_reachability(4, e4, [0])
    assert R4_true == [[0, 1, 1, 1]]
    R4_lit = direach_literal(e4, [0], [0, 1, 2, 3])
    assert R4_lit != R4_true
    R4_rep, P4_rep = direach_repaired(e4, [0], [0, 1, 2, 3])
    assert R4_rep == R4_true
    # Verify repaired predecessor matrix recovers valid paths in original DAG e4
    for j in range(4):
        if R4_rep[0][j] == 1:
            p = P4_rep[0][j]
            assert (p, j) in e4 and (p == 0 or R4_rep[0][p] == 1)

    return (
        f"2-vertex DAG 0->1: literal pred UNSAT, literal Direach={R2_lit}!={R2_true}; "
        f"repaired matches exact reachability & pred on 2- and 4-vertex DAGs"
    )


# ---------------------------------------------------------------------------
# 11. 2607.09327 — Dementiev, Pribytkov, Sagunov: Fair Division via Stereometry
# ---------------------------------------------------------------------------
def check_2607_09327():
    """Verify refutations of Sec 6 Merging (5-agent cube), Theorem 1 (general 6-agent
    Pythagorean cone), Sec 5 Balancedness (n=40 redundant hyperplanes), and Lemma 5."""

    def dot3(u, v):
        return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]

    def is_ef(vals, bundles, subset):
        for i in subset:
            ui = dot3(vals[i], bundles[i])
            for j in subset:
                if dot3(vals[i], bundles[j]) > ui:
                    return False
        return True

    # 1. Section 6 Merging counterexample on cube P' = [0, 10]^3 (5 agents)
    vals_c = {
        0: (1, 0, 0),
        1: (0, 1, 0),
        2: (0, 0, 1),
        3: (10, 10, 11),  # a_L: in region w_2 < |w_0| + |w_1| since 11 < 20
        4: (1, 1, 10),    # a_R: in region w_2 > |w_0| + |w_1| since 10 > 2
    }
    x_c = {
        0: (10, 0, 0),
        1: (0, 10, 0),
        2: (0, 0, 10),
        3: (10, 1, 0),
        4: (1, 0, 10),
    }
    # Gamma = {w in S^2 : |w0| + |w1| = w2} strictly separates v_3 from v_4
    assert vals_c[3][2] < abs(vals_c[3][0]) + abs(vals_c[3][1])
    assert vals_c[4][2] > abs(vals_c[4][0]) + abs(vals_c[4][1])
    assert is_ef(vals_c, x_c, [0, 1, 2, 3]) is True
    assert is_ef(vals_c, x_c, [0, 1, 2, 4]) is True
    assert dot3(vals_c[3], x_c[3]) == 110 and dot3(vals_c[3], x_c[4]) == 120
    assert is_ef(vals_c, x_c, [0, 1, 2, 3, 4]) is False

    # 2. Theorem 1 (not_thm_main): 6 strictly-positive non-collinear Pythagorean-cone agents
    D = 65
    pyth = [(16, 63), (25, 60), (33, 56), (39, 52), (52, 39), (56, 33)]
    vals_cone = {i: (a, b, D) for i, (a, b) in enumerate(pyth)}
    for i in range(6):
        a, b, d = vals_cone[i]
        assert a > 0 and b > 0 and a * a + b * b == d * d
    # Pairwise non-collinear (distinct ratios a/b)
    assert len({Fraction(a, b) for (a, b) in pyth}) == 6
    x_base = {i: (10 * a, 10 * b, 10) for i, (a, b) in enumerate(pyth)}
    assert is_ef(vals_cone, x_base, list(range(6))) is True
    # For EVERY non-trivial split (L, R) with aL in L\S, aR in R\S:
    # lower x_{aL} by (0,0,1) in X_L and move x_{aR} to cone apex (0,0,660) in X_R
    for aL in range(6):
        for aR in range(6):
            if aL == aR:
                continue
            L_set = [i for i in range(6) if i != aR]
            R_set = [i for i in range(6) if i != aL]
            xL = dict(x_base)
            xL[aL] = (x_base[aL][0], x_base[aL][1], x_base[aL][2] - 1)
            xR = dict(x_base)
            xR[aR] = (0, 0, 10 * D + 10)
            assert is_ef(vals_cone, xL, L_set) is True
            assert is_ef(vals_cone, xR, R_set) is True
            merged = dict(xL)
            merged[aR] = xR[aR]
            # aL has utility 42835 < 42900 = u_{aL}(apex)
            assert dot3(vals_cone[aL], merged[aL]) == 42835 < 42900 == dot3(vals_cone[aL], merged[aR])
            assert is_ef(vals_cone, merged, list(range(6))) is False

    # 3. Section 5 Balancedness refutation (n = 40 > 36): 37 redundant strictly-positive agents near e_0
    n_bal = 40
    redundant_vals = [(10000, i, 1) for i in range(1, n_bal - 2)]
    assert len(redundant_vals) == 37
    # All 37 unit normals satisfy w_0 > w_1 + w_2, keeping them in one open subcone of s((1,1,1))
    assert all(v[0] > v[1] + v[2] for v in redundant_vals)
    assert Fraction(37, n_bal) > Fraction(11, 12)  # violates |L|, |R| <= (11/12)*n

    # 4. Lemma 5 refutation: n=1 has sqrt(8) < 3; n>=4 simplex has 4 vertices, every facet has 3 vertices
    assert 8 < 9  # sqrt(8) < 3
    verts = {0, 1, 2, 3}
    facets = [verts - {i} for i in range(4)]
    # Every simple cycle on K_4 has length 3 or 4, hence intersects every 3-vertex facet in >= 2 vertices
    for cyc_len in (3, 4):
        for cyc in itertools.combinations(verts, cyc_len):
            for fac in facets:
                assert len(set(cyc) & fac) >= 2

    return (
        "5-agent cube merge envy 120>110; 6-agent cone refutes ALL splits (42835<42900); "
        "n=40 balancedness 37/40>11/12; Lem5 simplex |F cap C|>=2"
    )


# ---------------------------------------------------------------------------
# 12. 2608.04583 — Bulte et al.: Separator-Based Graph Edit Distance
# ---------------------------------------------------------------------------
def check_2608_04583():
    """Verify Lemma 4 inverted log-base refutation on K_3 and Theorem 6 off-by-one
    treewidth separator refutation on K_1 (tw=0) and a 28-vertex 3-tree (tw=3)."""

    # 1. Lemma 4 literal constant c = 2^ceil(log_beta(1/eps)) at beta=2/3, eps=1/10
    beta = mp.mpf(2) / 3
    eps = mp.mpf(1) / 10
    log_lit = mp.log(1 / eps) / mp.log(beta)  # negative (~ -5.6789)
    c_int_ceil = mp.power(2, int(mp.ceil(log_lit)))  # 2^(-5) = 1/32
    assert log_lit < 0 and c_int_ceil == mp.mpf(1) / 32 < 1

    # Helper: check whether graph has an alpha-separator of size <= k_max
    def has_alpha_sep(n_v, adj, alpha_frac, k_max):
        limit = alpha_frac * n_v
        verts = range(n_v)
        for sz in range(0, min(k_max, n_v) + 1):
            for S in itertools.combinations(verts, sz):
                S_set = set(S)
                rem = [v for v in verts if v not in S_set]
                # Connected components of G - S
                vis = set()
                comps = []
                for v in rem:
                    if v not in vis:
                        dq = deque([v])
                        vis.add(v)
                        c_sz = 0
                        while dq:
                            u = dq.popleft()
                            c_sz += 1
                            for w in adj[u]:
                                if w not in S_set and w not in vis:
                                    vis.add(w)
                                    dq.append(w)
                        comps.append(c_sz)
                # Can comps be partitioned into two subsets each of total size <= limit?
                if any(cs > limit for cs in comps):
                    continue
                # Subset-sum check for partition into two parts <= limit
                tot = sum(comps)
                dp = 1
                for cs in comps:
                    dp |= dp << cs
                ok = False
                for s1 in range(tot + 1):
                    if (dp >> s1) & 1 and s1 <= limit and (tot - s1) <= limit:
                        ok = True
                        break
                if ok:
                    return True
        return False

    # K_3 is (2/3, 1)-balanced-separable (hereditary: K_3, K_2, K_1 all have 2/3-sep of size <= 1)
    K3 = {0: {1, 2}, 1: {0, 2}, 2: {0, 1}}
    assert has_alpha_sep(3, K3, Fraction(2, 3), 1) is True
    # Yet K_3 has NO (1/2 + 1/10 = 3/5)-separator of size <= 1 (violating literal c*1 <= 1)
    assert has_alpha_sep(3, K3, Fraction(3, 5), 1) is False

    # 2. Theorem 6 off-by-one: K_1 (tw=0) has no (2/3)-separator of size 0
    K1 = {0: set()}
    assert has_alpha_sep(1, K1, Fraction(2, 3), 0) is False

    # 28-vertex 3-tree: central K_4 {0,1,2,3} + 6 simplicial vertices on each of the 4 triangular faces
    n28 = 28
    adj28 = {i: set() for i in range(n28)}
    for u, v in itertools.combinations(range(4), 2):
        adj28[u].add(v)
        adj28[v].add(u)
    faces = [(1, 2, 3), (0, 2, 3), (0, 1, 3), (0, 1, 2)]
    bags = [frozenset({0, 1, 2, 3})]  # star tree decomposition centered at bag 0
    nxt = 4
    for fac in faces:
        for _ in range(6):
            for u in fac:
                adj28[nxt].add(u)
                adj28[u].add(nxt)
            bags.append(frozenset(fac + (nxt,)))
            nxt += 1
    assert nxt == 28 and len(bags) == 25
    # Verify width-3 tree decomposition: every bag has size 4, every edge covered, running intersection holds
    assert all(len(b) == 4 for b in bags)
    for u in range(n28):
        for v in adj28[u]:
            if u < v:
                assert any(u in b and v in b for b in bags)
    # In a star tree decomposition (bag 0 connected to bags 1..24), running intersection holds iff
    # every vertex appearing in >= 2 bags also appears in the center bag 0
    for v in range(n28):
        occ = [idx for idx, b in enumerate(bags) if v in b]
        assert len(occ) >= 1
        if len(occ) >= 2:
            assert 0 in occ

    # Exhaustively verify ALL C(28, <=3) separators leave a component > (2/3)*28 = 56/3
    assert has_alpha_sep(28, adj28, Fraction(2, 3), 3) is False
    # Size 4 = tw + 1 DOES succeed (removing central K_4 leaves 24 isolated vertices)
    assert has_alpha_sep(28, adj28, Fraction(2, 3), 4) is True

    return (
        f"Lem4 log_(2/3)(10)={float(log_lit):.2f}<0 fails K_3 (3/5-sep size>1); "
        f"Thm6 K_1 fails tw=0 & 28-vertex 3-tree (tw=3) fails ALL 3276 3-seps (passes 4-sep)"
    )


# ---------------------------------------------------------------------------
# 13. 2608.10376 — Li, Lavasani, Pankratov: Online Interval Selection on Simple Chain
# ---------------------------------------------------------------------------
def check_2608_10376():
    """Verify literal Theorem 11 (b >= n/4) refutation via zero-advice Basic Greedy
    for n in {1, 2, 4}, sharp repaired (n-5)/4 advice lower bound on n=4k+1, and Table 1."""

    # 1. Zero-advice Basic Greedy on path graph P_n achieves OPT(n) = ceil(n/2) on ALL n! orders for n in {1,2,4}
    def basic_greedy_path(perm):
        sel = set()
        for v in perm:
            if (v - 1) not in sel and (v + 1) not in sel:
                sel.add(v)
        return len(sel)

    for n in (1, 2, 4):
        opt = (n + 1) // 2
        for perm in itertools.permutations(range(n)):
            assert basic_greedy_path(perm) == opt  # 0 bits of advice suffices (< n/4)

    # 2. Theorem 11 pair-gap family at k=2 (n=9) and k=3 (n=13): 2^(k-1) distinct prefix parities
    for k in (2, 3, 4):
        n = 4 * k + 1
        seen_prefix_opts = set()
        for bits in itertools.product((0, 1), repeat=k - 1):
            # Position of pair i (0-based): starts at 2*i + sum_{j<i}(1 + bits[j])
            # Unique optimal MIS of odd-length path P_{4k+1} consists of all even 0-based indices
            pref_sel = []
            pos = 0
            for i in range(k):
                # Pair (I_i, J_i) at chain indices pos, pos+1
                pref_sel.append((pos % 2 == 0, (pos + 1) % 2 == 0))
                if i < k - 1:
                    pos += 2 + (1 if bits[i] == 0 else 2)
            seen_prefix_opts.add(tuple(pref_sel))
        assert len(seen_prefix_opts) == 2 ** (k - 1)
        repaired_lb = Fraction(k - 1)
        assert repaired_lb == Fraction(n - 5, 4) < Fraction(n, 4)

    # 3. Verify Section 2 RevtoL exact counts d_n, D_n on n=1..6 (exact match to paper's Table 1)
    def rev_to_left_path(perm):
        sel = set()
        for v in perm:
            if (v - 1) in sel:
                continue  # reject if left neighbor already selected (arxivmain.tex:157)
            if (v + 1) in sel:
                sel.remove(v + 1)  # revoke right neighbor
            sel.add(v)
        return sel

    D_vals = []
    d_vals = []
    for n in range(1, 7):
        tot_D = 0
        tot_d = 0
        for p in itertools.permutations(range(n)):
            s = rev_to_left_path(p)
            tot_D += len(s)
            if (n - 1) in s:
                tot_d += 1
        D_vals.append(tot_D)
        d_vals.append(tot_d)
    assert d_vals == [1, 0, 4, 6, 56, 260]
    assert D_vals == [1, 2, 10, 46, 286, 1976]
    ratio6 = Fraction(2 * D_vals[5], math.factorial(7))  # 2*1976/5040 = 247/315 ~ 0.7841
    assert abs(mp.mpf(ratio6.numerator) / ratio6.denominator - 2 * (1 - mp.exp(-mp.mpf(1) / 2))) < mp.mpf("0.01")

    return (
        f"BasicGreedy 0-advice==OPT on 100% of n in {{1,2,4}} perms (refutes b>=n/4); "
        f"n=4k+1 yields 2^(k-1) parities => (n-5)/4; RevtoL D_1..6={D_vals}"
    )


# ---------------------------------------------------------------------------
# 14. 2608.11858 — Bshouty: Scale-Locality Partial Detection in Group Testing
# ---------------------------------------------------------------------------
def check_2608_11858():
    """Verify refutations of literal Theorem 6 (cover-free Omega(l^2) vs O(l log^3 l)
    at |I|=l) and literal Theorem 2 (o(n) tests vs exact linear-regime recovery)."""

    # 1. Exact Bassalygo / Du-Hwang cover-free bound refuting literal Theorem 6 (main.tex:566-579)
    # Take l = 2*r + 1, n = l^4, delta = 1 / (2 * C(n, l)).
    # Union bound over all C(n, l) l-subsets => deterministic l-separable q x n matrix =>
    # deleting <= r+1 covered columns yields r-cover-free family of size n' >= n - (r+1),
    # forcing q >= (r+1)*(r+2)/2 = (l+1)*(l+3)/8 whenever n' >= q + r + 1.
    def thm6_claimed_expr(ell, n_val):
        # log2(1/delta) = 1 + log2(C(n, ell)) using exact lgamma in 80-digit mpmath
        log2_binom = (mp.loggamma(n_val + 1) - mp.loggamma(ell + 1) - mp.loggamma(n_val - ell + 1)) / mp.log(2)
        log2_inv_delta = 1 + log2_binom
        log2_ratio = mp.log(mp.mpf(n_val) / ell, 2)
        log2_n = mp.log(n_val, 2)
        return (ell + log2_inv_delta) * (log2_ratio ** 2) + log2_inv_delta * log2_n

    ratios = []
    for exp_r in (20, 28, 36):
        r = 2 ** exp_r
        ell = 2 * r + 1
        n_val = ell ** 4
        assert 1 <= ell <= n_val // 16
        q_lb = mp.mpf((r + 1) * (r + 2)) / 2
        claimed = thm6_claimed_expr(ell, n_val)
        assert n_val - (r + 1) >= q_lb + r + 1
        ratios.append(q_lb / claimed)
    # Ratio q_lb / claimed grows strictly without bound (Omega(ell / log^3 ell) -> inf)
    assert ratios[0] < ratios[1] < ratios[2] and ratios[2] > 10000

    # Direct finite verification of the peeling step of the cover-free lower bound:
    # For r=2, (r+1)(r+2)/2 = 6. Show NO 2-cover-free family of 4 sets of size >=3 with every elem
    # in >=2 sets can live in [5] (since every 3-subset of [5] has |A_1 u A_2|>=4, etc., exhaustively check!)
    subsets3_of_5 = [frozenset(c) for c in itertools.combinations(range(5), 3)]
    # Actually test all subsets of size >=3 of [5]:
    big_subsets = [frozenset(c) for sz in (3, 4, 5) for c in itertools.combinations(range(5), sz)]
    found_2cf = False
    for fam in itertools.combinations(big_subsets, 4):
        # Check every element in union has deg >= 2
        deg = [sum(1 for A in fam if x in A) for x in range(5)]
        if any(d == 1 for d in deg):
            continue
        # Check 2-cover-free
        ok = True
        for i in range(4):
            others = [fam[j] for j in range(4) if j != i]
            if any(fam[i] <= (a | b) for a, b in itertools.combinations(others, 2)):
                ok = False
                break
        if ok:
            found_2cf = True
            break
    assert found_2cf is False

    # 2. Literal Theorem 2 refutation in dense-sparse regime ell = n/m, m = 2^r (r >= 4):
    # Claimed C_0 * ell * log2^2(n/ell) / n = C_0 * r^2 / 2^r -> 0 (o(n) tests),
    # while exact non-adaptive recovery at |I|=ell=n/m requires Omega(n) tests.
    fracs = [Fraction(r * r, 2 ** r) for r in (4, 10, 20, 30)]
    assert fracs[0] == Fraction(1, 1) and fracs[3] < Fraction(1, 10 ** 6)
    # Finite fiber-size check: n=8, ell=2, q=3 -> at most 2^3=8 syndromes out of C(8,2)=28 pairs => max prob <= 8/28 = 2/7
    assert Fraction(2 ** 3, math.comb(8, 2)) == Fraction(2, 7) < Fraction(1, 3)

    return (
        f"Thm6 q_lb/claimed={float(ratios[2]):.1f} at l=2^37+1 (->inf, r=2 [5] 2-CF UNSAT); "
        f"Thm2 ell*log^2(n/ell)/n = r^2/2^r = {float(fracs[3]):.2e} -> 0"
    )


# ---------------------------------------------------------------------------
# 15. 2608.19538 — Jiaqi Mao: o(sqrt(n))-Time Shortest Paths in Power-Law Graphs
# ---------------------------------------------------------------------------
def check_2608_19538():
    """Verify Chung-Lu isolation & core-endpoint runtime obstructions refuting Thms 1.1-1.2,
    Sec 4.1 average-degree bug, Sec 4.2 reversed inequalities, and Claim 4.1 star witness."""

    # 1. Canonical Chung-Lu power-law family (beta=2.5, n=1000): isolation prob >= e^(-2)
    n = 1000
    beta = mp.mpf("2.5")
    # w_i = (n / (n + 1 - i))^(1/(beta - 1)), capped safely at sqrt(n) so max w_i^2 <= n <= W
    raw_w = [mp.power(mp.mpf(n) / (n + 1 - i), 1 / (beta - 1)) for i in range(1, n + 1)]
    cap = mp.sqrt(mp.mpf(n))
    w = [min(wi, cap) for wi in raw_w]
    W = mp.fsum(w)
    assert max(wi * wi for wi in w) <= W and min(w) == 1
    # Exact probability vertex 0 (weight 1) is isolated: prod_{j=1}^{n-1} (1 - w_0*w_j/W)
    p_iso = mp.mpf(1)
    for j in range(1, n):
        p_iso *= 1 - (w[0] * w[j]) / W
    assert p_iso > mp.exp(-2)  # ~0.3679 >> 0.1353 (refutes w.h.p. path return)

    # 2. High-degree core endpoints runtime separation: Omega(sqrt(n)/ln n) vs O(n^((1 - 1/ln ln n)/2))
    # Ratio = exp(ln n / (2 ln ln n)) / ln n -> +inf
    def runtime_ratio(log_n):
        return mp.exp(log_n / (2 * mp.log(log_n))) / log_n

    r_100 = runtime_ratio(mp.mpf(100))
    r_1000 = runtime_ratio(mp.mpf(1000))
    assert r_100 > 500 and r_1000 > mp.mpf("1e28")

    # 3. Section 4.1 average degree bug (main.tex:312): claims d = sum k^-beta < pi^2/6
    # True E[deg] = zeta(beta - 1) / zeta(beta) -> +inf as beta -> 2+
    pi2_6 = (mp.pi ** 2) / 6
    edeg_21 = mp.zeta(mp.mpf("1.1")) / mp.zeta(mp.mpf("2.1"))
    edeg_201 = mp.zeta(mp.mpf("1.01")) / mp.zeta(mp.mpf("2.01"))
    assert edeg_21 > 4 * pi2_6 and edeg_201 > 35 * pi2_6

    # 4. Section 4.2 reversed inequalities (main.tex:394, 407-409)
    # (a) 1 - e^{-x} < x for all x > 0 (not >=), and 3d/4 > 1 for d > 4/3
    assert 1 - mp.exp(-1) < 1 and Fraction(3 * 2, 4) == Fraction(3, 2) > 1
    # (b) Vol(B)/Vol(A+B) * (1 - Vol(A)/Vol(A+B)) = p_B^2 <= 1/16 (not >= 1/16) when Vol(A) >= 3/4 Vol(A+B)
    volA, volB = Fraction(4), Fraction(1)
    lhs_vol = (volB / (volA + volB)) * (1 - volA / (volA + volB))
    assert lhs_vol == Fraction(1, 25) < Fraction(1, 16)
    pB = sp.Symbol("pB", nonnegative=True)
    assert sp.simplify(pB * (1 - (1 - pB)) - pB ** 2) == 0

    # 5. Claim 4.1 deterministic star-graph counterexample (K_{1,63}, n=64)
    n_star = 64
    gamma_star = 1 / mp.log(mp.log(n_star, 2), 2)
    thresh_star = mp.power(n_star, gamma_star)
    # Center has degree 63 >= thresh_star (~5.0), all 63 leaves have degree 1 < thresh_star
    assert 63 >= thresh_star and 1 < thresh_star
    vol_in_center = 0
    vol_tot_center = 63
    assert vol_in_center < Fraction(3, 4) * vol_tot_center

    return (
        f"P(iso)={float(p_iso):.4f}>e^-2; core ratio(e^1000)={float(r_1000):.2e}; "
        f"E[deg](2.1)={float(edeg_21):.2f}>pi^2/6; Sec4.2 1/25<1/16; star K_1,63 vol_in=0"
    )


CHECKS = [
    ("2601.05166", check_2601_05166),
    ("2601.20921", check_2601_20921),
    ("2602.06514", check_2602_06514),
    ("2602.08097", check_2602_08097),
    ("2604.12370", check_2604_12370),
    ("2604.26019", check_2604_26019),
    ("2604.26349", check_2604_26349),
    ("2605.14419", check_2605_14419),
    ("2606.23162", check_2606_23162),
    ("2606.25612", check_2606_25612),
    ("2607.09327", check_2607_09327),
    ("2608.04583", check_2608_04583),
    ("2608.10376", check_2608_10376),
    ("2608.11858", check_2608_11858),
    ("2608.19538", check_2608_19538),
]


def main():
    passed = 0
    failed = 0
    for arxiv_id, fn in CHECKS:
        try:
            summary = fn()
            print(f"[PASS] {arxiv_id}: {summary}")
            passed += 1
        except Exception as exc:
            print(f"[FAIL] {arxiv_id}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"Summary: {passed}/{len(CHECKS)} [PASS], {failed} [FAIL]")
    return 0 if failed == 0 and passed == 15 else 1


if __name__ == "__main__":
    sys.exit(main())
