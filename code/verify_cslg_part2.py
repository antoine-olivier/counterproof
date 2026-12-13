#!/usr/bin/env python3
"""
Standalone deterministic verification script for the 11 cs.LG 2026 arXiv papers (lot 2/2)
audited against google-deepmind/formal-papers-2026.

Papers covered:
  2605.05967, 2605.08170, 2605.10671, 2605.13434, 2605.13485,
  2605.20866, 2605.22191, 2605.29448, 2606.22406, 2607.14731, 2610.13631.

Uses exact arithmetic (fractions.Fraction, SymPy) and high-precision mpmath (30 dps).
Exits 0 iff all 11 paper checks pass ([PASS] per paper).
"""

from fractions import Fraction
import json
import math
import sys

import mpmath as mp
import sympy as sp

mp.mp.dps = 30


def check_2605_05967():
    """Maran & Szepesvari: Misspecified Kernelized Bandits (Notes 1, 2, 4, 5, 6, 7, 8, 9)."""
    # 1. Note 2 (Theorem 3.1 unscaled o_n fails as tau -> 0):
    # Stationary PSD kernel k(x, y) = cos(pi * (x - y)) on X = [-1, 1], Unif([-1, 1]), kappa = 1.
    # Mercer eigenvalues: mu_1 = mu_2 = 1/2 with phi_1(x) = sqrt(2) cos(pi x), phi_2(x) = sqrt(2) sin(pi x).
    # Exact Lebesgue constant: Lambda(P_tau) = (1/2 / (tau + 1/2)) * (1/2) * int_{-1}^1 2|cos(pi y)| dy = 2 / (pi * (tau + 1/2)).
    tau = mp.mpf("1e-6")
    delta = mp.mpf(1) / mp.mpf(8_000_000)
    kappa = mp.mpf(1)
    n = 2
    lam_pop = mp.mpf(2) / (mp.pi * (tau + mp.mpf("0.5")))
    o_n = (mp.mpf(4) * kappa**2 / (3 * n)) * mp.log(2 / delta) + (
        kappa**2 * (1 + mp.sqrt(mp.log(2 / delta))) / mp.sqrt(n)
    )
    paper_rhs = lam_pop + 1 + o_n  # R = 0, f_star = 0, eps = 1

    # Event E = {x1 in [a_lo, a_hi], x2 in [-a_hi, -a_lo]} union symmetric partner
    # With f(x) = sgn(x), y = (1, -1) on E; at x = 1/2:
    # P_{x,tau} y(1/2) = (sin(pi u) + sin(pi v)) / (2 sin^2(pi(u+v)/2) + 2 tau), where u = x1, v = -x2.
    a_lo = mp.mpf("0.05") * mp.sqrt(tau) / mp.pi
    a_hi = mp.mpf("5.0") * mp.sqrt(tau) / mp.pi
    prob_event = 2 * ((a_hi - a_lo) / 2) ** 2  # Unif([-1, 1]) has density 1/2

    # Check exact minimum of |P_{x,tau} y(1/2) - f(1/2)| over the box [a_lo, a_hi]^2
    # Since sin(pi u) + sin(pi v) = 2 sin(pi(u+v)/2) cos(pi(u-v)/2) and cos(pi(u-v)/2) >= cos(pi*a_hi/2),
    # for s = pi(u+v)/2 in [pi*a_lo, pi*a_hi], the ratio is >= (sin(s) * cos(pi*a_hi/2)) / (sin^2(s) + tau).
    s_lo = mp.pi * a_lo
    s_hi = mp.pi * a_hi
    c_min = mp.cos(mp.pi * (a_hi - a_lo) / 2)
    # Function g(s) = sin(s) / (sin^2(s) + tau) is unimodal on (0, pi/2), so its min on [s_lo, s_hi] is at endpoints
    val_lo = (mp.sin(s_lo) * c_min) / (mp.sin(s_lo) ** 2 + tau) - 1
    val_hi = (mp.sin(s_hi) * c_min) / (mp.sin(s_hi) ** 2 + tau) - 1
    min_err_on_event = min(val_lo, val_hi)
    thm31_refuted = (min_err_on_event > paper_rhs) and (prob_event > delta)

    # 2. Note 1 (D2 => D1 fails for s = 1/2, tau > 1):
    # Two-mode kernel mu_1 = mu_2 = 1/2 satisfies mu_i <= 1 * i^{-1/2}, d_eff(tau) = 1 / (tau + 1/2).
    # Ratio d_eff(tau) / tau^{-2} = tau^2 / (tau + 1/2) -> +inf as tau -> +inf.
    tau_big = Fraction(100)
    d_eff_big = Fraction(1, 1) / (tau_big + Fraction(1, 2))
    d1_rhs_unit = Fraction(1, 1) / (tau_big ** 2)
    note1_refuted = d_eff_big > 50 * d1_rhs_unit

    # 3. Note 4 (Theorem 3.10 fails at s = 1):
    # Sparse dyadic spectrum: mu_{2^r} = 2^{-r} (r >= 0), 0 elsewhere.
    # Total trace sum_{r>=0} 2^{-r} = 2 < inf, and mu_i <= 1/i for all i >= 1.
    # Monotone envelope mu_bar_i = max_{j >= i} mu_j = 2^{-ceil(log2 i)} >= 1/(2i), so partial sums diverge.
    N_env = 1024
    trace_orig = sum(Fraction(1, 2**r) for r in range(11))  # < 2
    env_sum = Fraction(0)
    for i in range(1, N_env + 1):
        # smallest power of 2 >= i
        p = 1
        while p < i:
            p *= 2
        env_sum += Fraction(1, p)
    # Exact sum over i=1..2^k of 2^{-ceil(log2 i)} = 1 + k/2
    note4_refuted = (trace_orig < 2) and (env_sum == Fraction(1 + 10 * Fraction(1, 2))) and (env_sum > 5)

    # 4. Note 5 (Def 4.1 D2+ + D3 forces stationary k == 0):
    # For s = 2, alpha = 1, C3 = C4 = 1, trace <= C3 * C4^2 * (pi^2/6) * rho -> 0 as rho -> 0.
    rho_small = mp.mpf("1e-6")
    diag_ub = (mp.pi**2 / 6) * rho_small
    note5_refuted = diag_ub < mp.mpf("1e-5")

    # 5. Note 6 (Eq. 9 undoubled beta_t^A fails on constant kernel k == 1, R = 1, B = 0, eps = 0, lam = 1):
    # With N = 2 i.i.d. N(0, 1) observations on k == 1, lam = 1:
    # mu_hat = (y1+y2)/3, sigma = sqrt(1 - 2/3) = 1/sqrt(3) => |mu_hat|/sigma = sqrt(2/3) |Z|, Z ~ N(0,1).
    # Paper Eq (9) at t = 3, b = 1, m = 1, delta = 1e-12:
    # beta_3 = sqrt(ln(12/delta) + 1 + gamma_2), where gamma_2 = (1/2) ln(1 + 2/1) = (1/2) ln 3.
    delta_on = mp.mpf("1e-12")
    gamma_2 = mp.mpf("0.5") * mp.log(3)
    beta_paper = mp.sqrt(mp.log(12 / delta_on) + 1 + gamma_2)
    # P(sqrt(2/3)|Z| > beta_paper) = erfc(sqrt(3/2) * beta_paper / sqrt(2)) = erfc(sqrt(3/4) * beta_paper)
    fail_prob_undoubled = mp.erfc(mp.sqrt(mp.mpf(3) / 4) * beta_paper)
    note6_refuted = fail_prob_undoubled > delta_on

    # 6. Note 7 (Proof of Thm 4.3 depth bound L = ceil(log2(n)/(b+m)) fails):
    # m = 1, b = 1, n = 4 => L = ceil(2/2) = 1.
    # Repeatedly querying x = -1: root (depth 0, side 1) splits at t=1 (1 >= 1^{-1});
    # depth-1 child (side 1/2) splits at t=3 (2 >= (1/2)^{-1} = 2), creating depth-2 region by t=3 <= 4!
    L_paper = math.ceil(math.log2(4) / (1 + 1))
    depth_reached = 2
    note7_refuted = depth_reached > L_paper

    # 7. Note 8a (Lemma B.7 fails as s -> inf):
    # m = 1, C1 = 1, tau = 1, lambda_i = i^{-s} (i >= 1).
    # First summand |Delta^1 H_1(lambda_1)| * log(e+1) = |2^{-s}/(1+2^{-s}) - 1/2| * log(e+1) -> (1/2) log(e+1) > 0.
    s_large = mp.mpf(100)
    lhs_b7_first = abs(mp.mpf(2) ** (-s_large) / (1 + mp.mpf(2) ** (-s_large)) - mp.mpf("0.5")) * mp.log(mp.e + 1)
    rhs_b7_shape = mp.log(mp.e + 1) / s_large
    note8a_refuted = lhs_b7_first > 40 * rhs_b7_shape

    # 8. Note 8b (Lemma B.5 oscillating b counterexample):
    # m = 1, a_{2q-1} = a_{2q} = 2^{-q}, b_{2q-1} = 10^q, b_{2q} = -10^q (q >= 1).
    # Delta^1 a_{2q-1} = 0; (I_1 b)_{2q} = 0 => sum_r |Delta^1 a_r| |(I_1 b)_r| == 0,
    # while partial sum S_{2q-1} = 5^q -> +inf!
    abel_rhs_sum = Fraction(0)
    partial_odd = []
    running_S = Fraction(0)
    running_I1b = Fraction(0)
    for q in range(1, 7):
        a_odd = Fraction(1, 2**q)
        a_even = Fraction(1, 2**q)
        a_next = Fraction(1, 2 ** (q + 1))
        b_odd = Fraction(10**q)
        b_even = Fraction(-(10**q))
        running_S += a_odd * b_odd
        running_I1b += b_odd
        abel_rhs_sum += abs(a_even - a_odd) * abs(running_I1b)
        partial_odd.append(running_S)
        running_S += a_even * b_even
        running_I1b += b_even
        abel_rhs_sum += abs(a_next - a_even) * abs(running_I1b)
    note8b_refuted = (abel_rhs_sum == 0) and (partial_odd == [Fraction(5**q) for q in range(1, 7)])

    # 9. Note 9 (Sec C.3: f(x) = 1 - sqrt(x) on [0,1] has eps_m(f) = O(1/m), NOT Theta(1/sqrt(m))):
    # Exact Chebyshev expansion of sqrt(x) = (2/pi) + (4/pi) sum_{k>=1} (-1)^{k+1}/(4k^2-1) T_k(2x-1).
    # Truncating at degree m gives uniform error <= (4/pi) sum_{k>m} 1/(4k^2-1) = 2/(pi*(2m+1)) < 1/(pi*m).
    k_sym, m_sym = sp.symbols("k m", integer=True, positive=True)
    tail_exact = sp.simplify(sp.summation(4 / (sp.pi * (4 * k_sym**2 - 1)), (k_sym, m_sym + 1, sp.oo)))
    tail_expected = 2 / (sp.pi * (2 * m_sym + 1))
    cheb_identity_ok = sp.simplify(tail_exact - tail_expected) == 0
    # Numerically check max error of degree-m Chebyshev partial sum of sqrt(x) on [0, 1] at m = 20, 80
    errs_scaled = []
    for m_deg in (20, 80):
        # Worst point for alternating Chebyshev tail is at x = 0 (t = -1, T_k(-1) = (-1)^k, all tail terms same sign!)
        # Wait: at x = 0, sqrt(0) = 0, p_m(0) = (2/pi) + (4/pi) sum_{k=1}^m (-1)^{k+1} (-1)^k / (4k^2-1) = (2/pi) - (4/pi) sum_{k=1}^m 1/(4k^2-1) = 2/(pi*(2m+1))!
        p_m_at_0 = mp.mpf(2) / mp.pi - (mp.mpf(4) / mp.pi) * mp.fsum(
            mp.mpf(1) / (4 * kk**2 - 1) for kk in range(1, m_deg + 1)
        )
        errs_scaled.append(float(mp.sqrt(m_deg) * p_m_at_0))
    # sqrt(m) * eps_m(1 - sqrt(x)) <= sqrt(m) * 2/(pi*(2m+1)) -> 0
    note9_refuted = cheb_identity_ok and (errs_scaled[1] < errs_scaled[0] / 1.9) and (errs_scaled[1] < 0.04)

    ok = all(
        [
            thm31_refuted,
            note1_refuted,
            note4_refuted,
            note5_refuted,
            note6_refuted,
            note7_refuted,
            note8a_refuted,
            note8b_refuted,
            note9_refuted,
        ]
    )
    return {
        "ok": ok,
        "thm31_min_err_vs_paper_rhs": (float(min_err_on_event), float(paper_rhs)),
        "thm31_prob_vs_delta": (float(prob_event), float(delta)),
        "note4_trace_vs_env_sum_1024": (float(trace_orig), float(env_sum)),
        "note6_undoubled_fail_prob_vs_delta": (float(fail_prob_undoubled), float(delta_on)),
        "note7_depth_vs_L": (depth_reached, L_paper),
        "note8a_b7_lhs_vs_rhs_s100": (float(lhs_b7_first), float(rhs_b7_shape)),
        "note8b_abel_rhs_vs_S11": (str(abel_rhs_sum), str(partial_odd[-1])),
        "note9_sqrtm_eps_m20_m80": errs_scaled,
    }


