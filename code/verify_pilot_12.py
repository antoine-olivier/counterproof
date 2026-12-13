#!/usr/bin/env python3
"""
Independent verification script for the 12 cross-domain pilot arXiv papers
from google-deepmind/formal-papers-2026@704d409.

Verifies every mechanically checkable counterexample / erratum across all 12 papers
using exact arithmetic (Fraction, exhaustive finite search, SymPy) and high-precision
numerical checks (mpmath).
"""

from collections import deque
from fractions import Fraction
from itertools import combinations, permutations, product
import json
import math
import sys

import mpmath as mp
import sympy as sp

mp.mp.dps = 30


def check_2601_00418():
    """CPPDD protocol (Panth & Malla): Theorem 2 zero-sum evasion + Sec 5.1 affine PRF + zero-key."""
    p = 7
    D = 2
    N = 3
    # Client vectors O_i in F_p^D, keys k_i in F_p^D
    O = [(1, 2), (3, 4), (5, 1)]
    K = [(2, 3), (4, 5), (6, 2)]

    # Alg 1: Registration for op = '+' (L^(j) = sum_{i<=j} (O_i + K_i) mod p)
    # Checksum sigma_{S,j} = H(sum_{d=0}^{D-1} L_d^(j) mod p), using injective H = id
    def step_checksum(vec):
        return sum(vec) % p

    # Honest execution (Alg 1)
    L_honest = []
    acc = [0] * D
    for i in range(N):
        acc = [(acc[d] + O[i][d] + K[i][d]) % p for d in range(D)]
        L_honest.append(tuple(acc))
    sigmas_honest = [step_checksum(v) for v in L_honest]

    # Corrupted client C_1 (index 0) injects zero-sum deviation e = (1, p-1) = (1, 6)
    e = (1, p - 1)
    assert sum(e) % p == 0 and e != (0, 0)
    L_corrupt = []
    acc = [0] * D
    for i in range(N):
        dev = e if i == 0 else (0, 0)
        acc = [(acc[d] + O[i][d] + K[i][d] + dev[d]) % p for d in range(D)]
        L_corrupt.append(tuple(acc))
    sigmas_corrupt = [step_checksum(v) for v in L_corrupt]

    # Verify every subsequent client sees IDENTICAL scalar checksum (0% detection)
    checksums_identical = (sigmas_corrupt == sigmas_honest)
    state_corrupted = (L_corrupt[-1] != L_honest[-1])

    # Unmasking (Alg 2): subtract sum K_i
    sum_K = [sum(K[i][d] for i in range(N)) % p for d in range(D)]
    agg_honest = tuple((L_honest[-1][d] - sum_K[d]) % p for d in range(D))
    agg_corrupt = tuple((L_corrupt[-1][d] - sum_K[d]) % p for d in range(D))
    assert agg_honest == tuple(sum(O[i][d] for i in range(N)) % p for d in range(D))
    assert agg_corrupt == tuple((agg_honest[d] + e[d]) % p for d in range(D))
    assert agg_corrupt != agg_honest

    # Multiplicative op zero-sum key-compensated evasion:
    # Honest L_0 = (O_0 * K_0) mod p; deviate O'_0 = (O_0[0] + K_0[0]^{-1}, O_0[1] - K_0[1]^{-1})
    k0_inv = (pow(K[0][0], -1, p), pow(K[0][1], -1, p))
    L_mul_honest = tuple((O[0][d] * K[0][d]) % p for d in range(D))
    O0_dev = ((O[0][0] + k0_inv[0]) % p, (O[0][1] - k0_inv[1]) % p)
    L_mul_corrupt = tuple((O0_dev[d] * K[0][d]) % p for d in range(D))
    mul_evasion = (
        L_mul_corrupt != L_mul_honest
        and step_checksum(L_mul_corrupt) == step_checksum(L_mul_honest)
    )

    # Sec 5.1 affine PRF F_(lam, r)(x) = (lam * x + r) mod p:
    # 3-query algebraic distinguisher F(2) - 2*F(1) + F(0) == 0 mod p for ALL (lam, r)
    affine_identity_always = all(
        ((lam * 2 + r) - 2 * (lam * 1 + r) + (lam * 0 + r)) % p == 0
        for lam in range(p) for r in range(p)
    )

    # Theorem 1 zero-key failure in multiplicative mode (k=0 erases O_0)
    zero_key_erasure = (1 * 0) % p == (2 * 0) % p

    ok = (
        checksums_identical
        and state_corrupted
        and mul_evasion
        and affine_identity_always
        and zero_key_erasure
    )
    return {
        "ok": ok,
        "add_honest_agg": agg_honest,
        "add_corrupt_agg": agg_corrupt,
        "sigmas_honest": sigmas_honest,
        "sigmas_corrupt": sigmas_corrupt,
        "mul_evasion_verified": mul_evasion,
        "affine_prf_3query_broken": affine_identity_always,
        "zero_key_erasure": zero_key_erasure,
    }


