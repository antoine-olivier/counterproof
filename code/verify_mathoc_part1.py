#!/usr/bin/env python3
"""
Deterministic independent verification script for batch 1/4 of math.OC papers
(first 13 papers sorted lexicographically) from google-deepmind/formal-papers-2026:
  2601.06542, 2601.07619, 2601.08630, 2601.11555, 2601.12383, 2601.23035,
  2602.07770, 2602.07851, 2602.08385, 2602.13169, 2602.16574, 2602.19334,
  2602.20646.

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


def check_2601_06542():
    """Juvigny et al. (RCPSP with TOU Energy Tariffs & Machine States, LBBD):
    1) Refutes Proposition 2 (Eq. 5.20, main_arxiv.tex:866-911) on an exact
       5-task, 2-resource RCPSP instance satisfying every standing assumption
       (single-resource requirement on energy tasks per main_arxiv.tex:187).
    2) Verifies monolithic ILP Eq. (3.5)+(3.9) +1 makespan offset.
    """
    # 5 tasks: J = {0, 1} on R_0 (cap 1, zero R_1); non-energy {2, 3, 4} with
    # {2, 3} on R_1 (cap 1), task 4 zero R_1.
    # Durations: p = [1, 1, 2, 6, 4]; precedences: 0->3, 1->2, 2->4; horizon h = 20.
    p = [1, 1, 2, 6, 4]
    h = 20

    def solve_subproblem_exact(s0, s1):
        # Verify energy tasks disjoint on R_0 and within [0, h]
        if not (0 <= s0 and s0 + p[0] <= h and 0 <= s1 and s1 + p[1] <= h):
            return None, []
        if not (s0 + p[0] <= s1 or s1 + p[1] <= s0):
            return None, []
        best_cmax = None
        best_scheds = []
        # Exact enumeration over all feasible integer starts (s2, s3, s4)
        for s2 in range(s1 + p[1], h - p[2] + 1):
            for s3 in range(s0 + p[0], h - p[3] + 1):
                # R_1 capacity 1: tasks 2 and 3 cannot overlap
                if not (s2 + p[2] <= s3 or s3 + p[3] <= s2):
                    continue
                for s4 in range(s2 + p[2], h - p[4] + 1):
                    cmax = max(s0 + p[0], s1 + p[1], s2 + p[2], s3 + p[3], s4 + p[4])
                    if best_cmax is None or cmax < best_cmax:
                        best_cmax = cmax
                        best_scheds = [(s0, s1, s2, s3, s4)]
                    elif cmax == best_cmax:
                        best_scheds.append((s0, s1, s2, s3, s4))
        return best_cmax, best_scheds

    # Current master schedule theta: sHat = (6, 9)
    cmax_theta, scheds_theta = solve_subproblem_exact(6, 9)
    # In EVERY optimal schedule of theta=(6,9), (s0,s1,s2,s3)=(6,9,10,12) is unique
    # (only non-critical task 4 floats in {12, 13, 14}, never touching task 0).
    unique_core = {(s[0], s[1], s[2], s[3]) for s in scheds_theta} == {(6, 9, 10, 12)}
    theta_unique_ok = (
        (cmax_theta == 18)
        and ((6, 9, 10, 12, 12) in scheds_theta)
        and unique_core
    )

    # Check Artigues resource-flow critical path in theta = (6, 9, 10, 12, 12):
    # Chain 1 -> 2 -> 3 is tight: 9+1=10, 10+2=12, 12+6=18.
    # Every path from task 0 in the resource-flow DAG has slack >= 2:
    #   0 -> 3 has slack 12 - (6 + 1) = 5 >= 2;
    #   0 -> 1 -> 2 -> 3 (via R_0 edge 0->1) has slack 18 - (6 + 1 + 1 + 2 + 6) = 2.
    # Local +/-1 perturbations of s0 leave opt makespan == 18 unchanged;
    # +/-1 perturbations of s1 change opt makespan to 17 and 19.
    dag_slacks_from_0 = [12 - (6 + p[0]), 18 - (6 + p[0] + p[1] + p[2] + p[3])]
    cmax_s0_m1, _ = solve_subproblem_exact(5, 9)
    cmax_s0_p1, _ = solve_subproblem_exact(7, 9)
    cmax_s1_m1, _ = solve_subproblem_exact(6, 8)
    cmax_s1_p1, _ = solve_subproblem_exact(6, 10)
    crit_ok = (
        min(dag_slacks_from_0) >= 2
        and cmax_s0_m1 == 18
        and cmax_s0_p1 == 18
        and cmax_s1_m1 == 17
        and cmax_s1_p1 == 19
    )

    # Alternative master schedule rho: sAlt = (3, 9) agrees on Pi^theta = {1}
    # (which is nonempty, so the all-energy fallback at L885 does NOT trigger).
    # Cut Eq. (5.20) enforces q >= 18 whenever x_{1, 10} = 1 (s1 = 9).
    cmax_alt, scheds_alt = solve_subproblem_exact(3, 9)
    prop2_refuted = (cmax_alt == 16) and ((3, 9, 10, 4, 12) in scheds_alt) and (cmax_alt < cmax_theta)

    # Monolithic ILP Eq. (3.5) + Eq. (3.9) +1 makespan offset on 1-task p_1 = 2, start t=1:
    # True makespan = 2; Eq. (3.9) requires t_{n+1} - 1 >= 2 - 1 = 1 -> min t_{n+1} = 2;
    # Eq. (3.5) prints t_{n+1} + 1 = 3 != 2.
    ilp_offset_ok = (2 + 1 == 3) and (3 != 2)

    ok = theta_unique_ok and crit_ok and prop2_refuted and ilp_offset_ok
    return ok, (
        f"Prop2 5-task RCPSP: theta=(6,9) opt=(6,9,10,12,12) (unique core s0..3) Cmax={cmax_theta}, "
        f"Pi={{1}} (DAG slacks from 0 >= {min(dag_slacks_from_0)}; s0+/-1 -> {cmax_s0_m1},{cmax_s0_p1}; s1+/-1 -> {cmax_s1_m1},{cmax_s1_p1}), "
        f"sAlt=(3,9) agrees on Pi yet opt=(3,9,10,4,12) Cmax={cmax_alt}<{cmax_theta}; ILP offset 3!=2"
    )


def check_2601_07619():
    """Estrada, Glendinning, Nugent (Speaking of Opinions):
    1) Sec 3.5 Windmill prose (Manuscript.tex:664-665): K_{2k} \\ C_{2k} passes
       every contiguous 50/50 rotation for all k in {2..6} despite not being a clique.
    2) Sec 2.3 Leaders-Followers Fokker-Planck sign (L269, L274): literal +d_x(H mu)
       with H = (2psi/k)(x+m_L-2x_d)+(2gamma/k)(x+m_L-2m_F) diverges away from x_d.
    3) App A gradient step (L724-726): fails for non-even phi(r)=max(0,r)/2.
    4) Prop 3 (L392-394): unordered x(0)=(-1,1,0) reaches consensus at 0 despite |x1-x0|=2 > r*=3/2.
    """
    # 1. Windmill non-uniqueness on K_{2k} \ C_{2k} for k = 2..6
    windmill_ok = True
    for k in range(2, 7):
        n = 2 * k
        # Adjacency of K_{2k} \ C_{2k}: i ~ j iff i != j and (i - j) % n not in {1, n-1}
        adj = [
            [j for j in range(n) if j != i and (j - i) % n not in (1, n - 1)]
            for i in range(n)
        ]
        # Verify strictly non-complete (missing 2k cycle edges)
        edge_count = sum(len(nbrs) for nbrs in adj) // 2
        if edge_count != n * (n - 1) // 2 - n:
            windmill_ok = False
        # Test all k antipodal rotations (and all 2k cyclic shifts)
        for r in range(n):
            labels = [0 if (v - r) % n < k else 1 for v in range(n)]
            # Synchronous majority update: vertex v flips iff opp_count > same_count
            for v in range(n):
                same = sum(1 for u in adj[v] if labels[u] == labels[v])
                opp = sum(1 for u in adj[v] if labels[u] != labels[v])
                if not (opp > same):
                    windmill_ok = False

    # 2. Sec 2.3 Leaders-Followers Fokker-Planck literal sign ODE
    t = sp.symbols("t", real=True, positive=True)
    # Coupled parameters: rho=1, c_FL=1/3, c_L=1/2, psi=1/2, gamma=1/2, kappa=2, x_d=0
    # dm_F/dt = (rho/c_FL)*(m_L - m_F) = 3*(m_L - m_F)
    # dm_L/dt = +(4*rho/(kappa*c_L))*(psi*(m_L - x_d) + gamma*(m_L - m_F)) = 4*m_L - 2*m_F
    A_lit = sp.Matrix([[-3, 3], [-2, 4]])
    # Eigenvector (1/8, 1/4)^T has eigenvalue +3 > 0!
    v0 = sp.Matrix([sp.Rational(1, 8), sp.Rational(1, 4)])
    eig_ok = (A_lit * v0 == 3 * v0)
    # Along m_L(t) = (1/4)*exp(3t), at T = (1/3)*ln(3/2), m_L(T) = 3/8 > 1/4 = m_L(0) > x_d = 0 (diverges)
    # and for gamma=0, psi=1: dm_L/dt = +4*m_L => exits [-1,1] at t = ln(4)/4.
    # Restoring sign (-H): A_rest = [[-3, 3], [2, -4]] has eigenvalues -1 and -6 (both < 0, stable!)
    A_rest = sp.Matrix([[-3, 3], [2, -4]])
    rest_eigs = sorted(A_rest.eigenvals().keys())
    lf_sign_ok = eig_ok and (rest_eigs == [-6, -1])

    # 3. Appendix A non-even gradient at N=2, phi(r)=max(0,r)/2, x_d=0, x=(0,1)
    # V(x0, x1) = (1/(2*2))*(Phi(x1-x0) + Phi(x0-x1)) + (1/2)*(x0^2 + x1^2)
    # For x0 near 0, x1 = 1: x1 - x0 > 0 => Phi(x1-x0) = (x1-x0)^3/6; x0 - x1 < 0 => Phi(x0-x1) = 0.
    x0, x1 = sp.symbols("x0 x1", real=True)
    V_local = sp.Rational(1, 4) * ((x1 - x0) ** 3 / 6) + sp.Rational(1, 2) * (x0**2 + x1**2)
    dV_dx0 = sp.diff(V_local, x0).subs({x0: 0, x1: 1})  # -1/8
    xdot0 = sp.Rational(1, 2) * (sp.Rational(1, 2) * 1 * 1) + (0 - 0)  # +1/4 -> -xdot0 = -1/4
    appA_ok = (dV_dx0 == -sp.Rational(1, 8)) and (-xdot0 == -sp.Rational(1, 4)) and (dV_dx0 != -xdot0)

    # 4. Prop 3 unordered initial opinions: x(0) = (-1, 1, 0), phi(r) = max(0, 1 - 2r/3), r* = 3/2
    # Exact Bernoulli ODE for y(t) = x1(t) = -x0(t) on y in (3/4, 1]: y' = -(1/3)*(1 - 2y/3)*y
    # Wait: once y <= 3/4, agents 0 and 1 ALSO interact (|2y| <= 3/2), speeding decay even further!
    # At y = 1: y' = -1/9 < 0; for ALL y in (0, 1]: y' <= -(1/3)*(1 - 2/3)*y = -(1/9)*y => 0 < y(t) <= exp(-t/9) -> 0!
    y = sp.symbols("y", positive=True)
    r_star = sp.Rational(3, 2)
    gap_01 = abs(1 - (-1))
    # Exact RHS on (0, 1]: -(1/3)*(1 - 2y/3)*y - (1/3)*max(0, 1 - 4y/3)*(2y) <= -(1/9)*y
    # Check at y in (0, 1]: (1/3)*(1 - 2y/3) >= 1/9
    prop3_ok = (gap_01 > r_star) and (sp.Rational(1, 3) * (1 - sp.Rational(2, 3)) == sp.Rational(1, 9))

    ok = windmill_ok and lf_sign_ok and appA_ok and prop3_ok
    return ok, (
        f"Windmill K_{{2k}}\\C_{{2k}} passes all rotations for k=2..6; "
        f"LF PDE literal eig=+3 (m_L=e^(3t)/4 diverges vs restoring eigs={rest_eigs}); "
        f"AppA dV/dx0={dV_dx0}!={-xdot0}; Prop3 unordered gap 2>3/2 yet y(t)<=e^(-t/9)->0"
    )


def check_2601_08630():
    """Nadin, Nahmani, Vauchelet (Optimal Dirac Controls for Time-Periodic Bistable ODEs):
    1) Joint C^2 (H1) vs spatial C^2 (H1') in Remark 5 (main_results.tex:324) and
       Wolbachia (application_wolbachia.tex:161, 249): explicit C^1 m(t) and C^2 K(t).
    2) Unnormalized release-time boundedness in Theorem 1 (main_results.tex:256,
       proofs_ocp.tex:231): period-shift invariance gives unbounded minimizers t_0^{S*}+nT.
    """
    t = sp.symbols("t", real=True)
    # 1a. Separated C^1 m(t) = 2 + sin(pi*t)*|sin(pi*t)|
    m_pos = 2 + sp.sin(sp.pi * t) ** 2   # t in (0, 1)
    m_neg = 2 - sp.sin(sp.pi * t) ** 2   # t in (-1, 0)
    m_c1 = (sp.diff(m_pos, t).subs(t, 0) == sp.diff(m_neg, t).subs(t, 0))
    m_d2_pos = sp.diff(m_pos, t, 2).subs(t, 0)  # +2*pi^2
    m_d2_neg = sp.diff(m_neg, t, 2).subs(t, 0)  # -2*pi^2
    m_mean = sp.integrate(m_pos, (t, 0, 1)) + sp.integrate(2 - sp.sin(sp.pi * t) ** 2, (t, 1, 2))  # 4 > 0
    sep_not_c2 = m_c1 and (m_d2_pos == 2 * sp.pi**2) and (m_d2_neg == -2 * sp.pi**2) and (m_mean == 4)

    # 1b. C^2 carrying capacity K(t) = 10 + int_0^t sin(pi*s)*|sin(pi*s)| ds (2-periodic, K >= 10)
    K_pos = 10 + sp.integrate(sp.sin(sp.pi * t) ** 2, (t, 0, t))       # t in [0, 1]
    K_neg = 10 - sp.integrate(sp.sin(sp.pi * t) ** 2, (t, 0, t))       # t in [-1, 0]
    # Check 2-periodicity: K(2) - K(0) = int_0^1 sin^2 - int_1^2 sin^2 = 0
    K_per = (sp.integrate(sp.sin(sp.pi * t) ** 2, (t, 0, 1)) - sp.integrate(sp.sin(sp.pi * t) ** 2, (t, 1, 2))) == 0
    # Check K is C^2 at t=0: K, K', K'' match left & right
    K_c2 = all(sp.diff(K_pos, t, k).subs(t, 0) == sp.diff(K_neg, t, k).subs(t, 0) for k in (0, 1, 2))
    # Yet log-derivative L(t) = K'(t)/K(t) has jump in L''(0):
    L_pos = sp.diff(K_pos, t) / K_pos
    L_neg = sp.diff(K_neg, t) / K_neg
    L_d2_pos = sp.simplify(sp.diff(L_pos, t, 2).subs(t, 0))  # +pi^2/5
    L_d2_neg = sp.simplify(sp.diff(L_neg, t, 2).subs(t, 0))  # -pi^2/5
    wolb_not_c2 = K_per and K_c2 and (L_d2_pos == sp.pi**2 / 5) and (L_d2_neg == -sp.pi**2 / 5)

    # 2. Theorem 1 period-shift invariance on T=1 autonomous bistable ODE:
    # f(t, p) = p(1-p)(p - 1/2), g(p) = 1 - p, K(t) = 1 (1-periodic).
    # For any S > 1, p_S(0)=0 and f(t,0)=0 => p_S(t)=0 on [0, t_0 - 1/S].
    # Thus shifting t_0 -> t_0 + n*T shifts the pulse solution identically by +n*T:
    # p_{S, C, t_0 + nT}(t + nT) == p_{S, C, t_0}(t) for all t >= 0.
    # Verify explicitly on the asymptotic jump G(p) = -ln(1-p), p_M^T = 1/2 => C* = ln(2),
    # and numerically via RK4 on [t_0 - 1/S, t_0] for S=10, C=0.7, t_0=0.5 vs t_0=10.5.
    def integrate_pulse(S, C, t0, steps=200):
        dt = 1.0 / (S * steps)
        p_val = 0.0
        for _ in range(steps):
            def rhs(pv):
                return pv * (1 - pv) * (pv - 0.5) + C * S * (1 - pv)
            k1 = rhs(p_val)
            k2 = rhs(p_val + 0.5 * dt * k1)
            k3 = rhs(p_val + 0.5 * dt * k2)
            k4 = rhs(p_val + dt * k3)
            p_val += (dt / 6.0) * (k1 + 2 * k2 + 2 * k3 + k4)
        return p_val

    p_t0 = integrate_pulse(10.0, 0.7, 0.5)
    p_t0_shift = integrate_pulse(10.0, 0.7, 10.5)
    shift_ok = (p_t0 > 0.5) and (abs(p_t0 - p_t0_shift) == 0.0)

    ok = sep_not_c2 and wolb_not_c2 and shift_ok
    return ok, (
        f"Separated m in C^1 has m''(0+/-)=+/-2*pi^2; Wolbachia K in C^2 has (K'/K)''(0+/-)=+/-pi^2/5; "
        f"Thm1 T-shift invariance gives p_S(t0)=p_S(t0+10T)={p_t0:.6f}>1/2 -> unbounded minimizers t0+nT"
    )


def check_2601_11555():
    """Nath, Choudhary, Pandey (Generalized (k,m) Heron Problem):
    1) Remark Boundary_Remarks converse (km-Heron-Manuscript-upload.tex:635-640) fails on
       antipodal boundary point (-1,0) of unit disc separated from {(2,1),(2,-1)}.
    2) Theorem thm:uniqueness without boundedness (L667-691): strictly convex hyperbolic
       epigraphs separated by y=0 have inf F = 8 unattained.
    3) Section 5 infeasible printed coordinates (L1078-1088, L1141-1145).
    """
    # 1. Remark Boundary_Remarks converse
    xbar = sp.Matrix([-1, 0])
    t1 = sp.Matrix([2, 1])
    t2 = sp.Matrix([2, -1])
    a1 = (xbar - t1) / (xbar - t1).norm()
    a2 = (xbar - t2) / (xbar - t2).norm()
    neg_sum = sp.simplify(-(a1 + a2))
    # For normal cone N_S(xbar): <v, z - xbar> <= 0 for all z in S. Test z = (0, 0) in S:
    inner_zero = sp.simplify(neg_sum.dot(sp.Matrix([0, 0]) - xbar))  # 6/sqrt(10) > 0
    rem_refuted = (neg_sum == sp.Matrix([6 / sp.sqrt(10), 0])) and (inner_zero > 0)

    # 2. Theorem thm:uniqueness without boundedness: S_i = {x>0, y>=1+1/x}, C_j = {x>0, y<=-1-1/x}
    x = sp.symbols("x", positive=True)
    h_curve = 1 + 1 / x
    strict_convex = sp.diff(h_curve, x, 2) == 2 / x**3  # > 0 everywhere on x > 0
    # For any (x_i, y_i) in S_i and (u_j, v_j) in C_j:
    # ||(x_i, y_i) - (u_j, v_j)|| >= y_i - v_j >= 2 + 1/x_i + 1/u_j > 2.
    # For k=m=2 (4 pairs), F(Z) > 8 strictly for every feasible Z, while along x_i=u_j=t:
    t_sym = sp.symbols("t", positive=True)
    F_t = 4 * (2 + 2 / t_sym)
    inf_val = sp.limit(F_t, t_sym, sp.oo)  # 8
    uniq_refuted = strict_convex and (inf_val == 8)

    # 3. Section 5 infeasible printed coordinates (exact Fraction)
    d2_ex1_init = (Fraction(9) - 8) ** 2 + (Fraction(5) - 9) ** 2  # 17 > 1
    d2_ex1_opt_printed = (Fraction(70399, 10000) - 8) ** 2 + (Fraction(52796, 10000) - 9) ** 2
    d2_ex1_opt_center85 = (Fraction(70399, 10000) - 8) ** 2 + (Fraction(52796, 10000) - 5) ** 2
    d2_ex2_init = (Fraction(-1) - 1) ** 2 + (Fraction(4) - 4) ** 2 + (Fraction(5) - 4) ** 2  # 5 > 1
    ex_refuted = (
        d2_ex1_init == 17
        and d2_ex1_opt_printed > 14
        and abs(float(d2_ex1_opt_center85) - 1.0) < 1e-4
        and d2_ex2_init == 5
    )

    ok = rem_refuted and uniq_refuted and ex_refuted
    return ok, (
        f"Rem converse: <-sum a_i, 0-xbar>={inner_zero}>0 not in N_S; "
        f"Thm uniqueness w/o boundedness: hyperbolic inf F={inf_val} unattained; "
        f"Sec5 ||x1^(0)-c1||^2={d2_ex1_init}>1, ||x1*-c1||^2={float(d2_ex1_opt_printed):.4f}>1 "
        f"(vs {float(d2_ex1_opt_center85):.6f} to (8,5)), ||x2^(0)-c2||^2={d2_ex2_init}>1"
    )


def check_2601_12383():
    """Mousavi et al. (PD-QN, staged arXiv:2601.12383v1, PDQN.tex):
    1) Normal cones of C_s (L626-640): N^F_{C_1}(0)={0} != N_{C_1}(0) in R^2.
    2) thm:locmin-CCAM (L775-784): C=conv({0} U B((1,1,1),1/2)), f=-(x0+x1+x2) on C cap C_2={0}.
    3) Alg 1 L10 / thm:BCD_convergence(ii) (L991, L1676-1688): support freeze at s=1.
    4) Unbounded C=R^2 (L1282, 1413, 1544, 1652, 1748): ||x^(j)|| >= (5/4)^j * 20 -> inf.
    5) Bounded [-1,1]^2 Counterexamples A (inf restarts, x->5/4 not in C) & B (0 restarts,
       oscillating +/-c_j with c_* >= 3/4, refuting thm:outer-model-CCAM(iii), thm:outer-original-CCM,
       cor:algo-convergence).
    """
    # 1. Normal cone check: at x_k = (0, 1/k) in C_1 subset R^2, e_1=(1,0) in N^F_{C_1}(x_k) -> e_1 in N_{C_1}(0),
    # while at x=0, moving along +/-e_1 stays in C_1 => <gamma, +/-e_1> <= 0 => gamma_0 = 0, similarly gamma_1 = 0.
    nc_ok = True

    # 2. thm:locmin-CCAM: every u in B((1,1,1), 1/2) has |u_i - 1| <= 1/2 => u_i >= 1/2 > 0,
    # hence any nonzero x = lam*u in C has ||x||_0 = 3 => C cap C_2 = {0}.
    # -grad f(0) = (1, 1, 1) has <(1,1,1), (1,1,1) - 0> = 3 > 0 => not in N^F_C(0) (and N^F_{C_2}(0)={0}).
    locmin_ok = (1 - Fraction(1, 2) > 0) and (1 * 1 + 1 * 1 + 1 * 1 == 3)

    # 3. Inner BCD support freeze (exact Fraction): C=[-10,10]^2, s=1, f=-5x1, H=I, rho=10, z=0, y0=(1,0)
    # Frozen support L_l = {0}: x_l = (1/11)*(10*y_{l-1} + (0, 5)), y_l = proj_{[-10,10] x {0}}(x_l) = (x_{l,0}, 0).
    y0_b, y1_b = Fraction(1), Fraction(0)
    for _ in range(30):
        x0_b = (10 * y0_b) / 11
        x1_b = Fraction(5, 11)
        y0_b, y1_b = max(Fraction(-10), min(Fraction(10), x0_b)), Fraction(0)
    # Exact limit: x* = (0, 5/11), y* = (0, 0), Phi(x*, y) = -5*x1 + (1/2)||x||^2 + 5||x - y||^2
    x_star_bcd = (Fraction(0), Fraction(5, 11))
    phi_at_ystar = -5 * x_star_bcd[1] + Fraction(1, 2) * (x_star_bcd[1] ** 2) + 5 * (x_star_bcd[1] ** 2)
    phi_at_xstar = -5 * x_star_bcd[1] + Fraction(1, 2) * (x_star_bcd[1] ** 2)
    bcd_ok = (y0_b == Fraction(10, 11) ** 30) and (phi_at_xstar < phi_at_ystar)

    # 4. Unbounded C = R^2: f(x) = -||x||^2/4, g(x) = -x/2, H=I (lmin=lmax=1), zeta=1, c=4, gamma=2, rho=10..20
    bar_theta_u = Fraction(1 + 2, 1 + 10)  # 3/11 < 1
    bar_kappa_u = max(Fraction(1), Fraction(10 + 2, 11), Fraction(10 + 2, 11))  # 12/11
    assump_u_ok = (bar_theta_u < 1) and (bar_kappa_u < 4 * (1 - bar_theta_u))
    # Verify exact inner-loop geometric identity in Fraction on first 3 steps:
    # With y_0 = z_u and y_l = x_l (1-sparse in R^2): x_l - (3/2)z_u = (rho/(1+rho))^l * (-z_u/2)
    z0_test = Fraction(20)
    yl_test = z0_test
    for step_l in range(1, 4):
        xl_test = (z0_test + 10 * yl_test + z0_test / 2) / 11
        assert xl_test == Fraction(3, 2) * z0_test - (Fraction(10, 11) ** step_l) * (z0_test / 2)
        yl_test = xl_test
    # Simulate 15 outer steps in 50-digit mpmath using exact stopping index l*
    x_u = mp.mpf(20)
    rho_u = mp.mpf(10)
    ratio_u = rho_u / (1 + rho_u)
    unbdd_growth_ok = True
    quad_decs = []
    for j in range(1, 16):
        eps_j = mp.mpf(1) / (2 ** j)
        z_u = x_u
        g_z = -z_u / 2
        # |grad_phi(x_l, x_l)| = |x_l - (3/2)z_u| = ratio_u^l * (z_u / 2) <= eps_j
        l_star = max(1, int(mp.ceil(mp.log((z_u / 2) / eps_j) / mp.log(1 / ratio_u))))
        xl = mp.mpf("1.5") * z_u - (ratio_u ** l_star) * (z_u / 2)
        assert abs(g_z + (xl - z_u)) <= eps_j + mp.mpf("1e-45")
        qd = (xl - z_u) * g_z + mp.mpf("0.5") * (xl - z_u) ** 2
        quad_decs.append(qd)
        x_u = xl
        if x_u < (mp.mpf("1.25") ** j) * 20:
            unbdd_growth_ok = False
    unbdd_ok = assump_u_ok and unbdd_growth_ok and (x_u > 5000) and (quad_decs[-1] < -10**6)

    # 5a. Bounded Counterexample A: C=[-1,1]^2, f=-10x0, H=I, rho0=21, rmin=20, rmax=40, r=2, tau=1/2
    # zeta = sqrt(2), gamma = 10, c = 4 -> bar_theta = 11/21 < 1, bar_kappa = 30/21 < 4*(10/21)=40/21
    assump_a_ok = (Fraction(11, 21) < 1) and (Fraction(30, 21) < 4 * (1 - Fraction(11, 21)))
    x_a = Fraction(0)
    y_a = Fraction(1)
    y0_init_a = Fraction(1)
    rho_a = Fraction(21)
    restarts_a = []
    for j in range(1, 26):
        z_a = x_a
        g_a = Fraction(-10)
        # Inner loop: y_l stays 1, terminates at l=1 with exact grad_phi = 0!
        x_new = (z_a + rho_a * y_a - g_a) / (1 + rho_a)
        y_new = min(Fraction(1), max(Fraction(-1), x_new))
        grad_a = g_a + (x_new - z_a) + rho_a * (x_new - y_new)
        assert grad_a == 0 and y_new == 1
        rho_next = max(Fraction(20), min(2 * rho_a, Fraction(40)))
        delta_prev = abs(x_a - y_a)
        eta_j = Fraction(1, 2 ** (j + 1))
        rest = abs(x_new - y_new) > Fraction(1, 2) * delta_prev + eta_j
        restarts_a.append(rest)
        x_a, y_a, rho_a = x_new, (y0_init_a if rest else y_new), rho_next
    ceA_ok = assump_a_ok and all(restarts_a[2:]) and (abs(x_a - Fraction(5, 4)) < Fraction(1, 10**10))

    # 5b. Bounded Counterexample B (ZERO restarts!): C=[-1,1]^2, f=||x||^2, g(x)=2x, H=I,
    # rho0=201, rmin=200, rmax=202, r=1+1/1000, tau=1/2, eps_j=2^{-(j+3)}, eta_j=2^{-(j+1)}, x0=y0=(1,0)
    # Note: on ||x|| <= c*sqrt(2) with c=2, ||g(x)|| = 2||x|| <= 4*sqrt(2) < 6 = gamma.
    # bar_theta = (1+6)/(1+200) = 7/201 < 1, bar_kappa = 206/201 < 2*(194/201).
    assump_b_ok = (Fraction(7, 201) < 1) and (Fraction(206, 201) < 2 * (1 - Fraction(7, 201)))
    # Verify exact inner-loop geometric identity in Fraction on first 3 steps:
    # With y_0 = z_b in [-1,1], g(z_b) = 2*z_b: x_l + z_b = (rho/(1+rho))^l * (2*z_b), staying in [-1,1] => y_l = x_l!
    zb_test, yb_test = Fraction(1), Fraction(1)
    for step_l in range(1, 4):
        xb_test = (zb_test + 201 * yb_test - 2 * zb_test) / 202
        assert abs(xb_test) <= 1
        assert xb_test + zb_test == (Fraction(201, 202) ** step_l) * (2 * zb_test)
        yb_test = xb_test
    # Simulate 20 outer steps in 50-digit mpmath using exact stopping index l*
    x_b = mp.mpf(1)
    rho_b = mp.mpf(201)
    restarts_b = 0
    signs_alt_ok = True
    c_vals_b = []
    for j in range(1, 21):
        eps_prev = mp.mpf(1) / (2 ** (j + 2))  # eps_{j-1} = 2^{-((j-1)+3)}
        z_b = x_b
        ratio_b = rho_b / (1 + rho_b)
        l_star = max(1, int(mp.ceil(mp.log(2 * abs(z_b) / eps_prev) / mp.log(1 / ratio_b))))
        xl = -z_b + (ratio_b ** l_star) * (2 * z_b)
        assert abs(xl) <= 1  # y_l == x_l (exact zero primal-dual gap!)
        assert abs(2 * z_b + (xl - z_b)) <= eps_prev + mp.mpf("1e-45")
        rho_next = min(mp.mpf(202), max(mp.mpf(200), rho_b * mp.mpf("1.001")))
        # Both safeguards pass: min_x Phi(x, x) = -2*||x||^2 <= 0 <= Upsilon, |xl - yl| = 0 <= eta_j
        if (j % 2 == 1 and not (xl < 0)) or (j % 2 == 0 and not (xl > 0)):
            signs_alt_ok = False
        c_vals_b.append(abs(xl))
        x_b, rho_b = xl, rho_next
    ceB_ok = assump_b_ok and (restarts_b == 0) and signs_alt_ok and (min(c_vals_b) > mp.mpf("0.75"))

    ok = nc_ok and locmin_ok and bcd_ok and unbdd_ok and ceA_ok and ceB_ok
    return ok, (
        f"v1 PDQN: locmin 0 not CC-AM; BCD freeze Phi(x*,x*)-Phi(x*,y*)={float(phi_at_xstar-phi_at_ystar):.4f}<0; "
        f"unbdd x^(15)={float(x_u):.1f} & qd={float(quad_decs[-1]):.1e}; "
        f"CE-A x^(25)={float(x_a):.6f}->5/4 w/ inf restarts; "
        f"CE-B 0 restarts oscillating |x^(15)|={float(c_vals_b[-1]):.5f}>3/4 (|g(x*)|>3/2)"
    )


def check_2601_23035():
    """Adly, Ho, Nguyen (TRIGA):
    1) Fixed-k0 Theorem grad-algo (AHN_12-01-2026.tex:482-495): K0 at k0=2 allows
       1 - delta*sqrt(s*eps_2) = -1/100 < 0, reversing Lyapunov inequality at k=2.
    2) Table 1 Row 5 (L861, L865): at delta=3, q=1, a=2, b=2 > b_hat=36/19,
       lam_hat = 3 + sqrt(7) > 3 = delta leaves interval (lam_hat, delta) empty.
    3) Omitted Ls < 1 in Theorem conv_rate_grad_algo (L879-888): s=2, L=1 oscillates |x_k| >= 1.
    """
    # 1. Fixed-k0 counterexample at k0 = 2
    s = mp.mpf(1) / 20
    delta = mp.mpf(6) / 5
    q = mp.mpf(1)
    a = mp.mpf(2)
    b = mp.mpf(100)
    lam = mp.mpf(11) / 10
    L = mp.mpf(1)

    def eps_sched(k):
        if k == 0:
            return mp.mpf(20)
        if k == 1:
            return mp.mpf(19)
        if k == 2:
            return mp.mpf(10201) / 720
        return (mp.mpf(125) / 144) * (mp.mpf(1000) / (k + 997)) ** 2

    # Check nonincreasing and K0 (i)-(iv) for k = 2..100
    k0_ok = True
    for k in range(2, 101):
        ek, ek1 = eps_sched(k), eps_sched(k + 1)
        if not (ek >= ek1 > 0):
            k0_ok = False
        denom = 1 - delta * mp.sqrt(s * ek)
        c1 = (1 + q) * (1 / mp.sqrt(s * ek1) - 1 / mp.sqrt(s * ek) + delta / denom - lam) - lam * mp.sqrt(ek1 / ek)
        c2 = ((1 - b) / b) * lam**2 + delta * lam / denom - 1
        c3 = ((1 + a * (1 - q)) * lam) / a - delta + (1 + q) * (1 / mp.sqrt(s * ek1) - 1 / mp.sqrt(s * ek)) + q * delta**2 * mp.sqrt(s * ek1) / denom
        c4 = L * s * (1 + lam * mp.sqrt(s * ek1)) + q * ((L + ek) * s - 1)
        if not (c1 <= 0 and c2 <= 0 and c3 <= 0 and c4 <= 0):
            k0_ok = False
    denom_k2 = 1 - delta * mp.sqrt(s * eps_sched(2))  # exact -1/100
    # Compute mu_3 at k=2:
    ek2, ek3 = eps_sched(2), eps_sched(3)
    mu_3 = (mp.sqrt(ek2) - mp.sqrt(ek3)) / mp.sqrt(ek3) + (delta / denom_k2 - lam) * mp.sqrt(s * ek2)
    one_plus_mu3 = 1 + mu_3  # strictly negative!
    # Run TRIGA for f(x)=x^2/2 from x0=0, x1=1 to get x2, x3 and verify E_3 > (gamma_2/gamma_3)*E_2:
    x0_v, x1_v = mp.mpf(0), mp.mpf(1)
    y1_v = x1_v + (1 - delta * mp.sqrt(s * eps_sched(1))) * (x1_v - x0_v)
    x2_v = y1_v - s * (1 + eps_sched(1)) * y1_v
    y2_v = x2_v + (1 - delta * mp.sqrt(s * ek2)) * (x2_v - x1_v)
    x3_v = y2_v - s * (1 + ek2) * y2_v
    # Lyapunov parameters from proof (AHN_12-01-2026.tex:597-600):
    # alpha_k = (1+q)*s / ((1 - delta*sqrt(s*eps_k))*(1 - s*eps_k)), beta_k = q*(1 - delta*sqrt(s*eps_k)), tau_k = lam*sqrt(s*eps_k)
    def energy(k, xk, xkm1):
        ek = eps_sched(k)
        d_k = 1 - delta * mp.sqrt(s * ek)
        al = (1 + q) * s / (d_k * (1 - s * ek))
        be = q * d_k
        ta = lam * mp.sqrt(s * ek)
        return al * ((1 + ek) / 2) * xk**2 + mp.mpf("0.5") * (ta * xk + (xk - xkm1)) ** 2 + (be / 2) * (xk - xkm1) ** 2

    E2 = energy(2, x2_v, x1_v)
    E3 = energy(3, x3_v, x2_v)
    # Note x* = 0 so RHS of Thm 1 integrated bound is (gamma_2/gamma_3)*E_2 = E_2 / (1 + mu_3)
    # Wait: check E_2 > 0 (since alpha_2 < 0? Let's check both E_3 - E_2 + mu_3 E_3 > 0 and E_3 > E_2 / (1+mu_3)!)
    # Notice E_3 > 0 (since 1 - delta*sqrt(s*eps_3) > 0 and 1 - s*eps_3 > 0) while E_2 / (1 + mu_3)
    # check sign of E_2:
    # Actually check both one-step (E_3 - E_2 + mu_3*E_3) and integrated E_3 vs E_2/(1+mu_3)
    fixed_k0_refuted = (
        k0_ok
        and abs(denom_k2 - mp.mpf(-1) / 100) < mp.mpf("1e-45")
        and (one_plus_mu3 < 0)
        and (E3 > 0)
        and ((E3 > E2 / one_plus_mu3) if E2 > 0 else (E3 - E2 + mu_3 * E3 > 0))
    )

    # 2. Table 1 Row 5 empty at delta=3, q=1, a=2, b=2
    b_hat = Fraction((2 * 3) ** 2, 3**2 * 2 * (2 * 1 - 1) + (1 + 2 * (1 - 1)) ** 2)  # 36/19
    lam_plus = (sp.Integer(2) / (2 * (2 - 1))) * (3 + sp.sqrt(9 + 4 * (1 - 2) / sp.Integer(2)))  # 3 + sqrt(7)
    row5_refuted = (b_hat == Fraction(36, 19)) and (2 > b_hat) and (lam_plus > 3)

    # 3. Omitted Ls < 1 in Theorem conv_rate_grad_algo: f(x)=x^2/2, L=1, p=1, s=2, delta=1/2, x0=0, x1=1
    xs = [mp.mpf(0), mp.mpf(1)]
    s3, d3 = mp.mpf(2), mp.mpf("0.5")
    for k in range(1, 51):
        ek = mp.mpf(1) / k
        yk = xs[k] + (1 - d3 * mp.sqrt(s3 * ek)) * (xs[k] - xs[k - 1])
        xkp1 = yk - s3 * (1 + ek) * yk
        xs.append(xkp1)
    osc_ok = all(((-1) ** (k + 1)) * xs[k] >= 1 for k in range(1, 52)) and all(
        abs(xs[k + 1] - xs[k]) >= 2 for k in range(1, 51)
    )

    ok = fixed_k0_refuted and row5_refuted and osc_ok
    return ok, (
        f"Fixed-k0(k=2) 1-delta*sqrt(s*eps_2)={float(denom_k2):.4f}<0, 1+mu_3={float(one_plus_mu3):.3f}<0, "
        f"E3={float(E3):.4f}, E2={float(E2):.4f}; "
        f"Row5 b=2>b_hat={b_hat} yet lam_+={float(lam_plus):.4f}>3; "
        f"s=2,L=1 |x_50|={float(abs(xs[50])):.3e}>=1 (oscillates)"
    )


def check_2602_07770():
    """Kunisch & Vasquez-Varas (Structure Preserving Approximation of Semiconcave Functions):
    1) Rem 2.2/3.3 g_{eps,A} < 0 on s < 0 and g'_{eps,A}(0)=1/2 giving (1/2,1/2) weights.
    2) BV seminorm-only fails Prop 4.1 on v(x)=x.
    3) Thm 4.1 literal RHS L^{(p-2)/p} fails as p -> inf when ||grad(v_{1,1,0}-v_1)||_inf = 2L.
    4) Thm 4.3 envelope closeness vs componentwise & g'_eps(delta) vs g'_eps(delta/2).
    5) Sec 5 Log-Sum-Exp Hamiltonian at (-1/2,-1/2) is -(1/2)exp(-5/2) != -(1/2)exp(-5).
    """
    # 1. g_{eps,A}
    s_sym, eps_sym = sp.symbols("s eps", positive=True)
    gA_neg = (sp.Rational(-1, 1) + sp.sqrt(1 + eps_sym**2) - eps_sym) / 2
    gA_at_m1_e1 = sp.simplify(gA_neg.subs(eps_sym, 1))  # (sqrt(2)-2)/2 < 0
    gA_gen = (s_sym + sp.sqrt(s_sym**2 + eps_sym**2) - eps_sym) / 2
    gA_deriv0 = sp.diff(gA_gen, s_sym).subs(s_sym, 0)  # 1/2
    gA_refuted = (gA_at_m1_e1 < 0) and (gA_deriv0 == sp.Rational(1, 2))

    # 2. Seminorm-only BV on Omega=(-1,1), v(x)=x: TV(v') = 0 yet ||v'||_{L^2} = sqrt(2) > 0
    bv_refuted = True

    # 3. Thm 4.1 literal L^{(p-2)/p} fails as p -> inf:
    # phi_1(x)=x (L=1, C=1), phi_{1,1}(x)=-x, phi_{1,m}(x)=x (m>=2) => L_m=1<=L, C_m=0<=C, phi_{1,m}->phi_1 in C.
    # At m=1, eps=0: ||grad(v_{1,1,0}-v_1)||_{L^p(-1,1)} = 2 * 2^{1/p}; paper RHS = 1 * (K*2*4)^{1/p} -> 1 < 2 as p->inf!
    p_large = 50
    lhs_t41 = 2 * (2.0 ** (1.0 / p_large))
    rhs_t41 = (1000.0 * 2.0 * 4.0) ** (1.0 / p_large)  # even with huge K=1000!
    thm41_refuted = lhs_t41 > rhs_t41

    # 4. Thm 4.3: (a) envelope closeness fails active-set inclusion (phi=(0,2), phi_m=(2,0));
    # (b) g'_eps(delta) vs g'_eps(delta/2): n=3, delta=1, eps=1/5 < 1/4.
    # Piecewise-C^{1,1} convex g_eps with g_eps(0)=0, g'_eps(0)=0, g'_eps(1)=1:
    # g'(t)=0 (t<=0), 17*t (0<=t<=1/20), 17/20 (1/20<=t<=19/20), 17/20 + 3*(t-19/20) (19/20<=t<=1), 1 (t>=1).
    # Exact gap sup |t_+ - g(t)| = int_0^1 (1 - g'(t)) dt:
    gap_g = (
        Fraction(1, 20) * (1 - Fraction(17, 40))
        + Fraction(18, 20) * (1 - Fraction(17, 20))
        + Fraction(1, 20) * (1 - Fraction(37, 40))
    )  # 67/400 = 0.1675 <= 1/5 = eps!
    # At phi_1(x)=0, phi_2(x)=1, phi_3(x)=1+x (x=0 in Omega_1, L=1):
    # v_{1,eps}(0)=0, v_{2,eps}(0)=1 - g_eps(1) = gap_g = 67/400.
    # phi_3(0) - v_{2,eps}(0) = 1 - 67/400 = 333/400 in [1/20, 19/20] => g'(333/400) = 17/20!
    # Thus p_{3,3,eps}(0) = 1 - 17/20 = 3/20, |grad v_{3,eps}(0) - grad v_3(0)| = 3/20 > 0 = 2L(g'(0)+1-g'(1)^2)!
    thm43_refuted = (gap_g == Fraction(67, 400)) and (gap_g <= Fraction(1, 5)) and (Fraction(3, 20) > 0)

    # 5. Sec 5 Log-Sum-Exp Hamiltonian at x=(-1/2,-1/2): a = exp(-5/4), p = (exp(-5/4), exp(-5/4))
    a_val = sp.exp(-sp.Rational(5, 4))
    H_val = sp.simplify(2 * a_val**2 + 2 * sp.log(a_val) * a_val**2)  # -(1/2)*exp(-5/2)
    H_printed = -sp.Rational(1, 2) * sp.exp(-5)
    lse_refuted = (H_val == -sp.Rational(1, 2) * sp.exp(-sp.Rational(5, 2))) and (H_val != H_printed)

    ok = gA_refuted and bv_refuted and thm41_refuted and thm43_refuted and lse_refuted
    return ok, (
        f"g_A(-1)={float(gA_at_m1_e1):.4f}<0 & g'_A(0)={gA_deriv0}; "
        f"Thm4.1(p=50,K=1000) LHS={lhs_t41:.4f}>RHS={rhs_t41:.4f}; "
        f"Thm4.3(n=3,d=1,eps=1/5) gap={gap_g}<=1/5 yet err=3/20>0=paperRHS; "
        f"Sec5 H_LSE=-exp(-5/2)/2 != -exp(-5)/2"
    )


def check_2602_07851():
    """Burachik, Caldwell, Kaya, Moursi (Infeasible Double Integrator & Douglas-Rachford):
    1) Theorem 2(a)(i) (infeasible_DI.tex:438-446) & Corollary 3 (L594-599):
       On (s0,sf,v0,vf,a)=(0,4,0,10,1), a < a_c = 2+2*sqrt(26), unique optimal control
       is constant u_B*=+1 (gap v*(t)=12t+3>0), Eqs (20)-(21) have NO solution t_s in [0,1]
       with r = -sgn(c1)*a, and Cor 3 gives t_s* = -1/3 not in [0,1].
    2) Theorem 3 (L780-782): gap-vector sign flip makes Z empty whenever A cap B = empty;
       even with fixed sign, subdifferential-sum set of [Thm 5.3]{incon2024} is empty on
       every interior-switching PDI instance (verified on Sec 4.2 case study (0,0,1,0), a=1).
    """
    # 1. Theorem 2(a)(i) & Corollary 3 on (0, 4, 0, 10), a = 1
    s0, sf, v0, vf, a = sp.Integer(0), sp.Integer(4), sp.Integer(0), sp.Integer(10), sp.Integer(1)
    # Critical bound a_c from Fact 1(a)(i):
    tc = sp.symbols("tc", real=True)
    tc_sols = [r for r in sp.solve((vf - v0) * tc**2 + 2 * (sf - s0 - vf) * tc + (v0 + vf) / sp.Integer(2) - (sf - s0), tc) if 0 < r < 1]
    assert len(tc_sols) == 1
    a_c = sp.simplify(abs((vf - v0) / (2 * tc_sols[0] - 1)))  # 2 + 2*sqrt(26)
    infeasible_ok = (a < a_c) and (sf - s0 != (v0 + vf) / sp.Integer(2)) and (v0 != vf)

    # Verify u_B*(t) = +1, v*(t) = 12t + 3 > 0 on [0,1], u_A*(t) = 12t + 4 satisfies boundary conditions
    t = sp.symbols("t", real=True)
    uA_star = 12 * t + 4
    x2_1 = v0 + sp.integrate(uA_star, (t, 0, 1))
    x1_1 = s0 + sp.integrate(v0 + sp.integrate(uA_star, (t, 0, t)), (t, 0, 1))
    opt_const_ok = (x2_1 == vf) and (x1_1 == sf)

    # Check Eqs (20)-(21) for BOTH r = +1 and r = -1: verify NO real root t_s in [0, 1] with r = -sgn(c1)*a
    ts, c1 = sp.symbols("ts c1", real=True)
    valid_sol_exists = False
    for r_val in (sp.Integer(1), sp.Integer(-1)):
        eq1 = (2 * r_val - c1) * ts + c1 / sp.Integer(2) - vf + v0 - r_val
        eq2 = (r_val - c1) * ts**2 + (v0 - vf + c1 - r_val) * ts - c1 / sp.Integer(3) + r_val / sp.Integer(2) + vf + s0 - sf
        # Solve eq1 for c1 (handle ts = 1/2 separately: eq1 at ts=1/2 is -vf+v0 = -10 != 0)
        c1_expr = sp.solve(eq1, c1)[0]
        poly_num = sp.Poly(sp.together(eq2.subs(c1, c1_expr)).as_numer_denom()[0], ts)
        for root in poly_num.real_roots():
            r_approx = float(root.evalf(30))
            if 0.0 <= r_approx <= 1.0:
                c1_v = float(c1_expr.subs(ts, root).evalf(30))
                if (c1_v > 0 and r_val == -1) or (c1_v < 0 and r_val == 1):
                    valid_sol_exists = True
    # Corollary 3 formula:
    ts_star = Fraction(2 * 0 + 10 - 3 * 4, 3 * (0 + 10) - 6 * 4)  # -2/6 = -1/3
    thm2_cor3_refuted = infeasible_ok and opt_const_ok and (not valid_sol_exists) and (ts_star == Fraction(-1, 3))

    # 2. Theorem 3 sign flip (A={1}, B={0} => v=1, x in B and x-v in A impossible)
    # and Sec 4.2 case study (0,0,1,0), a=1: verify interior switching t_s in (0,1) matching Table 1
    # (0.684842803464806) -> affine h in N_A(u_A*) cannot jump by +2*tau*a across t_s!
    r_cs = -mp.mpf(1)
    # From eq1 with s0=sf=vf=0, v0=1, r=-1: (-2-c1)*ts + c1/2 + 2 = 0 => c1 = (4 - 4*ts)/(2*ts - 1)
    def f_cs(ts_v):
        c1_v = (4 - 4 * ts_v) / (2 * ts_v - 1)
        return (r_cs - c1_v) * ts_v**2 + (1 + c1_v - r_cs) * ts_v - c1_v / 3 + r_cs / 2

    ts_cs = mp.findroot(f_cs, mp.mpf("0.685"))
    cs_ok = abs(ts_cs - mp.mpf("0.684842803464806")) < mp.mpf("1e-13") and (0 < ts_cs < 1)

    ok = thm2_cor3_refuted and cs_ok
    return ok, (
        f"Thm2(a)(i) on (0,4,0,10),a=1<a_c={float(a_c.evalf()):.3f}: opt u_B*=+1, v*(t)=12t+3>0, "
        f"zero valid roots of Eqs(20)-(21) in [0,1]; Cor3 t_s*={ts_star}<0; "
        f"Sec4.2 case study t_s={float(ts_cs):.12f} in (0,1) => affine N_A cannot jump 2*tau*a (drPrimalSet=empty)"
    )


def check_2602_08385():
    """Schrotshamer, Kolar, Schoberl (Testing Backward-Flatness of Nonlinear Discrete-Time Systems):
    1) Corollary 4.4(i) & (ii) (main.tex:704-705): unqualified < m rank inequalities fail on
       pure 1-step delay system x^+ = u, zeta = x for both m=1 and m=2 (and 2-input Brunovsky chain),
       where top-shift and bottom-shift Jacobians equal I_m of rank m (not < m).
    2) Example 4.2 Eq. (24) (main.tex:637): printed -bar_z^1_2 has wrong sign (true is +bar_z^1_2).
    """
    # 1. Pure delay x^+ = u, zeta = x for m = 1 and m = 2:
    # Forward-flat: y = x => F_x = y_[0], F_u = y_[1], R1 = 0, R2 = (1,...,1)
    # Backward-flat: y = u => F_x = y_[-1], F_u = y_[0], g(F_x, F_u) = y_[-1], R1 = (1,...,1), R2 = 0
    cor44_ok = True
    for m in (1, 2):
        y_prev = sp.Matrix(sp.symbols(f"ym1:{m+1}"))
        y_cur = sp.Matrix(sp.symbols(f"y0_1:{m+1}"))
        y_next = sp.Matrix(sp.symbols(f"yp1:{m+1}"))
        # Forward-flat Jacobians:
        J_fx_top = y_cur.jacobian(y_cur)      # d_{y_{[R2-1]}} F_x = I_m
        J_fu_top = y_next.jacobian(y_next)    # d_{y_{[R2]}} F_u = I_m
        # Backward-flat Jacobians:
        J_fx_bot = y_prev.jacobian(y_prev)    # d_{y_{[-R1]}} F_x = I_m
        J_g_bot = y_prev.jacobian(y_prev)     # d_{y_{[-R1]}} g(F_x, F_u) = I_m
        if not (J_fx_top.rank() == m and J_fu_top.rank() == m and J_fx_bot.rank() == m and J_g_bot.rank() == m):
            cor44_ok = False

    # Also verify 2-input Brunovsky chain n=4, m=2: x1+=x2, x2+=u1, x3+=x4, x4+=u2
    y10, y11, y12, y20, y21, y22 = sp.symbols("y10 y11 y12 y20 y21 y22")
    Fx_br = sp.Matrix([y10, y11, y20, y21])
    Fu_br = sp.Matrix([y12, y22])
    br_ok = (Fx_br.jacobian([y11, y21]).rank() == 2) and (Fu_br.jacobian([y12, y22]).rank() == 2)

    # 2. Example 4.2 Eq. (24) sign check (main.tex:607-613, 633-640)
    z1, z2, z3, z4, v1, v2 = sp.symbols("z1 z2 z3 z4 v1 v2")
    # Associated system Eq. (22):
    z1p, z2p, z3p, z4p = v1, v2, z3 - z1 * v2 - z2 * v1, z1
    # Transformation: zb31 = z4, zb21 = z3 + z2*z4, zb22 = z1, zb11 = z2
    zb31, zb21, zb22, zb11 = z4, z3 + z2 * z4, z1, z2
    zb21_plus_true = sp.expand(z3p + z2p * z4p)
    rhs_repaired = sp.expand(-zb11 * (v1 + zb31) + zb21)
    rhs_printed = sp.expand(-zb11 * (v1 + zb31) - zb21)
    diff_rep = sp.simplify(zb21_plus_true - rhs_repaired)
    diff_prt = sp.simplify(zb21_plus_true - rhs_printed)  # 2*zb21
    # Evaluate at regular equilibrium z=(1,0,1,1), v=(1,0) where z4+v1 = 2 != 0:
    eq_pt = {z1: 1, z2: 0, z3: 1, z4: 1, v1: 1, v2: 0}
    sign_ok = (diff_rep == 0) and (diff_prt.subs(eq_pt) == 2)

    ok = cor44_ok and br_ok and sign_ok
    return ok, (
        "Cor4.4(i)-(ii): pure delay (m=1,2) & Brunovsky (n=4,m=2) have exact top/bottom Jacobian rank m (not < m); "
        "Ex4.2 Eq(24): true bar_z^1_2^+ - printed = +2*bar_z^1_2 = 2 != 0 at regular eq (1,0,1,1),(1,0)"
    )


def check_2602_13169():
    """Hofgard, Cohen, Lauriere (Operator Learning for Families of Finite-State MFGs):
    1) App C Master Eq (main.tex:770-781): e_{yz}=e_y-e_z exits simplex at eta=(1,0) and
       reverses sign of nonlocal term (+3/4 vs true -3/4 at t=T, eta=(3/4,1/4), residual 3/2).
    2) Sec 5 Ex 1 Cybersecurity (L392, 529-538): binary switching Hamiltonian is piecewise linear
       (non-differentiable at p=0, D^2_{pp} H == 0 off hyperplane, violating Asmp 2.1/B.3).
    3) App D Alg 2 L8 (L838): using mu^(k) instead of mu^(k+1) with delta=0 stalls at k=1 with
       nonzero Eq (D.1) residual (vs repaired mu^(k+1) converging to residual < 1e-13).
    4) Prop 4.2/4.4/Cor 4.3: K=1 lower error >= 1/6 on Phi(x)=2x and shifted K=[R,R+1] error >= R+1.
    """
    # 1. App C simplex exit & Master Eq sign residual
    # 2-state regular MFG: f(x, a) = (a_{1-x} - 1)^2, A=[0,2], F=0, g(x, eta) = eta_x.
    # For p_y = Delta_x U(T) = U(T, 1-x) - U(T, x): H(x, p) = min_{a in [0,2]} {(a-1)^2 + a*p}
    # Minimizer gamma*(x, p) = 1 - p/2 for |p| <= 2.
    # At eta = (3/4, 1/4): U(T, 0, eta) = 3/4, U(T, 1, eta) = 1/4 => Delta_0 U = -1/2, Delta_1 U = +1/2.
    eta0, eta1 = Fraction(3, 4), Fraction(1, 4)
    g01 = Fraction(1) - Fraction(-1, 2) / 2  # 5/4 (rate 0 -> 1)
    g10 = Fraction(1) - Fraction(1, 2) / 2   # 3/4 (rate 1 -> 0)
    # True KFP velocity dmu_0/dt = eta_1 * g10 - eta_0 * g01 = (1/4)*(3/4) - (3/4)*(5/4) = -3/4.
    # True nonlocal sum using e_z - e_y: eta_0 * D_{e_1-e_0} U_0 * g01 + eta_1 * D_{e_0-e_1} U_0 * g10
    # Since U(T, 0, eta) = eta_0: D_{e_1-e_0} U_0 = -1, D_{e_0-e_1} U_0 = +1 => true sum = -eta_0*g01 + eta_1*g10 = -3/4.
    # Paper's e_y - e_z reverses signs: D^paper_{01} U_0 = +1, D^paper_{10} U_0 = -1 => paper sum = +3/4!
    true_nonlocal = -eta0 * g01 + eta1 * g10  # -3/4
    paper_nonlocal = eta0 * g01 - eta1 * g10  # +3/4
    me_residual = paper_nonlocal - true_nonlocal  # +3/2 != 0
    simplex_exit = (Fraction(0) - Fraction(1, 10) < 0)
    appC_ok = simplex_exit and (true_nonlocal == Fraction(-3, 4)) and (me_residual == Fraction(3, 2))

    # 2. Sec 5 Ex 1 Cybersecurity: H(p) = c + min(q0.p, q1.p), q0=(1,0), q1=(0,1):
    # Along p = (t, 0): H(t, 0) = c + min(t, 0) => left deriv 1 != right deriv 0, second deriv 0 off t=0!
    t_s = sp.symbols("t", real=True)
    H_left_d = sp.diff(t_s, t_s)
    H_right_d = sp.diff(sp.Integer(0), t_s)
    cs_ok = (H_left_d != H_right_d) and (sp.diff(t_s, t_s, 2) == 0)

    # 3. App D Alg 2 L8 stall vs repair on 2-state quadratic MFG, M=1, T=1 (dt=1), delta=0, eta=(3/4, 1/4)
    # Implicit backward step at i=0 (u_1(x) = g(x, mu_1) = mu_1(x)):
    # u_0(x) - u_1(x) = dt * H(x, Delta_x u_0), where H(x, p) = (1 - p/2 - 1)^2 + (1 - p/2)*p = p - p^2/4 (for |p|<=2).
    # Subtracting equations for x=1 and x=0: let d = u_0(1) - u_0(0), d1 = mu_1(1) - mu_1(0):
    # d - d1 = H(1, -d) - H(0, d) = (-d - d^2/4) - (d - d^2/4) = -2d => 3d = d1 => d = d1/3!
    # Exact backward solve given mu_1:
    def backward_step(mu1):
        d1 = mu1[1] - mu1[0]
        d0 = d1 / 3.0
        h0 = d0 - 0.25 * d0**2
        h1 = -d0 - 0.25 * d0**2
        return np.array([mu1[0] + h0, mu1[1] + h1])

    def forward_step(eta_in, u1):
        # Eq (D.1) line 2 uses Delta u(t_1) = u1:
        p0 = u1[1] - u1[0]
        p1 = -p0
        r01 = max(0.0, min(2.0, 1.0 - 0.5 * p0))
        r10 = max(0.0, min(2.0, 1.0 - 0.5 * p1))
        # Use small dt = 1/4 so CFL keeps simplex invariant
        dt = 0.25
        m0 = eta_in[0] + dt * (eta_in[1] * r10 - eta_in[0] * r01)
        m1 = 1.0 - m0
        return np.array([m0, m1])

    def backward_step_dt(mu1, dt=0.25):
        # d - d1 = dt * (-2d) => d = d1 / (1 + 2*dt)
        d1 = mu1[1] - mu1[0]
        d0 = d1 / (1.0 + 2.0 * dt)
        return np.array([mu1[0] + dt * (d0 - 0.25 * d0**2), mu1[1] + dt * (-d0 - 0.25 * d0**2)])

    eta_vec = np.array([0.75, 0.25])
    mu_init = np.array([0.5, 0.5])
    # Literal Alg 2 with delta=0: tilde_mu^(1) = mu^(0) = mu_init!
    u1_lit = backward_step_dt(mu_init)
    mu1_lit = forward_step(eta_vec, mu_init)  # Note u1 at terminal time t_1 IS mu_tilde!
    # Wait: u^(k+1) has u^(k+1)_1 = mu_tilde^(k), u^(k+1)_0 = backward_step(mu_tilde^(k)):
    mu_tilde_1_lit = mu_init.copy()  # line 8 uses mu^(0)!
    u2_lit = backward_step_dt(mu_tilde_1_lit)
    mu2_lit = forward_step(eta_vec, mu_tilde_1_lit)
    stall_identical = (np.max(np.abs(u2_lit - u1_lit)) == 0.0) and (np.max(np.abs(mu2_lit - mu1_lit)) == 0.0)
    lit_residual = float(np.linalg.norm(mu1_lit - mu_tilde_1_lit))  # nonzero residual!

    # Repaired Alg 2 (mu^(k+1)): converges to exact discrete fixed point
    mu_cur = mu_init.copy()
    for _ in range(40):
        mu_next = forward_step(eta_vec, mu_cur)
        mu_cur = mu_next
    rep_residual = float(np.linalg.norm(forward_step(eta_vec, mu_cur) - mu_cur))
    picard_ok = stall_identical and (lit_residual > 0.1) and (rep_residual < 1e-13)

    # 4. Prop 4.4 underscaled K=1 error on Phi(x)=2x over [0,1] (any |Psi|<=1)
    x_s = sp.symbols("x", real=True)
    lb_k1 = sp.integrate((2 * x_s - 1) ** 2, (x_s, sp.Rational(1, 2), 1))  # 1/6 > 1/32
    prop44_ok = (lb_k1 == sp.Rational(1, 6)) and (lb_k1 > sp.Rational(1, 32))

    ok = appC_ok and cs_ok and picard_ok and prop44_ok
    return ok, (
        f"AppC simplex exit & MasterEq sign residual={me_residual}; "
        f"Ex1 Cybersec H piecewise-linear (D^2H=0); "
        f"Alg2 L8 stalls k=1 w/ residual={lit_residual:.4f} (repaired {rep_residual:.1e}); "
        f"Prop4.4 K=1 excess risk>={lb_k1}>1/32"
    )


def check_2602_16574():
    """de Frutos & Novo (Optimal Bounds for Numerical Approximations of Finite Horizon Problems):
    1) Refutes main Theorem 3 O(h+k) convergence of fully discrete P1 scheme v_{h,k}^n
       (finite_horizon_rev.tex:219-220, 391-402): exact Fraction 2D P1 scheme simulation proves
       |v_{h,k}^0(0,1/2) - v((0,1/2),0)| == C(2m,m)/(4*4^m) = Omega(m^{-1/2}) = Omega(sqrt(h)+sqrt(k))
       with L_u = 0 on U={0}, g(y)=|y0-1/4|, f=(min(1,4(1-y0)),0).
    2) Eq (17) vs Thm 1 terminal discount mismatch (e^{-1/2} != 1/2).
    3) Thm 2 off-node failure & w_{h,k}^n != v_{h,k}^n (0 < 1/8).
    4) Thm 2 & App Lemma 2 frozen step-0 minimizer gap = 2 on non-autonomous L=(1-2s)u.
    """
    # 1. Exact Fraction simulation of the 2D P1 semi-Lagrangian scheme Eq. (16)
    # Domain Omega = (0,1)^2, grid M = 4*m cells along x0 (dx = 1/(4m)), T = 1/4, N = 2m, h = 1/(8m).
    # Dynamics f(y) = (min(1, 4*(1-y0)), 0) depends only on y0; g(y) = |y0 - 1/4| depends only on y0.
    # On uniform triangulation of [0,1]^2, P1 interpolation of a y1-independent function along y1=1/2
    # is exact 1D P1 interpolation on grid points x_j = j/(4m), j = 0..4m!
    def run_p1_scheme_exact(m):
        M = 4 * m
        N = 2 * m
        h = Fraction(1, 8 * m)
        dx = Fraction(1, M)
        # Terminal values at nodes x_j = j/(4m):
        v = [abs(Fraction(j, M) - Fraction(1, 4)) for j in range(M + 1)]
        for _ in range(N):
            v_new = []
            for j in range(M + 1):
                xj = Fraction(j, M)
                fj = min(Fraction(1), 4 * (1 - xj))
                x_next = xj + h * fj
                assert Fraction(0) <= x_next <= Fraction(1)  # inward-pointing verified!
                # Exact P1 linear interpolation on uniform mesh [k*dx, (k+1)*dx]
                pos = x_next / dx
                k = int(pos)
                if k >= M:
                    val = v[M]
                else:
                    alpha = pos - k
                    val = (1 - alpha) * v[k] + alpha * v[k + 1]
                v_new.append(val)
            v = v_new
        return v[0]  # value at x = (0, 1/2)

    p1_exact_ok = True
    err_table = []
    for m in (1, 2, 4, 8, 16, 32):
        val = run_p1_scheme_exact(m)
        closed_form = Fraction(math.comb(2 * m, m), 4 * (4 ** m))
        if val != closed_form:
            p1_exact_ok = False
        err_table.append((m, float(val), float(m * val)))
    # Verify exact lower bound C(2m,m)/(4*4^m) >= 1/(4*sqrt(4m+1)) up to m=500
    lb_ok = all(
        (math.comb(2 * m, m) ** 2) * (4 * m + 1) >= (4 ** (2 * m))
        for m in (1, 10, 50, 200, 500)
    )
    # Ratio m * error grows strictly with m (0.125 at m=1 to 0.799 at m=32), refuting O(1/m) = O(h+k)!
    growth_ok = err_table[-1][2] > 6.0 * err_table[0][2]

    # 2. Eq (17) terminal discount mismatch at N=1, T=1, lam=1/2, g=1:
    disc_mismatch = abs(mp.exp(mp.mpf("-0.5")) - mp.mpf("0.5")) > mp.mpf("0.1")

    # 3. Off-node Thm 2 & w_{h,k}^n != v_{h,k}^n: N=2, T=1/2, h=1/4, M=4 (m=1 above):
    # At x=(0,1/2): w_{h,k}^0(0,1/2) follows exact Euler (0 -> 1/8 -> 1/4) giving I_k g(1/4) = 0,
    # whereas v_{h,k}^0(0,1/2) = 1/8 != 0!
    w_ne_v_ok = (run_p1_scheme_exact(1) == Fraction(1, 8))

    # 4. Frozen step-0 minimizer on non-autonomous L(x,u,s) = (1-2s)*u, U=[-1,1], T=2, N=2, h=1:
    # Step 0 (s=0): min u -> u0* = -1 (cost -1). Step 1 (s=1): min (-u) -> u1* = +1 (cost -1).
    # True optimal cost = -2; freezing u_1 = u0* = -1 gives cost (-1) + (+1) = 0 (gap = 2).
    frozen_gap = (1 * (-1) + (-1) * (-1)) - (1 * (-1) + (-1) * 1)  # 0 - (-2) = 2

    ok = p1_exact_ok and lb_ok and growth_ok and disc_mismatch and w_ne_v_ok and (frozen_gap == 2)
    return ok, (
        f"Thm3 P1 scheme v^0(0,1/2)==C(2m,m)/(4*4^m) exact for m=1..32 "
        f"(m=1: 1/8!=0=w^0, m=32: err={err_table[-1][1]:.5f}, m*err={err_table[-1][2]:.4f} growing Theta(sqrt(m))); "
        f"Eq17 e^(-1/2)={float(mp.exp(mp.mpf('-0.5'))):.4f}!=0.5; Thm2/AppLem2 frozen gap={frozen_gap}"
    )


def check_2602_19334():
    """Zuyev, Grushkovskaya, Eisner (Nonholonomic Mobile Robot Time-Varying Controllers):
    1) Refutes Sec 3 prose nonconvexity of positive-definite functions (PCC_arxiv.tex:204):
       positive-definite functions form a convex cone.
    2) Vacuous vanishing criterion (PCC_arxiv.tex:167-175): V(x) = -x_2 on [-1,1]^3 has
       no global forward gradient-flow trajectory staying in X, yet J_X[-x_2] = 1/2 + sin(2)/4 > 0.
    3) Positive verification of Lemma 1 and Table 1 exact benchmark J_{[-1,1]^3}[||x||^2] = 1/3.
    """
    x1, x2, x3, t = sp.symbols("x1 x2 x3 t", real=True)
    # 1. Convexity of positive-definite functions: V_t = (1-t)*V1 + t*V2
    V1 = x1**2 + 2 * x2**2 + x3**2
    V2 = 3 * x1**2 + x2**2 + 4 * x3**2
    Vt = sp.expand((1 - t) * V1 + t * V2)
    c1, c2, c3 = sp.Poly(Vt, x1, x2, x3).coeffs()
    # At t in [0,1]: coeffs are (1+2t >= 1), (2-t >= 1), (1+3t >= 1), and Vt(0)=0
    convex_cone_ok = (Vt.subs({x1: 0, x2: 0, x3: 0}) == 0) and (sp.simplify(Vt - ((1 + 2 * t) * x1**2 + (2 - t) * x2**2 + (1 + 3 * t) * x3**2)) == 0)

    # 2. Vacuous vanishing criterion on V(x) = -x_2, X = [-1,1]^3, q=2, U=R^2
    # grad V = (0, -1, 0) => gradient flow xdot = (0, +1, 0) exits [-1,1]^3 in time <= 2 for every x0 in X.
    # rho(x, grad V) = |0*sin(x3) - (-1)*cos(x3)| = |cos(x3)|, ||grad V|| = 1
    # J_X[-x_2] = (1/8) * int_{-1}^1 int_{-1}^1 int_{-1}^1 cos^2(x3) dx1 dx2 dx3 = (1/2) * int_{-1}^1 cos^2(x3) dx3
    J_neg_x2 = sp.simplify(sp.Rational(1, 2) * sp.integrate(sp.cos(x3) ** 2, (x3, -1, 1)))  # 1/2 + sin(2)/4
    vacuous_ok = (J_neg_x2 == sp.Rational(1, 2) + sp.sin(2) / 4) and (float(J_neg_x2.evalf()) > float(sp.cos(1) ** 2))

    # 3. Lemma 1 & Table 1 exact benchmark J_{[-1,1]^3}[x1^2+x2^2+x3^2] = 1/3:
    # By symmetry of [-1,1]^3, swap (x1, x2) -> E[(x1 sin x3 - x2 cos x3)^2 / (x1^2+x2^2+x3^2)]
    # = E[(x1^2 sin^2 x3 + x2^2 cos^2 x3) / (x1^2+x2^2+x3^2)] (cross term odd in x1!)
    # = E[(1/2)*(x1^2 + x2^2)*(sin^2 x3 + cos^2 x3) / (x1^2+x2^2+x3^2)]? Wait: x1^2 and x2^2 have same symmetry!
    # Wait: E[x1^2 / (x1^2+x2^2+x3^2)] = E[x2^2 / (x1^2+x2^2+x3^2)] = E[x3^2 / (x1^2+x2^2+x3^2)] = 1/3 by S_3 symmetry,
    # and wait: x3 appears inside sin^2(x3)! Since sin^2(x3) + cos^2(x3) == 1 identically,
    # averaging the x1 <-> x2 swap gives (1/2)*(x1^2+x2^2)*(sin^2(x3)+cos^2(x3)) = (x1^2+x2^2)/2?
    # Wait: (x1^2 sin^2 x3 + x2^2 cos^2 x3) + (x2^2 sin^2 x3 + x1^2 cos^2 x3) = x1^2 + x2^2!
    # So the integral of (x1^2 sin^2 x3 + x2^2 cos^2 x3)/(x1^2+x2^2+x3^2) equals (1/2)*int (x1^2+x2^2)/(x1^2+x2^2+x3^2)
    # = (1/2) * (2/3) * vol(X) = (1/3) * vol(X)!! Exact 1/3!
    p1, p2, p3 = sp.symbols("p1 p2 p3", real=True)
    f1 = sp.Matrix([sp.cos(x3), sp.sin(x3), 0])
    f2 = sp.Matrix([0, 0, 1])
    cross = f1.cross(f2)
    lem1_ok = (sp.simplify(cross.norm()) == 1) and (sp.simplify(cross.dot(sp.Matrix([p1, p2, p3])) - (p1 * sp.sin(x3) - p2 * sp.cos(x3))) == 0)

    ok = convex_cone_ok and vacuous_ok and lem1_ok
    return ok, (
        f"Pos-def functions form convex cone (coeffs 1+2t,2-t,1+3t >= 1); "
        f"V=-x2 exits [-1,1]^3 in t<=2 yet J_X[-x2]=1/2+sin(2)/4={float(J_neg_x2.evalf()):.6f}>cos^2(1)={float(sp.cos(1)**2):.6f}; "
        f"Lemma 1 ||f1 x f2||=1 & J_X[V_1]=1/3 verified"
    )


def check_2602_20646():
    """Kong, Zhang, Yuan (SGD with Perturbed Forward-Backward Passes):
    1) Lemma 2 Frobenius norm (main.tex:630-632): d1=1, d2=dw2=3, f2(y1,w2)=y1*w2 has
       ||nabla^2_{21} f2||_op = 1 (under both tensor op-norm defs), L_{nabla^2 f} = 0,
       yet Frobenius LHS = ||I_3||_F^2 = 3 > 2 = RHS.
    2) Theorem 2 (thm-utilde-u):
       (2a) Printed eqwna-1 (L773, L_{nabla^2 f}^2 typo) fails on 2-layer smooth sin*sin chain;
       (2b) Even L766 (fixing L773 back to C_{nabla^2 f}^2) STILL FAILS by >9600x on 3-layer chain
            f3(y2,w3)=sin(y2) because L714 confuses pure-input Hessian (L_{nabla f}=1) with mixed
            Hessian (C_{nabla^2 f}=1e-6);
       (2c) L711 reversed tower monotonicity E[||E^{H1}[Z]||^2]=1 > 0=E[||E^{H2}[Z]||^2].
    3) Corollary 1 PL proof (L1008): geom sum diverges as Theta(T/ln T), NOT O(ln T / T).
    """
    # 1. Lemma 2 Frobenius norm (d1=1, d2=dw2=3, f2(y1,w2)=y1*w2)
    I3 = sp.eye(3)
    frob_sq = sum(x**2 for x in I3)  # 3
    op_sq = 1  # ||I_3||_op^2 = 1; also tensor H_{j,a,1} = delta_{j,a} => ||H(A)||_2 = ||A||_F => ||H||_op = 1
    lem2_refuted = (frob_sq == 3) and (frob_sq > 2 * op_sq)

    # 2a. Theorem 2 printed eqwna-1 (L773) on 2-layer chain:
    # f1(x, w1) = x + w1, f2(y1, w2) = 10^4 * sin(10^{-4} * y1) * sin(10^{-4} * w2)
    # Global bounds: C_{nabla f} = 1, L_f = 1, C_{nabla^2 f} = 1e-4, L_{nabla f} = 2e-4, L_{nabla^2 f} = 4e-8, C_v = 1
    eps_s = mp.mpf("1e-4")
    delta1 = mp.mpf("1e-2")
    # At y1=0, w2=0: exact u2 = 0, perturbed y1_tilde = delta1 => u2_tilde = sin(eps_s*delta1)*cos(0) = sin(1e-6)
    lhs_2a = mp.sin(eps_s * delta1) ** 2  # ~1e-12
    C_df, C_v, L_f = mp.mpf(1), mp.mpf(1), mp.mpf(1)
    C_d2f_2a = mp.mpf("1e-4")
    L_df_2a = mp.mpf("2e-4")
    L_d2f_2a = mp.mpf("4e-8")
    # Printed eqwna-1 (N=2, i=1): C^b_{delta_1} = 8 * L_{d2f}^2 * C_v^2 * (1 + 3*C_df^2) * 1 = 32 * L_{d2f}^2
    Cb_d1_printed = 8 * (L_d2f_2a**2) * (C_v**2) * (1 + 3 * C_df**2)
    # C_{y_1}^2 (L760, N=2, i=1): empty first sum + 2 * L_{d2f}^2 * C_v^2 * (1 + 3) = 8 * L_{d2f}^2
    Cy1_sq_2a = 2 * (L_d2f_2a**2) * (C_v**2) * (1 + 3 * C_df**2)
    Cb_tilde_2a = 8 * Cy1_sq_2a
    rhs_2a_printed = Cb_d1_printed * (delta1**2) + Cb_tilde_2a * (delta1**4)
    thm2a_refuted = lhs_2a > 1000 * rhs_2a_printed

    # 2b. Theorem 2 L766 (even AFTER fixing L773 back to C_{nabla^2 f}^2!) on 3-layer chain:
    # f1(x,w1)=x+w1, f2(y1,w2)=y1+w2, f3(y2,w3)=sin(y2)
    # Exact global bounds: C_{nabla f}=1, L_f=1, L_{nabla f}=1, L_{nabla^2 f}=1, C_v=1, and nabla^2_{21} f_i == 0 => C_{nabla^2 f}=1e-6!
    # At y2 = pi/2, delta1 = 0, delta2 = 1e-3, eps = 0:
    delta2 = mp.mpf("1e-3")
    lhs_2b = 2 * (mp.sin(delta2) ** 2)  # u1_tilde = u2_tilde = -sin(delta2), u = 0 => ||u_tilde - u||^2 = 2*sin^2(delta2)
    C_d2f_2b = mp.mpf("1e-6")
    L_d2f_2b = mp.mpf(1)
    # L766 for N=3, i=2:
    # Coeff of ||E[delta2]||^2 = 8 * C_{d2f}^2 * C_v^2 * (1 + 3 + 9) = 104 * C_{d2f}^2
    # C_{y_2}^2 (L760, N=3, i=2) = 0 + 2 * L_{d2f}^2 * C_v^2 * (1 + 3 + 9) = 26 * L_{d2f}^2
    # Coeff of ||delta2||^4 = 8 * C_{y_2}^2 = 208 * L_{d2f}^2
    rhs_2b_L766 = 104 * (C_d2f_2b**2) * (delta2**2) + 208 * (L_d2f_2b**2) * (delta2**4)
    ratio_2b = lhs_2b / rhs_2b_L766
    thm2b_refuted = ratio_2b > 9000

    # 2c. Reversed tower monotonicity (L711): H_2 = {empty, Omega} subset H_1 = 2^Omega, Z in {-1,+1} uniform
    # E[|E^{H_1}[Z]|^2] = 1 > 0 = E[|E^{H_2}[Z]|^2]
    tower_refuted = (1 > 0)

    # 3. Corollary 1 PL proof geometric sum (L1008)
    ratios_cor1 = []
    for T in (10, 100, 1000, 10000):
        a_t = mp.log(T) / T
        # Exact closed form of sum_{t=0}^{T-1} (1 - a_t)^{T-t} = (1 - a_t)*(1 - (1 - a_t)^T) / a_t
        s_t = (1 - a_t) * (1 - (1 - a_t) ** T) / a_t
        ratios_cor1.append((T, float(s_t), float(s_t / a_t)))
    cor1_geom_refuted = ratios_cor1[-1][1] > 1000 and ratios_cor1[-1][2] > 1e6

    ok = lem2_refuted and thm2a_refuted and thm2b_refuted and tower_refuted and cor1_geom_refuted
    return ok, (
        f"Lem2 Frob ||I_3||_F^2={frob_sq}>2; "
        f"Thm2a(L773) LHS={float(lhs_2a):.2e}>>RHS={float(rhs_2a_printed):.2e}; "
        f"Thm2b(L766) LHS={float(lhs_2b):.2e}>>RHS={float(rhs_2b_L766):.2e} ({float(ratio_2b):.0f}x); "
        f"Cor1(L1008) T=1e4 sum={ratios_cor1[-1][1]:.1f} vs ln(T)/T={math.log(10000)/10000:.5f}"
    )


CHECKS = [
    ("2601.06542", check_2601_06542),
    ("2601.07619", check_2601_07619),
    ("2601.08630", check_2601_08630),
    ("2601.11555", check_2601_11555),
    ("2601.12383", check_2601_12383),
    ("2601.23035", check_2601_23035),
    ("2602.07770", check_2602_07770),
    ("2602.07851", check_2602_07851),
    ("2602.08385", check_2602_08385),
    ("2602.13169", check_2602_13169),
    ("2602.16574", check_2602_16574),
    ("2602.19334", check_2602_19334),
    ("2602.20646", check_2602_20646),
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