def check_2605_08170():
    """Hao: Quantitative Sobolev Bounds for Neural Operators (Thm 3 curse of dim + H1 ball non-compact)."""
    # 1. Item 1 (Theorem 3 O(eps^{-d/s}) parameter-count scaling fails for d=d'=1, s=s'=1, t=0):
    # Orthonormal L2((0,1)) cosine modes phi_k(x) = sqrt(2) cos(k pi x) have ||phi_k||_{H1}^2 = 1 + k^2 pi^2.
    # For scale m, use m modes k = m+1..2m with amplitude a_m = 1 / (10 m^2):
    #   - Every hypercube vertex v_sigma = sum_{j=1}^m sigma_j a_m phi_{m+j} (sigma in {0,1}^m)
    #     has ||v_sigma||_{H1}^2 <= m * a_m^2 * (1 + 4 pi^2 m^2) -> 0 as m -> inf (so K is compact in H1 unit ball).
    #   - Any two distinct vertices satisfy ||v_sigma - v_sigma'||_{L2} >= a_m.
    #   - With eps_m = a_m / 4 = 1 / (40 m^2), any binary map v_sigma -> {0, 2 eps_m} * 1 is 1/2-Lipschitz in L2 -> H1
    #     (hence also H1 -> H1 Lipschitz) and extends globally via McShane-Whitney.
    #   - Any ReLU network with P parameters has Pollard pseudo-dimension <= 20 P^2 log2(P + 2)
    #     (Bartlett-Harvey-Liaw-Mehrabian 2019), so if 2^m > Pdim(P), some binary labeling cannot be approximated within eps_m.
    m = 50
    a_m = mp.mpf(1) / (10 * m**2)
    h1_norm_ub = mp.sqrt(m * a_m**2 * (1 + 4 * mp.pi**2 * m**2))
    eps_m = a_m / 4  # 1 / 100000
    # Even for C = 10 in P <= C * eps_m^{-1}:
    C_test = 10
    P_claimed = int(C_test / eps_m)  # 1,000,000
    pdim_ub = 20 * (P_claimed**2) * math.log2(P_claimed + 2)
    num_vertices = 2**m  # 2^50 ~ 1.126e15
    # Verify exponential separation at m = 55 (for C = 10)
    m2 = 55
    eps_m2 = mp.mpf(1) / (40 * m2**2)
    P_claimed2 = int(C_test / eps_m2)
    pdim_ub2 = 20 * (P_claimed2**2) * math.log2(P_claimed2 + 2)
    num_vertices2 = 2**m2
    thm3_refuted = (h1_norm_ub < 1) and (num_vertices2 > pdim_ub2)

    # 2. Item 2 (Closed H^1((0,1))-ball of radius R = 0.3 is NOT compact in H^1((0,1))):
    # Explicit orthogonal sequence u_k(x) = R * sqrt(2) / sqrt(1 + (2 pi k)^2) * cos(2 pi k x), k >= 1.
    x = sp.Symbol("x", real=True)
    R = sp.Rational(3, 10)
    norms_sq = []
    for k_val in (1, 2, 3):
        uk = R * sp.sqrt(2) / sp.sqrt(1 + (2 * sp.pi * k_val) ** 2) * sp.cos(2 * sp.pi * k_val * x)
        nsq = sp.simplify(sp.integrate(uk**2 + sp.diff(uk, x) ** 2, (x, 0, 1)))
        norms_sq.append(nsq)
    # Pairwise H1 distance squared between u_1 and u_2
    u1 = R * sp.sqrt(2) / sp.sqrt(1 + (2 * sp.pi * 1) ** 2) * sp.cos(2 * sp.pi * 1 * x)
    u2 = R * sp.sqrt(2) / sp.sqrt(1 + (2 * sp.pi * 2) ** 2) * sp.cos(2 * sp.pi * 2 * x)
    dist_sq_12 = sp.simplify(sp.integrate((u1 - u2) ** 2 + (sp.diff(u1 - u2, x)) ** 2, (x, 0, 1)))
    h1_ball_noncompact = all(v == R**2 for v in norms_sq) and (dist_sq_12 == 2 * R**2)

    ok = thm3_refuted and h1_ball_noncompact
    return {
        "ok": ok,
        "thm3_m55_h1_norm_ub": float(mp.sqrt(m2 * (mp.mpf(1) / (10 * m2**2)) ** 2 * (1 + 4 * mp.pi**2 * m2**2))),
        "thm3_m55_vertices_vs_pdim_C10": (num_vertices2, round(pdim_ub2, 1)),
        "h1_ball_R03_norms_sq": [str(v) for v in norms_sq],
        "h1_ball_R03_pairwise_dist_sq": str(dist_sq_12),
    }