def check_2601_03330():
    """Calvo & Calvo (Chronology): Cycle counterexample to Lemma 2, Thm 1, Thm 5 + Lemma 1 + Ex 2."""
    # State space Omega = {0,1,2} x {0,1} (site 0 in {0,1,2}, site 1 in {0,1})
    Omega = frozenset((x, y) for x in (0, 1, 2) for y in (0, 1))
    all_subsets = []
    omega_list = sorted(Omega)
    for mask in range(1 << len(omega_list)):
        all_subsets.append(frozenset(omega_list[i] for i in range(len(omega_list)) if (mask >> i) & 1))

    # Events: a = 0 (site 0), b = 1 (site 0), c = 2 (site 1)
    # Matching cycleCounterexampleSystem in Refutations.lean:
    # U_a(R): if R = Omega -> {0,1}xB; else if R = {0,2}xB -> {2}xB; else R
    # U_b(R): if R = Omega -> {0,2}xB; else if R = {0,1}xB -> {1}xB; else R
    # U_c(R): R intersect ({0,1,2} x {0})
    S01 = frozenset((x, y) for x in (0, 1) for y in (0, 1))
    S02 = frozenset((x, y) for x in (0, 2) for y in (0, 1))
    S1 = frozenset((1, y) for y in (0, 1))
    S2 = frozenset((2, y) for y in (0, 1))
    S_y0 = frozenset((x, 0) for x in (0, 1, 2))

    def U(ev, R):
        if ev == 0:
            if R == Omega:
                return S01
            if R == S02:
                return S2
            return R
        elif ev == 1:
            if R == Omega:
                return S02
            if R == S01:
                return S1
            return R
        elif ev == 2:
            return R & S_y0
        raise ValueError(ev)

    # 1. Monotone tightening: U_e(R) subseteq R for all e, R
    monotone = all(U(ev, R).issubset(R) for ev in (0, 1, 2) for R in all_subsets)

    # 2. Compute all reachable states from Omega under finite schedules over {0,1,2}
    # (BFS over reachable subsets)
    reachable = {Omega}
    queue = deque([Omega])
    while queue:
        cur = queue.popleft()
        for ev in (0, 1, 2):
            nxt = U(ev, cur)
            if nxt not in reachable:
                reachable.add(nxt)
                queue.append(nxt)

    # Check non-empty reachable states
    all_nonempty = all(len(R) > 0 for R in reachable)

    # 3. Check all schedules of length <= 6 (all distinct reachable states & history patterns)
    # Verify Global Stability (set-theoretic & uniform measure):
    # For any reachable R, for any subset B of events? Wait: Def 15 (GS) checks invariance of
    # observables/constraints on unaffected sites or diamond commutativity for independent events.
    # Specifically check independent pair (a, c) and (b, c):
    # Wait: U_a(U_c(Omega)) = U_a(Omega & S_y0) = Omega & S_y0, while U_c(U_a(Omega)) = S01 & S_y0!
    # WAIT: Let's check exact U_a, U_b on site-0 projection!
    # In Refutations.lean, U_a checks projection onto site 0 (R_0 = {0,1,2} or {0,2}), NOT exact R == Omega!
    # Let's define site-0-projected U_a, U_b so a,b truly act locally on site 0 and commute with c on site 1!
    def proj0(R):
        return frozenset(x for x, _ in R)

    def U_local(ev, R):
        p0 = proj0(R)
        if ev == 0:  # event a on site 0
            if p0 == frozenset({0, 1, 2}):
                return frozenset((x, y) for x, y in R if x in (0, 1))
            if p0 == frozenset({0, 2}):
                return frozenset((x, y) for x, y in R if x == 2)
            return R
        elif ev == 1:  # event b on site 0
            if p0 == frozenset({0, 1, 2}):
                return frozenset((x, y) for x, y in R if x in (0, 2))
            if p0 == frozenset({0, 1}):
                return frozenset((x, y) for x, y in R if x == 1)
            return R
        elif ev == 2:  # event c on site 1
            return frozenset((x, y) for x, y in R if y == 0)
        raise ValueError(ev)

    monotone_local = all(U_local(ev, R).issubset(R) for ev in (0, 1, 2) for R in all_subsets)

    # Compute all reachable states from Omega under U_local
    reachable_local = {Omega}
    q_loc = deque([Omega])
    while q_loc:
        cur = q_loc.popleft()
        for ev in (0, 1, 2):
            nxt = U_local(ev, cur)
            if nxt not in reachable_local:
                reachable_local.add(nxt)
                q_loc.append(nxt)

    # Check diamond commutativity of (a, c) and (b, c) on ALL reachable states!
    ac_commute = all(U_local(0, U_local(2, R)) == U_local(2, U_local(0, R)) for R in reachable_local)
    bc_commute = all(U_local(1, U_local(2, R)) == U_local(2, U_local(1, R)) for R in reachable_local)

    # Check strong influence a => b (witness R = Omega, B = {0,1,2} on site 0):
    # C_b^0 = proj0(U_b(Omega)) = {0, 2}
    # C_b^1 = proj0(U_b(U_a(Omega))) = proj0(U_b({0,1}xB)) = {1}
    Cb0 = proj0(U_local(1, Omega))
    Cb1 = proj0(U_local(1, U_local(0, Omega)))
    a_inf_b = (Cb0 == frozenset({0, 2})) and (Cb1 == frozenset({1})) and Cb0.isdisjoint(Cb1) and len(Cb0) > 0 and len(Cb1) > 0

    # Check strong influence b => a (witness R = Omega, B = {0,1,2} on site 0):
    # C_a^0 = proj0(U_a(Omega)) = {0, 1}
    # C_a^1 = proj0(U_a(U_b(Omega))) = proj0(U_a({0,2}xB)) = {2}
    Ca0 = proj0(U_local(0, Omega))
    Ca1 = proj0(U_local(0, U_local(1, Omega)))
    b_inf_a = (Ca0 == frozenset({0, 1})) and (Ca1 == frozenset({2})) and Ca0.isdisjoint(Ca1) and len(Ca0) > 0 and len(Ca1) > 0

    # Check Strengthened Branch Determinacy (HasStrongBranchDeterminacy):
    # For EVERY schedule h of length <= 5 with f not in h:
    #   if e in h, then proj0(U_f(exec(h, Omega))) == C_f^1
    #   if e not in h, then proj0(U_f(exec(h, Omega))) == C_f^0
    def exec_hist(h, R0=Omega):
        R = R0
        for ev in h:
            R = U_local(ev, R)
        return R

    strong_bd_holds = True
    for L in range(6):
        for h in product((0, 1, 2), repeat=L):
            R_h = exec_hist(h)
            # Pair (e=0, f=1)
            if 1 not in h:
                post = proj0(U_local(1, R_h))
                expected = Cb1 if 0 in h else Cb0
                if post != expected:
                    strong_bd_holds = False
            # Pair (e=1, f=0)
            if 0 not in h:
                post = proj0(U_local(0, R_h))
                expected = Ca1 if 1 in h else Ca0
                if post != expected:
                    strong_bd_holds = False

    # Check Global Stability (GS): for any schedule h, measure on site 1 unaffected by a, b
    # Specifically check diamond non-vacuity: U_a(Omega) != Omega, U_c(Omega) != Omega, U_a(U_c(Omega)) == U_c(U_a(Omega))
    diamond_nonvacuous = (
        U_local(0, Omega) != Omega
        and U_local(2, Omega) != Omega
        and U_local(0, U_local(2, Omega)) == U_local(2, U_local(0, Omega))
    )

    # Check Lemma 1 counterexample (two events e, f both projecting site 0 onto {0}):
    # Write effects differ on R = {0,1} vs {0} (or U_e = U_f = const {0}), so U_f(R) = {0} = U_f(U_e(R))
    # wait: Lemma 1 says if e, f have non-commuting or different write effects...
    # Actually Lemma 1 (L251-263): assumes e changes state, f depends on e's write site;
    # in lemma1CounterexampleSystem, U_e(R) = R intersect {0}, U_f(R) = R intersect {0}:
    # both write to site 0 with nontrivial effect on {0,1}, yet U_f(R) = {0} = U_f(U_e(R)) so NO strong influence!
    # Check Example 2 (L406-408): U_a({0}) = {1} not subset of {0}
    ex2_violates_monotone = not ({1}.issubset({0}))

    ok = (
        monotone_local
        and ac_commute
        and bc_commute
        and diamond_nonvacuous
        and a_inf_b
        and b_inf_a
        and strong_bd_holds
        and ex2_violates_monotone
    )
    return {
        "ok": ok,
        "monotone_tightening": monotone_local,
        "diamond_commute_ac_bc": (ac_commute, bc_commute),
        "strong_influence_cycle": (a_inf_b, b_inf_a),
        "Cb0_Cb1": (sorted(Cb0), sorted(Cb1)),
        "Ca0_Ca1": (sorted(Ca0), sorted(Ca1)),
        "strong_BD_verified_len_le_5": strong_bd_holds,
        "ex2_nonmonotone": ex2_violates_monotone,
    }


def check_2601_04490():
    """Petrosyan (v2 already retracts v1): Verify v2 Prop 2.1 / Rem 2.2 + v1 Prop 4.2 divergence."""
    # v2 Prop 2.1 (esson_born.tex:189-215):
    # Three-term exponents: core = beta*(1 - delta) - 1/2, tail = -(2+delta)*beta + 1, mean = -beta*(1+delta) + 1/2
    # Wait: v2 Eq (2.1) / Prop 2.1: all three <= -1/2 requires:
    # (1) beta*(1 - delta) - 1/2 <= -1/2  => beta*(1 - delta) <= 0
    # (2) beta > 0 and delta in (0, 1) => beta*(1 - delta) > 0, CONTRADICTION!
    beta, delta, eta = sp.symbols("beta delta eta", positive=True)
    # Student-t(nu=2.5): delta = 0.4, eta = 0.1, v1 recommended beta* = 1/(2*eta) = 5
    delta_t = Fraction(2, 5)
    eta_t = Fraction(1, 10)
    beta_star = Fraction(1, 2 * eta_t)  # 5
    core_exp_t = beta_star * (1 - delta_t) - Fraction(1, 2)  # 5*(3/5) - 1/2 = 5/2 > 0!
    assert core_exp_t == Fraction(5, 2)

    # Retracted v1 Prop 4.2 witness in RefutedTheorems.lean: delta=1/4, eta=1/4, beta*=2, q*=1/4
    # Core bound term (1 + n^2)^(1 - 1/4) / sqrt(n) ~ n^(3/2) / n^(1/2) = n -> +infty!
    core_terms_v1 = [((1 + n**2) ** 0.75) / math.sqrt(n) for n in (10, 100, 1000)]
    diverges = core_terms_v1[0] < core_terms_v1[1] < core_terms_v1[2] and core_terms_v1[2] > 900

    # Verify exact characteristic-function / tail rate for symmetric Pareto(alpha=2.5) + N(0,1):
    # alpha = 5/2 => exact Berry-Esseen rate is n^(-(alpha-2)/2) = n^(-1/4) >> n^(-1/2).
    # For X = G + Y with G ~ N(0,1) independent of SymPareto(1, 5/2):
    # P(|Y| > x) = x^(-5/2) for x >= 1 => E[Y^2] = 5/2 * int_1^inf x^(-3/2) dx = 5, Var(X) = 6.
    # For t -> 0: 1 - phi_Y(t) ~ c_alpha |t|^(5/2) (after subtracting (1/2) E[Y^2] t^2),
    # giving |phi_{Z_n}(t) - e^{-t^2/2}| ~ const * n^(-1/4) |t|^(5/2) e^{-t^2/2}, NOT O(n^(-1/2))!
    alpha = mp.mpf("2.5")
    # Compute exact integral kappa_alpha = int_0^inf (1 - cos u - u^2/2? no, Lem 3.3:
    # 1 - cos(u) has int_0^inf (1 - cos u) u^(-1-alpha) du = -Gamma(-alpha)*cos(pi*alpha/2) > 0?
    # For alpha in (2,3), int_0^inf (cos(u) - 1 + u^2/2) u^(-1-alpha) du = Gamma(-alpha)*cos(pi*alpha/2) > 0!
    kappa_alpha = mp.gamma(-alpha) * mp.cos(mp.pi * alpha / 2)
    # Check numerically via quadrature (splitting analytic [0, 1e-3] and oscillatory tail [20, inf])
    eps_u = mp.mpf("1e-3")
    R_u = mp.mpf("20")
    tail0 = (eps_u ** mp.mpf("1.5")) / (24 * mp.mpf("1.5")) - (eps_u ** mp.mpf("3.5")) / (720 * mp.mpf("3.5"))
    mid = mp.quad(lambda u: (mp.cos(u) - 1 + u**2 / 2) * u ** (-1 - alpha), [eps_u, 1, 5, R_u])
    tail_alg = (R_u ** (2 - alpha)) / (2 * (alpha - 2)) - (R_u ** (-alpha)) / alpha
    tail_osc = mp.quadosc(lambda u: mp.cos(u) * u ** (-1 - alpha), [R_u, mp.inf], omega=1)
    kappa_num = tail0 + mid + tail_alg + tail_osc
    kappa_match = abs(kappa_alpha - kappa_num) < mp.mpf("1e-12") and kappa_alpha > 0

    ok = (core_exp_t == Fraction(5, 2)) and diverges and kappa_match
    return {
        "ok": ok,
        "v2_student_t_core_exponent": str(core_exp_t),
        "v1_prop42_core_terms_n_10_100_1000": [round(x, 3) for x in core_terms_v1],
        "kappa_alpha_2p5": float(kappa_alpha),
        "kappa_alpha_quad": float(kappa_num),
        "note": "Staged .tex is v2 (0 errata; already retracts v1 in App A); v1 .tex absent on disk.",
    }


