"""Checks the built position_jerk binary at the edges of the spec's range and across it.

    python tests/position_jerk_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary, near-cap and random cases, judged row by row by tests/check_profiles.py against
spec/position-jerk-1dof.md: which inputs are rejected and with which error, and every guarantee of an
accepted answer, in exact rational arithmetic.
"""
import argparse
import math
import random
import struct
import subprocess
import sys
from decimal import Decimal
from fractions import Fraction as Q
from itertools import product

from check_profiles import L_LO, POSITION_L_HI, compare_position_jerk_time, position_jerk_result
from pjerk import t_r, t_star

INF, NAN = math.inf, math.nan
MAX, TINY = sys.float_info.max, 5e-324
LO, HI = float(L_LO), float(POSITION_L_HI)
CAP = 7000


def up(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, INF)
    return x


def down(x, steps=1):
    for _ in range(steps):
        x = math.nextafter(x, -INF)
    return x


def float_at(ordinal):
    return struct.unpack("<d", struct.pack("<q", ordinal))[0]


def longest(v, a, j):
    """The largest binary64 distance whose fastest motion takes at most 7000 s."""
    low, high = 0, struct.unpack("<q", struct.pack("<d", 1e14))[0]
    while high - low > 1:
        mid = (low + high) // 2
        if compare_position_jerk_time(Q(CAP), Q(float_at(mid)), Q(v), Q(a), Q(j)) >= 0:
            low = mid
        else:
            high = mid
    return float_at(low)


def thresholds(v, a, j):
    """Distances at which the cruise starts and the acceleration limit is reached."""
    av, aa, aj = map(Decimal, (v, a, j))
    return float(av * t_r(av, aa, aj)), float(2 * aa ** 3 / aj ** 2)


def around(x):
    return [down(x, 2), down(x), x, up(x), up(x, 2)]


def boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 1e3, 1e6, down(HI)]
    for v, a, j in product(limits, repeat=3):
        cap = longest(v, a, j)
        distances = [0.0, -0.0, TINY, 1e-300, 1e-8, 1.0, 2e3, cap * (1 - 1e-12), cap * (1 + 1e-12),
                     cap * 2, 7e12, up(7e12), 1e300, MAX, *around(cap)]
        for x in thresholds(v, a, j):
            distances += around(x)
        out += [(d, v, a, j) for d in distances]
    # Just inside and just outside each input's range.
    good = (1.0, 1.0, 1.0, 1.0)
    bad = [[-TINY, -1.0, INF, -INF, NAN], *[[down(LO), HI, 0.0, -1.0, INF, -INF, NAN]] * 3]
    for k, values in enumerate(bad):
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def limits_of(rng):
    return tuple(log_uniform(rng, LO, down(HI)) for _ in range(3))


def cases_near_cap(rng, n):
    """Distances within a few ulps of the longest move, on both sides of it."""
    out = []
    for _ in range(n):
        v, a, j = limits_of(rng)
        cap = longest(v, a, j)
        steps = rng.randrange(9) - 4
        out.append((up(cap, steps) if steps >= 0 else down(cap, -steps), v, a, j))
    return out


def random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = limits_of(rng)
        if k % 4 == 0:  # next to a change of regime
            d = rng.choice(thresholds(v, a, j)) * (1 + rng.uniform(-1e-9, 1e-9))
        elif k % 4 == 1:  # any size of distance
            d = 10.0 ** rng.uniform(-323, 14)
        else:  # a move that fits, or nearly
            d = longest_estimate(v, a, j) * 10.0 ** rng.uniform(-15, 0.1)
        out.append((d, v, a, j))
    return out


def longest_estimate(v, a, j):
    """Roughly the longest move: cruising at v, or two ramps of 3500 s."""
    rise = float(t_r(Decimal(v), Decimal(a), Decimal(j)))
    if rise <= CAP / 2:
        return v * (CAP - rise)
    peak = min(j * (CAP / 4) ** 2, a * max(CAP / 2 - a / j, 0.0))
    return peak * CAP / 2


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    rows = boundary_cases() + cases_near_cap(rng, args.n // 4) + random_cases(rng, args.n)
    text = "".join(f"{i} position {d!r} {v!r} {a!r} {j!r} 0.0\n" for i, (d, v, a, j) in enumerate(rows))
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    results = {}
    for line in run.stdout.splitlines():
        i, status, *fields = line.split()
        results[int(i)] = (status, tuple(map(float, fields)))
    assert sorted(results) == list(range(len(rows))), "a case has no result"

    statuses, failures, worst = {}, [], (0.0, None)
    for i, row in enumerate(rows):
        status, fields = results[i]
        statuses[status] = statuses.get(status, 0) + 1
        try:
            position_jerk_result((*row, 0.0), status, fields)
        except ValueError as error:
            failures.append((row, status, fields, str(error)))
            continue
        if status == "ok" and row[0] > 0:
            r, h, c = map(Decimal, fields[:3])
            best = t_star(*row)[0]
            ulps = float(abs(4 * r + 2 * h + c - best) / best) * 2.0 ** 52
            if ulps > worst[0]:
                worst = (ulps, row)
    print(f"{len(rows)} cases, {statuses}, {len(failures)} failed")
    print(f"worst duration error: {worst[0]:.3g} * 2^-52 of T*, at D v a j = {worst[1]}")
    for row, status, fields, error in failures[:10]:
        print("failed:", error, "| D v a j =", row, "|", status, fields)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
