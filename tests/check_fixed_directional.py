"""The exact checker of `fixeddirectional`: one joint in exactly a given duration, with limits per direction.

    python tests/check_fixed_directional.py cases [N [SEED]] > build/fixed_directional.txt
    python tests/check_fixed_directional.py narrow CASES > build/fixed_narrow.txt
    python tests/check_fixed_directional.py check CASES RESULTS NARROW_RESULTS
    python tests/check_fixed_directional.py widen CASES RESULTS > build/fixed_wide.txt
    python tests/check_fixed_directional.py narrow build/fixed_wide.txt > build/fixed_wide_narrow.txt
    python tests/check_fixed_directional.py widened CASES RESULTS WIDE_CASES WIDE_RESULTS WIDE_NARROW_RESULTS
    python tests/check_fixed_directional.py equal FIXED_CASES > build/fixed_equal.txt
    python tests/check_fixed_directional.py rationals CASES > build/fixed_rationals.txt
    python tests/check_fixed_directional.py table CASES LEAN_ROWS
    python tests/check_fixed_directional.py ruckig CASES > build/fixed_directional_moves.txt
    python tests/check_fixed_directional.py against CASES RESULTS RUCKIG

`check` holds each answer of rattle/fixed_duration_general to spec/fixed-duration-general.md, "One joint with
different limits in each direction". With equal limits the answer is checked as a `fixedgeneral` answer, by
check_fixed_duration_general.py. With different limits:

* `ok P m low high`: `P` is the cap on the acceleration limits that the move needs, the larger limit halved a whole
  number of times, and the lowered pair is `[max(a_min, -P), min(a_max, P)]`. The rule must not refuse that pair,
  and it must refuse the pair under `P/2`, unless `P` is below 2^-399 or an end acceleration is outside that pair.
  The two rows of binary64 numbers are read as the spec reads a
  row and driven phase by phase with exact fractions: no length below 0, the lengths add up to the duration, the
  acceleration within the two lowered limits and the speed within its two limits and their allowances at every
  instant, turning points included, the end acceleration exact, the end speed and the end of the mix within the
  allowances of the lowered pair. Or the answer is, byte for
  byte, what the program says of the request with the limits narrowed to equal ones (`narrow` writes these
  requests), and it is checked as that. Where the rule refuses, it has to be the latter; where the rule does not
  refuse, an answer that does not pass as rows fails `check`: the contract allows the answer of the narrowed limits
  there, and the spec says that it is given only where no rows are found, which no request of the tests is to
  meet. Rows under a cap below both limits can be the same bytes as that answer, and pass as rows.
* `ErrorImpossible`: the rule of the spec refuses, and the program has no motion for the narrowed limits. The rule
  is decided here from the two extreme rows of the spec's table, built with their square roots and driven exactly:
  no motion joins the states, or the target is more than half the allowance beyond a row. Nothing is rounded: a
  number is a sum of rationals times square roots, and its sign is decided by squaring.
* `ErrorUndecided` fails the check: the spec allows it, and says that no request of the tests gets it.

From rest to rest the allowance is also held to its share of the move, which follows from the refusal under half
the cap: with `c` the least of `P/2`, the smaller acceleration limit and `J T / 4`, and `v` the speed limit in the
direction of the move, the move has to be longer than `min(c T^2 / 8, v T / 2)`, so twice the allowance is less than
`2^-42 min(min(P, J T) T+^2, V T+) / min(c T^2 / 8, v T / 2)` of it. That is at most 2^-34, the bound for one limit,
unless the target is near the furthest motion and the limits of the two directions are far apart. Nothing is said where the cap is below
2^-399 or the duration below 2^-1022 (1 + 1/J). Each of the three is counted.

What this does not show by itself is that no other motion of the duration goes further than a row: that is the
theorem `result_iff` of lean/Trajectories/DirectionalExact.lean. Two comparisons do not use the table. `check` takes
the least time of the request from the reference of check_position_jerk_directional.py, which solves for the
profiles that end on the target, and requires that no rows are given for a duration clearly below it. `against`
asks Ruckig for the same move with the duration as its minimum duration: Ruckig keeps the duration where a motion of
that duration exists and takes a longer one where none does.

`widen` writes each request that got a motion again with one limit one binary64 number wider, for each of the four
limits, and `widened` requires that none of them is refused where the spec says so: from equal limits always, from
different limits when the answer was not one of narrowed limits. The other refusals are counted.

`equal` writes the requests of check_fixed_duration_general.py as `fixeddirectional` requests with the same limit in
both directions: the program has to answer them with the same bytes. `rationals` and `table` run the decision table
of lean/Trajectories/DirectionalTable.lean itself on the cases (lean/scripts/DirectionalRows.lean) and compare its
row numbers with this checker's.
"""
from collections import Counter
from decimal import localcontext
from fractions import Fraction as Q
from functools import total_ordering
import math
import os
import random
import sys

import check_fixed_duration_general as symmetric
import parallel
from check_position_jerk_directional import PRECISION, REFERENCE_ERROR, as_decimal, least_time, mirror, moderate, valid
from common import INVALID, rows
from phases import integrate

EMPTY = frozenset()
IMPOSSIBLE = symmetric.IMPOSSIBLE
UNDECIDED = "ErrorUndecided"
SLACK, TINY = symmetric.SLACK, symmetric.TINY
KIND = "fixeddirectional"
# What `check` has to have seen: each row number in each direction, both refusals and an answer for equal limits.
REQUIRED = [f"{way} {number}" for way in ("low", "high") for number in range(1, 7)] + [
    "rows", "narrowed", IMPOSSIBLE, INVALID, "ok", "no joining motion", "beyond a row", "below the least time",
    "in a gap after the least time", "within the allowance beyond a row", "weight 0", "weight 1", "a row with a cruise",
    "a row with the first hold left out", "a row with the second hold left out", "the limits as given", "lowered limits",
    "halved to an end acceleration", "halved until the rule refuses"]


@total_ordering
class Sum:
    """A sum of rationals times products of square roots of nonnegative rationals.

    Squaring removes a root even when it depends on another one, as √8 on √2.
    """
    def __init__(self, terms):
        self.terms = {key: v for key, v in terms.items() if v}

    @staticmethod
    def of(x):
        return x if isinstance(x, Sum) else Sum({EMPTY: Q(x)})

    def __neg__(self):
        return Sum({k: -v for k, v in self.terms.items()})

    def __add__(self, other):
        out = self.terms.copy()
        for key, v in Sum.of(other).terms.items():
            out[key] = out.get(key, 0) + v
        return Sum(out)

    __radd__ = __add__

    def __sub__(self, other):
        return self + -other

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        out = {}
        for a, x in self.terms.items():
            for b, y in Sum.of(other).terms.items():
                key = a ^ b
                out[key] = out.get(key, 0) + x*y*math.prod(a & b)
        return Sum(out)

    __rmul__ = __mul__

    def __truediv__(self, denominator):
        return self * (Q(1)/denominator)

    def sign(self):
        for key in self.terms:
            if key:
                g = next(iter(key))
                x = Sum({k: v for k, v in self.terms.items() if g not in k})
                y = Sum({k - {g}: v for k, v in self.terms.items() if g in k})
                a, b = x.sign(), y.sign()
                if not a or not b or a == b:
                    return a or b
                return a * (x*x - g*y*y).sign()
        v = self.terms.get(EMPTY, 0)
        return (v > 0) - (v < 0)

    def __eq__(self, other):
        return (self - other).sign() == 0

    def __lt__(self, other):
        return (self - other).sign() < 0

    __hash__ = None


