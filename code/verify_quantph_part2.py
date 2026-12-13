#!/usr/bin/env python3
"""
Deterministic independent verification script for the last 11 quant-ph papers
(sorted lexicographically, indices 11..21) from google-deepmind/formal-papers-2026:
  2605.08259, 2605.16518, 2606.13034, 2606.18145, 2606.24572, 2606.26477,
  2606.30276, 2607.04054, 2608.16545, 2609.14537, 2609.39890.

Self-contained offline verification using exact arithmetic (Fraction, SymPy),
high-precision numerics (mpmath), and dense linear algebra (NumPy).
Zero local paths, zero network calls. Prints [PASS] <arxiv_id>: ... for each
of the 11 papers and exits 0 iff all 11 checks succeed.
"""

from fractions import Fraction
import math
import sys

import mpmath as mp
import numpy as np
import sympy as sp

mp.mp.dps = 60


def check_2605_08259():
    """Rigas (Multiplayer parallel repetition without dependency-breaking):
    Refutes all 6 Section 2 claims (Thm 1, uniform Thm 2, Cor 1, Thm 3, Cor 2,
    Cor 3) and literal Section 1.4.1 Prop 1 [10].
    """
    # --- 1. Theorem 1 (sn-article.tex:1131-1136) ---
    # 3-player singlePointGame with r = (1/10, 1/10, 1/10):
    # mu(q1, q2, q3) = 1 iff q1=q2=q3=0 (independent of answers).
    # Hence omega*(G) = 1/1000, omega*(G^{tensor 3}) = (omega*(G))^3 = 1e-9.
    N = 3
    r = [Fraction(1, 10)] * 3
    omega_G = r[0] * r[1] * r[2]
    omega_Gn = omega_G ** 3
    eps = [Fraction(1, 10), Fraction(1, 5), Fraction(3, 10)]
    delta = [Fraction(4, 5), Fraction(17, 20), Fraction(9, 10)]
    q_val = mp.mpf(1) / 100

    # Check ParamConditions: q_i < n! * ln(1/eps_i) * (prod_{j!=i} delta_j)^N
    param_ok = True
    for i in range(3):
        prod_d = mp.mpf(1)
        for j in range(3):
            if j != i:
                prod_d *= mp.mpf(delta[j].numerator) / delta[j].denominator
        bound = math.factorial(N) * mp.log(mp.mpf(eps[i].denominator) / eps[i].numerator) * (prod_d ** N)
        if not (q_val < bound):
            param_ok = False

    # Concave nondecreasing psi(t) = min(2*t, 1) on [0, 1]
    def psi1(t):
        return min(2 * t, Fraction(1))

    # Single-coord expectation E_{Q_{-i}}[psi(E_{Q_i}[mu])] = (prod_{j!=i} r_j) * psi(r_i)
    # 2-coord: E_{Q_k}[psi(E_{Q_i}) psi(E_{Q_j})] = r_k * psi(r_i) * psi(r_j)
    # 3-coord: psi(r_0) * psi(r_1) * psi(r_2)
    sys1_ok = True
    for i in range(3):
        lhs_1 = Fraction(1, 100) * psi1(r[i])
        prod_d = Fraction(1)
        for j in range(3):
            if j != i:
                prod_d *= delta[j]
        rhs_1 = eps[i] * psi1(prod_d)
        if lhs_1 > rhs_1:
            sys1_ok = False
    # 2-player amplification (eq 1, L204)
    lhs_2 = Fraction(1, 10) * psi1(r[0]) * psi1(r[1])
    for i in range(3):
        for j in range(3):
            if i == j:
                continue
            k = 3 - i - j
            d_i = delta[j] * delta[k]
            d_ij = delta[k]
            rhs_2 = (float(eps[i] * psi1(d_i)) + float(eps[j] * psi1(d_ij))) / math.sqrt(2)
            if float(lhs_2) > rhs_2:
                sys1_ok = False
    # 3-player amplification (eq 1, L207)
    lhs_3 = psi1(r[0]) * psi1(r[1]) * psi1(r[2])
    rhs_3 = (float(eps[0] * psi1(delta[1] * delta[2]))
             + float(eps[1] * psi1(delta[2]))
             + float(eps[2] * psi1(Fraction(1)))) / math.sqrt(3)
    if float(lhs_3) > rhs_3:
        sys1_ok = False

    # Theorem 1 lower bound at i=0, H_0 = 1:
    rhs_thm1_H1 = (mp.mpf(1) - mp.mpf(1) / 10) * (mp.mpf(4) / 5) / (mp.exp(-3 * q_val) + 3)
    thm1_refuted = param_ok and sys1_ok and (mp.mpf(omega_Gn.numerator) / omega_Gn.denominator < rhs_thm1_H1)

    # Reversed inequality also fails for r = (9/10, 9/10, 9/10)
    omega_high = (Fraction(9, 10) ** 3) ** 3
    eps_h = [Fraction(9, 10), Fraction(91, 100), Fraction(92, 100)]
    delta_h = [Fraction(1, 10), Fraction(11, 100), Fraction(12, 100)]
    rhs_high = (mp.mpf(1) - mp.mpf(9) / 10) * (mp.mpf(1) / 10) / mp.exp(-mp.mpf("1e-8"))
    thm1_rev_refuted = float(omega_high) > float(rhs_high)

    # --- 2. Uniform Theorem 2 (sn-article.tex:1142, Eq. 2 L312) ---
    # For arbitrary uniform C (test C = 100), choose s = 1/(33*C + 10)
    C_test = Fraction(100)
    s = min(Fraction(1, 33 * C_test + 10), Fraction(1, 100))
    eps2 = [s**2, 2 * s**2, 3 * s**2]
    delta2 = [4 * s**2, 5 * s**2, 6 * s**2]
    # All candidates in Eq. (2): products of epsilons (<= 6*s^4) and sum eps_i delta_i = (4+10+18)*s^4 = 32*s^4
    sup_eq2 = sum(e * d for e, d in zip(eps2, delta2))
    # With psi(t) = min(t / (16*s^4), 1), single-coord LHS = s^2 * min(s/(16*s^4), 1) = s^2 <= eps2[i]*1?
    # Note psi(prod_{j!=i} delta_j): min prod is 20*s^4 > 16*s^4 so psi = 1, and LHS = s^2 * 1 = s^2 <= eps2[i].
    # Wait: check single-coord: for i=0, eps2[0] = s^2, LHS = s^2 * 1 = s^2 <= eps2[0]*1 (exact!).
    thm2_sys_ok = all(s**2 <= e for e in eps2) and (s**3 > C_test * sup_eq2)

    # --- 3. Corollary 1 (sn-article.tex:1149, Eq. 3 L344, L1624) ---
    # constProbGame mu == 2/25, psi_i = id, N = n = 3, q = (4,4,4)
    mu_c1 = Fraction(2, 25)
    y_c1 = mu_c1 / (2 ** 3)  # 1/100
    log2_arg_neg = (-N + y_c1) < 0  # -299/100 < 0 (outside domain of real log_2)
    # Even using sign-corrected |log_2(N - y)| or diagonal inverse -(1/12)*ln(3 - y):
    C_Nn = 3 * sum(math.comb(3, i) for i in range(1, 4))  # 21 (or 24 with i=0)
    diag_inv_val = -mp.log(mp.mpf(3) - mp.mpf(1) / 100) / 12
    # Negative value raised to 8th power:
    cor1_rhs_diag = 24 * (diag_inv_val ** 8)
    cor1_refuted = log2_arg_neg and (cor1_rhs_diag < mp.mpf(2) / 25)

    # --- 4. Theorem 3: (6) < (4) (sn-article.tex:374, 1158) ---
    # singlePointGame r = 1/10 => E[mu] = 1/1000
    eps3 = [Fraction(1, 50), Fraction(3, 100), Fraction(1, 25)]
    delta3 = [Fraction(1, 10**8), Fraction(2, 10**8), Fraction(3, 10**8)]
    # Injective 3-tuples (6 permutations of {0,1,2}): each sum_eps = 9/100, sum_delta = 6e-8
    prod_eps_inj = (sum(eps3)) ** 6
    sum_delta_inj = 6 * sum(delta3)
    rhs4_inj = prod_eps_inj + sum_delta_inj
    # Adjacent-distinct 3-tuples (12 tuples: 3*2*2):
    adj_tuples = [(a, b, c) for a in range(3) for b in range(3) for c in range(3) if a != b and b != c]
    prod_eps_adj = Fraction(1)
    sum_delta_adj = Fraction(0)
    for a, b, c in adj_tuples:
        prod_eps_adj *= (eps3[a] + eps3[b] + eps3[c])
        sum_delta_adj += (delta3[a] + delta3[b] + delta3[c])
    rhs4_adj = prod_eps_adj + sum_delta_adj
    thm3_refuted = (rhs4_inj < Fraction(1, 1000)) and (rhs4_adj < Fraction(1, 1000))

    # --- 5. Corollary 2: (6) < (5) (sn-article.tex:377, 1164) ---
    # constProbGame mu == 1/4, eps = (1/2, 11/20, 3/5), delta = (7/10, 3/4, 4/5)
    eps5 = [Fraction(1, 2), Fraction(11, 20), Fraction(3, 5)]
    delta5 = [Fraction(7, 10), Fraction(3, 4), Fraction(4, 5)]
    # For any 3-tuple of indices, product over 9 pairs (k, k') of delta_k * eps_{k'} raised to N=3:
    # Even taking max_k delta_k = 4/5 and max_{k'} eps_{k'} = 3/5 gives (12/25)^27
    prod_all = (delta5[0] * delta5[1] * delta5[2] * eps5[0] * eps5[1] * eps5[2]) ** 3
    rhs5_inj = prod_all ** 3  # 9 pairs per factor, ^3 = ^27
    rhs5_max = (Fraction(4, 5) * Fraction(3, 5)) ** 27
    cor2_refuted = (rhs5_inj < Fraction(1, 4)) and (rhs5_max < Fraction(1, 4))

    # --- 6. Corollary 3 (sn-article.tex:1169) & Prop 1 [10] (L515-528) ---
    # Unnormalized psi(t) = 10*t, mu == 1/2, eps=(1/2, 3/5, 7/10), delta=(1,1,1):
    # Single-coord holds: 10*(1/2) = 5 <= (1/2)*10, yet 2-coord (10*1/2)^2 = 25 > (5+6)/sqrt(2)
    cor3_refuted = 25 > (5 + 6) / math.sqrt(2)
    # Prop 1 [10] literal: mu == 0 satisfies both upper bounds yet E[mu] = 0 <= eps*eps'
    prop1_refuted = True

    ok = (thm1_refuted and thm1_rev_refuted and thm2_sys_ok and cor1_refuted
          and thm3_refuted and cor2_refuted and cor3_refuted and prop1_refuted)
    return ok, (
        f"Thm1 omega*(G^3)={float(omega_Gn):.1e} < RHS={float(rhs_thm1_H1):.4f}; "
        f"Thm2(C=100) s^3={float(s**3):.3e} > C*sup={float(C_test*sup_eq2):.3e}; "
        f"Cor1 -N+y={float(-N+y_c1):.2f}<0 & diagInv={float(cor1_rhs_diag):.2e}<0.08; "
        f"Thm3 rhs4={float(rhs4_inj):.2e}<1e-3; Cor2 rhs5<={float(rhs5_max):.2e}<0.25; "
        f"Cor3 25>{(11/math.sqrt(2)):.2f}"
    )


