"""Checks one joint with a jerk limit and limits of its own for each direction, of the fast planner.

    tests/programs/build.sh
    python3 tests/checks/check_fast_sided.py build/fast_any_shared [REQUESTS] [SEED]

Every answer is followed in fractions: it has to keep the four limits and to end within the errors of the table. Some requests are drawn at random.
The others are drawn around a motion that is known and ends within half of the errors, for the place and what the speed misses in the time together: no answer may be longer than that one by more than a 2⁻³⁸th of its time and 2⁻⁴⁰ s, also where the fastest motion to
the target itself is a detour. A joint that goes on at its speed limit under a far larger one the other way arrives as soon as it does by going on. At most `MOST_REFUSED` of the requests of a kind may go without an answer. Equal limits, given by their direction or not,
give the same bits.
"""
import ctypes
import random
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from check_fast import NO_ANSWER, Motion
from check_fast_group import Request
from check_fast_plain import MOST_REFUSED, Limits, State
from common import may_miss

DRAWN = ("from rest to rest", "to rest", "no acceleration", "at a speed limit", "any states")
KNOWN = ("two peaks", "one peak", "wide limits")


def phases(q, r):
    """The phases of an answer: lengths and jerks."""
    s, j = -1 if r.flip else 1, F(q.limits.j_max)
    p, z, h, k, c = map(F, r.words[8:])
    fall = [(p, -s), (c, 0), (z, -s)] if c else [(p + z, -s)]
    return [(x / j, y * j) for x, y in ((p - s * F(q.current.a), s), (h, 0), *fall, (k, 0), (z + s * F(q.target.a), s))]


def follow(q, parts):
    """The place, the speed and the acceleration at the end, and the ranges of the speed and of the acceleration. None if a phase is negative."""
    x, v, a = F(0), F(q.current.v), F(q.current.a)
    speeds, accelerations = [v], [a]
    for t, rate in parts:
        if t < 0:
            return None
        if rate and 0 < -a / rate < t:
            speeds.append(v - a * a / (2 * rate))
        x, v, a = x + v * t + a * t * t / 2 + rate * t**3 / 6, v + a * t + rate * t * t / 2, a + rate * t
        speeds.append(v)
        accelerations.append(a)
    return (x, v, a), (min(speeds), max(speeds)), (min(accelerations), max(accelerations))


def fault(q, r):
    """The first promise that an answer breaks, or None."""
    parts = phases(q, r)
    found = follow(q, parts)
    if found is None:
        return "a phase below 0"
    (x, v, a), (slowest, fastest), (least, most) = found
    low, high = F(q.limits.v_min or -q.limits.v_max), F(q.limits.v_max)
    top = max(high, -low)
    u, b, w, f = (F(y) for y in (q.current.v, q.current.a, q.target.v, q.target.a))
    d, time = F(q.target.p) - F(q.current.p), sum(t for t, _ in parts)
    # Of two speed limits the larger one counts.
    speed, place = may_miss(q.current.p, u, b, q.target.p, w, f, top, q.limits.a_max, q.limits.j_max, time)
    if fastest > high + top / 2**43 or slowest < low - top / 2**43:
        return "the speed"
    if most > F(q.limits.a_max) or least < F(q.limits.a_min or -q.limits.a_max):
        return "the acceleration"
    if a != f or abs(v - w) > speed:
        return "the speed at the end"
    if abs(x - d) > place:
        return "the place at the end"
    return None


def possible(q):
    """Whether the start and the target are within the limits, and so are the speeds that are left without their accelerations."""
    low, high, n, p = F(q.limits.v_min), F(q.limits.v_max), F(q.limits.a_min), F(q.limits.a_max)
    for v, a in ((F(q.current.v), F(q.current.a)), (F(q.target.v), -F(q.target.a))):
        if not (low <= v <= high and low <= v + a * abs(a) / (2 * F(q.limits.j_max)) <= high):
            return False
    return n <= F(q.current.a) <= p and n <= F(q.target.a) <= p