def root(g):
    assert g >= 0
    return Sum({frozenset([g]): Q(1)}) if g else Q(0)


def extreme(joint, time):
    """The row of the motion that goes furthest in the time: its number, the phases as (jerk, seconds), and where
    it ends. None where no motion joins the two states in the time. The row is driven here, so a number that is
    returned is a motion within the limits."""
    _, v, b, w, f, lo, hi, n, p, j = joint
    P, N, V = p, -n, j*hi
    l, r = j*v-b*b/2, j*w-f*f/2
    e, s, u = r-l, j*time+b-f, P+N
    if s < 0 or not -N*s <= e <= P*s:
        return None
    h = k = c = Q(0)
    if not s:
        tag, x, z = 1, b, -b
    elif s*s/4-N*s <= e <= P*s-s*s/4:
        tag, x, z = 2, s/4+e/s, s/4-e/s
    elif u*u-N*s <= e <= P*s-u*u:
        tag, x, z = 3, P, N
        h, k = (e+N*s)/u-u, (P*s-e)/u-u
    elif (P-N)*s/2 <= e:
        tag, x, z = 4, P, root(P*s-e)-P
        h = s-2*(x+z)
    else:
        tag, x, z = 5, root(N*s+e)-N, N
        k = s-2*(x+z)
    if x < b or z < -f:
        return None
    if x > 0 and z > 0 and l+x*(x+h) > V:
        tag = 6
        x, z = min(P, root(V-l)), min(N, root(V-r))
        h, k = max(0, (V-l)/P-P), max(0, (V-r)/N-N)
        c = s-2*(x+z)-h-k

    phases = [(j, (x-b)/j), (0, h/j)]
    phases += [(-j, x/j), (0, c/j), (-j, z/j)] if tag == 6 else [(-j, (x+z)/j)]
    phases += [(0, k/j), (j, (z+f)/j)]
    assert sum(t for _, t in phases) == time, "the phases do not add up to the duration"
    pos = Q(0)
    for jerk, t in phases:
        assert t >= 0, "a phase of negative length"
        if jerk and 0 < -b/jerk < t:
            assert lo <= v-b*b/(2*jerk) <= hi, "the velocity leaves its limits inside a phase"
        pos += v*t + b*t*t/2 + jerk*t*t*t/6
        v += b*t + jerk*t*t/2
        b += jerk*t
        assert n <= b <= p and lo <= v <= hi, "a limit is not kept"
    assert b == f and v == w, "the row does not end in the target state"
    return tag, phases, pos


def exact_case(case):
    return tuple(map(Q, case[:-1])), Q(case[-1])


def numbers(case):
    """(low, high) as the spec defines them: the row number of each direction, or 0 where no motion joins the states
    or the displacement is beyond the row. And the two rows, each None or (number, phases, end)."""
    joint, time = exact_case(case)
    low, high = extreme(mirror(joint), time), extreme(joint, time)
    assert (low is None) == (high is None), "a motion joins the states in one direction only"
    pair = tuple(row[0] if row and distance <= row[2] else 0 for row, distance in ((low, -joint[0]), (high, joint[0])))
    return pair, low, high


def solution(case):
    """The two rows and the weight of the furthest one, as a numerator over a positive denominator: None where the
    request is impossible."""
    pair, low, high = numbers(case)
    if not all(pair):
        return None
    joint, _ = exact_case(case)
    width = high[2]+low[2]
    num, den = (joint[0]+low[2], width) if width > 0 else (Q(0), Q(1))
    assert 0 <= num <= den, "the weight is not in [0, 1]"
    assert num*high[2] - (den-num)*low[2] == den*joint[0], "the mix does not end on the target"
    return low, high, num, den


def directional(case):
    """Whether the request is valid and has unequal limits."""
    return (valid(case[:-1]) and symmetric.valid_duration(case[-1])
            and not (case[5] == -case[6] and case[7] == -case[8]))


SHORTEST = 1e-30    # s: below it the least-time reference is not asked


def below_least(case):
    """Whether the duration is below the least time of the move, by the reference of the least-time checker: it
    solves for the profiles that end on the target and does not use the table of this file.

    Not asked for a duration below SHORTEST. For a displacement of 5e-321 or 5e-300, which the constant speed 1024
    covers in 5e-324 s or 5e-303 s, the reference has no profile but a detour of 47892 s, unless that speed is on
    its limit (the request of `test_below_the_least_time`; at 5e-200 it has the profile). That is a fault of the
    reference: the motion at constant speed is checked here phase by phase, and the least-time program answers
    the move with it."""
    if case[-1] < SHORTEST:
        return False
    best = least_time(case[:-1])
    with localcontext() as context:
        context.prec = PRECISION
        return as_decimal(Q(case[-1])) < best * (1 - REFERENCE_ERROR)


def allowance(case):
    """R of the spec, and what the speed at the end may be off by."""
    _, v, b, w, f, lo, hi, n, p, j, t = map(Q, case)
    s = t + TINY * (1 + 1 / j)
    a = min(max(p, -n), max(abs(b), abs(f)) + j * t)
    top = max(hi, -lo)
    return min(SLACK * a * s * s + Q(1, 2**51) * (abs(v) + abs(w)) * s, SLACK * top * s), SLACK * min(a * s, top)


def refused(case):
    """Whether the rule of the spec refuses: no motion of the duration ends within R / 2 of the target. With it
    whether no motion joins the states at all, and whether a motion ends on the target itself."""
    pair, low, high = numbers(case)
    if low is None:
        return True, True, False
    margin = allowance(case)[0] / 2
    target = Q(case[0])
    return bool(target - margin > high[2] or target + margin < -low[2]), False, all(pair)


def narrowed(case):
    """The request for one limit with each pair of limits narrowed to the smaller size."""
    return (*case[:5], min(case[6], -case[5]), min(case[8], -case[7]), *case[9:])


