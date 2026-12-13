"""Exact rational witness for arXiv:2607.11781v1 Eq. (12) WMMSE suboptimality."""
from fractions import Fraction
import sys

sys.stdout.reconfigure(newline="\n")

# M=2, K=2, mu=1, omega=1, u=1; h_0=(1,0), h_1=(1,1), active set I_0={0}
C = ((Fraction(3), Fraction(1)), (Fraction(1), Fraction(2)))
b0 = (Fraction(1), Fraction(0))

# Exact 2x2 inverse: det(C) = 3*2 - 1*1 = 5
det = C[0][0] * C[1][1] - C[0][1] * C[1][0]
w_unmasked = ((C[1][1] * b0[0] - C[0][1] * b0[1]) / det, (-C[1][0] * b0[0] + C[0][0] * b0[1]) / det)
w_paper = (w_unmasked[0], Fraction(0))  # Eq. (12): D_0 C^{-1} b_0
w_opt = (b0[0] / C[0][0], Fraction(0))  # Active-block KKT minimizer

def objective(w: tuple[Fraction, Fraction]) -> Fraction:
    cw = (C[0][0] * w[0] + C[0][1] * w[1], C[1][0] * w[0] + C[1][1] * w[1])
    return w[0] * cw[0] + w[1] * cw[1] - 2 * (b0[0] * w[0] + b0[1] * w[1])

J_paper, J_opt = objective(w_paper), objective(w_opt)
gap = J_paper - J_opt
rel_err = abs(w_paper[0] - w_opt[0]) / abs(w_opt[0])

assert w_paper == (Fraction(2, 5), 0) and w_opt == (Fraction(1, 3), 0)
assert J_paper == Fraction(-8, 25) and J_opt == Fraction(-1, 3)
assert gap == Fraction(1, 75) and rel_err == Fraction(1, 5)

print("2607.11781v1 Eq.(12) exact 2x2 witness: PASS")
print(f"  w_paper = ({w_paper[0]}, {w_paper[1]}) vs w_opt = ({w_opt[0]}, {w_opt[1]}) (rel_err = {rel_err})")
print(f"  J_paper = {J_paper} > J_opt = {J_opt} (excess gap = {gap})")