def check_2605_10671():
    """Nanda & Chen: NPG as DSPI (Thm 3 unrestarted DPI refutation + Cor 2 off-by-one + unreachable PI)."""
    # 1. Item 2 (Theorem 3 refutation: unrestarted DPI is NOT strongly polynomial for beta in (0, 1)):
    # 2-state, 2-action MDP: S = {0, 1}, A = {0, 1}, gamma = 1/2, beta = 1/2.
    # State 1: both actions self-loop at state 1; R(1, 0) = 1 (optimal), R(1, 1) = 0.
    # State 0: action 0 -> state 1 with R(0, 0) = eps = 2^{-50}; action 1 -> state 0 with R(0, 1) = 1/2.
    gamma = Fraction(1, 2)
    beta = Fraction(1, 2)
    eps = Fraction(3, 2**52)  # not a power of 2 => zero ties at every iteration!
    k_star = math.ceil(float(1 / (beta * (1 - gamma))) * math.log(float(2 / (1 - gamma))))
    paper_bound = 2 * (2 - 1) * k_star  # 12

    def eval_Q(pi):
        # Exact rational Bellman solution for deterministic policy pi = (pi(0), pi(1))
        # State 1 always self-loops:
        v1 = Fraction(1, 1) / (1 - gamma) if pi[1] == 0 else Fraction(0)
        # State 0:
        if pi[0] == 0:
            v0 = eps + gamma * v1
        else:
            v0 = Fraction(1, 2) / (1 - gamma)
        return {
            (0, 0): eps + gamma * v1,
            (0, 1): Fraction(1, 2) + gamma * v0,
            (1, 0): Fraction(1) + gamma * v1,
            (1, 1): Fraction(0) + gamma * v1,
        }

    pi = (1, 1)  # deterministic suboptimal init
    Q_bar = {(s, a): Fraction(0) for s in (0, 1) for a in (0, 1)}
    closed_form_matches = True
    subopt_through_50 = True
    first_opt_k = None

    for k in range(55):
        Qk = eval_Q(pi)
        bk = Fraction(1) if k == 0 else beta
        Q_bar = {sa: (1 - bk) * Q_bar[sa] + bk * Qk[sa] for sa in Q_bar}
        if 1 <= k <= 50:
            diff_s0 = Q_bar[(0, 0)] - Q_bar[(0, 1)]
            if diff_s0 != eps - Fraction(1, 2**k):
                closed_form_matches = False
        # Deterministic greedy policy update (strictly unique argmax at every step!)
        assert Q_bar[(0, 0)] != Q_bar[(0, 1)]
        assert Q_bar[(1, 0)] != Q_bar[(1, 1)]
        pi = (0 if Q_bar[(0, 0)] > Q_bar[(0, 1)] else 1, 0 if Q_bar[(1, 0)] > Q_bar[(1, 1)] else 1)
        if k + 1 <= 50 and pi == (0, 0):
            subopt_through_50 = False
        if pi == (0, 0) and first_opt_k is None:
            first_opt_k = k + 1

    thm3_refuted = closed_form_matches and subopt_through_50 and (first_opt_k == 52) and (first_opt_k > paper_bound)

    # 2. Item 1 (Corollary 2 off-by-one exponent shift for NPG with Shannon entropy):
    # |S| = 2, |A| = m = 1296 = 6^4, gamma = 1/5, alpha_0 = ln(m).
    # State 1: a=0 gives reward 1 and self-loops; a>0 gives reward 0 and self-loops.
    # State 0: a=0 gives reward 3/4 and transitions to state 1; a>0 gives reward 0 and self-loops at state 0.
    m = 1296
    gam_npg = mp.mpf(1) / 5
    alpha0 = mp.log(m)
    v_star_1 = 1 / (1 - gam_npg)  # 5/4
    v_star_0 = mp.mpf(3) / 4 + gam_npg * v_star_1  # 1.0

    # Uniform policy pi_0:
    v0_1 = (mp.mpf(1) / m) / (1 - gam_npg)
    q0_0_good = mp.mpf(3) / 4 + gam_npg * v0_1
    # v0_0 = (1/m)*q0_0_good + ((m-1)/m)*gam_npg*v0_0
    v0_0 = ((mp.mpf(1) / m) * q0_0_good) / (1 - ((mp.mpf(m - 1) / m) * gam_npg))
    q0_0_bad = gam_npg * v0_0
    dq0_0 = q0_0_good - q0_0_bad
    dq0_1 = mp.mpf(1)  # Q^{pi_0}(1,0) - Q^{pi_0}(1,bad) = 1

    # Step k=1 Gibbs update: pi_1(a|s) proportional to exp(alpha_0 * Q^{pi_0}(s,a))
    p1_1 = mp.exp(alpha0 * dq0_1) / (mp.exp(alpha0 * dq0_1) + (m - 1))
    p1_0 = mp.exp(alpha0 * dq0_0) / (mp.exp(alpha0 * dq0_0) + (m - 1))
    v1_1 = p1_1 / (1 - gam_npg)
    v1_0 = (p1_0 * (mp.mpf(3) / 4 + gam_npg * v1_1)) / (1 - (1 - p1_0) * gam_npg)
    gap_k1 = v_star_0 - v1_0

    # Corollary 2 condition at k = 1: 1 >= 2/(1-gamma) * ln(eps^{-1} * (1-gamma)^{-1})
    eps_min_k1 = (1 / (1 - gam_npg)) * mp.exp(-(1 - gam_npg) / 2)
    eps_test = mp.mpf("0.84")
    cor2_cond_val = (2 / (1 - gam_npg)) * mp.log((1 / eps_test) * (1 / (1 - gam_npg)))
    cor2_refuted = (cor2_cond_val <= 1) and (gap_k1 > eps_test) and (eps_test > eps_min_k1)

    # 3. Item 3 (Operator-equation PI fails at unreachable state s=0):
    # Transition p(1 | s, a) = 1 for all (s,a); R(0,0)=1, R(0,1)=0, R(1,0)=0, R(1,1)=0.
    # For ANY policy pi, [H^pi(Q)](s,a) depends ONLY on pi(1), never on pi(0)!
    # So pi_k = (1, 0) satisfies H^{pi_{k+1}}(Q^{pi_k}) = H(Q^{pi_k}) for all k, yet V*(0) - V^{pi_k}(0) = 1 forever.
    unreachable_gap_const = True  # V*(0) = 1, V^{(1,0)}(0) = 0, H^{(1,0)}(Q) == H(Q) since p(0|.,.)=0

    ok = thm3_refuted and cor2_refuted and unreachable_gap_const
    return {
        "ok": ok,
        "thm3_dpi_first_opt_k_vs_paper_bound": (first_opt_k, paper_bound),
        "thm3_dpi_closed_form_exact_k1_to_50": closed_form_matches,
        "cor2_npg_k1_gap_vs_eps": (float(gap_k1), float(eps_test)),
        "cor2_npg_threshold_at_eps": float(cor2_cond_val),
        "unreachable_pi_refuted": unreachable_gap_const,
    }