def follow(case, parts, late):
    """The end of the phases, after a check of every guarantee that a row has alone."""
    _, v0, a0, vf, af, lo, hi, n, p, _, t = map(Q, case)
    x, u, b = Q(0), v0, a0
    slow, fast = (1 + SLACK) * lo, (1 + SLACK) * hi
    assert sum(length for _, length in parts) == t, "not the duration"
    for length, _, x, next_u, end, turn in integrate(((length, jerk) for jerk, length in parts), x, u, b):
        assert length >= 0, "negative time"
        assert n <= b <= p and n <= end <= p, "acceleration limit"
        for speed in (u, next_u) if turn is None else (u, next_u, turn):
            assert slow <= speed <= fast, "speed limit"
        u, b = next_u, end
    assert b == af, "end acceleration"
    assert abs(u - vf) <= late, "end speed"
    return x


def read_rows(numbers_):
    """P, the weight and the two rows of an answer."""
    assert len(numbers_) == 14, "malformed answer"
    p, m, *words = numbers_
    p, m = float(p), float(m)
    found = []
    for sign_, part in ((-1, words[:6]), (1, words[6:])):
        row = int(part[0]), int(part[1]), *map(float, part[2:])
        assert row[0] == sign_ and row[1] in range(6) and all(map(math.isfinite, row[2:])), "malformed row"
        found.append(row)
    return p, m, found


FLOOR = 2.**-399    # a limit below it is not halved again
LEAST = 2.**-500    # and no lowered limit is below this


def under(case, cap):
    """The request with the pair of acceleration limits under the cap: each limit as given where its size is at
    most the cap, and the cap in its place where it is larger."""
    return (*case[:7], max(case[7], -cap), min(case[8], cap), *case[9:])


def lowered(case, p):
    """The request with the acceleration limits under the cap `p`, and the number of times that the larger limit
    was halved to come to `p`."""
    top = max(case[8], -case[7])
    assert 0 < p <= top, "P is not a limit of the request, halved"
    share = Q(top) / Q(p)
    k = share.numerator.bit_length() - 1
    assert share == 2**k, "P is not the larger acceleration limit, halved a whole number of times"
    case = under(case, p)
    assert case[7] <= -LEAST and case[8] >= LEAST, "a lowered limit is below 2^-500"
    assert all(case[7] <= x <= case[8] for x in (case[2], case[4])), "an end acceleration is outside the lowered limits"
    return case, k


def halvable(case, p):
    """Whether the cap `p` may be halved once more: it is at least 2^-399, and both end accelerations are within the
    pair under half of it."""
    half = under(case, p / 2)
    return p >= FLOOR and all(half[7] <= x <= half[8] for x in (case[2], case[4]))


def rest_bound(case, p):
    """From rest to rest with the cap `p`: a length that the move is longer than, and what twice the allowance is at
    most as a share of the move. None where nothing is said: the cap is below 2^-399, so that the contract does not
    ask for a refusal under half of it, or the duration is below 2^-1022 (1 + 1/J).

    Why: the rule refuses the pair under p/2. With c the least of p/2, the smaller acceleration limit and J T / 4, and
    v the speed limit in the direction of the move, a motion from rest to rest within that pair ends at
    min(c T^2 / 8, v T / 2) or beyond: a rise to c and back twice, if its speed c (T/2 - c/J) stays within v, and
    otherwise a rise to the speed v in less than T/2, a cruise, and the same time to come down. So the move is
    longer, and twice the allowance is
    2^-42 min(min(p, J T) T+^2, V T+) by its definition."""
    d, _, _, _, _, lo, hi, n, up, j, t = map(Q, case)
    if p < FLOOR or t < TINY * (1 + 1 / j):
        return None
    late = t + TINY * (1 + 1 / j)
    c = min(Q(p) / 2, up, -n, j * t / 4)
    least = min(c * t * t / 8, (hi if d > 0 else -lo) * t / 2)
    return least, 2 * SLACK * min(min(Q(p), j * t) * late * late, max(hi, -lo) * late) / least


def check_rows(case, numbers_, seen):
    """`ok` with rows of its own: guarantees 1 to 5 of the spec. The limits of the acceleration and the allowances
    are those of the pair under the lowest cap, which `P` is."""
    p, m, (low, high) = read_rows(numbers_)
    given = case
    case, k = lowered(given, p)
    assert not refused(case)[0], "the rule refuses with the lowered limits"
    more = halvable(given, p)
    assert not more or refused(under(given, p / 2))[0], "the cap can be halved again: a motion under half of it is near enough"
    assert 0 <= m <= 1, "weight"
    assert low[1] < 3 and high[1] < 3, "not rows of a whole motion"
    reach, late = allowance(case)
    joint = (*case[:5], 0., 0., case[9])
    ends = [follow(case, symmetric.phases(joint, case[-1], row), late) for row in (low, high)]
    off = abs((1 - Q(m)) * ends[0] + Q(m) * ends[1] - Q(case[0]))
    assert off <= 2 * reach, "misses the target"
    if case[0] and not any(case[1:5]):
        seen["from rest to rest"] += 1
        bound = rest_bound(given, p)
        if bound is None:
            seen["from rest to rest, at the floor of the halving or in a duration near 2^-1022"] += 1
        else:
            assert abs(Q(case[0])) > bound[0], "from rest to rest a motion under half the cap gets as far as the move"
            assert 2 * reach <= bound[1] * abs(Q(case[0])), "from rest to rest the allowance is more than its share of the move"
            seen["from rest to rest, within 2^-34 of the move" if bound[1] * 2**34 <= 1 else
                 "from rest to rest, a larger share: near the furthest motion"] += 1
    seen["the limits as given" if k == 0 else "lowered limits"] += 1
    if k:
        seen["only the larger limit lowered" if min(-given[7], given[8]) <= p else "both limits lowered"] += 1
    seen["halved to an end acceleration" if not more and p >= FLOOR else
         "halved to the floor" if not more else "halved until the rule refuses"] += 1
    for row in (low, high):
        seen[("a row with the first hold left out", "a row with a cruise", "a row with the second hold left out")[row[1]]] += 1
    seen["weight 0"] += m == 0
    seen["weight 1"] += m == 1


