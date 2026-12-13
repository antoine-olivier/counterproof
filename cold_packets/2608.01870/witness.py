"""Exact algebraic witness for arXiv:2608.01870 README constant hallucination."""
from fractions import Fraction
import math
import sys

sys.stdout.reconfigure(newline="\n")

# n = 1 exact combinatorial values from main.tex:615,622,770 and Lean sources
n = 1
sum_A_rr = math.comb(n, 0) * 1 + math.comb(n, 1) * 6  # 1 + 6 = 7
V_true, E_true = 2 * 12**n, 25**n + 4 * n * 12**n     # (24, 73)
V_readme, E_readme = 12**n, 26 * n * 12 ** (n - 1)    # (12, 26)

# Exact quadratic-field coefficients a + b*sqrt(6) for 12*beta:
# True/Lean: 12 * (1 + sqrt(6))^2 / 12 = 7 + 2*sqrt(6)
# README:    12 * ((1 + sqrt(6))/6)^2  = 7/3 + (2/3)*sqrt(6)
a_true, b_true = Fraction(7), Fraction(2)
a_readme, b_readme = Fraction(7, 3), Fraction(2, 3)

# Exact rational proof: sum_A_rr > a_readme + b_readme*sqrt(6) iff (7 - 7/3)^2 > 6*(2/3)^2
lhs_sq = (sum_A_rr - a_readme) ** 2   # (14/3)^2 = 196/9
rhs_sq = 6 * (b_readme**2)            # 6 * 4/9  = 24/9
rhs_true_f = float(a_true) + float(b_true) * math.sqrt(6)
rhs_readme_f = float(a_readme) + float(b_readme) * math.sqrt(6)

assert sum_A_rr == 7 and (V_true, E_true) == (24, 73) and (V_readme, E_readme) == (12, 26)
assert sum_A_rr <= rhs_true_f and lhs_sq == Fraction(196, 9) and rhs_sq == Fraction(24, 9)
assert sum_A_rr > a_readme and lhs_sq > rhs_sq and sum_A_rr > rhs_readme_f

print("2608.01870 README constant mismatch exact witness: PASS")
print(f"  n=1: sum(A_rr) = {sum_A_rr} > 12*beta_README = {a_readme} + {b_readme}*sqrt(6) = {rhs_readme_f:.4f} (exact {lhs_sq} > {rhs_sq})")
print(f"  true/Lean: 12*beta = {a_true} + {b_true}*sqrt(6) = {rhs_true_f:.4f}; (|V|, |E|) = ({V_true}, {E_true}) vs README ({V_readme}, {E_readme})")
