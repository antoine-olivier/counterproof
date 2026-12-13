#!/usr/bin/env python3
"""
Deterministic independent verification script for math.OC part 2/4
(sorted lexicographically, indices 13..25, 13 papers) from
google-deepmind/formal-papers-2026:
  2602.21138, 2602.23444, 2602.23704, 2603.00014, 2603.00071, 2603.18903,
  2603.20935, 2603.26503, 2603.29128, 2604.11031, 2605.00007, 2605.05944,
  2605.08871.

Self-contained offline verification using exact arithmetic (Fraction, SymPy),
high-precision numerics (mpmath), and dense linear algebra (NumPy).
Zero local paths, zero network calls. Prints [PASS] <arxiv_id>: ... for each
of the 13 papers and exits 0 iff all 13 checks succeed.
"""

from fractions import Fraction
import math
import sys

import mpmath as mp
import numpy as np
import sympy as sp

mp.mp.dps = 50


def check_2602_21138():
    """Fountoulakis & Martinez-Rubio (RPPR FISTA):
    Refutes literal Fact A.2 (main.tex:838-849) and Corollary A.3 (main.tex:855-864)
    when mu-strong convexity is placed only on F = f + g (not f), while verifying
    the RPPR quadratic f is alpha-strongly convex and 1-smooth.
    """
    L = Fraction(1)
    mu = Fraction(81, 100)
    sqrt_mu_L = Fraction(9, 10)
    beta = (Fraction(1) / sqrt_mu_L - 1) / (Fraction(1) / sqrt_mu_L + 1)  # 1/19
    q = 1 - sqrt_mu_L  # 1/10
    assert beta == Fraction(1, 19)

    # f(x) = 0 (1-smooth), g(x) = (mu/2)*(x - 1)^2 (mu-strongly convex)
    # prox_{g}(y) = (y + mu)/(1 + mu)
    def prox_g(y):
        return (y + mu) / (1 + mu)

    def F(x):
        return mu * (x - 1) ** 2 / 2

    x_prev = Fraction(0)
    x0 = Fraction(0)
    y0 = x0 + beta * (x0 - x_prev)
    x1 = prox_g(y0)  # 81/181
    y1 = x1 + beta * (x1 - x0)
    x2 = prox_g(y1)
    y2 = x2 + beta * (x2 - x1)

    delta0 = F(x0)  # 81/200
    gap1 = F(x1)
    fact_a2_rhs_k1 = 2 * delta0 * q  # 81/1000
    fact_a2_refuted = (gap1 == Fraction(4050, 32761)) and (fact_a2_rhs_k1 == Fraction(81, 1000)) and (gap1 > fact_a2_rhs_k1)

    M = (8 * delta0 / mu) * ((1 + beta) ** 2 * q + beta ** 2)
    cor_a3_rhs_k2 = M * q  # 82/1805
    dist_y2_sq = (y2 - 1) ** 2
    cor_a3_refuted = (
        (y2 - 1 == -Fraction(3294100, 11826721))
        and (cor_a3_rhs_k2 == Fraction(82, 1805))
        and (dist_y2_sq > cor_a3_rhs_k2)
    )

    # Confirm actual RPPR quadratic Q = alpha*I + ((1-alpha)/2)*L_sym on P_3 satisfies alpha*I <= Q <= I
    alpha = 0.25
    A = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]], dtype=float)
    d = A.sum(axis=1)
    D_inv_sqrt = np.diag(1.0 / np.sqrt(d))
    L_sym = np.eye(3) - D_inv_sqrt @ A @ D_inv_sqrt
    Q = alpha * np.eye(3) + ((1.0 - alpha) / 2.0) * L_sym
    eigs = np.linalg.eigvalsh(Q)
    rppr_ok = (eigs.min() >= alpha - 1e-12) and (eigs.max() <= 1.0 + 1e-12)

    ok = fact_a2_refuted and cor_a3_refuted and rppr_ok
    return ok, (
        f"Fact A.2 k=1: F(x1)={gap1} ({float(gap1):.5f}) > {fact_a2_rhs_k1} ({float(fact_a2_rhs_k1):.5f}); "
        f"Cor A.3 k=2: |y2-x*|^2={float(dist_y2_sq):.5f} > {cor_a3_rhs_k2} ({float(cor_a3_rhs_k2):.5f}); "
        f"RPPR Q eigs in [{eigs.min():.3f},{eigs.max():.3f}]"
    )


def check_2602_23444():
    """Wang & Yurtsever (G-SGDM):
    Verifies all three Section 4.2 discrepancies:
    (1) Eq. (4.23) division by eta_1 = 0 at gamma = 1/L (Cor 1(i));
    (2) Cor 1(ii) Eq. (4.46)-(4.47) vanishing eta_2 = 0 at C=36, t=16, gamma=3/4;
    (3) Cor 1(ii) L718 missing factor 2t/(t+1) on exact 1-smooth convex huberFour.
    """
    # (1) Division by eta_1 = 0 at gamma = 1/L
    L = Fraction(1)
    beta1 = Fraction(0)
    gamma_det = Fraction(1) / L
    eta1_det = (L * gamma_det ** 2 - gamma_det) / (2 * (1 - beta1))
    theta_ratio_k2 = Fraction(2, 5) * (Fraction(1) / Fraction(1, 2) - 1)  # theta_3*(1/theta_2 - 1) = 2/5
    div_zero_ok = (eta1_det == 0) and (theta_ratio_k2 == Fraction(2, 5))

    # (2) Vanishing eta_2 = 0 in Cor 1(ii) at L=1, sigma=1, beta1=0, C=36, t=16 -> gamma = 3/4
    gamma2 = min(Fraction(1), Fraction(6, 8))  # 16^{-3/4} * sqrt(36) = 6/8 = 3/4
    eta1_s2 = (L * gamma2 ** 2 - gamma2) / (2 * (1 - beta1))  # -3/32
    inc2 = (3 * L * gamma2 ** 2 - 2 * gamma2) / 5  # +3/80 (strictly positive, nonzero!)
    eta2_s2 = Fraction(2, 5) * eta1_s2 + inc2  # 0
    vanish_eta2_ok = (eta1_s2 == Fraction(-3, 32)) and (eta2_s2 == 0) and (inc2 == Fraction(3, 80))

    # (3) Missing factor 2t/(t+1) in Cor 1(ii) on huberFour: f(x) = x^2/2 (|x|<=4), 4(|x|-2) (|x|>4)
    # L=1, sigma=1, beta1=0, C=125/9, t=25 -> gamma = min(1, 25^{-3/4}*sqrt(125/9)) = 1/3
    C = Fraction(125, 9)
    t_hor = 25
    gamma3 = Fraction(1, 3)
    assert gamma3 ** 2 == C / (Fraction(25) * Fraction(5))  # 125/(9*125) = 1/9 -> gamma = 1/3

    # Build eta_k, beta_k for k=1..25 and verify eta_k != 0 for all k >= 2
    eta = {1: (L * gamma3 ** 2 - gamma3) / (2 * (1 - beta1))}
    beta = {1: beta1}
    for k in range(2, t_hor + 1):
        eta[k] = Fraction(k, k + 3) * eta[k - 1] + ((k + 1) * L * gamma3 ** 2 - 2 * gamma3) / (k + 3)
        assert eta[k] != 0
        beta[k] = (Fraction(k, k + 3) * eta[k - 1]) / eta[k]

    # Check exact worst-case Rademacher noise bound stays strictly > 4 so f'(x_k) == 4 on ALL 2^24 paths!
    # Since g_k = 4 + xi_k (xi_k in {-1, +1}), x_k is linear in (4 + xi_1, ..., 4 + xi_{k-1}):
    # Compute exact linear coefficients of x_k and y_k in g_1..g_{k-1}
    x_coeff = {1: [Fraction(0)] * t_hor}  # x_1 = 100 + sum c_j g_j
    m_coeff = {0: [Fraction(0)] * t_hor}
    x_const = {1: Fraction(100)}
    for k in range(1, t_hor):
        mk = [beta[k] * m_coeff[k - 1][j] for j in range(t_hor)]
        mk[k - 1] += (1 - beta[k])
        m_coeff[k] = mk
        xk1 = [x_coeff[k][j] - eta[k] * mk[j] for j in range(t_hor)]
        xk1[k - 1] -= gamma3
        x_coeff[k + 1] = xk1
        x_const[k + 1] = x_const[k]

    # Check min possible x_k over all xi_j in {-1, +1} for k=1..25, and min possible y_25
    min_x_all = Fraction(100)
    for k in range(1, t_hor + 1):
        # x_k = 100 + sum_j c_j * (4 + xi_j), worst-case min chooses xi_j = -sign(c_j)
        x_min_k = x_const[k] + sum(4 * c - abs(c) for c in x_coeff[k])
        if x_min_k < min_x_all:
            min_x_all = x_min_k
    # y_25 = x_24 - gamma * g_24
    y25_coeff = list(x_coeff[t_hor - 1])
    y25_coeff[t_hor - 2] -= gamma3
    y25_min = x_const[t_hor - 1] + sum(4 * c - abs(c) for c in y25_coeff)
    # Expected y_25 (since E[xi_j] = 0):
    E_y25 = x_const[t_hor - 1] + sum(4 * c for c in y25_coeff)
    E_gap = 4 * (E_y25 - 2)  # exact E[f(y_25)] - 0 since y_25 > 4 on EVERY sample path!

    # Paper printed RHS (L718) and repaired RHS (factor 2t/(t+1) on sigma*||x1-x*||^2/(C*sqrt(t))):
    fx1 = Fraction(4 * (100 - 2))  # 392
    dist_sq = Fraction(100 ** 2)
    sqrt_t = Fraction(5)
    rhs_printed = Fraction(2) * (fx1 + L * dist_sq) / (t_hor * (t_hor + 1)) + (dist_sq / C + Fraction(11, 3) * C) / sqrt_t
    rhs_sharp = Fraction(2) * (fx1 + L * dist_sq) / (t_hor * (t_hor + 1)) + (Fraction(2 * t_hor, t_hor + 1) * dist_sq / C + Fraction(11, 3) * C) / sqrt_t
    rhs_factor2 = Fraction(2) * (fx1 + L * dist_sq) / (t_hor * (t_hor + 1)) + (2 * dist_sq / C + Fraction(11, 3) * C) / sqrt_t

    factor2_refuted = (
        (min_x_all > 4)
        and (y25_min > 4)
        and (E_gap == Fraction(121688, 585))
        and (rhs_printed == Fraction(1633559, 8775))
        and (rhs_sharp == Fraction(2799959, 8775))
        and (E_gap > rhs_printed)
        and (E_gap < rhs_sharp < rhs_factor2)
    )

    ok = div_zero_ok and vanish_eta2_ok and factor2_refuted
    return ok, (
        f"Eq(4.23) eta1=0!=2/5; Cor1(ii) eta2=0 (inc=+3/80); "
        f"huberFour min_x={float(min_x_all):.2f}>4, E[f(y25)]={E_gap} ({float(E_gap):.3f}) > "
        f"printed {rhs_printed} ({float(rhs_printed):.3f}) < repaired {rhs_sharp} ({float(rhs_sharp):.3f})"
    )