def check_line(case, words, seen=None, narrow=None):
    """Checks one answer and returns its first word. `seen` counts what was met. `narrow` is what the program says
    of the request with narrowed limits."""
    seen = Counter() if seen is None else seen
    if not valid(case[:-1]) or not symmetric.valid_duration(case[-1]):
        assert words == [INVALID], "invalid request"
    elif not directional(case):
        return symmetric.check_line((*case[:5], case[6], *case[8:]), words)
    else:
        assert narrow is not None, "no answer for the narrowed limits"
        assert words, "an empty answer"
        if narrow[0] == "ok":
            symmetric.check_line(narrowed(case), narrow)
        pair, low, high = numbers(case)
        refuse, apart, exact = refused(case)
        early = below_least(case)
        assert not (exact and early), "a motion of the duration, which is below the least time of the reference"
        if words[0] == "ok":
            # Under a cap below both limits the pair is one of equal limits, and the rows can be, byte for byte, the
            # answer of the narrowed limits. Then they are checked as rows, and count as narrowed only if they fail.
            own = None
            if not refuse:
                try:
                    check_rows(case, words[1:], trial := Counter())
                    own = trial
                except (AssertionError, ValueError):
                    if words != narrow:
                        raise
            if own is None:
                assert words == narrow, "an answer where the rule refuses that is not the one of the narrowed limits"
                seen["narrowed"] += 1
                seen["narrowed where the rule refuses"] += refuse
                seen["narrowed where the rule does not refuse"] += not refuse
            else:
                seen.update(own)
                seen["rows"] += 1
                seen["rows that are also the answer of the narrowed limits"] += words == narrow
                if exact:
                    seen.update((f"low {pair[0]}", f"high {pair[1]}"))
                else:
                    seen["within the allowance beyond a row"] += 1
        else:
            assert words in ([IMPOSSIBLE], [UNDECIDED]), "malformed error"
            assert narrow[0] != "ok", "no answer, and the narrowed limits have a motion"
            assert (words == [IMPOSSIBLE]) == refuse, f"{words[0]}, and the rule {'refuses' if refuse else 'does not refuse'}"
            if refuse:
                seen["no joining motion" if apart else "beyond a row"] += 1
                seen["below the least time"] += early
                seen["in a gap after the least time"] += apart and not early
    return words[0]


# The allowance of the start acceleration is longer than the way.
PUSHED = (.85, -16., 2.**17, 0., 0., -2.**29, 2.**28, -2.**29, 2.**28, 2.**29, 7000.)


def gap_cases():
    # Equal states at the acceleration 1: a motion of no time, none until 4 s, and from 4 s on.
    for t in (0., -0., 5e-324, 1., math.nextafter(4., 0.), 4., 5., 8., 7000., 7001., math.nan):
        yield (0., 0., 1., 0., 1., -2., 4., -1., 2., 1., t)