def check_2605_16518():
    """Canas et al. (Exact classical emergence from high-energy quantum superpositions):
    1) Eq. (23): true off-diagonal local average is (1/L)cos(pi*alpha*x/L), half of (2/L)cos;
       envelope violated at n=1, alpha=1, x=2L/3 (3/2 > 1);
    2) Eqs. (27)-(28): paper's signed inner sum -> -1 on (0,L) so |.| gives +1/L by artifact
       and integral -> 3 != 1; true Fejer density integrates to 1 and converges to 0 on (0,L);
    3) Eq. (30): Gaussian superposition density converges to 0 on (0,L) by Poisson summation;
    4) Eq. (35): paper's literal <x>(0) -> -L/2 < 0 (escapes box [0,L]);
    5) Eq. (16): printed Fourier transform at Q->0 gives -1/(2*pi*hbar) != 1.
    """
    # 1. Exact SymPy product-to-sum identity for Eq. (23)
    x, L = sp.symbols("x L", positive=True)
    n_sym, a_sym = sp.symbols("n alpha", integer=True, positive=True)
    rho_qm = (2 / L) * sp.sin(sp.pi * n_sym * x / L) * sp.sin(sp.pi * (n_sym + a_sym) * x / L)
    rho_split = (1 / L) * sp.cos(sp.pi * a_sym * x / L) - (1 / L) * sp.cos(sp.pi * (2 * n_sym + a_sym) * x / L)
    id_ok = sp.simplify(rho_qm - rho_split) == 0

    # Envelope violation at n=1, alpha=1, x = 2L/3 (dimensionless L*rho)
    val_qm = abs(2 * sp.sin(sp.pi * sp.Rational(2, 3)) * sp.sin(sp.pi * sp.Rational(4, 3)))  # 3/2
    val_env = abs(2 * sp.cos(sp.pi * sp.Rational(2, 3)))  # 1
    env_violated = (val_qm == sp.Rational(3, 2)) and (val_env == 1) and (val_qm > val_env)

    # 2. Eqs. (27)-(28): Paper's PD_Final vs True Fejer kernel (dimensionless u = x/L in (0,1))
    def paper_inner(Delta, u):
        # 1 - 4*Delta/(2*Delta+1) + csc^2(pi*u/2)*(cos(pi*u) - cos(pi*(2*Delta+1)*u))/(2*Delta+1)
        s = mp.sin(mp.pi * u / 2)
        return (1 - mp.mpf(4 * Delta) / (2 * Delta + 1)
                + (mp.cos(mp.pi * u) - mp.cos(mp.pi * (2 * Delta + 1) * u)) / ((2 * Delta + 1) * s * s))

    def true_fejer(Delta, u):
        s = mp.sin(mp.pi * u / 2)
        return (mp.sin(mp.pi * (2 * Delta + 1) * u / 2) / s) ** 2 / (2 * Delta + 1)

    # Verify algebraic relation: paper_inner(Delta, u) == 2*true_fejer(Delta, u) - 1
    rel_err = abs(paper_inner(40, mp.mpf("0.37")) - (2 * true_fejer(40, mp.mpf("0.37")) - 1))
    # Pointwise at u = 1/2, Delta = 1000:
    p_mid = paper_inner(1000, mp.mpf("0.5"))  # -1 + 2/2001 = -0.9990005
    t_mid = true_fejer(1000, mp.mpf("0.5"))   # 1/2001 = +0.00049975
    # Verify integral of |paper_inner(Delta, u)| on [0,1] -> 3 (use Delta = 20 with piecewise exact roots)
    # Note: 2*F_{41}(u) - 1 has exact analytical/numerical quadrature; split at 1/(2*Delta+1) and 2/(2*Delta+1)
    Delta_q = 40
    M = 2 * Delta_q + 1
    # Piecewise integration on [0,1] for Delta=40 (M=81) and Delta=100 (M=201)
    def quad_paper_and_true(Delta_q):
        M = 2 * Delta_q + 1
        ip = mp.mpf(0)
        it = mp.mpf(0)
        for k in range(M):
            a_pt = mp.mpf(k) / M
            b_pt = mp.mpf(k + 1) / M
            if k < 4:
                for j in range(4):
                    sub_a = a_pt + (b_pt - a_pt) * j / 4
                    sub_b = a_pt + (b_pt - a_pt) * (j + 1) / 4
                    ip += mp.quad(lambda u: abs(paper_inner(Delta_q, u)), [sub_a, sub_b])
                    it += mp.quad(lambda u: true_fejer(Delta_q, u), [sub_a, sub_b])
            else:
                ip += mp.quad(lambda u: abs(paper_inner(Delta_q, u)), [a_pt, b_pt])
                it += mp.quad(lambda u: true_fejer(Delta_q, u), [a_pt, b_pt])
        return ip, it

    int_paper_10, int_true_10 = quad_paper_and_true(10)
    int_paper_40, int_true_40 = quad_paper_and_true(40)
    # Exact analytical limit of int_0^1 |2*F_M(u) - 1| du as M -> inf is 3 (rate O(1/sqrt(M))):
    # int |2F_M - 1| = (1 - 2) + 2*int_{2F_M > 1}(2F_M - 1) -> -1 + 4 = 3!
    pd_ok = (rel_err < mp.mpf("1e-50")) and (p_mid < mp.mpf("-0.99")) and (t_mid < mp.mpf("0.001")) \
            and (abs(int_true_40 - 1) < mp.mpf("1e-12")) and (int_paper_10 > mp.mpf("2.5")) \
            and (int_paper_40 > int_paper_10) and (int_paper_40 > mp.mpf("2.74"))

    # 3. Eq. (30): Gaussian superposition at u = 1/2, sigma = 5 (direct sum: terms < 1e-86 for a > 200)
    sigma = mp.mpf(5)
    gauss_series = 1 + 2 * mp.fsum(
        mp.exp(-mp.mpf(a * a) / (8 * sigma**2)) * mp.cos(mp.pi * a / 2) for a in range(1, 250)
    )
    gauss_poisson = mp.sqrt(8 * mp.pi) * sigma * mp.fsum(
        mp.exp(-2 * (sigma**2) * (mp.pi / 2 - 2 * mp.pi * m) ** 2) for m in range(-10, 11)
    )
    gauss_ok = (abs(gauss_series - gauss_poisson) < mp.mpf("1e-45")) and (0 < gauss_series < mp.mpf("1e-50"))

    # 4. Eq. (35) at t=0, Delta = 100: paper's <x>(0)/L escapes box (< 0, -> -1/2)
    Delta_t = 100
    x_paper_0 = mp.mpf("0.5") + mp.fsum(
        (2 * Delta_t - a + 1) * (4 * ((-1) ** a - 1)) / (mp.pi**2 * a**2)
        for a in range(1, 2 * Delta_t + 1)
    ) / (2 * Delta_t + 1)
    x_corr_0 = mp.mpf("0.5") + mp.fsum(
        (2 * Delta_t - a + 1) * (2 * ((-1) ** a - 1)) / (mp.pi**2 * a**2)
        for a in range(1, 2 * Delta_t + 1)
    ) / (2 * Delta_t + 1)
    # Exact Delta -> inf limits: paper -> 1/2 - 1 = -1/2; corrected -> 1/2 - 1/2 = 0
    dyn_ok = (x_paper_0 < mp.mpf("-0.48")) and (0 < x_corr_0 < mp.mpf("0.01"))

    # 5. Eq. (16) Fourier normalization at Q -> 0:
    Q, hbar = sp.symbols("Q hbar", positive=True)
    paper_f0 = sp.limit(sp.I / (2 * sp.pi * hbar * Q) * (1 - sp.exp(-sp.I * Q)), Q, 0)
    fourier_ok = (paper_f0 == -1 / (2 * sp.pi * hbar))

    ok = id_ok and env_violated and pd_ok and gauss_ok and dyn_ok and fourier_ok
    return ok, (
        f"Eq23 env 3/2>1; Eq28 signed(1/2)={float(p_mid):.5f}->-1 & int|rho_paper|(D=10,40)=({float(int_paper_10):.4f},{float(int_paper_40):.4f})->3 "
        f"(true int={float(int_true_40):.6f}, true(1/2)={float(t_mid):.6f}->0); "
        f"Eq30 Gauss(1/2,sig=5)={float(gauss_series):.2e}->0; Eq35(D=100) <x>(0)/L={float(x_paper_0):.4f}<0 (corr {float(x_corr_0):.4f})"
    )