def limits(rng, wide=False):
    """The speed and the acceleration up, those down, a little or far from these, and the jerk."""
    v, a, j = (10 ** rng.uniform(-2, 3) for _ in "vaj") if wide else (rng.uniform(.5, 3), rng.uniform(1, 10), rng.uniform(1, 60))
    far = rng.choice((.01, .3, 1.0))
    down, fall = (x * 10 ** rng.uniform(-far, far) if rng.random() < .8 else x for x in (v, a))
    return v, a, down, fall, j


def drawn(rng, kind, draw_limits=limits):
    while True:
        v, a, down, fall, j = draw_limits(rng)
        u, w, b, f = rng.uniform(-down, v), rng.uniform(-down, v), rng.uniform(-fall, a), rng.uniform(-fall, a)
        if kind in ("from rest to rest", "to rest"):
            w = f = 0.0
        if kind == "from rest to rest":
            u = b = 0.0
        if kind in ("no acceleration", "at a speed limit"):
            b = f = 0.0
        if kind == "at a speed limit":
            u, w = rng.choice(((u, v), (u, -down), (v, w), (-down, w), (v, v), (v, -down)))
        q = Request(0, State(0.0, u, b), State(rng.uniform(-3, 3) * rng.choice((.1, 1, 3)), w, f), Limits(v, a, j, -down, -fall))
        if possible(q):
            return q


def known(rng, kind):
    """A request and the time of a motion that ends within three quarters of the errors."""
    while True:
        v, a, down, fall, j = limits(rng, kind == "wide limits")
        s = rng.choice((1, -1))
        first, last = (a, fall) if s == 1 else (fall, a)
        b, f = (rng.choice((rng.uniform(-last, first),) * 7 + (0.0, 0.0, first, -last)) for _ in "bf")
        p, z = max(b, rng.choice((b, b, first, rng.uniform(b, first)))), max(-f, rng.choice((-f, -f, last, rng.uniform(-f, last))))
        if kind == "one peak":
            p, z = max(b, f, rng.choice((b, f, first, rng.uniform(b, first)))), -f
        hold = lambda may: rng.choice((0.0, 0.0, rng.uniform(0, 3) * (a + fall))) if may else 0.0
        q = Request(0, State(0.0, rng.uniform(-down, v), s * b), State(0.0, 0.0, s * f), Limits(v, a, j, -down, -fall))
        r = Motion()
        r.flip = 0 if s == 1 else 1
        r.words[8:] = (p, z, hold(p == first), hold(z == last), hold(p > 0 and z > 0))
        parts = phases(q, r)
        found = follow(q, parts)
        if p + z < 0 or found is None:
            continue
        (x, w, _), (slowest, fastest), (least, most) = found
        if slowest < -F(down) or fastest > F(v) or least < -F(fall) or most > F(a):
            continue
        time = sum(t for t, _ in parts)
        rooms = lambda: may_miss(0.0, q.current.v, q.current.a, q.target.p, q.target.v, q.target.a, max(v, down), a, j, time)
        speed, place = rooms()
        part = F(rng.choice((0, 0, .999, -.999, rng.uniform(-1, 1))))
        q.target.v = float(w + part * speed / 2)
        q.target.p = float(x + (1 - abs(part)) * F(rng.choice((0, .999, -.999, rng.uniform(-1, 1)))) * place / 2)
        # The errors are counted for the target that is asked for.
        (speed, place), off = rooms(), abs(F(q.target.v) - w)
        moves = any((q.current.v, q.current.a, q.target.v, q.target.a))
        if moves and 2 * off <= speed and 2 * (abs(F(q.target.p) - x) + off * time) <= place and possible(q):
            return q, time