def cases(n=2000, seed=7):
    rng = random.Random(seed)
    yield from gap_cases()
    # From rest to rest over a little more than the furthest motion reaches: `ok` with a = 1 both ways, and it has
    # to stay `ok` with an acceleration limit one binary64 number wider. Further off it is refused.
    for d in (2., 2.0000000000001, 2.00000000001):
        for down in (-1., -1.0000000000000002):
            yield (d, 0., 0., 0., 0., -2., 2., down, 1., 1., 4.)
    for d in (0., 5e-324, 2.**-900, 2., math.nextafter(2., math.inf), 6., math.nextafter(6., math.inf)):
        for t in (0., 4., 8.):
            a = (d, 0., 0., 0., 0., -2., 1., -3., 2., 1.)
            yield (*a, t)
            yield (*mirror(a), t)
    for bad in range(11):
        a = [0., 0., 0., 0., 0., -2., 1., -3., 2., 1., 2.]
        a[bad] = math.inf
        yield tuple(a)
    for field in range(5, 10):
        for bound in (0., math.nextafter(1e-6, 0.), 1e-6, math.nextafter(1e9, 0.), 1e9):
            a = [0., 0., 0., 0., 0., -2., 1., -3., 2., 1., 2.]
            a[field] = -bound if field in (5, 7) else bound
            yield tuple(a)
    for a in ((0., 0., 0., 0., 0., -20., 20., -1., 2., 1., 10.),        # both holds
              (9., 0., 0., 9., 6., -1., 12., -2., 6., 2., 3.),          # a single ramp: the only motion of its duration
              (2., 1., 0., 1., 0., -2., 1., -3., 2., 1., 2.),           # at the speed limit all the way
              (0., 1., 1., 0., 0., -2., 1., -3., 2., 1., 8.),           # the start cannot remove its acceleration
              (0., 0., 0., -2., 1., -2., 1., -3., 2., 1., 8.),          # nor the target, read backwards
              (2., 0., 0., 0., 0., -2., 2., -.5, 2., 1., 4.),           # needs a = -1, and a_min is -1/2
              (1., 0., 0., 0., 0., -2., 2., -1., 1., 1., 6.),           # equal limits: a row of the other solver
              PUSHED,
              (5e-324, 0., 0., 0., 0., -1e-6, 2e8, -9e8, 1e-6, 1e-6, 7000.),
              (sys.float_info.max, 0., 0., 0., 0., -1e-6, 2e8, -9e8, 1e-6, 1e-6, 7000.)):
        yield a
        yield (*mirror(a[:-1]), a[-1])
    for i in range(n):
        if i % 3 == 0:
            # Powers of two: the conditions of the table are met with equality now and then.
            lo, hi, nlo, p, j = (2.**rng.randint(-4, 4) for _ in range(5))
        elif i % 3 == 1:
            # Limits that are no binary fractions of each other.
            lo, hi, nlo, p, j = (2.**rng.uniform(-4, 4) for _ in range(5))
        else:
            # Limits of any size in the accepted range, the two ends among them: ratios up to 1e15.
            lo, hi, nlo, p, j = (rng.choice((1e-6, math.nextafter(1e9, 0.), 10.**rng.uniform(-6, 9),
                                             10.**rng.uniform(-6, 9))) for _ in range(5))

        def state(sign):
            for _ in range(20):
                v = rng.uniform(-lo, hi)
                b = rng.uniform(-nlo, p)
                if -lo <= v + sign*b*abs(b)/(2*j) <= hi:
                    return v, b
            # Limits of very different size: an acceleration small enough to be removed, and a speed that lets it.
            cap = math.sqrt(2*j*(hi + lo))/2
            b = rng.uniform(-min(nlo, cap), min(p, cap))
            shift = sign*b*abs(b)/(2*j)
            least, most = max(-lo, -lo - shift), min(hi, hi - shift)
            return least + (most - least)*rng.uniform(.01, .99), b
        v, b = state(1)
        w, f = state(-1)
        time = 2.**rng.uniform(-4, 12)
        d = rng.uniform(-lo, hi)*time
        yield d, v, b, w, f, -lo, hi, -nlo, p, j, time
        if i % 4 == 0:
            # The same states with time to spare and a target that is about reached: free rows and held ones.
            time = 2.**rng.uniform(0, 5)
            yield rng.uniform(-1, 1)*time*min(lo, hi)/2, v, b, w, f, -lo, hi, -nlo, p, j, time
        if i % 4 == 1:
            # Wide speed limits and unequal acceleration limits: one of the two is held, or both.
            up, down = 2.**rng.randint(-3, 1), 2.**rng.randint(-3, 1)
            b, f = rng.uniform(-down, up), rng.uniform(-down, up)
            time = 2.**rng.uniform(0, 4)
            v, w = rng.uniform(-1, 1), rng.uniform(-1, 1)
            yield ((v + w)/2*time + rng.uniform(-1, 1)*min(up, down)*time*time/8, v, b, w, f,
                   -64., 128., -down, up, 1., time)
        if i % 4 == 2:
            # Two accelerations of one sign and a change of speed that a ramp between them about makes: the
            # durations have a gap. The target is about where the motion before the gap ends, so the least
            # time is before the gap, and the duration is before, inside or after it.
            b, f = rng.uniform(.25, 2), rng.uniform(.25, 2)
            g = rng.uniform(.05, .95)*min(b, f)**2
            v, turn = rng.uniform(-1, 1), rng.choice((1., -1.))
            w = v + (b*b + f*f)/2 - g
            before, after = b + f - 2*math.sqrt(g), b + f + 2*math.sqrt(g)
            time = rng.choice((before*rng.uniform(.5, 1.5), rng.uniform(before, after), after*rng.uniform(.9, 2)))
            peak = math.sqrt(g)
            d = (v*(b - peak) + b*(b - peak)**2/2 - (b - peak)**3/6
                 + (v + (b*b - g)/2)*(f - peak) + peak*(f - peak)**2/2 + (f - peak)**3/6)
            d += rng.choice((0., 0., rng.uniform(-1, 1)))
            yield tuple(turn*x for x in (d, v, b, w, f)) + (-8., 8., -4., 2., 1., time) if turn > 0 else (
                -d, -v, -b, -w, -f, -8., 8., -2., 4., 1., time)
        if i % 8 == 0:
            # Small states under wide limits, so that neither limit is met: the rows without a hold.
            small = 2.**rng.randint(-6, -3)
            yield (rng.uniform(-1, 1)*small, rng.uniform(-1, 1)*small, rng.uniform(-1, 1)*small,
                   rng.uniform(-1, 1)*small, rng.uniform(-1, 1)*small, -16., 8., -8., 16., 1., 2.**rng.uniform(0, 2))
    yield from hard_cases(n, random.Random(seed + 1))
    yield from hard_cases(n, random.Random(seed + 2), edge=True)
    # Found by a review: the end speed is on a speed limit of 1e-6 and the duration at an end of the possible ones.
    # A cruise for what is left of the duration cannot hold that speed; a hold can.
    yield (-426776808.63295543, -249999999.99999902, 5e8, 1e-6, 500000055.0, -9e8, 1e-6, -8e8, 9e8, 5e8,
           3.414213827936587)
    # Small moves under large limits in a long duration. The allowance of the given limits is 0.72, more than the
    # move: an answer that stands still is within it, and the rows of the given limits end 8.1e-5 before 1e-4. The
    # cap that these moves need is 2^53 and 2^66 times lower. With a0 = 1 it is not lowered below it.
    for d in (1., 1e-4):
        for b in (0., 1.):
            yield (d, 0., b, 0., 0., -9e8, 8e8, -9e8, 8e8, 9e8, 7000.)
    # Acceleration limits far apart, where the allowance of the larger limit is no share of the move and the cap
    # that these moves need is below the smaller limit. The same move with limits 1e3 to 1e12 apart.
    for d in (.01, 1.):
        yield (d, 0., 0., 0., 0., -9e8, 8e8, -1e-6, 8e8, 9e8, 7000.)
    yield (0.004934798162537523, -1e-06, 0., -1e-06, 0., -1e-06, 999999999.9999999, -999999999.9999999, 1e-06,
           999999999.9999999, 173.25399241754633)
    for low in (-8e5, -8e2, -.8, -8e-4):
        yield (1., 0., 0., 0., 0., -9e8, 8e8, low, 8e8, 9e8, 7000.)
    # Next to the furthest motion, where the cap stays above the smaller limit and the allowance is a larger share
    # of the move. Under a in [-1e-6, 8e8] the furthest motion from rest to rest in 7000 s ends at 24.49999998, and
    # under v in [-8e8, 1e-6] just below 0.007.
    for d in (24.4, 24.49999, 24.499999980477934, 24.500002430477934):
        yield (d, 0., 0., 0., 0., -9e8, 8e8, -1e-6, 8e8, 9e8, 7000.)
    for d in (.0035, .00699999, .006999999993000001):
        yield (d, 0., 0., 0., 0., -8e8, 1e-6, -8e8, 8e8, 9e8, 7000.)
    # The worst ends of a search over limits far apart: targets next to the furthest motion, where the answer is the
    # furthest motion under the cap and ends up to 3.3e-7 of the move before the target.
    yield (31.096307231301996, 0., 0., 0., 0., -269966.9242476957, 309916.4961754553, -63079.535009493185,
           1.26923703473798e-06, 48883750.55953915, 7000.)
    yield (-626.0117959269584, 0., 0., 0., 0., -2136.22048750851, 91414764.23703991, -2.5551502427377053e-05,
           288542.2028944507, 632211372.5794048, 7000.)
    yield (85414.36917412022, 0., 0., 0., 0., -172403257.37210467, 12.202053867544734, -326403.4215610931,
           420512.67520383693, 116479191.26515937, 7000.)
    yield (0.31331408321211596, -0.0034410755418000237, -2.47289431439803e-09, -0.0004573114190172724,
           -4.669456477576085e-10, -456306844.7163195, 0.0002564119161843124, -109.94117403808367,
           0.14755054478624446, 89213946.50450741, 1222.0977033122579)
    # Found by a review: the end speed on a speed limit of 1e-6, the start state where its own acceleration, taken
    # to zero, reaches that limit, and the duration at an end of the possible ones. The first switch is then on a0,
    # and only a hold after the second switch can take what is left of the duration: a cruise needs the second
    # switch rounded up for the end speed and down for the time. The others are of the same kind with the other
    # rows of the table, and mirrored.
    yield (-0.07477678460344865, -0.24214519129022632, 102.08223187781448, 1e-06, 368.76174588289837,
           -47.93067505020708, 1e-06, -460.02663875802693, 460.24755951184517, 21517.542790227017,
           0.04611826962525673)
    yield (-0.015641596910452703, -0.001759568311486101, 0.7675555100583146, 1e-06, 6.99334306913402,
           -0.6253410453768672, 1e-06, -0.958011951408269, 999999999.9999999, 167.3157062913348, 0.20466749511984106)
    yield (1618.454934088422, 0.9783954424448809, -44235.6517403074, -1e-06, -372450.3912806244, -1e-06,
           999999999.9999999, -474027.87636258826, 1.4862359230698632, 999999999.9999999, 46.66840923563075)
    yield (-3169.572214111635, -13.434257905920159, 1.2958712757214814, 1e-06, 1.2958712757214814,
           -999999999.9999999, 1e-06, -0.03125, 1.2958712757214814, 0.0625, 471.86416581253246)
    yield (0.03225754346177261, 0.07764501011918604, -0.5573006733144543, -1e-06, -0.5263891053345373, -1e-06,
           1.27374726937567, -0.5573006733144543, 0.5, 2.0, 0.914058195249267)
    yield (-19.240937807934138, -0.015109044996936147, 0.12292292299215857, 1e-06, 1.9131592802355544, -1024.0,
           1e-06, -999999999.9999999, 1.9131592802355544, 0.5, 9.483396008633566)
    yield (93.32211641939953, 0.006494507443085873, -0.10550303390547766, -1e-06, -4.0, -1e-06, 999999999.9999999,
           -4.0, 0.7225611400007184, 0.856814518402917, 18.55686530896228)
    yield from brink_cases(3*n//10, random.Random(seed + 3))


def approximate(x):
    """A square-root sum as a binary64 number, for a target near it."""
    if not isinstance(x, Sum):
        return float(x)
    return float(sum(float(c) * math.prod(math.sqrt(float(g)) for g in key) for key, c in x.terms.items()))


def edge_time(rng, v, b, w, f, nlo, p, j, time):
    """A duration next to an end of the possible ones: where a row without a hold has its first switch on a0 or its
    second on af, where a row with one hold has, or the duration of the single ramp."""
    e = (j*w - f*f/2) - (j*v - b*b/2)
    spans = [((p - f)**2 + e)/p, ((b + nlo)**2 - e)/nlo, 0.]
    for middle, square in ((2*b, b*b - e), (-2*f, f*f + e)):
        if square >= 0:
            spans += [middle + 2*math.sqrt(square), middle - 2*math.sqrt(square)]
    spans = [x for x in spans if x >= 0 and math.isfinite(x)]
    if not spans:
        return time
    time = (rng.choice(spans) - b + f)/j
    for _ in range(rng.choice((0, 0, 1, 1, 2, 5))):
        time = math.nextafter(time, rng.choice((-math.inf, math.inf)))
    return max(time, 0.)


def hard_cases(n, rng, edge=False):
    """States on the limits, limits of very different size, and targets next to the ends of what the duration
    allows: on an end, a few binary64 numbers off, and half, one, two, four and five allowances beyond. With `edge`
    four durations in five are next to an end of the possible durations as well."""
    def limit():
        return rng.choice((1e-6, math.nextafter(1e9, 0.), 10.**rng.uniform(-6, 9), 2.**rng.randint(-10, 10),
                           rng.uniform(.5, 2)))
    made = 0
    while made < n:
        lo, hi, nlo, p, j = limit(), limit(), limit(), limit(), limit()

        def state(sign):
            for _ in range(30):
                b = max(-nlo, min(p, rng.choice((0., 0., p, -nlo, rng.uniform(-nlo, p)))))
                cap = math.sqrt(2*j*(hi + lo))/2
                if abs(b) > cap:
                    b = math.copysign(cap*rng.uniform(0, 1), b)
                shift = sign*b*abs(b)/(2*j)
                least, most = max(-lo, -lo - shift), min(hi, hi - shift)
                if least <= most:
                    return rng.choice((least, most, least, most, rng.uniform(least, most))), b
            return 0., 0.
        v, b = state(1)
        w, f = state(-1)
        time = min(7000., rng.choice((2.**rng.uniform(-8, 12), 2.**rng.randint(-4, 8),
                                      (abs(b) + abs(f))/j*rng.uniform(1, 3)
                                      + 2*math.sqrt((hi + lo)/min(p, nlo)/j)*rng.uniform(0, 2))))
        if edge and rng.random() < .8:
            time = min(7000., edge_time(rng, v, b, w, f, nlo, p, j, time))
        base = (0., v, b, w, f, -lo, hi, -nlo, p, j, time)
        if not directional(base):
            continue
        _, low, high = numbers(base)
        if low is None:
            if rng.random() < .1:
                made += 1
                yield base
            continue
        far, near = approximate(high[2]), -approximate(low[2])
        reach = float(allowance(base)[0])

        def about(x, way):
            x += way*reach*rng.choice((0., 0., .25, .45, .55, 1., 1.9, 2.1, 5.))
            for _ in range(rng.choice((0, 0, 1, 2, 40))):
                x = math.nextafter(x, rng.choice((-math.inf, math.inf)))
            return x
        for d in (about(far, 1), about(near, -1), far*rng.uniform(0, 1) + near*rng.uniform(0, 1)):
            if math.isfinite(d):
                made += 1
                yield (d, *base[1:])


def brink_cases(n, rng):
    """The end speed on a speed limit of 1e-6, the end acceleration towards that limit, a start acceleration of the
    same sign, often with the start speed where that acceleration, taken to zero, reaches the limit, and the
    duration next to an end of the possible ones. The first switch then has no choice and the end speed no room.
    Half of them are mirrored. Three targets each: the two ends of what the duration allows, and between them."""
    def limit():
        return rng.choice((1e-6, math.nextafter(1e9, 0.), 10.**rng.uniform(-6, 9), 2.**rng.randint(-10, 10),
                           rng.uniform(.5, 2)))
    made = 0
    while made < n:
        lo, hi, nlo, p, j = limit(), 1e-6, limit(), limit(), limit()

        def state(sign, end):
            for _ in range(30):
                b = rng.choice((p, rng.uniform(0, p), rng.uniform(0, p)))
                cap = math.sqrt(2*j*(hi + lo))/2
                if b > cap:
                    b = cap*rng.uniform(0, 1)
                shift = sign*b*b/(2*j)
                least, most = max(-lo, -lo - shift), min(hi, hi - shift)
                if least <= most:
                    return (most if end else rng.choice((least, most, most, rng.uniform(least, most)))), b
            return 0., 0.
        v, b = state(1, False)
        w, f = state(-1, True)
        time = min(7000., edge_time(rng, v, b, w, f, nlo, p, j, 1.))
        base = (0., v, b, w, f, -lo, hi, -nlo, p, j, time)
        if rng.random() < .5:
            base = (*mirror(base[:10]), time)
        if not directional(base):
            continue
        _, low, high = numbers(base)
        if low is None:
            continue
        far, near = approximate(high[2]), -approximate(low[2])
        for d in (far, near, (far + near)/2):
            if math.isfinite(d):
                made += 1
                yield (d, *base[1:])


def read_cases(path):
    pending = {}
    for _, (key, kind, *args) in rows(path, skip_input_comments=True):
        assert key not in pending and kind == KIND and len(args) == 11, f"{key}: not a {KIND} request"
        pending[key] = tuple(map(float, args))
    assert pending, "no cases"
    return pending


def read_results(path):
    found = {}
    for _, (key, *words) in rows(path):
        assert key not in found and words, f"repeated or empty result {key}"
        found[key] = words
    return found


def checked(key, case, words, narrow):
    """The first word of one answer and what was met in it."""
    seen = Counter()
    try:
        return check_line(case, words, seen, narrow), seen
    except (ValueError, AssertionError) as err:
        raise ValueError(f"{key} {err}") from err


def check(inputs, outputs, narrow_outputs):
    pending, counts, seen = read_cases(inputs), Counter(), Counter()
    narrow = read_results(narrow_outputs)
    requests, unwanted, undecided = [], [], []
    for key, words in read_results(outputs).items():
        assert key in pending, f"unknown result {key}"
        requests.append((key, pending.pop(key), words, narrow.get(key)))
    for (key, *_), (word, met) in zip(requests, parallel.each(checked, requests)):
        if met["narrowed where the rule does not refuse"]:
            unwanted.append(key)
        if word == UNDECIDED:
            undecided.append(key)
        counts[word] += 1
        seen.update(met)
    assert not pending, f"missing {next(iter(pending))}"
    assert not unwanted, f"{unwanted[0]}: the answer of narrowed limits where the rule does not refuse"
    seen.update(counts)
    print(dict(counts))
    print({what: seen[what] for what in sorted(seen) if what not in counts})
    missing = [what for what in REQUIRED if not seen[what]]
    assert not missing, f"no case of: {', '.join(missing)}"
    assert not undecided, f"{undecided[0]}: a request without an answer"


def narrow_rows(path):
    """The requests for one limit that the program is asked itself where it refuses or finds no rows."""
    for key, case in read_cases(path).items():
        if directional(case):
            yield " ".join([key, "fixedgeneral", *map(repr, narrowed(case))])


def wider(case):
    """The request with one limit one binary64 number wider, for each of the four limits."""
    for field, way in ((5, -math.inf), (6, math.inf), (7, -math.inf), (8, math.inf)):
        wide = list(case)
        wide[field] = math.nextafter(case[field], way)
        yield tuple(wide)


def wide_rows(case_path, result_path):
    results = read_results(result_path)
    for key, case in read_cases(case_path).items():
        if results[key][0] == "ok":
            for i, wide in enumerate(wider(case)):
                if valid(wide[:-1]):
                    yield " ".join([f"{key}.{i}", KIND, *map(repr, wide)])


def kept_motion(key, case, old, old_answer, words, narrow):
    """Whether the widened request has a motion. It fails where it has none and the spec says it has one."""
    assert case in set(wider(old)), f"{key}: not a widened request"
    assert old_answer == "ok", f"{key}: the request had no motion"
    try:
        answer = check_line(case, words, None, narrow)
    except AssertionError as error:
        raise AssertionError(f"{key}: {error}") from error
    if answer == "ok":
        return True
    covered = not directional(old) or not refused(old)[0]
    assert not covered, f"{key}: {answer} after a limit was widened by one binary64 number"
    return False


def widened(case_path, result_path, wide_path, wide_result_path, wide_narrow_path, least=1000):
    """A limit that is widened does not turn `ok` into `ErrorImpossible`: from equal limits, and from different
    limits when the answer was not one of narrowed limits (a target within R / 2 of a motion). The other refusals
    are what the spec lists as not covered: they are counted. Every answer to a widened request is checked as
    `check` checks one, rows and all: `ok` is not taken on its word."""
    cases_, results = read_cases(case_path), read_results(result_path)
    wide, wide_results = read_cases(wide_path), read_results(wide_result_path)
    narrow = read_results(wide_narrow_path) if os.path.getsize(wide_narrow_path) else {}
    assert set(wide) == set(wide_results), "the widened requests and their answers differ"
    requests = []
    for key, case in wide.items():
        old = key.rsplit(".", 1)[0]
        requests.append((key, case, cases_[old], results[old][0], wide_results[key], narrow.get(key)))
    found = Counter(parallel.each(kept_motion, requests))
    kept, open_ = found[True], found[False]
    print(f"{kept} requests keep their motion when a limit is one binary64 number wider, and every answer passes the "
          f"exact check; {open_} lose it where the answer was one of narrowed limits to a target beyond the "
          "allowance of the rule")
    assert kept >= least, "too few cases"


# --- the table of the Lean proof, run by Lean -------------------------------------------------------------

def moved(case):
    """The two targets that the rule asks the table for: D - R/2 for the furthest motion, D + R/2 for the least far."""
    margin = allowance(case)[0] / 2
    return Q(case[0]) - margin, Q(case[0]) + margin


def rationals(path):
    """The valid requests with unequal limits as `id n1 d1 ... n11 d11`, for lean/scripts/DirectionalRows.lean: each
    as it is, and as `id+` and `id-` with the two targets of the rule."""
    for key, case in read_cases(path).items():
        if directional(case):
            rest = [f"{x.numerator} {x.denominator}" for x in map(Q, case[1:])]
            for name, target in zip((key, key + "+", key + "-"), (Q(case[0]), *moved(case))):
                yield " ".join([name, f"{target.numerator} {target.denominator}", *rest])


def compared_rows(key, case, at, plus, minus):
    """Lean's words of one request, at the target and at the two targets of the rule, beside this checker's."""
    seen = Counter()
    pair, low, high = numbers(case)
    assert at == [str(pair[0]), str(pair[1])], f"{key}: Lean has {at}, the checker {list(pair)}"
    seen.update((f"low {pair[0]}", f"high {pair[1]}"))
    far, near = moved(case)
    for name, words, way in ((key + "+", plus, "high"), (key + "-", minus, "low")):
        assert len(words) == 2, f"{name}: Lean has {words}"
        if way == "high":
            mine, theirs = (high[0] if high and far <= high[2] else 0), words[1]
        else:
            mine, theirs = (low[0] if low and -near <= low[2] else 0), words[0]
        assert theirs == str(mine), f"{name}: Lean has {theirs} for the direction {way}, the checker {mine}"
        seen[f"the rule refuses {way}" if mine == 0 else f"the rule does not refuse {way}"] += 1
        if mine == 0:
            assert refused(case)[0], f"{name}: the table refuses, and the rule of the checker does not"
    both = high is not None and far <= high[2] and -near <= low[2]
    assert refused(case)[0] != both, f"{key}: the rule and the table at its two targets differ"
    return seen


def table(case_path, lean_path):
    """Lean's own evaluation of `rows` has to give the row numbers of this checker, 0 included: at the target, and
    for each direction at the target of the rule, where a 0 is the refusal as this checker decides it."""
    cases = {key: case for key, case in read_cases(case_path).items() if directional(case)}
    pending = {key + mark for key in cases for mark in ("", "+", "-")}
    lean = {}
    for _, (name, *words) in rows(lean_path):
        assert name in pending, f"unknown or repeated row {name}"
        pending.remove(name)
        lean[name] = words
    assert not pending, f"missing {next(iter(pending))}"
    seen = Counter()
    for met in parallel.each(compared_rows, [(key, case, *(lean[key + mark] for mark in ("", "+", "-")))
                                             for key, case in cases.items()]):
        seen.update(met)
    missing = [f"{way} {number}" for way in ("low", "high") for number in range(7) if not seen[f"{way} {number}"]]
    missing += [f"the rule {what} {way}" for what in ("refuses", "does not refuse") for way in ("low", "high")
                if not seen[f"the rule {what} {way}"]]
    assert not missing, f"no case of: {', '.join(missing)}"
    print(f"{len(cases)} requests: the table as Lean evaluates it gives the same two numbers, and the same "
          f"refusals at the two targets of the rule ({seen['the rule refuses high']} for the furthest motion, "
          f"{seen['the rule refuses low']} for the least far)")


# --- against Ruckig ---------------------------------------------------------------------------------------

TOLERANCE = 1e-9    # of the duration: within it Ruckig kept the duration that was asked
CLEAR = 1e-6        # a case is compared where the answer is the same with the duration and the target this far off


def compared(case):
    """A valid request with unequal limits of moderate size and a duration that is not tiny."""
    return directional(case) and moderate(case[:-1]) and 1e-2 <= case[-1] <= 1e3


def clear(case):
    """Whether the answer stays what it is when the duration moves by CLEAR of itself and the displacement by
    CLEAR of its size and of the distance the speed range covers in the duration: so a displacement of zero is
    moved too. Ruckig works in binary64, so next to the end of the possible durations or displacements it says
    nothing. A row that breaks a limit fails here as it does in `check`.

    A refusal is also not clear next to a duration that stands alone: where the least time is within CLEAR of the
    duration, or where, at one of five durations that far around it, the displacements that can be reached are
    within the step of the target. A move at speeds of one sign that takes its least time has no motion that takes
    a little longer: at a longer duration the reachable displacements are a thin range beside the target, which
    the four probes at the corners miss."""
    def answer(d, t):
        return solution((d, *case[1:-1], t)) is not None
    step = CLEAR * (abs(case[0]) + (case[6] - case[5]) * case[-1])
    first = answer(case[0], case[-1])
    if not all(answer(case[0] + x*step, case[-1]*(1 + y*CLEAR)) == first for x in (-1, 1) for y in (-1, 1)):
        return False
    if first:
        return True
    with localcontext() as context:
        context.prec = PRECISION
        best = least_time(case[:-1])
        if abs(as_decimal(Q(case[-1])) - best) <= as_decimal(Q(CLEAR)) * best:
            return False
    target, step = Q(case[0]), Q(step)
    for y in (-1, -.5, 0, .5, 1):
        _, low, high = numbers((*case[:-1], case[-1]*(1 + y*CLEAR)))
        if low is not None and not (target - step > high[2] or target + step < -low[2]):
            return False
    return True


def clear_request(key, case):
    return clear(case)


def oracle_rows(path):
    """The moves for oracle/ruckig: `pjdirectional` with the duration as the minimum duration."""
    for key, case in read_cases(path).items():
        if compared(case):
            yield " ".join([key, "pjdirectional", *map(repr, case)])


def against(case_path, result_path, ruckig_path, least=100):
    """Ruckig's row is: result duration p_end v_end a_end and the extremes of its samples. Compared are the cases
    whose answer is clear of an end of the possible durations and displacements. Failures:

    * the program refuses, and Ruckig keeps the duration: Ruckig would have a motion where none is said to exist;
    * Ruckig takes less than the minimum duration it was given;
    * Ruckig gives an error, or takes longer where the program has a motion, in more than a twentieth of the
      cases of either kind. One such case is no failure of the program, whose two rows `check` has driven exactly,
      but an error of Ruckig's says nothing about the duration, and a comparison made of them has compared nothing;
    * fewer than `least` cases in which Ruckig keeps the duration, or in which it takes a longer one."""
    inputs = {key: case for key, case in read_cases(case_path).items() if compared(case)}
    assert inputs, "no moderate case"
    mine = {key: words for _, (key, *words) in rows(result_path)}
    theirs = {}
    for _, (key, *words) in rows(ruckig_path):
        assert key in inputs and key not in theirs and len(words) == 9, f"{key}: not a row of Ruckig's for a case"
        theirs[key] = int(words[0]), float(words[1])
    assert set(theirs) == set(inputs), "a row of Ruckig's is missing"
    kept = longer = missed = silent = unclear = failures = 0
    for (key, case), is_clear in zip(inputs.items(), parallel.each(clear_request, inputs.items())):
        result, duration = theirs[key]
        feasible = mine[key][0] == "ok"
        assert feasible or mine[key] == [IMPOSSIBLE], f"{key}: {mine[key]} for a valid request"
        if not is_clear:
            unclear += 1
            continue
        same = result >= 0 and abs(duration - case[-1]) <= TOLERANCE * case[-1]
        if result >= 0 and duration < case[-1] * (1 - TOLERANCE):
            failures += 1
            print(f"FAIL {key}: Ruckig takes {duration!r}, less than the minimum duration {case[-1]!r}")
        elif feasible:
            kept += same
            missed += not same
            if not same:
                print(f"NOTE {key}: a motion of {case[-1]!r} s exists, and Ruckig has the result {result} and "
                      f"the duration {duration!r}")
        elif same:
            failures += 1
            print(f"FAIL {key}: refused, and Ruckig keeps the duration {case[-1]!r}")
        elif result < 0:
            silent += 1
        else:
            longer += 1
    print(f"{len(inputs)} moderate cases. A motion of the duration: Ruckig keeps the duration in {kept} and takes "
          f"longer or gives an error in {missed}. Refused: Ruckig takes longer in {longer} and gives an error in "
          f"{silent}. {unclear} cases next to an end are not compared; {failures} failures")
    assert not failures, "Ruckig disagrees"
    assert 20 * missed <= kept + missed, "Ruckig misses the motions"
    assert 20 * silent <= longer + silent, "Ruckig gives errors where the program refuses"
    assert kept >= least and longer >= least, "too few cases compared"


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run without -O')
    if sys.argv[1:2] == ['cases']:
        for i, case in enumerate(cases(*map(int, sys.argv[2:4]))):
            print(i, KIND, *case)
    elif len(sys.argv) == 3 and sys.argv[1] == 'equal':
        for key, case in symmetric.read_cases(sys.argv[2]).items():
            d, v, b, w, f, speed, acc, j, t = case
            print(key, KIND, d, v, b, w, f, -speed, speed, -acc, acc, j, t)
    elif len(sys.argv) == 3 and sys.argv[1] == 'rationals':
        print("\n".join(rationals(sys.argv[2])))
    elif len(sys.argv) == 3 and sys.argv[1] == 'ruckig':
        print("\n".join(oracle_rows(sys.argv[2])))
    elif len(sys.argv) == 3 and sys.argv[1] == 'narrow':
        print("\n".join(narrow_rows(sys.argv[2])))
    elif len(sys.argv) == 5 and sys.argv[1] == 'check':
        check(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] == 'widen':
        print("\n".join(wide_rows(*sys.argv[2:])))
    elif len(sys.argv) == 7 and sys.argv[1] == 'widened':
        widened(*sys.argv[2:])
    elif len(sys.argv) == 4 and sys.argv[1] == 'table':
        table(*sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == 'against':
        against(*sys.argv[2:])
    else:
        sys.exit(__doc__)
