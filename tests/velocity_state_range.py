"""Checks the built velocity_state binary at the edges of the spec's range and across it.

    python tests/velocity_state_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary, near-the-duration-cap, bad-input and random cases, judged with exact fractions by
tests/check_profiles.py against spec/velocity-state-1dof.md: which inputs are refused and with which
error, and every guarantee of an accepted answer. Prints how much of each error bound was used, and the worst relative error of durations above 1e-290.
"""
import argparse
import math
import random
import subprocess
import sys
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from check_profiles import (L_LO, VSTATE_L_HI, VSTATE_T_HI, replay, velocity_state_result,
                            velocity_state_tolerances)
from vstate import t_star_dec

MAX = sys.float_info.max
TINY = 5e-324
INF, NAN = math.inf, math.nan
LO, HI, T_HI = float(L_LO), float(VSTATE_L_HI), float(VSTATE_T_HI)


def up(x):
    return math.nextafter(x, INF)


def down(x):
    return math.nextafter(x, -INF)


def boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    velocities = [0.0, TINY, 1.0, -7000.0, 1e9, 1e300, MAX, -MAX]
    for a_max in limits:
        for j in limits:
            accels = [-a_max, -a_max / 2, 0.0, TINY, up(-a_max), a_max]
            for a0 in accels:
                for af in accels:
                    for v0 in velocities:
                        near = {v0, up(v0), down(v0), 0.0, -v0}
                        for vf in sorted(x for x in near if math.isfinite(x)):
                            out.append((v0, a0, vf, af, a_max, j))
    return out


def cap_cases(rng, n):
    """Moves whose exact fastest duration is within a few ulps of 7000 s, on both sides."""
    out = []
    # Exact ties: T* = 6999 a/a + a/j = 7000 for power-of-two limits, in both directions.
    for k in (-19, -3, 0, 7, 29):
        a = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * a
            for vf in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((0.0, 0.0, vf, 0.0, a, a))
    T = VSTATE_T_HI
    while len(out) < n:
        a = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a)]) for _ in range(2))
        side = rng.choice([1, -1])
        b, c, A, J = Q(side * a0), Q(side * af), Q(a), Q(j)
        peak = (J * T + b + c) / 2
        if peak > A:  # ramp, hold, ramp
            change = A * (T - ((A - b)**2 + (A - c)**2) / (2 * J * A))
        else:  # two ramps
            change = (peak**2 - (b * b + c * c) / 2) / J
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + side * change)
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append((v0, a0, vf, af, a, j))
    return out


def bad_cases():
    out = []
    good = [0.0, 0.0, 1.0, 0.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: [up(1.0), -up(1.0), MAX, INF, -INF, NAN], 2: [INF, -INF, NAN],
           3: [up(1.0), -up(1.0), MAX, INF, -INF, NAN], 4: outside, 5: outside}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

    out = []
    for k in range(n):
        a, j = limit(), limit()
        a0, af = (rng.choice([-a, a, 0.0, rng.uniform(-a, a), rng.uniform(-a, a)]) for _ in range(2))
        v0 = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        if k % 4 == 0:
            vf = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:  # next to the direct ramp
            v0 = 0.0
            vf = float((Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j)))
            vf = rng.choice([vf, up(vf), down(vf)])
        else:  # a change that usually fits under the duration cap
            v0 = rng.choice([0.0, rng.uniform(-10, 10), v0])
            vf = v0 + rng.choice([a, -a]) * math.exp(rng.uniform(math.log(1e-12), math.log(2 * T_HI)))
        out.append((v0, a0, vf, af, a, j))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    cases = boundary_cases() + cap_cases(rng, args.n // 4) + bad_cases() + random_cases(rng, args.n)
    text = "".join(f"{i} vstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases))
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    lines = run.stdout.splitlines()
    assert len(lines) == len(cases), f"{len(lines)} results for {len(cases)} cases"
    statuses, failures = Counter(), []
    used = {"acceleration limit excess": Q(0), "final acceleration error": Q(0), "final velocity error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 6, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            velocity_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        v0, a0, vf, af, a_max, j = map(Q, case)
        d1, d2, d3, k = fields[:4]
        t, v, a, _ = replay(v0, a0, a_max, j, ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
        a_tol, v_tol = velocity_state_tolerances(t, a_max)
        peak = max(abs(a0 + Q(k) * Q(d1)), abs(a))
        for key, share in (("acceleration limit excess", (peak - a_max) / a_tol),
                           ("final acceleration error", abs(a - af) / a_tol),
                           ("final velocity error", abs(v - vf) / v_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            # T* subtracts nearly equal numbers: a change of 2^-1074 next to limits of 1e9.
            ctx.prec = 1000
            best = t_star_dec(*case)
            if best > Decimal("1e-290"):
                total = sum(Decimal(x) for x in (d1, d2, d3))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"velocity_state binary, whole range: {len(cases)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