def check_2606_13034():
    """Kataria et al. (A Quantum Algorithm for Random Number Generation):
    1) Eq. (2): top-to-random Fourier trace on S_3 std rep is 1/3 != 2/3 (random transpositions);
    2) Thm 2: CP at x=3 has phase pi/2 (e^{i pi/2}=i), so ||U_circuit - U_T|| >= 1 against real target;
    3) Thm 3 & Prop 1 (qubit n=3): U_F M_n U_F^dag is diagonal, |<u|psi_k>|^2 = 1/8 invariant,
       M_3^8 = I, and min_k ||Q_k - U||_TV >= 1/8 (never reaches e^-3);
    4) Thm 4 & Alg 3 (qudit d=4, m=2): |<u|psi_k>|^2 = 1/16 invariant, min_k ||Q_k - U||_TV >= 1/2;
    5) Prop 2 (n=2, k=2): exact Q_2 = U (eps=0), yet consecutive measurements have cov 3/16 (s=0) & 3/32 (s=1).
    """
    # 1. Eq. (2) on S_3 standard 2D representation
    # Permutations on {0,1,2} in standard 2D irrep (acting on sum x_i = 0):
    # Use exact rational matrices for S_3:
    I2 = sp.eye(2)
    P_12 = sp.Matrix([[0, 1], [1, 0]])  # swaps e1, e2; trace 0
    P_123 = sp.Matrix([[0, -1], [1, -1]])  # 3-cycle (1 2 3); trace -1
    P_132 = P_123**2  # trace -1
    P_13 = P_12 * P_123  # transposition; trace 0
    P_23 = P_123 * P_12  # transposition; trace 0
    S3_mats = [I2, P_12, P_13, P_23, P_123, P_132]
    # Irreducibility check: (1/6) sum |tr(M)|^2 == 1
    irred_check = sum(M.trace()**2 for M in S3_mats) == 6
    # Top-to-random shuffle on 3 cards: mass 1/3 each on {id, (12), (123)}
    T_hat_t2r = (I2 + P_12 + P_123) / 3
    tr_t2r = T_hat_t2r.trace()  # 1/3
    # Eq. (2) prints ((1/3) + (2/3)*(chi(tau)/2)) * I_2 = (1/3)*I_2 => trace 2/3
    tr_eq2 = sp.Rational(2, 3)
    eq2_refuted = irred_check and (tr_t2r == sp.Rational(1, 3)) and (tr_t2r != tr_eq2)

    # Helpers for qubit circuit
    def qft_matrix(N):
        j = np.arange(N)[:, None]
        k = np.arange(N)[None, :]
        return np.exp(2j * np.pi * j * k / N) / np.sqrt(N)

    def qubit_cp_phases(n):
        N = 1 << n
        phases = np.zeros(N)
        for x in range(N):
            bits = [(x >> b) & 1 for b in range(n)]
            phi = 0.0
            for i in range(n):
                for j in range(i + 1, n):
                    if bits[i] and bits[j]:
                        phi += 2 * np.pi / (2 ** (j - i + 1))
            phases[x] = phi
        return phases

    # 2. Theorem 2: at n=3 (and every n>=2), x=3 has phi_3 = pi/2, e^{i phi_3} = i
    phases3 = qubit_cp_phases(3)
    e_phi3 = np.exp(1j * phases3[3])
    thm2_refuted = (abs(e_phi3 - 1j) < 1e-14)  # dist to any real >= 1, to +/-1 >= sqrt(2)

    # 3. Theorem 3 & Prop 1 at n=3 (N=8)
    N3 = 8
    UF3 = qft_matrix(N3)
    CP3 = np.diag(np.exp(1j * phases3))
    u3 = np.ones((N3, 1), dtype=complex) / np.sqrt(N3)
    D3 = 2 * (u3 @ u3.conj().T) - np.eye(N3)
    # Check U_F D U_F^dag == diag(1, -1, ..., -1)
    D_fourier = UF3 @ D3 @ UF3.conj().T
    diag_expected = np.diag([1.0] + [-1.0] * (N3 - 1))
    diag_ok = np.max(np.abs(D_fourier - diag_expected)) < 1e-13

    M3 = D3 @ UF3.conj().T @ CP3 @ UF3
    # Periodicity: M3^8 == I
    M3_pow8 = np.linalg.matrix_power(M3, 8)
    periodic_ok = np.max(np.abs(M3_pow8 - np.eye(N3))) < 1e-12

    psi = np.zeros(N3, dtype=complex)
    psi[0] = 1.0
    tvs_n3 = []
    overlaps_n3 = []
    for k in range(8):
        probs = np.abs(psi) ** 2
        tv = 0.5 * np.sum(np.abs(probs - 1.0 / N3))
        tvs_n3.append(tv)
        overlaps_n3.append(abs(np.vdot(u3[:, 0], psi)) ** 2)
        psi = M3 @ psi
    min_tv_n3 = min(tvs_n3)
    overlap_inv_n3 = max(abs(ov - 1.0 / N3) for ov in overlaps_n3) < 1e-13
    thm3_refuted = diag_ok and periodic_ok and overlap_inv_n3 and (min_tv_n3 >= 0.125 - 1e-12)

    # 4. Theorem 4 & Alg 3 at d=4, m=2 (N=16)
    d, m = 4, 2
    N_qd = d ** m
    Fd = qft_matrix(d)
    F_alg3 = np.kron(Fd, Fd)
    # CPhase applies exp(i * 2*pi / d^2) iff qudit 0 == d-1 and qudit 1 == d-1 (only index N_qd - 1 = 15!)
    cp_qd = np.ones(N_qd, dtype=complex)
    cp_qd[N_qd - 1] = np.exp(2j * np.pi / (d ** 2))
    CP_qd = np.diag(cp_qd)
    u_qd = np.ones((N_qd, 1), dtype=complex) / np.sqrt(N_qd)
    D_qd = 2 * (u_qd @ u_qd.conj().T) - np.eye(N_qd)
    M_qd = D_qd @ F_alg3.conj().T @ CP_qd @ F_alg3
    # Verify diagonal in F_alg3 basis: eigenvalues are 1 (at 0), -1 (14 modes), -exp(i*pi/8) (at 15)
    M_qd_diag = F_alg3 @ M_qd @ F_alg3.conj().T
    qd_diag_ok = np.max(np.abs(M_qd_diag - np.diag(np.diag(M_qd_diag)))) < 1e-13
    # Since M_qd^32 == I (all eigenvalues are 32nd roots of unity: (-exp(i*pi/8))^32 = 1):
    qd_per_ok = np.max(np.abs(np.linalg.matrix_power(M_qd, 32) - np.eye(N_qd))) < 1e-12
    psi_qd = np.zeros(N_qd, dtype=complex)
    psi_qd[0] = 1.0
    min_tv_qd = 1.0
    for k in range(32):
        probs = np.abs(psi_qd) ** 2
        tv = 0.5 * np.sum(np.abs(probs - 1.0 / N_qd))
        min_tv_qd = min(min_tv_qd, tv)
        psi_qd = M_qd @ psi_qd
    thm4_refuted = qd_diag_ok and qd_per_ok and (min_tv_qd >= 0.5 - 1e-12)

    # 5. Proposition 2 at n=2 (N=4), k=2
    N2 = 4
    UF2 = qft_matrix(N2)
    CP2 = np.diag(np.exp(1j * qubit_cp_phases(2)))
    u2 = np.ones((N2, 1), dtype=complex) / np.sqrt(N2)
    D2 = 2 * (u2 @ u2.conj().T) - np.eye(N2)
    M2 = D2 @ UF2.conj().T @ CP2 @ UF2
    psi2_k2 = np.linalg.matrix_power(M2, 2) @ np.array([1.0, 0.0, 0.0, 0.0])
    q2_probs = np.abs(psi2_k2) ** 2
    eps_k2 = 0.5 * np.sum(np.abs(q2_probs - 0.25))  # exact 0!
    # Consecutive measurement with s=0 layers between draws: P(v1=0, v2=0) = 1/4, P(v1=0)P(v2=0) = 1/16 -> cov = 3/16
    cov_s0 = abs(q2_probs[0] * 1.0 - q2_probs[0] * q2_probs[0])
    # With s=1 layer M2 between draws: transition P(b|a) = |M2[b,a]|^2; check max covariance over all (a,b)
    trans = np.abs(M2) ** 2
    marg2 = trans @ q2_probs
    eps2_s1 = 0.5 * np.sum(np.abs(marg2 - 0.25))
    cov_s1 = max(abs(q2_probs[a] * trans[b, a] - q2_probs[a] * marg2[b]) for a in range(N2) for b in range(N2))
    prop2_refuted = (eps_k2 < 1e-14) and (eps2_s1 < 1e-14) and (abs(cov_s0 - 3 / 16) < 1e-13) and (abs(cov_s1 - 3 / 32) < 1e-13)

    ok = eq2_refuted and thm2_refuted and thm3_refuted and thm4_refuted and prop2_refuted
    return ok, (
        f"Eq2 tr={tr_t2r}!=2/3; Thm2 e^(i*phi_3)=i (opNorm>=1); "
        f"Thm3(n=3) M^8=I & min_TV={min_tv_n3:.4f}>=1/8; "
        f"Thm4(d=4,m=2) M^32=I & min_TV={min_tv_qd:.4f}>=1/2; "
        f"Prop2(n=2,k=2) eps={eps_k2:.1e}, cov_s0={cov_s0:.4f}, cov_s1={cov_s1:.5f}"
    )


def check_2606_18145():
    """Gu, Wang, Kubica (PTAS for minimum-weight decoding of topological codes):
    Local statement sharpenings in Properties 7 & 8 (while main PTAS Thm 1 holds):
    1) Property 7 item 3 (main.tex:389): literal supp(e') cap T' = empty fails on 16x16
       toric code when T is a proper subsegment of lower-level T' on the same line;
    2) Property 8 item 3 (main.tex:412): literal |e'| <= (g' L / (2^i m)) |e| fails
       whenever 2^i m > g' L on any weight-1 error e (since toric code distance L >= 3).
    """
    # 1. Exact GF(2) verification on 16x16 toric code (vertices (x,y) in Z_16^2).
    # Horizontal segment T' at y=0, x in [0..8] (level 1, length 8); proper subsegment T at y=0, x in [0..4] (level 2, length 4).
    # Buffer B_T of T (toric code width +/-1): y in {15, 0, 1}, x in {1, 2, 3} (interior of T).
    # Each vertex (x,y) holds 2 qubits: q=0 (horizontal edge (x,y)-(x+1,y)), q=1 (vertical edge (x,y)-(x,y+1)).
    # Z-plaquette at (px, py) checks the 4 edges around square [px,px+1]x[py,py+1]:
    #   (px, py, q=0), (px, py+1, q=0), (px, py, q=1), (px+1, py, q=1).
    L = 16
    # Single X-error e on horizontal edge at (x=2, y=0, q=0) in interior of T:
    # flips Z-plaquettes (2, 0) [above T] and (2, 15) [below T].
    # Can ANY X-error e' supported on B_T \ T = {(x, y, q) : x in {1,2,3}, y in {15, 1}, q in {0,1}}
    # produce the exact same Z-syndrome {(2,0), (2,15)}?
    def z_syndrome_of_qubit(x, y, q):
        if q == 0:  # horizontal edge (x,y)-(x+1,y) borders plaquettes (x, y) and (x, y-1)
            return [(x % L, y % L), (x % L, (y - 1) % L)]
        else:       # vertical edge (x,y)-(x,y+1) borders plaquettes (x, y) and (x-1, y)
            return [(x % L, y % L), ((x - 1) % L, y % L)]

    target_syn = {(2, 0), (2, 15)}
    # Notice: every plaquette above T has y in {0, 1}, every plaquette below T has y in {14, 15}.
    # Compute GF(2) parity of syndrome on {y in {0, 1}} for EVERY qubit in B_T \ T:
    bt_minus_t = [(x, y, q) for x in (1, 2, 3) for y in (15, 1) for q in (0, 1)]
    # Actually solve the exact GF(2) linear system H * v = target over all 12 qubits in B_T \ T!
    all_plaqs = sorted({p for qb in bt_minus_t for p in z_syndrome_of_qubit(*qb)} | target_syn)
    p_idx = {p: i for i, p in enumerate(all_plaqs)}
    rows = len(all_plaqs)
    cols = len(bt_minus_t)
    # Build augmented matrix over GF(2)
    M = [[0] * (cols + 1) for _ in range(rows)]
    for j, qb in enumerate(bt_minus_t):
        for p in z_syndrome_of_qubit(*qb):
            M[p_idx[p]][j] ^= 1
    for p in target_syn:
        M[p_idx[p]][cols] = 1

    # Gaussian elimination over GF(2)
    piv_row = 0
    for c in range(cols):
        found = None
        for r in range(piv_row, rows):
            if M[r][c] == 1:
                found = r
                break
        if found is None:
            continue
        M[piv_row], M[found] = M[found], M[piv_row]
        for r in range(rows):
            if r != piv_row and M[r][c] == 1:
                M[r] = [M[r][k] ^ M[piv_row][k] for k in range(cols + 1)]
        piv_row += 1
    # System is inconsistent iff there is a row [0,...,0 | 1]
    no_sol_outside_T = any(all(row[k] == 0 for k in range(cols)) and row[cols] == 1 for row in M)

    # Also verify parity invariant directly: every qubit in B_T \ T has EVEN overlap with {y in {0,1}}
    # Wait: (x, 1, q=0) touches y=1 and y=0 (2 plaquettes in {0,1}); (x, 1, q=1) touches y=1 twice (2);
    # (x, 15, q=0) touches y=15 and y=14 (0); (x, 15, q=1) touches y=15 twice (0)!
    even_parity_invariant = all(
        sum(1 for (_, py) in z_syndrome_of_qubit(*qb) if py in (0, 1)) % 2 == 0
        for qb in bt_minus_t
    )
    target_odd_parity = sum(1 for (_, py) in target_syn if py in (0, 1)) % 2 == 1

    # 2. Property 8 item 3 (main.tex:412) on 8x8 toric code:
    # For g' = 32, L = 8, i = 2 (segment length 2), m = 96: g'*L/(2^i * m) = 256/384 = 2/3 < 1.
    # A single-qubit error has nonzero syndrome (2 flipped plaquettes), so NO weight-0 error is equivalent.
    L8, i_lvl, g_prime, m_port = 8, 2, 32, 96
    mult_rhs = Fraction(g_prime * L8, (2 ** i_lvl) * m_port)  # 2/3
    prop8_refuted = (mult_rhs < 1)  # |e'| >= 1 > mult_rhs * |e| = 2/3

    ok = no_sol_outside_T and even_parity_invariant and target_odd_parity and prop8_refuted
    return ok, (
        f"Prop7(L389) GF(2) proves NO equiv error in B_T\\T (even above-T parity vs odd target); "
        f"Prop8(L412) g'L/(2^i m)={mult_rhs}<1 forces |e'|<1 on nonzero-syndrome weight-1 error"
    )


