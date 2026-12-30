"""For the breaches in a file of judge: by how much of the row the speed at the end is missed at least in the library's time, in fractions."""
import sys
from fractions import Fraction as F
lines = open(sys.argv[1]).read().splitlines()
for i, line in enumerate(lines):
    if "breach" not in line:
        continue
    words = line.split(); T = F(float(words[words.index("library") + 1]))
    p, u, b, pf, w, f, V, A, J = (F(float.fromhex(y)) for y in lines[i + 1].split()[:9])
    row = min(V, abs(u) + abs(w) + (b * b + f * f) / J) / 2 ** 43
    out = []
    for g in (1, -1):
        B, E = g * b, g * f; M, m = max(B, E), min(B, E); r = (T * J - (M - m)) / 2; far = A - M
        gain = (min(r, far) ** 2 + 2 * M * min(r, far)) / J + (M - m) * (M + m) / 2 / J + (A * 2 * (r - far) / J if r > far else 0)
        out.append(float((g * (w - u) - gain) / row))
    rounding = min((abs(p) + abs(pf)) / 2 ** 49, abs(pf - p) / 2 ** 10) / (row * T)
    print(line[:40], "speed missed by at least %.4f rows; the positions would add %.3g rows of the way" % (max(out), float(rounding)))
