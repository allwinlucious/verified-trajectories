"""Cases and an exact checker for rattle/unlimited (spec/unlimited-and-zero-limits.md).

    python tests/check_unlimited.py cases [N [SEED]] > build/unlimited.txt
    python tests/check_unlimited.py check CASES RESULTS
    python tests/check_unlimited.py against CASES RESULTS RUCKIG      RUCKIG: the output of oracle/ruckig on CASES

A case is `anyposition p0 pf v0 a0 vf af v a j` or `anyvelocity v0 a0 vf af a j`; `inf` is a limit that is not there.

The least time under the real limits is computed here from the inputs alone, on fractions: a missing limit becomes one
that no motion of up to 7000 s can reach, whatever the program used in its place. So the check does not rest on the
program's argument that its stand-in was large enough. With a zero limit the answer is decided exactly.

Ruckig's results are compared by their duration and by where they end; whether they keep to the limits on the way is not
looked at. The comparison fails if a result of Ruckig that reaches the target contradicts an answer: it is shorter, there is
said to be no motion, or none of up to 7000 s. It also fails if Ruckig reaches the target in fewer than half of the
answered cases, because then it shows too little.
"""
import itertools
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q

from check import replay, rounded_down_tolerances
from common import (
    ETA, INVALID, L_LO, T_HI, TOO_LONG, check_least, compare_position_state_time, pjgeneral_bounds, pjgeneral_nearby, pjgeneral_pace,
    pjgeneral_replay, pjgeneral_within, position_state_tolerances, ramp_side, rows,
)

RANGE, STUCK, OPEN, WITHOUT = "ErrorLimitRange", "ErrorNoMotion", "ErrorUnbounded", "ErrorWithoutJerk"
STILL, STEADY = "still", "steady"
WIDTH = {"anyposition": 9, "anyvelocity": 6}
HIGH = 10 ** 9
INSTEAD = math.nextafter(1e9, 0.0)                         # what a solver gets for a limit that is not there
ROUND = Q(1, 2 ** 50)                                      # more than a returned duration is off the exact one


# --- what is asked for --------------------------------------------------------------------------------------

def legal(limit):
    return limit >= 0                                      # also -0.0 and inf, but no NaN


def usual(limit):
    return L_LO <= limit < HIGH


def allows(limit, x):
    return limit == math.inf or abs(Q(x)) <= Q(limit)


def stand_in(limit):
    return limit if limit < HIGH else INSTEAD


def longer(t):
    """The time at which the program checks its stand-ins, for a returned duration t."""
    return t * (1 + Q(1, 2 ** 9)) + Q(1, 2 ** 20)


def check_steady(numbers, exact):
    t, = numbers
    assert math.isfinite(t) and abs(Q(t) - exact) <= exact / 2 ** 52 + 3 * ETA, "not the time that the line takes"