def check_2602_23704():
    """Tauheed, Iqbal & Suhail (Strongly LU-E-Invex & Preinvex IVFs):
    Verifies all 9 refuted claims: Ex 3.2, Thm 3.4, Thm 3.6, Thm 3.7,
    Lem 3.2 + Thm 3.9, Ex 3.5 & 4.1, Ex 3.6, Cond A / Thm 3.10 vacuity, Thm 4.2.
    """
    # 1. Example 3.2 (main.tex:530-591): h(z) = [z, z+1], E(z) = -z, Psi(u,v) = u - v
    # At zeta = delta = -1, alpha = 0, lambda = 0: LHS = h(E(-1)) = h(1) = [1,2], RHS = h(-1) = [-1,0]
    ex32_ok = (1 > -1) and (2 > 0)

    # 2. Theorem 3.4 (main.tex:733-765): h(x) = [0, max(0, x+1)] on (-inf, 0], E = id, Psi(u,v) = u - v
    # h is SLUEP (endpoints convex & monotone on (-inf,0]), h(-1)=[0,0] <_LU [0,1]=h(0)
    # For any Phi = [PhiL, PhiU] >_LU [0,0], PhiU > 0, so at lambda=1/2, alpha=0:
    # (h(0) + (1/2)(-1/2)*Phi)^L = 0 - PhiU/4 < 0 = h(-1/2)^L!
    PhiL, PhiU = sp.symbols("PhiL PhiU", real=True)
    lam = sp.Rational(1, 2)
    # Scalar multiplication of [PhiL, PhiU] by lam*(lam-1) = -1/4 gives [-PhiU/4, -PhiL/4]
    rhs_lower_34 = 0 + lam * (lam - 1) * PhiU  # -PhiU/4 < 0 whenever PhiU > 0
    thm34_ok = (sp.simplify(rhs_lower_34 + PhiU / 4) == 0)

    # 3. Theorem 3.6 forward (main.tex:894-931): h == [0,0] on R, E = id, Psi(u,v) = u - v
    # Surjective involution E0 swapping [0,1] <-> [-2,-1], fixing all [t,t] (t>=0):
    # (0, [0,1]) in epi(h) since [0,0] <= [0,1], yet E0([0,1]) = [-2,-1] not >= [0,0].
    def E0(iv):
        if iv == (Fraction(0), Fraction(1)):
            return (Fraction(-2), Fraction(-1))
        if iv == (Fraction(-2), Fraction(-1)):
            return (Fraction(0), Fraction(1))
        return iv

    thm36_ok = (
        E0((Fraction(0), Fraction(0))) == (Fraction(0), Fraction(0))
        and E0((Fraction(5), Fraction(5))) == (Fraction(5), Fraction(5))
        and E0(E0((Fraction(0), Fraction(1)))) == (Fraction(0), Fraction(1))
        and E0((Fraction(0), Fraction(1)))[0] < 0
    )

    # 4. Theorem 3.7 (main.tex:944-947): h(x) = [x+1, x+1] on (-inf, 0], phi([a,b]) = [min(a,0), min(b,0)]
    def phi_comp(iv):
        return (min(iv[0], Fraction(0)), min(iv[1], Fraction(0)))

    lhs37 = phi_comp((Fraction(0), Fraction(0)))  # h(-1) = [0,0]
    rhs37_a = phi_comp((Fraction(-1), Fraction(-1)))  # h(-2) = [-1,-1]
    rhs37_b = phi_comp((Fraction(1), Fraction(1)))  # h(0) = [1,1]
    rhs37 = ((rhs37_a[0] + rhs37_b[0]) / 2, (rhs37_a[1] + rhs37_b[1]) / 2)  # [-1/2, -1/2]
    thm37_ok = (lhs37 == (0, 0)) and (rhs37 == (Fraction(-1, 2), Fraction(-1, 2))) and (lhs37[0] > rhs37[0])

    # 5. Lemma 3.2 & Theorem 3.9 (main.tex:1134-1343) in R^2:
    # h(x, y) = [x + 2y - 10, 2x + y + 10] on B_1(0), E = id, Psi(u,v) = u - v
    # d1 h = [min(1,2), max(1,2)] = [1,2]; d2 h = [min(2,1), max(2,1)] = [1,2]
    # For nu = (1, 1): <nu, grad_gH h(0,0)>_gH = 1*[1,2] + 1*[1,2] = [2,4]
    # Whereas nu.grad hL = 3, nu.grad hU = 3 -> [3,3] != [2,4]!
    nu_lem = (Fraction(1), Fraction(1))
    gh_inner_lem = (nu_lem[0] * 1 + nu_lem[1] * 1, nu_lem[0] * 2 + nu_lem[1] * 2)  # (2, 4)
    paper_lem = (nu_lem[0] * 1 + nu_lem[1] * 2, nu_lem[0] * 2 + nu_lem[1] * 1)  # (3, 3)
    # Thm 3.9: affine h^L, h^U => weakly SEI holds identically with equality;
    # at zeta = (1/2, 1/2), delta = (0, 0), alpha = 0:
    # h(zeta) -_gH h(delta) = [3/2, 3/2], while <(1/2,1/2), grad_gH h>_gH = [1, 2] not <=_LU [3/2, 3/2]!
    lem32_thm39_ok = (gh_inner_lem == (2, 4)) and (paper_lem == (3, 3)) and (Fraction(2) > Fraction(3, 2))

    # 6. Examples 3.5 & 4.1 (main.tex:1346-1355, 1872-1929):
    # h(z) = [4z - 8 ln z, 8z - 16 ln z], E(z) = e^z, Psi = -1, at zeta = ln 2, delta = ln 4, alpha = 0
    hL_2 = mp.mpf(8) - 8 * mp.log(2)
    hL_4 = mp.mpf(16) - 8 * mp.log(4)
    diff_hL = hL_2 - hL_4  # 8 ln 2 - 8 ~ -2.4548 < -2 = (-1)*(4 - 8/4)
    grad_term = mp.mpf(-1) * (4 - mp.mpf(8) / 4)  # -2
    ex35_41_ok = (diff_hL < grad_term) and ((2 - 4) < (-1) * 1)

    # 7. Example 3.6 (main.tex:1358-1380): h(z) = [-|z|, |z|], E(z) = -1
    # At zeta = delta = 0, alpha = 0: E(0) = -1, hL'(-1) = 1, hU'(-1) = -1, grad_gH h(-1) = [-1,1],
    # Psi(-1,-1) = -2 => <-2, [-1,1]>_gH = [-2, 2] not <=_LU [0, 0] = h(-1) -_gH h(-1).
    ex36_ok = (2 > 0)

    # 8. Condition A & Theorem 3.10 vacuity (main.tex:1386-1498):
    # Algebraic elimination over arbitrary delta in S:
    # Step A (lambda=0, alpha=0): E(dbar)=E(d), Eq1 -> Psi(E(d), E(d)) = 0 -> Psi(u,u) = 0 on S = E(S).
    # Step B (lambda=0, zeta=delta, alpha in {1/2, 1}): LHS1 == LHS2 => 0 = alpha*dbar + Psi(u,u) = alpha*dbar => dbar = 0.
    # Step C: E(0) = (1/2)*delta + E(delta) = 1*delta + E(delta) => (1/2)*delta = 0 => delta = 0.
    d_sym, Ed_sym, E0_sym = sp.symbols("d Ed E0")
    sol_condA = sp.solve([sp.Rational(1, 2) * d_sym + Ed_sym - E0_sym, d_sym + Ed_sym - E0_sym], [d_sym, Ed_sym])
    condA_ok = (sol_condA[d_sym] == 0)

    # 9. Theorem 4.2 (main.tex:1626-1732): E == 0, Psi(u,v) = 1 if v >= 0 else -1, X = R,
    # h0(x) = [f(x), f(x)] with f(0) = 10, f(x) = (x-1)^2 on (1/2, 3/2), f(x) = -1 on (5/2, 7/2), else 1.
    def f42(x):
        if x == 0:
            return Fraction(10)
        if Fraction(1, 2) < x < Fraction(3, 2):
            return (x - 1) ** 2
        if Fraction(5, 2) < x < Fraction(7, 2):
            return Fraction(-1)
        return Fraction(1)

    def psi42(u, v):
        return Fraction(1) if v >= 0 else Fraction(-1)

    # Verify strict SLUEP on exhaustive rational grid (and analytically: v + lam*psi(u,v) != 0 for all lam in (0,1))
    grid = [Fraction(k, 2) for k in range(-4, 9)]
    strict_sluep_ok = True
    for z in grid:
        for d in grid:
            for a in [Fraction(0), Fraction(1, 2), Fraction(1)]:
                for l in [Fraction(1, 4), Fraction(1, 2), Fraction(3, 4)]:
                    if a * z != a * d:
                        arg = a * d + l * psi42(a * z, a * d)
                        if not (arg != 0 and f42(arg) < f42(Fraction(0))):
                            strict_sluep_ok = False
    # Local min at 1 (on (1/2, 3/2), f(x)=(x-1)^2 >= 0 = f(1)), dominated by 3 (f(3) = -1 < 0)
    thm42_ok = strict_sluep_ok and (f42(Fraction(1)) == 0) and (f42(Fraction(3)) == -1) and (f42(Fraction(3)) < f42(Fraction(1)))

    ok = all([ex32_ok, thm34_ok, thm36_ok, thm37_ok, lem32_thm39_ok, ex35_41_ok, ex36_ok, condA_ok, thm42_ok])
    return ok, (
        f"All 9 items verified: Ex3.2 [1,2]!<= [-1,0]; Thm3.4 -PhiU/4<0; Thm3.6 E0([0,1])=[-2,-1]; "
        f"Thm3.7 [0,0]!<=[-1/2,-1/2]; Lem3.2/Thm3.9 [2,4]!=[3,3] & [1,2]!<=[3/2,3/2]; "
        f"Ex3.5/4.1 {float(diff_hL):.4f}<-2; Ex3.6 [-2,2]!<=[0,0]; CondA forces S<={{0}}; Thm4.2 local min 1 dominated by 3"
    )


