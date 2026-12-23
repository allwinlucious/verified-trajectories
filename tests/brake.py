"""Braking (ROADMAP: braking): checks the proved stop-time bound against Ruckig's time-optimal stop.

    python tests/brake.py cases > build/cases_brake.txt        # random states within the limits
    python tests/brake.py check build/cases_brake.txt build/ruckig_brake.txt

For a state (v0, a0) within the limits (|v0| ≤ v_max, |a0| ≤ a_max, a0² ≤ 2 j (v_max − |v0|)), the Lean theorem
Trajectories.Brake.exists_stop gives a stop within the limits of duration at most  v_max/a_max + 2 a_max/j.
Its construction (ramp the acceleration to 0, then an S-curve to rest) takes  |a0|/j + T*(|v1|).
Ruckig's velocity interface computes the time-optimal stop, which must be no longer than either.
"""
import math
import random
import sys
from fractions import Fraction as Q
from itertools import product


def t_star(dv, a_max, j):
    return 2 * math.sqrt(dv / j) if dv <= a_max ** 2 / j else dv / a_max + a_max / j


def construction(v0, a0, a_max, j):
    v1 = v0 + a0 * abs(a0) / (2 * j)
    return abs(a0) / j + t_star(abs(v1), a_max, j)


def profile_cases():
    low, high = 1e-6, math.nextafter(1e9, 0)  # the ends of the accepted limits
    tiny = math.ulp(0.0)
    for v_max, a_max, j in product((low, high), repeat=3):
        for v0 in (-v_max, -tiny, 0.0, tiny, v_max):
            room = 2*Q(j)*(Q(v_max) - abs(Q(v0)))
            tight = min(a_max, math.sqrt(float(room)))
            while Q(tight)**2 > room:
                tight = math.nextafter(tight, 0)
            for a0 in sorted({-tight, -tiny, 0.0, tiny, tight}):
                if Q(a0)**2 <= room:
                    yield v0, a0, a_max, j, v_max
    # Exact headroom, one-ramp stops and adjacent floats switching envelopes.
    for sign in (-1, 1):
        for v0 in (-0.5, 0.5):
            yield sign*v0, float(sign), 1.0, 1.0, 1.0
        for v0 in (math.nextafter(-0.5, -math.inf), -0.5, math.nextafter(-0.5, 0)):
            yield sign*v0, float(sign), 1.0, 1.0, 2.0
        # A tiny difference between exact products whose rounded values coincide.
        a0 = math.nextafter(1.0, 2.0)
        yield -sign*(a0*a0/2), sign*a0, 2.0, 1.0, 2.0


def cases(n=20000, seed=1, profiles=False):
    rng = random.Random(seed)
    print("# id brake v0 a0 a_max j_max v_max")
    for k in range(n):
        v_max = math.exp(rng.uniform(math.log(0.1), math.log(10)))
        a_max = math.exp(rng.uniform(math.log(0.1), math.log(100)))
        j = math.exp(rng.uniform(math.log(1), math.log(1e4)))
        v0 = rng.uniform(-v_max, v_max)
        a_lim = min(a_max, math.sqrt(2 * j * (v_max - abs(v0))))  # Ruckig's "within limits"
        a0 = rng.uniform(-a_lim, a_lim) * (1 - 1e-12)
        print(f"b{k:05d} brake {v0!r} {a0!r} {a_max!r} {j!r} {v_max!r}")
    if profiles:
        for k, (v0, a0, a_max, j, v_max) in enumerate(profile_cases(), n):
            print(f"b{k:05d} brake {v0!r} {a0!r} {a_max!r} {j!r} {v_max!r}")


def check(cases_path, results_path):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#"):
            i, _, v0, a0, a_max, j, v_max = line.split()
            cs[i] = tuple(map(float, (v0, a0, a_max, j, v_max)))
    n = fails = errors = 0
    worst_bound = worst_ours = 0.0
    for line in open(results_path):
        i, result, t, a_end, v_end = line.split()
        v0, a0, a_max, j, v_max = cs[i]
        if int(result) < 0:
            errors += 1
            continue
        t = float(t)
        bound = v_max / a_max + 2 * a_max / j
        ours = construction(v0, a0, a_max, j)
        n += 1
        if t > bound * (1 + 1e-12) or ours > bound * (1 + 1e-12):
            fails += 1
            print("over the bound:", i, t, ours, bound)
        worst_bound = max(worst_bound, t / bound)
        worst_ours = max(worst_ours, ours / t if t > 0 else 1.0)
    print(f"{n} stops checked, {errors} Ruckig errors, {fails} over the proved bound.")
    print(f"Ruckig's optimal stop uses at most {100 * worst_bound:.4f}% of the bound.")
    print(f"The proof's two-phase stop is at most {worst_ours:.3f}x as long as Ruckig's optimal stop.")
    sys.exit(1 if fails or errors else 0)


if __name__ == "__main__":
    if sys.argv[1] == "cases":
        cases(profiles="--profiles" in sys.argv)
    else:
        check(sys.argv[2], sys.argv[3])