class Rate:
    """From x0 to x1 and from the rate b to c, with the limit m on the rate and s on its change."""

    def __init__(self, x0, x1, b, c, m, s):
        self.d, self.size = Q(x1) - Q(x0), abs(Q(x0)) + abs(Q(x1))
        self.b, self.c, self.m, self.s = Q(b), Q(c), m, s

    def compare(self, t, limit, d=None):
        """The sign of t - T for the least time T with this limit on the rate."""
        return compare_position_state_time(t, self.d if d is None else d, self.b, self.c, limit, Q(self.s))

    def real_limit(self):
        return (abs(self.b) + abs(self.c) + Q(self.s) * T_HI + 1) if self.m == math.inf else Q(self.m)

    def expected(self):
        """The one answer that is right, in the order of the spec's table: an error, `still`, `steady`, or "ok" for a
        motion of the solver. Whether it is refused for a stand-in is settled by `out_of_range`."""
        if 0 in (self.m, self.s):
            if not (allows(self.m, self.b) and self.b == self.c):
                return STUCK
            if self.d == 0:
                return STILL
            if self.b * self.d <= 0:
                return STUCK
            if not usual(abs(self.b)):
                return RANGE
            return TOO_LONG if self.d / self.b > T_HI else STEADY
        if not (allows(self.m, self.b) and allows(self.m, self.c)):
            return INVALID
        if self.s == math.inf:
            return STILL if self.d == 0 and self.b == self.c else OPEN
        if not (usual(stand_in(self.m)) and usual(self.s)) or max(abs(self.b), abs(self.c)) > stand_in(self.m):
            return RANGE
        return TOO_LONG if self.compare(T_HI, self.real_limit()) < 0 else "ok"

    def ample(self, t):
        """Whether no motion of a time up to t passes the stand-in."""
        return self.m < HIGH or abs(self.b) + abs(self.c) + Q(self.s) * t <= 2 * Q(INSTEAD)

    def out_of_range(self):
        """Whether the check fails for the least time under the stand-in, give or take its rounding."""
        if self.m < HIGH or self.s == 0:
            return False
        c = Q(INSTEAD)
        if self.compare(T_HI, c) < 0:
            return not self.ample(T_HI)
        last = (2 * c - abs(self.b) - abs(self.c)) / Q(self.s)
        return self.compare((last - Q(1, 2 ** 20)) / (1 + Q(1, 2 ** 9)) * (1 - ROUND), c) <= 0

    def check(self, numbers):
        down, r, h, s, stood = numbers
        assert down in (0, 1) and min(r, h, s) >= 0 and all(map(math.isfinite, numbers)), "malformed phases"
        assert stood == stand_in(self.m), "not the limit that stands for this one"
        k = -self.s if down else self.s
        t, d, c, _ = replay(0, self.b, Q(stood), Q(self.s), ((r, k), (h, 0.0), (s, -k)), slack=Q(1, 2 ** 51))
        assert self.ample(longer(t)), "answered although a faster motion could pass the stand-in"
        near_c, near_d = rounded_down_tolerances(self.b, Q(k), (r, h, s))
        assert abs(c - self.c) <= near_c, "misses its target for its size"
        assert self.d != 0 or self.b != self.c or t == 0, "moves although it is there"
        check_least(t, self.d, position_state_tolerances(t, Q(stood))[1], self.size, (self.b, self.c), (d - near_d, d + near_d),
                    lambda probe, e: self.compare(probe, self.real_limit(), e),
                    lambda e: ramp_side(e, self.b, self.c, Q(self.s)), 3 * ETA, Q(1, 2 ** 52))

    def check_line(self, numbers):
        check_steady(numbers, self.d / self.b)


