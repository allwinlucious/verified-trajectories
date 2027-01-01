"""Checks the tolerance of the fast planner: a distance that a joint with a jerk limit may miss its target by.

    check_fast_tolerance.py LIBRARY [REQUESTS] [SEED]

Each request is drawn around motions that are known, as in check_fast.py, and then each target is moved by at most half of the joint's tolerance.
So the known motions still count: the answer has to last no longer than they do, and to end within the tolerance and the errors of the table. The kinds are those of
check_fast.py, and moves from rest to rest. In a part of them the limits differ by direction: one is as drawn, and the other larger, so
that the known motions keep them too, and a planner may refuse as many as check_fast_sided.py lets it. That each direction keeps its own is checked by check_fast_sided.py. The tolerances go from a rounding of the way to many times the way.
"""
import ctypes
import math
import random
import sys
from collections import Counter
from fractions import Fraction as F

import check_fast as fast
from check_fast_group import Joint, Planner, joint, mixed
from check_fast_plain import MOST_REFUSED
from parallel import each

RESTING = "from rest to rest"
SIDED = ", limits by direction"
KINDS = ("at a tie", "at the speed limit", "tiny move", RESTING)
ROWS = [(kind + sides, n) for sides in ("", SIDED) for kind in KINDS for n in (1, 2, 7)] + [(kind, 1) for kind in fast.DRAWN]
BLOCK = 25


def at_rest(rng, n):
    """Joints that go from rest to rest, all in the time of the first: the others are the same move in another unit of length."""
    a, j = (F(rng.choice((1, 2, 3))) if rng.random() < .5 else F(rng.uniform(.1, 10)) for _ in range(2))
    p, h, c = a * rng.choice((1, F(rng.randint(1, 8), 8), F(1, 2 ** 20))), F(0), F(0)
    if p == a:
        h, c = (rng.choice((F(0), F(rng.uniform(0, 3)))) for _ in range(2))
    phases = [(p / j, j), (h, F(0)), (p / j, -j), (c, F(0)), (p / j, -j), (h, F(0)), (p / j, j)]
    (way, *_), fastest, *_ = fast.follow((0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, a, j), phases)
    found = []
    for i in range(n):
        scale = F(rng.choice((-1, 1)) * 2 ** i)
        v, most, jerk = fastest * abs(scale), a * abs(scale), j * abs(scale)
        found.append(((0.0, 0.0, 0.0, float(way * scale), 0.0, 0.0, fast.up(v), float(most), float(jerk)), [(length, rate * scale) for length, rate in phases]))
    return found if all(fast.may_ask(given) for given, _ in found) else None


def asked(rng, kind, n):
    """Joints, their tolerances and the time that is enough."""
    found = None
    while not found:
        found = at_rest(rng, n) if kind == RESTING else fast.gathered(rng, kind, True, n)
    joints, tolerances = [], []
    for given, phases in found:
        way = fast.follow(given, phases)[0][0]
        size = max(abs(way), F(given[6]) / 2 ** 30)
        tolerance = 0.0 if n > 1 and rng.random() < .3 and kind != RESTING else float(size * F(2.0 ** rng.choice((rng.uniform(-50, 4), rng.uniform(-12, 1)))))
        target = float(F(given[0]) + way + F(tolerance) * F(rng.choice((-1, 1, rng.uniform(-1, 1)))) * F(31, 64))
        # The rounding of the target is no part of what the tolerance covers.
        if tolerance and abs(F(target) - F(given[0]) - way) <= F(tolerance) / 2:
            given = (*given[:3], target, *given[4:])
        joints.append(given)
        tolerances.append(tolerance)
    return joints, tolerances, sum(length for length, _ in found[0][1])


def by_direction(rng, x):
    """The joint with the larger limits of two directions, and the limits of its request: v_max, a_max, v_min and a_min."""
    (v, w), (a, b) = ([size, size * rng.choice((1.25, 2.0, 4.0, rng.uniform(1, 3)))] for size in (x[6], x[7]))
    (up, down), (rise, fall) = (rng.sample(pair, 2) for pair in ((v, w), (a, b)))
    return (*x[:6], w, b, x[8]), (up, rise, -down, -fall)


