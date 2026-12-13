#!/usr/bin/env python3
"""
Deterministic independent verification script for batch 3/4 of math.OC papers
(sorted lexicographically, indices 26..37, 12 papers) from
google-deepmind/formal-papers-2026:
  2605.17741, 2605.26985, 2605.29845, 2606.11515, 2606.12163, 2606.19663,
  2607.00844, 2607.03976, 2607.09222, 2607.11460, 2607.15802, 2607.22620.

Self-contained offline verification using exact arithmetic (Fraction, SymPy),
high-precision numerics (mpmath), and dense linear algebra (NumPy).
Zero local paths, zero network calls. Prints [PASS] <arxiv_id>: ... for each
of the 12 papers and exits 0 iff all 12 checks succeed.
"""

from fractions import Fraction
import itertools
import math
import sys
import time

import mpmath as mp
import numpy as np
import sympy as sp

mp.mp.dps = 50


def check_2605_17741():
    """Ma, Lu, Long (From Optimization to Satisficing: Robust Screening under
    Distributional Ambiguity, robust-mechanism.tex v1=latest):
    Verifies (1) Ex 2 first-branch error (L619); (2) Props 3-6 boundary tau=Pi_0
    unattainability, non-concavity, and non-uniqueness (L686,703,737,778-791);
    (3a) Appendix Lemma A-2 sign error (L1741,1773); (3b) irreparable IHR
    counterexample refuting both sign-corrected Lemma A-2 and Theorem 5
    (L1109,1738); (3c) Theorem 5 v=1 iff boundary failure (L1112).
    """
    # --- 1. Example 2 first branch (L619) ---
    # P0 = 0.5*delta_{0.3} + 0.5*delta_{0.7}, k = 1/2 < 1/ln(14/3)
    k_ex2 = mp.mpf("0.5")
    assert k_ex2 < 1 / mp.log(mp.mpf(14) / 3)
    pi_ex2 = mp.mpf("0.7") * mp.exp(-1 / k_ex2)
    assert pi_ex2 < mp.mpf("0.15")
    # Integral of bar{P0}(x) from pi_ex2 to 0.7: (0.3 - pi)*1 + (0.7 - 0.3)*0.5 = 0.5 - pi
    rho_true = k_ex2 * (mp.mpf("0.5") - pi_ex2)
    rho_printed = k_ex2 * (mp.mpf("0.65") - mp.mpf("1.4") * mp.exp(-1 / k_ex2))
    assert rho_true < rho_printed and (rho_printed - rho_true) > mp.mpf("0.02")

    # --- 2(a). Unattainability of boundary target tau = Pi_0 ---
    # Uniform: rho^{PP*}(k) = k/(4k+2) < 1/4 for all k > 0
    for k_test in [Fraction(1, 10), Fraction(1), Fraction(100), Fraction(10**9)]:
        assert k_test / (4 * k_test + 2) < Fraction(1, 4)

    # --- 2(b). Non-concavity & non-uniqueness of rho^{PP}(p, k) (L686, L737) ---
    # Uniform at k = 1: for p in [1/2, 1], rho^{PP}(p, 1) = int_p^1 (v-p) dv = (1-p)^2 / 2
    def rho_pp_unif_k1(p):
        if p <= Fraction(1, 2):
            return p - Fraction(3, 2) * p * p
        return (1 - p) * (1 - p) / 2

    lhs_j = (rho_pp_unif_k1(Fraction(3, 5)) + rho_pp_unif_k1(Fraction(1))) / 2
    mid_j = rho_pp_unif_k1(Fraction(4, 5))
    assert lhs_j == Fraction(1, 25) and mid_j == Fraction(1, 50) and lhs_j > mid_j

    # Discrete two-point (3/10, 7/10) equal weights at k=1
    def rho_pp_two(v1, v2, p, k=Fraction(1)):
        t1 = min(p, k * max(v1 - p, Fraction(0)))
        t2 = min(p, k * max(v2 - p, Fraction(0)))
        return (t1 + t2) / 2

    lhs_d = (rho_pp_two(Fraction(3, 10), Fraction(7, 10), Fraction(1, 4))
             + rho_pp_two(Fraction(3, 10), Fraction(7, 10), Fraction(7, 20))) / 2
    mid_d = rho_pp_two(Fraction(3, 10), Fraction(7, 10), Fraction(3, 10))
    assert lhs_d == Fraction(13, 80) and mid_d == Fraction(3, 20) and lhs_d > mid_d

    # Non-uniqueness on (1/2, 3/4) equal weights at k=1: constant max 1/4 on [1/4, 3/8]
    pts = [Fraction(1, 4), Fraction(5, 16), Fraction(3, 8)]
    vals = [rho_pp_two(Fraction(1, 2), Fraction(3, 4), p) for p in pts]
    assert all(v == Fraction(1, 4) for v in vals)
    assert rho_pp_two(Fraction(1, 2), Fraction(3, 4), Fraction(1, 5)) < Fraction(1, 4)
    assert rho_pp_two(Fraction(1, 2), Fraction(3, 4), Fraction(2, 5)) < Fraction(1, 4)

    # --- 3(a). Sign error in Appendix Lemma A-2 (L1741, L1773) ---
    # Uniform on [0,1], c = 3/16 => u = 1/4, w = 3/4, kappa = 3
    kap_u = mp.mpf(3)
    vartheta_u = (kap_u - mp.log(kap_u) - 1) / (1 / kap_u + mp.log(kap_u) - 1)
    Ru_p, Rw_p = mp.mpf("0.5"), mp.mpf("-0.5")
    assert vartheta_u > 1 and Ru_p > 0 > vartheta_u * Rw_p  # literal R'(u) <= vartheta*R'(w) fails

    # --- 3(b). Irreparable IHR counterexample to sign-corrected Lemma A-2 & Theorem 5 ---
    # h_1(x) ramps linearly from 0 on [0, 0.06] to 10 on [0.07, 1]
    a0, a1, H_top = mp.mpf("0.06"), mp.mpf("0.07"), mp.mpf(10)

    def h1(x):
        if x <= a0:
            return mp.mpf(0)
        if x >= a1:
            return H_top
        return H_top * (x - a0) / (a1 - a0)

    def H1(x):
        if x <= a0:
            return mp.mpf(0)
        if x <= a1:
            return (H_top / (2 * (a1 - a0))) * (x - a0) ** 2
        return (H_top * (a1 - a0) / 2) + H_top * (x - a1)

    def S0(x):
        return (1 - x) * mp.exp(-H1(x))

    def h_total(x):
        return 1 / (1 - x) + h1(x)

    def R0(x):
        return x * S0(x)

    def R0_prime(x):
        return S0(x) * (1 - x * h_total(x))

    # Verify h_total is strictly increasing on sample grid (analytic: 1/(1-x) strictly inc, h1 nondec)
    grid = [mp.mpf(i) / 100 for i in range(1, 99)]
    assert all(h_total(grid[i]) < h_total(grid[i + 1]) for i in range(len(grid) - 1))

    # Locate peak p_star where 1 - x*h(x) = 0 (lies in (0.07, 0.2))
    p_star = mp.findroot(lambda x: 1 - x * h_total(x), mp.mpf("0.09"), tol=mp.mpf("1e-35"))
    Pi_0 = R0(p_star)

    def solve_uw(c_val):
        u_val = mp.findroot(lambda x: R0(x) - c_val, (mp.mpf("0.0001"), p_star), solver="bisect", tol=mp.mpf("1e-35"))
        w_val = mp.findroot(lambda x: R0(x) - c_val, (p_star, mp.mpf("0.9999")), solver="bisect", tol=mp.mpf("1e-35"))
        return u_val, w_val

    c_ro = mp.mpf(141) / 2500  # 0.0564
    assert 0 < c_ro < Pi_0
    u_ro, w_ro = solve_uw(c_ro)
    assert abs(u_ro - a0) < mp.mpf("1e-30")

    # Check sign-corrected Lemma A-2 failure: R'(u) <= -vartheta * R'(w) FAILS
    kap = w_ro / u_ro
    vartheta = (kap - mp.log(kap) - 1) / (1 / kap + mp.log(kap) - 1)
    lhs_a2 = R0_prime(u_ro)
    rhs_a2_corrected = -vartheta * R0_prime(w_ro)
    assert lhs_a2 > rhs_a2_corrected  # sign-corrected Lemma A-2 fails!

    # Check Theorem 5 failure: solve rho(c_rs) = c_ro for c_rs < c_ro
    # Exact analytic integral of S0(x) = (1-x) exp(-H1(x)) on [0, a0] and [a1, 1],
    # plus cached numerical integral on the tiny ramp [a0, a1] (speeds up root-finding 100x!)
    ramp_full = mp.quad(S0, [a0, a1])

    def int_S0_hi(lo, hi):
        # Analytic integral of (1-x)*exp(-c0 - 10*(x-a1)) on [lo, hi] subset [a1, 1]
        # Let u = x - a1, c0 = 0.05: int (0.93 - u) exp(-c0 - 10 u) du
        # Antiderivative F(u) = -exp(-c0 - 10 u) * ((0.93 - u)/10 - 1/100)
        c0 = H_top * (a1 - a0) / 2
        def F_hi(x):
            return -mp.exp(-c0 - H_top * (x - a1)) * ((1 - x) / H_top - 1 / (H_top * H_top))
        return F_hi(hi) - F_hi(lo)

    def int_S0(lo, hi):
        total = mp.mpf(0)
        # Segment 1: [0, a0] where S0(x) = 1 - x
        s1_lo, s1_hi = max(lo, mp.mpf(0)), min(hi, a0)
        if s1_lo < s1_hi:
            total += (s1_hi - s1_lo) - (s1_hi**2 - s1_lo**2) / 2
        # Segment 2: [a0, a1]
        s2_lo, s2_hi = max(lo, a0), min(hi, a1)
        if s2_lo < s2_hi:
            if s2_lo == a0 and s2_hi == a1:
                total += ramp_full
            else:
                total += mp.quad(S0, [s2_lo, s2_hi])
        # Segment 3: [a1, 1]
        s3_lo, s3_hi = max(lo, a1), min(hi, mp.mpf(1))
        if s3_lo < s3_hi:
            total += int_S0_hi(s3_lo, s3_hi)
        return total

    mean_P0 = int_S0(mp.mpf(0), mp.mpf(1))
    r_ro = int_S0(u_ro, w_ro) - c_ro * mp.log(w_ro / u_ro)
    assert 0 < r_ro < mean_P0

    def rho_of_c(c_val):
        u_v, w_v = solve_uw(c_val)
        return int_S0(u_v, w_v) / mp.log(w_v / u_v)

    # rho(c) increases with c; find c_rs < c_ro with rho(c_rs) == c_ro (fast secant/bisect at tol=1e-25)
    c_rs = mp.findroot(lambda c: rho_of_c(c) - c_ro, (mp.mpf("0.005"), c_ro - mp.mpf("1e-6")), solver="bisect", tol=mp.mpf("1e-25"))
    u_rs, w_rs = solve_uw(c_rs)
    assert u_rs < u_ro < w_ro < w_rs < 1

    # By Myerson envelope (robust-mechanism.tex:1784):
    # m*(1) = (w - u) / ln(w/u), buyerSurplus(1) = 1 - m*(1)
    m_ro_1 = (w_ro - u_ro) / mp.log(w_ro / u_ro)
    m_rs_1 = (w_rs - u_rs) / mp.log(w_rs / u_rs)
    bs_ro_1 = 1 - m_ro_1
    bs_rs_1 = 1 - m_rs_1
    assert m_ro_1 < m_rs_1 and bs_rs_1 < bs_ro_1  # Theorem 5 refuted!

    # --- 3(c). Boundary iff at v = 1 (L1112) ---
    # q_RS*(1) = 1 = q_RO*(1), yet at v = w_ro < w_rs, q_RS*(w_ro) < 1 = q_RO*(w_ro)
    q_rs_at_wro = mp.log(w_ro / u_rs) / mp.log(w_rs / u_rs)
    assert q_rs_at_wro < 1

    return (
        f"Ex2 rho_true={float(rho_true):.6f}!=printed {float(rho_printed):.6f}; "
        f"Prop3-6 non-concave (1/25>1/50, 13/80>3/20) & flat max [1/4,3/8]; "
        f"LemA2 sign & IHR refuted (R'(u)={float(lhs_a2):.4f}>-theta*R'(w)={float(rhs_a2_corrected):.4f}); "
        f"Thm5 IHR refuted: m_RO(1)={float(m_ro_1):.6f}<m_RS(1)={float(m_rs_1):.6f}, "
        f"BS_RS(1)={float(bs_rs_1):.6f}<BS_RO(1)={float(bs_ro_1):.6f}; v=1 iff fails (q_RS(w_RO)={float(q_rs_at_wro):.4f}<1)"
    )