class Jerk:
    """Position control with a jerk limit."""

    def __init__(self, p0, pf, u, b, w, f, v, a, j):
        self.d, self.size = Q(pf) - Q(p0), abs(Q(p0)) + abs(Q(pf))
        self.ends, self.v, self.a, self.j = (u, b, w, f), v, a, j

    def case(self, v, a):
        return self.d, *map(Q, (*self.ends, v, a, self.j))

    def stood(self):
        return self.case(stand_in(self.v), stand_in(self.a))

    def real(self):
        """The case with a missing limit so large that no motion of 7000 s can reach it."""
        u, b, w, f = (abs(Q(x)) for x in self.ends)
        a = b + f + Q(self.j) * T_HI + 1 if self.a == math.inf else Q(self.a)
        v = u + w + (b + f + Q(self.j) * T_HI) * T_HI + 1 if self.v == math.inf else Q(self.v)
        return self.case(v, a)

    def settled(self, v):
        """Whether the speeds from and to which the accelerations of the ends are removed are within v."""
        u, b, w, f = map(Q, self.ends)
        return max(abs(u + b * abs(b) / (2 * Q(self.j))), abs(w - f * abs(f) / (2 * Q(self.j)))) <= Q(v)

    def line(self):
        """The time in which the joint gets there with a constant acceleration, or None."""
        u, b, w, _ = map(Q, self.ends)
        if b == 0:
            return self.d / u if u == w and u * self.d > 0 else None
        t = (w - u) / b
        return t if t > 0 and u * t + b * t * t / 2 == self.d else None

    def expected(self):
        u, b, w, f = self.ends
        inside = allows(self.v, u) and allows(self.v, w) and allows(self.a, b) and allows(self.a, f)
        if 0 in (self.v, self.a, self.j):
            if not inside or b != f:
                return STUCK
            if self.d == 0 and u == w:
                return STILL
            if self.v == 0 or self.line() is None:
                return STUCK
            if not usual(abs(b or u)):
                return RANGE
            return TOO_LONG if self.line() > T_HI else STEADY
        if not inside or self.v < math.inf and not self.settled(self.v):
            return INVALID
        v, a = stand_in(self.v), stand_in(self.a)
        if not all(map(usual, (v, a, self.j))) or max(abs(u), abs(w)) > v or max(abs(b), abs(f)) > a or not self.settled(v):
            return RANGE
        return TOO_LONG if pjgeneral_bounds(self.real())[0] > T_HI else "ok"

    def enough(self, t):
        """Whether no motion of a time up to t passes a stand-in."""
        u, b, w, f = (abs(Q(x)) for x in self.ends)
        c, j = Q(INSTEAD), Q(self.j)
        swing = b + f + j * t
        if not (self.a < HIGH or swing <= 2 * c or self.v < math.inf and b * b + f * f + 4 * Q(self.v) * j <= 2 * c * c):
            return False
        return self.v < HIGH or u + w + min(swing / 2, Q(stand_in(self.a))) * t <= 2 * c

    def out_of_range(self):
        if self.v < HIGH and self.a < HIGH or 0 in (self.v, self.a, self.j):
            return False
        low, high = pjgeneral_bounds(self.stood())
        return not self.enough(T_HI if low > T_HI else longer(high * (1 + ROUND)))

    def check(self, numbers):
        assert all(map(math.isfinite, numbers)) and len(numbers) == 8, "malformed row"
        *row, v, a = numbers
        assert (v, a) == (stand_in(self.v), stand_in(self.a)), "not the limits that stand for these"
        case, real = self.stood(), self.real()
        t, *_, miss = pjgeneral_replay(case, row)
        assert self.enough(longer(t)), "answered although a faster motion could pass a stand-in"
        bounds = pjgeneral_bounds(real)
        if bounds[0] <= T_HI and pjgeneral_within(real, t, bounds):
            assert miss <= pjgeneral_pace(case, row, t)[1], "misses its target for its size"
        else:                                              # next to a jump of the least time
            pjgeneral_nearby(case, t, row, self.size)
            pjgeneral_nearby(real, t, row, self.size)

    def check_line(self, numbers):
        check_steady(numbers, self.line())


def problem(kind, x):
    """The error of an input that asks for nothing, or the motion that is asked for."""
    if kind == "anyvelocity":
        u, b, w, f, a, j = x
        if not (all(map(math.isfinite, x[:4])) and legal(a) and legal(j)):
            return INVALID
        return WITHOUT if j == math.inf else Rate(u, w, b, f, a, j)
    p0, pf, u, b, w, f, v, a, j = x
    ends = (p0, pf, u, w, f) if j == math.inf else x[:6]   # without a jerk limit the acceleration may jump
    if not (all(map(math.isfinite, ends)) and all(map(legal, (v, a, j)))):
        return INVALID
    if j == math.inf:
        return Rate(p0, pf, u, w, v, a) if f == 0 else INVALID
    return Jerk(p0, pf, u, b, w, f, v, a, j)


def check_line(kind, x, tokens):
    status, *rest = tokens
    asked = problem(kind, x)
    if isinstance(asked, str):
        assert status == asked and not rest, f"{status}: expected {asked}"
        return status
    right = asked.expected()
    if status == "ok" and rest[:1] in ([STILL], [STEADY]):
        status, *rest = rest
    if status == RANGE and right in ("ok", TOO_LONG):
        assert not rest and asked.out_of_range(), f"refused for its range, but the answer is {right}"
        return f"{RANGE} (a limit that is not there)"
    assert status == right, f"{status}: expected {right}"
    if status == "ok":
        assert rest[0] == ("jerk" if isinstance(asked, Jerk) else "rate"), "not the row of this kind"
        asked.check(list(map(float, rest[1:])))
    elif status == STEADY:
        asked.check_line(list(map(float, rest)))
    else:
        assert not rest, "malformed answer"
        if status == TOO_LONG:
            assert not asked.out_of_range(), "too long, although a faster motion could pass a stand-in"
    return status


