"""Checks the built position_jerk_state binary at the edges of the spec's range and across it.

    python tests/position_jerk_state_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary, near-the-duration-cap, bad-input and random cases, judged with exact fractions by
tests/check_profiles.py against spec/position-jerk-state-1dof.md: which inputs are refused and with which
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

from check_profiles import (L_LO, PJSTATE_L_HI, PJSTATE_T_HI, _t_star_dec, position_jerk_state_result,
                            position_jerk_state_tolerances)

MAX = sys.float_info.max
TINY = 5e-324
INF, NAN = math.inf, math.nan
LO, HI, T_HI = float(L_LO), float(PJSTATE_L_HI), float(PJSTATE_T_HI)

# The old arithmetic ended this move 7 units in the last place below -v_max: vf = -v_max and a first ramp
# whose rounded rise and hold together fall short.
FLOOR = (1.0, -0.9999999999999999, -1.0, 1.0, 10.0, 1.9999999999999991)


def up(x):
    return math.nextafter(x, INF)


def down(x):
    return math.nextafter(x, -INF)


def finite(x):
    """The binary64 value nearest x, clamped to the finite ones."""
    x = float(x)
    return x if math.isfinite(x) else math.copysign(MAX, x)


def around(x):
    return {x, up(x), down(x), -x}


def ramp_time(w, a, j):
    """r(w) of the spec, in the current Decimal context."""
    w = max(w, Decimal(0))  # rounding to the context's precision can leave a speed one digit over the limit
    return 2 * (w / j).sqrt() if w * j <= a * a else w / a + a / j


def two_ramps(m, v0, vf, a, j):
    """R(m) and B(m) of the spec."""
    r1, r2 = ramp_time(m - v0, a, j), ramp_time(m - vf, a, j)
    return r1 + r2, ((m + v0) * r1 + (m + vf) * r2) / 2


def marks(v0, vf, v, a, j):
    """The displacements where the profile's shape changes: the direct ramp, the cruise, each saturation."""
    with localcontext() as ctx:
        ctx.prec = 60
        v0, vf, v, a, j = map(Decimal, (v0, vf, v, a, j))
        out = []
        for sign in (1, -1):
            x, y = sign * v0, sign * vf
            top = max(x, y)
            peaks = [top, v] + [m for m in (x + a * a / j, y + a * a / j) if top < m < v]
            out += [sign * two_ramps(m, x, y, a, j)[1] for m in peaks]
        return [finite(d) for d in out]


def boundary_cases():
    out = [FLOOR, (-FLOOR[0], -FLOOR[1], -FLOOR[2], *FLOOR[3:])]
    limits = [LO, 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j_max in limits:
                velocities = [-v_max, -v_max / 2, 0.0, TINY, v_max]
                for v0 in velocities:
                    for vf in velocities:
                        near = {0.0, TINY, -TINY, 7000 * v_max, -7000 * v_max, 7e12, MAX, -MAX}
                        for mark in marks(v0, vf, v_max, a_max, j_max):
                            near |= around(mark)
                        out += [(d, v0, vf, v_max, a_max, j_max) for d in sorted(near)]
    return out


def limit(rng):
    return math.exp(rng.uniform(math.log(LO), math.log(down(HI))))


def velocity(rng, v):
    return rng.choice([-v, v, 0.0, rng.uniform(-v, v), rng.uniform(-v, v)])


def cap_cases(rng, n):
    """Moves whose exact fastest duration is within a few ulps of 7000 s, on both sides."""
    out = []
    # Exact ties for power-of-two limits v = a = j: rest to rest, T* = D / v + 2 = 7000, in both directions.
    for k in (-19, -3, 0, 7, 29):
        v = 2.0**k
        for sign in (1.0, -1.0):
            tie = sign * 6998 * v
            for d in (tie, math.nextafter(tie, sign * INF), math.nextafter(tie, 0.0)):
                out.append((d, 0.0, 0.0, v, v, v))
    while len(out) < n:
        v, a, j = limit(rng), limit(rng), limit(rng)
        v0, vf = velocity(rng, v), velocity(rng, v)
        side = rng.choice([1, -1])
        cruise = rng.random() < 0.5
        with localcontext() as ctx:
            ctx.prec = 60
            x, y, V, A, J = (Decimal(z) for z in (side * v0, side * vf, v, a, j))
            top = max(x, y)
            if cruise:  # T* = R(V) + (D - B(V)) / V = 7000
                time, disp = two_ramps(V, x, y, A, J)
                if time > 7000:
                    continue
                d = disp + V * (7000 - time)
            else:  # T* = R(m) = 7000 for a peak m below V
                if two_ramps(top, x, y, A, J)[0] > 7000 or two_ramps(V, x, y, A, J)[0] < 7000:
                    continue
                lo, hi = top, V
                for _ in range(200):
                    mid = (lo + hi) / 2
                    lo, hi = (mid, hi) if two_ramps(mid, x, y, A, J)[0] < 7000 else (lo, mid)
                d = two_ramps(lo, x, y, A, J)[1]
            d = finite(side * d)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, v0, vf, v, a, j))
    return out