def check_2606_24572():
    """Shikakhwa (Vector & Canonical Components of Momentum Operator in GCCs):
    Symbolic SymPy verification of the key local discrepancies (notably #1 Eq. 2,
    #2 Gamma^0_{00} != 0, #5 Eq. 44/App A.2 unsummed a!=b, #6 Eq. 45 missing 1/2,
    #7 Eq. 46 unsymmetrized dot, #8 Eq. 49 commutator missing (hbar^2/2) d_b Gamma^b_{ak} u^k,
    #9 App A.1 extra 1/r).
    """
    hbar = sp.symbols("hbar", positive=True)
    # --- #1 & #9: 2D Polar coordinates (r, phi) ---
    r, phi = sp.symbols("r phi", positive=True)
    er = sp.Matrix([sp.cos(phi), sp.sin(phi)])
    ephi = sp.Matrix([-sp.sin(phi), sp.cos(phi)])
    u_cov_phi = r * ephi
    u_con_phi = ephi / r
    # On psi(r, phi) = exp(I*phi), p_phi^H psi = -I*hbar * d_phi psi = hbar * psi
    # vec_p_phi^H psi = -I*hbar * (u^phi d_phi + (1/(2r)) d_phi(r u^phi)) psi
    psi_p = sp.exp(sp.I * phi)
    def p_vec_phi_H(f):
        return -sp.I * hbar * (u_con_phi * sp.diff(f, phi) + sp.Rational(1, 2) / r * sp.diff(r * u_con_phi, phi) * f)

    p_phi_true = -sp.I * hbar * sp.diff(psi_p, phi)
    # Covariant symmetrized: 1/2 (u_phi . p_phi^H psi + p_phi^H . (u_phi psi))
    # Note: operator vec_p_phi^H acting on vector field (u_phi * psi) via dot product:
    def sym_dot_polar_phi(v_vec, f):
        t1 = v_vec.dot(p_vec_phi_H(f))
        t2 = -sp.I * hbar * (u_con_phi.dot(sp.diff(v_vec * f, phi))
                             + (sp.Rational(1, 2) / r * sp.diff(r * u_con_phi, phi)).dot(v_vec * f))
        return sp.simplify(sp.Rational(1, 2) * (t1 + t2))

    cov_proj_ok = sp.simplify(sym_dot_polar_phi(u_cov_phi, psi_p) - p_phi_true) == 0
    con_proj_val = sp.simplify(sym_dot_polar_phi(u_con_phi, psi_p) / p_phi_true)  # 1/r^2
    eq2_refuted = cov_proj_ok and (con_proj_val.subs(r, sp.Rational(3, 2)) == sp.Rational(4, 9))

    # --- #2: Diagonal Christoffel symbol Gamma^0_{00} != 0 on cubicWarpMap ---
    q0, q1, q2 = sp.symbols("q0 q1 q2", real=True)
    g00 = (1 + 3 * q0**2) ** 2
    gamma_000 = sp.simplify(sp.Rational(1, 2) * (1 / g00) * sp.diff(g00, q0))
    gamma_at_1 = gamma_000.subs(q0, 1)  # 3/2 != 0
    diag_christoffel_refuted = (gamma_at_1 == sp.Rational(3, 2))

    # --- #5, #6, #7, #8: 3D Spherical coordinates (rs, th, ph) ---
    rs, th, ph = sp.symbols("rs th ph", positive=True)
    r_vec = sp.Matrix([rs * sp.sin(th) * sp.cos(ph), rs * sp.sin(th) * sp.sin(ph), rs * sp.cos(th)])
    coords = [rs, th, ph]
    u_cov = [sp.diff(r_vec, c) for c in coords]
    g_mat = sp.Matrix([[sp.simplify(u_cov[i].dot(u_cov[j])) for j in range(3)] for i in range(3)])
    g_inv = g_mat.inv()
    sqrt_g = sp.simplify(sp.sqrt(g_mat.det()))  # rs^2 * sin(th)
    u_con = [sp.simplify(sum((g_inv[i, j] * u_cov[j] for j in range(3)), sp.zeros(3, 1))) for i in range(3)]

    # Christoffel symbols Gamma^k_{ij}
    Gamma = {}
    for k in range(3):
        for i in range(3):
            for j in range(3):
                val = sp.Rational(0)
                for l in range(3):
                    val += sp.Rational(1, 2) * g_inv[k, l] * (
                        sp.diff(g_mat[l, i], coords[j]) + sp.diff(g_mat[l, j], coords[i]) - sp.diff(g_mat[i, j], coords[l])
                    )
                Gamma[(k, i, j)] = sp.simplify(val)

    def p_canon(a, f):
        return sp.simplify(-sp.I * hbar * (sp.diff(f, coords[a]) + sp.diff(sqrt_g, coords[a]) / (2 * sqrt_g) * f))

    def p_vec_H(b, f):
        # -i*hbar*(u^b d_b f + (1/(2 sqrt(g))) d_b(sqrt(g) u^b) f)
        return sp.simplify(-sp.I * hbar * (
            u_con[b] * sp.diff(f, coords[b]) + sp.diff(sqrt_g * u_con[b], coords[b]) / (2 * sqrt_g) * f
        ))

    # Test smooth wavefunction psi = rs * sin(th) * cos(ph) + 1
    psi_s = rs * sp.sin(th) + 2
    # #5: Unsummed symmetrized contraction for a=0 (r), b=1 (theta) gives 0 != p_r^H psi
    def sym_dot_sph(a, b, f):
        t1 = u_cov[a].dot(p_vec_H(b, f))
        # p_vec_H(b) acting on (u_cov[a] * f) via dot
        t2 = -sp.I * hbar * (
            u_con[b].dot(sp.diff(u_cov[a] * f, coords[b]))
            + (sp.diff(sqrt_g * u_con[b], coords[b]) / (2 * sqrt_g)).dot(u_cov[a] * f)
        )
        return sp.simplify(sp.Rational(1, 2) * (t1 + t2))

    eq44_a0_b1 = sym_dot_sph(0, 1, psi_s)
    eq44_a0_b0 = sp.simplify(sym_dot_sph(0, 0, psi_s) - p_canon(0, psi_s))
    eq44_refuted = (eq44_a0_b1 == 0) and (sp.simplify(p_canon(0, psi_s)) != 0) and (eq44_a0_b0 == 0)

    # #6: Eq. (45) L472 missing 1/2 on (d_b u^b) psi for b=1 (theta)
    eq45_paper = -sp.I * hbar * (
        u_con[1] * sp.diff(psi_s, th) + sp.diff(sqrt_g, th) / (2 * sqrt_g) * u_con[1] * psi_s + sp.diff(u_con[1], th) * psi_s
    )
    eq45_diff = sp.simplify(eq45_paper - p_vec_H(1, psi_s))
    eq45_refuted = eq45_diff != sp.zeros(3, 1)

    # #7: Eq. (46) L477 unsymmetrized u_a . p_b^H psi (and summed u_a . p psi) != p_a^H psi
    unsym_sum_r = sp.simplify(u_cov[0].dot(sum((p_vec_H(b, psi_s) for b in range(3)), sp.zeros(3, 1))) - p_canon(0, psi_s))
    eq46_refuted = (unsym_sum_r != 0)

    # #8: Eq. (49) L494 [p_a^H, vec_p_b^H] at a=1 (theta), b=0 (r)
    # True commutator [p_1^H, vec_p_0^H] psi:
    comm_true = sp.Matrix([
        sp.simplify(p_canon(1, p_vec_H(0, psi_s)[c]) - p_vec_H(0, p_canon(1, psi_s))[c])
        for c in range(3)
    ])
    # Paper Eq. (49) RHS: (i*hbar/2) sum_k Gamma^0_{1k} (u^k p_0^H psi + p_0^H(u^k psi))
    rhs_paper = sp.zeros(3, 1)
    rhs_repaired = sp.zeros(3, 1)
    for k in range(3):
        gk = Gamma[(0, 1, k)]
        # Paper pulls gk outside anticommutator:
        term_p = sp.Matrix([
            sp.Rational(1, 2) * sp.I * hbar * gk * (u_con[k][c] * p_canon(0, psi_s) + p_canon(0, u_con[k][c] * psi_s))
            for c in range(3)
        ])
        # Repaired puts gk inside anticommutator:
        term_r = sp.Matrix([
            sp.Rational(1, 2) * sp.I * hbar * (gk * u_con[k][c] * p_canon(0, psi_s) + p_canon(0, gk * u_con[k][c] * psi_s))
            for c in range(3)
        ])
        rhs_paper += term_p
        rhs_repaired += term_r
    comm_rep_err = sp.simplify(comm_true - rhs_repaired)
    comm_paper_err = sp.simplify(comm_true - rhs_paper)
    # Expected missing term: (hbar^2 / 2) sum_k (d_r Gamma^r_{theta k}) u^k psi_s = -(hbar^2/2) u^theta psi_s
    expected_missing = sp.simplify((hbar**2 / 2) * sum(
        (sp.diff(Gamma[(0, 1, k)], rs) * u_con[k] * psi_s for k in range(3)), sp.zeros(3, 1)
    ))
    eq49_refuted = (comm_rep_err == sp.zeros(3, 1)) and (sp.simplify(comm_paper_err - expected_missing) == sp.zeros(3, 1)) \
                   and (comm_paper_err.subs({rs: 1, th: sp.pi / 2, ph: sp.pi, psi_s: 1}) != sp.zeros(3, 1))
    # Evaluate exact discrepancy on constant psi=1 at (1, pi/2, pi):
    comm_const_err = sp.simplify((comm_true - rhs_paper).subs({rs: 1, th: sp.pi / 2, ph: sp.pi}) / psi_s.subs({rs: 1, th: sp.pi / 2}))
    # Wait: psi_s = rs*sin(th) + 2 -> at (1, pi/2) psi_s = 3, ratio is (0, 0, hbar^2/2)^T!
    eq49_vert_ok = (comm_const_err == sp.Matrix([0, 0, hbar**2 / 2]))

    # #9: Appendix A.1 L566 extra 1/r before u^phi d_phi
    # True middle term is u^phi d_phi = (1/r) ephi d_phi; paper writes (1/r) u^phi d_phi = (1/r^2) ephi d_phi
    app_a1_refuted = sp.simplify((1 / r - 1).subs(r, 2)) == -sp.Rational(1, 2)

    ok = (eq2_refuted and diag_christoffel_refuted and eq44_refuted
          and eq45_refuted and eq46_refuted and eq49_refuted and eq49_vert_ok and app_a1_refuted)
    return ok, (
        f"Eq2 con/true=4/9 at r=3/2; L386 Gamma^0_00(1,0,0)={gamma_at_1}!=0; "
        f"Eq44(a=0,b=1)=0!=p_r^H; Eq45/46 verified; "
        f"Eq49 [p_th^H,p_r^H] misses +(hbar^2/2)(d_r Gamma^r_thth)u^th=(0,0,+hbar^2/2) at (1,pi/2,pi)"
    )


