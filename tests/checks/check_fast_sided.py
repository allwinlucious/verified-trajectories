"""Checks one joint with a jerk limit and limits of its own for each direction, of the fast planner.

    tests/programs/build.sh
    python3 tests/checks/check_fast_sided.py build/fast_any_shared [REQUESTS] [SEED]

Every answer is followed in fractions: it has to keep the four limits and to end within the errors of the table. Some requests are drawn at random.
The others are drawn around a motion that is known and ends within three quarters of the errors: no answer may be longer than that one by more than a 2⁻³⁸th of its time and 2⁻⁴⁰ s, also where the fastest motion to
the target itself is a detour. Far from 0 a joint under wide limits ends at its target itself, and next to a tie one takes the short way. At most `MOST_REFUSED` of the requests of a kind may go without an answer. Equal limits, given by their direction or not,
give the same bits.
"""
import ctypes
import random
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from check_fast import NO_ANSWER, Motion
from check_fast_plain import MOST_REFUSED, Limits, Request, State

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
    p, z, h, k, _ = map(F, r.words[8:])
    d, time = F(q.target.p) - F(q.current.p), sum(t for t, _ in parts)
    size = min(top, abs(u) + abs(w) + (b * b + f * f + p * (p + h) + z * (z + k)) / F(q.limits.j_max))
    rounding = min((abs(F(q.current.p)) + abs(F(q.target.p))) / 2**49, abs(d) / 2**10) if u or b or w or f else 0
    if fastest > high + top / 2**43 or slowest < low - top / 2**43:
        return "the speed"
    if most > F(q.limits.a_max) or least < F(q.limits.a_min or -q.limits.a_max):
        return "the acceleration"
    if a != f or abs(v - w) > size / 2**43:
        return "the speed at the end"
    if abs(x - d) > min(size * time / 2**43 + rounding, top * time / 2**43):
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


def drawn(rng, kind):
    while True:
        v, a, down, fall, j = limits(rng)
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
        size = F(3, 4) * min(F(max(v, down)), abs(F(q.current.v)) + abs(w) + (F(b) ** 2 + F(f) ** 2) / F(j)) / 2**43
        q.target.v, q.target.p = (float(y + F(rng.choice((0, 1, -1, .999, -.999, rng.uniform(-1, 1)))) * most) for y, most in ((w, size), (x, size * time)))
        # The errors are counted by the speed that is asked for.
        size = F(3, 4) * min(F(max(v, down)), abs(F(q.current.v)) + abs(F(q.target.v)) + (F(b) ** 2 + F(f) ** 2) / F(j)) / 2**43
        if abs(F(q.target.v) - w) <= size and abs(F(q.target.p) - x) <= size * time and possible(q):
            return q, time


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

    for kind in DRAWN + KNOWN:
        said = Counter()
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
        bad = said["no answer"] > MOST_REFUSED * count or any(n for word, n in said.items() if word != "no answer")
        failed |= bad
        print(f"{'FAIL' if bad else 'ok':5}{kind:20}{count} requests: {dict(said)}")

    # The time at which the joint opens is guessed just before the end of the exact motion, under limits that differ and under equal ones.
    beside = 0
    for s in (1, -1):
        for fast, back, most in ((1.0, 1000.0, 1.0), (1000.0, 1000.0, 0.97136)):
            up, down = (fast, back) if s == 1 else (back, fast)
            q = Request(0, State(1e5, s, 0.0), State(1e5 + s, s, 0.0), Limits(up, 1.0, 1.0, -down, -1.0))
            code, r = answer(q)
            found = None if code else follow(q, phases(q, r))
            beside += found is None or abs(found[0][0] - s) > 2.0**-50 or abs(found[0][1] - s) > 2.0**-50 or sum(t for t, _ in phases(q, r)) > most
    failed |= beside > 0
    print(f"{'FAIL' if beside else 'ok':5}{'far from 0':20}4 requests: {beside} not at the target itself")

    # Under limits raised by a hair, as the library asks, a motion of 1.67 s ends within the errors, but not within 3/4 of them. The one to the target itself
    # takes 2.04 s, and it is right too.
    q = Request(0, State(1e5, 0.7423153750721774, 0.0), State(100000.65778786542, 0.045928349821438674, 0.0), Limits(2.0, 1.0, 1.0, 0.0, 0.0))
    r, tries = Motion(), ctypes.c_uint32()
    long = library.fast_raised_plan(ctypes.byref(q), ctypes.byref(r), ctypes.byref(tries)) != 0 or sum(t for t, _ in phases(q, r)) > 1.7
    failed |= long
    print(f"{'FAIL' if long else 'ok':5}{'next to a tie':20}1 request: {'a detour' if long else 'the short way'}")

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