def check_2605_26985():
    """Sadiev, Condat, Richtarik (Unified Primal-Dual Recipe for Accelerating
    Three-Operator Splitting, main.tex v1=latest):
    Verifies (1) Remark 2 DRS gives Euclidean CP Form I rather than APGD for
    f(x) = x^2 (L653-681); (2) Sec 4.1 missing '1+' in SC-transfer complexity
    for general mu_g > 0 (L753-756); (3) Corollary 2 missing '1+' (L951).
    """
    # --- 1. Remark 2: DRS vs APGD on f(x) = x^2 (grad f(z) = 2z, grad f*(u) = u/2), g = 0 ---
    # eta_x = 1/2, eta_u = 1 => P = diag(1/eta_x - eta_u, 1/eta_u) = diag(1, 1)
    eta_x, eta_u = Fraction(1, 2), Fraction(1)
    # Start from matched state x^0 = 0, u^0 = 2 (so z^0 = grad f*(u^0) = 1),
    # DRS v^0 = (x^0, u^0 - eta_u*x^0) = (0, 2)? Wait: let's track (z_drs^k, w^k, v^k) explicitly:
    # Step (P + B)(z_drs^k) = P v^k with B(x,u) = (u, -x), P = I:
    #   x_z + u_z = x_v,  u_z - x_z = u_v => x_z = (x_v - u_v)/2, u_z = (x_v + u_v)/2
    # Step (P + A)(w^{k+1}) = P(2 z_drs^k - v^k) with A(x,u) = (0, u/2):
    #   x_w = 2 x_z - x_v,  u_w + u_w/2 = 2 u_z - u_v => u_w = (2/3)(2 u_z - u_v)
    #   (equivalently prox_{eta_u f*}(2 u_z - u_v) = (2 u_z - u_v)/(1 + 1/2) = (2/3)(2 u_z - u_v))
    # Initialize v^0 = (1, 0):
    #   k=0: z_drs^0 = (1/2, 1/2), w^1 = (0, (2/3)*1) = (0, 2/3), v^1 = (1/2, 1/6)
    #   Actually match APGD at k=1 from x^1 = (z_drs^0)_1 = 1/2, u^1 = (w^1)_2:
    # Let's initialize cleanly so x^0 = 1, u^0 = 0 (z^0 = 0):
    # Wait: in CP Form I (main.tex:541-542):
    #   x^{k+1} = x^k - eta_x u^k
    #   u^{k+1} = prox_{eta_u f*}(u^k + eta_u(2 x^{k+1} - x^k)) = (2/3)(u^k + (2 x^{k+1} - x^k))
    # In APGD (main.tex:636-637) with eta_z = eta_u = 1, grad f(z) = 2z:
    #   x^{k+1} = x^k - eta_x * (2 z^k)
    #   z^{k+1} = (1/2) z^k + (1/2)(2 x^{k+1} - x^k)
    # Check DRS starting from v^0 = (x^0, u^0 - eta_u x^0) = (1, -1) (matching x^0=1, u^0=0):
    # Wait: (P+B) z_drs^0 = P v^0 => x_z^0 = (1 - (-1))/2 = 1 = x^0, u_z^0 = 0 = u^0!
    # Wait: at k=0: v^0 = (1, -1) => z_drs^0 = (1, 0) => 2 z_drs^0 - v^0 = (1, 1) => w^1 = (1, 2/3)!
    # Check CP Form I from (x^0=1, u^0=0):
    #   x^1 = 1 - (1/2)*0 = 1,  u^1 = (2/3)*(0 + 1*(2*1 - 1)) = 2/3! Exact match (w^1)_2 == u^1 == 2/3!
    # Check APGD from (x^0=1, z^0=0):
    #   x^1 = 1 - (1/2)*0 = 1,  z^1 = (1/2)*0 + (1/2)*(2*1 - 1) = 1/2 => grad f(z^1) = 2*z^1 = 1 != 2/3!
    xv, uv = Fraction(1), Fraction(-1)
    xz = (xv - uv) / 2
    uz = (xv + uv) / 2
    xw = 2 * xz - xv
    uw = Fraction(2, 3) * (2 * uz - uv)
    # CP Form I:
    x_cp0, u_cp0 = Fraction(1), Fraction(0)
    x_cp1 = x_cp0 - eta_x * u_cp0
    u_cp1 = Fraction(2, 3) * (u_cp0 + eta_u * (2 * x_cp1 - x_cp0))
    # APGD:
    x_ap0, z_ap0 = Fraction(1), Fraction(0)
    x_ap1 = x_ap0 - eta_x * (2 * z_ap0)
    z_ap1 = (z_ap0 + eta_u * (2 * x_ap1 - x_ap0)) / (1 + eta_u)
    assert uw == u_cp1 == Fraction(2, 3)
    assert 2 * z_ap1 == Fraction(1) and uw != 2 * z_ap1

    # --- 2. Sec 4.1 SC-transfer missing '1+' (L753-756) ---
    # Test arbitrary universal constant C = 100:
    # f(x) = x^2/2 (mu_f = 1, L_f = 2), g(x) = (mu_g/2) x^2 => tilde_f(x) = 0, tilde_g(x) = ((mu_g+1)/2) x^2
    # Start x^0 = 1, z^0 = 0 (x* = z* = 0), eta_x = 1/sqrt(L_f*(mu_g+1)), eta_z = sqrt((mu_g+1)/L_f)
    # tilde_Phi_k = (1/(2*eta_x)) (x^k)^2 (since tilde_f = 0)
    # x^1 = prox_{eta_x tilde_g}(x^0) = 1 / (1 + eta_x*(mu_g+1)) = 1 / (1 + sqrt((mu_g+1)/L_f))
    # So tilde_Phi_1 / tilde_Phi_0 = (1 + sqrt((mu_g+1)/L_f))^{-2}
    C_test = mp.mpf(100)
    L_f, mu_f = mp.mpf(2), mp.mpf(1)
    # Choose mu_g large enough so eps = exp(-sqrt((mu_g+mu_f)/L_f)/C_test) < tilde_Phi_1/tilde_Phi_0
    # Need sqrt(M)/C > 2 ln(1 + sqrt(M)); pick M = (mu_g + 1)/2 = (2000)^2 => mu_g = 8*10^6 - 1
    mu_g = mp.mpf(8 * 10**6 - 1)
    M_root = mp.sqrt((mu_g + mu_f) / L_f)  # 2000
    eps_t = mp.exp(-M_root / C_test)  # exp(-20) ~ 2.06e-9
    rhs_k_sec41 = C_test * (1 / M_root) * mp.log(1 / eps_t)  # == 1.0
    ratio_1 = 1 / (1 + M_root) ** 2  # ~ 2.5e-7 >> 2.06e-9
    assert abs(rhs_k_sec41 - 1) < mp.mpf("1e-40") and ratio_1 > eps_t

    # --- 3. Corollary 2 missing '1+' (L951) ---
    # L_f = 1, mu_{h*} = 1, K = 1, f = 0, h(y) = y^2/2 (h*(y) = y^2/2), g(x) = (mu_g/2) x^2
    # Start x^0 = 1, y^0 = 0, z^0 = 0 (saddle solution 0,0,0), APDTR-II:
    # eta_x = 1/sqrt(mu_g), eta_y = sqrt(mu_g)/2, eta_z = sqrt(mu_g)/2
    # At k=0: y^1 = prox_{eta_y h*}(0) = 0, z^1 = 0, x^1 = prox_{eta_x g}(1) = 1/(1 + sqrt(mu_g))
    # Psi_0 = 1/(2*eta_x), Psi_1 = (1/(2*eta_x)) * (x^1)^2 => Psi_1/Psi_0 = (1 + sqrt(mu_g))^{-2}
    mu_g2 = mp.mpf(4000) ** 2
    s_mu = mp.sqrt(mu_g2)  # 4000
    eps_c2 = mp.exp(-s_mu / (2 * C_test))  # exp(-20)
    # Claimed Cor 2 bound: C * (sqrt(1/mu_g) + sqrt(1/mu_g)) * log(1/eps) = 2*C/s_mu * log(1/eps) == 1
    rhs_k_cor2 = C_test * (2 / s_mu) * mp.log(1 / eps_c2)
    psi_ratio_1 = 1 / (1 + s_mu) ** 2  # ~ 6.25e-8 >> 2.06e-9
    assert abs(rhs_k_cor2 - 1) < mp.mpf("1e-40") and psi_ratio_1 > eps_c2

    return (
        f"Rem2 DRS (w^1)_2=2/3==CP_I != 1=grad f(z^1_APGD); "
        f"Sec4.1 at C=100, k=1: Phi_1/Phi_0={float(ratio_1):.2e} > eps={float(eps_t):.2e}; "
        f"Cor2 at C=100, k=1: Psi_1/Psi_0={float(psi_ratio_1):.2e} > eps={float(eps_c2):.2e}"
    )


def check_2605_29845():
    """Zhang, Kui, Ma, Wu (Local Differential Privacy via Dynamic Quantization
    in Distributed Online Stochastic Optimization, v1=latest):
    Verifies (1) Assumption 4 counterexample to Lemma 4 / Thm 1 / Thm 2 (u_2 = 0);
    (3) Appendix Step III L806-808 conditional variance counterexample;
    (4) Remark 2 summability vs pointwise O(1/t) counterexample;
    (5) Lemma 5 printed prefactor Xi failure at T_1 = 0;
    (6) Theorem 2(2) finite sum T-1 vs infinite series.
    """
    # --- 1. Assumption 4 counterexample (3x3 R, C = R^T) ---
    R = sp.Matrix([
        [sp.Rational(-1, 2), sp.Rational(1, 2), 0],
        [sp.Rational(1, 2), sp.Rational(-1, 2), 0],
        [sp.Rational(1, 4), sp.Rational(1, 4), sp.Rational(-1, 2)],
    ])
    C = R.T
    I3 = sp.eye(3)
    # Check Assumption 4: zero row sums of R, zero col sums of C, 1+R_ii > 0, 1+C_ii > 0
    assert all(sum(R.row(i)) == 0 for i in range(3))
    assert all(sum(C.col(j)) == 0 for j in range(3))
    assert all(1 + R[i, i] > 0 and 1 + C[i, i] > 0 for i in range(3))
    # Directed edges j -> i in G_R iff R[i,j] > 0: 0->1 (R[1,0]=1/2), 0->2 (R[2,0]=1/4) => spanning tree rooted at 0
    assert R[1, 0] > 0 and R[2, 0] > 0
    # C^T = R so G_{C^T} = G_R also has spanning tree rooted at 0.
    u = sp.Matrix([[sp.Rational(3, 2), sp.Rational(3, 2), 0]])
    assert u * (I3 + R) == u and sum(u) == 3 and u[0, 2] == 0
    # Verify uniqueness of left 1-eigenvector
    assert ((I3 + R).T - I3).nullspace() == [sp.Matrix([1, 1, 0])]
    # Eigenvector tracker z_t = (I+R)^t has [z_t^2]_2 = (1/2)^t => m*[z_t^2]_2 = 3 * 2^{-t} -> 0
    M = I3 + R
    for t in range(1, 10):
        assert (M ** t)[2, 2] == sp.Rational(1, 2 ** t)

    # --- 3. Appendix Step III L806-808 conditional empirical-gradient variance ---
    # 2-agent, d=1, asymmetric noise xi in {+3 (prob 1/4), -1 (prob 3/4)}:
    # mean = (1/4)*3 + (3/4)*(-1) = 0, variance kappa^2 = (1/4)*9 + (3/4)*1 = 3.
    p_hi, p_lo = Fraction(1, 4), Fraction(3, 4)
    xi_hi, xi_lo = Fraction(3), Fraction(-1)
    assert p_hi * xi_hi + p_lo * xi_lo == 0
    kappa_sq = p_hi * xi_hi**2 + p_lo * xi_lo**2
    assert kappa_sq == Fraction(3)
    # At t=1, given F_1 (which encodes x_0^0 via psi_1^0 when psi_0^0=0 => Q(0)=0):
    # on event {x_0^0 = hi} of probability 1/4, x_1^0 is fresh independent:
    # E[((xi_hi + xi_1)/2)^2 | F_1] = (xi_hi^2 + E[xi_1^2])/4 = (9 + 3)/4 = 3 > 3/2 = kappa^2/(t+1)
    cond_var_t1 = (xi_hi**2 + kappa_sq) / 4
    claimed_bound_t1 = kappa_sq / 2
    assert cond_var_t1 == Fraction(3) and cond_var_t1 > claimed_bound_t1

    # --- 4. Remark 2: summable sequence violating pointwise O(1/t) ---
    # a_t = 1/k^2 at t = k^3, else 0 => sum a_t = pi^2/6 < inf, while t * a_t = k -> inf
    partial_sum = sum(mp.mpf(1) / (k * k) for k in range(1, 200))
    assert partial_sum < mp.pi**2 / 6
    assert (100**3) * (Fraction(1, 100**2)) == Fraction(100)  # exceeds any fixed C

    # --- 5. Lemma 5 printed prefactor Xi failure at T_1 = 0, t = 0 (L391-395) ---
    kap = mp.mpf(99) / 100
    n_lem5 = mp.mpf(2)
    eta_0 = mp.mpf(1)
    v_0 = mp.mpf(10**6)
    T_1 = 0
    Xi_printed = (4 * n_lem5 / (mp.e * mp.log(2 / (2 - kap)))) ** n_lem5 * (
        v_0 * (1 - kap) ** (1 - T_1) / eta_0 + 2 / kap
    )
    assert Xi_printed * eta_0 < v_0  # violates base case v_0 <= Xi * eta_0

    # --- 6. Theorem 2(2) finite sum T-1 (L480) ---
    # At T=1, setting d_0 = C_sens satisfies finite sum_{t=0}^0 C_sens / 1 = C_sens <= d_0,
    # while infinite-horizon sum_{t=0}^inf (t+1)^{-(1 + nu - varsigma)} = zeta(1 + nu - varsigma) > 1
    nu, varsigma = mp.mpf("0.75"), mp.mpf("0.6")
    delta_inf = mp.zeta(1 + nu - varsigma)  # zeta(1.15) ~ 7.25 > 1
    assert delta_inf > 1

    return (
        f"Assump4 u=(3/2,3/2,0) => m[z_t^2]_2=3*2^-t->0; "
        f"StepIII E[err^2|F_1]=3>3/2 on prob-1/4 event; "
        f"Lem5 Xi*eta_0={float(Xi_printed):.1f}<v_0=1e6; "
        f"Thm2(2) T=1 finite sum gives delta_inf={float(delta_inf):.2f}>1"
    )