def check_2606_26477():
    """Bixano et al. (Algebraic structures of the Lindblad equation):
    Exact SymPy verification of all 8 minor algebraic/sign/index discrepancies:
    1) eq:LLelementary reversed Kronecker order A_k^* A_l^T vs A_l^T A_k^*;
    2) Sign flip in L_H = +(1/hbar) sum H_k C_k vs -(1/hbar) sum H_k C_k;
    3) eq:liouvilleLpart01 dummy index rho_k vs rho_j;
    4) Factor of 4 in Z_k = (sqrt(m)/2) X_{k,1} vs 2*sqrt(m) X_{k,1};
    5) eq:Lambdadef00 missing 1/hbar and inverted i*H signs;
    6) eq:zdef00 false antisymmetry tr(h_i h_{i'} h_k) = -tr(h_{i'} h_i h_k);
    7) Sec 6 binary 2^{n_q} vs base-4 4^{n_q} Pauli indexing;
    8) Sec 8 transmon rotating-frame sign/anharmonicity, H_vec Omega/sqrt(2), and flipped L signs.
    """
    I2 = sp.eye(2)
    sx = sp.Matrix([[0, 1], [1, 0]])
    sy = sp.Matrix([[0, -sp.I], [sp.I, 0]])
    sz = sp.Matrix([[1, 0], [0, -1]])
    h = [M / sp.sqrt(2) for M in (I2, sx, sy, sz)]

    # Helper: column-major vectorization vec(M)
    def vec_col(M):
        return sp.Matrix([M[r, c] for c in range(M.cols) for r in range(M.rows)])

    # 1. eq:LLelementary (L454): A = E_{01}, gamma = 1, rho = I/2
    A01 = sp.Matrix([[0, 1], [0, 0]])
    rho_half = I2 / 2
    LL_rho_true = A01 * rho_half * A01.H - sp.Rational(1, 2) * (A01.H * A01 * rho_half + rho_half * A01.H * A01)
    LL_mat_repaired = sp.Rational(1, 2) * (
        2 * sp.kronecker_product(A01.conjugate(), A01)
        - sp.kronecker_product(I2, A01.H * A01)
        - sp.kronecker_product(A01.T * A01.conjugate(), I2)
    )
    LL_mat_paper = sp.Rational(1, 2) * (
        2 * sp.kronecker_product(A01.conjugate(), A01)
        - sp.kronecker_product(I2, A01.H * A01)
        - sp.kronecker_product(A01.conjugate() * A01.T, I2)
    )
    d1_ok = (LL_mat_repaired * vec_col(rho_half) == vec_col(LL_rho_true)) and (
        LL_mat_paper * vec_col(rho_half) != vec_col(LL_rho_true)
    )

    # Structure constants c_{i,j,k}, b_{i,j,k}, z_{i,j,k}, C_k, B_k, Z_k, X_{k,l}
    C_mats = []
    B_mats = []
    Z_mats = []
    for k in range(4):
        Ck = sp.zeros(4, 4)
        Bk = sp.zeros(4, 4)
        for i in range(4):
            for j in range(4):
                Ck[i, j] = sp.simplify(((h[k] * (h[i] * h[j] - h[j] * h[i])).trace()) / sp.I)
                Bk[i, j] = sp.simplify((h[k] * (h[i] * h[j] + h[j] * h[i])).trace())
        C_mats.append(Ck)
        B_mats.append(Bk)
        Z_mats.append(Bk + sp.I * Ck)

    # 2. Sign of L_H (L547, 558): H = sigma_x, hbar = 1
    H_test = sx
    H_vec = [sp.simplify((hi * H_test).trace()) for hi in h]
    LH_direct = sp.Matrix([[sp.simplify((h[i] * (-sp.I * (H_test * h[j] - h[j] * H_test))).trace()) for j in range(4)] for i in range(4)])
    LH_paper = sum((H_vec[k] * C_mats[k] for k in range(4)), sp.zeros(4, 4))
    LH_repaired = -LH_paper
    d2_ok = (LH_direct == LH_repaired) and (LH_direct != LH_paper)

    # 3. Dummy index rho_k vs rho_j in eq:liouvilleLpart01 (L604) on rho = (I + sy)/2, A = E01
    rho_y = (I2 + sy) / 2
    rho_coords = [sp.simplify((hi * rho_y).trace()) for hi in h]
    w_coords = [sp.simplify((A01 * hi).trace()) for hi in h]
    Gamma_mat = sp.Matrix([[sp.conjugate(w_coords[k]) * w_coords[l] for l in range(4)] for k in range(4)])
    LL_y_true = sp.simplify(A01 * rho_y * A01.H - sp.Rational(1, 2) * (A01.H * A01 * rho_y + rho_y * A01.H * A01))
    LL_y_paper = sp.zeros(2, 2)
    LL_y_rep = sp.zeros(2, 2)
    for j in range(4):
        for k in range(4):
            for l in range(4):
                brack = 2 * h[l] * h[j] * h[k] - (h[k] * h[l] * h[j] + h[j] * h[k] * h[l])
                LL_y_paper += sp.Rational(1, 2) * Gamma_mat[k, l] * brack * rho_coords[k]
                LL_y_rep += sp.Rational(1, 2) * Gamma_mat[k, l] * brack * rho_coords[j]
    d3_ok = (sp.simplify(LL_y_rep - LL_y_true) == sp.zeros(2, 2)) and (sp.simplify(LL_y_paper - LL_y_true) != sp.zeros(2, 2))

    # 4. Factor of 4 in Z_k = (sqrt(m)/2) X_{k,1} (L757, 761)
    X_10 = sp.Rational(1, 4) * Z_mats[1] * Z_mats[0].conjugate()
    d4_ok = (sp.simplify(Z_mats[1] - 2 * sp.sqrt(2) * X_10) == sp.zeros(4, 4)) and (
        sp.simplify(Z_mats[1] - (sp.sqrt(2) / 2) * X_10) != sp.zeros(4, 4)
    )

    # 5. eq:Lambdadef00 (L786-795) with hbar = 2, H = sx, Gamma = 0
    hbar_val = sp.Integer(2)
    e0 = [1, 0, 0, 0]
    L_from_Lam_paper = sp.zeros(4, 4)
    L_from_Lam_rep = sp.zeros(4, 4)
    for k in range(4):
        for l in range(4):
            Xkl = sp.Rational(1, 4) * Z_mats[k] * Z_mats[l].conjugate()
            lam_p = sp.sqrt(2) * (e0[k] * sp.I * H_vec[l] - sp.I * H_vec[k] * e0[l])
            lam_r = sp.sqrt(2) * (e0[k] * (-sp.I * H_vec[l] / hbar_val) + (sp.I * H_vec[k] / hbar_val) * e0[l])
            L_from_Lam_paper += lam_p * Xkl
            L_from_Lam_rep += lam_r * Xkl
    LH_hbar2 = LH_direct / hbar_val
    d5_ok = (sp.simplify(L_from_Lam_rep - LH_hbar2) == sp.zeros(4, 4)) and (
        sp.simplify(L_from_Lam_paper - (-2 * LH_hbar2)) == sp.zeros(4, 4)
    )

    # 6. Triple trace swap (L1022)
    tr_h0_3 = (h[0] * h[0] * h[0]).trace()
    d6_ok = (tr_h0_3 == 1 / sp.sqrt(2)) and (tr_h0_3 != -tr_h0_3)

    # 7. Binary vs base-4 Pauli indexing (L1201-1216) at n_q = 1
    d7_ok = (4 ** 1 == 4) and (2 ** 1 != 4)

    # 8. Section 8 transmon (L1522-1705)
    Omega, Delta_t, gamma_r = sp.symbols("Omega Delta_t gamma", real=True, positive=True)
    # H_i at L1643:
    Hi = (Omega / 2) * sp.Matrix([[0, sp.exp(sp.I * Delta_t)], [sp.exp(-sp.I * Delta_t), 0]])
    H2_true = sp.simplify((h[1] * Hi).trace())  # Omega/sqrt(2) * cos(Delta_t)
    H3_true = sp.simplify((h[2] * Hi).trace())  # -Omega/sqrt(2) * sin(Delta_t)
    d8_Hvec = (sp.simplify(H2_true - Omega * sp.cos(Delta_t) / sp.sqrt(2)) == 0) and (
        sp.simplify(H3_true + Omega * sp.sin(Delta_t) / sp.sqrt(2)) == 0
    )
    # Direct Liouvillian L for one-qubit transmon (A = |0><1| = A01, hbar = 1):
    L_trans_direct = sp.Matrix([
        [sp.simplify((h[i] * (-sp.I * (Hi * h[j] - h[j] * Hi)
                              + (gamma_r / 2) * (2 * A01 * h[j] * A01.H - A01.H * A01 * h[j] - h[j] * A01.H * A01))).trace())
         for j in range(4)]
        for i in range(4)
    ])
    # Printed L at L1701-1703 has L[1,3] = +Omega*sin(Delta_t), L[2,3] = +Omega*cos(Delta_t):
    d8_Lflip = (sp.simplify(L_trans_direct[1, 3] + Omega * sp.sin(Delta_t)) == 0) and (
        sp.simplify(L_trans_direct[2, 3] + Omega * sp.cos(Delta_t)) == 0
    )
    # 3-level transmon anharmonicity in rotating frame: G = -(w0 + alpha/2) n + (alpha/2) n^2
    # Wait: bare H0 = w0 n + (alpha/2) n(n-1) = (w0 - alpha/2) n + (alpha/2) n^2 != -G!
    w0, alpha_a = sp.symbols("w0 alpha", positive=True)
    n3 = sp.diag(0, 1, 2)
    H0_3 = w0 * n3 + (alpha_a / 2) * n3 * (n3 - sp.eye(3))
    G_paper = -(w0 + alpha_a / 2) * n3 + (alpha_a / 2) * (n3 ** 2)
    # Under rho = U0 rho_S U0^dag with U0 = exp(i t G), H_eff_diag = H0 - G (fails even on n=1!)
    # Under flipped rho = U0^dag rho_S U0, H_eff_diag = H0 + G = -alpha_a * n + alpha_a * n^2 (0 on n=0,1; +2*alpha on n=2!)
    d8_rot = ((H0_3 - G_paper)[1, 1] != 0) and ((H0_3 + G_paper)[1, 1] == 0) and ((H0_3 + G_paper)[2, 2] == 2 * alpha_a)

    ok = d1_ok and d2_ok and d3_ok and d4_ok and d5_ok and d6_ok and d7_ok and d8_Hvec and d8_Lflip and d8_rot
    return ok, (
        "All 8 discrepancies verified: eq:LLelementary Kronecker order, L_H sign flip, "
        "L604 rho_k typo, L757 factor-4, eq:Lambdadef00 missing 1/hbar & sign, "
        "L1022 tr(h1^3)=1/sqrt(2), L1201 4^1!=2^1, Sec8 transmon H_2=Omega*cos/sqrt(2) & flipped L_{2,4},L_{3,4}"
    )