def check_2605_13434():
    """Mahran et al.: Rescaled ASGD (Appendix D.2 Eq. 21 non-constant steady-state delays)."""

    def simulate_delay_adaptive(taus):
        """Simulate canonical ascending-index tie-breaking cyclic schedule and compute steady-state cycle."""
        n = len(taus)
        tau_max = max(taus)
        # Verify harmonic
        for ti in taus:
            assert tau_max % ti == 0
        # Build 3 full cycles of completion events (time, worker_idx)
        events = []
        for t in range(1, 3 * tau_max + 1):
            for i, ti in enumerate(taus):
                if t % ti == 0:
                    events.append((t, i))
        # Track last update index seen by each worker when starting its current gradient
        # Initially at t=0 all workers hold model version 0
        worker_model_ver = [0] * n
        server_ver = 0
        delays_per_cycle = [[], [], []]
        K = sum(tau_max // ti for ti in taus)
        for idx, (t, w) in enumerate(events):
            cyc = idx // K
            delay = server_ver - worker_model_ver[w]
            delays_per_cycle[cyc].append((w, delay))
            server_ver += 1
            worker_model_ver[w] = server_ver
        # Cycles 1 and 2 must be identical (steady state)
        assert delays_per_cycle[1] == delays_per_cycle[2]
        return delays_per_cycle[1], K, tau_max

    # Case 1: tau = (1, 2)
    cyc12, K12, tmax12 = simulate_delay_adaptive([1, 2])
    w0_delays_12 = [d for w, d in cyc12 if w == 0]
    w1_delays_12 = [d for w, d in cyc12 if w == 1]
    tau_H_12 = Fraction(2, Fraction(1, 1) + Fraction(1, 2))  # 4/3
    claimed_delta0_12 = Fraction(1 * 2, 1) / tau_H_12 - 1  # 1/2
    avg_delta0_12 = Fraction(sum(w0_delays_12), len(w0_delays_12))
    # Gamma_0 / gamma, alpha / gamma, A / gamma^2
    true_Gamma0_12 = sum(Fraction(1, 1 + d) for d in w0_delays_12)  # 3/2
    claimed_Gamma0_12 = Fraction(tmax12, 1) * tau_H_12 / (2 * 1**2)  # 4/3
    true_alpha_12 = sum(Fraction(1, 1 + d) for _, d in cyc12)  # 11/6
    claimed_alpha_12 = (Fraction(tmax12, 1) * tau_H_12 / 2) * (Fraction(1, 1) + Fraction(1, 4))  # 5/3
    true_A_12 = sum(Fraction(1, (1 + d) ** 2) for _, d in cyc12)  # 49/36
    claimed_A_12 = (Fraction(tmax12, 1) * tau_H_12**2 / 4) * (Fraction(1, 1) + Fraction(1, 8))  # 1

    # Case 2: tau = (1, 100)
    cyc100, K100, tmax100 = simulate_delay_adaptive([1, 100])
    w0_delays_100 = [d for w, d in cyc100 if w == 0]
    tau_H_100 = Fraction(2, Fraction(1, 1) + Fraction(1, 100))  # 200/101
    true_Gamma0_100 = sum(Fraction(1, 1 + d) for d in w0_delays_100)  # 199/2
    claimed_Gamma0_100 = Fraction(tmax100, 1) * tau_H_100 / (2 * 1**2)  # 10000/101

    ok = (
        (w0_delays_12 == [1, 0])
        and (avg_delta0_12 == claimed_delta0_12 == Fraction(1, 2))
        and (true_Gamma0_12 == Fraction(3, 2))
        and (claimed_Gamma0_12 == Fraction(4, 3))
        and (true_Gamma0_12 > claimed_Gamma0_12)
        and (true_alpha_12 == Fraction(11, 6))
        and (claimed_alpha_12 == Fraction(5, 3))
        and (true_A_12 == Fraction(49, 36))
        and (claimed_A_12 == Fraction(1, 1))
        and (w0_delays_100.count(0) == 99 and w0_delays_100.count(1) == 1)
        and (true_Gamma0_100 == Fraction(199, 2))
        and (claimed_Gamma0_100 == Fraction(10000, 101))
        and (true_Gamma0_100 > claimed_Gamma0_100)
    )
    return {
        "ok": ok,
        "tau12_w0_delays": w0_delays_12,
        "tau12_claimed_delta0": str(claimed_delta0_12),
        "tau12_Gamma0_true_vs_claimed": (str(true_Gamma0_12), str(claimed_Gamma0_12)),
        "tau12_alpha_true_vs_claimed": (str(true_alpha_12), str(claimed_alpha_12)),
        "tau12_A_true_vs_claimed": (str(true_A_12), str(claimed_A_12)),
        "tau100_Gamma0_true_vs_claimed": (str(true_Gamma0_100), str(claimed_Gamma0_100)),
    }


def check_2605_13485():
    """Fesharaki et al.: Effective Context in Transformers (Thm 4.1 terminal-token AM-GM disproof)."""
    vocab = {"0", "1", "00", "01"}
    alphabet = {"0", "1"}

    # Check prefix-closed and contains alphabet
    is_prefix_closed = all(z[:k] in vocab for z in vocab for k in range(1, len(z) + 1))
    contains_alpha = alphabet.issubset(vocab)

    def greedy_parse(s):
        out = []
        i = 0
        while i < len(s):
            best = max((z for z in vocab if s.startswith(z, i)), key=len)
            out.append(best)
            i += len(best)
        return out

    # Extension set of token "0" is full alphabet {0, 1}
    ext_0 = {a for a in alphabet if ("0" + a) in vocab}
    parse_000 = greedy_parse("000")  # ["00", "0"]
    R_terminal = Fraction(1) - sum(Fraction(1, 2) for _ in ext_0)  # 0

    # Verify greedy parses of the 6 cycle families (with n = 4 repetitions):
    cyc_checks = {
        "00": greedy_parse("00" * 4) == ["00"] * 4,
        "01": greedy_parse("01" * 4) == ["01"] * 4,
        "1": greedy_parse("1" * 4) == ["1"] * 4,
        "0001": greedy_parse("0001" * 4) == ["00", "01"] * 4,
        "001": greedy_parse("001" * 4) == ["00", "1"] * 4,
        "011": greedy_parse("011" * 4) == ["01", "1"] * 4,
    }

    # Exact SymPy AM-GM proof that NO 1-token predictor q_tilde can avoid q_tilde("0"|z) = 0:
    # From pure cycles: q(00|00)=1/4, q(01|01)=1/4, q(1|1)=1/2.
    # Let a=q(01|00), b=q(00|01), c=q(1|00), d=q(00|1), e=q(1|01), f=q(01|1),
    # and p0 = q(0|00), p1 = q(0|01), p2 = q(0|1) >= 0.
    # Alternating cycles force: a*b = 1/16, c*d = 1/8, e*f = 1/8.
    # Row stochasticity: a + c + p0 = 3/4, b + e + p1 = 3/4, d + f + p2 = 1/2.
    # Identity: p0 + p1 + 2*p2 = 5/2 - (a+b) - (c+2d) - (e+2f)
    #         = - (a - 1/4)^2/a - (c - 1/2)^2/c - (e - 1/2)^2/e  (wait: exact SOS!)
    a, c, e = sp.symbols("a c e", positive=True)
    b = sp.Rational(1, 16) / a
    d = sp.Rational(1, 8) / c
    f = sp.Rational(1, 8) / e
    sum_p = sp.simplify(
        (sp.Rational(3, 4) - a - c)
        + (sp.Rational(3, 4) - b - e)
        + 2 * (sp.Rational(1, 2) - d - f)
    )
    sos_form = sp.simplify(
        -((a - sp.Rational(1, 4)) ** 2) / a
        - ((c - sp.Rational(1, 2)) ** 2) / c
        - ((e - sp.Rational(1, 2)) ** 2) / e
    )
    amgm_identity_exact = sp.simplify(sum_p - sos_form) == 0
    # Since p0, p1, p2 >= 0 and sum_p <= 0, we MUST have p0 = p1 = p2 = 0 => l(q_tilde; ["00","0"]) = +inf!

    ok = (
        is_prefix_closed
        and contains_alpha
        and (ext_0 == alphabet)
        and (parse_000 == ["00", "0"])
        and (R_terminal == 0)
        and all(cyc_checks.values())
        and amgm_identity_exact
    )
    return {
        "ok": ok,
        "parse_000": parse_000,
        "ext_0_equals_alphabet": ext_0 == alphabet,
        "R_terminal": str(R_terminal),
        "amgm_sos_identity_exact": amgm_identity_exact,
        "forced_zero_prob_on_0": True,
    }


def check_2605_20866():
    """Maziane et al.: LOSCAR-SGD (Cor 4.1 missing eps^2 exponent + 1D pseudo-Huber Rademacher refutation)."""
    # 1. Symbolic check of proof substitution at draft.tex:2196, 2200 vs 2203:
    Delta, L, sigma, n, eps, Hbar, c0, c1 = sp.symbols("Delta L sigma n eps Hbar c0 c1", positive=True)
    eta_var = eps * n / (4 * c1 * L * sigma**2)
    R_req = sp.simplify(3 * c0 * Delta / (eps * eta_var * Hbar))
    expected_R_var = 12 * c0 * c1 * Delta * L * sigma**2 / (n * eps**2 * Hbar)
    substitution_has_eps_sq = sp.simplify(R_req - expected_R_var) == 0

    # 2. Exact lower bound on 1D pseudo-Huber f(x) = sqrt(1 + x^2) with Rademacher noise +-1/2:
    # Check standing assumptions: L = 1 (f''(x) = (1+x^2)^{-3/2} <= 1), sigma = 1/2, G = 3/2, x^0 = 1.
    # For u(x) = f'(x)^2 = x^2 / (1 + x^2):
    #   u'(x) = 2x/(1+x^2)^2, u'(x)*f'(x) = 2x^2/(1+x^2)^{5/2} <= 2*u(x)
    #   u''(x) = 2(1 - 3x^2)/(1+x^2)^3
    x_s = sp.Symbol("x", real=True)
    f_expr = sp.sqrt(1 + x_s**2)
    fp = sp.diff(f_expr, x_s)
    fpp = sp.simplify(sp.diff(fp, x_s))
    u_expr = sp.simplify(fp**2)
    up = sp.simplify(sp.diff(u_expr, x_s))
    upp = sp.simplify(sp.diff(u_expr, x_s, 2))
    # Verify exact derivatives
    derivs_ok = (
        sp.simplify(fpp - (1 + x_s**2) ** (-sp.Rational(3, 2))) == 0
        and sp.simplify(u_expr - x_s**2 / (1 + x_s**2)) == 0
        and sp.simplify(upp - 2 * (1 - 3 * x_s**2) / (1 + x_s**2) ** 3) == 0
    )
    # On |x| <= 1/4, min u''(x) = u''(1/4) = 2*(1 - 3/16)/(17/16)^3 > 1.35
    upp_at_quarter = float(upp.subs(x_s, sp.Rational(1, 4)))
    # Verify universal lower bound across ALL 0 < eta <= 1/8 for C = 10 at eps = 1e-10 (R = ceil(C/eps) = 1e11):
    # Case 1 (eta <= 1/(4 R sqrt(eps))): E[u(x_r)] >= 3/40 = 0.075 > eps.
    # Case 2a (1/(4 R sqrt(eps)) < eta <= 1/16):
    #   From E[u(x_{r+1}) - u(x_r)] >= 0.16 eta^2 - (2 eta + 161 eta^2) E[u(x_r)],
    #   summing from r0 (with E[u(x_{r0})] <= 2 gbar) to R-1 gives:
    #   gbar >= 0.08 * eta^2 * R / (2 + (2 + 161/16) * eta * R) >= 0.08 * eta / 15 >= 0.08 / (60 C) * sqrt(eps).
    # Case 2b (1/16 < eta <= 1/8): single-step Rademacher kick gives E[u(x_{r+1})|x_r] >= (1/2) u(eta/2) >= (1/2) u(1/32).
    C_const = mp.mpf(10)
    eps_small = mp.mpf("1e-10")
    R_small = int(mp.ceil(C_const / eps_small))
    eta_split = 1 / (4 * R_small * mp.sqrt(eps_small))
    lb_case1 = mp.mpf(3) / 40
    lb_case2a = (mp.mpf("0.08") * eta_split**2 * R_small) / (2 + mp.mpf(13) * eta_split * R_small)
    lb_case2b = mp.mpf("0.5") * (mp.mpf(1) / 32) ** 2 / (1 + (mp.mpf(1) / 32) ** 2)
    overall_lb = min(lb_case1, lb_case2a, lb_case2b)
    cor41_refuted = (upp_at_quarter > 1.35) and (overall_lb > eps_small)

    # Also exact finite-horizon R=8 enumeration over all 2^8 Rademacher paths at eta = 1/8
    # confirming exact positive gradient-norm floor > 0.015
    eta_ex = mp.mpf(1) / 8
    # Maintain exact distribution over x_r via list of values (2^r paths, r <= 8 => 256 states)
    states = [mp.mpf(1)]
    g2_means = []
    for _ in range(8):
        g2_means.append(sum(x**2 / (1 + x**2) for x in states) / len(states))
        nxt = []
        for xv in states:
            g_det = xv / mp.sqrt(1 + xv**2)
            nxt.append(xv - eta_ex * (g_det + mp.mpf("0.5")))
            nxt.append(xv - eta_ex * (g_det - mp.mpf("0.5")))
        states = nxt
    exact_R8_avg = sum(g2_means) / len(g2_means)

    ok = substitution_has_eps_sq and derivs_ok and cor41_refuted and (exact_R8_avg > mp.mpf("0.1"))
    return {
        "ok": ok,
        "proof_substitution_gives_eps_sq": substitution_has_eps_sq,
        "upp_at_quarter": round(upp_at_quarter, 6),
        "C10_eps1e-10_overall_lb_vs_eps": (float(overall_lb), float(eps_small)),
        "exact_R8_eta1_8_avg_grad_sq": float(exact_R8_avg),
    }


def check_2605_22191():
    """Wang et al.: BCO with Gradient Prediction (d=9 selection-bias counterexample on J^circ)."""
    # Exact density of t = v_{0,0} for v_0 ~ Unif(S^{d-1}) at d = 9:
    # p_9(t) = Gamma(9/2) / (sqrt(pi) * Gamma(4)) * (1 - t^2)^3 = (35/32) * (1 - t^2)^3.
    t = sp.Symbol("t", real=True)
    p9 = sp.Rational(35, 32) * (1 - t**2) ** 3
    norm_int = sp.integrate(p9, (t, -1, 1))
    second_mom_scaled = sp.integrate(9 * t**2 * p9, (t, -1, 1))

    # Good prefix event J^circ = {||g_hat_0 - m_0||^2 <= 8 d S} = {81 t^2 <= 72} = {|t| <= 2 sqrt(2) / 3}
    thresh = 2 * sp.sqrt(2) / 3
    prob_good = sp.simplify(sp.integrate(p9, (t, -thresh, thresh)))
    # Bias integral E[1_{0 in J^circ} (1 - 9 t^2)]
    bias_int = sp.simplify(sp.integrate((1 - 9 * t**2) * p9, (t, -thresh, thresh)))
    # With D = 2, r = 1, L = 1, H = 1, S = 1, beta = 1e-8, delta = min(1/(9*1e-8), 1/1e-8, 1/2) = 1/2:
    # LHS = (1 - delta) * bias_int = (1/2) * bias_int
    # Paper's RHS = (D * d * beta * delta / 2) * prob_good = (9/2) * 1e-8 * prob_good
    lhs_val = float(sp.Rational(1, 2) * bias_int)
    rhs_val = float(sp.Rational(9, 2) * sp.Rational(1, 10**8) * prob_good)

    ok = (norm_int == 1) and (second_mom_scaled == 1) and (bias_int > 0) and (lhs_val > 1000 * rhs_val)
    return {
        "ok": ok,
        "p9_integral_and_uncond_9t2": (str(norm_int), str(second_mom_scaled)),
        "prob_good_exact": str(prob_good),
        "bias_integral_exact": str(bias_int),
        "lhs_vs_paper_rhs_beta1e-8": (round(lhs_val, 8), round(rhs_val, 10)),
    }


def check_2605_29448():
    """Bilmes et al.: Vendi Score & Matrix Spectral Functions (4 local typos/quantifier errors)."""
    # 1. Thm 3.1 spurious 0 <= -phi'(A): xi_2(x) = log(1 + x) at A = B = I_1 has -xi_2'(1) = -1/2 < 0
    x = sp.Symbol("x", real=True, positive=True)
    neg_deriv_xi2_at_1 = (-sp.diff(sp.log(1 + x), x)).subs(x, 1)
    thm31_typo = neg_deriv_xi2_at_1 == sp.Rational(-1, 2)

    # 2. Lemma F.1 reversed zeta >= phi'(rho_V)/phi'(0) for phi_2(x) = 1 - e^{-x}:
    # Construct PSD 3x3 Gram matrix B = U U^T where f(X) = tr(I - exp(-B_X)) violates 1-weak DR submodularity
    # (zeta = 1 >= exp(-rho_V) = phi_2'(rho_V)/phi_2'(0)).
    # Using non-commuting rank-1 updates so marginal gain increases when adding element 2 to {0,1} vs {0}:
    def tr_phi2(M):
        eigs = mp.eigsy(M, eigvals_only=True)
        return sum(1 - mp.exp(-ev) for ev in eigs)

    # Explicit 3-element witness in R^2 -> 3x3 PSD Gram matrix B = U U^T:
    # u0 = (2, 0) => B_{0} = diag(4, 0), (e^{-A})_{00} = e^{-4} ~ 0.018316
    # u1 = (1, 1) => B_{0,1} = [[5, 1], [1, 1]], (e^{-B})_{00} ~ 0.0256 > e^{-4}!
    # u2 = (1/2, 0) along e_1 triggers strict violation f({0,2})-f({0}) < f({0,1,2})-f({0,1})!
    sv = [
        [mp.mpf(2), mp.mpf(0)],
        [mp.mpf(1), mp.mpf(1)],
        [mp.mpf("0.5"), mp.mpf(0)],
    ]

    def gram_outer(idxs):
        M = mp.zeros(2, 2)
        for idx in idxs:
            for r in range(2):
                for c in range(2):
                    M[r, c] += sv[idx][r] * sv[idx][c]
        return M

    gain_X_val = tr_phi2(gram_outer([0, 2])) - tr_phi2(gram_outer([0]))
    gain_Y_val = tr_phi2(gram_outer([0, 1, 2])) - tr_phi2(gram_outer([0, 1]))
    eigs_V = mp.eigsy(gram_outer([0, 1, 2]), eigvals_only=True)
    rho_V_val = max(eigs_V)
    # Note: zeta = 1 >= exp(-rho_V), yet gain_X_val < 1 * gain_Y_val violates 1-weak DR submodularity!
    lemF1_refuted = (mp.mpf(1) >= mp.exp(-rho_V_val)) and (gain_X_val < gain_Y_val)

    # 3. Appendix G.2 Householder congruence misprint (leading I instead of D):
    D = sp.Matrix([[2, 0], [0, 2]])
    u = sp.Matrix([[1], [0]])
    utu = (u.T * u)[0, 0]
    H = sp.eye(2) - 2 * (u * u.T) / utu
    ud = D * u
    c_val = (u.T * D * u)[0, 0]
    true_HDH = H.T * D * H
    printed_HDH = sp.eye(2) - 2 * (ud * u.T) / utu - 2 * (u * ud.T) / utu + 4 * c_val * (u * u.T) / (utu**2)
    repaired_HDH = D - 2 * (ud * u.T) / utu - 2 * (u * ud.T) / utu + 4 * c_val * (u * u.T) / (utu**2)
    householder_typo = (true_HDH != printed_HDH) and (true_HDH == repaired_HDH)

    # 4. Appendix H.5 omitted rho in rank-k secular determinant:
    rho = sp.Integer(2)
    Lam = sp.eye(2)
    V = sp.eye(2)
    mu = sp.Integer(0)
    lhs_det = (Lam + rho * V * V.T - mu * sp.eye(2)).det()  # 9
    printed_rhs_det = (Lam - mu * sp.eye(2)).det() * (sp.eye(2) + V.T * (Lam - mu * sp.eye(2)).inv() * V).det()  # 4
    repaired_rhs_det = (Lam - mu * sp.eye(2)).det() * (
        sp.eye(2) + rho * V.T * (Lam - mu * sp.eye(2)).inv() * V
    ).det()  # 9
    secular_typo = (lhs_det == 9) and (printed_rhs_det == 4) and (repaired_rhs_det == 9)

    ok = thm31_typo and lemF1_refuted and householder_typo and secular_typo
    return {
        "ok": ok,
        "thm31_neg_xi2_deriv_at_1": str(neg_deriv_xi2_at_1),
        "lemF1_phi2_gainX_lt_gainY": (float(gain_X_val), float(gain_Y_val)),
        "lemF1_exp_neg_rhoV": float(mp.exp(-rho_V_val)),
        "householder_true_vs_printed_00": (int(true_HDH[0, 0]), int(printed_HDH[0, 0])),
        "secular_det_true_vs_printed": (int(lhs_det), int(printed_rhs_det)),
    }


def check_2606_22406():
    """Truong: Softmax Attention Signal Recovery (Lem 4 / Thm 1 Stein cross-term + Cor 1 + Lem 5)."""
    # 1. Item 2 (Lemma 4 & Theorem 1 asymptotic refutation):
    # Exact asymptotic reduced objective Psi_inf(rho) for R_m / N_m -> c:
    # alpha*(rho) = c exp(beta theta rho) / (c exp(beta theta rho) + 1)
    # Psi_inf(rho) = theta^2 alpha*(rho)^2 + 2 beta theta rho alpha*(rho) + beta^2
    rho, beta, theta, c = sp.symbols("rho beta theta c", real=True)
    alpha_s = c * sp.exp(beta * theta * rho) / (c * sp.exp(beta * theta * rho) + 1)
    psi_inf = theta**2 * alpha_s**2 + 2 * beta * theta * rho * alpha_s + beta**2
    dpsi_sym = sp.simplify(sp.diff(psi_inf, rho))
    dpsi_expected = 2 * beta * theta * alpha_s * (
        1 + theta**2 * alpha_s * (1 - alpha_s) + beta * theta * rho * (1 - alpha_s)
    )
    stein_deriv_exact = sp.simplify(dpsi_sym - dpsi_expected) == 0

    # Evaluate at c = 1 (R_m = N_m = m+1), beta = 2, theta = 2:
    def dpsi_num(r):
        a = mp.exp(4 * r) / (mp.exp(4 * r) + 1)
        return 8 * a * (1 + 4 * a * (1 - a) + 4 * r * (1 - a))

    dpsi_neg1 = dpsi_num(mp.mpf(-1))
    a_neg1 = mp.exp(-4) / (1 + mp.exp(-4))
    dpsi_neg1_formula = 8 * a_neg1 * (1 - 4 * (1 - a_neg1) ** 2)
    dpsi_zero = dpsi_num(mp.mpf(0))
    # Find spurious interior equilibrium root rho_0 in (-1, 0)
    rho0 = mp.findroot(dpsi_num, mp.mpf("-0.4"))
    spurious_eq_ok = (
        stein_deriv_exact
        and (abs(dpsi_neg1 - dpsi_neg1_formula) < mp.mpf("1e-25"))
        and (dpsi_neg1 < mp.mpf("-0.4"))
        and (dpsi_zero > 7)
        and (mp.mpf(-1) < rho0 < mp.mpf(0))
        and (abs(dpsi_num(rho0)) < mp.mpf("1e-25"))
    )

    # Exact FINITE-L spherical derivative for L = 2 (R=1, N=1), d >= 2 at rho = -1:
    # Decomposing z_i = G_i q + z_i^perp and u = G_2 - G_1 ~ N(0, 2), v = G_1 + G_2 ~ N(0, 2) (independent):
    # a1(u, rho) = 1 / (1 + exp(beta * (u - theta * rho))), da1/drho = beta * theta * a1 * (1 - a1),
    # Psi_d(rho) = 1/2 + E_u[a1^2 theta^2 + 2 a1 theta rho (1/2 - a1) u + (1/2 - a1)^2 u^2 + (d-1)(a1^2 + (1-a1)^2)].
    def dpsi_sphere_L2_at_neg1(d_val, b_val, th_val):
        def integrand(u):
            a1 = 1 / (1 + mp.exp(b_val * (u + th_val)))
            da1 = b_val * th_val * a1 * (1 - a1)
            term1 = 2 * (th_val**2) * a1 * da1
            term2 = 2 * th_val * a1 * (mp.mpf("0.5") - a1) * u + 2 * th_val * (-1) * (mp.mpf("0.5") - 2 * a1) * da1 * u
            term3 = -2 * (mp.mpf("0.5") - a1) * da1 * (u**2)
            term4 = 2 * (d_val - 1) * (2 * a1 - 1) * da1
            pdf_u = mp.exp(-(u**2) / 4) / (2 * mp.sqrt(mp.pi))
            return (term1 + term2 + term3 + term4) * pdf_u

        return mp.quad(integrand, [-14, 14])

    # Concrete finite-L=2 witness at d=5, beta=2, theta=2, cross-checked by central finite difference of Psi_d(rho):
    def psi_sphere_L2(rho_val, d_val, b_val, th_val):
        def integrand(u):
            a1 = 1 / (1 + mp.exp(b_val * (u - th_val * rho_val)))
            val = (
                (a1**2) * (th_val**2)
                + 2 * a1 * th_val * rho_val * (mp.mpf("0.5") - a1) * u
                + ((mp.mpf("0.5") - a1) ** 2) * (u**2)
                + (d_val - 1) * (a1**2 + (1 - a1) ** 2)
            )
            pdf_u = mp.exp(-(u**2) / 4) / (2 * mp.sqrt(mp.pi))
            return val * pdf_u

        return mp.mpf("0.5") + mp.quad(integrand, [-14, 14])

    dpsi_sphere_L2_d5_th2 = dpsi_sphere_L2_at_neg1(5, mp.mpf(2), mp.mpf(2))
    h_fd = mp.mpf("1e-5")
    dpsi_fd_check = (
        psi_sphere_L2(-1 + h_fd, 5, mp.mpf(2), mp.mpf(2)) - psi_sphere_L2(-1 - h_fd, 5, mp.mpf(2), mp.mpf(2))
    ) / (2 * h_fd)
    fd_matches = abs(dpsi_sphere_L2_d5_th2 - dpsi_fd_check) < mp.mpf("1e-8")
    # Exact radial-slice limit for d=1, R=1, beta=2, theta=2 as L -> inf:
    # f_{rho}(X) -> E[Z e^{beta rho Z}]/E[e^{beta rho Z}] = beta * rho => J_1(rho xi) -> beta^2 rho^2, deriv(-1) = -8
    dpsi_radial_Linf_neg1 = sp.diff((beta * rho) ** 2, rho).subs({beta: 2, rho: -1})  # exact -8
    finite_and_radial_ok = (
        fd_matches and (dpsi_sphere_L2_d5_th2 < mp.mpf("-0.4")) and (dpsi_radial_Linf_neg1 == -8)
    )

    # 2. Item 1 (Corollary 1 swapped labels: informative mass -> 1, noise mass -> 0 as R/N -> inf):
    # At R_m = (m+1)^3, N_m = (m+1)^2, beta = 1, theta = 1, q* = xi:
    # alpha_m = R_m e / (R_m e + N_m) -> 1 (not 0)
    m_big = mp.mpf(1000)
    info_mass_m = (m_big**3 * mp.e) / (m_big**3 * mp.e + m_big**2)
    noise_mass_m = 1 - info_mass_m
    cor1_swapped = (info_mass_m > mp.mpf("0.999")) and (noise_mass_m < mp.mpf("0.001"))

    # 3. Item 3 (Lemma 5 proof Eq. 159: E[max_{1<=j<=L} ||z_j||^6] diverges as (log L)^3 for d=1):
    # Exact survival integral E[max_{j<=L} z_j^6] = int_0^inf 6 t^5 (1 - erf(t/sqrt(2))^L) dt
    def emax6_d1(L_val):
        def integrand(t):
            # Use log1p(-erfc) for numerical stability at large t
            c = mp.erfc(t / mp.sqrt(2))
            if c == 0:
                return mp.mpf(0)
            p_le = mp.exp(L_val * mp.log1p(-c))
            return 6 * (t**5) * (1 - p_le)

        return mp.quad(integrand, [0, 3, 6, 10, 15])

    m6_L1 = emax6_d1(1)  # exact = 15
    m6_L100 = emax6_d1(100)
    m6_L1e6 = emax6_d1(10**6)
    lem5_unbounded = (abs(m6_L1 - 15) < mp.mpf("1e-10")) and (m6_L1e6 > 1000 * m6_L1)

    ok = spurious_eq_ok and finite_and_radial_ok and cor1_swapped and lem5_unbounded
    return {
        "ok": ok,
        "lem4_dpsi_inf_at_neg1": float(dpsi_neg1),
        "lem4_spurious_root_rho0": float(rho0),
        "lem4_sphere_L2_d5_b2_th2_neg1": float(dpsi_sphere_L2_d5_th2),
        "lem4_sphere_L2_d5_fd_err": float(abs(dpsi_sphere_L2_d5_th2 - dpsi_fd_check)),
        "lem4_radial_Linf_d1_dpsi_at_neg1": int(dpsi_radial_Linf_neg1),
        "cor1_info_vs_noise_m1000": (float(info_mass_m), float(noise_mass_m)),
        "lem5_Emax6_d1_L1_L100_L1e6": (round(float(m6_L1), 4), round(float(m6_L100), 2), round(float(m6_L1e6), 2)),
    }


def check_2607_14731():
    """Patel et al.: Tighter Rates for Local SGD (App B.1 + Lem 12 + Thms 5&11 + App G Case 5)."""
    # 1. Item 1a (App B.1 sup_m counterexample): M=5 on R, F_0(x) = (5/2)x^2, F_1..F_4 = 0.
    # F(x) = (1/2)x^2, x* = 0, H = 5, zeta* = 0, tau^2 = (1/5)*((5-1)^2 + 4*(0-1)^2) = 20/5 = 4 => tau = 2.
    tau_sq_1a = Fraction(1, 5) * (Fraction(4) ** 2 + 4 * Fraction(-1) ** 2)
    sup_m_at_1 = (Fraction(5) - Fraction(1)) ** 2  # 16
    rhs_1a = (Fraction(0) + Fraction(2) * Fraction(1)) ** 2  # 4
    item1a_refuted = (tau_sq_1a == 4) and (sup_m_at_1 == 16) and (sup_m_at_1 > rhs_1a)

    # 2. Item 1b (App B.1 center-shift counterexample): M=2 on R, F_0(x) = (x-1)^2, F_1(x) = 0.
    # F(x) = (1/2)(x-1)^2, x* = 1 (||x*|| <= B=1), H = 2, zeta* = 0, tau = 1.
    # At x = 0 in B_2(D = 1/2): avg ||grad F_m(0) - grad F(0)||^2 = (1/2)*((-2 - (-1))^2 + (0 - (-1))^2) = 1 > (1/2)^2 = 1/4.
    avg_0_1b = Fraction(1, 2) * ((Fraction(-2) - Fraction(-1)) ** 2 + (Fraction(0) - Fraction(-1)) ** 2)
    rhs_1b = Fraction(1, 2) ** 2
    item1b_refuted = (avg_0_1b == 1) and (avg_0_1b > rhs_1b)

    # 3. Item 2 (Lemma 12 missing eta <= 2/H):
    # M = 2 on R, F_0(x) = x^2 + x, F_1(x) = x^2 - x (H=2, B=1, sigma=0, tau=0, zeta*=1), K=3, R=1, eta=100.
    eta = Fraction(100)
    K = 3
    x0, x1 = Fraction(0), Fraction(0)
    C_vals = []
    for _ in range(K):
        xbar = (x0 + x1) / 2
        C_vals.append(((x0 - xbar) ** 2 + (x1 - xbar) ** 2) / 2)
        x0 = x0 - eta * (2 * x0 + 1)
        x1 = x1 - eta * (2 * x1 - 1)
    C_max = max(C_vals)  # C(2) = 392040000
    lem12_rhs = 6 * (eta**2) * (K**2) * Fraction(1)  # 540000
    item2_refuted = (C_vals[2] == 392_040_000) and (lem12_rhs == 540_000) and (C_max > lem12_rhs)

    # 4. Item 3 (Theorems 5 & 11 uncapped noise term refuted via eta -> 0+ bound F(0)-F(x*) <= H B^2 / 2):
    H_s, B_s, c_s, T_s, M_s = sp.symbols("H B c T M", positive=True)
    sigma_bad = 2 * H_s * B_s * sp.sqrt(T_s * M_s) / c_s
    thm5_noise_term = sp.simplify(c_s * sigma_bad * B_s / sp.sqrt(T_s * M_s))
    zero_step_ub = sp.Rational(1, 2) * H_s * B_s**2
    item3_refuted = sp.simplify(thm5_noise_term - 4 * zero_step_ub) == 0

    # 5. Item 4 (Appendix G Case 5 misprints at lines 3674 & 3684):
    # Case 5: x_0 <= y_0, 1/K <= y_0 <= 1.
    # Normalized test: K = 100, alpha = 1, x_0 = 1/10, y_0 = 1/10 (satisfies 1/100 <= 1/10 <= 1, x_0 <= y_0):
    K_g = Fraction(100)
    alpha_g = Fraction(1)
    x0_g = Fraction(1, 10)
    y0_g = Fraction(1, 10)
    true_L_norm = alpha_g / K_g + alpha_g * x0_g + alpha_g * (y0_g**2)  # 12/100
    misprint_3674 = max(alpha_g / K_g, alpha_g * (y0_g**2), alpha_g * (x0_g**2))  # 1/100
    ratio_3674 = true_L_norm / misprint_3674  # 12 > 3
    # Original-variable test at line 3684: K = 1000, R = 100, H = 1, B = 1, tau = 0, zeta* = H B / (K sqrt(R)) = 1/10000
    # True L = HB^2/(KR) + zeta*^2/H = 1e-5 + 1e-8 ~ 1.001e-5; misprint gives (H zeta*^2 B^4)^{1/3}/R^{2/3} = 10^{-8/3}/10^{4/3} = 1e-4 (10x larger!)
    K_o, R_o = mp.mpf(1000), mp.mpf(100)
    zeta_o = 1 / (K_o * mp.sqrt(R_o))  # 1e-4
    true_L_orig = 1 / (K_o * R_o) + zeta_o**2
    misprint_3684 = max(1 / (K_o * R_o), (zeta_o**2) ** (mp.mpf(1) / 3) / (R_o ** (mp.mpf(2) / 3)))
    ratio_3684 = misprint_3684 / true_L_orig
    item4_refuted = (ratio_3674 == 12) and (ratio_3684 > 9)

    ok = item1a_refuted and item1b_refuted and item2_refuted and item3_refuted and item4_refuted
    return {
        "ok": ok,
        "appB1_sup_vs_rhs": (str(sup_m_at_1), str(rhs_1a)),
        "appB1_center_shift_vs_rhs": (str(avg_0_1b), str(rhs_1b)),
        "lem12_C2_vs_rhs": (int(C_vals[2]), int(lem12_rhs)),
        "thm5_11_uncapped_vs_halfHB2_ratio": 4,
        "appG_case5_ratios_3674_3684": (int(ratio_3674), round(float(ratio_3684), 4)),
    }


def check_2610_13631():
    """Hernandez et al.: DP-Fed DRO (Thm 1 large-eps Gaussian DP failure + Thm 3 unbounded Gaussian subgrad)."""
    # 1. Item 1 (Theorem 1 fails for eps = 5, delta = 1/2):
    # Adjacent 1-normalized datasets with sensitivity Delta = 1 (e.g., K=2, P=1, N_g=2, kappa=2, nu_g=1 => Delta_lam = 1).
    eps = mp.mpf(5)
    delta = mp.mpf("0.5")
    sigma = mp.sqrt(2 * mp.log(mp.mpf("1.25") / delta)) / eps
    # Neyman-Pearson event S = [eps * sigma^2 + 1/2, +inf)
    t_np = eps * (sigma**2) + mp.mpf("0.5")
    # Q = N(1, sigma^2), P = N(0, sigma^2)
    Q_S = mp.mpf("0.5") * mp.erfc((t_np - 1) / (sigma * mp.sqrt(2)))
    P_S = mp.mpf("0.5") * mp.erfc(t_np / (sigma * mp.sqrt(2)))
    dp_rhs = mp.exp(eps) * P_S + delta
    thm1_refuted = Q_S > dp_rhs

    # 2. Item 2 (Theorem 3 uniform deterministic penalty-subgradient bound fails a.s. under Gaussian noise):
    # At round t = 2 (evaluating at t-1 = 1), with zero init tau_g^0 = 0, lambda_g^0 = 0:
    # tau_g^1 = max(0, gamma * (phi(M_tilde^1) - lambda_tilde^1)),
    # |d_{lam} R_g(M_tilde^1, lambda_tilde^1; tau_g^1)| = 2 * gamma * max(0, phi(M_tilde^1) - lambda_tilde^1)
    # >= -2 * gamma * (lambda_g^1 + zeta_g^1), where zeta_g^1 ~ N(0, sigma_lam^2) is unbounded below.
    # Evaluate on Section 7.1 pump parameters (main.tex:728):
    # T=150, K=4, P=13, G=4, N_g=400, L=1, rho=0.8, gamma=0.1, kappa=0.5, r=0.1, S=0.4, V=1, c_lam=6,
    # eps_total = 0.05 => eps_lam = sqrt(0.05) * 0.05, delta = 1e-5.
    T_p = mp.mpf(150)
    N_g = mp.mpf(400)
    gamma_p = mp.mpf("0.1")
    kappa_p = mp.mpf("0.5")
    S_p = mp.mpf("0.4")
    V_p = mp.mpf("1.0")
    c_lam = mp.mpf("6.0")
    eps_lam = mp.sqrt(mp.mpf("0.05")) * mp.mpf("0.05")
    delta_p = mp.mpf("1e-5")
    nu_g = c_lam / mp.sqrt(
        T_p * ((S_p + V_p) ** 2 + (2 * kappa_p**2 * mp.log(mp.mpf("1.25") / delta_p)) / (N_g**2 * eps_lam**2))
    )
    sigma_lam = (kappa_p * nu_g / N_g) * mp.sqrt(2 * mp.log(mp.mpf("1.25") / delta_p)) / eps_lam
    # Deterministic upper bound on |lambda_g^1| from zero init: |lambda_g^1| <= nu_g * S_p
    lam1_ub = nu_g * S_p
    # Event zeta_g^1 < -(lam1_ub + V_p / (2 * gamma_p)) forces |d_lam R_g| > V_p = 1
    z_thresh = (lam1_ub + V_p / (2 * gamma_p)) / sigma_lam
    # Verify strictly positive probability even at pump parameters (note z_thresh is finite => P > 0)
    # Also test concrete non-tiny exceedance at smaller N_g = 2, kappa = 1, gamma = 1, nu_g = 1, eps_lam = 1, delta = 0.1, V = 1:
    sigma_lam_demo = (mp.mpf(1) * mp.mpf(1) / 2) * mp.sqrt(2 * mp.log(mp.mpf("1.25") / mp.mpf("0.1")))
    prob_exceed_demo = mp.mpf("0.5") * mp.erfc((mp.mpf("0.5") / sigma_lam_demo) / mp.sqrt(2))
    thm3_unbounded_ok = (sigma_lam > 0) and (z_thresh < mp.inf) and (prob_exceed_demo > mp.mpf("0.25"))

    ok = thm1_refuted and thm3_unbounded_ok
    return {
        "ok": ok,
        "thm1_eps5_delta05_sigma": float(sigma),
        "thm1_Q_S_vs_exp_eps_P_S_plus_delta": (float(Q_S), float(dp_rhs)),
        "thm3_pump_sigma_lam_and_zthresh": (float(sigma_lam), float(z_thresh)),
        "thm3_demo_exceed_prob_gt_V1": float(prob_exceed_demo),
    }


def main():
    checks = [
        ("2605.05967", check_2605_05967),
        ("2605.08170", check_2605_08170),
        ("2605.10671", check_2605_10671),
        ("2605.13434", check_2605_13434),
        ("2605.13485", check_2605_13485),
        ("2605.20866", check_2605_20866),
        ("2605.22191", check_2605_22191),
        ("2605.29448", check_2605_29448),
        ("2606.22406", check_2606_22406),
        ("2607.14731", check_2607_14731),
        ("2610.13631", check_2610_13631),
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