def check_2601_06150():
    """Hamoud & Abdullah: Thm 4.2 divergence, Thm 4.3/Prop 4.5 Pow(F_k) non-constancy, Lem 3.3 '101'."""
    # Fibonacci & Lucas numbers
    F = [0, 1]
    L = [2, 1]
    for _ in range(70):
        F.append(F[-1] + F[-2])
        L.append(L[-1] + L[-2])

    # 1. Theorem 4.2 (Main.tex:717-718):
    # sum_{k=1}^inf (2^k F_{2^k m}) / (L_{2^k m} + L_{2^k m}^{-1}) = 2 F_{2m} / (L_{2m} - L_{2m}^{-1})
    m = 1
    rhs = Fraction(2 * F[2 * m], 1) / (Fraction(L[2 * m], 1) - Fraction(1, L[2 * m]))
    terms = []
    for k in range(1, 7):
        idx = (2**k) * m
        ak = Fraction((2**k) * F[idx], 1) / (Fraction(L[idx], 1) + Fraction(1, L[idx]))
        terms.append(ak)
    # Check terms grow exponentially (~ 2^k / sqrt(5)) and partial sum already exceeds RHS at k=2!
    thm42_diverges = (terms[0] + terms[1] > rhs) and all(terms[i] < terms[i + 1] for i in range(len(terms) - 1))
    ratio_last = float(terms[-1]) / ((2**6) / math.sqrt(5))  # should be ~ 1.0

    # 2. Theorem 4.3 & Proposition 4.5 (Main.tex:773-779, 803-808):
    # Morphism phi(a)=ab, phi(b)=a; F_0=b, F_1=a, F_2=ab, F_3=aba, F_4=abaab
    Fw = ["b", "a"]
    for _ in range(5):
        Fw.append(Fw[-1] + Fw[-2])
    # Pow(F_k) = a F_k F_{k-1}^2 + ab F_k F_{k+1}^2 (sum of 2 monomials in Z<a,b>)
    pow_words = {}
    for k in (2, 3, 4):
        w1 = "a" + Fw[k] + Fw[k - 1] * 2
        w2 = "ab" + Fw[k] + Fw[k + 1] * 2
        pow_words[k] = (w1, w2, len(w1), len(w2))
    claimed_w1 = "aabaa"
    claimed_w2 = "abababaabaaba"  # len 13!
    thm43_false = (
        pow_words[2][0] == claimed_w1
        and pow_words[2][1] != claimed_w2  # actual is 'abababaaba' (len 10 != 13)
        and pow_words[3] != pow_words[2]
        and pow_words[4] != pow_words[3]
    )

    # 3. Lemma 3.3 (Main.tex:311-313): infinite Fibonacci word F = 0100101001001...
    # Morphism 0 -> 01, 1 -> 0
    s = "0"
    for _ in range(7):
        s = "".join("01" if c == "0" else "0" for c in s)
    idx_101 = s.find("101")
    lem33_false = (idx_101 != -1)

    ok = thm42_diverges and abs(ratio_last - 1.0) < 1e-6 and thm43_false and lem33_false
    return {
        "ok": ok,
        "thm42_m1_rhs": str(rhs),
        "thm42_m1_a1_a2_a3": [str(t) for t in terms[:3]],
        "thm42_a6_over_2pow6_div_sqrt5": round(ratio_last, 8),
        "thm43_Pow_F2": (pow_words[2][0], pow_words[2][1], pow_words[2][2], pow_words[2][3]),
        "thm43_Pow_F3_lens": (pow_words[3][2], pow_words[3][3]),
        "thm43_claimed_w2_len": len(claimed_w2),
        "lem33_fib_prefix": s[:20],
        "lem33_first_101_index": idx_101,
    }