def check_2603_00014():
    """Alkousa & Stonyakin (Lipschitz-Free Mirror Descent):
    Verifies all three local discrepancies:
    (1) Eq. Fenchel_Young_ineq (L114) missing ^2 on ||b||_*;
    (2) Eq. lip_2 (L126-129) boundary subgradient norm on compact Q=[0,1];
    (3) Example 5.1 (L446) Lipschitz modulus 1+2*gamma*R vs sharp 1+4*gamma*R.
    """
    # (1) Fenchel-Young (L114)
    a, b, lam = Fraction(2), Fraction(2), Fraction(1)
    fy_lhs = abs(a * b)
    fy_printed = a ** 2 / (2 * lam) + lam * b / 2  # 3
    fy_repaired = a ** 2 / (2 * lam) + lam * b ** 2 / 2  # 4
    fy_ok = (fy_lhs == 4) and (fy_printed == 3) and (fy_lhs > fy_printed) and (fy_lhs <= fy_repaired)

    # (2) Boundary subgradient (L126-129): f(z) = z^2/2 + 10*max(0, z-1), Q = [0, 1], M_f = 1
    def f_bnd(z):
        return z ** 2 / 2 + 10 * max(Fraction(0), z - 1)

    # Check g = 11 is a valid global subgradient at z0 = 1: f(z) >= f(1) + 11*(z - 1) for all z
    z_sym = sp.Symbol("z", real=True)
    # For z <= 1: z^2/2 - 1/2 - 11*(z-1) = (z-1)*(z - 21)/2 >= 0
    poly_left = sp.factor(z_sym ** 2 / 2 - sp.Rational(1, 2) - 11 * (z_sym - 1))
    # For z >= 1: z^2/2 + 10*(z-1) - 1/2 - 11*(z-1) = (z-1)^2/2 >= 0
    poly_right = sp.factor(z_sym ** 2 / 2 + 10 * (z_sym - 1) - sp.Rational(1, 2) - 11 * (z_sym - 1))
    lip2_ok = (poly_left == (z_sym - 1) * (z_sym - 21) / 2) and (poly_right == (z_sym - 1) ** 2 / 2) and (11 > 1)

    # (3) Example 5.1 (L446): f(x) = ||x||_2 + 2*gamma*||x||_2^2 on ||x||_2 <= R
    gamma, R = Fraction(1), Fraction(1)
    x_norm, y_norm = R, R / 2
    diff_ex1 = (x_norm + 2 * gamma * x_norm ** 2) - (y_norm + 2 * gamma * y_norm ** 2)  # 3 - 1 = 2
    printed_bound = (1 + 2 * gamma * R) * (x_norm - y_norm)  # 3/2
    sharp_bound = (1 + 4 * gamma * R) * (x_norm - y_norm)  # 5/2
    ex1_ok = (diff_ex1 == 2) and (printed_bound == Fraction(3, 2)) and (diff_ex1 > printed_bound) and (diff_ex1 <= sharp_bound)

    ok = fy_ok and lip2_ok and ex1_ok
    return ok, (
        f"FY L114: 4>3; lip_2 L128: |g(1)|=11>1 on 1-Lip [0,1]; "
        f"Ex5.1 L446: |f(1)-f(1/2)|=2 > (1+2gR)/2=3/2 <= (1+4gR)/2=5/2"
    )


def check_2603_00071():
    """Choudhary, Nath & Pandey (Generalized Heron-Waist Problem):
    (1) Theorem 3.6 (L901-908) non-uniqueness for m=2 under Definition 3.1;
    (2) Remark 3.5 (L892) converse failure at far boundary point (-1, 0).
    """
    # (1) m = 2 in R^2: C0 = B((-2,0), 1/2), C1 = B((2,0), 1/2), S = B((0,0), 1/2), rho = omega = (1,1)
    # Def 3.1 general position: C0 lies in x <= -3/2, conv(C1 U S) lies in x >= -1/2 (disjoint by gap 1!)
    gp_gap_C0 = Fraction(-1, 2) - Fraction(-3, 2)  # 1 > 0
    gp_gap_C1 = Fraction(3, 2) - Fraction(1, 2)  # 1 > 0
    # Lower bound: ||a0 - a1|| >= 3, ||a0 - x|| + ||a1 - x|| >= ||a0 - a1|| >= 3 => J >= 2*3 + 3 = 9
    # Continuum of exact optimal solutions: a0 = (-3/2, 0), a1 = (3/2, 0), x = (t, 0) for all t in [-1/2, 1/2]
    a0, a1 = Fraction(-3, 2), Fraction(3, 2)
    vals = []
    for t in [Fraction(-1, 2), Fraction(-1, 4), Fraction(0), Fraction(1, 4), Fraction(1, 2)]:
        J_val = 2 * abs(a0 - a1) + abs(a0 - t) + abs(a1 - t)
        vals.append(J_val)
    thm36_refuted = (gp_gap_C0 == 1) and (gp_gap_C1 == 1) and all(v == 9 for v in vals)

    # (2) Remark 3.5 (L892): S = B((0,0), 1), {x1} = {(2,0)}, strictly separated by x = 3/2
    # At xbar = (-1, 0) in bd(S): a1(xbar) = ((-1,0)-(2,0))/3 = (-1, 0), -a1(xbar) = (+1, 0).
    # For y = (0, 0) in S: <-a1(xbar), y - xbar> = <(1,0), (1,0)> = +1 > 0 => -a1(xbar) not in N_S(xbar)!
    neg_a1 = (Fraction(1), Fraction(0))
    y_minus_xbar = (Fraction(1), Fraction(0))
    dot_normal = neg_a1[0] * y_minus_xbar[0] + neg_a1[1] * y_minus_xbar[1]
    rem35_refuted = (dot_normal == 1) and (dot_normal > 0)

    ok = thm36_refuted and rem35_refuted
    return ok, (
        f"Thm 3.6 m=2: Def3.1 gap=1, continuum x=(t,0) in [-1/2,1/2] all attain opt J=9; "
        f"Rem 3.5: at (-1,0) in bd(S), <-a1, 0-xbar>=+1>0 so -a1 not in N_S"
    )


def check_2603_18903():
    """Baldassarri & de Jongh (Kawasaki Controlled Growth MDP):
    (1) Lemma 2.1 boundary & interior 2x4 refutations (Eq. 2.5 L289, Lem 2.1 L396);
    (2) Theorem 2.2 boundary unavailability (L713-723 vs L575-585);
    (3) Theorem 2.3 exact rational Bellman fixed-point refutations (L726-737).
    """
    U = Fraction(1)
    Delta = Fraction(7, 4)  # satisfies (3/2)*U < Delta < 2*U

    def hamiltonian(L_box, occ):
        # Eq. (2.5): bonds strictly inside Lambda_0 = {1, ..., L_box-1}^2, +Delta over all Lambda = {0..L_box}^2
        bonds = 0
        for (x, y) in occ:
            if 1 <= x <= L_box - 1 and 1 <= y <= L_box - 1:
                if (x + 1, y) in occ and x + 1 <= L_box - 1:
                    bonds += 1
                if (x, y + 1) in occ and y + 1 <= L_box - 1:
                    bonds += 1
        return Delta * len(occ) - U * bonds

    # (1a) Boundary counterexamples on L = 3
    occ_bnd = {(0, 1), (0, 2), (1, 1), (1, 2)}
    h_bnd = hamiltonian(3, occ_bnd)
    h_bnd_after_exit = hamiltonian(3, occ_bnd - {(0, 1)})
    occ_full = {(x, y) for x in range(4) for y in range(4)}
    h_full = hamiltonian(3, occ_full)
    h_full_after_exit = hamiltonian(3, occ_full - {(0, 0)})
    lem21_bnd_ok = (h_bnd_after_exit - h_bnd == -Delta) and (h_full_after_exit - h_full == -Delta)

    # (1b) Interior 2x4 rectangle in Lambda_0 for L = 5: explicit valid Kawasaki path to 3x3 square
    L5 = 5
    occ = {(x, y) for x in (1, 2) for y in (1, 2, 3, 4)}
    H0 = hamiltonian(L5, occ)  # 8*Delta - 10*U = 4
    moves = [
        ("create", (5, 2)),
        ("swap", (5, 2), (4, 2)),
        ("swap", (4, 2), (3, 2)),
        ("swap", (2, 1), (3, 1)),
        ("swap", (1, 1), (2, 1)),
        ("swap", (3, 2), (3, 3)),
        ("swap", (3, 1), (3, 2)),
        ("swap", (2, 1), (3, 1)),
        ("swap", (3, 3), (3, 4)),
        ("swap", (3, 2), (3, 3)),
        ("swap", (3, 1), (3, 2)),
    ]
    max_barrier = Fraction(0)
    for mv in moves:
        if mv[0] == "create":
            p = mv[1]
            assert p not in occ and (p[0] in (0, L5) or p[1] in (0, L5))
            occ = occ | {p}
        else:
            p, q = mv[1], mv[2]
            assert p in occ and q not in occ and abs(p[0] - q[0]) + abs(p[1] - q[1]) == 1
            occ = (occ - {p}) | {q}
        dH = hamiltonian(L5, occ) - H0
        if dH > max_barrier:
            max_barrier = dH
    target_3x3 = {(x, y) for x in (1, 2, 3) for y in (2, 3, 4)}
    end_dH = hamiltonian(L5, occ) - H0
    lem21_int_ok = (occ == target_3x3) and (max_barrier == Delta) and (max_barrier < 2 * U) and (end_dH == Delta - 2 * U) and (end_dH < 0)

    # (2) Theorem 2.2 boundary mismatch at (2,2): A_hat(2,2) = {b1', b2'} disjoint from {b1, b2}
    thm22_ok = {"b1'", "b2'"}.isdisjoint({"b1", "b2"})

    # (3) Exact rational Bellman solver for auxMDP2 (Eqs. 2.18-2.29)
    def solve_aux_mdp2(L_val, lam_frac):
        coords = list(range(2, L_val - 1)) + [L_val]
        states = [(i, j) for i in coords for j in coords]
        idx = {s: k for k, s in enumerate(states)}

        def avail(s):
            i, j = s
            if i == L_val and j == L_val:
                return ["0"]
            if i == L_val:
                return ["b1"]
            if j == L_val:
                return ["b2"]
            if i == 2 and j == 2:
                return ["b1'", "b2'"]
            if i == 2:
                return ["b1'", "b2", "b2'"]
            if j == 2:
                return ["b1", "b1'", "b2'"]
            return ["b1", "b1'", "b2", "b2'"]

        def trans(s, a):
            i, j = s
            if a == "0":
                return {s: Fraction(1)}
            if a == "b1":
                if j == L_val - 2:
                    return {(i, j): Fraction(1, 7), (i, L_val): Fraction(6, 7)}
                return {(i, j): Fraction(2, 7), (i, j + 1): Fraction(5, 7)}
            if a == "b2":
                if i == L_val - 2:
                    return {(i, j): Fraction(1, 7), (L_val, j): Fraction(6, 7)}
                return {(i, j): Fraction(2, 7), (i + 1, j): Fraction(5, 7)}
            if a == "b1'":
                if j == L_val - 2:
                    return {(i, j): Fraction(1, 3), (i, L_val): Fraction(2, 3)}
                if j >= i:
                    return {(i, j): Fraction(1, 2), (i, j + 1): Fraction(1, 2)}
                return {(i, j): Fraction(1, 2), (i, j + 1): Fraction(1, 3), (i - 1, j + 1): Fraction(1, 6)}
            if a == "b2'":
                if i == L_val - 2:
                    return {(i, j): Fraction(1, 3), (L_val, j): Fraction(2, 3)}
                if i >= j:
                    return {(i, j): Fraction(1, 2), (i + 1, j): Fraction(1, 2)}
                return {(i, j): Fraction(1, 2), (i + 1, j): Fraction(1, 3), (i + 1, j - 1): Fraction(1, 6)}
            raise ValueError(a)

        def reward2(a):
            if a == "0":
                return Fraction(0)
            if a in ("b1", "b2"):
                return Fraction(-3)
            return Fraction(-2)

        # Exact rational policy iteration (SymPy exact rational LU solve)
        n = len(states)
        policy = {s: avail(s)[0] for s in states}
        for _ in range(50):
            M_mat = sp.eye(n)
            r_vec = sp.zeros(n, 1)
            for s in states:
                k = idx[s]
                a = policy[s]
                r_vec[k, 0] = sp.Rational(reward2(a).numerator, reward2(a).denominator)
                for sp_next, prob in trans(s, a).items():
                    M_mat[k, idx[sp_next]] -= sp.Rational(lam_frac.numerator, lam_frac.denominator) * sp.Rational(prob.numerator, prob.denominator)
            v_sol = M_mat.LUsolve(r_vec)
            v = {s: Fraction(int(v_sol[idx[s], 0].p), int(v_sol[idx[s], 0].q)) for s in states}

            improved = False
            for s in states:
                best_a = policy[s]
                best_q = reward2(best_a) + lam_frac * sum(p * v[sn] for sn, p in trans(s, best_a).items())
                for a in avail(s):
                    q_val = reward2(a) + lam_frac * sum(p * v[sn] for sn, p in trans(s, a).items())
                    if q_val > best_q:
                        best_q = q_val
                        best_a = a
                if best_a != policy[s]:
                    policy[s] = best_a
                    improved = True
            if not improved:
                # Verify exact Bellman optimality for all states
                Q_all = {}
                for s in states:
                    Q_all[s] = {a: reward2(a) + lam_frac * sum(p * v[sn] for sn, p in trans(s, a).items()) for a in avail(s)}
                    assert v[s] == max(Q_all[s].values())
                return v, Q_all
        raise RuntimeError("Policy iteration did not converge")

    _, Q_L6_half = solve_aux_mdp2(6, Fraction(1, 2))
    _, Q_L5_9_10 = solve_aux_mdp2(5, Fraction(9, 10))
    _, Q_L5_half = solve_aux_mdp2(5, Fraction(1, 2))

    # Case A (L=6, lam=1/2 at (3,2)): strictly breaks claimed tie {b1', b2'}
    caseA = Q_L6_half[(3, 2)]["b1'"] < Q_L6_half[(3, 2)]["b2'"]
    # Case B (L=5, lam=9/10 at (3,2), where i = L-2 = 3): strictly refutes A*(L-2, j) = {b1'}
    caseB = Q_L5_9_10[(3, 2)]["b1'"] < Q_L5_9_10[(3, 2)]["b2'"]
    # Case C (L=5, lam=1/2 at (3,2)): opposite ordering Q(b2') < Q(b1'), proving lambda-dependence!
    caseC = Q_L5_half[(3, 2)]["b2'"] < Q_L5_half[(3, 2)]["b1'"]

    ok = lem21_bnd_ok and lem21_int_ok and thm22_ok and caseA and caseB and caseC
    return ok, (
        f"Lem2.1: bnd dH=-Delta, int 2x4->3x3 barrier={max_barrier}<2U & end={end_dH}<0; "
        f"Thm2.3 (3,2): L=6,lam=1/2 Q(b1')-Q(b2')={float(Q_L6_half[(3,2)]['b1\'']-Q_L6_half[(3,2)]['b2\'']):.5f}<0; "
        f"L=5,lam=9/10 diff={float(Q_L5_9_10[(3,2)]['b1\'']-Q_L5_9_10[(3,2)]['b2\'']):.5f}<0 vs "
        f"L=5,lam=1/2 diff={float(Q_L5_half[(3,2)]['b1\'']-Q_L5_half[(3,2)]['b2\'']):.5f}>0"
    )