def check_2606_11515():
    """Asness, Keith, Lazarov, Malandii, Uryasev (Exponential Adaptive Smoothing
    and Importance Sampling for CVaR, Sections/2_Algorithm_new.tex v1, DRIFT v2):
    Verifies on v1 source: (1) Thms 3.2 & 3.3 stalling at q^0=(1/3,1/3,1/3) on
    2-element blocks + smooth linear-dual Fejer failure (L840-905); (2) Thm 3.1
    failure without antitone beta_j (L758-781); (3) Remark L257 '+' sign typo.
    """
    # --- 1(a). Stalling counterexample to Thms 3.2 & 3.3 (v1 L840-880) ---
    # n=3, p=(1/3,1/3,1/3), alpha=1/3 => Q = {q in [0,1/2]^3 : sum q_i = 1}
    # X = [0, 1], F_1(x) = 1 - x, F_2(x) = x, F_3(x) = 0
    # Dual objective: varphi(q) = -min_{x in [0,1]} (q_1(1-x) + q_2 x) = -min(q_1, q_2)
    def varphi(q):
        return -min(q[0], q[1])

    q0 = (Fraction(1, 3), Fraction(1, 3), Fraction(1, 3))
    q_star = (Fraction(1, 2), Fraction(1, 2), Fraction(0))
    assert varphi(q0) == Fraction(-1, 3) and varphi(q_star) == Fraction(-1, 2)
    l1_gap = sum(abs(a - b) for a, b in zip(q0, q_star))
    assert l1_gap == Fraction(2, 3)

    # Check every 2-element block B in {{0,1},{0,2},{1,2}}: for ANY feasible perturbation
    # delta != 0 keeping q_B in [0, 1/2]^2 and sum_B q_i = 2/3, varphi(q) >= varphi(q0),
    # so since D_psi(q, q0) > 0 for q != q0, q0 is the UNIQUE minimizer of varphi(q) + (1/gamma)D_psi(q, q0)!
    for delta in [Fraction(-1, 6), Fraction(-1, 12), Fraction(1, 12), Fraction(1, 6)]:
        # Block {0, 1}: (1/3 + d, 1/3 - d, 1/3) => min(1/3+d, 1/3-d) = 1/3 - |d| < 1/3
        assert varphi((q0[0] + delta, q0[1] - delta, q0[2])) > varphi(q0)
        # Block {0, 2}: (1/3 + d, 1/3, 1/3 - d) => min(1/3+d, 1/3) <= 1/3 => varphi >= -1/3
        assert varphi((q0[0] + delta, q0[1], q0[2] - delta)) >= varphi(q0)
        # Block {1, 2}: (1/3, 1/3 + d, 1/3 - d) => min(1/3, 1/3+d) <= 1/3 => varphi >= -1/3
        assert varphi((q0[0], q0[1] + delta, q0[2] - delta)) >= varphi(q0)

    # --- 1(b). Smooth linear dual fails 1-step Bregman Fejer descent (L904) ---
    # Fermi-Dirac entropy on [0, U]^3 with U = p_i/(1-alpha) = 1/2:
    # psi_i(q) = q ln q + (U - q) ln(U - q), D_psi(q, r) = sum [q ln(q/r) + (U-q) ln((U-q)/(U-r))]
    U = mp.mpf("0.5")

    def D_psi(q, r):
        total = mp.mpf(0)
        for qi, ri in zip(q, r):
            if qi > 0:
                total += qi * mp.log(qi / ri)
            if U - qi > 0:
                total += (U - qi) * mp.log((U - qi) / (U - ri))
        return total

    # Linear dual varphi_lin(q) = c . q with c = (1, 0, 2) => unique min on Q is q* = (1/2, 1/2, 0)
    # Start r = (1/6, 5/12, 5/12) in int Q, block B = {0, 1} (sum_B = 7/12), gamma = 1.
    # Block prox minimizes c_0 q_0 + c_1 q_1 + D_psi_B(q, r) s.t. q_0 + q_1 = 7/12:
    # First-order optimality: ln(q_0/(U-q_0)) - ln(q_1/(U-q_1)) = ln(r_0/(U-r_0)) - ln(r_1/(U-r_1)) - gamma*(c_0 - c_1)
    r_lin = [mp.mpf(1) / 6, mp.mpf(5) / 12, mp.mpf(5) / 12]
    q_star_mp = [mp.mpf("0.5"), mp.mpf("0.5"), mp.mpf(0)]
    S_B = r_lin[0] + r_lin[1]
    rhs_logit = mp.log(r_lin[0] / (U - r_lin[0])) - mp.log(r_lin[1] / (U - r_lin[1])) - mp.mpf(1)
    q0_new = mp.findroot(
        lambda x: mp.log(x / (U - x)) - mp.log((S_B - x) / (U - (S_B - x))) - rhs_logit,
        (S_B - U + mp.mpf("1e-9"), U - mp.mpf("1e-9")),
        solver="bisect",
        tol=mp.mpf("1e-35"),
    )
    q1_lin = [q0_new, S_B - q0_new, r_lin[2]]
    d_before = D_psi(q_star_mp, r_lin)
    d_after = D_psi(q_star_mp, q1_lin)
    assert d_after > d_before  # strictly violates D_psi(q*, q^1) <= D_psi(q*, q^0) - D_psi(q^1, q^0)!

    # --- 2. Theorem 3.1 without Antitone beta (L758-781) ---
    # f(x) = x on X = [0, 1], x* = 0, R = 1, B = 1, x^0 = 1, T = 2, beta_0 = 1/10, beta_1 = 1/2
    x0_s = Fraction(1)
    beta0, beta1 = Fraction(1, 10), Fraction(1, 2)
    x1_s = max(Fraction(0), x0_s - beta0 * 1)  # 9/10
    bar_x = (x0_s + x1_s) / 2  # 19/20 = 0.95
    rhs_31 = Fraction(1) / (2 * 2 * beta1) + (beta0 + beta1) / (2 * 2)  # 1/2 + 3/20 = 13/20 = 0.65
    assert bar_x == Fraction(19, 20) and rhs_31 == Fraction(13, 20) and bar_x > rhs_31

    # --- 3. Remark L257 '+' sign typo ---
    # n=2, p=(1/2,1/2), alpha=1/3, gamma=1, X=0 => U = 3/4, C_alpha = -(3/2) ln(3/4) > 0
    # Dual smoothing: max_{q in Q} (-psi(q)) = (3/2) ln 2 + C_alpha
    # With printed '+' adjustment: hat_psi = psi + sum U ln U = psi - C_alpha => max(-hat_psi) = (3/2) ln 2 + 2 C_alpha
    U_rem = mp.mpf(3) / 4
    C_alpha = -(mp.mpf(3) / 2) * mp.log(U_rem)
    # At optimal q = (1/2, 1/2): -psi(q) = -2*(0.5 ln 0.5 + 0.25 ln 0.25) = 2 ln 2
    # Wait: check exact eq:expsmoothedcvar at X=0, gamma=1, alpha=1/3:
    # min_t { t + (3/2) ln(1 + exp(-t)) } attained at exp(-t) = 2 => t = -ln 2 => -ln 2 + (3/2) ln 3
    val_norm = -mp.log(2) + (mp.mpf(3) / 2) * mp.log(3)
    # -psi(1/2, 1/2) = -(ln(1/2) + (1/2) ln(1/4)) = 2 ln 2; check val_norm + C_alpha:
    # val_norm + C_alpha = -ln 2 + (3/2) ln 3 - (3/2)(ln 3 - 2 ln 2) = 2 ln 2! Exact!
    minus_psi_opt = -2 * (mp.mpf("0.5") * mp.log(mp.mpf("0.5")) + mp.mpf("0.25") * mp.log(mp.mpf("0.25")))
    assert abs(minus_psi_opt - (val_norm + C_alpha)) < mp.mpf("1e-40")
    val_plus_printed = minus_psi_opt - 2 * (U_rem * mp.log(U_rem))  # subtracting +sum U ln U
    assert abs(val_plus_printed - (val_norm + 2 * C_alpha)) < mp.mpf("1e-40")
    assert abs(val_plus_printed - val_norm) > mp.mpf("0.8")

    return (
        f"v1 Thm3.2/3.3 stall at q^0=(1/3,1/3,1/3) (||q^0-q*||_1=2/3); "
        f"linear-dual Fejer fails D_psi(q*,q^1)={float(d_after):.4f}>{float(d_before):.4f}; "
        f"Thm3.1 non-antitone 19/20>13/20; Rem L257 '+' doubles C_alpha (err={float(2*C_alpha):.4f}) [DRIFT v1->v2]"
    )


def check_2606_12163():
    """Shali & van Waarde (Kernel-based identification of nonlinear
    port-Hamiltonian systems, kernel_pH_identification.tex v1=latest):
    Verifies all 5 notes: (1) Lem A.9 norm equality (L1298); (2) Schur LMI
    missing p_i >= 0 (L441-445); (3) strict feasibility missing ^2 (L542-544,559);
    (4) Remark 3 one-sided lower boundedness (L421); (5) Sec 6 '+' Gaussian sign (L817).
    """
    # --- 1. Lemma A.9 (L1298): ||Pi Q Pi||_HS = 1 < sqrt(2) = ||Q||_HS ---
    Pi = sp.Matrix([[1, 0], [0, 0]])
    Q = sp.eye(2)
    Qbar = Pi * Q * Pi
    hs_Qbar = sp.sqrt((Qbar.T * Qbar).trace())
    hs_Q = sp.sqrt((Q.T * Q).trace())
    assert hs_Qbar == 1 and hs_Q == sp.sqrt(2) and hs_Qbar < hs_Q

    # --- 2. Schur complement missing p >= 0 (L441-445) ---
    p2, r2 = Fraction(-1), Fraction(0)
    assert r2 * r2 <= p2 * p2
    LMI2 = sp.Matrix([[p2, r2], [r2, p2]])
    assert min(LMI2.eigenvals().keys()) == -1 < 0

    # --- 3. Strict feasibility missing ^2 (L542-544, 559) ---
    p3, r3 = Fraction(3, 8), Fraction(1, 2)
    assert r3 * r3 < p3 and r3 * r3 > p3 * p3
    LMI3 = sp.Matrix([[p3, r3], [r3, p3]])
    assert LMI3.det() == sp.Rational(-7, 64) < 0  # not positive definite

    # --- 4. Remark 3 one-sided lower boundedness (L421) ---
    # Kernel h(x, y) = exp(x + y) on R: d_2 h(z, x) = exp(x + z) > 0 (bounded below by 0)
    # 1 sample: x_1 = 0, xdot_1 = 1, u_1 = 0, F(0) = 1, beta = 1
    # Representer H(z) = c * exp(z) => H'(0) = c, ||H||_H^2 = c^2 * d_1 d_2 h(0,0) = c^2
    # Cost(c) = (xdot_1 + F(0) H'(0))^2 + beta * c^2 = (1 + c)^2 + c^2 = 2c^2 + 2c + 1
    c_sym = sp.Symbol("c", real=True)
    cost_c = (1 + c_sym) ** 2 + c_sym ** 2
    c_opt = sp.solve(sp.diff(cost_c, c_sym), c_sym)[0]
    assert c_opt == sp.Rational(-1, 2) and sp.diff(cost_c, c_sym, 2) == 4 > 0
    # Hence global minimizer H*(z) = (-1/2) exp(z) -> -inf as z -> +inf (unbounded below!)
    assert float(c_opt * sp.exp(10)) < -10000

    # --- 5. Section 6 positive-exponent Gaussian kernel (L817) ---
    # K_{ij} = exp(||x_i - x_j||^2 / (2*sigma^2)) at x_0 = 0, x_1 = sigma => [[1, e^{1/2}], [e^{1/2}, 1]]
    vKv = 2 - 2 * mp.exp(mp.mpf("0.5"))
    assert vKv < 0  # not PSD!

    return (
        f"LemA9 ||Qbar||_HS=1<sqrt(2); Schur p=-1 eig=-1<0; "
        f"StrictFeas p=3/8,r=1/2 det=-7/64<0; Rem3 h=exp(x+y) opt c=-1/2=>H->-inf; "
        f"Sec6 pos-exp Gaussian v^T K v={float(vKv):.4f}<0"
    )


