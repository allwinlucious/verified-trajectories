"""Checks the built brake binary at the edges of the spec's range and across it.

    python tests/brake_range.py BINARY [-n RANDOM] [--seed SEED]

Boundary and random cases, judged in exact arithmetic by tests/check_profiles.py against
spec/brake-1dof.md: which inputs are rejected and with which error, and every guarantee of an accepted
profile.
"""
import argparse
import math
import random
import subprocess
import sys
import tempfile
from fractions import Fraction as Q
from pathlib import Path

from check_profiles import BRAKE_L_HI, L_LO, brake_error, check

MAX = sys.float_info.max
TINY = 5e-324
INF, NAN = math.inf, math.nan
LO, HI = float(L_LO), float(BRAKE_L_HI)


def up(x):
    return math.nextafter(x, INF)


def down(x):
    return math.nextafter(x, -INF)


def around(x, n=3):
    """x and its n neighbours on each side."""
    out = [x]
    low = high = x
    for _ in range(n):
        low, high = down(low), up(high)
        out += [low, high]
    return out


def headroom_edge(v0, v_max, a_max, j):
    """The accelerations nearest to the edge of the headroom condition."""
    room = 2*j*(v_max - abs(v0))
    edge = math.sqrt(room) if room >= 0 else 0.0
    return [a for x in around(min(edge, a_max)) for a in (x, -x)]


def boundary_cases():
    """Rows (v0, a0, a_max, j, v_max)."""
    limits = [LO, up(LO), 1.0, 3.0, down(HI)]
    for v_max in limits:
        for a_max in limits:
            for j in limits:
                for v0 in (-v_max, -TINY, 0.0, TINY, v_max / 2, down(v_max), v_max):
                    for a0 in {-a_max, -TINY, 0.0, TINY, a_max, *headroom_edge(v0, v_max, a_max, j)}:
                        yield v0, a0, a_max, j, v_max
    # Just inside and just outside each input's range.
    good = [0.25, 0.5, 1.0, 1.0, 2.0]
    bad = {
        0: [INF, -INF, NAN, up(2.0), -up(2.0), MAX],
        1: [INF, -INF, NAN, up(1.0), -up(1.0), MAX],
        2: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        3: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
        4: [down(LO), HI, up(HI), 0.0, -1.0, MAX, INF, NAN],
    }
    for k, values in bad.items():
        for x in values:
            row = list(good)
            row[k] = x
            yield tuple(row)


def near_cap_cases(rng, n):
    """States whose optimal stop takes 7e3 s to within a few ulps, on both sides of the acceleration cap."""
    made = 0
    while made < n:
        j = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        a_max = math.exp(rng.uniform(math.log(LO), math.log(down(HI))))
        b = rng.choice([0.0, rng.uniform(-1, 1)]) * min(a_max, 3000 * j)
        # The square of the peak acceleration of a stop lasting 7e3 s from the initial acceleration b.
        jq, aq, bq = Q(j), Q(a_max), Q(b)
        peak = (7000*jq + bq) / 2
        q = peak**2 if peak <= aq else 7000*jq*aq - aq*aq + bq*aq
        v0 = float((bq*bq/2 - q) / jq)
        v_max = float(abs(Q(v0)) + bq*bq/(2*jq)) * rng.choice([1.0000001, 1.5, 4.0])
        if not (LO <= v_max < HI and abs(b) <= a_max):
            continue
        made += 1
        sign = rng.choice([1, -1])
        for x in around(v0, 2):
            yield sign*x, sign*b, a_max, j, v_max


def random_cases(rng, n):
    for _ in range(n):
        v_max, a_max, j = (math.exp(rng.uniform(math.log(LO), math.log(down(HI)))) for _ in range(3))
        v0 = rng.choice([0.0, rng.uniform(-1, 1) * v_max])
        room = math.sqrt(2*j*(v_max - abs(v0)))
        a0 = rng.uniform(-1, 1) * min(a_max, room) * (1 - 1e-12)
        yield v0, a0, a_max, j, v_max


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("binary")
    p.add_argument("-n", type=int, default=20000, help="random inputs (default 20000)")
    p.add_argument("--seed", type=int, default=1)
    args = p.parse_args()
    rng = random.Random(args.seed)
    rows = [*boundary_cases(), *near_cap_cases(rng, args.n // 20), *random_cases(rng, args.n)]
    text = "".join(f"{i} brake {' '.join(map(repr, row))}\n" for i, row in enumerate(rows))
    run = subprocess.run([args.binary], input=text, text=True, capture_output=True, check=True)
    with tempfile.TemporaryDirectory() as work:
        cases, results = Path(work) / "cases", Path(work) / "results"
        cases.write_text(text)
        results.write_text(run.stdout)
        count = check("brake", cases, results)
    errors = [brake_error(row) for row in rows]
    print(f"brake binary, whole range: {count} cases passed all profile checks")
    print({name or "ok": errors.count(name) for name in sorted(set(errors), key=str)})


if __name__ == "__main__":
    main()