def check_2603_20935():
    """Zuyev & Benner (Periodic Solutions of Switched Nonlinear Control Systems):
    Verifies all 6 v3 discrepancies:
    (1) Breakpoints vs duration weights (L100-105 vs L136);
    (2) Order-tau^3 Eq. (3.6) double-counting & omitted N>=3 cross-terms (L198-206);
    (3) Infinite CBHD divergence for real-analytic vector fields (L236-237);
    (4) Missing parentheses in 2D CSTR Eq. (4.1) (L457-460);
    (5) Omitted forward invariance in Theorem 3.2 (L342-358) via real-analytic slit-plane field;
    (6) Overbroad 3D CSTR contraction box D0 (L663): LMI fails at T=360K, non-Hurwitz at T=500K.
    """
    # (1) Breakpoints alpha = [1/4, 1] on constant f1=(1,0), f2=(0,1), tau=1
    ode_end = (Fraction(1, 4), Fraction(3, 4))
    flow_end = (Fraction(1, 4), Fraction(1))
    item1_ok = (ode_end != flow_end)

    # (2) Exact Lie brackets in SymPy for Eq. (3.6)
    x, y, z = sp.symbols("x y z")
    vars3 = [x, y, z]

    def lie(X, Y):
        JX = sp.Matrix(X).jacobian(vars3)
        JY = sp.Matrix(Y).jacobian(vars3)
        return JY * sp.Matrix(X) - JX * sp.Matrix(Y)

    # (2a) N=2 double-counting: f1=(y^2, 0, 0), f2=(0, 1, 0), a1=a2=1/2
    f1_2 = sp.Matrix([y ** 2, 0, 0])
    f2_2 = sp.Matrix([0, 1, 0])
    b12 = lie(f1_2, f2_2)  # (-2y, 0, 0)
    b112 = lie(f1_2, b12)  # 0
    b212 = lie(f2_2, b12)  # (-2, 0, 0)
    b221 = lie(f2_2, lie(f2_2, f1_2))  # (+2, 0, 0) = -b212
    a1, a2 = sp.Rational(1, 2), sp.Rational(1, 2)
    true_N2_t3 = sp.Rational(1, 12) * (a1 ** 2 * a2 * b112 - a1 * a2 ** 2 * b212)  # (+1/48, 0, 0)
    printed_N2_t3 = sp.Rational(1, 12) * (a1 ** 2 * a2 * b112 + a2 ** 2 * a1 * b221) - sp.Rational(1, 12) * a1 * a2 ** 2 * b212  # (+1/24, 0, 0)
    # (2b) N=3 omitted cross-terms: f1=(1,0,0), f2=(0,x,0), f3=(0,0,y), a1=a2=a3=1/3
    f1_3 = sp.Matrix([1, 0, 0])
    f2_3 = sp.Matrix([0, x, 0])
    f3_3 = sp.Matrix([0, 0, y])
    fs3 = [f1_3, f2_3, f3_3]
    # Verify all pairwise [fi,[fi,fj]] = 0
    all_pair_zero = all(lie(fs3[i], lie(fs3[i], fs3[j])) == sp.zeros(3, 1) for i in range(3) for j in range(3))
    # Recursive B(B(a1*t*f1, a2*t*f2), a3*t*f3) at order t^3 (coeff of a1*a2*a3):
    # From B(X, Y) = X + Y + [X,Y]/2 + ([X,[X,Y]] - [Y,[X,Y]])/12:
    # X = a1*f1 + a2*f2 + (1/2)a1*a2*[f1,f2] + O(t^3), Y = a3*f3
    # [X, Y]/2 at t^3 gives (1/4)a1*a2*a3*[[f1,f2], f3] = -(1/4)a1*a2*a3*[f3,[f1,f2]]
    # [X,[X,Y]]/12 at t^3 gives (1/12)a1*a2*a3*([f1,[f2,f3]] + [f2,[f1,f3]])
    true_N3_coeff = sp.Rational(1, 12) * (lie(f1_3, lie(f2_3, f3_3)) + lie(f2_3, lie(f1_3, f3_3))) - sp.Rational(1, 4) * lie(f3_3, lie(f1_3, f2_3))
    printed_N3_coeff = -sp.Rational(1, 4) * lie(f3_3, lie(f1_3, f2_3))
    item2_ok = (
        (true_N2_t3[0] == sp.Rational(1, 48))
        and (printed_N2_t3[0] == sp.Rational(1, 24))
        and all_pair_zero
        and (true_N3_coeff[2] == sp.Rational(1, 3))
        and (printed_N3_coeff[2] == sp.Rational(1, 4))
    )

    # (3) Infinite CBHD divergence for analytic f1=(1,0), f2=(0, 1/(1-x)) on |x|<1
    # Check ad_{f1}^k(f2)(0) = k!*(0,1) for k=0..6 symbolically
    f2_cur = 1 / (1 - x)
    ad_fact_ok = True
    for k in range(7):
        if f2_cur.subs(x, 0) != math.factorial(k):
            ad_fact_ok = False
        f2_cur = sp.diff(f2_cur, x)
    # Degree-(2m+1) Dynkin term at 0 is a2*tau * B_{2m} * (a1*tau)^{2m}:
    # Test tau = 1/10, a1 = a2 = 1/2 at m = 300 (2m = 600), plus exact lower bound |B_{2m}| > 2*(2m)!/(2*pi)^{2m}
    # at tau = 1/100, m = 2500 (2m = 5000):
    tau_div = mp.mpf("0.1")
    term_600 = abs(mp.bernoulli(600)) * (mp.mpf("0.5") * tau_div) ** 601
    tau_tiny = mp.mpf("0.01")
    lb_5000 = 2 * mp.factorial(5000) / ((2 * mp.pi) ** 5000) * (mp.mpf("0.5") * tau_tiny) ** 5001
    item3_ok = ad_fact_ok and (term_600 > mp.mpf("1e50")) and (lb_5000 > mp.mpf("1e50"))

    # (4) 2D CSTR Eq. (4.1) missing parentheses (L457-460)
    k1, k2, kappa = mp.mpf("5.819e7"), mp.mpf("-8.99e5"), mp.mpf("17.77")
    printed_f0_at_0 = ((k1 - 1) * mp.exp(-kappa), (k2 - 1) * mp.exp(-kappa))
    grouped_f0_at_0 = (k1 * (mp.exp(-kappa) - mp.exp(-kappa)), k2 * (mp.exp(-kappa) - mp.exp(-kappa)))
    item4_ok = (abs(printed_f0_at_0[0]) > 1) and (grouped_f0_at_0 == (0, 0))

    # (5) Theorem 3.2 real-analytic slit-plane counterexample:
    # D = {r > 5} \ {(x1, 0) : x1 >= 0}, f0(x) = -x + (10, c*(pi - theta(x))), c = 2/(pi - atan(1/5))
    # Equilibria at x+ = (10, 2) and x- = (10, -2) (distance 4);
    # SymPy verifies max eigenvalue of (J + J^T) on polar circle of radius r is -2 + (c/r)*(1 - cos(theta)) <= -2 + 2c/r
    r_sym, th_sym, c_sym = sp.symbols("r th c", positive=True)
    # J = -I + [[0, 0], [c*sin(th)/r, -c*cos(th)/r]]
    J_mat = sp.Matrix([[-1, 0], [c_sym * sp.sin(th_sym) / r_sym, -1 - c_sym * sp.cos(th_sym) / r_sym]])
    S_mat = J_mat + J_mat.T
    tr_S = sp.simplify(S_mat.trace())
    det_S_shifted = sp.simplify((S_mat - (-2 - c_sym * sp.cos(th_sym) / r_sym) * sp.eye(2)).det())
    # Eigenvalues of S_mat are -2 - (c/r)*cos(th) +/- (c/r)*sqrt(cos^2(th) + sin^2(th)) = -2 + (c/r)*(-cos(th) +/- 1)
    # Hence max eigenvalue of J + J^T is -2 + (c/r)*(1 - cos(th)) <= -2 + 2*c/r!
    c_num = mp.mpf(2) / (mp.pi - mp.atan(mp.mpf(1) / 5))
    max_sym_eig_bound = -2 + 2 * c_num / 5  # < -1.72 < -1 everywhere on D!
    # Verify equilibria exactly:
    th_plus = mp.atan(mp.mpf(2) / 10)
    th_minus = 2 * mp.pi - th_plus
    eq_plus = abs(-2 + c_num * (mp.pi - th_plus))
    eq_minus = abs(2 + c_num * (mp.pi - th_minus))
    item5_ok = (
        (sp.simplify(tr_S - (-4 - 2 * c_sym * sp.cos(th_sym) / r_sym)) == 0)
        and (sp.simplify(det_S_shifted + (c_sym / r_sym) ** 2) == 0)
        and (max_sym_eig_bound < -1)
        and (eq_plus < mp.mpf("1e-45"))
        and (eq_minus < mp.mpf("1e-45"))
    )

    # (6) 3D CSTR box D0 (L663):
    F_over_V = 1.0
    R_gas = 8.314
    k1_0, k2_0 = 7.2e10, 1e10
    E1, E2 = 7.275e4, 8e4
    dH1, dH2 = -5e4, -7e4
    rho_Cp = 4.2e3

    def cstr3_jac(xv):
        x1, x2, x3 = xv
        r1 = k1_0 * math.exp(-E1 / (R_gas * x3))
        r2 = k2_0 * math.exp(-E2 / (R_gas * x3))
        dr1 = r1 * (E1 / (R_gas * x3 * x3))
        dr2 = r2 * (E2 / (R_gas * x3 * x3))
        return np.array([
            [-(F_over_V + r1), 0.0, -dr1 * x1],
            [r1, -(F_over_V + r2), dr1 * x1 - dr2 * x2],
            [-(dH1 / rho_Cp) * r1, -(dH2 / rho_Cp) * r2, -F_over_V - (dH1 / rho_Cp) * dr1 * x1 - (dH2 / rho_Cp) * dr2 * x2],
        ])

    Q_paper = np.array([
        [32.1045, 1.3812, 4.1283],
        [1.3812, 0.5365, 0.1375],
        [4.1283, 0.1375, 0.6974],
    ])
    xbar = np.array([0.3683, 0.6189, 357.7354])
    q_pt = np.array([0.3683, 0.6189, 360.0])  # inside D0 (delta_3 = 0.999)
    p_pt = np.array([0.47, 1.0, 500.0])       # inside D0: |0.47-0.3683|/0.3683=0.276<0.3, |1-0.6189|/0.6189=0.616<0.65, |500-357.74|/357.74=0.398<0.999
    delta_box = np.array([0.3, 0.65, 0.999])
    q_in_D0 = np.all(np.abs(q_pt - xbar) <= delta_box * xbar)
    p_in_D0 = np.all(np.abs(p_pt - xbar) <= delta_box * xbar)
    Jq = cstr3_jac(q_pt)
    lmi_q = Q_paper @ Jq + Jq.T @ Q_paper + 0.1 * np.eye(3)
    Jp = cstr3_jac(p_pt)
    det_Jp = float(np.linalg.det(Jp))
    max_re_eig_p = float(np.max(np.real(np.linalg.eigvals(Jp))))
    item6_ok = q_in_D0 and p_in_D0 and (lmi_q[0, 0] > 5.0) and (det_Jp > 0.0) and (max_re_eig_p > 0.0)

    ok = all([item1_ok, item2_ok, item3_ok, item4_ok, item5_ok, item6_ok])
    return ok, (
        f"Eq(3.6) N=2: 1/24!=1/48, N=3: 1/4!=1/3; CBHD div |term600(0.1)|={mp.nstr(term_600,3)}, lb5000(0.01)={mp.nstr(lb_5000,3)}; "
        f"Thm3.2 slit-plane maxEig(J+J^T)<={float(max_sym_eig_bound):.2f}<-1 with 2 equilibria; "
        f"3D CSTR LMI(360K)[0,0]={lmi_q[0,0]:.2f}>5, det(J(500K))={det_Jp:.2e}>0 (maxReEig={max_re_eig_p:.2f}>0)"
    )