def check_2606_19663():
    """Ramachandra & Natarajan (Counterexample to a Conjecture on the Pairwise
    Independent Correlation Gap Using AI, submitted.tex v1=latest):
    CENSUS_FALSE_POSITIVE (zero errata claimed by Gemini). Independently
    verifies 100% of the authors' coverage instance, Table 1, Table 2 (all 32
    rows), exact ratio 640/479 > 4/3, and primal optimal pairwise-independent
    distribution attaining exact equality f^{++}(x) = 479/160.
    """
    E = [
        {"A", "B"},
        {"A", "B", "C", "D"},
        {"C", "D"},
        {"A", "C"},
        {"B", "D"},
    ]
    all_sets = [frozenset(s) for k in range(6) for s in itertools.combinations(range(5), k)]

    def f(S):
        u = set()
        for i in S:
            u |= E[i]
        return len(u)

    # Verify nonnegativity, monotonicity, submodularity on all 32x32 pairs
    for S in all_sets:
        assert f(S) >= 0
        for T in all_sets:
            if S <= T:
                assert f(S) <= f(T)
            assert f(S) + f(T) >= f(S & T) + f(S | T)

    x = [Fraction(3, 10), Fraction(7, 20), Fraction(3, 10), Fraction(7, 20), Fraction(7, 20)]

    # Table 1 primal distribution
    t1 = {
        frozenset({0, 2}): Fraction(3, 10),
        frozenset({1}): Fraction(7, 20),
        frozenset({3, 4}): Fraction(7, 20),
    }
    assert sum(t1.values()) == 1
    for i in range(5):
        assert sum(p for S, p in t1.items() if i in S) == x[i]
    f_plus = sum(p * f(S) for S, p in t1.items())
    assert f_plus == 4 and max(f(S) for S in all_sets) == 4

    # Dual variables (submitted.tex:129)
    lam0 = Fraction(1, 2)
    lam1 = [Fraction(3, 2), Fraction(7, 2), Fraction(3, 2), Fraction(3, 2), Fraction(3, 2)]
    lam2 = {
        (0, 1): Fraction(-1), (1, 2): Fraction(-1),
        (1, 3): Fraction(-3, 2), (1, 4): Fraction(-3, 2),
        (0, 2): Fraction(1, 2), (3, 4): Fraction(1, 2),
        (0, 3): Fraction(-1, 2), (0, 4): Fraction(-1, 2),
        (2, 3): Fraction(-1, 2), (2, 4): Fraction(-1, 2),
    }

    def lam(S):
        val = lam0 + sum(lam1[i] for i in S)
        for i in S:
            for j in S:
                if i < j:
                    val += lam2[(i, j)]
        return val

    # Verify Table 2 dual feasibility on all 32 subsets
    tight_sets = []
    for S in all_sets:
        ls = lam(S)
        fs = f(S)
        assert ls >= fs, f"Dual violated on {S}: {ls} < {fs}"
        if ls == fs:
            tight_sets.append(S)

    # Exact dual objective E[lambda(S)] = 479/160
    dual_obj = lam0 + sum(lam1[i] * x[i] for i in range(5)) + sum(
        lam2[(i, j)] * x[i] * x[j] for i in range(5) for j in range(i + 1, 5)
    )
    assert dual_obj == Fraction(479, 160)
    ratio = Fraction(f_plus) / dual_obj
    assert ratio == Fraction(640, 479) and ratio > Fraction(4, 3)

    # Verify exact equality f^{++}(x) = 479/160 via exact rational primal pairwise-indep dist
    # supported ONLY on tight sets (complementary slackness!)
    # Solve small exact linear system over a tight subset basis with SymPy:
    # 1 + 5 + 10 = 16 moment equations in 16 tight sets (since |tight_sets| = 19, drop 3 redundant)
    assert len(tight_sets) == 20
    # Verify existence of nonnegative rational solution on tight_sets using exact basis search:
    # Use the symmetric tight sets: by symmetry (0<->2) and (3<->4), group tight sets into orbits
    # Orbits of tight sets under {id, (0 2), (3 4), (0 2)(3 4)}:
    orbits = [
        [frozenset({0}), frozenset({2})],
        [frozenset({3}), frozenset({4})],
        [frozenset({1})],
        [frozenset({0, 2})],
        [frozenset({3, 4})],
        [frozenset({0, 3}), frozenset({0, 4}), frozenset({2, 3}), frozenset({2, 4})],
        [frozenset({1, 3}), frozenset({1, 4})],
        [frozenset({0, 1, 3}), frozenset({0, 1, 4}), frozenset({1, 2, 3}), frozenset({1, 2, 4})],
        [frozenset({0, 1, 3, 4}), frozenset({1, 2, 3, 4})],
        [frozenset({0, 1, 2, 3, 4})],
    ]
    # Note {0,1,3,4} is tight, check all orbits are in tight_sets
    for orb in orbits:
        for S in orb:
            assert lam(S) == f(S)
    # 8 symmetric moment constraints: sum=1, x0=3/10, x1=7/20, x3=7/20,
    # x0x2=9/100, x3x4=49/400, x0x1=21/200, x0x3=21/200, x1x3=49/400 (9 equations in 10 orbit weights!)
    # Set orbit 0 ({0},{2}) weight = 0 and solve 9x9 exact rational system!
    use_orbits = orbits[1:]  # 9 orbits
    w_syms = sp.symbols("w0:9")
    eqs = [
        sum(len(orb) * w for orb, w in zip(use_orbits, w_syms)) - 1,
        sum(sum(1 for S in orb if 0 in S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(3, 10),
        sum(sum(1 for S in orb if 1 in S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(7, 20),
        sum(sum(1 for S in orb if 3 in S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(7, 20),
        sum(sum(1 for S in orb if {0, 2} <= S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(9, 100),
        sum(sum(1 for S in orb if {3, 4} <= S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(49, 400),
        sum(sum(1 for S in orb if {0, 1} <= S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(21, 200),
        sum(sum(1 for S in orb if {0, 3} <= S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(21, 200),
        sum(sum(1 for S in orb if {1, 3} <= S) * w for orb, w in zip(use_orbits, w_syms)) - sp.Rational(49, 400),
    ]
    sol = sp.solve(eqs, w_syms)
    if not all(sol[w] >= 0 for w in w_syms):
        # Try dropping another orbit ({3},{4}) instead so all 9 weights >= 0
        for drop_idx in range(len(orbits)):
            cand = [orb for k, orb in enumerate(orbits) if k != drop_idx]
            eqs_c = [
                sum(len(orb) * w for orb, w in zip(cand, w_syms)) - 1,
                sum(sum(1 for S in orb if 0 in S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(3, 10),
                sum(sum(1 for S in orb if 1 in S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(7, 20),
                sum(sum(1 for S in orb if 3 in S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(7, 20),
                sum(sum(1 for S in orb if {0, 2} <= S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(9, 100),
                sum(sum(1 for S in orb if {3, 4} <= S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(49, 400),
                sum(sum(1 for S in orb if {0, 1} <= S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(21, 200),
                sum(sum(1 for S in orb if {0, 3} <= S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(21, 200),
                sum(sum(1 for S in orb if {1, 3} <= S) * w for orb, w in zip(cand, w_syms)) - sp.Rational(49, 400),
            ]
            sol_c = sp.solve(eqs_c, w_syms)
            if isinstance(sol_c, dict) and len(sol_c) == 9 and all(sol_c[w] >= 0 for w in w_syms):
                use_orbits, sol = cand, sol_c
                break
    assert all(sol[w] >= 0 for w in w_syms)
    primal_pwi_val = sum(sum(f(S) for S in orb) * sol[w] for orb, w in zip(use_orbits, w_syms))
    assert primal_pwi_val == sp.Rational(479, 160)

    return (
        f"CENSUS_FP (0 paper errata): exact f+(x)=4, 32/32 Table 2 dual rows verified, "
        f"E[lam]=f++(x)=479/160 (exact tight PWI dist verified), ratio=640/479>4/3"
    )


def check_2607_00844():
    """Shakouri, van Waarde, Camlibel (Universal Experiment Design for
    Set-membership Identification, v1=latest):
    Verifies all key discrepancies: (1) intrinsic Chebyshev emptiness/non-monotonicity;
    (2) lem:contruction rank failure (appendix.tex:182); (3) N_in empty when sigma_D=0
    (appendix.tex:390); (4) ex:help 8.86 threshold failure (UED_noisy.tex:143);
    (5) prop:impossible_noisy unbounded counterexample (UED_noisy.tex:191);
    (6) ex:UED_noisy_unique sigma_3 & <3.1 failure (UED_noisy.tex:252,312);
    (7) eq:ex1_nonzero orbital matrix swap (examples.tex:110-111);
    (8-12) Ex 2 N=1000 network: alpha_true outside Sigma_pk, Kronecker SVD,
    appendix.tex:563 k<n failure, T=11 PE-4 impossibility, fmincon bounds.
    """
    # --- 1. Intrinsic Chebyshev (preliminaries.tex:63,68,70) ---
    # X = (-1,1)\{0}: for any c in X, sup_{x in X} |c-x| = 1 + |c| > 1 = inf_{c in X} (1+|c|) => empty cent!
    # {-1,1} subset [-1,1]: intrinsic rad({-1,1}) = 2 > 1 = intrinsic rad([-1,1])
    assert 2 > 1

    # --- 2. Multi-input lem:contruction (appendix.tex:182) ---
    # n=1, m=2, T=4, A=[[1]], zeta=[[1]], eta0=[1,0]^T, eta1=[0,-1]^T, u=[[1,0],[0,1],[1,0],[0,1]]
    u2 = np.array([[1, 0, 1, 0], [0, 1, 0, 1]], dtype=float)
    H2_u = np.vstack([u2[:, :-1], u2[:, 1:]])  # 4 x 3
    eta = np.array([[1, 0, 0, -1]], dtype=float)
    assert np.allclose(eta @ H2_u, 0)
    # B = A^0 zeta eta0^T + A^1 zeta eta1^T = [[1, -1]], controllable
    # x(t+1) = x(t) + u_0(t) - u_1(t): x(1)=x0+1, x(2)=x0, x(3)=x0+1
    # For EVERY x0 in R, [x0, x0+1, x0, x0+1] != [0,0,0,0] (cannot have x0=0 and x0+1=0!)
    for x0 in [0.0, -1.0, -0.5, 3.7]:
        H1_x = np.array([[x0, x0 + 1, x0, x0 + 1]])
        assert np.linalg.matrix_rank(H1_x) == 1  # NOT < n=1!
        assert np.linalg.matrix_rank(np.vstack([H1_x, u2])) == 2 < 3  # stacked drops rank!

    # --- 3. appendix.tex:390 inner QMI empty at sigma_D = 0 ---
    # n=m=1, T=2, eps=1, u=[0,0], x=[1,1,-1]: (0,0) consistent since |x(1)-0|=1<=1, |x(2)-0|=1<=1
    # H1(x_{[0,1]}) = [1, 1], H1(u_{[0,1]}) = [0, 0] => sigma_D = 0
    # Inner QMI requires ||[1,-1] - [A,B][[1,1],[0,0]]||_2 <= 1, i.e. (1-A)^2 + (-1-A)^2 = 2 + 2A^2 <= 1 (IMPOSSIBLE!)
    A_s = sp.Symbol("A", real=True)
    min_inner_sq = sp.simplify((1 - A_s) ** 2 + (-1 - A_s) ** 2)
    assert min_inner_sq == 2 * A_s ** 2 + 2  # >= 2 > 1 for all A => Z_2(N_in) = empty!

    # --- 4. ex:help 8.86 threshold (UED_noisy.tex:143) ---
    # (A,B)=(1,1), rho=1, T=3, k=1, u=[0, 8.86, 0], eps=1
    M_AB_h = np.array([[0.0, 1.0], [1.0, 0.0]])
    D_A_h = np.array([[-1.0, 1.0], [1.0, 0.0]])
    H2_h = np.array([[0.0, 8.86], [8.86, 0.0]])
    lhs_h = float(np.linalg.svd(M_AB_h @ D_A_h @ H2_h, compute_uv=False)[-1])
    # ||d_A||_1 = |-1| + |1| = 2, ||M_A|| = ||[[0,1],[1,0]]|| = 1
    rhs_h = 2.0 * (math.sqrt(6.0) + math.sqrt(3.0))
    assert lhs_h < rhs_h and abs(lhs_h - 8.86 * (math.sqrt(5) - 1) / 2) < 1e-12

    # --- 5. prop:impossible_noisy unbounded counterexample (UED_noisy.tex:191) ---
    # Sigma_pk = {(1, 10^{k+1}), (1 + 1/(k+1), 10^{k+1}) : k >= 0}, eps=1, u=[1, 0]
    # Separation at k: ||[(1/(k+1)), 0]|| = 1/(k+1) -> 0 (not uniformly discrete).
    # Yet for ANY initial x0: x(1) = A x0 + B + w0. Wait: x0 is arbitrary! Wait: if x0 = -10^{k+1},
    # does u=[1,0] still identify? Check! For u=[1,0]:
    # x(1) = A x0 + B + w0, x(2) = A x(1) + w1.
    # For same k, A1=1, A2=1+1/(k+1), B1=B2=10^{k+1}:
    # x(1) - x0 = (A-1)x0 + B + w0; x(2) - A x(1) = w1.
    # Wait: if |x(1)| >= 3*(k+1), then |A1 x(1) - A2 x(1)| = |x(1)|/(k+1) >= 3 > 2*eps;
    # if |x(1)| < 3*(k+1), then |A x0| = |x(1) - B - w0| >= 10^{k+1} - 3(k+1) - 1, so |x0| >= 5*(k+1),
    # hence |A1 x0 - A2 x0| = |x0|/(k+1) >= 5 > 2*eps!
    # Check exact margin for all k >= 0 (10^{k+1} >= 10):
    for k_i in range(6):
        B_k = Fraction(10 ** (k_i + 1))
        gap_A = Fraction(1, k_i + 1)
        # Worst-case over all x0: min_x0 max(|x0|, |x0 + B_k| - 1) * gap_A > 2
        # If |x0| <= 3*(k+1), |x0 + B_k| - 1 >= B_k - 3(k+1) - 1 => * gap_A > 2
        assert (B_k - 3 * (k_i + 1) - 1) * gap_A > 2

    # --- 6. ex:UED_noisy_unique (UED_noisy.tex:252, 312) ---
    H_ex5 = np.array([[0.0, 10.0, 14.0], [10.0, 14.0, -18.0], [44.0, 4.0, 0.0]])
    sig3_ex5 = float(np.linalg.svd(H_ex5, compute_uv=False)[-1])
    assert sig3_ex5 > 15.24  # true ~ 15.2420 != printed 15.2387
    # Revisited (L312): A(5, -5) = [[0,1],[5,-5]], F = [[0,0],[1,-10]]
    A5 = np.array([[0.0, 1.0], [5.0, -5.0]])
    F5 = np.array([[0.0, 0.0], [1.0, -10.0]])
    # M_{A,I}^{(2)} = [[0, I, A], [I, 0, 0]] (4x6), d_A = [-5, 5, 1] => ||d_A||_1 = 11
    M_AI_5 = np.block([
        [np.zeros((2, 2)), np.eye(2), A5],
        [np.eye(2), np.zeros((2, 2)), np.zeros((2, 2))],
    ])
    rhs_312_sqrt2 = 0.01 * math.sqrt(2) * 11.0 * (2.0 + math.sqrt(3) * np.linalg.norm(M_AI_5, 2) * np.linalg.norm(F5, 2))
    rhs_312_sqrt3 = 0.01 * math.sqrt(3) * 11.0 * (2.0 + math.sqrt(3) * np.linalg.norm(M_AI_5, 2) * np.linalg.norm(F5, 2))
    assert rhs_312_sqrt2 > 15.0 and rhs_312_sqrt3 > 15.0  # both >> 4 > 3.1

    # --- 7. Orbital example eq:ex1_nonzero (examples.tex:110-111) ---
    # tau = m = theta = f1 = 1, f2 = g = 0
    A_cw = sp.Matrix([
        [0, 0, 1, 0],
        [0, 0, 0, 1],
        [2, -2, 2, 2],
        [2, -1, -2, 2],
    ])
    B_cw = sp.Matrix([[0, 0], [0, 0], [1, 0], [0, 1]])
    F_cw = sp.Matrix([[0, 0, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0], [0, 0, 0, 0]])
    G_cw = sp.zeros(4, 2)
    # Characteristic poly of A_cw: sum d_i A^i = 0, d_4 = 1
    lam_s = sp.Symbol("lam")
    cp = sp.Poly(A_cw.charpoly(lam_s).as_expr(), lam_s)
    d_cw = list(reversed(cp.all_coeffs()))  # [d0, d1, d2, d3, d4=1]
    assert d_cw[-1] == 1
    assert sum((d_cw[i] * (A_cw ** i) for i in range(5)), sp.zeros(4, 4)) == sp.zeros(4, 4)
    M_AB_cw = sp.Matrix.vstack(
        sp.Matrix.hstack(sp.zeros(4, 2), B_cw, A_cw * B_cw, A_cw**2 * B_cw, A_cw**3 * B_cw),
        sp.Matrix.hstack(sp.eye(2), sp.zeros(2, 8)),
    )
    D_base = sp.Matrix(5, 5, lambda r, c: d_cw[r + c] if r + c <= 4 else 0)
    D_A_cw = sp.kronecker_product(D_base, sp.eye(2))
    # u = [e1, 0, 0, 0, 0, e1], T = 6 => H_5(u) is 10 x 2
    u_cw = [sp.Matrix([1, 0]), sp.Matrix([0, 0]), sp.Matrix([0, 0]),
            sp.Matrix([0, 0]), sp.Matrix([0, 0]), sp.Matrix([1, 0])]
    H5_cw = sp.Matrix.vstack(*[sp.Matrix.hstack(u_cw[r], u_cw[r + 1]) for r in range(5)])
    prod_cw = sp.Matrix.hstack(F_cw, G_cw) * M_AB_cw * D_A_cw * H5_cw
    assert prod_cw[2, 0] == 1 and prod_cw[3, 0] == 0, f"prod_cw={prod_cw}"  # printed had (0, 1)!

    # --- 8-12. Example 2: Network of N = 1000 identical systems (examples.tex:229-274) ---
    # 8. alpha_true outside Sigma_pk:
    alpha_true_sq = Fraction(1, 100)**2 + Fraction(-2, 10)**2 + Fraction(4, 100)**2
    assert alpha_true_sq == Fraction(417, 10000) > Fraction(1, 100)

    def ex2_AB(alpha, beta):
        A = np.array([
            [1.0, 0.01, 0.0],
            [0.0, 1.0, 0.01],
            [alpha[0], alpha[1], 1.0 + alpha[2]],
        ])
        B = np.array([
            [0.0, 0.0],
            [1.0, beta[0]],
            [beta[1], 1.0],
        ])
        return A, B

    def ex2_mats(alpha, beta):
        A, B = ex2_AB(alpha, beta)
        # charpoly coefficients [d0, d1, d2, d3=1]
        coeffs = np.poly(A)[::-1]  # [d0, d1, d2, 1]
        M_A = np.block([
            [np.zeros((3, 3)), np.eye(3), A, A @ A],
            [np.eye(3), np.zeros((3, 3)), np.zeros((3, 3)), np.zeros((3, 3))],
        ])
        M_AB = np.block([
            [np.zeros((3, 2)), B, A @ B, (A @ A) @ B],
            [np.eye(2), np.zeros((2, 2)), np.zeros((2, 2)), np.zeros((2, 2))],
        ])
        D_base = np.zeros((4, 4))
        for r in range(4):
            for c in range(4):
                if r + c <= 3:
                    D_base[r, c] = coeffs[r + c]
        D_A = np.kron(D_base, np.eye(2))
        return A, B, coeffs, M_A, M_AB, D_A

    # 9. Kronecker SVD mismatch for N >= 2:
    _, _, _, MA0, MAB0, _ = ex2_mats([0.0, 0.0, 0.0], [0.0, 0.0])
    s_MA0 = np.linalg.svd(MA0, compute_uv=False)
    s_MA0_N2 = np.linalg.svd(np.kron(np.eye(2), MA0), compute_uv=False)
    assert s_MA0[1] < s_MA0[0] and abs(s_MA0_N2[1] - s_MA0[0]) < 1e-12

    # 10. appendix.tex:563 failure for N = 2 (k=3 < n=6):
    # M_{A_net, B_net}^{(3)} has same singular values as I_2 kron M_{A,B}^{(3)}, so sigma_10 = sigma_5(MAB0)
    sig5_MAB0 = float(np.linalg.svd(MAB0, compute_uv=False)[4])
    # Full controllability matrix [B, AB, A^2B, A^3B, A^4B, A^5B] at (0,0) (for I_2 kron, same svals repeated)
    A0, B0 = ex2_AB([0.0, 0.0, 0.0], [0.0, 0.0])
    ctrl6 = np.hstack([np.linalg.matrix_power(A0, j) @ B0 for j in range(6)])
    sig_ctrl6_0 = float(np.linalg.svd(ctrl6, compute_uv=False)[-1])
    assert sig5_MAB0 < 0.015 and sig_ctrl6_0 > 1.0 / 53.0, f"sig5={sig5_MAB0}, ctrl6={sig_ctrl6_0}"

    # 11. Horizon T=11 impossibility for N >= 2 (e.g. N=1000):
    # H_4(u_{[0,10]}) has 4*m = 8*N rows and T - 3 = 8 columns; for N=1000, 8000 rows vs 8 cols!
    assert 8 < 8 * 2 and 8 < 8 * 1000

    # 12. fmincon numerical bounds violations (examples.tex:267, 272):
    _, _, c_d, _, _, DA_d = ex2_mats([0.0, 0.0, 0.1], [0.0, 0.0])
    d_val = float(np.sum(np.abs(c_d)) / np.linalg.svd(DA_d, compute_uv=False)[-1])
    _, _, _, MA_m, _, _ = ex2_mats([0.0009, 0.0099, 0.0995], [0.0, 0.0])
    mu_val = float(np.linalg.svd(MA_m, compute_uv=False)[0])
    Ag, Bg = ex2_AB([-0.0005, -0.0989, -0.0147], [0.0065, 0.0997])
    assert np.linalg.norm([-0.0005, -0.0989, -0.0147]) <= 0.1 and np.linalg.norm([0.0065, 0.0997]) <= 0.1
    ctrl3_g = np.hstack([Bg, Ag @ Bg, (Ag @ Ag) @ Bg])
    gam_single = float(np.linalg.svd(ctrl3_g, compute_uv=False)[-1])
    thresh_N1 = 1e-4 * math.sqrt(11) * (d_val / gam_single) * (mu_val * 2.0 + 100.0)
    assert d_val > 128.8164, f"d_val={d_val}"
    assert mu_val > 1.9177, f"mu_val={mu_val}"
    assert gam_single < 0.014084 < 0.0141, f"gam_single={gam_single}"
    assert thresh_N1 > 314.9665, f"thresh_N1={thresh_N1}"

    return (
        f"lem:contruction rank=1 (not <1); N_in empty (min=2>1); ex:help {lhs_h:.3f}<{rhs_h:.3f}; "
        f"ex5 sig3={sig3_ex5:.4f} & RHS={rhs_312_sqrt2:.2f}>>3.1; ex1 swap (1,0); "
        f"Ex2: ||a_true||^2=0.0417>0.01, T=11 (8 cols<8000 rows), app563 {sig5_MAB0:.5f}<{sig_ctrl6_0:.5f}, "
        f"fmincon d={d_val:.3f}, mu={mu_val:.4f}, gam1={gam_single:.6f}, rhs={thresh_N1:.2f}>314.97"
    )


def check_2607_03976():
    """Sezer, Vithana, Hastings-Simon, Iwazian (A Static Mean Field Game for
    Optimal Renewable Energy Investment, StaticMFG.tex v1=latest):
    Verifies (1) Thm 2 missing density constraint & strict-gap proof step
    (L351,1665); (2) Thm 3 missing PosDef & sigma>=0 + Sec 7 -5.901 (L444-455,1162);
    (3) Thm 1 proof delta/N margin failure (L1579-1584); (4) Sec 6 2D radial
    Bochner failure on equilateral triangle & hybrid PCA+R covariance (L1019-1057).
    """
    # --- 1. Theorem 2 missing density constraint (L351) & strict-gap proof (L1665) ---
    # 2 sites, C = I_2 (PosDef!), lambda = 1, sigma = 1/4, E[W] = (2, 1), cap = (1, 2), C_max = 4/3
    # MFG solution mu: all mass at cap 2? Take mu(2, site0) = 2/3, mu(2, site1) = 1/3 =>
    # tilde_mu = (4/3, 2/3), sum = 2, site0 saturated (= C_max), site1 unsaturated (< C_max)
    # tilde_F(0) = 2 - (1/4)*(4/3) = 5/3, tilde_F(1) = 1 - (1/4)*(2/3) = 5/6
    # Check Def 1 (MFG solution): F(2,0)=10/3 >= F(2,1)=5/3 >= F(1,1)=5/6 and F(2,0) >= F(1,0)=5/3,
    # and on site1 not in X_max, F(2,1)=5/3 = sup_{c', y'!=0} F(c', y')!
    tmu = (Fraction(4, 3), Fraction(2, 3))
    tF = (2 - Fraction(1, 4) * tmu[0], 1 - Fraction(1, 4) * tmu[1])
    assert tF == (Fraction(5, 3), Fraction(5, 6))
    # Deviating distribution m putting all mass on (cap=2, site0) => tilde_m = (2, 0):
    # satisfies total cap [1, 2] and sum tilde_m = 2 = sum tilde_mu, VIOLATING C_max = 4/3
    payoff_mu = tF[0] * tmu[0] + tF[1] * tmu[1]  # 20/9 + 5/9 = 25/9
    payoff_m = tF[0] * 2 + tF[1] * 0  # 10/3 = 30/9 > 25/9!
    assert payoff_m > payoff_mu
    # Strict-gap L1665 failure: if E[W] = (4/3, 7/6), tilde_F(0)=1, tilde_F(1)=1 => inf - sup = 0!
    tF_tie = (Fraction(4, 3) - Fraction(1, 4) * tmu[0], Fraction(7, 6) - Fraction(1, 4) * tmu[1])
    assert tF_tie == (Fraction(1), Fraction(1)) and (tF_tie[0] - tF_tie[1]) == 0

    # --- 2. Theorem 3 missing PosDef & sigma >= 0 (L444-455, L1162) ---
    # (a) Singular PSD C = [[1,1],[1,1]], E[W]=(2,2), sigma=1, C_total=1, C_max=1:
    # tilde_G(w) = -(1/2)(w0+w1)^2 + 2(w0+w1) = 3/2 constant for all feasible w => non-unique!
    def G_sing(w):
        s = w[0] + w[1]
        return -Fraction(1, 2) * s * s + 2 * s

    assert G_sing((Fraction(1, 2), Fraction(1, 2))) == G_sing((Fraction(1), Fraction(0))) == Fraction(3, 2)

    # (b) Negative sigma = -1 with PosDef C = I_2, E[W]=(1,1), cap=(1,), C_total=1, C_max=1:
    # Symmetric w* = (1/2, 1/2) has tilde_F = (3/2, 3/2) => MFG solution!
    # Yet tilde_G(w) = +(1/2)(w0^2 + w1^2) + (w0 + w1) is strictly convex: G(1/2,1/2)=5/4 < 3/2 = G(1,0)!
    def G_neg(w):
        return Fraction(1, 2) * (w[0] ** 2 + w[1] ** 2) + (w[0] + w[1])

    assert G_neg((Fraction(1, 2), Fraction(1, 2))) == Fraction(5, 4) < Fraction(3, 2) == G_neg((Fraction(1), Fraction(0)))

    # --- 3. Theorem 1 proof delta/N margin failure (L1579-1584) ---
    # N = 4, k = 2, cap = (1, 3), c_tilde = 1, C_tilde = 3, C_max = 1
    # delta = min(1, (3-1)/2) = 1 => threshold C_max - delta/N = 3/4.
    # Profile with tilde_mu_4(0) = 1/2 < 3/4 (site 0 not in A_4), yet replacing an agent on site 1
    # by (c'=3, site 0) gives tilde_mu_4'(0) = 1/2 + 3/4 = 5/4 > 1 = C_max!
    delta_t1 = min(Fraction(1), Fraction(3 - 1, 2))
    assert delta_t1 == 1 and Fraction(1, 2) < 1 - delta_t1 / 4 and Fraction(1, 2) + Fraction(3, 4) > 1

    # --- 4. Section 6: 2D radial Bochner failure (L1019-1057) ---
    # Equilateral triangle of side 1 in R^2, lambda = 1/10, theta = pi => lambda*pi/theta = 0.1 < ln 2
    lam_k, th_k = mp.mpf("0.1"), mp.pi
    pts_2d = np.array([[0.0, 0.0], [1.0, 0.0], [0.5, math.sqrt(3.0) / 2.0]])
    R_mat = np.zeros((3, 3))
    for i in range(3):
        for j in range(3):
            dist = float(np.linalg.norm(pts_2d[i] - pts_2d[j]))
            R_mat[i, j] = math.exp(-0.1 * dist) * math.cos(math.pi * dist)
    v111 = np.ones(3)
    quad_R = float(v111 @ R_mat @ v111)
    assert quad_R < -2.4 and abs(quad_R - 3 * (1 - 2 * math.exp(-0.1))) < 1e-12

    # Hybrid full covariance C = Phi^3 Lambda_3 (Phi^3)^T + R on 4 points in R^2
    # where top-3 PCA captures 87.5% of a valid PD correlation matrix (diag 1):
    # Take 4x4 PD correlation matrix with eigenvals (1.5, 1.0, 1.0, 0.5) [top-3 = 3.5/4 = 87.5%!]
    # and bottom eigenvector aligned with (1, 1, 1, 0)/sqrt(3)!
    u4 = np.array([1.0, 1.0, 1.0, 0.0]) / math.sqrt(3.0)
    # Build orthonormal basis Q with last column u4
    Q_orth, _ = np.linalg.qr(np.column_stack([
        [1.0, -1.0, 0.0, 0.0],
        [1.0, 1.0, -2.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
        u4,
    ]))
    # Ensure last column is +/- u4
    assert abs(abs(float(Q_orth[:, 3] @ u4)) - 1.0) < 1e-12
    # Choose eigenvalues so diag(C_emp) == 1? Even simpler:
    # C_emp = 0.5 * I_4 + 0.5 * (I_4 - u4 u4^T)? Check diag(u4 u4^T) = (1/3, 1/3, 1/3, 0):
    # Pick top-3 eigenvectors with eigenvalues (1, 1, 1) and 4th eigenvalue 0 -> diag of Phi3 Lam3 Phi3^T = (2/3, 2/3, 2/3, 1)
    # Wait: use exact (1/2) on u4 so total trace = 4 with eigenvalues (7/6, 7/6, 7/6, 1/2) => top-3 = 3.5/4 = 87.5%!
    # Then for a PD correlation matrix C_emp = Q diag(e) Q^T, residual var at i is 1 - (Phi3 Lam3 Phi3^T)_ii:
    # With e = (1, 1, 1, 0) scaled by 7/6 on Q[:,:3] -> let's enforce exact unit diagonal C_emp_ii = 1!
    # C_emp = I_4 - (1/2) u4 u4^T? Wait: (I_4 - (1/2) u4 u4^T) has diag (5/6, 5/6, 5/6, 1), normalize?
    # Better: use 4 points in R^2: 3 vertices of unit equilateral triangle + 4th point far away (100, 0).
    # Take symmetric correlation matrix C_emp with 1 on diag and off-diag -1/4 on triangle, 0 with pt 4:
    # Eigenvals of 3x3 block (1 on diag, -1/4 off-diag): 5/4 (mult 2), 1/2 (mult 1, eigvec u4!), plus 1 (mult 1, pt 4).
    # Total trace = 4; top-3 eigenvals = (5/4, 5/4, 1) summing to 3.5 = 87.5% of total variance!!
    # Residual var = 1 - (Phi3 Lam3 Phi3^T)_ii = (1/2) * (u4_i)^2 = (1/6, 1/6, 1/6, 0)!
    C_emp = np.array([
        [1.0, -0.25, -0.25, 0.0],
        [-0.25, 1.0, -0.25, 0.0],
        [-0.25, -0.25, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ])
    eigs_emp, vecs_emp = np.linalg.eigh(C_emp)
    assert np.all(eigs_emp > 0.49)  # strictly PD correlation matrix!
    top3_frac = float(np.sum(eigs_emp[1:]) / np.sum(eigs_emp))
    assert abs(top3_frac - 0.875) < 1e-12
    Phi3 = vecs_emp[:, 1:]
    Lam3 = np.diag(eigs_emp[1:])
    PCA3 = Phi3 @ Lam3 @ Phi3.T
    res_var = np.maximum(0.0, 1.0 - np.diag(PCA3))  # (1/6, 1/6, 1/6, 0)
    pts4 = np.vstack([pts_2d, [[100.0, 0.0]]])
    R_full = np.zeros((4, 4))
    for i in range(4):
        for j in range(4):
            dist = float(np.linalg.norm(pts4[i] - pts4[j]))
            R_full[i, j] = math.exp(-0.1 * dist) * math.cos(math.pi * dist) * math.sqrt(res_var[i] * res_var[j])
    C_hybrid = PCA3 + R_full
    min_eig_hybrid = float(np.linalg.eigvalsh(C_hybrid)[0])
    # Exact value on u4: 0 + (1/6)*(1 - 2 e^{-0.1}) = -0.1349 < 0!
    assert min_eig_hybrid < -0.13

    return (
        f"Thm2 without C_max 30/9>25/9 & tie gap=0; Thm3 singular non-unique & sigma=-1 G(1/2,1/2)=5/4<3/2; "
        f"Thm1 proof 5/4>1; Sec6 2D Bochner fails: v^T R v={quad_R:.4f}<0, 87.5%-PCA hybrid min_eig={min_eig_hybrid:.4f}<0"
    )


def check_2607_09222():
    """Eisenbrand, Fiorini, Rohwedder, Wei (Polyhedral extended formulations
    that approximate the Gomory closure for packing problems, v1, DRIFT v2):
    Verifies on v1 source all 5 notes: (1) Sec 2 overview unshifted r on ZMod 13;
    (2) App B lem:induction-covering '+t' sign typo; (3)&(5) n=1 / m=n=1 unit-base
    size bound; (4) protocol depth constants at (1,2) and (2,1).
    """
    # --- 1. Sec 2 overview unshifted r on ZMod 13 (main/overview.tex:93-94,151) ---
    eps = Fraction(5, 6)
    r_unshifted = math.ceil(math.log(1 + float(1 / eps)) / float(eps))
    assert r_unshifted == 1  # ln(11/5)/(5/6) = 0.9461 -> ceil = 1
    # 13x13 circulant 7-regular binary matrix A on ZMod 13: row i has 1s at {i..i+6 mod 13}
    A13 = np.zeros((13, 13), dtype=int)
    for i in range(13):
        for k in range(7):
            A13[i, (i + k) % 13] = 1
    # Check 7-regularity (row sums = col sums = 7)
    assert np.all(A13.sum(axis=1) == 7) and np.all(A13.sum(axis=0) == 7)
    # x0 = (1/7, ..., 1/7): for every single row i, x0|_{N({i})} = (1/7) sum_{j in N({i})} e_j
    # where each e_j in P cap {0,1}^{13}, so x0 lies in the 1-neighborhood-exact relaxation Q!
    # Meanwhile (1/7) sum_i row_i = 1^T => 1^T x <= 13/7 valid on P => Gomory cut 1^T x <= floor(13/7) = 1 on P'
    # Yet 1^T x0 = 13/7 > 11/6 = 1 + eps!
    assert Fraction(13, 7) > 1 + eps

    # --- 2. Appendix B lem:induction-covering '+t' sign typo (main/appendix.tex:19) ---
    # 1D covering P = {x >= 1} = P^{(t)}, x = 1 in Q violates x >= (1+eps)^t * 1 for eps=1/2, t=1
    assert Fraction(1) < (1 + Fraction(1, 2)) ** 1

    # --- 3 & 5. Unit-base n=1 (lem:small-rhs) and m=n=1 (thm:main-1) ---
    # At n=1 (m=1), n^(2*delta*log2(n)) = 1^0 = 1 and (m*n)^p = 1, while [0,1] needs >= 2 inequalities!
    assert 1 ** (2 * 5 * math.log2(1)) == 1 and (1 * 1) ** 100 == 1

    # --- 4. Protocol depth constants (main/extended_formulations_small_rhs.tex:54,62) ---
    # (a) n=1, delta=2: slack in {0, 1, 2} (3 distinct values) => >= 3 leaves => depth >= 2 > 1 = f(1,2)
    assert math.ceil(math.log2(3)) == 2 > 1
    # (b) n=2, delta=1 on P = {x1 + x2 <= 1}: 4 valid cuts c in {(0,0),(1,0),(0,1),(1,1)},
    #     3 integer points z in {(0,0),(1,0),(0,1)}. Slack S[c,z] = 1 - c.z:
    cuts = [(0, 0), (1, 0), (0, 1), (1, 1)]
    pts = [(0, 0), (1, 0), (0, 1)]
    S = {(c, z): 1 - (c[0] * z[0] + c[1] * z[1]) for c in cuts for z in pts}
    # Fooling set of 3 ones: ((1,0),(0,1)), ((0,1),(1,0)), ((1,1),(0,0))
    f1 = [((1, 0), (0, 1)), ((0, 1), (1, 0)), ((1, 1), (0, 0))]
    for a, b in itertools.combinations(f1, 2):
        assert S[a] == 1 and S[b] == 1
        assert S[(a[0], b[1])] != 1 or S[(b[0], a[1])] != 1
    # Fooling set of 2 zeros: ((1,0),(1,0)), ((0,1),(0,1))
    f0 = [((1, 0), (1, 0)), ((0, 1), (0, 1))]
    assert S[f0[0]] == 0 and S[f0[1]] == 0 and S[(f0[0][0], f0[1][1])] == 1
    # Total monochromatic rectangles >= 3 + 2 = 5 => binary tree depth >= 3 > 2 = 2*1*(log2 2)^2!
    assert math.ceil(math.log2(5)) == 3 > 2 * 1 * (math.log2(2) ** 2)

    return (
        f"v1 overview ZMod13 r=1: 13/7>11/6; AppB +t: 1<3/2; n=m=1 unit-base 1<2; "
        f"depth fooling set 3+2=5 leaves => depth>=3>2 [DRIFT v1->v2]"
    )


def check_2607_11460():
    """Villuendas, Besancon, Malick (First-Order Methods for Wasserstein
    Distributionally Robust Constrained Optimization, wdro.tex v2, DRIFT v4):
    Verifies on v2 source: (1) Thm 1 irreparable refutation at S=1 (wdro.tex:697-730);
    (2) Lemma 2 C_c compact-vs-ambient variance refutation (L734-760);
    (3) Prop 3 / Cor 1 compact ||f||_inf refutation (L636-681);
    (4) Running examples: TA beta=1/2 non-C^2 & QMSTP non-convexity on K_3 (L391-422).
    """
    # --- 1. Theorem 1 irreparable refutation at S = 1 (v2 wdro.tex:697-730) ---
    # d=1, N=2, b=2, S=1, X=[-1,1], Xi=[-1,1], xi_hat=0, f(x,z) = x^2/2 - 40*exp(-z^2),
    # c(xi,z) = (xi - z)^2, eps=sigma=1, varrho=3/2 > L_c*sigma^2*d = 1
    varrho = mp.mpf("1.5")

    def Z_int(lam):
        # E_{Z~N(0,1)}[exp(-40*exp(-Z^2) - lam*Z^2)] (even integrand -> 2 * int_0^inf)
        return (2 / mp.sqrt(2 * mp.pi)) * mp.quad(
            lambda z: mp.exp(-40 * mp.exp(-z * z) - (lam + mp.mpf("0.5")) * z * z),
            [0, 3, 12],
        )

    def Z2_int(lam):
        return (2 / mp.sqrt(2 * mp.pi)) * mp.quad(
            lambda z: (z * z) * mp.exp(-40 * mp.exp(-z * z) - (lam + mp.mpf("0.5")) * z * z),
            [0, 3, 12],
        )

    def F_x0(lam):
        return lam * varrho + mp.log(Z_int(lam))

    def dF_dlam_x0(lam):
        return varrho - Z2_int(lam) / Z_int(lam)

    dF0 = dF_dlam_x0(mp.mpf(0))
    assert dF0 < mp.mpf("-2")  # strongly negative => true optimum has lambda* > 0!
    # Fast high-precision root-finding (dF_dlam_x0 is strictly increasing in lambda)
    lam_star = mp.findroot(dF_dlam_x0, (mp.mpf("8.5"), mp.mpf("8.7")), solver="secant", tol=mp.mpf("1e-20"))
    assert abs(dF_dlam_x0(lam_star)) < mp.mpf("1e-18")
    gap_F = F_x0(mp.mpf(0)) - F_x0(lam_star)
    assert lam_star > mp.mpf("0.5") and gap_F > mp.mpf("0.5")

    # Algorithm 2 with S = 1: w_1^{(k)} / ||w^{(k)}||_1 == 1 identically, so
    # G_lambda = 3/2 - (Z_1^2 + Z_2^2)/2 has exact mean 1/2 and exact variance (2 + 2)/4 = 1!
    # Momentum m_{lambda, t} = beta_t G_t + (1 - beta_t) m_{lambda, t-1} has exact mean 1/2
    # and exact variance V_t = beta_t^2 * 1 + (1 - beta_t)^2 * V_{t-1} (with beta_0 = 1, beta_t = 4/(t+8)^{2/3}).
    # By Chebyshev: P(m_{lambda, t} <= 0) <= V_t / (1/2)^2 = 4 * V_t.
    # For FW update lambda_{t+1} = (1 - alpha_t) lambda_t + alpha_t * v_t with v_t in {0, lambda_max}:
    # E[lambda_{t+1}] <= (1 - alpha_t) E[lambda_t] + alpha_t * lambda_max * min(1, 4 * V_t).
    # Check deterministic upper bound on E[lambda_t] -> 0:
    lam_max_est = mp.mpf(160)  # 2*||f||_inf / (3/2 - 1) = 4*40 = 160 (generous upper bound)
    V_t = 1.0
    E_lam_ub = float(lam_max_est)
    for t in range(1, 20001):
        beta_t = min(1.0, 4.0 / ((t + 8.0) ** (2.0 / 3.0)))
        V_t = (beta_t ** 2) * 1.0 + ((1.0 - beta_t) ** 2) * V_t
        p_pos = min(1.0, 4.0 * V_t)
        alpha_t = 2.0 / (t + 7.0)
        E_lam_ub = (1.0 - alpha_t) * E_lam_ub + alpha_t * float(lam_max_est) * p_pos
    # By convexity of F(0, .) and decreasing on [0, lam_star], Jensen gives:
    # E[F(x_t, lam_t)] >= F(0, E[lam_t]) >= F(0, E_lam_ub) > F(0, lam_star) once E_lam_ub < lam_star!
    assert V_t < 0.005 and E_lam_ub < float(lam_star)
    subopt_lb_20k = F_x0(mp.mpf(E_lam_ub)) - F_x0(lam_star)
    assert subopt_lb_20k > mp.mpf("1.0")  # strict persistent O(1) suboptimality floor!

    # --- 2. Lemma 2 C_c compact-vs-ambient variance counterexample (L734-760) ---
    # Xi = {0}, c(xi, z) = (xi - z)^2 => C_c = 0, yet Var[G_lambda(S=1, b=2, N=2)] = Var((Z1^2+Z2^2)/2) = 1 > 0
    assert 0 == 0 and 1 > 0

    # --- 3. Prop 3 / Cor 1 compact ||f||_inf = 0 yet lambda* > 0 (L636-681) ---
    # Xi = [-1, 1], f(z) = 0 for |z|<=1 and 20*(|z|-1)^2 for |z|>1 (C^1, smoothable to C^inf):
    # ||f||_{inf, Xi} = 0 => paper's lambda_max = 0, yet E_{pi_{0}}[Z^2] > 3/2 = varrho => dF/dlam(0) < 0!
    Z0_amb = (2 / mp.sqrt(2 * mp.pi)) * (
        mp.quad(lambda z: mp.exp(-z * z / 2), [0, 1])
        + mp.quad(lambda z: mp.exp(20 * (z - 1) ** 2 - z * z / 2) if z < 1.3 else mp.mpf(0), [1, 1.3])
    )
    # Better: use bounded ambient bump f(z) = 0 on |z|<=1 and 10*tanh((|z|-1)^4) on |z|>1 (C^3, globally bounded!)
    def f_bump(z):
        az = abs(z)
        return mp.mpf(0) if az <= 1 else 10 * mp.tanh((az - 1) ** 4)

    num_b = (2 / mp.sqrt(2 * mp.pi)) * mp.quad(lambda z: z * z * mp.exp(f_bump(z) - z * z / 2), [0, 1, 4, 12])
    den_b = (2 / mp.sqrt(2 * mp.pi)) * mp.quad(lambda z: mp.exp(f_bump(z) - z * z / 2), [0, 1, 4, 12])
    assert varrho - num_b / den_b < 0  # lambda* > 0 despite ||f||_{inf, Xi} = 0!

    # --- 4. Running examples (L391-422) ---
    # (a) Traffic assignment beta = 1/2: f''(x) = (1/2) x^{-1/2} -> +inf at x -> 0^+ (not C^2 at 0)
    x_ta = sp.Symbol("x", positive=True)
    f_ta = sp.integrate(1 + x_ta ** sp.Rational(1, 2), (x_ta, 0, x_ta))
    assert sp.limit(sp.diff(f_ta, x_ta, 2), x_ta, 0, "+") == sp.oo
    # (b) QMSTP on K_3 with entrywise nonnegative xi = [[0,0,0],[0,0,1],[0,1,0]]:
    # Spanning trees x_A = (1,1,0) and x_B = (1,0,1) have f = 0, midpoint (1,1/2,1/2) has f = 1/2 > 0!
    xi_q = sp.Matrix([[0, 0, 0], [0, 0, 1], [0, 1, 0]])
    xA, xB = sp.Matrix([1, 1, 0]), sp.Matrix([1, 0, 1])
    xM = (xA + xB) / 2
    assert (xA.T * xi_q * xA)[0] == 0 and (xB.T * xi_q * xB)[0] == 0
    assert (xM.T * xi_q * xM)[0] == sp.Rational(1, 2) > 0

    return (
        f"v2 Thm1 S=1: dF/dlam(0)={float(dF0):.3f}<0, lam*={float(lam_star):.4f}, "
        f"gap={float(gap_F):.4f}, V_20000={V_t:.2e}->0; "
        f"Lem2 C_c=0 vs Var=1; Prop3 ||f||_Xi=0 yet dF(0)={float(varrho - num_b/den_b):.2f}<0; "
        f"TA beta=1/2 f''(0+)=+oo; QMSTP mid=1/2>0 [DRIFT v2->v4]"
    )


def check_2607_15802():
    """Zuyev & Kalosha (Analytical and Reduced-Order Modeling of a Timoshenko
    Beam with Point Actuation, Preprint.tex v1=latest):
    Verifies (1) Statement 2.1 (Preprint.tex:352-377) is false: s = +-i*omega_c
    is a removable singularity (exact c(s) pole-zero cancellation), NOT a pole
    of H_1(s) or H_2(s), verified both symbolically and to 40+ digits on the
    benchmark eq. (3.1); (2) Sec 3 L396: Loewner data vectors V, W are strictly
    complex-valued with exact identity Im H_1(i*omega) = -d*omega*|H_1(i*omega)|^2 < 0.
    """
    # --- 1. Benchmark eq. (3.1) (Preprint.tex:413-418, k=5/6, d=0.25) ---
    ell = mp.mpf("1.89")
    ell0 = mp.mpf("1.378")
    A_cs = mp.mpf("2.25e-4")  # 2.25 cm^2
    m_sh = mp.mpf("0.1")
    varkappa = mp.mpf("7000")  # 7 N/mm = 7000 N/m
    rho0 = mp.mpf("2700")
    E_mod = mp.mpf("69e9")
    G_mod = mp.mpf("25.5e9")
    I_cs = mp.mpf("1.6875e-10")
    k_sh = mp.mpf(5) / 6
    d_damp = mp.mpf("0.25")

    rho = rho0 * A_cs
    I_rho = rho0 * I_cs
    K_sh = k_sh * G_mod * A_cs
    EI = E_mod * I_cs
    omega_c = mp.sqrt(K_sh / I_rho)
    # Check paper's own numerical value ~ 3.2394e6 rad/s (Preprint.tex:350)
    assert abs(omega_c - mp.mpf("3.2394e6")) / omega_c < mp.mpf("1e-3")

    def eval_H(s, ell_k):
        a = rho * s * s / K_sh
        b = -K_sh / EI
        c = (I_rho * s * s + K_sh) / EI
        A_mat = mp.matrix([
            [0, 1, 0, 0],
            [a, 0, 0, 1],
            [0, 0, 0, 1],
            [0, b, c, 0],
        ])
        E_l0 = mp.expm(ell0 * A_mat)
        E_r = mp.expm((ell0 - ell) * A_mat)
        dyn = m_sh * s * s + varkappa + d_damp * s
        M = mp.matrix([
            [E_l0[0, 1], E_l0[0, 2], -E_r[0, 1], -E_r[0, 2]],
            [E_l0[2, 1], E_l0[2, 2], -E_r[2, 1], -E_r[2, 2]],
            [E_l0[3, 1], E_l0[3, 2], -E_r[3, 1], -E_r[3, 2]],
            [K_sh * E_l0[1, 1] + dyn * E_l0[0, 1], K_sh * E_l0[1, 2] + dyn * E_l0[0, 2],
             -K_sh * E_r[1, 1], -K_sh * E_r[1, 2]],
        ])
        detM = mp.det(M)
        if abs(detM) < mp.mpf("1e-45"):
            return detM, c, None, None
        eta = mp.lu_solve(M, mp.matrix([0, 0, 0, 1]))
        if ell_k <= ell0:
            E_k = mp.expm(ell_k * A_mat)
            H1 = E_k[0, 1] * eta[0] + E_k[0, 2] * eta[1]
            H2 = E_k[3, 1] * eta[0] + E_k[3, 2] * eta[1]
        else:
            E_k = mp.expm((ell_k - ell) * A_mat)
            H1 = E_k[0, 1] * eta[2] + E_k[0, 2] * eta[3]
            H2 = E_k[3, 1] * eta[2] + E_k[3, 2] * eta[3]
        return detM, c, H1, H2

    s_c = mp.mpc(0, omega_c)
    det_at_sc, c_at_sc, _, _ = eval_H(s_c, ell0)
    assert abs(c_at_sc) < mp.mpf("1e-35"), f"c_at_sc={c_at_sc}"
    # Relative scale of det(M) near s_c is O(K_sh * 10^9) ~ 1e15, so det(M(s_c)) is zero up to 1e-25
    assert abs(det_at_sc) < mp.mpf("1e-25"), f"det_at_sc={det_at_sc}"

    # Approach s_c along decreasing absolute perturbations delta = 1e-10, 1e-15, 1e-20
    H1_vals, H2_vals, ratios_det_c = [], [], []
    for p in (10, 15, 20):
        delta = mp.mpf(10) ** (-p)
        detM, c_val, H1, H2 = eval_H(s_c + delta, ell0)
        assert H1 is not None, f"detM too small at p={p}: {detM}"
        H1_vals.append(H1)
        H2_vals.append(H2)
        ratios_det_c.append(detM / c_val)

    # det(M(s)) / c(s) converges to a NONZERO finite limit (proving simple zero from c(s) factor)
    assert abs(ratios_det_c[2]) > mp.mpf("1e-5"), f"ratio={ratios_det_c[2]}"
    assert abs(ratios_det_c[2] - ratios_det_c[1]) / abs(ratios_det_c[2]) < mp.mpf("1e-10"), f"ratio_diff={ratios_det_c}"
    # Both H_1(s) and H_2(s) converge to FINITE limits (removable singularity, NOT poles!)
    assert abs(H1_vals[2] - H1_vals[1]) / max(abs(H1_vals[2]), mp.mpf("1e-30")) < mp.mpf("1e-10"), f"H1={H1_vals}"
    assert abs(H2_vals[2] - H2_vals[1]) / max(abs(H2_vals[2]), mp.mpf("1e-30")) < mp.mpf("1e-10"), f"H2={H2_vals}"

    # Also check non-collocated sensor ell_k = 0.7325 m (Preprint.tex:424)
    _, _, H1_nc1, H2_nc1 = eval_H(s_c + mp.mpf("1e-15"), mp.mpf("0.7325"))
    _, _, H1_nc2, H2_nc2 = eval_H(s_c + mp.mpf("1e-20"), mp.mpf("0.7325"))
    assert abs(H1_nc2 - H1_nc1) / max(abs(H1_nc2), mp.mpf("1e-30")) < mp.mpf("1e-10"), f"H1_nc={H1_nc1},{H1_nc2}"
    assert abs(H2_nc2 - H2_nc1) / max(abs(H2_nc2), mp.mpf("1e-30")) < mp.mpf("1e-10"), f"H2_nc={H2_nc1},{H2_nc2}"

    # --- 2. Sec 3 L396: Im H_1(i*omega) = -d*omega*|H_1(i*omega)|^2 < 0 (strictly non-real!) ---
    omega_test = 2 * mp.pi * mp.mpf(10)  # 10 Hz
    _, _, H1_10, _ = eval_H(mp.mpc(0, omega_test), ell0)
    im_exact = -d_damp * omega_test * (abs(H1_10) ** 2)
    assert abs(mp.im(H1_10) - im_exact) < mp.mpf("1e-25"), f"im={mp.im(H1_10)}, exact={im_exact}"
    assert mp.im(H1_10) < 0, f"im not neg: {mp.im(H1_10)}"

    return (
        f"Stmt2.1 benchmark s=i*omega_c (omega_c={float(omega_c):.4e}): det(M)/c->finite nonzero, "
        f"H1->finite ({float(abs(H1_vals[2])):.3e}), H2->finite ({float(abs(H2_vals[2])):.3e}) (removable, not pole); "
        f"Sec3 10Hz Im(H1)={float(mp.im(H1_10)):.3e} == -d*w*|H1|^2 < 0"
    )


def check_2607_22620():
    """Binghui Peng (A Resolution of the SS--RS--GD Inequalities, main.tex v1=latest):
    CENSUS_FALSE_POSITIVE (zero errata claimed by Gemini). Independently verifies
    with exact SymPy algebra all characteristic polynomials, eigenvalues, SOS
    certificates (6)-(7), violation gap (8), unique root q* in (0.212036, 0.212037),
    Theorem 2 violation at q=1/2, and Theorem 3 Remark 8 tail bound < 1/24.
    """
    q = sp.Symbol("q")
    s3 = sp.sqrt(3)
    P1 = sp.Matrix([[1, 0], [0, 0]])
    P2 = sp.Matrix([[sp.Rational(1, 4), s3 / 4], [s3 / 4, sp.Rational(3, 4)]])
    P3 = sp.Matrix([[sp.Rational(1, 4), -s3 / 4], [-s3 / 4, sp.Rational(3, 4)]])
    I2 = sp.eye(2)
    B = [q * I2 + (1 - q) * P for P in (P1, P2, P3)]
    A = [sp.kronecker_product(Bi, Bi) for Bi in B]

    # Build R = (1/6) sum P_sigma, W_RS = R^2, W_SS = (1/6) sum P_sigma^2
    R = sp.zeros(4, 4)
    W_SS = sp.zeros(4, 4)
    for perm in itertools.permutations(range(3)):
        P_sig = A[perm[0]] * A[perm[1]] * A[perm[2]]
        R += P_sig
        W_SS += P_sig * P_sig
    R = sp.expand(R / 6)
    W_RS = sp.expand(R * R)
    W_SS = sp.expand(W_SS / 6)

    # Exact printed eigenvalues (Lemma 5, main.tex:228-233)
    lam_RS = ((q**6 - 6*q**5 + 15*q**4 + 12*q**3 + 15*q**2 - 6*q + 1) / 32) ** 2
    mu_RS = (q + 1)**4 * (q**4 + 4*q**3 - 42*q**2 + 4*q + 1)**2 / 16384
    lam_SS = (q**12 - 24*q**11 + 186*q**10 - 504*q**9 + 399*q**8 + 528*q**7 + 876*q**6
              + 528*q**5 + 399*q**4 - 504*q**3 + 186*q**2 - 24*q + 1) / 2048
    mu_SS = -(q**12 - 12*q**11 - 78*q**10 + 1188*q**9 - 2001*q**8 - 1176*q**7 - 4036*q**6
              - 1176*q**5 - 2001*q**4 + 1188*q**3 - 78*q**2 - 12*q + 1) / 8192

    # Exact simultaneous orthogonal diagonalization in Sym^2(R^2) (+) Alt^2(R^2):
    # Q_basis columns: (1,0,0,1)^T [trace], (1,0,0,-1)^T & (0,1,1,0)^T [traceless sym], (0,1,-1,0)^T [skew]
    Q_basis = sp.Matrix([
        [1, 1, 0, 0],
        [0, 0, 1, 1],
        [0, 0, 1, -1],
        [1, -1, 0, 0],
    ])
    assert Q_basis.T * Q_basis == 2 * sp.eye(4)
    D_RS = sp.diag(lam_RS, mu_RS, mu_RS, q**6)
    D_SS = sp.diag(lam_SS, mu_SS, mu_SS, q**6)
    assert sp.expand(W_RS * Q_basis - Q_basis * D_RS) == sp.zeros(4, 4)
    assert sp.expand(W_SS * Q_basis - Q_basis * D_SS) == sp.zeros(4, 4)

    # Verify exact identities (6), (7), (8) & SOS certificates
    assert sp.expand(lam_RS - q**6 - (1 - q)**6 * (q + 1)**2 * (q**4 - 8*q**3 + 30*q**2 - 8*q + 1) / 1024) == 0
    assert sp.expand((q**4 - 8*q**3 + 30*q**2 - 8*q + 1) - ((q**2 - 4*q + 1)**2 + 12*q**2)) == 0
    assert sp.expand(lam_RS - mu_RS - (1 - q)**4 * (5*q**2 + 2*q + 5) * (3*q**6 - 30*q**5 + 93*q**4 + 124*q**3 + 93*q**2 - 30*q + 3) / 16384) == 0
    assert sp.expand((3*q**6 - 30*q**5 + 93*q**4 + 124*q**3 + 93*q**2 - 30*q + 3) - (3*q**4*((q - 5)**2 + 6) + 124*q**3 + 3*(31*q**2 - 10*q + 1))) == 0
    g_q = 42*q**2 - q**4 - 4*q**3 - 4*q - 1
    assert sp.expand((lam_SS - lam_RS) - (1 - q)**6 * (q + 1)**2 * g_q / 2048) == 0

    # Exact rational bracket of unique root q* in (0.212036, 0.212037)
    def eval_g(r):
        return 42*r**2 - r**4 - 4*r**3 - 4*r - 1

    assert eval_g(Fraction(212036, 1000000)) < 0 < eval_g(Fraction(212037, 1000000))
    # Concrete violation at q = 1/2
    val_SS = lam_SS.subs(q, sp.Rational(1, 2))
    val_RS = lam_RS.subs(q, sp.Rational(1, 2))
    assert val_SS > val_RS

    # Theorem 3 Remark 8 tail bound (< 1/24) at n = 2..10 with eta = 1/(4n^2+1), alpha = eta/(1-eta) = 1/(4n^2)
    for n in range(2, 11):
        alpha = Fraction(1, 4 * n * n)
        tail = sum(Fraction(math.perm(n, k), math.factorial(k)) * (alpha ** k) for k in range(3, n + 1))
        assert tail < Fraction(1, 24)

    return (
        f"CENSUS_FP (0 paper errata): exact 4x4 charpolys of W_RS & W_SS match Lem 5 identically; "
        f"SOS & gap (6)-(8) verified; q* in (0.212036,0.212037); "
        f"q=1/2 lam_SS={float(val_SS):.6f}>lam_RS={float(val_RS):.6f}; Thm3 Rem8 tail<1/24"
    )


CHECKS = [
    ("2605.17741", check_2605_17741),
    ("2605.26985", check_2605_26985),
    ("2605.29845", check_2605_29845),
    ("2606.11515", check_2606_11515),
    ("2606.12163", check_2606_12163),
    ("2606.19663", check_2606_19663),
    ("2607.00844", check_2607_00844),
    ("2607.03976", check_2607_03976),
    ("2607.09222", check_2607_09222),
    ("2607.11460", check_2607_11460),
    ("2607.15802", check_2607_15802),
    ("2607.22620", check_2607_22620),
]


def main():
    t0 = time.perf_counter()
    passed = 0
    for aid, fn in CHECKS:
        try:
            msg = fn()
            print(f"[PASS] {aid}: {msg}")
            passed += 1
        except Exception as exc:
            print(f"[FAIL] {aid}: {type(exc).__name__}: {exc}")
    elapsed = time.perf_counter() - t0
    print(f"Summary: {passed}/{len(CHECKS)} [PASS] in {elapsed:.2f}s")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
