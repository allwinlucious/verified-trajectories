"""Targets next to the end of every motion at which the least time can jump: which answers are short, and what Ruckig returns.

    python tests/stress_direct.py BINARY [--ruckig HARNESS] [--seeds 1 2 3] [--states 3000] [--rows] [--before OTHER]

The least time for a displacement can jump at the end of these motions between two end states ("Near a jump of T*" in the spec):

    direct        the quickest motion between the two, wherever it leads
    before pause  the last one before a time in which no motion joins them
    after pause   the first one after it
    turn, held    the furthest motion of its duration, with the acceleration held at its limit
    turn, free    the same without a hold
    edge          any of these between states at which two of them meet, such as a turn that is the direct motion itself

Two kinds of target stay outside, where the spec allows no other answer than the detour:

    lone ramp     a motion with a single ramp whose acceleration keeps its sign is the only one for a while, before and after it. Where
                  its displacement is no binary64 number, the least time for every number near it is that of the detour
    near 0        a target so close to the start that the rounding error is more than 2^-10 of it, 0 above all. The spec allows an answer
                  for another displacement only within that share of the target

A detour is counted there, and is no failure.

A target is such an end, rounded and then moved by up to two units in the last place, so by a rounding error of the move. An
answer is *short* if it takes the time of that motion, *quicker* if it takes less, and else a *detour*. All states are valid and
each of these motions keeps the limits, so an answer has to be there. BINARY is position_jerk_general; HARNESS is Ruckig through its
public interface (oracle/ruckig/harness.cpp); OTHER is an older position_jerk_general, and no answer may be longer than its. With --rows a miss is given as a share of 2^-49 |d|, the bound of the
spec for a displacement alone. The exit code is 1 if a row is missing or refused, if an answer is quicker than the direct
motion, longer than OTHER's, or a detour that takes longer than the short motion by more than MORE: the spec allows the short motion there, and
nothing but this test sees a program that does not give it, because the detour is the least motion to the exact target.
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
MORE = 1.3e-3  # relative: above the 2^-10 that a jump has to be high, and the 5/4096 that the program asks for
NONE = D(10)**-40  # what the 60 digits here leave of 0
KINDS = "direct", "before pause", "after pause", "turn, held", "turn, free"


def run(u, b, ramps):
    """The displacement, the duration and the greatest speed after these phases (duration, jerk)."""
    v, c, x, top, total = u, b, D(0), max(abs(u), D(0)), D(0)
    for t, k in ramps:
        if k and 0 < -c/k < t:  # the acceleration passes 0 here
            top = max(top, abs(v - c*c/k/2))
        x += v*t + c*t*t/2 + k*t**3/6
        v += c*t + k*t*t/2
        c += k*t
        total, top = total + t, max(top, abs(v))
    return x, total, top


def arcs(u, b, w, f, a, j):
    """The motions from (u, b) to (w, f) with one ramp each way, the quickest first: (displacement, duration, top speed)."""
    found = []
    for s in (1, -1):
        c, end, gain = s*b, s*f, s*(w - u)*j
        square = (c*c + end*end)/2 + gain
        if square < 0:
            continue
        for peak in {square.sqrt(), -square.sqrt()}:
            hold = D(0)
            if peak > a:
                peak, hold = a, (gain - a*a + (c*c + end*end)/2)/a
            if peak >= max(c, end):
                found.append(run(u, b, (((peak - c)/j, s*j), (hold/j, D(0)), ((peak - end)/j, -s*j))))
    return sorted(found, key=lambda arc: arc[1])


def turns(u, b, w, f, a, j):
    """The motions up to a peak p, down to -y > 0 and up again, or the other way round, at which the greatest displacement
    of a duration turns from rising to falling: {kind: motion}. In units of the jerk that displacement is, up to a constant,
    (m + l) (p + h/2) + (m + r) y with m = r + y^2, h = max(0, (r - l + y^2 - a^2)/a) and p = min(a, sqrt(r - l + y^2))."""
    for s in (1, -1):
        for back in (False, True):
            # Read backwards the speeds and the jerk stay, and the accelerations change their signs.
            c, end = (-s*f, -s*b) if back else (s*b, s*f)
            l, r = s*(w if back else u)*j - c*c/2, s*(u if back else w)*j - end*end/2
            gap = r - l
            if gap < 0 or end <= 0:
                continue
            levels = []
            if a*a/16 > r:
                levels.append(("turn, held", -a/4 - (a*a/16 - r).sqrt()))
            square = 4*(l + r)**2 - 3*gap*gap
            if gap > 0 and l + r < 0 and square > 0:
                x = ((-2*(l + r) - square.sqrt())/3).sqrt()
                levels.append(("turn, free", (x - gap/x)/2))
            for kind, y in levels:
                g = gap + y*y
                if not -end <= y < 0 or (g < a*a if kind == "turn, held" else g > a*a):
                    continue
                p, hold = (a, (g - a*a)/a) if g > a*a else (g.sqrt(), D(0))
                if p < c:
                    continue
                phases = [((p - c)/j, s*j), (hold/j, D(0)), ((p + y)/j, -s*j), ((end + y)/j, s*j)]
                if back:
                    phases.reverse()
                yield kind, run(u, b, phases)


def lone(x, time, u, b, w, f, j):
    """Whether this motion is a single ramp whose acceleration keeps its sign and that ends at no binary64 number. Other motions between the
    same two states take longer."""
    return (b*f > 0 and b != f and 2*j*(w - u) == (b + f)*abs(f - b) and abs(time - abs(f - b)/j) < NONE
            and D(float(x)) != x)


def valid(u, b, w, f, v, a, j):
    """Whether both end states can be reached and left within the speed limit."""
    return all(abs(x) <= v and abs(x + c*abs(c)/j/2) <= v and abs(c) <= a for x, c in ((u, b), (w, -f)))


def grid(rng, size):
    return rng.randint(-8*size, 8*size)/8


def edge(rng):
    """A state in eighths where a turn is the direct motion or lies where the hold begins, or that a single ramp joins."""
    a = rng.choice([1., 2., 4.])
    b = max(-a, min(a, grid(rng, 4)))
    kind = rng.randrange(4)
    y = rng.randint(1, int(8*a))/8
    f = y
    if kind == 0:  # the direct motion holds a and is the furthest of its duration
        r, gap = a*y/2 - y*y, a*a - y*y + rng.randint(1, 200)/8
    elif kind == 1:  # the hold begins there
        r, gap, f = a*y/2 - y*y, a*a - y*y, y + rng.randint(1, 16)/8
    elif kind == 3:
        b, f, j = grid(rng, 1)*a, grid(rng, 1)*a, rng.choice([1., 2., .5])
        u = grid(rng, 4)
        return u, b, u + (b + f)*abs(f - b)/2/j, f, 100., a, j
    else:  # it has no hold
        p = rng.randint(1, int(8*a))/8
        r, gap = p*y/2 - y*y, p*p - y*y
    state = [r - gap + b*b/2, b, r + f*f/2, f]
    if rng.random() < .5:
        state = [-x for x in state]
    if rng.random() < .5:
        state = [state[2], -state[3], state[0], -state[1]]
    return *state, 100., a, 1.


def state(rng, edges):
    if edges:
        return edge(rng)
    if rng.random() < .5:  # small numbers in eighths, where the turns are common
        a, v = rng.choice([.5, 1, 2, 4]), rng.choice([1, 3, 12, 40])
        w = min(v, rng.choice([.5, 2, 8]))
        return (*(x*y/8 for x, y in zip((rng.randint(-8, 8) for _ in range(4)), (w, a, w, a))), v, a, rng.choice([1, 5]))
    v, a, j = rng.choice([1, 2, 10, 100]), rng.choice([.5, 1, 5, 20]), rng.choice([1, 5, 50, 1e3])
    still = rng.random() < .3
    b, f = (0, 0) if still else (rng.uniform(-a, a), rng.uniform(-a, a))
    return rng.uniform(-v, v)*.9, b, rng.uniform(-v, v)*.9, f, v, a, j


def moves(seed, count, edges=False):
    """(kind, case, duration) for each such motion between `count` pairs of states."""
    rng, out = random.Random(seed), []
    for _ in range(count):
        numbers = tuple(map(float, state(rng, edges)))
        exact = tuple(map(D, numbers))
        u, b, w, f, v, a, j = exact
        if not valid(*exact):
            continue
        plain = arcs(u, b, w, f, a, j)
        found = list(zip(KINDS if len(plain) > 2 else ("direct", "after pause"), plain)) + list(turns(u, b, w, f, a, j))
        for kind, (x, time, top) in found:
            if edges and not kind.startswith("turn") and kind != "direct":
                continue
            if top > v or not 1e-3 < time < 6000:
                continue
            place = ("near 0" if abs(x) < NONE else "lone ramp" if lone(x, time, u, b, w, f, j) else "edge" if edges else kind)
            d = 0. if place == "near 0" else float(x)
            for _ in range(rng.randrange(3) if d else 0):  # a rounding error of 0 is 0
                d = math.nextafter(d, rng.choice([-math.inf, math.inf]))
            out.append((place, (d, *numbers), float(time)))
    return out


def ends(u, b, w, f, a, j):
    """{kind: motion}, one of each."""
    plain = arcs(u, b, w, f, a, j)
    found = dict(zip(KINDS if len(plain) > 2 else ("direct", "after pause"), plain))
    return dict(turns(u, b, w, f, a, j)) | found


def returns(seed, count):
    """As `moves`, with targets at and near displacement 0: for `count` pairs of states the start speed is moved until a motion ends where it
    began, and then rounded. So the motion misses 0 by a rounding error."""
    rng, out = random.Random(seed), []
    for _ in range(count):
        if rng.random() < .5:  # short decimals
            u, b, w, f = (D(rng.randint(-20, 20))/20*size for size in (2, 1, 2, 1))
            v, a, j = D(rng.choice([3, 40])), D(1), D(rng.choice([1, 2, 5]))
        else:
            u, b, w, f, v, a, j = map(D, map(float, state(rng, False)))
        speeds = [u + D(i - 15)/25 for i in range(31)]
        seen = [ends(x, b, w, f, a, j) for x in speeds]
        for low, high, one, two in zip(speeds, speeds[1:], seen, seen[1:]):
            for kind in one.keys() & two.keys():
                if one[kind][0]*two[kind][0] >= 0 or kind == "direct" and rng.random() < .9:  # they are most, and seldom a detour
                    continue
                for _ in range(90):
                    middle = (low + high)/2
                    motion = ends(middle, b, w, f, a, j).get(kind)
                    if motion is None:
                        break
                    low, high = (middle, high) if (motion[0] > 0) == (one[kind][0] > 0) else (low, middle)
                numbers = tuple(map(float, (low, b, w, f, v, a, j)))
                exact = tuple(map(D, numbers))
                x, time, top = ends(*exact[:4], *exact[5:]).get(kind, (D(1), D(0), D(0)))
                if not valid(*exact) or top > exact[4] or not 1e-3 < time < 6000 or abs(x) > 1e-12:
                    continue
                for d in (0., float(x)*rng.uniform(-3, 3)):
                    if abs(x - D(d)) > abs(D(d))/1024:
                        out.append(("near 0", (d, *numbers), float(time)))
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
    parser.add_argument("--before", help="an older position_jerk_general: no answer may be longer than its")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--states", type=int, default=3000)
    parser.add_argument("--rows", action="store_true", help="print each target where one is short and the other not")
    args = parser.parse_args()
    tally, wrong, longest = Counter(), Counter(), Counter()
    for seed in args.seeds:
        batch = moves(seed, args.states) + moves(seed, args.states, True) + returns(seed, args.states//10)
        text = "".join(f"{i} pjgeneral {' '.join(map(repr, case))}\n" for i, (_, case, _) in enumerate(batch))
        rows = ask(args.binary, text, len(batch))
        others = ask(args.ruckig, text, len(batch)) if args.ruckig else [None]*len(batch)
        older = ask(args.before, text, len(batch)) if args.before else [None]*len(batch)
        for (place, case, least), row, other, old in zip(batch, rows, others, older):
            t = duration(case, row)
            name = kind(t, least)
            fault = ("refused" if t is None else "quicker than the direct motion" if place == "direct" and name == "quicker"
                     else "a detour that the spec avoids" if place not in ("lone ramp", "near 0") and t > least*(1 + MORE) else None)
            if fault:
                wrong[fault] += 1
                if wrong[fault] < 4:
                    print(f"FAIL {fault}, {place}: {least} s, answer {t}:", *case)
            if old:
                before = duration(case, old)
                name += f", before {kind(before, least)}"
                longest[place] = max(longest[place], before/least if before else 0)
                if t is not None and before is not None and t > before*(1 + 1e-12):
                    wrong["longer than before"] += 1
            if other:
                r = float(other[2]) if int(other[1]) >= 0 else None
                name += f", Ruckig {kind(r, least)}"
                if args.rows and kind(t, least) != kind(r, least):
                    size = 2**-49*abs(case[0])
                    miss = "" if r is None or not size else f" misses by {abs(float(other[4]) - case[0])/size:.2f}"
                    print(name, f"{place} {least:.4f} s answer {t} Ruckig {r}{miss}:", *case)
            tally[place, name] += 1
    for (place, name), count in sorted(tally.items()):
        print(f"{count:8}  {place:13} {name}")
    for place, times in sorted(longest.items()):
        print(f"{times:8.1f}  {place:13} times the time of the motion, at most, before")
    for fault, count in wrong.items():
        print(f"{count:8}  FAIL {fault}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