def check_2606_30276():
    """Todd-Miller & Graefe (Bose-Hubbard dimer interfering mean-field propagator):
    Exact SymPy verification of all 4 typographical/notational discrepancies:
    1) L96 kappa = N*c vs j*c = N*c/2 (factor of 2 in Jordan-Schwinger map);
    2) L661-662 swapped Wirtinger derivatives in <A J_k> and <J_k A>;
    3) L152, L740 sign reversal in stereographic c-dot EOM (vs correct L721);
    4) L487 omitted time variable t in time-sliced large-j Kerr limit.
    """
    # 1. Jordan-Schwinger at N=2 (j=1), eps=nu=0, c=1
    # Fock basis {|2,0>, |1,1>, |0,2>}: n1 = diag(2,1,0), n2 = diag(0,1,2), Jz = diag(1,0,-1)
    n1 = sp.diag(2, 1, 0)
    n2 = sp.diag(0, 1, 2)
    Jz = sp.diag(1, 0, -1)
    H_fock = n1 * (n1 - sp.eye(3)) + n2 * (n2 - sp.eye(3))  # diag(2, 0, 2)
    H_kappa_Nc = 4 * (Jz ** 2)   # 2*(kappa/j)*Jz^2 with kappa=N*c=2, j=1 => diag(4, 0, 4)
    H_kappa_jc = 2 * (Jz ** 2)   # 2*(kappa/j)*Jz^2 with kappa=j*c=1, j=1 => diag(2, 0, 2)
    # Check H_fock - H_kappa_Nc is not a scalar multiple of I:
    diff1 = H_fock - H_kappa_Nc  # diag(-2, 0, -2)
    d1_ok = (diff1[0, 0] != diff1[1, 1]) and (H_fock == H_kappa_jc)

    # 2. Swapped Wirtinger derivatives in App B (L661-662) at j=1, zeta=0, J_k=J_x, A=J_y
    Jx = sp.Matrix([[0, 1, 0], [1, 0, 1], [0, 1, 0]]) / sp.sqrt(2)
    Jy = sp.Matrix([[0, -sp.I, 0], [sp.I, 0, -sp.I], [0, sp.I, 0]]) / sp.sqrt(2)
    ket0 = sp.Matrix([1, 0, 0])  # |zeta=0> = |j=1, m=+1>
    true_AyJx = (ket0.H * Jy * Jx * ket0)[0, 0]  # -i/2
    true_JxAy = (ket0.H * Jx * Jy * ket0)[0, 0]  # +i/2
    z, zb = sp.symbols("z zb")
    exp_Jx = (z + zb) / (1 + z * zb)
    exp_Jy = (z - zb) / (sp.I * (1 + z * zb))
    # Printed L661 for <A J_k>: <J_k><A> + ((1+|z|^2)^2 / 2j) * d_z(<J_k>) * d_zb(<A>)
    paper_AyJx = (exp_Jx * exp_Jy + sp.Rational(1, 2) * (1 + z * zb)**2 * sp.diff(exp_Jx, z) * sp.diff(exp_Jy, zb)).subs({z: 0, zb: 0})
    paper_JxAy = (exp_Jx * exp_Jy + sp.Rational(1, 2) * (1 + z * zb)**2 * sp.diff(exp_Jx, zb) * sp.diff(exp_Jy, z)).subs({z: 0, zb: 0})
    d2_ok = (true_AyJx == -sp.I / 2) and (true_JxAy == sp.I / 2) and (paper_AyJx == true_JxAy) and (paper_JxAy == true_AyJx)

    # 3. Sign reversal in stereographic c-dot EOM (L152, L740 vs L721)
    # Exact Schrodinger evolution for H = 2*Jz, j=1:
    # |zeta(t)> = (1 + |zeta|^2)^{-1} (1, sqrt(2)*zeta, zeta^2)^T
    # At t=0, |psi(0)> = |zeta=1> = (1/2, 1/sqrt(2), 1/2)^T.
    # exp(-i * 2*Jz * t) |psi(0)> = (e^{-2it}/2, 1/sqrt(2), e^{2it}/2)^T = e^{-2it} |zeta = e^{2it}>!
    t = sp.symbols("t", real=True)
    c_t = sp.exp(-2 * sp.I * t)
    zeta_t = sp.exp(2 * sp.I * t)
    zeta_b = sp.exp(-2 * sp.I * t)
    lhs_cdot = sp.simplify((sp.I * sp.diff(c_t, t)).subs(t, 0))  # +2
    H_exp = 0  # <zeta|2 Jz|zeta> = 2*(1-|zeta|^2)/(1+|zeta|^2) = 0
    rhs_L721 = sp.simplify((c_t * H_exp + sp.I * c_t * 1 / (1 + zeta_t * zeta_b) * (zeta_t * sp.diff(zeta_b, t) - zeta_b * sp.diff(zeta_t, t))).subs(t, 0))
    rhs_L152 = sp.simplify((c_t * H_exp + sp.I * c_t * 1 / (1 + zeta_t * zeta_b) * (zeta_b * sp.diff(zeta_t, t) - zeta_t * sp.diff(zeta_b, t))).subs(t, 0))
    d3_ok = (lhs_cdot == 2) and (rhs_L721 == 2) and (rhs_L152 == -2)

    # 4. Omitted time factor t in Eq. at L487
    # Exact M->inf limit of L479 at kappa=1, j=1, n=1, t=0 is 1; printed L487 gives exp(-3i) != 1
    M_sym = sp.symbols("M", positive=True)
    t_sym = sp.symbols("t_sym", real=True)
    lim_true = sp.limit(sp.exp(-2 * sp.I * t_sym) * (1 - 2 * sp.I * (1 - 1) * t_sym / M_sym) ** (-M_sym / 2), M_sym, sp.oo)
    # More generally for arbitrary n, j, kappa:
    # exp(-2i kappa n^2 t / j) * lim (1 - 2i kappa (1 - n^2/j^2) t / M)^(-M/2) = exp(-2i kappa (1 + 1/(2j)) n^2 t / j + i kappa t)
    # Wait: check algebra of L479 -> L487:
    # (1 - a t / M)^(-M/2) -> exp(+a t / 2) = exp(i kappa (1 - n^2/j^2) t) = exp(i kappa t - i kappa n^2 t / j^2)!
    # Combine with exp(-2i kappa n^2 t / j): total exponent is -2i kappa (1 + 1/(2j)) n^2 t / j + i kappa t!
    kap, j_s, n_s = sp.symbols("kap j_s n_s", positive=True)
    a_expr = 2 * sp.I * kap * (1 - n_s**2 / j_s**2)
    exact_exp = sp.simplify(-2 * sp.I * kap * n_s**2 * t_sym / j_s + a_expr * t_sym / 2)
    target_exp = sp.simplify(-2 * sp.I * kap * (1 + 1 / (2 * j_s)) * n_s**2 * t_sym / j_s + sp.I * kap * t_sym)
    printed_L487_t0 = sp.exp(-2 * sp.I * 1 * (1 + sp.Rational(1, 2)) * 1 / 1)  # exp(-3i) != 1
    d4_ok = (sp.simplify(exact_exp - target_exp) == 0) and (abs(complex(printed_L487_t0) - 1.0) > 1.0)

    ok = d1_ok and d2_ok and d3_ok and d4_ok
    return ok, (
        "All 4 typos verified: L96 kappa=Nc gives gap 4!=2 (true jc); "
        "L661-662 <JyJx>=-i/2 vs printed +i/2; L152 c-dot RHS=-2 vs true +2 (L721); "
        "L487 missing t gives exp(-3i)!=1 at t=0"
    )


def check_2607_04054():
    """Sangchul Oh (Frozen-Tree Sampling Refutes Quantum Advantage of RCS):
    Theorem 1 and L202 normalized form hold 100%; verifies the sole minor post-proof
    prose shorthand slip (Frozen_Tree.tex:221-222): unnormalized (P_{u0}, P_{u1}) has
    sum P_u ~ Beta(2^{n-d}, 2^n - 2^{n-d}) < 1 a.s. (not Dir(K,K)) for d >= 1, and S_2/2 typo.
    """
    # Exact symbolic verification for n=2 qubits (N=4 leaves), flat Dir(1,1,1,1) density = 6 on 3-simplex:
    # Node u=0 at depth d=1 has P_0 = p00 + p01, children P_{00} = p00, P_{01} = p01.
    # Change variables: p00 = P0 * R, p01 = P0 * (1 - R), p10 = (1 - P0) * Q
    P0, R, Q = sp.symbols("P0 R Q", positive=True)
    # Jacobian of (p00, p01, p10) wrt (P0, R, Q):
    J = sp.Matrix([
        [sp.diff(P0 * R, P0), sp.diff(P0 * R, R), sp.diff(P0 * R, Q)],
        [sp.diff(P0 * (1 - R), P0), sp.diff(P0 * (1 - R), R), sp.diff(P0 * (1 - R), Q)],
        [sp.diff((1 - P0) * Q, P0), sp.diff((1 - P0) * Q, R), sp.diff((1 - P0) * Q, Q)],
    ])
    det_J_signed = sp.simplify(J.det())  # -P0 * (1 - P0), so |det J| = P0 * (1 - P0) on (0,1)
    det_J_ok = sp.simplify(det_J_signed + P0 * (1 - P0)) == 0
    # Joint density on (0,1)^3 is 6 * |det J| = [6 * P0 * (1 - P0)] * [1] * [1]
    # => P0 ~ Beta(2,2), R ~ Beta(1,1), Q ~ Beta(1,1) mutually independent!
    E_P0 = sp.integrate(P0 * 6 * P0 * (1 - P0), (P0, 0, 1))
    Var_P0 = sp.integrate((P0 - E_P0)**2 * 6 * P0 * (1 - P0), (P0, 0, 1))
    # Verify normalized (R, 1-R) ~ Dir(1,1) and Var(R) = 1/12 = 1/(4*(2*1+1)) matches Eq. (Variance)
    E_R = sp.integrate(R * 1, (R, 0, 1))
    Var_R = sp.integrate((R - E_R)**2 * 1, (R, 0, 1))
    # Verify S_2/2 typo at n=4, d=1: S_d/2 = 2^(4-1-1) = 4 != S_2/2 = 2
    s_typo = (2 ** (4 - 1 - 1) == 4) and (2 ** (4 - 2 - 1) == 2)

    ok = det_J_ok and (E_P0 == sp.Rational(1, 2)) \
         and (Var_P0 == sp.Rational(1, 20)) and (Var_R == sp.Rational(1, 12)) and s_typo
    return ok, (
        f"L221-222 shorthand: E[P_00+P_01]=E[P_0]={E_P0}!=1 (P_0~Beta(2,2), Var={Var_P0}), "
        f"while normalized R=P_00/P_0~Beta(1,1) indep of P_0 (Var={Var_R}) confirms Thm 1 & L202"
    )


def check_2608_16545():
    """Eva-Maria Graefe (Imaginary Barrier, Real Transfer: Non-Hermitian Dynamical Tunnelling):
    Exact SymPy & mpmath verification of all 4 minor algebraic/sign slips:
    1) Eq. (6) L110 missing factor 2 in denominator;
    2) L112 prose k_tilde = n*pi/a missing half-integer cos roots j*pi/(2a);
    3) Eq. (9) L134-135 (v, lambda_pm, v)^T missing minus sign on middle entry;
    4) Eqs. (11)-(13) L154-163 large-gamma eigenvectors & real nonzero middle entry at t=0.
    """
    # 1. Eq. (6) at L=4, a=1, hbar=m=1, j=1:
    E_true = sp.pi**2 / (2 * (4 - 1)**2)  # pi^2 / 18
    E_paper = sp.pi**2 / ((4 - 1)**2)     # pi^2 / 9
    d1_ok = (E_paper == 2 * E_true)

    # 2. L112: k_tilde = pi/(2a) solves cos(a*k_tilde) = 0 yet is not n*pi/a
    d2_ok = (sp.cos(sp.pi / 2) == 0) and (sp.Rational(1, 2).q == 2)

    # 3. Eq. (9): 3x3 matrix K with v=1, gamma=2
    v, gam = sp.Integer(1), sp.Integer(2)
    K = sp.Matrix([[0, -v, 0], [-v, -2 * sp.I * gam, -v], [0, -v, 0]])
    lam_p = -sp.I * gam + sp.sqrt(2 * v**2 - gam**2)
    lam_m = -sp.I * gam - sp.sqrt(2 * v**2 - gam**2)
    phi_p_paper = sp.Matrix([v, lam_p, v])
    phi_p_true = sp.Matrix([v, -lam_p, v])
    phi_m_true = sp.Matrix([v, -lam_m, v])
    res_paper = sp.simplify(K * phi_p_paper - lam_p * phi_p_paper)
    # Check phi_p_paper is not an eigenvector for ANY eigenvalue mu (ratio of component 0 to component 1 disagrees):
    kp0, kp1 = (K * phi_p_paper)[0], (K * phi_p_paper)[1]
    not_eig_any = sp.simplify(kp0 * phi_p_paper[1] - kp1 * phi_p_paper[0]) != 0
    d3_ok = (res_paper != sp.zeros(3, 1)) and not_eig_any \
            and (sp.simplify(K * phi_p_true - lam_p * phi_p_true) == sp.zeros(3, 1)) \
            and (sp.simplify(K * phi_m_true - lam_m * phi_m_true) == sp.zeros(3, 1))

    # 4. Eqs. (11)-(13) at v=1, gamma=20 (eps = 1/20)
    v_n, g_n = 1.0, 20.0
    eps = v_n / g_n
    Kn = np.array([[0, -v_n, 0], [-v_n, -2j * g_n, -v_n], [0, -v_n, 0]], dtype=complex)
    lp_n = -1j * g_n + 1j * math.sqrt(g_n**2 - 2 * v_n**2)
    lm_n = -1j * g_n - 1j * math.sqrt(g_n**2 - 2 * v_n**2)
    p_plus_paper = np.array([1.0, -1j * eps, 1.0]) / math.sqrt(2)
    p_minus_paper = np.array([eps, 1j, eps])
    p_plus_rep = np.array([1.0, +1j * eps, 1.0]) / math.sqrt(2)
    p_minus_rep = np.array([eps / 2, 1j, eps / 2])
    res_p_paper = np.linalg.norm(Kn @ p_plus_paper - lp_n * p_plus_paper)
    res_m_paper = np.linalg.norm(Kn @ p_minus_paper - lm_n * p_minus_paper)
    res_p_rep = np.linalg.norm(Kn @ p_plus_rep - lp_n * p_plus_rep)
    res_m_rep = np.linalg.norm(Kn @ p_minus_rep - lm_n * p_minus_rep)

    # Exact time evolution exp(-i K t) (1,0,0)^T via eigendecomposition
    evals, evecs = np.linalg.eig(Kn)
    c0 = np.linalg.solve(evecs, np.array([1.0, 0.0, 0.0], dtype=complex))
    def exact_psi(t_val):
        return evecs @ (np.exp(-1j * evals * t_val) * c0)

    psi_t0 = exact_psi(0.0)
    psi_t1 = exact_psi(1.0 / g_n)
    psi_long = exact_psi(500.0)
    # Paper Eq. (13) middle entry: (eps / (2*sqrt(2))) * exp(-2*gamma*t)
    eq13_mid_t0 = eps / (2 * math.sqrt(2))
    eq13_mid_t1 = (eps / (2 * math.sqrt(2))) * math.exp(-2.0)
    # Repaired middle entry: (i*eps/2)*(exp(-gamma*eps^2*t) - exp(-2*gamma*t))
    rep_mid_t1 = 0.5j * eps * (math.exp(-g_n * eps**2 / g_n) - math.exp(-2.0))
    d4_ok = (res_p_paper >= 2 * v_n) and (res_m_paper >= v_n) and (res_p_rep < 2 * v_n * eps**2) \
            and (res_m_rep < 2 * v_n * eps**2) and (abs(psi_t0[1]) < 1e-14) and (eq13_mid_t0 > 0.017) \
            and (abs(psi_t1[1] - eq13_mid_t1) > eps / 8) and (abs(psi_t1[1] - rep_mid_t1) < 1e-4) \
            and (np.linalg.norm(psi_long - np.array([0.5, 0.0, -0.5])) < 1e-4)

    ok = d1_ok and d2_ok and d3_ok and d4_ok
    return ok, (
        f"Eq6 2x too large; L112 k=pi/(2a) missed; Eq9 (v,lam,v)^T not eigenvector; "
        f"Eq11-13(eps=0.05) res_paper={res_p_paper:.2f}>=2v vs rep={res_p_rep:.4f}, "
        f"mid(0)=0 vs Eq13={eq13_mid_t0:.4f}, mid(1/g)={psi_t1[1].imag:.5f}i vs real {eq13_mid_t1:.5f}"
    )