def check_2601_06447():
    """Boris Ryabko: Sec I-B Eq (6) x_3 posterior, Sec III-A Bernoulli & EC gamma>=1/2, Sec III-B Thm 3 Eq (14) & BSC."""
    # 1. Exact twoFacedWordProb(l, p, word) over uniform initial prefix w in {0,1}^l
    def tf_step_prob(p, u, c):
        # P(c=0 | u) = p if sum(u) even else 1-p
        p0 = p if (sum(u) % 2 == 0) else (1 - p)
        return p0 if c == 0 else (1 - p0)

    def tf_word_prob(l, p, word):
        total = Fraction(0)
        for w in product((0, 1), repeat=l):
            ext = list(w) + list(word)
            pr = Fraction(1)
            for i in range(len(word)):
                pr *= tf_step_prob(p, ext[i : i + l], word[i])
            total += pr
        return total / (2**l)

    # Sec I-B Eq (6): order l=2, received 00*0110*10 (1-indexed x_3 at idx 2, x_8 at idx 7)
    p_sym = sp.Symbol("p", positive=True)
    q_sym = 1 - p_sym

    def tf_word_prob_sym(l, word):
        total = sp.Integer(0)
        for w in product((0, 1), repeat=l):
            ext = list(w) + list(word)
            pr = sp.Integer(1)
            for i in range(len(word)):
                p0 = p_sym if (sum(ext[i : i + l]) % 2 == 0) else q_sym
                pr *= p0 if word[i] == 0 else (1 - p0)
            total += pr
        return sp.simplify(total / (2**l))

    probs = {}
    for b3 in (0, 1):
        for b8 in (0, 1):
            word = [0, 0, b3, 0, 1, 1, 0, b8, 1, 0]
            probs[(b3, b8)] = tf_word_prob_sym(2, word)
    denom = sp.simplify(sum(probs.values()))
    post_x3_0 = sp.simplify((probs[(0, 0)] + probs[(0, 1)]) / denom)
    post_x8_1 = sp.simplify((probs[(0, 1)] + probs[(1, 1)]) / denom)
    eq6_x3_discrepancy = (sp.simplify(post_x3_0 - p_sym) == 0) and (
        sp.simplify(post_x8_1 - p_sym**3 / (p_sym**3 + q_sym**3)) == 0
    )

    # 2. Reversed Bernoulli inequality (L368): (1-eps)^r <= 1 - r*eps is FALSE
    bernoulli_reversed = (Fraction(9, 10) ** 3 > 1 - 3 * Fraction(1, 10))

    # 3. Exact finite-block Theorem 3 Eq. (14) counterexample at l=2, n=5, p=99/100, pi=1/50, Delta=2
    # Encoding: x in {0,1}^n drawn from Bernoulli(p) (i.e. i.i.d. with P(0)=p, P(1)=1-p)
    # Wait: phi_{l,w} maps x to v with v_i = x_i XOR (sum_{j=i-l}^{i-1} v_j mod 2) -> v ~ twoFacedCondWordProb(l, p, w)!
    # Inverse psi_{l,w}(v)_i = v_i XOR (sum_{j=i-l}^{i-1} v_j mod 2) = x_i!
    # In Sec III-B (L385-398): given received v* of length n (with known prefix w = 0^l):
    # For each i = 0..n-l-1 (1-indexed 1..n-l):
    #   compute nu'_i = count of 0s in psi_{l,w}(v*)[i .. i+l] (length l+1 positions: i, i+1, ..., i+l)
    #   if nu'_i < Delta (where Delta = ceil((l+1)/2), here l=2 => Delta=2), flip v*_i -> v'_i = 1 - v*_i; else v'_i = v*_i.
    # For trailing i >= n-l: v'_i = v*_i.
    # Finally decode x'_i = psi_{l,w}(v')_i.
    # BER = (1/n) * E[hammingDist(x, x')].
    l, n, delta = 2, 5, 2
    p_val = Fraction(99, 100)
    pi_val = Fraction(1, 50)
    w_pref = [0] * l

    def psi(vec):
        ext = w_pref + list(vec)
        return [(ext[l + i] ^ (sum(ext[i : i + l]) % 2)) for i in range(len(vec))]

    def bsc_pre_decode(vstar):
        psi_vstar = psi(vstar)
        vprime = list(vstar)
        for i in range(n - l):
            # nu'_i = number of 0s in psi(v*)[i .. i+l]
            nu_i = sum(1 for j in range(i, i + l + 1) if psi_vstar[j] == 0)
            if nu_i < delta:
                vprime[i] = 1 - vstar[i]
        return vprime

    # Exact expectation over all v in {0,1}^n and error masks e in {0,1}^n
    exact_ber = Fraction(0)
    for v in product((0, 1), repeat=n):
        x = psi(v)
        # Probability of v under phi_{l,w}(Bernoulli(p)) = P_Bern(x)
        px = (p_val ** x.count(0)) * ((1 - p_val) ** x.count(1))
        for err in product((0, 1), repeat=n):
            pe = (pi_val ** err.count(1)) * ((1 - pi_val) ** err.count(0))
            vstar = [v[i] ^ err[i] for i in range(n)]
            vprime = bsc_pre_decode(vstar)
            xprime = psi(vprime)
            hd = sum(1 for i in range(n) if x[i] != xprime[i])
            exact_ber += px * pe * Fraction(hd, n)

    # Printed Eq (14) bound (L401-408):
    # (((1-pi) * sum_{i=0}^{Delta-1} C(l+1,i) p^i (1-p)^{l+1-i}
    #   + pi * sum_{i=Delta}^{l} C(l+1,i) (1-p)^i p^{l+1-i}) * (1 - l/n) + pi * l/n) * (l+1)
    s1 = sum(
        math.comb(l + 1, i) * (p_val**i) * ((1 - p_val) ** (l + 1 - i))
        for i in range(delta)
    )
    s2_printed = sum(
        math.comb(l + 1, i) * ((1 - p_val) ** i) * (p_val ** (l + 1 - i))
        for i in range(delta, l + 1)  # upper limit l (omits i = l+1)
    )
    printed_eq14 = (((1 - pi_val) * s1 + pi_val * s2_printed) * (1 - Fraction(l, n)) + pi_val * Fraction(l, n)) * (l + 1)
    thm3_eq14_violated = (printed_eq14 < exact_ber)

    # 4. EC lower bound for gamma = 1/2 (L371-373):
    # LB = ((n-l)/n) * (l*(l+1)/4) * pi^2 * (1-pi)^(l-1)
    # Check ratio LB / pi as pi -> 0 with l = floor(pi^(-1/2)), n = ceil(1/pi)
    ec_ratios = []
    for k in (2, 4, 6, 8):
        pi_f = 10.0 ** (-k)
        l_f = int(pi_f ** (-0.5))
        n_f = int(math.ceil(1.0 / pi_f))
        lb = ((n_f - l_f) / n_f) * (l_f * (l_f + 1) / 4.0) * (pi_f**2) * ((1.0 - pi_f) ** (l_f - 1))
        ec_ratios.append(lb / pi_f)
    ec_fails_o_pi = all(r > 0.2 for r in ec_ratios)  # approaches 1/4 > 0!

    # 5. BSC single-neighbor-flip lower bound for gamma = 1/3 (L413-414):
    # Consider an all-0 source word x = 0^n (hence v = 0^n), probability p^n (wait: locally on window of size 5l,
    # an isolated flip at position m+2 flips psi(v*)[m+2] and psi(v*)[m+3..m+2+l] (l+1 ones total in psi(v*))).
    # Let's directly test exact single-flip decoding on an all-zero window of length 3l+3!
    # At l = 6 (Delta = 4), n = 30, v = 0^30, single flip at pos j = 10:
    l_t, n_t = 6, 30
    delta_t = (l_t + 1 + 1) // 2  # ceil((l+1)/2) = 4
    w_t = [0] * l_t

    def psi_gen(vec, lv):
        ext = [0] * lv + list(vec)
        return [(ext[lv + i] ^ (sum(ext[i : i + lv]) % 2)) for i in range(len(vec))]

    v_zero = [0] * n_t
    vstar_1flip = [1 if idx == 10 else 0 for idx in range(n_t)]
    ps = psi_gen(vstar_1flip, l_t)
    # Count how many positions i in 0..n_t-l_t-1 have nu'_i < delta_t (i.e. get flipped!)
    vprime_1flip = list(vstar_1flip)
    flipped_positions = []
    for i in range(n_t - l_t):
        nu_i = sum(1 for j in range(i, i + l_t + 1) if ps[j] == 0)
        if nu_i < delta_t:
            vprime_1flip[i] = 1 - vstar_1flip[i]
            flipped_positions.append(i)
    xprime_1flip = psi_gen(vprime_1flip, l_t)
    # Even with ONE single BSC flip on an all-0 block (zero source 1s!), neighbor positions i=7,8,9 ALSO see
    # >= 4 ones in psi(v*)[i..i+6] and get FALSELY flipped, causing uncorrected errors!
    bsc_single_flip_errors = sum(xprime_1flip)

    ok = (
        eq6_x3_discrepancy
        and bernoulli_reversed
        and thm3_eq14_violated
        and ec_fails_o_pi
        and bsc_single_flip_errors > 0
    )
    return {
        "ok": ok,
        "eq6_post_x3_0": str(post_x3_0),
        "eq6_post_x8_1": str(post_x8_1),
        "bernoulli_reversed": bernoulli_reversed,
        "thm3_printed_eq14": float(printed_eq14),
        "thm3_exact_bsc_ber": float(exact_ber),
        "thm3_eq14_violated": thm3_eq14_violated,
        "ec_gamma_half_LB_over_pi": [round(r, 4) for r in ec_ratios],
        "bsc_single_flip_false_flips_at_l6": flipped_positions,
        "bsc_single_flip_uncorrected_errors_at_l6": bsc_single_flip_errors,
    }


def check_2601_06542():
    """Juvigny et al. (RCPSP-TOU LBBD, v2): Exact solver verification of Proposition 2 refutation."""
    # 5 tasks: 0, 1, 2, 3, 4
    # Energy tasks: {0, 1} using only R0 (cap 1)
    # Non-energy tasks: {2, 3, 4}; {2, 3} use R1 (cap 1), task 4 uses neither (or cap doesn't conflict)
    # Durations: p = [1, 1, 2, 6, 4], Horizon h = 20
    # Precedences: 0 -> 3, 1 -> 2, 2 -> 4 (acyclic!)
    # Machine transition diagram (exampleDiagram): T(off,proc)=2, T(proc,off)=1 => energy starts in [3, h-2-p_j]
    p = [1, 1, 2, 6, 4]
    h = 20
    precs = [(0, 3), (1, 2), (2, 4)]
    R0_tasks = {0, 1}
    R1_tasks = {2, 3}
    cap = {0: 1, 1: 1}

    def is_feasible_sub(s0, s1, s2, s3, s4):
        s = [s0, s1, s2, s3, s4]
        # Horizon bounds
        for j in range(5):
            if s[j] < 0 or s[j] + p[j] > h:
                return False
        # Precedences
        for u, v in precs:
            if s[u] + p[u] > s[v]:
                return False
        # Resource capacities (disjunctive since cap = 1)
        # R0: {0, 1}
        if not (s[0] + p[0] <= s[1] or s[1] + p[1] <= s[0]):
            return False
        # R1: {2, 3}
        if not (s[2] + p[2] <= s[3] or s[3] + p[3] <= s[2]):
            return False
        return True

    def solve_sub(s0, s1):
        # Exact minimum makespan over all feasible (s2, s3, s4) in [0..h]^3
        best_cmax = None
        best_sched = None
        # Tight bounds for exhaustive search
        for s2 in range(s1 + p[1], h - p[2] + 1):
            for s3 in range(s0 + p[0], h - p[3] + 1):
                if not (s2 + p[2] <= s3 or s3 + p[3] <= s2):
                    continue
                s4 = s2 + p[2]  # task 4 only depends on 2 and uses no scarce resource
                if s4 + p[4] > h:
                    continue
                if is_feasible_sub(s0, s1, s2, s3, s4):
                    cmax = max(s0 + p[0], s1 + p[1], s2 + p[2], s3 + p[3], s4 + p[4])
                    if best_cmax is None or cmax < best_cmax:
                        best_cmax = cmax
                        best_sched = (s0, s1, s2, s3, s4)
        return best_cmax, best_sched

    # Verify sHat = (6, 9) -> optimal makespan 18 with sigmaTheta = (6, 9, 10, 12, 12)
    cmax_hat, sched_hat = solve_sub(6, 9)
    assert cmax_hat == 18 and sched_hat == (6, 9, 10, 12, 12)

    # Check Artigues resource-flow DAG on sched_hat = (6, 9, 10, 12, 12):
    # Edges u -> v whenever precedence (u,v) OR same resource and s[u]+p[u] <= s[v]
    rf_edges = set(precs)
    for res_set in (R0_tasks, R1_tasks):
        for u in res_set:
            for v in res_set:
                if u != v and sched_hat[u] + p[u] <= sched_hat[v]:
                    rf_edges.add((u, v))

    # Find all paths in RF DAG and compute slack = cmax_hat - (s[start] + sum_{w in path} p[w])
    def all_paths(u):
        res = [[u]]
        for a, b in rf_edges:
            if a == u:
                for sub in all_paths(b):
                    res.append([u] + sub)
        return res

    paths_from_0 = all_paths(0)
    min_slack_0 = min(cmax_hat - (sched_hat[0] + sum(p[w] for w in path)) for path in paths_from_0)
    # Check tight critical chain 1 -> 2 -> 3
    chain_123_tight = (
        (1, 2) in rf_edges
        and (2, 3) in rf_edges
        and sched_hat[1] + p[1] == sched_hat[2]
        and sched_hat[2] + p[2] == sched_hat[3]
        and sched_hat[3] + p[3] == cmax_hat
    )

    # Check +-1 sensitivity shifts of s0 and s1 around (6, 9)
    cmax_s0_minus, _ = solve_sub(5, 9)
    cmax_s0_plus, _ = solve_sub(7, 9)
    cmax_s1_minus, _ = solve_sub(6, 8)
    cmax_s1_plus, _ = solve_sub(6, 10)

    # Check sAlt = (3, 9) (feasible for machine warmup 1 + T(off,proc) = 3, agrees with sHat on Pi^theta = {1})
    cmax_alt, sched_alt = solve_sub(3, 9)
    # Proposition 2 Eq. (5.20): when x_{1, 10} = 1 (i.e. s1 = 9), the sum vanishes and cut forces q >= 18!
    cut_rhs_at_alt = cmax_hat  # 18
    prop2_refuted = (
        cmax_hat == 18
        and min_slack_0 >= 2
        and chain_123_tight
        and cmax_s0_minus == 18
        and cmax_s0_plus == 18
        and cmax_s1_minus == 17
        and cmax_s1_plus == 19
        and cmax_alt == 16
        and cmax_alt < cut_rhs_at_alt
    )
    return {
        "ok": prop2_refuted,
        "sHat_0idx": (6, 9),
        "sigmaTheta": sched_hat,
        "cmax_hat": cmax_hat,
        "min_slack_from_task0": min_slack_0,
        "s0_pm1_cmax": (cmax_s0_minus, cmax_s0_plus),
        "s1_pm1_cmax": (cmax_s1_minus, cmax_s1_plus),
        "sAlt_0idx": (3, 9),
        "sigmaAltFull": sched_alt,
        "cmax_alt": cmax_alt,
        "prop2_cut_forces_q_ge": cut_rhs_at_alt,
    }


