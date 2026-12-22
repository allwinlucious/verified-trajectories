"""Rest-to-rest position control under velocity, acceleration and jerk limits (ROADMAP: 7-phase jerk-limited, spec/position-jerk-1dof.md).

    python tests/pjerk.py cases > build/cases_pjerk.txt
    python tests/pjerk.py check build/cases_pjerk.txt build/ruckig_pjerk.txt [--strict]

Compares Ruckig's duration with the spec's T*, computed with 50-digit decimals:
t_r(w) is the jerk-limited time to change velocity by w (Jerk1D.tStar). The rise to a peak velocity vp and
the fall back cover vp * t_r(vp) together. If that fits at vp = v_max, T* = t_r(v_max) + D / v_max; otherwise vp
solves vp * t_r(vp) = D and T* = 2 t_r(vp).
"""
import math
import random
import sys
from decimal import Decimal, getcontext
from itertools import product

getcontext().prec = 50
ULP, RUCKIG_RANGE = 2.0 ** -52, 7e3


def t_r(w, a, j):
    return 2 * (w / j).sqrt() if w <= a * a / j else w / a + a / j


def t_star(D, v, a, j):
    D, v, a, j = map(Decimal, (D, v, a, j))
    if v * t_r(v, a, j) <= D:
        return t_r(v, a, j) + D / v, v
    # vp * t_r(vp) = D: below a²/j it is 2 vp^{3/2} / sqrt(j); above, vp²/a + vp a/j
    vp = (D * j.sqrt() / 2) ** (Decimal(2) / 3)
    if vp > a * a / j:
        b = a * a / j
        vp = (-b + (b * b + 4 * a * D).sqrt()) / 2
    return 2 * t_r(vp, a, j), vp


def profile_cases():
    low, high = 1e-6, 1e6
    for v, a, j in product((low, 1.0, high), repeat=3):
        # Distances at which the cruise starts and the acceleration limit is reached.
        av, aa, aj = map(Decimal, (v, a, j))
        distances = [0.0, math.ulp(0.0), 2e3]
        for threshold in (float(av*t_r(av, aa, aj)), float(2*aa**3/aj**2)):
            distances.extend((math.nextafter(threshold, 0), threshold,
                              math.nextafter(threshold, math.inf)))
        for D in distances:
            if D <= 2e3:
                yield D, v, a, j


def cases(n=20000, seed=1, profiles=False):
    rng = random.Random(seed)
    print("# id position D v_max a_max j_max 0")
    out = []
    for v in (0.1, 1.0, 10.0):
        for a in (0.1, 1.0, 10.0):
            for j in (1.0, 100.0):
                for D in (1e-6, 0.01, 1.0, 100.0, v * float(t_r(Decimal(v), Decimal(a), Decimal(j)))):
                    out.append((D, v, a, j))
    for _ in range(n):
        exp = lambda lo, hi: math.exp(rng.uniform(math.log(lo), math.log(hi)))  # noqa: E731
        out.append((exp(1e-4, 1e3), exp(0.1, 10), exp(0.1, 100), exp(1, 1e4)))
    if profiles:
        out.extend(profile_cases())
    for k, (D, v, a, j) in enumerate(out):
        print(f"q{k:05d} position {D!r} {v!r} {a!r} {j!r} 0.0")


def check(cases_path, results_path, strict):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#"):
            i, _, D, v, a, j, _ = line.split()
            cs[i] = tuple(map(float, (D, v, a, j)))
    n = skipped = fails = 0
    worst = (0.0, None)
    for line in open(results_path):
        i, result, t, v_mid, p_end = line.split()
        D, v, a, j = cs[i]
        ts, vp = t_star(D, v, a, j)
        if float(ts) > RUCKIG_RANGE:
            skipped += 1
            continue
        n += 1
        ok = int(result) >= 0 and abs(float(p_end) - D) < 1e-8 and abs(float(v_mid)) <= v * (1 + 1e-12)
        ulps = float(abs(Decimal(t) - ts) / ts) / ULP if ts > 0 else 0.0
        if ulps > worst[0]:
            worst = (ulps, i)
        if not ok or ulps > 1e3:
            fails += 1
            if fails <= 10:
                print("differs:", i, result, t, float(ts), f"{ulps:.3g} ulp", "D v a j =", D, v, a, j)
    print(f"{n} rest-to-rest moves under jerk limits ({skipped} beyond the 7e3 s accepted cap), {fails} differ "
          f"from the spec's T* by more than 1e3 ulp or miss the target.")
    print(f"Worst distance from T*: {worst[0]:.3g} ulp (case {worst[1]}).")
    sys.exit(1 if strict and fails else 0)


if __name__ == "__main__":
    if sys.argv[1] == "cases":
        cases(profiles="--profiles" in sys.argv)
    else:
        check(sys.argv[2], sys.argv[3], "--strict" in sys.argv)