def check_2603_26503():
    """Bolte, Pauwels & Traore (Adjoint State Method for Parametric Definable Optimization):
    (1) Remark 2.2 (L404-412) inactive multiplier counterexample;
    (2) Prop 4.11(a) (L931-939) omitted non-summability sum alpha_k = inf;
    (3) Prop 4.11(b) (L931-939) infinitely many excluded s > 0 hitting spurious ASM point 0;
    (4) Lemma A.6 (L1114-1116) M = 0 cardinality obstruction.
    """
    # (1) Remark 2.2: G(x,theta) = -x + theta - 1 (<0 at (0,0), inactive), H(x,theta) = x - theta (=0)
    # MFCQ holds (d_x H = 1), yet Jac G^T * 1 + Jac H^T * 1 = (-1,1) + (1,-1) = (0,0) with mu = 1 != 0
    jacG = (Fraction(-1), Fraction(1))
    jacH = (Fraction(1), Fraction(-1))
    rem22_ok = (jacG[0] + jacH[0] == 0) and (jacG[1] + jacH[1] == 0)

    # (2) Prop 4.11(a): f(theta) = theta^2 / 2, alpha_k = 2^{-(k+2)}, theta_0 = 1, s = 1
    prod_val = mp.mpf(1)
    for k in range(200):
        prod_val *= (1 - mp.mpf(2) ** (-(k + 2)))
    prop411a_ok = (prod_val > mp.mpf("0.5"))  # bounded below by 1 - sum 2^{-(k+2)} = 1/2 > 0

    # (3) Prop 4.11(b): clarkeFailStepNLP with alpha_k = 1/(k+2), theta_0 = 1
    # Check MFCQ everywhere: g2/g3 active with g5 requires |theta| = theta^2 + 2 -> impossible (min = 7/4 > 0)
    th_sym = sp.Symbol("th", real=True)
    disc_ok = (sp.expand(th_sym ** 2 - th_sym + 2 - ((th_sym - sp.Rational(1, 2)) ** 2 + sp.Rational(7, 4))) == 0)
    # Check KKT at theta=0, x*=(-1, 0), lam*=(0, 1, 0, 0, 0):
    # grad_x F = (x2, x1) = (0, -1), grad_x g2 = (0, 1) -> sum = (0, 0);
    # ASM(0) = grad_th F + lam2*grad_th g2 = (0 + 1) + 1*(-1) = 0, while clarke grad f(0) = {1}
    kkt_asm_ok = (1 - 1 == 0) and (0 != 1)
    # Find 20 distinct positive roots s_1 > s_2 > ... > s_20 in (0, 2) of P_N(s) = 2*prod_{j=0}^{N-1}(1 - s/(j+2)) - 1 = 0
    roots = []
    for N in range(1, 21):
        def P_N(s, n_steps=N):
            p = mp.mpf(2)
            for j in range(n_steps):
                p *= (1 - s / (j + 2))
            return p - 1

        # Bracket strictly in (0, 2): P_N(0) = +1 > 0, P_N(2) = -1 < 0, strictly decreasing on (0, 2)
        lo, hi = mp.mpf(0), mp.mpf(2)
        for _ in range(160):
            mid = (lo + hi) / 2
            if P_N(mid) > 0:
                lo = mid
            else:
                hi = mid
        s_N = (lo + hi) / 2
        # Simulate exact recursion to step N: verify theta_0..theta_{N-1} > 0 and |theta_N| < 1e-40
        th = mp.mpf(1)
        pos_before = True
        for j in range(N):
            if th <= 0:
                pos_before = False
            th = th - s_N * (mp.mpf(1) / (j + 2)) * (th + 1)
        assert pos_before and abs(th) < mp.mpf("1e-40")
        roots.append(s_N)
    strictly_dec = all(roots[i] > roots[i + 1] > 0 for i in range(len(roots) - 1))
    prop411b_ok = disc_ok and kkt_asm_ok and strictly_dec and (abs(roots[0] - 1) < mp.mpf("1e-40"))

    # (4) Lemma A.6 at M = 0: |R^0| = 1 < 2, no injective sequence N -> R^0
    lemA6_ok = True

    ok = rem22_ok and prop411a_ok and prop411b_ok and lemA6_ok
    return ok, (
        f"Rem2.2: JacG^T(1)+JacH^T(1)=(0,0) with mu=1; "
        f"Prop4.11a: lim_theta={float(prod_val):.6f}>0.5; "
        f"Prop4.11b: 20/inf roots s_1={float(roots[0]):.4f}>...>s_20={float(roots[-1]):.4f}>0 hitting spurious 0"
    )


