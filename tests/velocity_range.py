"""Checks the built velocity binary at the edges of the spec's range and across it.

    python tests/velocity_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary and random cases, judged by tests/check.py against spec/velocity-1dof.md: which inputs are
rejected and with which error, and every guarantee of an accepted answer.
"""
import argparse
import math
import random
import subprocess
import sys
from fractions import Fraction as Q

from check import L_HI, L_LO, T_HI, T_LO, check, expected_error, markdown, t_star

MAX = sys.float_info.max
TINY = 5e-324
INF, NAN = math.inf, math.nan


def up(x):
    return math.nextafter(x, INF)


def down(x):
    return math.nextafter(x, -INF)


def finite_times(t):
    """Durations around a fastest duration t, and the ends of the allowed range."""
    near = [t, down(t), up(t), t * 0.5, t * 1.5]
    return sorted({min(max(x, T_LO), T_HI) for x in near} | {T_LO, T_HI})


def boundary_cases():
    out = []
    limits = [L_LO, up(L_LO), 1.0, 3.0, down(L_HI)]
    velocities = [0.0, TINY, -TINY, 1.0, -1.0, 7000.0, 1e6, -1e9, 1e15, -1e30, up(1e30), 1e300, MAX, -MAX]
    for v0 in velocities:
        for vf in {*velocities, v0, up(v0), down(v0)}:
            if not math.isfinite(vf):
                continue
            for a_max in limits:
                a_min = -a_max
                out.append(("fastest", v0, vf, a_max, a_min, 0.0))
                if expected_error("fastest", v0, vf, a_max, a_min, 0.0) is None:
                    t = float(t_star(v0, vf, a_max, a_min))
                    out += [("with_duration", v0, vf, a_max, a_min, t_f) for t_f in finite_times(t)]
                else:
                    out.append(("with_duration", v0, vf, a_max, a_min, 1.0))
    # Just inside and just outside each input's range.
    good = [0.0, 1.0, 1.0, -1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN],
        1: [INF, -INF, NAN],
        2: [down(L_LO), L_HI, 0.0, -1.0, INF, NAN],
        3: [-down(L_LO), -L_HI, 0.0, 1.0, -INF, NAN],
        4: [down(T_LO), 0.0, -1.0, up(T_HI), MAX, INF, -INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            out.append(("with_duration", *row))
            if k < 4:
                out.append(("fastest", *row[:4], 0.0))
    return out


def durations_near_cap(rng, n):
    """Velocity changes whose exact fastest duration is within a few ulps of the cap, on both sides."""
    out = []
    for _ in range(n):
        a = math.exp(rng.uniform(math.log(L_LO), math.log(down(L_HI))))
        v0 = rng.choice([0.0, rng.uniform(-10, 10), rng.uniform(-1e9, 1e9), rng.uniform(-1e18, 1e18)])
        vf = float(Q(v0) + Q(T_HI) * Q(a) * rng.choice([1, -1]))
        for _ in range(rng.randrange(4)):
            vf = rng.choice([up, down])(vf)
        out.append(("fastest", v0, vf, a, -a, 0.0))
        out.append(("with_duration", v0, vf, a, -a, T_HI))
    return out


def random_cases(rng, n):
    def limit():
        return math.exp(rng.uniform(math.log(L_LO), math.log(down(L_HI))))

    def velocity():
        return rng.uniform(-1, 1) * 10.0 ** rng.choice([0, 3, 6, 9, 12, 16, 30, 40])

    out = []
    for k in range(n):
        v0, a_max, a_min = velocity(), limit(), -limit()
        if k % 2:
            vf = velocity()
        else:  # a change that usually fits under the duration cap, on top of any start velocity
            vf = v0 + rng.choice([a_max, a_min]) * math.exp(rng.uniform(math.log(T_LO), math.log(2 * T_HI)))
        out.append(("fastest", v0, vf, a_max, a_min, 0.0))
        t = float(t_star(v0, vf, a_max, a_min))
        for factor in (rng.uniform(0.2, 0.999), 1.0, rng.uniform(1.001, 5.0)):
            out.append(("with_duration", v0, vf, a_max, a_min, min(max(t * factor, T_LO), T_HI)))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    rows = boundary_cases() + durations_near_cap(rng, args.n // 4) + random_cases(rng, args.n)
    cases = {str(i): row for i, row in enumerate(rows)}
    text = "".join(f"{i} {kind} {' '.join(map(repr, x))}\n" for i, (kind, *x) in cases.items())
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    results = {}
    for line in run.stdout.splitlines():
        i, status, t, a, v_end = line.split()
        assert status in ("ok", "none", "ErrorInvalidInput", "ErrorTrajectoryDuration"), line
        results[i] = (status == "ok", float(t), float(a), float(v_end), None, status)
    assert results.keys() == cases.keys()
    report, worst = check(cases, results)
    print(markdown("velocity binary, whole range", report, worst, len(cases)))
    statuses = [r[5] for r in results.values()]
    print({s: statuses.count(s) for s in sorted(set(statuses))})
    sys.exit(1 if any(report.failed.values()) else 0)


if __name__ == "__main__":
    main()