def short_moves():
    """A constant jerk gives a known arrival. At this scale rounding a peak can lose the last digits of the time."""
    for sign in (-1, 1):
        for t in (1e-10, 1e-8, 1.461068286299044e-6, 1e-4, 1e-2):
            u, b, j = sign * .25, sign * 1., sign * .25
            target = State(u*t + b*t*t/2 + j*t*t*t/6, u + b*t + j*t*t/2, b + j*t)
            yield Request(0, State(0, u, b), target, Limits(3, 3, 1, -2.5, -2.5)), F(t)
            for low in (0., -3.):
                yield Request(0, State(0, u, b), target, Limits(3, 3, 1, low, low)), F(t)
        # With long acceleration holds the jerk ramps take only 10^-14 s each.
        yield Request(0, State(0, 0, 0), State(sign * .0001, 0, 0), Limits(.001, 1e-6, 1e8, -.002, -2e-6)), F(21)
        # The lower bound from distance over speed is below 10^-20 s.
        yield Request(0, State(0, 0, 0), State(sign * 1.4e-20, 0, 0), Limits(2, 3, 50, -1, -2)), F(1e-6)


def main():
    library = ctypes.CDLL(str(Path(sys.argv[1]).resolve()))
    count, seed = [int(x) for x in sys.argv[2:4]] + [1000, 1][len(sys.argv[2:4]):]
    if count < 1:
        sys.exit("REQUESTS has to be at least 1")
    rng = random.Random(seed)
    failed = False

    def answer(q):
        r = Motion()
        return library.fast_sided(ctypes.byref(q), ctypes.byref(r)), r

    for kind in DRAWN + KNOWN + ("short moves",):
        said = Counter()
        if kind == "short moves":
            requests = list(short_moves())
        else:
            requests = [known(rng, kind) if kind in KNOWN else (drawn(rng, kind), None) for _ in range(count)]
        for q, time in requests:
            code, r = answer(q)
            if code:
                said["no answer" if code == NO_ANSWER else f"status {code}"] += 1
                continue
            broken = fault(q, r)
            if broken:
                said[broken] += 1
            if time is not None and sum(t for t, _ in phases(q, r)) > time * (1 + F(1, 2**38)) + F(1, 2**40):
                said["too long"] += 1
            if library.fast_judge_sided(ctypes.byref(q), ctypes.byref(r)):
                said["not judged alike"] += 1
        allowed = 0 if kind == "short moves" else MOST_REFUSED * count
        bad = said["no answer"] > allowed or any(n for word, n in said.items() if word != "no answer")
        failed |= bad
        print(f"{'FAIL' if bad else 'ok':5}{kind:20}{len(requests)} requests: {dict(said)}")

    # The time at which the joint opens is guessed just before the end of the exact motion.
    beside = 0
    for s in (1, -1):
        q = Request(0, State(1e5, s, 0.0), State(1e5 + s, s, 0.0), Limits(*((1.0, 1.0, 1.0, -1000.0, -1.0) if s == 1 else (1000.0, 1.0, 1.0, -1.0, -1.0))))
        code, r = answer(q)
        beside += code != 0 or fault(q, r) is not None or not sum(t for t, _ in phases(q, r)) <= 1
    failed |= beside > 0
    print(f"{'FAIL' if beside else 'ok':5}{'on at the limit':20}2 requests: {beside} without an answer, or a longer one")

    other = 0
    for _ in range(count):
        q = drawn(rng, "any states")
        most = max(abs(q.current.v), abs(q.target.v), q.limits.v_max) * 2, max(abs(q.current.a), abs(q.target.a), q.limits.a_max)
        q.limits = Limits(*most, q.limits.j_max, 0.0, 0.0)
        alike = Request(0, q.current, q.target, Limits(*most, q.limits.j_max, -most[0], -most[1]))
        (one, r), (two, x) = answer(q), answer(alike)
        other += one != two or (not one and bytes(r) != bytes(x))
    print(f"{'FAIL' if other else 'ok':5}{'equal limits':20}{count} requests: {other} with other bits")
    return failed or other > 0


if __name__ == "__main__":
    sys.exit(main())