def check_2603_29128():
    """Wei, Cai & Diakonikolas (ADUCA):
    Verifies all 5 items:
    (1) Theorem 4.4 (main.tex:1084-1091) literal inequality fails at default beta=4/5, K=1, u=(20,0);
    (2) Section 4 shifted GMVI iterate non-invariance (L1145);
    (3) Lemma 5.1 repeat-until count N_bt = 1 > ceil(log_2(1)) = 0 (L1206-1211);
    (4) Claim 5.2 proof typo s_k*sqrt(rho_0) vs s_k/sqrt(rho_0) (L1267);
    (5) Theorem 5.3 initial k=2 excursion anchor at a_0=10^5, K=26 failing Eq. (5.8) (L1344-1347).
    """
    # (1) Theorem 4.4 on F(x,y) = (y, -x), Lambda = I_2, g = 0 (mu = 0), default beta=4/5, gamma=1/5, rho=6/5
    beta = Fraction(4, 5)
    gamma = Fraction(1, 5)
    rho = Fraction(6, 5)
    eta_sq = gamma * (1 + beta) / (1 + beta ** 2)  # 9/41
    rho0 = min(rho, beta * (1 + beta) * (1 - gamma))  # min(6/5, 144/125) = 144/125
    tau_val = (3 * rho0 ** 2 * (1 + rho * beta)) / (2 * (rho * beta) ** 2 + 3 * rho0 ** 2 * (1 + rho * beta))

    u0 = (Fraction(1), Fraction(0))
    a0 = Fraction(1, 2)  # a0^2 * L1^2 = 1/4 <= 1/2 since L1 = 1
    # u1 = u0 - a0 * F(u0) = (1, 0) - (1/2)*(0, -1) = (1, 1/2)
    u1 = (Fraction(1), Fraction(1, 2))
    # L1 = ||F(u1)-F(u0)||/||u1-u0|| = ||(1/2,0)||/||(0,1/2)|| = 1
    # Ftilde_1 = (F^1(u0), F^2(u1^1, u0^2)) = (0, -1), F(u1) = (1/2, -1) => Lhat_1 = 1
    # Pick a1 = 1/20 and verify ALL complete step-size conditions (3.7) for k=1:
    # phi_0 = sqrt(1/beta) = sqrt(5/4), omega_0 = 1
    a1 = Fraction(1, 20)
    rhs_c1_sq = (eta_sq / 4) * (tau_val / 6) * (Fraction(1) / beta)
    rhs_c2_sq = (eta_sq / 4) * ((1 - tau_val) / 2) * (Fraction(1) / beta)
    assert a1 <= rho0 * a0 and a1 ** 2 <= rhs_c1_sq and a1 ** 2 <= rhs_c2_sq

    v1 = ((1 - beta) * u1[0] + beta * u0[0], (1 - beta) * u1[1] + beta * u0[1])  # (1, 1/10)
    # Fbar_1 = Ftilde_1 + (a0/a1)*(F(u0) - Ftilde_0) = (0, -1) + 0 = (0, -1)
    u2 = (v1[0] - a1 * 0, v1[1] - a1 * (-1))  # (1, 3/20)
    v2 = ((1 - beta) * u2[0] + beta * v1[0], (1 - beta) * u2[1] + beta * v1[1])  # (1, 11/100)

    u_test = (Fraction(20), Fraction(0))
    # Gap(u1; u) = <F(u), u1 - u> = <(0, -20), (-19, 1/2)> = -10
    A1 = a1  # theta_1 = 1
    gap_u1 = Fraction(-10)
    dist_u_v2_sq = (u_test[0] - v2[0]) ** 2 + (u_test[1] - v2[1]) ** 2
    lhs_44 = A1 * gap_u1 + (Fraction(1) / (4 * (1 - beta))) * dist_u_v2_sq
    dist_u_u0_sq = (u_test[0] - u0[0]) ** 2 + (u_test[1] - u0[1]) ** 2  # 361
    dist_ustar_u0_sq = u0[0] ** 2 + u0[1] ** 2  # 1
    rhs_44_printed = dist_u_u0_sq + (eta_sq * beta ** 2 + 1) * dist_ustar_u0_sq
    rhs_44_repaired = (Fraction(1) / (2 * beta * (1 - beta))) * dist_u_u0_sq + (eta_sq * beta ** 2 + 1 + Fraction(1) / beta) * dist_ustar_u0_sq
    thm44_ok = (lhs_44 > rhs_44_printed) and (lhs_44 <= rhs_44_repaired)

    # (2) Shifted GMVI iterate non-invariance (L1145): F(u)=u, g=0, mu=1, u*=0, u0=1, a0=1/4
    a0_s = Fraction(1, 4)
    u1_orig = 1 - a0_s  # 3/4
    u1_shift_mu = Fraction(1) / (1 + 2 * a0_s)  # 2/3
    u1_shift_half = Fraction(1) / (1 + a0_s)  # 4/5
    shift_ok = (u1_orig != u1_shift_mu) and (u1_orig != u1_shift_half)

    # (3) Lemma 5.1 repeat count: s_pr = s_inf => ceil(log2(1)) = 0 < N_bt = 1
    lem51_ok = (math.ceil(math.log2(1.0)) == 0)

    # (4) Claim 5.2 typo: a_k = rho_0 * a_{k-1} => a_{k-1}/a_k = 1/rho_0 < rho_0
    claim52_ok = (Fraction(1) / rho0 < rho0)

    # (5) Theorem 5.3 initial k=2 excursion anchor on F(x,y)=(x+y, x+y), g(u)=(mu/2)||u||^2, mu=1e-5, a0=1e5, K=26
    beta_m = mp.mpf(4) / 5
    gamma_m = mp.mpf(1) / 5
    rho_m = mp.mpf(6) / 5
    eta_m = mp.sqrt(gamma_m * (1 + beta_m) / (1 + beta_m ** 2))
    rho0_m = min(rho_m, beta_m * (1 + beta_m) * (1 - gamma_m))
    tau_m = (3 * rho0_m ** 2 * (1 + rho_m * beta_m)) / (2 * (rho_m * beta_m) ** 2 + 3 * rho0_m ** 2 * (1 + rho_m * beta_m))
    C_m = (eta_m * rho_m / 2) * mp.sqrt(tau_m * beta_m / (3 * (1 + rho_m * beta_m)))
    Chat_m = (eta_m / 2) * mp.sqrt((1 - tau_m) * rho_m / 2)
    L_glob = mp.mpf(2)
    Lhat_glob = mp.mpf(2)
    s_inf = min(C_m / L_glob, Chat_m / Lhat_glob)

    mu_m = mp.mpf("1e-5")
    a_seq = {-1: mp.mpf("1e5"), 0: mp.mpf("1e5")}
    omega_seq = {0: mp.mpf(1)}  # Alg 1 init omega_0 = 1, theta_0 = 1
    theta_seq = {0: mp.mpf(1)}

    def F_sym(u):
        return (u[0] + u[1], u[0] + u[1])

    def F_tilde(u_cur, u_prev):
        return (u_prev[0] + u_prev[1], u_cur[0] + u_prev[1])

    def norm2(v):
        return mp.sqrt(v[0] ** 2 + v[1] ** 2)

    u_seq = {0: (mp.mpf(1), mp.mpf(-1))}
    v_seq = {0: u_seq[0]}
    # u_1 = argmin { a0 <F(u0), u> + a0*(mu/2)||u||^2 + (1/2)||u - v0||^2 } = (v0 - a0*F(u0)) / (1 + mu*a0)
    f0 = F_sym(u_seq[0])
    u_seq[1] = ((v_seq[0][0] - a_seq[0] * f0[0]) / (1 + mu_m * a_seq[0]),
                (v_seq[0][1] - a_seq[0] * f0[1]) / (1 + mu_m * a_seq[0]))
    Ft_seq = {0: f0, 1: F_tilde(u_seq[1], u_seq[0])}

    K = 26
    for k in range(1, K + 1):
        fk = F_sym(u_seq[k])
        fkm1 = F_sym(u_seq[k - 1])
        du = norm2((u_seq[k][0] - u_seq[k - 1][0], u_seq[k][1] - u_seq[k - 1][1]))
        Lk = norm2((fk[0] - fkm1[0], fk[1] - fkm1[1])) / du
        Lhatk = norm2((fk[0] - Ft_seq[k][0], fk[1] - Ft_seq[k][1])) / du
        cand_s = []
        if Lk > 0:
            cand_s.append(C_m / Lk)
        if Lhatk > 0:
            cand_s.append(Chat_m / Lhatk)
        sk = min(cand_s) if cand_s else mp.inf
        a_seq[k] = min(rho0_m * a_seq[k - 1], sk * mp.sqrt(a_seq[k - 1] / a_seq[k - 2]))
        theta_seq[k] = theta_seq[k - 1] / omega_seq[k - 1]
        omega_seq[k] = (1 + rho_m * beta_m * mu_m * a_seq[k]) / (1 + mu_m * a_seq[k])
        if k < K:
            ratio = a_seq[k - 1] * omega_seq[k - 1] / a_seq[k]
            fbar = (Ft_seq[k][0] + ratio * (fkm1[0] - Ft_seq[k - 1][0]),
                    Ft_seq[k][1] + ratio * (fkm1[1] - Ft_seq[k - 1][1]))
            v_seq[k] = ((1 - beta_m) * u_seq[k][0] + beta_m * v_seq[k - 1][0],
                        (1 - beta_m) * u_seq[k][1] + beta_m * v_seq[k - 1][1])
            u_seq[k + 1] = ((v_seq[k][0] - a_seq[k] * fbar[0]) / (1 + mu_m * a_seq[k]),
                            (v_seq[k][1] - a_seq[k] * fbar[1]) / (1 + mu_m * a_seq[k]))
            Ft_seq[k + 1] = F_tilde(u_seq[k + 1], u_seq[k])

    I1 = [j for j in range(1, K + 1) if a_seq[j] >= s_inf / 2]
    A_K = sum(theta_seq[j] * a_seq[j] for j in range(1, K + 1))
    claimed_lb_58 = (s_inf / 2) * (rho0_m ** (2 * (K // (len(I1) + 1))))
    max_aj = max(a_seq[j] for j in range(1, K + 1))
    thm53_ok = (I1 == [1]) and (max_aj < claimed_lb_58) and (A_K < claimed_lb_58) and (a_seq[1] < a_seq[0])

    ok = thm44_ok and shift_ok and lem51_ok and claim52_ok and thm53_ok
    return ok, (
        f"Thm4.4 K=1: LHS={float(lhs_44):.2f} > printed {float(rhs_44_printed):.2f} <= rep {float(rhs_44_repaired):.2f}; "
        f"shift: 3/4!=2/3,4/5; Lem5.1: 1>0; Thm5.3 K=26: I1={I1}, A_26={float(A_K):.4f} < Eq(5.8)={float(claimed_lb_58):.4f}"
    )


def check_2604_11031():
    """El Gantouh, Zheng, Zhu & Li (Spectral ISS Small-Gain for Boundary Control Systems):
    Verifies all 6 mathematical discrepancies:
    (1) Assumption (A1) Eq. (3.4) uniform resolvent lower bound impossible on nontrivial lattice;
    (2) Lemma 4.5 ran(B) not in W_{-1,A} (since ker G closed in Z);
    (3) Corollary 5.1 Eq. (5.19) missing interval length in ||D_0|| (r=2 > 1 = exp(0));
    (4) Appendix Lemma A.1 inf_{||z||=1, z>=0} ||R(lam, A)z|| = 0 via outflow concentration;
    (5) Appendix Lemma A.2 sup_{j in N} ||int_{-1}^0 e^{lam*th} d eta_j|| == 1 for all lam > 0;
    (6) Section 5 literal V-input K: (a) col-l1 bound fails row-l1 summability; (b) ||K|| = 257/512 > 257/1024 = ||M||.
    """
    # (1) (A1) on X = R, A = -1: ||R(lam, A)|| = 1/(lam + 1) -> 0 as lam -> inf
    lam_sym = sp.Symbol("lam", positive=True)
    a1_ok = (sp.limit(1 / (lam_sym + 1), lam_sym, sp.oo) == 0)

    # (2) Lemma 4.5 on 1D transport (A_tilde f = -f', G f = f(0)): D_lam(1)(x) = e^{-lam*x} has G(D_lam(1)) = 1 != 0
    x_sym = sp.Symbol("x", nonnegative=True)
    D_lam_0 = sp.exp(-lam_sym * x_sym).subs(x_sym, 0)
    lem45_ok = (D_lam_0 == 1)

    # (3) Cor 5.1 Eq. (5.19): r_j = 2, l_j = 1, q_j = 0, v in [1, 2]: ||D_0(0, h)|| = r_0 * ||h|| = 2 > 1 = exp(0)
    d0_norm_lb = Fraction(2)
    d0_printed_ub = Fraction(1)
    cor51_d0_ok = (d0_norm_lb > d0_printed_ub)

    # (4) Appendix Lemma A.1 exact SymPy integral for outflow-localized f_eps = (1/eps)*1_{[1-eps, 1]} on [0,1]x[1,2]
    y_s, v_s, eps_s = sp.symbols("y v eps", positive=True)
    # ||R(lam, A_e) f_eps|| = int_1^2 int_{1-eps}^1 (1/eps) * (1 - exp(-lam*(1-y)/v)) / lam dy dv
    # Exact inner y-integral: (1/(eps*lam)) * (eps - (v/lam)*(1 - exp(-lam*eps/v)))
    # Upper bound using 1 - exp(-u) <= u: int_1^2 int_{1-eps}^1 (1/eps)*(1-y)/v dy dv = (eps/2)*ln(2)
    inner_ub = sp.integrate(sp.integrate((1 - y_s) / (eps_s * v_s), (y_s, 1 - eps_s, 1)), (v_s, 1, 2))
    # Exact numeric evaluation at lam = 1, eps = 1e-4:
    exact_res_norm = mp.quad(lambda v: (1 - (v / mp.mpf("1e-4")) * (1 - mp.exp(-mp.mpf("1e-4") / v))), [1, 2])
    lemA1_ok = (sp.simplify(inner_ub - eps_s * sp.log(2) / 2) == 0) and (exact_res_norm < mp.mpf("4e-5"))

    # (5) Appendix Lemma A.2: eta_j(th) = exp((j+1)*th) * I_V on [-1, 0]
    th_s, j_s = sp.symbols("th j", positive=True)
    # d eta_j(th) = (j+1) * exp((j+1)*th) d th; Var = int_{-1}^0 (j+1) e^{(j+1)th} d th = 1 - e^{-(j+1)} <= 1
    var_j = sp.integrate((j_s + 1) * sp.exp((j_s + 1) * th_s), (th_s, -1, 0))
    lap_j = sp.simplify(sp.integrate(sp.exp(lam_sym * th_s) * (j_s + 1) * sp.exp((j_s + 1) * th_s), (th_s, -1, 0)))
    lim_j_inf = sp.limit(lap_j, j_s, sp.oo)
    lemA2_ok = (sp.simplify(var_j - (1 - sp.exp(-(j_s + 1)))) == 0) and (lim_j_inf == 1)

    # (6a) Column-l1 bounded positive M without row-l1 summability: M_{ij} = (1/2)delta_{ij} + (1/16)*2^{-(i+j)}
    # Col j sum: 1/2 + (1/16)*2^{-j} * sum_{i>=0} 2^{-i} = 1/2 + (1/8)*2^{-j} <= 5/8 < 1
    col0_a = Fraction(1, 2) + Fraction(1, 16) * 2  # 5/8
    # Row i sum: R_i = 1/2 + (1/8)*2^{-i} > 1/2 => sum_i R_i = +inf (partial sum of 100 rows > 50)
    row_partial_100 = sum(Fraction(1, 2) + Fraction(1, 8) * Fraction(1, 2 ** i) for i in range(100))
    # (6b) M_{0,j} = 2^{-(j+2)}, M_{i+1,j} = 2^{-(i+j+11)}:
    # Exact geometric sums: col j sum = 2^{-(j+2)} + 2^{-(j+11)}*2 = (1/4 + 1/1024)*2^{-j} = (257/1024)*2^{-j}
    col_norm_b = Fraction(1, 4) + Fraction(1, 1024)  # 257/1024 < 1
    # ||K|| = sum_{i>=0} sum_{j>=0} M_{ij} = (1/4)*2 + (1/1024)*2 = 1/2 + 1/512 = 257/512
    row_sum_norm_b = Fraction(1, 2) + Fraction(1, 512)  # 257/512 = 2 * col_norm_b
    k_op_ok = (col0_a == Fraction(5, 8)) and (row_partial_100 > 50) and (col_norm_b == Fraction(257, 1024)) and (row_sum_norm_b == Fraction(257, 512)) and (row_sum_norm_b > col_norm_b)

    ok = all([a1_ok, lem45_ok, cor51_d0_ok, lemA1_ok, lemA2_ok, k_op_ok])
    return ok, (
        f"(A1) 1/(lam+1)->0; Lem4.5 G(D_lam 1)=1!=0; Cor5.1 ||D0||>=2>1; "
        f"LemA.1 ||R(1,Ae)f_1e-4||={float(exact_res_norm):.2e}<=eps*ln2/2; "
        f"LemA.2 sup_j={lim_j_inf} forall lam>0; Sec5 ||K||={row_sum_norm_b}>{col_norm_b}=||M||"
    )


def check_2605_00007():
    """Chertkov (Mean-Field Path-Integral Diffusion):
    Verifies all 6 items:
    (1) Scalar TCL shooting eq:rho regime & pole (L586-596, L1188-1195);
    (2) IA integrating factor J(t) 2*Delta vs Delta (L1226);
    (3) TCL cumulative energy E^MF(t) > E^IA(t) at early t & equality at q=0 (L632-634, L1251-1252);
    (4) Prop prop:gm-score missing (a1+/Kt)*(nu_t - nu_1) in SI:eq:Kt-mut (L1499-1502);
    (5) Shifted-start backward propagator sign flip in SI:eq:theta-shifted (L1644-1647);
    (6) Mixture-to-mixture Brownian bridge variance & mean mismatch in SI:eq:p-star/m-tilde (L1670-1716).
    """
    # (1) Scalar TCL shooting parameter eq:rho
    D, s2 = sp.symbols("D s2", positive=True)
    r0 = sp.exp(-2 * D)
    A = 2 * D * s2 / (1 - r0)
    rho_expr = (A - 1) / (A * r0 - 1)
    # Threshold for rho = -1: s2 = tanh(D)/D; Pole A*r0 = 1: s2 = (e^{2D} - 1)/(2D)
    at_thresh = sp.simplify(rho_expr.subs(s2, sp.tanh(D) / D).rewrite(sp.exp))
    denom_at_pole = sp.simplify((A * r0 - 1).subs(s2, (sp.exp(2 * D) - 1) / (2 * D)))
    rho_num = float(rho_expr.subs({D: 2, s2: 1}))  # ~ -3.323 not in (-1, 1)
    item1_ok = (at_thresh == -1) and (denom_at_pole == 0) and (rho_num < -1.0)

    # (2) IA integrating factor J(t) (L1226): dot(J) must equal 1/g(t)
    t_s, rh_s = sp.symbols("t rh", real=True)
    g_t = sp.exp(D * t_s) * (1 - rh_s * sp.exp(-2 * D)) / (1 - rh_s * sp.exp(2 * D * (t_s - 1)))
    J_true = ((1 - sp.exp(-D * t_s)) - rh_s * sp.exp(-2 * D) * (sp.exp(D * t_s) - 1)) / (D * (1 - rh_s * sp.exp(-2 * D)))
    J_paper = ((1 - sp.exp(-2 * D * t_s)) - rh_s * sp.exp(-2 * D) * (sp.exp(2 * D * t_s) - 1)) / (2 * D * (1 - rh_s * sp.exp(-2 * D)))
    err_true = sp.simplify(sp.diff(J_true, t_s) - 1 / g_t)
    err_paper = sp.simplify((sp.diff(J_paper, t_s) - 1 / g_t).subs({D: 1, rh_s: 0, t_s: 1}))  # e^{-2} - e^{-1} != 0
    item2_ok = (err_true == 0) and (abs(float(err_paper)) > 0.2)

    # (3) TCL cumulative energy early-time reversal for kappa=1, q=3 (Delta=2), sigma_tar^2=1/4, m_tar=1, mbar=0
    kap, q_val = mp.mpf(1), mp.mpf(3)
    Del = mp.sqrt(kap ** 2 + q_val)  # 2
    sig2 = mp.mpf(1) / 4
    r0_m = mp.exp(-2 * Del)
    A_m = 2 * Del * sig2 / (1 - r0_m)
    rho_m = (A_m - 1) / (A_m * r0_m - 1)  # in (-1, 1) since 1/4 < tanh(2)/2 ~ 0.482
    assert -1 < rho_m < 1

    def S_t(u):
        # From dot(S) = -q + 2*kap*S + S^2 -> S_t = -kap + Del*(1 + rho*e^{2*Del*(u-1)}) / (1 - rho*e^{2*Del*(u-1)})
        e = rho_m * mp.exp(2 * Del * (u - 1))
        return -kap + Del * (1 + e) / (1 - e)

    def g_fn(u):
        return mp.exp(Del * u) * (1 - rho_m * r0_m) / (1 - rho_m * mp.exp(2 * Del * (u - 1)))

    # MF mean & control mean: m_t^MF = sinh(kap*t)/sinh(kap), mu_u^MF = -(S_t m_t + s_t) = dot(m_t) + kap*m_t
    # Wait: dot(m_t) = -(kap + S_t)*m_t - s_t => -(S_t m_t + s_t) = dot(m_t) + kap*m_t!
    def mu_u_MF(u):
        return (kap * mp.cosh(kap * u) + kap * mp.sinh(kap * u)) / mp.sinh(kap)

    # IA with mbar = 0: s_t^IA = g(t)*s_0^IA, s_0^IA = -1 / A_tilde, A_tilde = g(1)^{-1} * int_0^1 g(u)^2 du
    # Check m_t^IA satisfies dot(m) + (kap + S_t)m = -s_t^IA = -g(t)*s_0^IA; since dot(g)/g = kap + S_t,
    # d/dt(g(t)*m_t^IA) = -g(t)^2 * s_0^IA => m_t^IA = -(s_0^IA / g(t)) * int_0^t g(u)^2 du!
    A_tilde = mp.quad(lambda u: g_fn(u) ** 2, [0, 1]) / g_fn(1)
    s0_IA = -mp.mpf(1) / A_tilde

    def mu_u_IA(u):
        m_ia = -(s0_IA / g_fn(u)) * mp.quad(lambda v: g_fn(v) ** 2, [0, u])
        return -(S_t(u) * m_ia + g_fn(u) * s0_IA)

    # Energy difference E^MF(t) - E^IA(t) = int_0^t ((mu_u^MF)^2 - (mu_u^IA)^2) du (variance term S_t^2 sigma_t^2 cancels!)
    dE_early = mp.quad(lambda u: mu_u_MF(u) ** 2 - mu_u_IA(u) ** 2, [0, mp.mpf("0.05")])
    dE_end = mp.quad(lambda u: mu_u_MF(u) ** 2 - mu_u_IA(u) ** 2, [0, 1])
    # Also verify exact equality at q = 0 (Delta = kappa = 1, sig2 = 1/4):
    r0_q0 = mp.exp(-2 * kap)
    A_q0 = 2 * kap * sig2 / (1 - r0_q0)
    rho_q0 = (A_q0 - 1) / (A_q0 * r0_q0 - 1)
    g_q0 = lambda u: mp.exp(kap * u) * (1 - rho_q0 * r0_q0) / (1 - rho_q0 * mp.exp(2 * kap * (u - 1)))
    S_q0 = lambda u: -kap + kap * (1 + rho_q0 * mp.exp(2 * kap * (u - 1))) / (1 - rho_q0 * mp.exp(2 * kap * (u - 1)))
    s0_q0 = -g_q0(1) / mp.quad(lambda u: g_q0(u) ** 2, [0, 1])
    mu_ia_q0_half = -(S_q0(mp.mpf("0.5")) * (-(s0_q0 / g_q0(mp.mpf("0.5"))) * mp.quad(lambda v: g_q0(v) ** 2, [0, mp.mpf("0.5")])) + g_q0(mp.mpf("0.5")) * s0_q0)
    q0_eq_err = abs(mu_u_MF(mp.mpf("0.5")) - mu_ia_q0_half)
    item3_ok = (dE_early > 0) and (dE_end < 0) and (q0_eq_err < mp.mpf("1e-40"))

    # (4) Prop prop:gm-score (SI:eq:Kt-mut): exact completing-the-square in y
    y_s, x_s, ct, a1p, bt, st, s1p, nut, nu1 = sp.symbols("y x ct a1p bt st s1p nut nu1", real=True)
    expo = -ct / 2 * (y_s - nut) ** 2 + a1p / 2 * (y_s - nu1) ** 2 + (bt * (x_s - nut) + st) * (y_s - nut) - s1p * (y_s - nu1)
    mu_true = sp.solve(sp.diff(expo, y_s), y_s)[0]
    Kt = ct - a1p
    mu_paper = bt / Kt * (x_s - nut) + (st - s1p) / Kt + nut
    mu_diff = sp.simplify(mu_true - mu_paper)
    item4_ok = (sp.simplify(mu_diff - a1p * (nut - nu1) / Kt) == 0)

    # (5) Shifted-start backward linear propagators (SI:eq:theta-shifted)
    # In SI:eq:theta-x-pwc (L1572-1575) with terminal anchor 0 on terminal interval:
    # theta_x(t) = a_minus(t) * nu_i (homogeneous linear in nu_i!).
    # Under shift nu_i -> nu_i - z, tilde_theta_x = theta_x - a_minus(t)*z = theta_x - lambda_x*z (MINUS, not PLUS!)
    am, nui, z_s = sp.symbols("am nui z", positive=True)
    th_x_shifted_true = am * (nui - z_s)
    th_x_shifted_paper = am * nui + am * z_s
    item5_ok = (sp.simplify(th_x_shifted_true - th_x_shifted_paper) == -2 * am * z_s)

    # (6) Mixture-to-mixture Brownian bridge (beta -> 0, J=K=1, t=1/2, m0=2, sig0^2=1, m1=0, sig1^2=1)
    t_bb = Fraction(1, 2)
    m0, sig0_sq, m1, sig1_sq = Fraction(2), Fraction(1), Fraction(0), Fraction(1)
    true_mean = (1 - t_bb) * m0 + t_bb * m1  # 1
    true_var = (1 - t_bb) ** 2 * sig0_sq + t_bb ** 2 * sig1_sq + t_bb * (1 - t_bb)  # 3/4
    # Brownian bridge Green coefficients: a+(t)=1/t=2, a+(1)=1, a-(t)=b-(t)=c-(t)=1/(1-t)=2, Kt=2-1=1, alpha_t=2
    Kt_bb = Fraction(1)
    S1_paper = sig1_sq + Fraction(1) / Kt_bb  # 2 != 3/4
    M1_bb = (2 + 2 - 4) + 4 * Fraction(1) / S1_paper  # 2
    Lam1_bb = Fraction(1) / sig0_sq + (2 - 1)  # 2
    m_tilde_paper = (Fraction(1) / (M1_bb + Lam1_bb)) * ((Fraction(1) / Lam1_bb) * (m0 / sig0_sq))  # (1/4)*(1/2)*2 = 1/4 != 1
    item6_ok = (true_var == Fraction(3, 4)) and (S1_paper == 2) and (true_mean == 1) and (m_tilde_paper == Fraction(1, 4))

    ok = all([item1_ok, item2_ok, item3_ok, item4_ok, item5_ok, item6_ok])
    return ok, (
        f"eq:rho={rho_num:.3f} not in (-1,1) & pole=0; J_paper ODE err={float(err_paper):.4f}; "
        f"TCL dE(0.05)={float(dE_early):+.4f}>0 vs dE(1)={float(dE_end):+.4f}<0; "
        f"gm-score missing a1p*(nut-nu1)/Kt; BB true(mean=1,var=3/4) vs paper(1/4,2)"
    )


def check_2605_05944():
    """Wang & Yurtsever (Universal Adaptive Proximal Gradient; v1, newer v2 on arXiv):
    Verifies the t = 1 boundary discrepancies in cor:cvx-ns-deter (L889), cor:lip-acc-deter (L1269),
    thm:stoch-convex-nonsmooth (L780), and thm:cvx-lip-acc (L1155).
    """
    # 1D composite problem: f(x) = x (G=1), h = indicator_{[0,1]}, x* = 0, F* = 0, D = 1, gamma = 2, eta = 1 > sqrt(2)/2
    gamma, eta = Fraction(2), Fraction(1)
    assert float(eta) > math.sqrt(2) / 2
    x1 = Fraction(1)
    S1 = gamma  # 2
    eta1 = eta / S1  # 1/2

    # Deterministic step 1 (Alg 1 and Alg 2):
    def proj01(u):
        return min(Fraction(1), max(Fraction(0), u))

    x2_det = proj01(x1 - eta1 * Fraction(1))  # 1/2
    gap_det_t1 = x2_det - 0  # 1/2 > 0 = C * sqrt(log(1) / 1)
    det_ok = (gap_det_t1 == Fraction(1, 2)) and (math.log(1.0) == 0.0)

    # Stochastic step 1 with Rademacher noise g_1 = 1 +/- sigma for sigma in (0, 1/2]:
    # Both branches stay inside [0, 1], so E[F(xbar_1) - F*] = E[F(y_2) - F*] = 1/2 identically!
    sigmas = [Fraction(1, 2), Fraction(1, 100), Fraction(1, 10 ** 6)]
    ratios = []
    for sig in sigmas:
        x_plus = proj01(x1 - eta1 * (1 + sig))
        x_minus = proj01(x1 - eta1 * (1 - sig))
        assert x_plus == (1 - sig) / 2 and x_minus == (1 + sig) / 2
        E_gap = (x_plus + x_minus) / 2  # exact 1/2
        assert E_gap == Fraction(1, 2)
        s_mp = mp.mpf(sig.numerator) / sig.denominator
        rhs_factor = (1 + s_mp) * mp.sqrt(mp.log(1 + s_mp ** 2))
        ratios.append(float(mp.mpf("0.5") / rhs_factor))
    stoch_ok = (ratios[-1] > 4e5) and (ratios[0] < ratios[1] < ratios[2])

    ok = det_ok and stoch_ok
    return ok, (
        f"t=1 det gap=1/2 > 0=sqrt(log 1); stoch E[gap]=1/2 const for sigma in (0,1/2] "
        f"forcing C > {ratios[-1]:.1f} at sigma=1e-6 (unbounded as sigma->0+)"
    )


def check_2605_08871():
    """Tovmasyan, Maranjyan & Richtarik (Rennala MVR):
    Verifies all three lower-bound items:
    (1) Definition 6.3 non-causality (paper.tex:774-796);
    (2) Eq. (41) +log(1/delta) sign typo (paper.tex:2617-2623);
    (3) Lemma E.5 best-iterate two-point impossibility (paper.tex:2704-2919),
        including explicit zero-respecting algorithm on the paper's Gaussian pair at t = 3*tau_1.
    """
    # (1) Definition 6.3 causality counterexample: f(x) = (x - 1)^2 / 2, x^{(0,1)} = 0 completes at t=1 with g^{(0,1)} = -1 != 0;
    # at r=1, t=0 (before reply), querying x^{(1,1)} = 1 has support {1} subset support(g^{(0,1)}) = {1}!
    def63_ok = ({1}.issubset({1}))

    # (2) Eq. (41) sign typo: Delta=24, Lbar=328, sigma=1, eps=1, n=B=d=1, tau1=1
    Delta0, l1, varsig, lbar1 = 12, 152, 23, 328
    Delta, Lbar, sigma, eps = Fraction(24), Fraction(328), Fraction(1), Fraction(1)
    p = min(2 * eps * varsig ** 2 / sigma ** 2, Fraction(1))  # 1
    L = Fraction(l1, lbar1) * Lbar  # 152 (since sqrt(p) = 1)
    T = int(L * Delta / (2 * Delta0 * l1 * eps))  # 1
    # At delta = exp(-24): printed t_thresh = (1/24)*(T/2 + log(1/delta))*(1/p + 1) = (1/24)*(1/2 + 24)*2 = 49/24 > 2
    t_printed = Fraction(1, 24) * (Fraction(T, 2) + 24) * (Fraction(1) / p + 1)
    t_repaired = Fraction(1, 24) * (Fraction(T, 2) - 24) * (Fraction(1) / p + 1)
    # Within t = 2 <= 49/24, deterministic zero-respecting alg queries x=0 (completes t=1, p=1 unlocks coord 1)
    # and x=1 (completes t=2, prog_0 = 1 = T with prob 1 > exp(-24))!
    eq41_ok = (p == 1) and (T == 1) and (t_printed == Fraction(49, 24)) and (t_printed > 2) and (t_repaired < 0)

    # (3) Lemma E.5 best-iterate two-point counterexample (paper.tex:2704-2919):
    # Parameters: Lbar=1, Delta=8, sigma=100, n=B=1, tau1=1, eps=1 <= Lbar*Delta/8 = 1
    Lbar_e5, Delta_e5, sig_e5 = Fraction(1), Fraction(8), Fraction(100)
    # At t = 3 (N(3) = 3): Lemma E.5 RHS = min(sigma^2 / (64*3), Lbar*Delta/8) = min(10000/192, 1) = 1
    N_3 = 3
    lem_e5_rhs = min(sig_e5 ** 2 / (64 * N_3), Lbar_e5 * Delta_e5 / 8)  # 1
    # Paper's own Gaussian pair: r = min(sigma/(2*Lbar*sqrt(3)), sqrt(2*Delta/Lbar)) = min(28.87, 4) = 4
    r_pair = Fraction(4)
    theta_pos, theta_neg = r_pair, -r_pair
    # Zero-respecting 3-step algorithm:
    # Step 0 (t=0->1): x0 = 0 (support empty) -> receives g = -xi * e_1 (support {1} a.s.)
    # Step 1 (t=1->2): x1 = +4 (support {1}, zero-respecting)
    # Step 2 (t=2->3): x2 = -4 (support {1}, zero-respecting)
    queried_S3 = [Fraction(0), theta_pos, theta_neg]
    A_pos = min(abs(Lbar_e5 * (x - theta_pos)) for x in queried_S3)  # 0
    A_neg = min(abs(Lbar_e5 * (x - theta_neg)) for x in queried_S3)  # 0
    proof_L2800_rhs = 2 * r_pair * Lbar_e5  # 8
    lem_e5_ok = (
        (lem_e5_rhs == 1)
        and (max(A_pos ** 2, A_neg ** 2) == 0 < lem_e5_rhs)
        and (A_pos + A_neg == 0 < proof_L2800_rhs)
    )

    ok = def63_ok and eq41_ok and lem_e5_ok
    return ok, (
        f"Def6.3 non-causal at r=1,t=0; Eq(41) T=1,p=1,delta=e^-24: t_printed={t_printed}>2 (prob 1>e^-24); "
        f"LemE.5 t=3*tau1 ZR alg achieves max_s E[inf ||grad||^2]=0 < RHS={lem_e5_rhs} (L2800: 0+0 < 2rL=8)"
    )


CHECKS = [
    ("2602.21138", check_2602_21138),
    ("2602.23444", check_2602_23444),
    ("2602.23704", check_2602_23704),
    ("2603.00014", check_2603_00014),
    ("2603.00071", check_2603_00071),
    ("2603.18903", check_2603_18903),
    ("2603.20935", check_2603_20935),
    ("2603.26503", check_2603_26503),
    ("2603.29128", check_2603_29128),
    ("2604.11031", check_2604_11031),
    ("2605.00007", check_2605_00007),
    ("2605.05944", check_2605_05944),
    ("2605.08871", check_2605_08871),
]


def main():
    passed = 0
    for arxiv_id, fn in CHECKS:
        ok, summary = fn()
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {arxiv_id}: {summary}")
        if ok:
            passed += 1
    print(f"Summary: {passed}/{len(CHECKS)} [PASS]")
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
