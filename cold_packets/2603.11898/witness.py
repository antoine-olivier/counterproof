"""Exact finite witness for arXiv:2603.11898 Lemma 7 (obs:shallow) failure."""
import math
import sys

sys.stdout.reconfigure(newline="\n")

# P = {1, 2, 3}, single color, t = 1, phi = 1, i = 1 => bound i * phi = 1
pts = ((1, 2, 1), (2, 3, 1), (3, math.inf, 1))
bound = 1

def count_closed(x: int, y: int, i: int) -> int:
    return sum(1 for a, b, c in pts if a <= x and b >= y and c <= i)

def count_half_open(x: int, y: int, i: int) -> int:
    return sum(1 for a, b, c in pts if a <= x and b > y and c <= i)

c_any = count_closed(3, 1, 1)      # literal "for any x, y" (x > y)
c_eq = count_closed(2, 2, 1)       # closed boundary (x = y)
c_rep = count_half_open(2, 2, 1)   # repaired half-open (x <= y, b > y)

assert c_any == 3 and c_any > bound
assert c_eq == 2 and c_eq > bound
assert c_rep == 1 and c_rep <= bound

print("2603.11898 Lemma 7 (obs:shallow) exact witness: PASS")
print(f"  literal closed (x=3, y=1): {c_any} > {bound}")
print(f"  literal closed (x=2, y=2): {c_eq} > {bound}")
print(f"  repaired half-open (x=2, y=2): {c_rep} <= {bound}")