def judged(planner, joints, tolerances, time, sides=None):
    """A word on the answer, and its time."""
    differ, sides = bool(sides), sides or [(*x[6:8], 0.0, 0.0) for x in joints]
    if len(joints) == 1:
        (x,), ((up, rise, down, fall),) = joints, sides
        limits = fast.one.Limits(up, rise, x[8], down, fall, tolerances[0])
        q, r = fast.Request(0, fast.one.State(*x[:3]), fast.one.State(*x[3:6]), limits), fast.Motion()
        plan = planner.library.fast_sided if differ else planner.library.fast_plan
        code, answers = plan(ctypes.byref(q), ctypes.byref(r)), [(q, r)]
    else:
        given = (Joint * len(joints))(*map(joint, joints))
        for x, tolerance, side in zip(given, tolerances, sides):
            x.limits.tolerance = tolerance
            x.limits.v_max, x.limits.a_max, x.limits.v_min, x.limits.a_min = side
        code, found = mixed(planner, given)[:2] if differ else planner.plan(given, True, raised=False)
        answers = list(zip(given, found))
    if code:
        return "refused" if code == fast.NO_ANSWER else f"code {code}", None
    if any(fast.faulty(x, q, r, len(joints) > 1, tolerance) for x, tolerance, (q, r) in zip(joints, tolerances, answers)):
        return "wrong", None
    longest = max(fast.lasts(r, fast.steps(x, q, r)) for x, (q, r) in zip(joints, answers))
    return "longer" if longest > fast.allowed(time) else "shorter" if longest < time * F(999, 1000) else "right", longest


def block(name, path, kind, n, count, offset=0):
    rng, planner, counts, worst = random.Random(name), Planner(path), Counter(), []
    for index in range(count):
        joints, tolerances, time = asked(rng, kind.removesuffix(SIDED), n)
        sides = None
        if kind.endswith(SIDED):
            joints, sides = zip(*(by_direction(rng, x) for x in joints))
        word, longest = judged(planner, joints, tolerances, time, sides)
        counts[word] += 1
        if not worst and word not in ("right", "shorter"):
            worst.append((offset + index + 1, word, joints, sides, tolerances, float(time), longest and float(longest)))
    return counts, worst


def refused(planner):
    """How many tolerances that are none the planner takes."""
    x = (0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 1.0)
    return sum(judged(planner, [x], [w], 4)[0] != "code 1" for w in (-1.0, -5e-324, math.nan, math.inf))


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    count, seed = int(sys.argv[2]) if len(sys.argv) > 2 else 400, sys.argv[3] if len(sys.argv) > 3 else "1"
    failed = refused(Planner(sys.argv[1]))
    print(f"{'FAIL' if failed else 'ok':5}{failed} of 4 tolerances that are none are taken")
    parts = [min(BLOCK, count - at) for at in range(0, count, BLOCK)]
    found = each(block, [(f"{seed} {kind} {n} {i}", sys.argv[1], kind, n, part, i * BLOCK) for kind, n in ROWS for i, part in enumerate(parts)], 1)
    for kind, n in ROWS:
        counts, worst = Counter(), []
        for _ in parts:
            more, one = next(found)
            counts += more
            worst += one
        bad = counts["right"] + counts["shorter"] + (min(counts["refused"], MOST_REFUSED * count) if SIDED in kind else 0) < count
        failed += bad
        print(f"{'FAIL' if bad else 'ok':5}{kind:45}{n:2} joint{'s' if n > 1 else ' '} {dict(counts)}", flush=True)
        if worst:
            request, word, joints, sides, tolerances, time, longest = worst[0]
            print(f"        seed {seed}, request {request}", (word, joints, sides, tolerances, time, longest))
            if word == "refused":
                # With the same shifted targets the original time need no longer be possible.
                status, duration = judged(Planner(sys.argv[1]), joints, [0.] * n, time, sides)
                print("        same targets with zero tolerances:", status if duration is None else float(duration))
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