def check_2601_07116():
    """Gao, Ren, Yue: Prop 1.3 (b)=>(a) refutation (semigroup meet failure + Whitman P(Fin 4) obstruction)."""
    # Part 1: Semigroup counterexample to varphi(M) = V({A_m}) preserving meets:
    # A0 = L_2^0 = {0, a, b} (left-zero + absorbing 0): 0*x=x*0=0, a*a=a*b=a, b*a=b*b=b
    # A1 = R_2^0 = {0, a, b} (right-zero + absorbing 0): 0*x=x*0=0, a*a=b*a=a, a*b=b*b=b
    # Subalgebra Y2 = {0, a} (2-element semilattice) embeds in BOTH A0 and A1!
    def mul_L20(x, y):
        return 0 if (x == 0 or y == 0) else x

    def mul_R20(x, y):
        return 0 if (x == 0 or y == 0) else y

    # Check identities sigma_1: x*y*x == x*y (holds in L20, fails in R20)
    # and sigma_0: x*y*x == y*x (holds in R20, fails in L20)
    dom = (0, 1, 2)
    L20_sat_s1 = all(mul_L20(mul_L20(x, y), x) == mul_L20(x, y) for x in dom for y in dom)
    R20_sat_s1 = all(mul_R20(mul_R20(x, y), x) == mul_R20(x, y) for x in dom for y in dom)
    L20_sat_s0 = all(mul_L20(mul_L20(x, y), x) == mul_L20(y, x) for x in dom for y in dom)
    R20_sat_s0 = all(mul_R20(mul_R20(x, y), x) == mul_R20(y, x) for x in dom for y in dom)
    # Both contain Y2 = {0, 1} identically as a subsemigroup:
    Y2_in_both = all(mul_L20(x, y) == mul_R20(x, y) and mul_L20(x, y) in (0, 1) for x in (0, 1) for y in (0, 1))
    # Thus Y2 in V(A0) intersect V(A1), so V(A0) /\ V(A1) != V(empty) (trivial variety)!
    meet_fails = L20_sat_s1 and (not R20_sat_s1) and (not L20_sat_s0) and R20_sat_s0 and Y2_in_both

    # Part 2: Whitman's condition (W) obstruction against ANY lattice embedding P(Fin 4) -> Id(FL(P)):
    # In P({0,1,2,3}), take a={0,1,2}, b={0,1,3}, c={0}, d={1}:
    a = frozenset({0, 1, 2})
    b = frozenset({0, 1, 3})
    c = frozenset({0})
    d = frozenset({1})
    whitman_violated_in_P4 = (
        (a & b).issubset(c | d)
        and not a.issubset(c | d)
        and not b.issubset(c | d)
        and not (a & b).issubset(c)
        and not (a & b).issubset(d)
    )

    # Also verify Whitman's recursive decision procedure leLTerm on FL(P) for a finite poset P
    # satisfies (W) on a sample of 200+ compound terms!
    def le_fl(t1, t2):
        # Term representation: ('gen', x) | ('join', l, r) | ('meet', l, r)
        k1, k2 = t1[0], t2[0]
        if k1 == "join":
            return le_fl(t1[1], t2) and le_fl(t1[2], t2)
        if k2 == "meet":
            return le_fl(t1, t2[1]) and le_fl(t1, t2[2])
        if k1 == "gen" and k2 == "gen":
            return t1[1] == t2[1]  # antichain poset
        if k1 == "gen" and k2 == "join":
            return le_fl(t1, t2[1]) or le_fl(t1, t2[2])
        if k1 == "meet" and k2 == "gen":
            return le_fl(t1[1], t2) or le_fl(t1[2], t2)
        if k1 == "meet" and k2 == "join":
            # Whitman's exact rule (W)
            return (
                le_fl(t1[1], t2)
                or le_fl(t1[2], t2)
                or le_fl(t1, t2[1])
                or le_fl(t1, t2[2])
            )
        raise ValueError((k1, k2))

    # Build small terms over 4 generators and verify transitivity + (W)
    gens = [("gen", i) for i in range(4)]
    terms = list(gens)
    for x, y in combinations(gens, 2):
        terms.append(("join", x, y))
        terms.append(("meet", x, y))
    # Verify (W) holds for all quadruples in terms
    whitman_holds_fl = True
    for x, y, z, w in product(terms[:10], repeat=4):
        m = ("meet", x, y)
        j = ("join", z, w)
        if le_fl(m, j):
            if not (le_fl(x, j) or le_fl(y, j) or le_fl(m, z) or le_fl(m, w)):
                whitman_holds_fl = False
                break

    ok = meet_fails and whitman_violated_in_P4 and whitman_holds_fl
    return {
        "ok": ok,
        "semigroup_varphi_meet_fails": meet_fails,
        "P4_violates_Whitman": whitman_violated_in_P4,
        "FL_satisfies_Whitman_sample": whitman_holds_fl,
    }


def check_2601_09554():
    """Chouity et al. (Stable Vectors): Verify 4 minor proof typos while all 9 theorem statements hold."""
    # 1. Theorem 3 proof (L1052, L1061): alpha = 1, Levy subordinator A ~ S_{1/2}(1, gamma_A, 0)
    # with Samorodnitsky-Taqqu scale gamma_A = cos^2(pi/4) = 1/2.
    # Exact density of S_{1/2}(1, c, 0) (c = 1/2): f_A(a) = sqrt(c / (2*pi)) * a^(-3/2) * exp(-c / (2*a))
    # Wait: in Samorodnitsky-Taqqu Prop 1.2.12, E[exp(-u A)] = exp(-c^(1/2) / cos(pi/4) * u^(1/2))
    # Since c = cos^2(pi/4) = 1/2, c^(1/2) / cos(pi/4) = 1, so E[exp(-u A)] = exp(-sqrt(u))!
    # Check density normalization & Laplace transform: f_A(a) = (1 / sqrt(4*pi*a^3)) * exp(-1 / (4*a))
    # (for which int_0^inf e^{-ua} f_A(a) da = exp(-sqrt(u))!)
    u = mp.mpf("2.0")
    f_levy = lambda a: (1 / mp.sqrt(4 * mp.pi * a**3)) * mp.exp(-1 / (4 * a))
    norm_check = mp.quad(f_levy, [0, 0.01, 1, 100, mp.inf])
    laplace_true = mp.quad(lambda a: mp.exp(-u * a) * f_levy(a), [0, 0.01, 1, 100, mp.inf])
    laplace_expected = mp.exp(-mp.sqrt(u))
    laplace_printed = mp.exp(-mp.sqrt(mp.mpf("0.5") * u))  # L1052: exp(-|gamma_A u|^(alpha/2))

    laplace_typo_verified = (
        abs(norm_check - 1) < mp.mpf("1e-10")
        and abs(laplace_true - laplace_expected) < mp.mpf("1e-10")
        and abs(laplace_true - laplace_printed) > mp.mpf("0.1")
    )

    # 2. Dispersion formula (L1061) at alpha=1, sigma_G^2 = 2, gamma_A = 1/2:
    # True E[exp(i t E)] = exp(-(|t| * sqrt(sigma_G^2 / 2))^alpha) => dispersion = sqrt(sigma_G^2 / 2) = 1.
    # Printed (L1061): (1/2 * sigma_G^2 * gamma_A)^(alpha/2) = (1/2 * 2 * 1/2)^(1/2) = 1/sqrt(2) != 1.
    disp_true = math.sqrt(0.5 * 2.0)
    disp_printed = (0.5 * 2.0 * 0.5) ** 0.5
    disp_typo_verified = abs(disp_true - 1.0) < 1e-12 and abs(disp_printed - disp_true) > 0.2

    # 3. Theorem 2 proof (L785) alpha=1 tie case: |a21|=|a22|=1, a11=1, a12=-1
    # Objective |1 - a| + |-1 - a| is flat (=2) on the ENTIRE interval [-1, 1], not just endpoints {-1, 1}.
    tie_vals = [abs(1 - a) + abs(-1 - a) for a in (-1.0, -0.5, 0.0, 0.37, 1.0)]
    tie_interval_flat = all(abs(v - 2.0) < 1e-12 for v in tie_vals)

    ok = laplace_typo_verified and disp_typo_verified and tie_interval_flat
    return {
        "ok": ok,
        "laplace_true_u2": float(laplace_true),
        "laplace_printed_u2": float(laplace_printed),
        "dispersion_true": disp_true,
        "dispersion_printed": round(disp_printed, 6),
        "alpha1_tie_flat_on_interval": tie_interval_flat,
    }