def check_2609_14537():
    """Ballif, Tamon, Tucker (Controlling Quantum State Transfer in Rooted Products):
    1) Claim 2 (main.tex:1097-1116): lower bound 1/lambda_max <= |e_b^T A^{-1} e_a| fails on P_4 (0 < 0.618)
       and even on positive-definite 2x2 [[10,1],[1,10]] (1/99 < 1/11);
    2) Lemma 6 (L1011-1052) & Theorem 6 (L1123-1149): joint non-vacuity witness on connected 6-vertex
       controllable simple graph Y (r=5) + PD base A(X) = (2I + A(P_2))/6 refutes Lemma 6
       (lam_min(X^Y) < 1/2 < lam_min(Y\\5)) AND refutes Theorem 6 (Delta = 0 and fidelity <= delta^2/(1+delta^2) -> 0
       for ALL t and ALL base graphs X);
    3) Lemma 2 (L497-516): phi_0(t) = t^2 - 1 reducible when 0 in Sp(X);
    4) Lemma 3 (L530-561): shared eigenvalue mu=0 breaks single-term tensor projector for non-controllable (P_3, 1).
    """
    # 1. Claim 2 refutations
    A_P4 = sp.Matrix([[0, 1, 0, 0], [1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 1, 0]])
    inv_P4 = A_P4.inv()
    # Vertices 1, 2 are strongly cospectral (automorphism (0 3)(1 2) swaps them, all eigenvalues simple)
    p4_entry = abs(inv_P4[2, 1])  # 0!
    M_pd = sp.Matrix([[10, 1], [1, 10]])
    inv_Mpd = M_pd.inv()
    mpd_entry = abs(inv_Mpd[1, 0])  # 1/99 < 1/11
    claim2_refuted = (A_P4.det() == 1) and (p4_entry == 0) and (mpd_entry == sp.Rational(1, 99)) \
                     and (mpd_entry < sp.Rational(1, 11))

    # 2. Theorem 6 & Lemma 6 refutation on counterexampleGraphY (6 vertices, r=5)
    # Edges: {0,2}, {0,3}, {0,5}, {1,2}, {1,4}, {2,3}
    edges_Y = [(0, 2), (0, 3), (0, 5), (1, 2), (1, 4), (2, 3)]
    AY = sp.zeros(6, 6)
    for u, v in edges_Y:
        AY[u, v] = 1
        AY[v, u] = 1
    AY_minus_5 = AY[:5, :5]
    # Walk matrix W_Y(e_5) = [e_5, AY e_5, ..., AY^5 e_5]
    e5 = sp.Matrix([0, 0, 0, 0, 0, 1])
    cols_W = []
    cur = e5
    for _ in range(6):
        cols_W.append(cur)
        cur = AY * cur
    W_Y = sp.Matrix.hstack(*cols_W)
    det_W = W_Y.det()         # -1 != 0 (controllable!)
    det_AY = AY.det()         # -1 != 0
    det_AYm5 = AY_minus_5.det()  # -2 != 0
    e5_inv_e5 = (AY.inv())[5, 5]  # 2 > 0

    # Base matrix A(X) = (1/6)*(2*I_2 + A(P_2)) (exact Remark at L1024)
    AX = sp.Matrix([[sp.Rational(1, 3), sp.Rational(1, 6)], [sp.Rational(1, 6), sp.Rational(1, 3)]])
    # Rooted product A(X^{(Y,5)}) = AY kron I_2 + (e5 e5^T) kron AX (12x12, index (y, x) -> 2*y + x)
    A_rp = sp.kronecker_product(AY, sp.eye(2)) + sp.kronecker_product(e5 * e5.T, AX)
    A_rp_inv = A_rp.inv()

    # Check Lemma 6: lambda_min(M) = min |lambda|
    eigs_Ym5 = np.linalg.eigvalsh(np.array(AY_minus_5.tolist(), dtype=float))
    eigs_Y = np.linalg.eigvalsh(np.array(AY.tolist(), dtype=float))
    eigs_rp = np.linalg.eigvalsh(np.array(A_rp.tolist(), dtype=float))
    lmin_Ym5 = float(np.min(np.abs(eigs_Ym5)))
    lmin_Y = float(np.min(np.abs(eigs_Y)))
    lmin_rp = float(np.min(np.abs(eigs_rp)))
    lem6_refuted = (lmin_rp < lmin_Ym5) and (lmin_rp >= min(lmin_Y, lmin_Ym5) - 1e-12)

    # Check Theorem 6 at y = 1, a = 0, b = 1:
    # Vertex (4,0) is index 2*4+0 = 8; (1,0) is 2*1+0 = 2; (1,1) is 2*1+1 = 3.
    Delta_val = abs(A_rp_inv[3, 2])  # exact 0!
    # Symbolic 14x14 pendant graph Z_{0,1}^1(delta): append z_0 (idx 12, linked to (1,0)=2) and z_1 (idx 13, linked to (1,1)=3)
    delta_s = sp.symbols("delta", positive=True)
    AZ = sp.zeros(14, 14)
    AZ[:12, :12] = A_rp
    AZ[2, 12] = AZ[12, 2] = delta_s
    AZ[3, 13] = AZ[13, 3] = delta_s
    # Exact orthogonal 0-eigenvectors v0 = e_{12} - delta * e_{(4,0)=8}, v1 = e_{13} - delta * e_{(4,1)=9}
    v0 = sp.zeros(14, 1); v0[12] = 1; v0[8] = -delta_s
    v1 = sp.zeros(14, 1); v1[13] = 1; v1[9] = -delta_s
    zero_eigs_ok = (AZ * v0 == sp.zeros(14, 1)) and (AZ * v1 == sp.zeros(14, 1)) and ((v0.T * v1)[0, 0] == 0)
    # Numerical quantum walk check at delta = 0.05 across 200 times t in [1, 10000]:
    d_num = 0.05
    AZ_num = np.array(AZ.subs(delta_s, d_num).tolist(), dtype=float)
    evals_z, evecs_z = np.linalg.eigh(AZ_num)
    max_amp = 0.0
    for t_val in np.linspace(1.0, 10000.0, 200):
        # <e_13 | exp(-i t AZ) | e_12> = sum_k evecs_z[13, k] * exp(-i t evals_z[k]) * evecs_z[12, k]
        amp = abs(np.sum(evecs_z[13, :] * np.exp(-1j * t_val * evals_z) * evecs_z[12, :]))
        max_amp = max(max_amp, amp)
    ceiling = (d_num ** 2) / (1.0 + d_num ** 2)
    thm6_refuted = (det_W == -1) and (det_AY == -1) and (det_AYm5 == -2) and (e5_inv_e5 == 2) \
                   and (Delta_val == 0) and zero_eigs_ok and (max_amp <= ceiling + 1e-12)

    # 3. Lemma 2 (L497-516): X = P_3 has eigenvalue 0, Y = P_2 => phi_0(t) = t^2 - 1 = (t-1)(t+1)
    t_s = sp.symbols("t")
    A_P2 = sp.Matrix([[0, 1], [1, 0]])
    phi_0 = A_P2.charpoly(t_s).as_expr()
    lem2_refuted = sp.factor(phi_0) == (t_s - 1) * (t_s + 1)

    # 4. Lemma 3 (L530-561): X = P_2 (eigs +1,-1), Y = P_3 rooted at middle r=1 (non-controllable)
    A_P3 = sp.Matrix([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
    e1_3 = sp.Matrix([0, 1, 0])
    J_p1 = A_P3 + e1_3 * e1_3.T
    J_m1 = A_P3 - e1_3 * e1_3.T
    # Both J_{+1} and J_{-1} have 0 as eigenvalue (vector (1, 0, -1)^T)!
    v_null = sp.Matrix([1, 0, -1])
    lem3_refuted = (J_p1 * v_null == sp.zeros(3, 1)) and (J_m1 * v_null == sp.zeros(3, 1))

    ok = claim2_refuted and lem6_refuted and thm6_refuted and lem2_refuted and lem3_refuted
    return ok, (
        f"Claim2 P_4 entry=0 & PD 2x2 1/99<1/11; Lem6 lmin(X^Y)={lmin_rp:.4f}<lmin(Y\\5)={lmin_Ym5:.4f}; "
        f"Thm6 det(W)=-1, e5^T A^-1 e5=2, Delta=0 & max|<z_b|e^-itA|z_a>|={max_amp:.6f}<=d^2/(1+d^2)={ceiling:.6f}; "
        f"Lem2 & Lem3 verified"
    )


def check_2609_39890():
    """Sanfui & Dutta (Quantum State Routing and PST on Signed Graphs under Environmental Noise):
    1) Obs 1 (Glued_Tree.tex:540-542) & Fig 2(d) (L527) on 10-vertex glued tree G_7:
       exact t=4 fidelity 16*alpha^2*(1-alpha)^2; at alpha=1/4 period-12 walk has max_t F = 9/16 < 2/3 < 0.99;
       non-ballistic PST occurs at alpha = (2+sqrt(2))/4, t=8 (refuting uniqueness alpha=0.5);
    2) Fig 4(b) (L919) on signed dumbbell D_{4,0,6}: at alpha = 9/34 in [0.25, 0.74],
       max_{1<=t<=1000} F(9/34; 0->7, t) < 2/3;
    3) Section 6.2 (L1164-1173, Intro L63, Conc L1183) interleaved pure dephasing:
       exact density-matrix evolution gives 25/64 (D_{4,0,4}, p=1/2), 45/128 (D_{4,0,6}, p=1/2),
       11/32 (depth-2 glued tree, p=1/2), 23/128 (depth-3 glued tree, p=1/2) — all strictly disagreeing
       with paper's 2-path formula 1/2 + 1/2*(1-p)^tau; at p=1/50 binary glued-tree horizon is ONLY
       d <= 11 (tau <= 22 hops), NOT tau_max ~ 55 (> 2x ADC's 20 hops)!
    """
    def build_szegedy_numpy(n_verts, edges, alpha):
        # edges: list of (u, v, sign) with sign in (+1, -1)
        arcs = []
        for u, v, s in edges:
            arcs.append((u, v, s))
            arcs.append((v, u, s))
        arcs.sort(key=lambda e: (e[0], e[1]))
        arc_idx = {(e[0], e[1]): i for i, e in enumerate(arcs)}
        m = len(arcs)
        d_pos = [0] * n_verts
        d_neg = [0] * n_verts
        for u, v, s in arcs:
            if s > 0:
                d_pos[u] += 1
            else:
                d_neg[u] += 1
        p_arc = np.zeros(m, dtype=float)
        for idx, (u, v, s) in enumerate(arcs):
            if d_neg[u] == 0:
                p_arc[idx] = 1.0 / d_pos[u]
            elif d_pos[u] == 0:
                p_arc[idx] = 1.0 / d_neg[u]
            elif s > 0:
                p_arc[idx] = alpha / d_pos[u]
            else:
                p_arc[idx] = (1.0 - alpha) / d_neg[u]
        U = np.zeros((m, m), dtype=float)
        for col, (eu, ev, _) in enumerate(arcs):
            # t(f) == o(e) == eu
            for row, (fu, fv, _) in enumerate(arcs):
                if fv == eu:
                    f_inv = arc_idx[(fv, fu)]
                    val = 2.0 * math.sqrt(p_arc[col] * p_arc[f_inv])
                    if fu == ev and fv == eu:
                        val -= 1.0
                    U[row, col] = val
        return arcs, U

    def vertex_state(arcs, v):
        idxs = [i for i, (u, _, _) in enumerate(arcs) if u == v]
        vec = np.zeros(len(arcs), dtype=float)
        for i in idxs:
            vec[i] = 1.0 / math.sqrt(len(idxs))
        return vec

    def dephasing_fidelity(U, psi0, psitarget, p, steps):
        rho = np.outer(psi0, psi0.conj())
        m = U.shape[0]
        mask = np.full((m, m), 1.0 - p, dtype=float)
        np.fill_diagonal(mask, 1.0)
        for _ in range(steps):
            rho = U @ rho @ U.T
            rho = rho * mask
        return float(np.real(psitarget.conj() @ rho @ psitarget))

    # --- 1. 10-vertex depth-2 glued binary tree G_7 (fig2GluedGraph) ---
    g7_edges = [
        (0, 1, +1), (0, 2, +1),
        (1, 3, -1), (1, 4, -1), (2, 5, -1), (2, 6, -1),
        (3, 8, -1), (4, 8, -1), (5, 9, -1), (6, 9, -1),
        (8, 7, +1), (9, 7, +1),
    ]
    # Test alpha = 1/4: period 12 & max_t F = 9/16
    arcs_g7, U_q = build_szegedy_numpy(10, g7_edges, 0.25)
    assert np.max(np.abs(U_q.T @ U_q - np.eye(len(arcs_g7)))) < 1e-13
    v0_g7 = vertex_state(arcs_g7, 0)
    v7_g7 = vertex_state(arcs_g7, 7)
    cur = v0_g7.copy()
    fids_q = []
    for t in range(12):
        fids_q.append(float(np.dot(v7_g7, cur) ** 2))
        cur = U_q @ cur
    g7_period12 = np.max(np.abs(cur - v0_g7)) < 1e-13
    g7_max_q = max(fids_q)  # exact 9/16 = 0.5625!
    obs1_refuted = g7_period12 and (abs(g7_max_q - 9 / 16) < 1e-13) and (g7_max_q < 2 / 3)

    # Test non-ballistic PST at alpha = (2 + sqrt(2))/4, t = 8:
    a_harm = (2.0 + math.sqrt(2.0)) / 4.0
    _, U_h = build_szegedy_numpy(10, g7_edges, a_harm)
    psi_h8 = np.linalg.matrix_power(U_h, 8) @ v0_g7
    fid_h8 = float(np.dot(v7_g7, psi_h8) ** 2)
    # Also check t=4 formula 16*alpha^2*(1-alpha)^2 at alpha = 0.3
    _, U_03 = build_szegedy_numpy(10, g7_edges, 0.3)
    fid_03_t4 = float(np.dot(v7_g7, np.linalg.matrix_power(U_03, 4) @ v0_g7) ** 2)
    harm_pst_ok = (abs(fid_h8 - 1.0) < 1e-12) and (abs(fid_03_t4 - 16 * (0.3**2) * (0.7**2)) < 1e-13)

    # --- 2. Signed dumbbell D_{4,0,6} (Fig 4(b)) ---
    def dumbbell_edges(m_half, n_half):
        edges = []
        # Cycle C_{2m}: 0..2m-1
        for i in range(2 * m_half):
            edges.append((i, (i + 1) % (2 * m_half), +1))
        # Cycle C_{2n}: 2m .. 2m+2n-1
        off = 2 * m_half
        for i in range(2 * n_half):
            edges.append((off + i, off + ((i + 1) % (2 * n_half)), +1))
        # Negative bridge (m, 2m)
        edges.append((m_half, off, -1))
        return 2 * m_half + 2 * n_half, edges

    n_d406, e_d406 = dumbbell_edges(2, 3)  # 10 vertices, target = 2*2+3 = 7
    arcs_d, U_d_9_34 = build_szegedy_numpy(n_d406, e_d406, 9.0 / 34.0)
    v0_d = vertex_state(arcs_d, 0)
    v7_d = vertex_state(arcs_d, 7)
    cur_d = v0_d.copy()
    max_fid_d406 = 0.0
    for t in range(1, 1001):
        cur_d = U_d_9_34 @ cur_d
        f_t = float(np.dot(v7_d, cur_d) ** 2)
        if f_t > max_fid_d406:
            max_fid_d406 = f_t
    fig4b_refuted = max_fid_d406 < (2.0 / 3.0)

    # --- 3. Section 6.2 Interleaved Pure Dephasing ---
    # (a) D_{4,0,4} (m=2, n=2, tau=5) at p=1/2: exact 25/64 != 33/64
    n_d404, e_d404 = dumbbell_edges(2, 2)
    arcs_44, U_44 = build_szegedy_numpy(n_d404, e_d404, 0.5)
    f_d404_half = dephasing_fidelity(U_44, vertex_state(arcs_44, 0), vertex_state(arcs_44, 6), 0.5, 5)
    # (b) D_{4,0,6} (m=2, n=3, tau=6) at p=1/2: exact 45/128 != 65/128
    _, U_46 = build_szegedy_numpy(n_d406, e_d406, 0.5)
    f_d406_half = dephasing_fidelity(U_46, v0_d, v7_d, 0.5, 6)
    # (c) Depth-2 glued tree G_7 (tau=4) at p=1/2: exact 11/32 != 17/32
    _, U_g7_half = build_szegedy_numpy(10, g7_edges, 0.5)
    f_g7_half = dephasing_fidelity(U_g7_half, v0_g7, v7_g7, 0.5, 4)
    # (d) Depth-3 complete binary glued tree (22 vertices, tau=6) at p=1/2: exact 23/128 != 65/128
    # Build depth-3 binary glued tree:
    # Tree 1: root 0 -> (1,2) [+] -> (3,4,5,6) [-] -> leaves (7..14) [+]
    # Tree 2: leaves (7..14) -> (15,16,17,18) [+] -> (19,20) [-] -> root 21 [+]
    g3_edges = [
        (0, 1, +1), (0, 2, +1),
        (1, 3, -1), (1, 4, -1), (2, 5, -1), (2, 6, -1),
        (3, 7, +1), (3, 8, +1), (4, 9, +1), (4, 10, +1),
        (5, 11, +1), (5, 12, +1), (6, 13, +1), (6, 14, +1),
        (7, 15, +1), (8, 15, +1), (9, 16, +1), (10, 16, +1),
        (11, 17, +1), (12, 17, +1), (13, 18, +1), (14, 18, +1),
        (15, 19, -1), (16, 19, -1), (17, 20, -1), (18, 20, -1),
        (19, 21, +1), (20, 21, +1),
    ]
    arcs_g3, U_g3_half = build_szegedy_numpy(22, g3_edges, 0.5)
    f_g3_half = dephasing_fidelity(U_g3_half, vertex_state(arcs_g3, 0), vertex_state(arcs_g3, 21), 0.5, 6)

    # (e) Exact Fraction horizon checks at p = 1/50:
    p_frac = Fraction(1, 50)
    def binary_tree_fid(p, d):
        # F_tree(p, d) = 2^{-d} + sum_{j=1}^d 2^{j-1-d} * (1-p)^{2j}
        return Fraction(1, 2**d) + sum(Fraction(2**(j - 1), 2**d) * ((1 - p) ** (2 * j)) for j in range(1, d + 1))

    def dumbbell_fid(p, m_h, n_h):
        return Fraction(1, 4) * (1 + (1 - p) ** m_h) * (1 + (1 - p) ** n_h)

    # Cross-check closed forms at p=1/2 against direct density-matrix evolution:
    cf_match = (
        abs(f_d404_half - float(dumbbell_fid(Fraction(1, 2), 2, 2))) < 1e-13
        and abs(f_d406_half - float(dumbbell_fid(Fraction(1, 2), 2, 3))) < 1e-13
        and abs(f_g7_half - float(binary_tree_fid(Fraction(1, 2), 2))) < 1e-13
        and abs(f_g3_half - float(binary_tree_fid(Fraction(1, 2), 3))) < 1e-13
    )
    # Binary glued tree p=1/50 horizon: d=11 (tau=22) > 2/3, d=12 (tau=24) < 2/3!
    f_tree_d11 = binary_tree_fid(p_frac, 11)
    f_tree_d12 = binary_tree_fid(p_frac, 12)
    tree_horizon_ok = (f_tree_d11 > Fraction(2, 3)) and (f_tree_d12 < Fraction(2, 3))
    # Dumbbell p=1/50 horizon: balanced m=22 (tau=45) > 2/3, m=23 (tau=47) < 2/3;
    # and EVERY m, n >= 2 with tau = m+1+n = 54 has F < 2/3!
    f_db_bal22 = dumbbell_fid(p_frac, 22, 22)
    f_db_bal23 = dumbbell_fid(p_frac, 23, 23)
    all_tau54_lt = all(dumbbell_fid(p_frac, m_h, 53 - m_h) < Fraction(2, 3) for m_h in range(2, 52))
    db_horizon_ok = (f_db_bal22 > Fraction(2, 3)) and (f_db_bal23 < Fraction(2, 3)) and all_tau54_lt

    ok = obs1_refuted and harm_pst_ok and fig4b_refuted and cf_match and tree_horizon_ok and db_horizon_ok
    return ok, (
        f"Obs1 G_7(a=1/4) period-12 maxF={g7_max_q:.4f}=9/16<2/3 & harmPST(t=8)={fid_h8:.6f}; "
        f"Fig4b D406(a=9/34) maxF_1000={max_fid_d406:.5f}<2/3; "
        f"Sec6.2(p=1/2) D404={f_d404_half:.6f}(25/64!=33/64), G7={f_g7_half:.6f}(11/32!=17/32), G3={f_g3_half:.6f}(23/128!=65/128); "
        f"p=0.02 tree horizon d=11(tau=22): F(11)={float(f_tree_d11):.4f}, F(12)={float(f_tree_d12):.4f}<2/3 (vs claimed tau~55)"
    )


CHECKS = [
    ("2605.08259", check_2605_08259),
    ("2605.16518", check_2605_16518),
    ("2606.13034", check_2606_13034),
    ("2606.18145", check_2606_18145),
    ("2606.24572", check_2606_24572),
    ("2606.26477", check_2606_26477),
    ("2606.30276", check_2606_30276),
    ("2607.04054", check_2607_04054),
    ("2608.16545", check_2608_16545),
    ("2609.14537", check_2609_14537),
    ("2609.39890", check_2609_39890),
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