def shortcut_cases(rng, n):
    """Moves next to the bound (4jv + 2a^2) / (aj) + |D| / v <= 6999 s below which the duration is not tested."""
    out = []
    while len(out) < n:
        v, a, j = limit(rng), limit(rng), limit(rng)
        V, A, J = map(Q, (v, a, j))
        room = (6999 - (4 * J * V + 2 * A * A) / (A * J)) * V
        if room < 0:
            continue
        d = rng.choice([1, -1]) * float(room)
        for _ in range(rng.randrange(4)):
            d = rng.choice([up, down])(d)
        out.append((d, velocity(rng, v), velocity(rng, v), v, a, j))
    return out


def floor_cases(rng, n):
    """Ends at or next to the velocity limit, where rounding the ramps could cross it."""
    out = []
    for _ in range(n):
        v, a, j = (1.0, limit(rng), limit(rng)) if rng.random() < 0.3 else (limit(rng), limit(rng), limit(rng))
        side = rng.choice([1.0, -1.0])
        v0, vf = -v, -v
        for _ in range(rng.randrange(1, 5)):
            v0 = up(v0)
        for _ in range(rng.randrange(3)):
            vf = up(vf)
        d = rng.choice([abs(v0), v, v * rng.uniform(0, 3), v * math.exp(rng.uniform(math.log(1e-12), math.log(10)))])
        out.append((side * d, side * v0, side * vf, v, a, j))
    return out


def bad_cases():
    out = []
    good = [1.0, 0.0, 0.0, 1.0, 1.0, 1.0]
    outside = [down(LO), HI, 0.0, -0.0, -1.0, TINY, MAX, INF, -INF, NAN]
    end = [up(1.0), -up(1.0), MAX, INF, -INF, NAN]
    bad = {0: [INF, -INF, NAN], 1: end, 2: end, 3: outside, 4: outside, 5: outside}
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(tuple(row))
    return out


def random_cases(rng, n):
    out = []
    for k in range(n):
        v, a, j = limit(rng), limit(rng), limit(rng)
        v0, vf = velocity(rng, v), velocity(rng, v)
        if k % 4 == 0:
            d = rng.uniform(-1, 1) * 10.0**rng.choice([0, 3, 9, 12, 16, 300])
        elif k % 4 == 1:  # next to a change of shape
            d = rng.choice(marks(v0, vf, v, a, j))
            d = rng.choice([d, up(d), down(d)])
        else:  # a displacement that usually fits under the duration cap
            d = rng.choice([1, -1]) * v * math.exp(rng.uniform(math.log(1e-12), math.log(2 * T_HI)))
        out.append((finite(d), v0, vf, v, a, j))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    cases = (boundary_cases() + cap_cases(rng, args.n // 4) + shortcut_cases(rng, args.n // 8)
             + floor_cases(rng, args.n // 4) + bad_cases() + random_cases(rng, args.n))
    text = "".join(f"{i} pjstate {' '.join(map(repr, case))}\n" for i, case in enumerate(cases))
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    lines = run.stdout.splitlines()
    assert len(lines) == len(cases), f"{len(lines)} results for {len(cases)} cases"
    statuses, failures = Counter(), []
    used = {"velocity limit excess": Q(0), "acceleration limit excess": Q(0),
            "final velocity error": Q(0), "final position error": Q(0)}
    worst_time = Decimal(0)
    for i, (case, line) in enumerate(zip(cases, lines)):
        name, status, *tokens = line.split()
        assert name == str(i) and len(tokens) == 9, line
        fields = tuple(map(float, tokens))
        statuses[status] += 1
        try:
            position_jerk_state_result(case, status, fields)
        except ValueError as error:
            failures.append(f"{error}: {case} -> {line}")
            continue
        if status != "ok":
            continue
        d, v0, vf, v_max, a_max, j_max = map(Q, case)
        r1, h1, c, r2, h2, k = map(Q, fields[:6])
        pos, vel, acc, t, speed, push = Q(0), v0, Q(0), Q(0), abs(v0), Q(0)
        for dur, u in zip((r1, h1, r1, c, r2, h2, r2), (k, 0, -k, 0, -k, 0, k)):
            pos += vel * dur + acc * dur * dur / 2 + u * dur**3 / 6
            vel += acc * dur + u * dur * dur / 2
            acc += u * dur
            t += dur
            speed, push = max(speed, abs(vel)), max(push, abs(acc))
        v_tol, p_tol = position_jerk_state_tolerances(t, v_max)
        for key, share in (("velocity limit excess", (speed - v_max) / (v_max / 2**51)),
                           ("acceleration limit excess", (push - a_max) / (a_max / 2**51)),
                           ("final velocity error", abs(vel - vf) / v_tol),
                           ("final position error", abs(pos - d) / p_tol)):
            used[key] = max(used[key], share)
        with localcontext() as ctx:
            ctx.prec = 80
            best = _t_star_dec(*case)
            if best > Decimal("1e-290"):
                total = sum(Decimal(x) * n for x, n in zip(fields[:5], (2, 1, 1, 2, 1)))
                worst_time = max(worst_time, abs(total - best) / best * 2**52)
    print(f"position_jerk_state binary, whole range: {len(cases)} cases, {len(failures)} failures")
    print(dict(sorted(statuses.items())))
    for key, share in used.items():
        print(f"largest share of the {key} bound: {float(share):.4f}")
    print(f"largest |T - T*| / T*, in units of 2^-52: {float(worst_time):.4f}")
    for failure in failures[:10]:
        print(failure)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