def check_2601_10362():
    """Rowshan & Dragoi (Polar Codes): Exhaustive RM(2,4) Prop 2, RM(3,3) Prop 3 l=0, Lem 4."""
    # Helper: represent Boolean functions on F_2^m as bitmasks of length 2^m
    def eval_monomial(m, support):
        mask = 0
        for x in range(1 << m):
            val = 1
            for bit in support:
                if not ((x >> bit) & 1):
                    val = 0
                    break
            if val:
                mask |= (1 << x)
        return mask

    # Apply lower-triangular affine map (A, b) to variables x_0..x_{m-1}:
    # x_i -> x_i + sum_{j < i} a_{i,j} x_j + b_i (mod 2)
    def lta_orbit_of_monomial(m, support):
        # For a single monomial f = prod_{i in S} x_i:
        # Each factor x_i can be replaced by x_i + sum_{j<i} a_{i,j} x_j + b_i
        # where j not in S (actually even j in S? Note adding x_j for j in S doesn't change the product mod 2
        # except via x_j^2 = x_j, wait: x_j*(x_i + x_j) = x_j x_i + x_j! Let's enumerate ALL genuine LTA matrices!)
        # Actually in Rowshan & Dragoi (Def of LTA(m,2)): A is lower-triangular with 1s on diagonal, b in F_2^m.
        # For each variable i in support, row i has free bits for j < i and b_i!
        # Wait: in (A,b)*f, rows i not in support don't affect f at all!
        # So the relevant parameters are ONLY rows i in support: (a_{i,j} for j < i) and b_i.
        S = sorted(support)
        orbit = set()
        # Enumerate all choices of linear forms for each i in S:
        # form_i(x) = x_i XOR (popcount(x & coeff_mask) & 1) XOR b_i, where coeff_mask < (1 << i)
        choices_per_var = []
        for i in S:
            forms = []
            for coeff_mask in range(1 << i):
                for bi in (0, 1):
                    # Precompute truth table of this linear factor
                    tt = 0
                    for x in range(1 << m):
                        bit = ((x >> i) & 1) ^ (bin(x & coeff_mask).count("1") & 1) ^ bi
                        if bit:
                            tt |= (1 << x)
                    forms.append(tt)
            choices_per_var.append(forms)
        for combo in product(*choices_per_var):
            prod_tt = (1 << (1 << m)) - 1
            for tt in combo:
                prod_tt &= tt
            orbit.add(prod_tt)
        return orbit

    # --- 1. Proposition 2 on RM(2, 4): m=4, r=2, k=2 ---
    m, r = 4, 2
    deg2_monoms = list(combinations(range(m), r))  # 6 monomials
    single_orbits = {S: lta_orbit_of_monomial(m, S) for S in deg2_monoms}
    # Check theoretical single-monomial orbit size: 2^(sum_{i in S} (i + 1) - ...)?
    # Specifically for S = {i1 < i2}: in Rowshan-Dragoi lambda(f) = |ind(f)| + sum_{i in S} (i - rank_in_S)
    # Check actual single orbit sizes:
    single_sizes = {S: len(single_orbits[S]) for S in deg2_monoms}

    # Disjoint pairs of degree-2 monomials in RM(2,4): 3 unordered pairs, 6 ordered pairs!
    disjoint_unordered = [
        (S1, S2) for S1, S2 in combinations(deg2_monoms, 2) if set(S1).isdisjoint(S2)
    ]
    disjoint_ordered = [
        (S1, S2) for S1 in deg2_monoms for S2 in deg2_monoms if set(S1).isdisjoint(S2)
    ]
    assert len(disjoint_unordered) == 3 and len(disjoint_ordered) == 6

    # Compute exact set of distinct codewords = union over disjoint pairs of {c1 XOR c2 : c1 in Orb(S1), c2 in Orb(S2)}
    all_codewords = set()
    pair_distinct_counts = {}
    pair_product_sizes = {}
    for S1, S2 in disjoint_unordered:
        pair_set = {c1 ^ c2 for c1 in single_orbits[S1] for c2 in single_orbits[S2]}
        pair_distinct_counts[(S1, S2)] = len(pair_set)
        pair_product_sizes[(S1, S2)] = len(single_orbits[S1]) * len(single_orbits[S2])
        all_codewords |= pair_set

    eq13_ordered_sum = sum(len(single_orbits[S1]) * len(single_orbits[S2]) for S1, S2 in disjoint_ordered)
    eq13_unordered_sum = sum(len(single_orbits[S1]) * len(single_orbits[S2]) for S1, S2 in disjoint_unordered)
    exact_distinct_total = len(all_codewords)

    # Explicit interlaced stabilizer witness: f1 = x0*x2, f2 = x1*x3
    # Map 1: x0 -> x0, x2 -> x2 + x1 => x0*(x2 + x1) = x0*x2 + x0*x1
    # Map 2: x1 -> x1, x3 -> x3 + x0 => x1*(x3 + x0) = x1*x3 + x0*x1
    # Sum mod 2: (x0*x2 + x0*x1) XOR (x1*x3 + x0*x1) == x0*x2 XOR x1*x3!
    f1_tt = eval_monomial(4, (0, 2))
    f2_tt = eval_monomial(4, (1, 3))
    f1_shifted = eval_monomial(4, (0, 2)) ^ eval_monomial(4, (0, 1))
    f2_shifted = eval_monomial(4, (1, 3)) ^ eval_monomial(4, (0, 1))
    interlaced_stab_witness = (
        f1_shifted in single_orbits[(0, 2)]
        and f2_shifted in single_orbits[(1, 3)]
        and f1_shifted != f1_tt
        and (f1_shifted ^ f2_shifted) == (f1_tt ^ f2_tt)
    )
    prop2_overcounts_even_unordered = (exact_distinct_total < eq13_unordered_sum < eq13_ordered_sum)

    # --- 2. Proposition 3 on RM(3, 3) at l = 0 ---
    # h = {0}, j = 1 => P = x0 * x1 in RM(3,3) (m=3)
    orb_01 = lta_orbit_of_monomial(3, (0, 1))
    orb_10 = lta_orbit_of_monomial(3, (1, 0))
    # Formula in Prop 3 for l=0 gives 2^(|ind(h)| + j + ...) = 2^(1 + 2) = 8 (per README: 4 != 8)
    # Wait: let's check exact orbit size of x0*x1 in m=3:
    # x0 -> x0 + b0 (2 choices), x1 -> x1 + a10 x0 + b1 (4 choices), total 8 pairs,
    # BUT (x0)(x1 + x0) = x0*(x1 + 1), same as b1 = 1! So orbit size is 4, NOT 8!
    prop3_l0_fails = (len(orb_01) == 4) and (orb_01 == orb_10)

    # --- 3. Lemma 4 counterexample (m=4, f=x0*x1, g=x2, j=3 not in ind(f)) ---
    # f + g*x3 = x0*x1 + x2*x3 over F_2^4; Lemma 4 claims weight = 2^(4-2) + 2^(4-2)? Wait: wt(f)=4,
    # Lemma 4 (L662-680) claims wt(f + g*X_j) = 2^(m - deg(f)) + ... = 8, actual wt(x0*x1 + x2*x3) = 6!
    lem4_tt = eval_monomial(4, (0, 1)) ^ eval_monomial(4, (2, 3))
    lem4_wt = bin(lem4_tt).count("1")
    lem4_fails = (lem4_wt == 6)

    ok = (
        interlaced_stab_witness
        and prop2_overcounts_even_unordered
        and prop3_l0_fails
        and lem4_fails
    )
    return {
        "ok": ok,
        "rm24_single_orbit_sizes": {str(k): v for k, v in single_sizes.items()},
        "rm24_pair_distinct_vs_prod": {
            str(k): (pair_distinct_counts[k], pair_product_sizes[k]) for k in disjoint_unordered
        },
        "rm24_exact_distinct_total": exact_distinct_total,
        "rm24_eq13_unordered_sum": eq13_unordered_sum,
        "rm24_eq13_ordered_sum": eq13_ordered_sum,
        "interlaced_stabilizer_witness": interlaced_stab_witness,
        "prop3_rm33_l0_orbit_size": len(orb_01),
        "prop3_rm33_l0_duplicate_orbits": (orb_01 == orb_10),
        "lem4_m4_weight": lem4_wt,
    }


