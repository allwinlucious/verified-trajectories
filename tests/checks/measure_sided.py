"""Count refusals of one jerk-limited joint and decide the 7000 s cutoff.

    python3 tests/checks/measure_sided.py build/fast_any_shared

Each draw uses the same limits in both endpoint states. The first population draws
the states within the smaller magnitudes. The second uses the whole interval.
The third varies the scale of the move and the time it takes to reach the acceleration limit.
"""
import ctypes
import json
import random
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

import check_fast_sided as sided
import check_moving_directional as exact
from check_fast import LONGEST, NO_ANSWER, TOO_LONG


def bounded(rng, index):
    v, a, j = rng.uniform(.5, 3), rng.uniform(1, 10), rng.uniform(1, 60)
    down, fall = (x * 10**rng.uniform(-5, 5) for x in (v, a))
    return endpoints(rng, index, v, a, j, down, fall, rng.uniform(-3, 3))


def endpoints(rng, index, v, a, j, down, fall, d):
    speed, acceleration = min(v, down), min(a, fall)
    while True:
        u, w, b, f = (rng.uniform(-x, x) for x in (speed, speed, acceleration, acceleration))
        if index % 3 == 0:
            u = b = 0
        if index % 3 != 2:
            w = f = 0
        q = sided.Request(0, sided.State(0, u, b), sided.State(d, w, f), sided.Limits(v, a, j, -down, -fall))
        if sided.possible(q):
            return q


def limits(rng):
    v, a, j = rng.uniform(.5, 3), rng.uniform(1, 10), rng.uniform(1, 60)
    down, fall = (x * 10**rng.uniform(-5, 5) if rng.random() < .8 else x for x in (v, a))
    return v, a, down, fall, j


def full(rng, index):
    return sided.drawn(rng, sided.DRAWN[index % len(sided.DRAWN)], limits)


def scaled(rng, index):
    v = 10**rng.uniform(-5, 3)
    a = max(1e-6, v * 10**rng.uniform(-2, 2))
    j = 10**rng.uniform(1, 8.99)
    down, fall = (min(x * 10**rng.uniform(0, 5), 9.9e8) for x in (v, a))
    return endpoints(rng, index, v, a, j, down, fall, rng.uniform(-3, 3) * v)


def judge(x):
    """Bounds valid for all earlier times, then a witness at the cutoff or a search including gaps."""
    d, u, _, w, _, lo, hi, n, p, _ = map(Fraction, x)
    if not (lo * LONGEST <= d <= hi * LONGEST and n * LONGEST <= w - u <= p * LONGEST):
        return "over by speed or acceleration"
    if exact.exact_motion(x, LONGEST):
        return "miss at cutoff"
    return "over by table" if exact.common([x], float(LONGEST), True) is None else "miss before gap"


def measure(library, draw, seed, requests, sample=None):
    rng, out = random.Random(seed), sided.Motion()
    counts, statuses, misses = Counter(), Counter(), []
    for i in range(requests):
        q = draw(rng, i)
        code = library.fast_sided(ctypes.byref(q), ctypes.byref(out))
        if not code:
            continue
        if code not in (TOO_LONG, NO_ANSWER):
            raise ValueError((i, code))
        statuses[code] += 1
        if sample is not None and counts.total() >= sample:
            continue
        l = q.limits
        x = (q.target.p, q.current.v, q.current.a, q.target.v, q.target.a, l.v_min, l.v_max, l.a_min, l.a_max, l.j_max)
        result = judge(x)
        counts[result] += 1
        if result.startswith("miss"):
            misses.append((i, code, x, result))
    return dict(draw=draw.__name__, seed=seed, requests=requests, refusals=statuses, checked=counts, misses=misses)


if __name__ == "__main__":
    library = ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
    for args in ((bounded, 128, 60000), (full, 331, 60000, 2000), (scaled, 331, 600000)):
        print(json.dumps(measure(library, *args)), flush=True)
