"""Checks the built position_state binary at the edges of the spec's range and across it.

    python tests/position_state_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary, near-the-duration-cap, bad-input and random cases, judged with exact fractions by
tests/check_profiles.py against spec/position-state-1dof.md: which inputs are refused and with which
error, and every guarantee of an accepted answer. Prints how much of each error bound was used, and the worst
relative error of durations above 1e-290.
"""
import argparse
import math
import random
import subprocess
import sys
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from check_profiles import (L_LO, PSTATE_L_HI, PSTATE_T_HI, position_state_result,
                            position_state_tolerances, replay)
from pstate import t_star

MAX = sys.float_info.max
TINY = 5e-324
INF, NAN = math.inf, math.nan
LO, HI, T_HI = float(L_LO), float(PSTATE_L_HI), float(PSTATE_T_HI)


def up(x):
    return math.nextafter(x, INF)


def down(x):
    return math.nextafter(x, -INF)


def rounded(x):
    """The binary64 value nearest the fraction x, clamped to the finite ones."""
    try:
        return float(x)
    except OverflowError:
        return MAX if x > 0 else -MAX


def boundary_cases():
    out = []
    limits = [LO, up(LO), 1.0, 3.0, 2.0**29, down(HI)]
    for v_max in limits:
        for a_max in limits:
            velocities = [-v_max, up(-v_max), -v_max / 2, 0.0, TINY, v_max]
            for v0 in velocities:
                for vf in velocities:
                    V0, VF, V, A = map(Q, (v0, vf, v_max, a_max))
                    ramp = (V0 + VF) * abs(VF - V0) / (2 * A)
                    saturated = (2 * V * V - V0 * V0 - VF * VF) / (2 * A)
                    near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, 1e300, MAX, -MAX}
                    for mark in (ramp, saturated, -saturated, (V0 * V0 + VF * VF) / (2 * A)):
                        x = rounded(mark)
                        near |= {x, up(x), down(x), -x}
                    for d in sorted(x for x in near if math.isfinite(x)):
                        out.append((d, v0, vf, v_max, a_max))
    return out


def cap_cases(rng, n):
    """Moves whose exact fastest duration is within a few ulps of 7000 s, on both sides."""
    out = []
    # Exact ties for power-of-two limits v = a: rest to rest, T* = D / v + v / a = 7000, in both directions.
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6999 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v))
    T = Q(T_HI)
    while len(out) < n:
        def limit():
            return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))

        v, a = limit(), limit()
        shape = rng.choice(["direct", "two ramps", "hold"])
        side = rng.choice([1, -1])
        if shape == "direct":  # A single ramp of 7000 s needs |vf - v0| = 7000 a <= 2 v.
            a = 2.0**rng.randrange(-19, 14)
            v = min(rng.uniform(1, 100) * 3500 * a, down(HI))
            if 3500 * a > v:
                continue
            v0, vf = side * -3500 * a, side * 3500 * a
            shift = rng.choice([0.0, rng.randrange(-4, 5) * a])
            v0, vf = v0 + shift, vf + shift
            if max(abs(v0), abs(vf)) > v:
                continue
            d = float((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
        else:
            v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v)]) for _ in range(2))
            V0, VF, V, A = map(Q, (v0, vf, v, a))
            peak = (A * T + side * (V0 + VF)) / 2
            if shape == "two ramps":
                if peak > V or peak < max(side * V0, side * VF, 0):
                    continue
                q = peak * peak
            else:
                if peak <= V:
                    continue
                q = V * (A * T + side * (V0 + VF)) - V * V
            d = float(side * (q - (V0 * V0 + VF * VF) / 2) / A)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a))
    return out


def bad_cases():
    out = []
    good = [1.0, 0.0, 0.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    velocity = [up(1.0), -up(1.0), MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: velocity, 2: velocity, 3: outside, 4: outside}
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
        v, a = limit(), limit()
        v0, vf = (rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)]) for _ in range(2))
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:  # next to the direct ramp
            d = rounded((Q(v0) + Q(vf)) * abs(Q(vf) - Q(v0)) / (2 * Q(a)))
            d = rng.choice([d, up(d), down(d)])
        else:  # a displacement that usually fits under the duration cap
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * T_HI)))
        out.append((d, v0, vf, v, a))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    cases = boundary_cases() + cap_cases(rng, args.n // 4) + bad_cases() + random_cases(rng, args.n)
    text = "".join(f"{i} pstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases))
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    lines = run.stdout.splitlines()
    assert len(lines) == len(cases), f"{len(lines)} results for {len(cases)} cases"
    statuses, failures = Counter(), []
    used = {"velocity limit excess": Q(0), "final velocity error": Q(0), "final position error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 6, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            position_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        d, v0, vf, v_max, a_max = map(Q, case)
        d1, d2, d3, k = fields[:4]
        t, pos, vel, _ = replay(0, v0, v_max, a_max, ((d1, k), (d2, 0.), (d3, -k)), slack=Q(1, 2**51))
        v_tol, p_tol = position_state_tolerances(t, v_max)
        peak = max(abs(v0 + Q(k) * Q(d1)), abs(vel))
        for key, share in (("velocity limit excess", (peak - v_max) / (v_max / 2**51)),
                           ("final velocity error", abs(vel - vf) / v_tol),
                           ("final position error", abs(pos - d) / p_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            # T* subtracts nearly equal numbers: a move of 2^-1074 next to limits of 1e9.
            ctx.prec = 1000
            best = t_star(*case)
            if best > Decimal("1e-290"):
                total = sum(Decimal(x) for x in (d1, d2, d3))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"position_state binary, whole range: {len(cases)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