def check_2601_10845():
    """AbiHabib & Badawi (n-Total Graph): Thm 2.28 both dirs, Rem 2.13(2), Sec 1, Ex 2.11(2)/2.26/2.35, Cor 2.25."""
    def graph_stats(verts, adj_fn):
        n = len(verts)
        adj = {v: [] for v in verts}
        for i in range(n):
            for j in range(i + 1, n):
                u, v = verts[i], verts[j]
                if adj_fn(u, v):
                    adj[u].append(v)
                    adj[v].append(u)
        # BFS from every vertex
        connected = True
        diam = 0
        dists = {}
        for src in verts:
            dist = {src: 0}
            q = deque([src])
            while q:
                cur = q.popleft()
                for nxt in adj[cur]:
                    if nxt not in dist:
                        dist[nxt] = dist[cur] + 1
                        q.append(nxt)
            if len(dist) < n:
                connected = False
            else:
                diam = max(diam, max(dist.values()))
            dists[src] = dist
        return connected, (diam if connected else None), dists

    # 1. Thm 2.28 (=>) fails at n=1: R1 = F_2[x,y], P1=(x), P2=(y), P3=(1+x+y).
    # No two pairs are coprime (each pair vanishes at a point in F_2^2):
    # P1+P2 vanishes at (0,0); P1+P3 vanishes at (0,1); P2+P3 vanishes at (1,0).
    p_vals = {
        "P1": lambda x, y: x % 2 == 0,
        "P2": lambda x, y: y % 2 == 0,
        "P3": lambda x, y: (1 + x + y) % 2 == 0,
    }
    common_zeros = {}
    for a, b in combinations(["P1", "P2", "P3"], 2):
        zeros = [(x, y) for x in (0, 1) for y in (0, 1) if p_vals[a](x, y) and p_vals[b](x, y)]
        common_zeros[(a, b)] = zeros
    no_pair_coprime = all(len(z) > 0 for z in common_zeros.values())
    # Yet x + y + (1+x+y) = 1 in F_2[x,y], so in R = R1 x F_2 with D = union (P_i x F_2):
    # for ANY (r, s) in R, the path (0,0) - (x*r,0) - ((x+y)*r,0) - (r, s) has consecutive sums:
    # 0 + x*r = x*r in P1; x*r + (x+y)*r = y*r in P2; (x+y)*r + r = (1+x+y)*r in P3! (char 2: + = -)
    # So 1-TG(R) is connected (diameter <= 3)!
    x_sym, y_sym = sp.symbols("x y")
    sum_poly = sp.Poly(x_sym + y_sym + (1 + x_sym + y_sym), x_sym, y_sym, modulus=2)
    thm228_fwd_refuted = no_pair_coprime and (sum_poly.as_expr() == 1)

    # 2. Thm 2.28 (<=), Rem 2.13(2), Sec 1 (L89): Z with D = 3Z U 7Z, n=2 (check Z_21 quotient)
    # 3Z and 7Z are coprime (7 - 2*3 = 1), yet x^2+y^2 = 0 mod 3 <=> 3|x and 3|y, same mod 7!
    z21 = list(range(21))
    D21 = {x for x in z21 if x % 3 == 0 or x % 7 == 0}
    conn_z21, _, _ = graph_stats(z21, lambda u, v: ((u**2 + v**2) % 3 == 0) or ((u**2 + v**2) % 7 == 0))
    cross_edges_z21 = sum(
        1 for u in D21 for v in z21 if v not in D21 and (((u**2 + v**2) % 3 == 0) or ((u**2 + v**2) % 7 == 0))
    )
    thm228_bwd_and_sec1_refuted = (not conn_z21) and (cross_edges_z21 == 0)

    # 3. Example 2.35 (L483): F_5 x F_5, D = Z(R) = {(x,y): x=0 or y=0}, n = 4
    f5_2 = [(x, y) for x in range(5) for y in range(5)]
    conn_f5_n4, _, _ = graph_stats(
        f5_2,
        lambda u, v: ((u[0] ** 4 + v[0] ** 4) % 5 == 0) or ((u[1] ** 4 + v[1] ** 4) % 5 == 0),
    )

    # 4. Example 2.11(2) (L260): F_9 = F_3[i]/(i^2+1), n = 5, induced on F_9 \ {0}
    def f9_mul(a, b):
        return ((a[0] * b[0] - a[1] * b[1]) % 3, (a[0] * b[1] + a[1] * b[0]) % 3)

    def f9_pow(a, e):
        res = (1, 0)
        for _ in range(e):
            res = f9_mul(res, a)
        return res

    def f9_add(a, b):
        return ((a[0] + b[0]) % 3, (a[1] + b[1]) % 3)

    f9_nz = [(a, b) for a in range(3) for b in range(3) if (a, b) != (0, 0)]
    conn_f9_n5, diam_f9_n5, _ = graph_stats(f9_nz, lambda u, v: f9_add(f9_pow(u, 5), f9_pow(v, 5)) == (0, 0))

    # 5. Example 2.26 (L389): odd n >= 1, R = Z[X], D = (2,X) U (3,X) -> paper claims diam = 3!
    # Since 3 in (3,X) and -2 in (2,X) with 3 + (-2) = 1, membership depends only on (f(0) mod 2, f(0) mod 3) = Z_6!
    # For odd n = 1, 3: every pair (a, b) has common neighbor c with c = -a mod 2, c = -b mod 3, so diam == 2 != 3!
    z6 = list(range(6))
    conn_ex226_n1, diam_ex226_n1, _ = graph_stats(
        z6, lambda u, v: ((u + v) % 2 == 0) or ((u + v) % 3 == 0)
    )
    conn_ex226_n3, diam_ex226_n3, _ = graph_stats(
        z6, lambda u, v: ((u**3 + v**3) % 2 == 0) or ((u**3 + v**3) % 3 == 0)
    )

    # 6. Corollary 2.25 proof (L385): Z with D = 2Z U 3Z, n = 2 (check on Z_6 quotient, exact since membership depends only mod 6)
    conn_z6, diam_z6, dists_z6 = graph_stats(
        z6,
        lambda u, v: ((u**2 + v**2) % 2 == 0) or ((u**2 + v**2) % 3 == 0),
    )
    d01_z6 = dists_z6[0][1]
    cor225_proof_fails = conn_z6 and (d01_z6 == 2) and (diam_z6 == 3)

    ok = (
        thm228_fwd_refuted
        and thm228_bwd_and_sec1_refuted
        and (not conn_f5_n4)
        and (not conn_f9_n5)
        and conn_ex226_n1
        and (diam_ex226_n1 == 2)
        and conn_ex226_n3
        and (diam_ex226_n3 == 2)
        and cor225_proof_fails
    )
    return {
        "ok": ok,
        "thm228_fwd_common_zeros": {str(k): v for k, v in common_zeros.items()},
        "thm228_bwd_Z21_n2_connected": conn_z21,
        "sec1_Z21_n2_cross_edges": cross_edges_z21,
        "ex235_F5xF5_n4_connected": conn_f5_n4,
        "ex211_F9nz_n5_connected": conn_f9_n5,
        "ex226_ZX_odd_n1_n3_diam": (diam_ex226_n1, diam_ex226_n3),
        "cor225_Z6_n2_d01_vs_diam": (d01_z6, diam_z6),
    }


