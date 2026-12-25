"""Targets next to the end of a direct motion: which answers are short, and what Ruckig returns.

    python tests/stress_direct.py BINARY [--ruckig HARNESS] [--seeds 1 2 3] [--moves 4000] [--rows] [--slower]

One ramp of the acceleration up and one down, or down and up, join the two end states. Often both orders do. The direct
motion is the quicker one: no motion between the two states takes less time, wherever it leads. With --slower the targets
lie at the end of the other one instead, where both exist. A target is that end, rounded and then moved by up to two units
in the last place, so by a rounding error of the move. An answer is *short* if it takes the time of the motion that the
target comes from, *quicker* if it takes less, and else a *detour*. BINARY is position_jerk_general; HARNESS is Ruckig
through its public interface (oracle/ruckig/harness.cpp). With --rows a miss is given as a share of 2^-49 |d|, the bound of
the spec for a displacement alone. The exit code is 1 if a row is missing or an answer is quicker than the direct motion.
"""
import argparse
import math
import random
import subprocess
import sys
from collections import Counter
from decimal import Decimal as D, getcontext

getcontext().prec = 60
SAME = 1e-6  # relative: far above the rounding of a time, far below the detours


def arcs(u, b, w, f, a, j):
    """The displacements and durations of the motions from (u, b) to (w, f) with one ramp each way, the quickest first."""
    found = []
    u, b, w, f, a, j = map(D, (u, b, w, f, a, j))
    for s in (1, -1):
        v, c, top, end = s*u, s*b, a, s*f
        gain = s*(w - u)
        square = (c*c + end*end)/2 + gain*j
        if square < 0:
            continue
        peak, hold = square.sqrt(), D(0)
        if peak > top:
            peak, hold = top, (gain*j - (2*top*top - c*c - end*end)/2)/top/j
        if peak < max(c, end):
            continue
        times, x = ((peak - c)/j, hold, (peak - end)/j), D(0)
        for t, k in zip(times, (j, D(0), -j)):
            x += v*t + c*t*t/2 + k*t**3/6
            v += c*t + k*t*t/2
            c += k*t
        found.append((s*x, sum(times)))
    return sorted(found, key=lambda arc: arc[1])


def moves(seed, count, which=0):
    rng, out = random.Random(seed), []
    while len(out) < count:
        v, a, j = rng.choice([1, 2, 10, 100]), rng.choice([.5, 1, 5, 20]), rng.choice([1, 5, 50, 1e3])
        still = rng.random() < .3
        u, w = rng.uniform(-v, v)*.9, rng.uniform(-v, v)*.9
        b, f = (0, 0) if still else (rng.uniform(-a, a), rng.uniform(-a, a))
        ends = arcs(u, b, w, f, a, j)
        if len(ends) <= which or ends[which][1] < 1e-3:
            continue
        end = ends[which]
        d = float(end[0])
        for _ in range(rng.randrange(3)):
            d = math.nextafter(d, rng.choice([-math.inf, math.inf]))
        out.append(((d, u, b, w, f, v, a, j), float(end[1])))
    return out


def ask(program, text, count):
    rows = [row.split() for row in subprocess.run([program], input=text, capture_output=True, text=True).stdout.splitlines()]
    if [row[0] for row in rows] != [str(i) for i in range(count)]:
        sys.exit(f"{program}: missing rows")
    return rows


def duration(case, row):
    if row[1] != "ok":
        return None
    s, p, z, h, k, c = map(float, row[2:8])
    return ((p - s*case[2]) + (p + z) + (z + s*case[4]) + h + k + c)/case[7]


def kind(t, least):
    return "refused" if t is None else "quicker" if t < least*(1 - SAME) else "short" if t < least*(1 + SAME) else "detour"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("binary")
    parser.add_argument("--ruckig")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--moves", type=int, default=4000)
    parser.add_argument("--rows", action="store_true", help="print each target where one is short and the other not")
    parser.add_argument("--slower", action="store_true", help="targets at the end of the slower of the two motions")
    args = parser.parse_args()
    tally, wrong = Counter(), 0
    for seed in args.seeds:
        batch = moves(seed, args.moves, int(args.slower))
        text = "".join(f"{i} pjgeneral {' '.join(repr(float(x)) for x in case)}\n" for i, (case, _) in enumerate(batch))
        rows = ask(args.binary, text, len(batch))
        others = ask(args.ruckig, text, len(batch)) if args.ruckig else [None]*len(batch)
        for (case, least), row, other in zip(batch, rows, others):
            t = duration(case, row)
            name = kind(t, least)
            wrong += not args.slower and name == "quicker"
            if other:
                r = float(other[2]) if int(other[1]) >= 0 else None
                name += f", Ruckig {kind(r, least)}"
                if args.rows and kind(t, least) != kind(r, least):
                    size = 2**-49*abs(case[0])
                    miss = "" if r is None else f" misses by {abs(float(other[4]) - case[0])/size:.2f}"
                    print(name, f"direct {least:.4f} s answer {t} Ruckig {r}{miss}:", *case)
            tally[name] += 1
    for name, count in sorted(tally.items()):
        print(f"{count:8}  {name}")
    if wrong:
        print(f"{wrong:8}  FAIL quicker than the direct motion")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