# --- cases ----------------------------------------------------------------------------------------------

def cases(n=4000, seed=1):
    """(kind, numbers): every combination of limits, small moves next to large ones, long cruises, ends past the
    stand-in, and moves on both sides of where a missing limit is refused."""
    rng = random.Random(seed)
    inf, nan = math.inf, math.nan
    out = []
    kinds = (0.0, -0.0, 5e-324, math.nextafter(1e-6, 0), 1e-6, 1.0, INSTEAD, 1e9, 1e300, inf, nan, -1.0, -inf)
    ends = ((0.0, 0.0, 0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0, 0.0), (1.0, 0.5, 0.0, 0.5, 0.0), (-1.0, 0.5, 0.0, 0.5, 0.0), (2.0, 0.0, 1.0, 2.0, 1.0),
            (0.0, 0.0, 0.0, 0.0, 0.5))
    for d, u, b, w, f in ends:                             # each special limit in each place, beside every kind of the others
        for x in kinds:
            for i in range(3):
                for rest in itertools.product((1.0, inf, 0.0), repeat=2):
                    limits = [*rest[:i], x, *rest[i:]]
                    out.append(("anyposition", (0.0, d, u, b, w, f, *limits)))
                if i < 2:
                    for other in (1.0, inf, 0.0):
                        out.append(("anyvelocity", (0.0, u, d, w, *((x, other) if i == 0 else (other, x)))))
    big = 9.9e8
    for d in (0.0, 5e-324, 1e-300, 1e-12, 1e-5, 1.0, 1e9, 1e12, 1e17, 1e300):
        for limits in ((inf, inf, big), (inf, big, big), (big, inf, big), (inf, big, inf), (big, big, inf), (inf, inf, 1.0), (1.0, inf, 1.0),
                       (1.0, inf, big), (1e-6, big, inf), (inf, 1.0, inf), (1e9, 1e9, 1.0), (inf, 1e-6, 1e-6)):
            out.append(("anyposition", (0.0, d, 0.0, 0.0, 0.0, 0.0, *limits)))
        for limits in ((inf, big), (inf, 1.0), (big, big), (1e300, 1e-6), (inf, 1e-6)):
            out.append(("anyvelocity", (0.0, 0.0, d, 0.0, *limits)))
    out += [("anyposition", x) for x in (
        (nan, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, inf), (0.0, 1.0, 0.0, nan, 0.0, 0.0, 1.0, 1.0, inf), (0.0, inf, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0),
        (0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, inf), (0.0, 1.0, 0.0, 0.0, 0.0, -0.0, 1.0, 1.0, inf),
        (0.0, 1.0, 2e9, 0.0, 0.0, 0.0, inf, 1.0, inf), (0.0, 1.0, 0.0, 2e9, 0.0, 0.0, inf, inf, 1.0), (0.0, 1.0, 2e9, 0.0, 0.0, 0.0, inf, 1.0, 1.0),
        (0.0, 1.0, 0.0, 1e8, 0.0, 0.0, inf, inf, 1.0), (0.0, 1.0, 0.9, 0.9, 0.0, 0.0, 1.0, inf, 1.0), (0.0, 1.0, 1.5, 0.0, 0.0, 0.0, 1.0, inf, 1.0),
        # Cruises whose speed limit keeps the acceleration small, up to and past 7000 s, and speed limits where that ends.
        (0.0, 5.0, 0.0, 0.0, 0.0, 0.0, 1.0, inf, 5e8), (0.0, 250.0, 0.0, 0.0, 0.0, 0.0, 10.0, inf, 1e8), (0.0, 2500.0, 0.0, 0.0, 0.0, 0.0, 1.0, inf, 1e6),
        (0.0, 1e4, 0.0, 0.0, 0.0, 0.0, 1.0, inf, 1e6), (0.0, -2500.0, -0.5, 0.0, 0.5, 9.0, 1.0, 1e9, 1e6),
        *((0.0, 1e10, 0.0, 0.0, 0.0, 0.0, v, inf, 9e8) for v in (5.5e8, 5.6e8, 9e8, 1e9, 2e9)),
        # Settled speeds past a speed limit that is there, however large it is, and past the stand-in.
        (0.0, 0.0, 0.0, 2e9, 0.0, 0.0, 1.0, inf, 1.0), (0.0, 0.0, 0.0, 0.0, 0.0, -2e9, 1.0, inf, 1.0), (0.0, 1.0, 0.0, 1e6, 0.0, 0.0, 1e9, 1e9, 1.0),
        (0.0, 1.0, 0.0, 1e6, 0.0, 0.0, 1e300, 1e9, 1.0), (0.0, 1.0, 0.0, 1e6, 0.0, 0.0, inf, 1e9, 1.0), (0.0, 1.0, 0.9, 0.9, 0.0, 0.0, 1.0, 1.0, 1e-7),
        # Steady motions: at the ends of the range, past 7000 s, and too slow or too fast for the solver.
        *((p, q, u, 0.0, u, 0.0, inf, 0.0, j) for j in (0.0, 1.0, inf, 1e300) for p, q, u in (
            (0.0, 3.0, 2.0), (1.0, -3.0, -1.7), (0.0, 7000.0, 1.0), (0.0, 7000.000000000001, 1.0), (0.0, 1.0, 1e-6), (0.0, 1.0, 9e-7), (0.0, 1.0, INSTEAD),
            (0.0, 1.0, 1e9), (0.0, 5e-324, 1.0), (1e300, -1e300, -1.0), (0.1, 0.3, 0.7))),
        # On the line that a constant acceleration follows, and next to it.
        (0.0, 1.5, 1.0, 1.0, 2.0, 1.0, inf, inf, 0.0), (0.0, 1.5, 2.0, 1.0, 1.0, 1.0, inf, inf, 0.0), (0.0, 0.0, -1.0, 1.0, 1.0, 1.0, 5.0, 5.0, 0.0),
        (0.0, math.nextafter(1.5, 2), 1.0, 1.0, 2.0, 1.0, inf, inf, 0.0), (0.0, 1.5, 1.0, 1.0, 2.0, 1.0, 1.5, 5.0, 0.0),
        (0.0, 5e-324, 5e-324, 0.0, 5e-324, 0.0, 1.0, 0.0, 1.0), (0.0, -5e-324, 5e-324, 0.0, 5e-324, 0.0, 1.0, 0.0, 1.0),
        (0.0, 0.0, 0.0, 0.5, 0.0, -0.5, 0.0, 1.0, 1.0), (0.0, 0.0, 0.0, 0.5, 0.0, 0.5, 0.0, 1.0, 1.0), (1e300, -1e300, 0.0, 0.0, 0.0, 0.0, 0.0, inf, inf))]
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    sided = lambda x: rng.choice((1, -1)) * x
    out = list({repr(case): case for case in out}.values())
    while len(out) < n:
        missing = lambda x: rng.choice((x, x, inf, inf, inf, 1e9, 1e200))
        family = rng.choice(("ordinary", "ordinary", "wide", "small", "edge", "long", "zero", "cruise"))
        lo, hi = {"wide": (-6, 8.9), "small": (7, 8.99)}.get(family, (-1, 2))
        v, a, j = log(lo, hi), log(lo, hi), log(lo, hi)
        velocity, trapezoid = rng.random() < 0.3, rng.random() < 0.4
        if velocity:                                       # the acceleration is the rate
            v, a, j = a, j, inf
        rate, step = v, (a if velocity or trapezoid else j)
        if family == "small":
            t = log(-12, -4)
        elif family == "long":
            t = log(2, 4.2)
        elif family == "edge":                             # where the stand-in begins to be too small
            t = (2e9 / step if velocity or trapezoid else math.sqrt(4e9 / step)) * (1 + sided(log(-7, 1)) / 10)
        else:
            t = log(-3, 3)
        t = abs(t)
        d = sided(step * t * t if velocity or trapezoid else step * t ** 3 / 32)
        moving = rng.random() < 0.6
        top = min(rate, step * t)
        u, w = (rng.uniform(-top, top) if moving else 0.0 for _ in range(2))
        if velocity:
            limits = [missing(v), a]
            if family == "zero":
                limits[rng.randrange(2)] = 0.0
                w = rng.choice((u, w))
            start = sided(log(-3, 3)) if rng.random() < 0.5 else 0.0
            out.append(("anyvelocity", (start, u, start + d, w, *limits)))
            continue
        b = f = 0.0
        if trapezoid:
            limits = [missing(v), a, inf]
        else:
            if moving:
                turn = min(a, step * t)
                b, f = rng.uniform(-turn, turn), rng.choice((0.0, rng.uniform(-turn, turn)))
                u, w = u - b * abs(b) / (2 * j), w + f * abs(f) / (2 * j)
            limits = [missing(v), missing(a), j]
        if family == "zero":
            limits[rng.randrange(2 if trapezoid else 3)] = 0.0
            w, f = rng.choice(((w, f), (u, b)))
        if family == "cruise" and not trapezoid:           # a speed limit, and no or a large one on the acceleration
            j, a = log(3, 8.9), rng.choice((inf, 1e9, 1e12))
            b, f = (rng.uniform(-1, 1) * math.sqrt(v * j / 4) for _ in range(2))
            u, w, limits = rng.uniform(-v, v) / 4, rng.uniform(-v, v) / 4, [v, a, j]
            d = sided(v * log(0, 4))
        if family == "zero" and rng.random() < 0.5:        # a steady motion
            u, b, start = sided(log(-7, 3)), 0.0, 0.0
            w, f, limits = u, 0.0, [inf, 0.0, rng.choice((0.0, 1.0, inf))]
            d = u * log(-3, 5)
        start = sided(log(-3, 3)) if rng.random() < 0.5 else 0.0
        out.append(("anyposition", (start, start + d, u, b, w, f, *limits)))
    return out