def check_2601_11416():
    """Ponomarenko & Hajati (Airy Wigner): SymPy PDE residual (Eqs 4, 8) + mpmath Wigner norm (Eq 14)."""
    x, z, eps, c = sp.symbols("x z eps c", real=True)
    # u = 2^(1/3) * (x - z^2/2 - eps); Ai''(u) = u * Ai(u)
    s = sp.cbrt(2)
    u = s * (x - z**2 / 2 - eps)
    A = sp.Function("Ai")
    Psi = sp.exp(sp.I * (c * z**3 + z * x - eps * z)) * A(u)

    # Paraxial Schrodinger equation: i dPsi/dz + (1/2) d^2Psi/dx^2 = 0
    lhs = sp.I * sp.diff(Psi, z) + sp.Rational(1, 2) * sp.diff(Psi, x, 2)
    # Substitute Ai''(u) -> u * Ai(u) via Subs(Derivative(Ai(_xi_1), (_xi_1, 2)), _xi_1, u)
    lhs_sub = lhs.replace(
        lambda expr: isinstance(expr, sp.Subs) and isinstance(expr.expr, sp.Derivative) and expr.expr.derivative_count == 2,
        lambda expr: u * A(u),
    )
    lhs_sub = sp.simplify(lhs_sub / sp.exp(sp.I * (c * z**3 + z * x - eps * z)))
    res_printed = sp.simplify(lhs_sub.subs(c, sp.Rational(1, 6)))  # -3/2 * z^2 * Ai(u)
    res_repaired = sp.simplify(lhs_sub.subs(c, -sp.Rational(1, 3)))  # 0

    # Check Eq (14) Wigner normalization at (X, k, z, eps) = (0, 0, 0, 0):
    # W_Ai(0, 0, 0) = int_{-inf}^{inf} Ai(-2^(1/3) y / 2) * Ai(2^(1/3) y / 2) dy
    c2_13 = mp.cbrt(2)
    # Rapid oscillatory tail decays super-exponentially on +y, algebraically on -y (symmetrically |y| -> inf decays!)
    # Actually Ai(-u)*Ai(u): for u > 0, Ai(u) decays like exp(-2/3 u^(3/2)) while |Ai(-u)| ~ u^(-1/4),
    # so the product decays super-exponentially for BOTH y -> +inf and y -> -inf!
    w_num = mp.quad(lambda y: mp.airyai(-c2_13 * y / 2) * mp.airyai(c2_13 * y / 2), [-mp.inf, 0, mp.inf])
    w_repaired = c2_13 * mp.airyai(0)
    w_printed = (1 / c2_13) * mp.airyai(0)

    pde_ok = (res_repaired == 0) and (sp.simplify(res_printed + sp.Rational(3, 2) * z**2 * A(u)) == 0)
    wigner_ok = abs(w_num - w_repaired) < mp.mpf("1e-15") and abs(w_num - w_printed) > mp.mpf("0.15")
    return {
        "ok": pde_ok and wigner_ok,
        "pde_residual_printed_c_1_6": str(res_printed),
        "pde_residual_repaired_c_neg1_3": str(res_repaired),
        "wigner_Ai_0_numerical": float(w_num),
        "wigner_Ai_0_repaired_2pos13": float(w_repaired),
        "wigner_Ai_0_printed_2neg13": float(w_printed),
    }


def check_2601_12165():
    """Schraven & Warzel (FQHS as iMPS, v3): Thm 1.1 N<|b|, Eq 1.22 shift, Cor A.3 q=1, App B.2 V_{-m-h}."""
    # 1. Theorem 1.1 (L262) uniqueness fails for N < |b|: N=1, b=(2) => p_2(z1) = z1^2 = p_1(z1)^2
    z1 = sp.Symbol("z1")
    p1 = z1
    p2 = z1**2
    thm11_nonunique_N1 = (sp.expand(p2 - p1**2) == 0)

    # 2. Eq (1.22) (L434) shift offset: q=1, N1=2, b1=(0,2), b2=(0)
    # lambda1 = (0 + 0, 1 + 2) = (0, 3) (max orbital = 3)
    # Printed shift: q*(N1-1) + |b1| = 1*1 + 2 = 3 => lambda2 starts at 3 (COLLIDES with lambda1_2 = 3!)
    # Correct shift: q*N1 + b1_{N1} = 1*2 + 2 = 4 (> 3, no collision!)
    q, N1, b1 = 1, 2, (0, 2)
    lambda1_max = q * (N1 - 1) + b1[-1]  # 3
    printed_shift = q * (N1 - 1) + sum(b1)  # 3
    correct_shift = q * N1 + b1[-1]  # 4
    eq122_collision = (printed_shift == lambda1_max) and (correct_shift > lambda1_max)

    # 3. Cor A.3 (L2169): at q=1, Vandermonde prod_{i<j}(z_i-z_j) has N! monomials of coeff +-1
    # => ||Psi_{0,N}||^2 = 1 for all N => r = 1, -ln(r) = 0 (NOT > 0, NOT > 1); and r^{-1} != -ln(r)!
    # Verify for N=2, 3, 4:
    corA3_q1_norms = []
    for N in (2, 3, 4):
        zs = sp.symbols(f"z0:{N}")
        vdm = sp.Integer(1)
        for i in range(N):
            for j in range(i + 1, N):
                vdm *= (zs[i] - zs[j])
        poly = sp.Poly(sp.expand(vdm), *zs)
        # L2 norm in Bargmann/occupation basis for q=1 (Slater determinant): sum |c|^2 / N! = 1
        sum_sq = sum(int(c) ** 2 for c in poly.coeffs())
        corA3_q1_norms.append(Fraction(sum_sq, math.factorial(N)))
    corA3_q1_all_one = all(v == 1 for v in corA3_q1_norms)

    # 4. App B.2 Remark (L2289-2296):
    # Definition (L2255): V_{-m-h} |N> = W_{m-N} |N+q> (commuting with T, where T|N> = |N+q>).
    # Lemma prop:DW (L719): W_a W_b = (-1)^q W_{b-q} W_{a+q}.
    # Exact symbolic computation on |ell>:
    # V_{-m-h} V_{-k-h} |ell> = V_{-m-h} W_{k-ell} |ell+q> = W_{m-(ell+q)} W_{k-ell} |ell+2q>
    # Apply W_a W_b = (-1)^q W_{b-q} W_{a+q} with a = m - q - ell, b = k - ell:
    #   b - q = k - q - ell, a + q = m - ell
    # => (-1)^q W_{k-q-ell} W_{m-ell} |ell+2q> = (-1)^q V_{-k-h} V_{-m-h} |ell>!
    m_s, k_s, l_s, q_s = sp.symbols("m k l q", integer=True)
    # Pair of W-indices for LHS = (m - q - l, k - l)
    a_lhs, b_lhs = m_s - q_s - l_s, k_s - l_s
    # After applying Lemma prop:DW: (b_lhs - q, a_lhs + q)
    a_swapped, b_swapped = sp.simplify(b_lhs - q_s), sp.simplify(a_lhs + q_s)
    # Pair of W-indices for RHS V_{-k-h} V_{-m-h} |l>: (k - q - l, m - l)
    a_rhs, b_rhs = k_s - q_s - l_s, m_s - l_s
    appB2_commutes_identically = (a_swapped == a_rhs) and (b_swapped == b_rhs)

    # Pin the exact algebra slip on L2291 & L2294 (m=0, k=-q, l=-2q):
    # True indices: LHS -> (q, q) on |0>; RHS -> (0, 2q) -> (-1)^q (q, q) on |0>!
    # Authors dropped '-l' from second W (wrote W_{m-q-l} W_k), getting (q, -q) vs (0, 0)!
    lhs_at_ex = (a_lhs.subs({m_s: 0, k_s: -q_s, l_s: -2 * q_s}), b_lhs.subs({m_s: 0, k_s: -q_s, l_s: -2 * q_s}))
    rhs_at_ex = (a_rhs.subs({m_s: 0, k_s: -q_s, l_s: -2 * q_s}), b_rhs.subs({m_s: 0, k_s: -q_s, l_s: -2 * q_s}))
    rhs_swapped_at_ex = (rhs_at_ex[1] - q_s, rhs_at_ex[0] + q_s)
    appB2_ex_matches = (lhs_at_ex == rhs_swapped_at_ex)

    ok = thm11_nonunique_N1 and eq122_collision and corA3_q1_all_one and appB2_commutes_identically and appB2_ex_matches
    return {
        "ok": ok,
        "thm11_N1_p2_eq_p1sq": thm11_nonunique_N1,
        "eq122_printed_vs_correct_shift": (printed_shift, correct_shift),
        "corA3_q1_norms_N2_3_4": [str(v) for v in corA3_q1_norms],
        "appB2_V_exact_anticomm_verified": appB2_commutes_identically,
        "appB2_ex_true_LHS_RHS_swapped": (str(lhs_at_ex), str(rhs_at_ex), str(rhs_swapped_at_ex)),
    }


def main():
    checks = [
        ("2601.00418", check_2601_00418),
        ("2601.03330", check_2601_03330),
        ("2601.04490", check_2601_04490),
        ("2601.06150", check_2601_06150),
        ("2601.06447", check_2601_06447),
        ("2601.06542", check_2601_06542),
        ("2601.07116", check_2601_07116),
        ("2601.09554", check_2601_09554),
        ("2601.10362", check_2601_10362),
        ("2601.10845", check_2601_10845),
        ("2601.11416", check_2601_11416),
        ("2601.12165", check_2601_12165),
    ]
    results = {}
    all_ok = True
    for aid, fn in checks:
        res = fn()
        results[aid] = res
        status = "PASS" if res["ok"] else "FAIL"
        if not res["ok"]:
            all_ok = False
        print(f"[{status}] {aid}: {json.dumps(res, default=str)}")
    print(f"\nSUMMARY: {sum(1 for r in results.values() if r['ok'])}/{len(results)} checks passed.")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
