"""Cases and an exact checker for rattle/unlimited (spec/unlimited-and-zero-limits.md).

    python tests/check_unlimited.py cases [N [SEED]] > build/unlimited.txt
    python tests/check_unlimited.py check CASES RESULTS
    python tests/check_unlimited.py against CASES RESULTS RUCKIG      RUCKIG: the output of oracle/ruckig on CASES

A case is `anyposition p0 pf v0 a0 vf af v a j` or `anyvelocity v0 a0 vf af a j`; `inf` is a limit that is not there.

The least time under the real limits is computed here from the inputs alone, on fractions: a missing limit becomes one
that no motion of up to 7000 s can reach, whatever the program used in its place. So the check does not rest on the
program's argument that its stand-in was large enough. With a zero limit the answer is decided exactly.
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
    ETA, INVALID, L_LO, T_HI, TOO_LONG, check_optimal, compare_position_state_time, pjgeneral_bounds, pjgeneral_pace, pjgeneral_replay, rows,
)

RANGE, STUCK, SOLVER, OPEN, WITHOUT = (
    "ErrorLimitRange", "ErrorNoMotion", "ErrorNeedsSolver", "ErrorUnbounded", "ErrorWithoutJerk")
STILL = "still"
WIDTH = {"anyposition": 9, "anyvelocity": 6}
HIGH = 10 ** 9
INSTEAD = math.nextafter(1e9, 0.0)                         # what a solver gets for a limit that is not there
NEAR = Q(1, 2 ** 18)                                       # LimitRange may round the time of the check up by this much


# --- what is asked for --------------------------------------------------------------------------------------

def legal(limit):
    return limit >= 0                                      # also -0.0 and inf, but no NaN


def usual(limit):
    return L_LO <= limit < HIGH


def allows(limit, x):
    return limit == math.inf or abs(Q(x)) <= Q(limit)


def stand_in(limit):
    return limit if limit < HIGH else INSTEAD


class Rate:
    """The way d from the rate b to c, with the limit m on the rate and s on its change."""

    def __init__(self, d, b, c, m, s):
        self.d, self.b, self.c, self.m, self.s = d, Q(b), Q(c), m, s

    def compare(self, t, limit):
        """The sign of t - T for the least time T with this limit on the rate."""
        return compare_position_state_time(t, self.d, self.b, self.c, limit, Q(self.s))

    def real_limit(self):
        return (abs(self.b) + abs(self.c) + Q(self.s) * T_HI + 1) if self.m == math.inf else Q(self.m)

    def expected(self):
        """The one answer that is right, "ok" for a motion that takes time; RANGE is settled by `out_of_range`."""
        if 0 in (self.m, self.s):
            if not (allows(self.m, self.b) and self.b == self.c):
                return STUCK
            if self.d == 0:
                return STILL
            return SOLVER if self.b * self.d > 0 else STUCK
        if not (allows(self.m, self.b) and allows(self.m, self.c)):
            return INVALID
        if self.s == math.inf:
            return STILL if self.d == 0 and self.b == self.c else OPEN
        if min(self.m, self.s) < L_LO or self.s >= HIGH:
            return RANGE
        return TOO_LONG if self.compare(T_HI, self.real_limit()) < 0 else "ok"

    def out_of_range(self):
        """Whether the stand-in may be too small: a motion that takes the least time under it could need more."""
        if self.m < HIGH:
            return False
        c = Q(INSTEAD)
        if max(abs(self.b), abs(self.c)) > c:
            return True
        # The time up to which no motion passes the stand-in.
        safe = min((2 * c - abs(self.b) - abs(self.c)) / Q(self.s), T_HI * (1 + NEAR))
        return self.compare(safe * (1 - NEAR) - NEAR, c) <= 0

    def check(self, numbers):
        down, r, h, s, stood = numbers
        assert down in (0, 1) and min(r, h, s) >= 0 and all(map(math.isfinite, numbers)), "malformed phases"
        assert stood == stand_in(self.m), "not the limit that stands for this one"
        k = -self.s if down else self.s
        t, d, c, _ = replay(0, self.b, Q(stood), Q(self.s), ((r, k), (h, 0.0), (s, -k)), slack=Q(1, 2 ** 51))
        near_c, near_d = rounded_down_tolerances(self.b, Q(k), (r, h, s))
        assert abs(c - self.c) <= near_c and abs(d - self.d) <= near_d, "misses its target for its size"
        assert self.d != 0 or self.b != self.c or t == 0, "moves although it is there"
        check_optimal(t, lambda probe: self.compare(probe, self.real_limit()), 3 * ETA, Q(1, 2 ** 52))


class Jerk:
    """Position control with a jerk limit."""

    def __init__(self, d, u, b, w, f, v, a, j):
        self.d, self.ends, self.v, self.a, self.j = d, (u, b, w, f), v, a, j

    def bounds(self, v, a):
        return pjgeneral_bounds((self.d, *map(Q, (*self.ends, v, a, self.j))))

    def real(self):
        """Fractions around the least time, above 7000 s for one that is longer."""
        u, b, w, f = (abs(Q(x)) for x in self.ends)
        a = b + f + Q(self.j) * T_HI + 1 if self.a == math.inf else Q(self.a)
        v = u + w + (b + f + Q(self.j) * T_HI) * T_HI + 1 if self.v == math.inf else Q(self.v)
        return self.bounds(v, a)

    def settled(self, v):
        """Whether the speeds from and to which the accelerations of the ends are removed are within v."""
        u, b, w, f = map(Q, self.ends)
        return max(abs(u + b * abs(b) / (2 * Q(self.j))), abs(w - f * abs(f) / (2 * Q(self.j)))) <= Q(v)

    def expected(self):
        u, b, w, f = self.ends
        inside = allows(self.v, u) and allows(self.v, w) and allows(self.a, b) and allows(self.a, f)
        there = self.d == 0 and u == w and b == f
        if 0 in (self.v, self.a, self.j):
            if not inside or b != f:
                return STUCK
            if there:
                return STILL
            if self.v == 0:
                return STUCK
            u, b, w = Q(u), Q(b), Q(w)
            if b == 0:
                return SOLVER if u == w and u * self.d > 0 else STUCK
            t = (w - u) / b
            return SOLVER if t > 0 and u * t + b * t * t / 2 == self.d else STUCK
        if not inside:
            return INVALID
        if min(self.v, self.a, self.j) < L_LO or self.j >= HIGH:
            return RANGE
        if self.v < HIGH and not self.settled(self.v):
            return INVALID
        return TOO_LONG if self.real()[0] > T_HI else "ok"

    def out_of_range(self):
        c, j = Q(INSTEAD), Q(self.j)
        if self.v < HIGH and self.a < HIGH:
            return False
        u, b, w, f = (abs(Q(x)) for x in self.ends)
        if self.a >= HIGH and max(b, f) > c or self.v >= HIGH and not (max(u, w) <= c and self.settled(INSTEAD)):
            return True
        t = min(self.bounds(Q(stand_in(self.v)), Q(stand_in(self.a)))[1], Q(T_HI)) * (1 + NEAR) + NEAR
        most = (b + f + j * t) / 2
        return self.a >= HIGH and most > c or self.v >= HIGH and (u + w + min(most, Q(stand_in(self.a))) * t) / 2 > c

    def check(self, numbers):
        assert all(map(math.isfinite, numbers)) and len(numbers) == 8, "malformed row"
        *row, v, a = numbers
        assert (v, a) == (stand_in(self.v), stand_in(self.a)), "not the limits that stand for these"
        case = (self.d, *self.ends, v, a, self.j)
        t = pjgeneral_replay(case, row)[0]
        pjgeneral_replay(case, row, pjgeneral_pace(case, row))
        low, high = self.real()
        eta = ETA / Q(self.j)
        assert t - low <= low / 2 ** 52 + eta and high - t <= high / 2 ** 52 + eta, "not the least time under the real limits"


def problem(kind, x):
    """The error of an input that asks for nothing, or the motion that is asked for."""
    if kind == "anyvelocity":
        u, b, w, f, a, j = x
        if j == math.inf:
            return WITHOUT
        if not (all(map(math.isfinite, x[:4])) and legal(a) and legal(j)):
            return INVALID
        return Rate(Q(w) - Q(u), b, f, a, j)
    p0, pf, u, b, w, f, v, a, j = x
    ends = (p0, pf, u, w, f) if j == math.inf else x[:6]   # without a jerk limit the acceleration may jump
    if not (all(map(math.isfinite, ends)) and all(map(legal, (v, a, j)))):
        return INVALID
    if j == math.inf:
        return Rate(Q(pf) - Q(p0), u, w, v, a) if f == 0 else INVALID
    return Jerk(Q(pf) - Q(p0), u, b, w, f, v, a, j)


def check_line(kind, x, tokens):
    status, *rest = tokens
    asked = problem(kind, x)
    if isinstance(asked, str):
        assert status == asked and not rest, f"{status}: expected {asked}"
        return status
    right = asked.expected()
    if status == "ok" and rest == [STILL]:
        status, rest = STILL, []
    if status == RANGE and right in ("ok", TOO_LONG):
        assert not rest and asked.out_of_range(), f"refused for its range, but the answer is {right}"
        return f"{RANGE} (a limit that is not there)"
    assert status == right, f"{status}: expected {right}"
    if status != "ok":
        assert not rest, "malformed answer"
        return status
    assert rest[0] == ("jerk" if isinstance(asked, Jerk) else "rate"), "not the row of this kind"
    asked.check(list(map(float, rest[1:])))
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
        family = rng.choice(("ordinary", "ordinary", "wide", "small", "edge", "long", "zero"))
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
    if answer[1] == "rate":
        return sum(numbers[1:4])
    sign, p, z, h, k, c = numbers[:6]
    return ((p - sign * Q(x[3])) + h + (p + z) + c + k + (z + sign * Q(x[5]))) / Q(x[8])


def off(x, start, end, size):
    """Whether x misses the end by more than 1e-9 of the motion and eight rounding steps of the numbers themselves."""
    return abs(x - end) > size / 10 ** 9 + max(abs(start), abs(end)) / 2 ** 50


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
        p0, pf, u, _, w, f = map(Q, x[:6])
        cover = max(abs(u), abs(w), abs(pf - p0) / Q(theirs) if theirs else 0)
        miss = off(p, p0, pf, abs(pf - p0)) or off(v, u, w, cover) or theirs == 0 and (p != pf or v != w)
    else:
        u, _, w, f = map(Q, x[:4])
        miss = off(v, u, w, abs(w - u))
    if miss:
        return f"{group}: {said} here, Ruckig misses the target by more than 1e-9 of the motion", False
    if here is None:
        return f"{group}: {said} here, Ruckig: a duration", False
    if abs(here - Q(theirs)) <= Q(1, 10 ** 9) * max(here, Q(theirs)):
        return f"{group}: the same duration to 1e-9", False
    if here < theirs:
        return f"{group}: shorter here", False
    return f"{group}: shorter from Ruckig", True


def against(case_path, result_path, ruckig_path):
    answers = {case_id: tokens for _, (case_id, *tokens) in rows(result_path)}
    ruckig = {case_id: tokens for _, (case_id, *tokens) in rows(ruckig_path)}
    tally, look = Counter(), []
    for case_id, (kind, x) in read_cases(case_path).items():
        if isinstance(problem(kind, x), str):
            continue
        assert case_id in answers and case_id in ruckig, f"{case_id}: a result is missing"
        what, odd = versus(kind, x, answers[case_id], *ruckig[case_id])
        tally[kind, what] += 1
        if odd:
            look.append(f"{case_id}: {what}: {' '.join(answers[case_id])} against {' '.join(ruckig[case_id])}")
    for (kind, what), count in sorted(tally.items()):
        print(f"{kind:12} {count:6} {what}")
    print(f"{len(look)} to look at")
    print("\n".join(look[:20]))
    return bool(tally) and not look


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