# --- files ----------------------------------------------------------------------------------------------

def read_cases(path):
    out = {}
    for _, (case_id, kind, *numbers) in rows(path, skip_input_comments=True):
        assert case_id not in out and len(numbers) == WIDTH[kind], "bad case"
        out[case_id] = kind, tuple(map(float, numbers))
    return out


def verdict(job):
    """(status, None) for a right answer, (None, why) for a wrong one."""
    case_id, case, tokens = job
    try:
        assert case is not None, "unknown or repeated case"
        return f"{case[0]} {check_line(*case, tokens)}", None
    except (AssertionError, ValueError, IndexError) as error:
        return None, f"{case_id}: {error}"


def check(case_path, result_path):
    expected = read_cases(case_path)
    left, jobs = dict(expected), []
    for _, (case_id, *tokens) in rows(result_path):
        jobs.append((case_id, left.pop(case_id, None), tokens))
    with multiprocessing.Pool(min(4, os.cpu_count() or 1)) as pool:
        verdicts = pool.map(verdict, jobs, chunksize=8)
    failures = [why for _, why in verdicts if why] + [f"{case_id}: no result" for case_id in left]
    for status, count in sorted(Counter(good for good, _ in verdicts if good).items()):
        print(f"{status:56} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(expected) and not failures


# --- against Ruckig ---------------------------------------------------------------------------------------

def length(answer, kind, x):
    """The duration of an answer, or None for an error."""
    if answer == ["ok", STILL]:
        return Q(0)
    if answer[0] != "ok":
        return None
    numbers = list(map(Q, map(float, answer[2:])))
    if answer[1] == STEADY:
        return numbers[0]
    if answer[1] == "rate":
        return sum(numbers[1:4])
    sign, p, z, h, k, c = numbers[:6]
    return ((p - sign * Q(x[3])) + h + (p + z) + c + k + (z + sign * Q(x[5]))) / Q(x[8])


def off(x, start, end, size):
    """Whether x misses the end by more than 1e-9 of the motion and eight rounding steps of the numbers themselves."""
    return abs(x - end) > size / 10 ** 9 + max(abs(start), abs(end)) / 2 ** 50


COMPARED = "the same duration to 1e-9", "shorter here", "shorter from Ruckig"


def versus(kind, x, answer, code, duration, *ends):
    """(what one result of Ruckig is next to the answer here, whether that needs a look)."""
    limits = {"anyposition": "v a j", "anyvelocity": "a j"}[kind].split()
    group = " ".join(f"{name}={'0' if l == 0 else 'inf' if l == math.inf else 'large' if l >= HIGH else 'usual'}"
                     for name, l in zip(limits, x[-len(limits):]))
    here = length(answer, kind, x)
    said = answer[0] if here is None else "answered"
    if int(code) < 0:
        return f"{group}: {said} here, Ruckig: error {code}", False
    theirs, reached = float(duration), list(map(float, ends))
    if not all(map(math.isfinite, (theirs, *reached))):
        return f"{group}: {said} here, Ruckig: a result that is not finite", False
    p, v, a = map(Q, reached)
    if kind == "anyposition":
        p0, pf, u, b, w, f = map(Q, x[:6])
        cover = max(abs(u), abs(w), abs(pf - p0) / Q(theirs) if theirs else 0)
        miss = off(p, p0, pf, abs(pf - p0)) or off(v, u, w, cover) or theirs == 0 and (p != pf or v != w)
    else:
        u, b, w, f = map(Q, x[:4])
        cover = abs(w - u)
        miss = off(v, u, w, cover) or theirs == 0 and v != w
    if x[-1] < math.inf:                                   # else the acceleration jumps at the end too
        size = max(abs(b), abs(f), cover / Q(theirs) if theirs else 0)
        miss = miss or off(a, b, f, size) or theirs == 0 and a != f
    if miss:
        return f"{group}: {said} here, Ruckig misses the target by more than 1e-9 of the motion", False
    if said == TOO_LONG:
        within = Q(theirs) <= T_HI * (1 - Q(1, 10 ** 9))
        return f"{group}: {said} here, Ruckig: a duration{' of at most 7000 s' if within else ''}", within
    if said == STUCK:
        # The motion with a zero limit is decided without rounding, so an end next to the target contradicts it only if
        # the target can be reached; one that is on the line only by Ruckig's rounding cannot.
        if (p, v, a) == (pf, w, f) if kind == "anyposition" else (v, a) == (w, f):
            return f"{group}: {said} here, Ruckig: exactly at the target", True
        possible = problem(kind, x).expected() != STUCK
        return f"{group}: {said} here, Ruckig: a duration to {'the target' if possible else 'an end next to the target'}", possible
    if here is None:
        return f"{group}: {said} here, Ruckig: a duration", False
    if abs(here - Q(theirs)) <= Q(1, 10 ** 9) * max(here, Q(theirs)):
        return f"{group}: {COMPARED[0]}", False
    if here < theirs:
        return f"{group}: {COMPARED[1]}", False
    return f"{group}: {COMPARED[2]}", True


def against(case_path, result_path, ruckig_path):
    answers = {case_id: tokens for _, (case_id, *tokens) in rows(result_path)}
    ruckig = {case_id: tokens for _, (case_id, *tokens) in rows(ruckig_path)}
    tally, look, answered, compared = Counter(), [], 0, 0
    for case_id, (kind, x) in read_cases(case_path).items():
        if isinstance(problem(kind, x), str):
            continue
        assert case_id in answers and case_id in ruckig, f"{case_id}: a result is missing"
        what, odd = versus(kind, x, answers[case_id], *ruckig[case_id])
        tally[kind, what] += 1
        if answers[case_id][0] == "ok":
            answered += 1
            compared += what.endswith(COMPARED)
        if odd:
            look.append(f"{case_id}: {what}: {' '.join(answers[case_id])} against {' '.join(ruckig[case_id])}")
    for (kind, what), count in sorted(tally.items()):
        print(f"{kind:12} {count:6} {what}")
    print(f"{len(look)} to look at")
    print("\n".join(look[:20]))
    print(f"Ruckig reaches the target in {compared} of {answered} answered cases")
    return 0 < answered <= 2 * compared and not look


if __name__ == "__main__":
    if not __debug__:
        sys.exit("check_unlimited.py decides with assert: run it without -O")
    if sys.argv[1:2] == ["cases"]:
        for index, (kind, x) in enumerate(cases(*map(int, sys.argv[2:4]))):
            print(f"u{index} {kind} {' '.join(map(repr, x))}")
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    elif len(sys.argv) == 5 and sys.argv[1] == "against":
        sys.exit(0 if against(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
