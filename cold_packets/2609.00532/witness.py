"""Exact GF(2^9) witness for arXiv:2609.00532 README Theorem 17 omission."""
from functools import reduce
from itertools import combinations
from operator import xor
import sys

sys.stdout.reconfigure(newline="\n")
POLY = 0x211  # Primitive polynomial x^9 + x^4 + 1 defining GF(2^9)

def gf_mul(a: int, b: int) -> int:
    res = 0
    while b:
        res ^= a if b & 1 else 0
        a, b = (a << 1) ^ (POLY if a & 0x100 else 0), b >> 1
    return res

def gf_pow(a: int, e: int) -> int:
    r = 1
    while e:
        r = gf_mul(r, a) if e & 1 else r
        a, e = gf_mul(a, a), e >> 1
    return r

beta = gf_pow(2, 7)  # 511 = 7 * 73 => exact order 73 in GF(2^9)*
assert gf_pow(beta, 73) == 1 and beta != 1
p1 = [gf_pow(beta, i) for i in range(73)]
p3 = [gf_pow(beta, (3 * i) % 73) for i in range(73)]
assert len(set(p1)) == 73 and p1[0] == 1 and p3[0] == 1
pairs: dict[tuple[int, int], list[tuple[int, int]]] = {}
for i, j in combinations(range(1, 73), 2):
    pairs.setdefault((p1[i] ^ p1[j], p3[i] ^ p3[j]), []).append((i, j))
w2_3 = any((p1[0] ^ p1[i], p3[0] ^ p3[i]) == (0, 0) for i in range(1, 73)) or (p1[0], p3[0]) in pairs
w4 = any(k not in (i, j) for k in range(1, 73) for i, j in pairs.get((p1[0] ^ p1[k], p3[0] ^ p3[k]), ()))
w5 = any(len({i, j, k, l}) == 4 for (s1, s3), pl in pairs.items() for k, l in pairs.get((s1 ^ p1[0], s3 ^ p3[0]), ()) for i, j in pl)
assert not (w2_3 or w4 or w5)
w6 = next(sorted([0, a, i, j, k, l]) for a in range(1, 73) for (s1, s3), pl in pairs.items() for k, l in pairs.get((s1 ^ p1[0] ^ p1[a], s3 ^ p3[0] ^ p3[a]), ()) for i, j in pl if len({0, a, i, j, k, l}) == 6)
assert reduce(xor, (p1[x] for x in w6)) == 0 and reduce(xor, (p3[x] for x in w6)) == 0
print(f"2609.00532 GF(2^9) C_(2,73,5,1) exact witness: PASS\n  0 codewords of weight<=5; weight-6 support={w6} => d = {len(w6)} != 5")
