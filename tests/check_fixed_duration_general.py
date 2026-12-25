"""Cases and an exact checker for rattle/fixed_duration_general (spec/fixed-duration-general.md).

    python tests/check_fixed_duration_general.py cases [N] > build/fixed_general.txt
    python tests/check_fixed_duration_general.py check CASES RESULTS

Every number of an answer is read as the binary64 value it prints. An accepted motion is checked on fractions: its two
rows are driven phase by phase, with the limits decided at the ends of the phases and where the speed turns, and the
end of their mix is compared with the target. There is no tolerance but the ones that the spec states. They are shares of
the acceleration P that the answer names, and P is checked too: the solver finds no motion within P / 2 (guarantee 8), so none ends within 7 / 8 of
the tolerance. That is tested on the exact reach, without the solver. An answer has one of two
forms. In the form apart (row numbers from 3 on) P and the rows are those of the middle, between the ramps that remove and build up the
end accelerations. The form whole is only right if the solver finds no middle (guarantee 9), and that is checked in the same way.

A refusal is checked at the end of its step, just after its beginning (which is not in it), and at every duration in it where the possible
durations start or stop. Which durations are possible is decided exactly. How far a motion gets then is found by
bisection for the level of the duration, to a few hundred bits, so far below the margin of the spec.
"""
import math
import multiprocessing
import os
import random
import sys
from collections import Counter
from fractions import Fraction as Q

from check_fixed_duration import sign
from common import INVALID, rows

IMPOSSIBLE = "ErrorImpossible"
L_LO, L_HI = 1e-6, 1e9
T_HI = 7000.0
SLACK = Q(1, 2**43)
FLOOR = Q(1, 2**400)                                      # no lower limit on the acceleration is tried
TINY = Q(1, 2**1022)
# The solver finds every motion that ends within the whole tolerance, 2 of `reach`, but for the rounding of its rows. They are given an eighth for
# that. The older guarantees 6 and 7 and a refusal speak of a quarter of the tolerance.
FINDS = Q(7, 4)


# --- the input ------------------------------------------------------------------------------------------

def valid_joint(joint):
    d, v0, a0, vf, af, v, a, j = joint
    if not (all(map(math.isfinite, joint)) and all(L_LO <= x < L_HI for x in (v, a, j))
            and abs(v0) <= v and abs(vf) <= v and abs(a0) <= a and abs(af) <= a):
        return False
    v0, a0, vf, af, v, j = map(Q, (v0, a0, vf, af, v, j))
    # The speeds that removing the end accelerations leads to are within the limit.
    return abs(v0 + a0 * abs(a0) / (2 * j)) <= v and abs(vf - af * abs(af) / (2 * j)) <= v


def valid_duration(t):
    return math.isfinite(t) and 0 <= t <= T_HI


def before(t):
    return math.nextafter(t, 0.0) if t > 0 else t


# --- the tolerances -------------------------------------------------------------------------------------

def lasting(joint, t):
    """The duration, and a little for underflow."""
    return Q(t) + TINY * (1 + 1 / Q(joint[7]))


def reach(joint, p, t):
    """Half of what an answer that needs the acceleration p may miss the target by."""
    s = lasting(joint, t)
    return min(SLACK * p * s * s + Q(1, 2**51) * (abs(Q(joint[1])) + abs(Q(joint[3]))) * s, SLACK * Q(joint[5]) * s)


def slip(joint, p, t):
    """What the end speed of such an answer may be off by."""
    return SLACK * min(p * lasting(joint, t), Q(joint[5]))


def attained(joint, t):
    """What the jerk limit lets an acceleration become in the time t."""
    return max(abs(Q(joint[2])), abs(Q(joint[4]))) + Q(joint[7]) * Q(t)


def under(joint, p):
    """The joint with the limit p on its acceleration."""
    return (*joint[:6], p, joint[7])


# --- one direction, in units where the jerk limit is 1 ----------------------------------------------------

def side(joint, down=False):
    """(l, r, b, f, v, a, e): the speeds l <= r that the end speeds become without their accelerations b and f, and e,
    with which a displacement is an area minus e. Times are j times, speeds j times and positions j^2 times as large."""
    _, v0, a0, vf, af, v, a, j = map(Q, joint)
    s = -1 if down else 1
    u, b, w, f = s * v0 * j, s * a0, s * vf * j, s * af
    l, r = u - b * b / 2, w - f * f / 2
    if l > r or l == r and b < 0:                          # read backwards, which covers the same distance
        l, r, b, f = r, l, -f, -b
    return l, r, b, f, v * j, a, l * b - r * f + (b ** 3 - f ** 3) / 6


def edges(s):
    """[(p, q, x, starts)]: the times p + q sqrt(x) at which the possible times start or stop."""
    l, r, b, f, _, a, _ = s
    g = r - l + f * f                                      # the peak of the first level -f, squared if it is not held
    first = (-f - b, 2, g, True) if g <= a * a else (a + g / a - f - b, 0, Q(0), True)
    hollow = b * b - (r - l)
    if b <= 0 or hollow <= 0 or f <= 0 and f * f >= hollow:
        return [first]
    again = (b + f, 2, hollow, True)
    return [first, (b + f, -2, hollow, False), again] if f >= 0 and f * f >= hollow else [again]


def reaches(edge, t):
    p, q, x, _ = edge
    return sign(t - p, -q, x) >= 0


def possible(s, t):
    marks = edges(s)
    if len(marks) == 1:
        return reaches(marks[0], t)
    first, stop, again = marks
    return reaches(first, t) and (sign(stop[0] - t, stop[1], stop[2]) >= 0 or reaches(again, t))


def sqrt(x, bits):
    return Q(math.isqrt((x.numerator << 2 * bits) // x.denominator), 1 << bits)


def furthest(s, t, bits):
    """How far a motion of the possible time t gets, to about 2**-bits."""
    l, r, b, f, v, a, e = s
    short = lambda x: Q(x.numerator * (1 << bits) // x.denominator, 1 << bits)

    def half(gain):                                        # the switch and the hold of a ramp that gains this speed
        return (sqrt(gain, bits), Q(0)) if gain <= a * a else (a, gain / a - a)

    def level(y):
        z, k = min(y, a), max(y - a, Q(0))
        p, h = half(r - l + z * (z + k))
        return p, h, z, k

    whole = t - f + b
    low, high = -a, a + max(whole, Q(0))
    while high - low > Q(1, 1 << bits):
        mid = short((low + high) / 2)
        if mid in (low, high):
            break
        p, h, z, k = level(mid)
        low, high = (mid, high) if 2 * p + h + 2 * z + k <= whole else (low, mid)
    p, h, z, k = level(low)
    top, rest = r + z * (z + k), Q(0)
    if low > 0 and top > v:                                # a cruise at the speed limit
        (p, h), (z, k), top = half(v - l), half(v - r), v
        rest = whole - (2 * p + h + 2 * z + k)
    return ((top + l) * (2 * p + h) + (top + r) * (2 * z + k)) / 2 + v * rest - e


def blocked(joint, t, margin):
    """Whether no motion of the duration t ends within the margin of the target."""
    d, *_, j = map(Q, joint)
    t = Q(t)
    if not (possible(side(joint), t * j) and possible(side(joint, True), t * j)):
        return True
    fine = margin * j ** 2                                 # some hundred bits finer than the margin
    bits = 500 + max(0, fine.denominator.bit_length() - fine.numerator.bit_length()) if fine else 4500
    far = furthest(side(joint), t * j, bits) / j ** 2
    near = -furthest(side(joint, True), t * j, bits) / j ** 2
    return d > far + margin or d < near - margin


def within(edge, scale, low, high):
    """Two fractions in (low, high], if the edge lies there: one before the edge and one on its possible side."""
    p, q, x, starts = edge
    if not (sign(p - low * scale, q, x) > 0 and sign(high * scale - p, -q, x) >= 0):
        return None
    if not q or not x:
        return (low + p / scale) / 2, p / scale
    lo, hi, halvings = low, high, 0                        # shrink the step around the edge, until it has left the low end
    while halvings < 300 or lo == low:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sign(p - mid * scale, q, x) > 0 else (lo, mid)
        halvings += 1
    return lo, hi if starts else lo


def places(joint, t):
    """Durations in the step that ends at t: its end, one before every edge in it, and one at each edge."""
    low, high, found = Q(before(t)), Q(t), []
    if low < high:
        found = [within(edge, Q(joint[7]), low, high) for down in (False, True) for edge in edges(side(joint, down))]
        found = [pair for pair in found if pair]
    first = min([lo for lo, _ in found], default=high)     # no edge between the beginning of the step and this
    return {high, low + (first - low) / 2 ** 300} | {on for _, on in found}


def refused_rightly(joint, t, p, share=Q(1, 2)):
    """No motion of a duration in the step that ends at t comes within the margin for p of the target."""
    margin = share * reach(joint, p, t)
    return all(blocked(joint, place, margin) for place in places(joint, t))


def middle(joint, t):
    """What is left between the ramps that remove a0 and build up af at the full jerk: a joint, and its duration."""
    d, v0, a0, vf, af, v, a, j = map(Q, joint)
    b, f = abs(a0) / j, abs(af) / j
    first = v0 * b + a0 * b * b / 3
    last = vf * f - af * f * f / 3
    return (d - first - last, v0 + a0 * b / 2, Q(0), vf - af * f / 2, Q(0), v, a, j), Q(t) - b - f


def no_middle(joint, t, limit):
    """Whether the solver finds no middle within the limit. Its duration is exact, not a step."""
    inner, rest = middle(under(joint, Q(limit)), t)
    return rest < 0 or blocked(inner, rest, FINDS * reach(inner, Q(limit), rest))


def first_limit(joint, t):
    """The limit with which the solver is asked for a middle: halved while it stays at least what the jerk limit allows."""
    inner, rest = middle(joint, t)
    limit = Q(joint[6])
    while limit >= 2 * FLOOR and limit / 2 >= inner[7] * rest:
        limit /= 2
    return limit


# --- an answer -------------------------------------------------------------------------------------------

def phases(joint, t, row):
    """[(jerk, length)] of a row, in the units of the input."""
    _, _, a0, _, af, _, _, j = map(Q, joint)
    s, n, *words = row
    p, z, h, k = map(Q, words)
    b, f = s * a0, s * af
    rest = Q(t) * j - ((p - b) + h + (p + z) + k + (z + f))
    J = s * j
    if n == 1:
        parts = [(J, p - b), (0, h), (-J, p), (0, rest), (-J, z), (0, k), (J, z + f)]
    elif n == 0:
        assert h == 0, "a hold is given twice"
        parts = [(J, p - b), (0, rest), (-J, p + z), (0, k), (J, z + f)]
    else:
        assert k == 0, "a hold is given twice"
        parts = [(J, p - b), (0, h), (-J, p + z), (0, rest), (J, z + f)]
    return [(jerk, length / j) for jerk, length in parts]


def follow(joint, t, parts, late):
    """The end of the phases, after a check of every guarantee that they have alone."""
    _, v0, a0, vf, af, v, a, _ = map(Q, joint)
    x, u, b = Q(0), v0, a0
    fast = (1 + SLACK) * v
    assert sum(length for _, length in parts) == Q(t), "not the duration"
    for jerk, length in parts:
        assert length >= 0, "negative time"
        end = b + jerk * length
        assert max(abs(b), abs(end)) <= a, "acceleration limit"
        speeds = [u, u + b * length + jerk * length ** 2 / 2]
        if b * end < 0:                                    # the speed turns inside the phase
            speeds.append(u - b * b / (2 * jerk))
        assert max(map(abs, speeds)) <= fast, "speed limit"
        x += u * length + b * length ** 2 / 2 + jerk * length ** 3 / 6
        u, b = speeds[1], end
    assert b == af, "end acceleration"
    assert abs(u - vf) <= late, "end speed"
    return x


def drive(joint, t, row):
    return follow(joint, t, phases(joint, t, row), slip(joint, joint[6], t))


def check_whole(joint, t, p, m, low, high):
    given, joint, half = joint, under(joint, p), Q(p) / 2
    assert half <= FLOOR or half <= attained(joint, t), "more than the jerk limit lets it need"
    # Some motion makes the change of state in the step.
    j = Q(joint[7])
    sides = side(joint), side(joint, True)
    assert any(all(possible(s, x * j) for s in sides) for x in places(joint, t)), "no motion takes this long"
    x = (1 - Q(m)) * drive(joint, t, low) + Q(m) * drive(joint, t, high)
    assert abs(x - Q(joint[0])) <= 2 * reach(joint, Q(p), t), "misses the target"
    # Guarantees 8 and 9, of which 6 and 7 are a part: the margin is larger, and the limit no smaller.
    if half >= FLOOR and half >= abs(Q(joint[2])) and half >= abs(Q(joint[4])):
        assert refused_rightly(under(given, half), t, half, FINDS), "half the limit would do"
    assert no_middle(given, t, first_limit(given, t)), "there is a middle"


def check_apart(joint, t, p, m, low, high):
    d, v0, a0, vf, af, v, _, j = map(Q, joint)
    inner, rest = middle(joint, t)
    narrow, half = under(inner, Q(p)), Q(p) / 2
    assert rest >= 0, "no time for a middle"
    assert half <= FLOOR or half <= attained(inner, rest), "more than the jerk limit lets it need"
    assert all(possible(side(narrow, down), rest * j) for down in (False, True)), "no middle takes this long"
    late, last = slip(narrow, Q(p), rest), abs(af) / j
    first, final = [(-j if a0 >= 0 else j, abs(a0) / j)], [(j if af >= 0 else -j, last)]
    ends = []
    for row in (low, high):
        row = (row[0], row[1] - 3, *row[2:])
        drive(narrow, rest, row)
        ends.append(follow(joint, t, first + phases(narrow, rest, row) + final, late))
    x = (1 - Q(m)) * ends[0] + Q(m) * ends[1]
    course = SLACK * v * lasting(joint, t)
    assert abs(x - d) <= min(2 * reach(narrow, Q(p), rest) + late * last, 2 * course), "misses the target"
    if half >= FLOOR:                                      # guarantee 8, of which 6 is a part
        assert no_middle(joint, t, half), "half the limit would do"


def check_answer(joint, t, numbers):
    assert len(numbers) == 14, "malformed answer"
    p, m, *words = numbers
    p, m = float(p), float(m)
    assert 0 <= m <= 1, "weight"
    assert 0 < p <= joint[6], "not a limit"
    rows_ = []
    for sign_, part in ((-1, words[:6]), (1, words[6:])):
        row = int(part[0]), int(part[1]), *map(float, part[2:])
        assert row[0] == sign_ and row[1] in range(6) and all(map(math.isfinite, row[2:])), "malformed row"
        rows_.append(row)
    assert (rows_[0][1] < 3) == (rows_[1][1] < 3), "two forms"
    (check_whole if rows_[0][1] < 3 else check_apart)(joint, t, p, m, *rows_)


def check_line(numbers, tokens):
    *joint, t = numbers
    status, *rest = tokens
    valid = valid_joint(joint) and valid_duration(t)
    assert (status == INVALID) == (not valid), f"{status}: the input is {'valid' if valid else 'invalid'}"
    if status == "ok":
        check_answer(joint, t, rest)
    else:
        assert status in (INVALID, IMPOSSIBLE) and not rest, "malformed error"
        if status == IMPOSSIBLE:
            assert refused_rightly(joint, t, min(Q(joint[6]), attained(joint, t))), "refused a duration that is possible"
    return status


# --- cases ----------------------------------------------------------------------------------------------

def joint_case(rng, family):
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    v, a, j = {
        "ordinary": lambda: (log(-1, 1), log(-1, 1.5), log(0, 2.5)),
        "wide": lambda: (log(-6, 8.9), log(-6, 8.9), log(-6, 8.9)),
        "round": lambda: (rng.choice((0.5, 1.0, 2.0)), rng.choice((0.5, 1.0, 2.0)), rng.choice((1.0, 2.0, 4.0))),
    }[family]()
    while True:
        def part(limit):
            kind = rng.random()
            if kind < 0.15:
                return 0.0
            if kind < 0.25:
                return rng.choice((limit, -limit))
            if kind < 0.3:
                return rng.choice((1, -1)) * limit * log(-14, -6)
            if family == "round":
                return limit * rng.choice((-0.75, -0.5, -0.25, 0.25, 0.5, 0.75))
            return limit * rng.uniform(-1, 1)
        top = min(a, math.sqrt(2 * v * j))
        v0, a0 = part(v), part(top)
        vf, af = (v0, a0) if rng.random() < 0.15 else (part(v), part(top))
        if valid_joint((0.0, v0, a0, vf, af, v, a, j)):
            return v0, a0, vf, af, v, a, j


def small_case(rng):
    """A move of an ordinary size or less under limits near 1e9, and its duration."""
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    while True:
        size, t = log(-12, 2), log(-3, 1.5)
        part = lambda: rng.choice((0.0, 0.0, rng.uniform(-1, 1)))
        passing = rng.choice((0.0, 0.0, 0.0, rng.uniform(-1, 1) * log(-2, 4)))
        v0 = passing + part() * size / t
        vf = v0 + part() * size / t * log(-8, 0)
        a0, af = part() * size / t ** 2, part() * size / t ** 2
        q = v0, a0, vf, af, *(rng.choice((9e8, 9.9e8, log(7, 8.99))) for _ in range(3))
        if valid_joint((0.0, *q)):
            return (v0 * t + part() * size, *q, t)


def long_case(rng):
    """A long cruise under limits near 1e9 on the acceleration and the jerk, to a target next to the furthest or well past it."""
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    v, t = log(-6, 3), rng.choice((7000.0, log(0, 3.8)))
    v0, vf = (rng.choice((0.0, 0.0, rng.uniform(-1, 1))) * v for _ in range(2))
    share = 1 + rng.choice((1, -1)) * rng.choice((0.0, log(-16, -8), log(-8, -1), 0.04, 0.2))
    return rng.choice((1, -1)) * share * v * t, v0, 0.0, vf, 0.0, v, *(rng.choice((9e8, 9.9e8, log(4, 8.99))) for _ in range(2)), t


def ramp_case(rng):
    """A small move under limits near 1e9 whose end accelerations are large but last for a small part of the time."""
    log = lambda lo, hi: 10.0 ** rng.uniform(lo, hi)
    while True:
        limits = tuple(rng.choice((9e8, 536870912.0, log(7, 8.95))) for _ in range(3))
        v, a, j = limits
        t = rng.choice((7000.0, 10.0, 1.0, log(-3, 3.8)))
        part = lambda: rng.choice((0.0, 1.0, 1.0)) * rng.choice((1, -1)) * log(0, 6.5)
        a0, af = part(), part()
        size = rng.choice((0.0, log(-9, 2), log(-9, 2)))
        speed = lambda x: rng.choice((0.0, x, x, x + rng.uniform(-1, 1) * size / t))
        v0, vf = speed(-a0 * abs(a0) / (2 * j)), speed(af * abs(af) / (2 * j))   # often at rest between the ramps
        q = v0, a0, vf, af, *limits
        if not valid_joint((0.0, *q)):
            continue
        inner, rest = middle((0.0, *q), t)
        if rest > 0:                                       # the target is that far from where the ramps alone would lead
            return (float(-inner[0]) + float(inner[1] + inner[3]) / 2 * float(rest) + rng.choice((1, -1)) * size, *q, t)


def number(edge, j):
    p, q, x, _ = edge
    return float((p + q * sqrt(Q(x), 200)) / j)


def fixed_cases(n=6000, seed=1):
    """(D, v0, a0, vf, af, V, A, J, T) with targets inside, near and outside what T reaches, and small moves under
    limits near 1e9, and long cruises under such limits."""
    rng = random.Random(seed)
    nan, inf = math.nan, math.inf
    ones = (1.0, 1.0, 1.0)
    out = [
        (0.0, 0.0, 0.0, 0.0, 0.0, *ones, 0.0), (0.0, 0.0, 0.0, 0.0, 0.0, *ones, -0.0), (0.0, 0.0, 0.0, 0.0, 0.0, *ones, 5e-324),
        (0.0, 0.0, 0.0, 0.0, 0.0, *ones, 7000.0), (0.0, 0.0, 0.0, 0.0, 0.0, *ones, math.nextafter(7000.0, inf)),
        (0.0, 0.0, 0.5, 0.0, 0.5, *ones, 0.0), (0.0, 0.0, 0.5, 0.0, 0.5, *ones, 1.0), (0.0, 0.0, 0.5, 0.0, 0.5, *ones, 2.0),
        (0.0, 0.0, 0.5, 0.0, 0.5, *ones, 4.0), (0.0, 0.0, -0.5, 0.0, -0.5, *ones, 2.0), (0.0, 0.0, -0.5, 0.0, 0.5, *ones, 1.0),
        (0.0, 0.0, -0.5, 0.0, 0.5, *ones, math.nextafter(1.0, 0)), (0.0, 0.0, -0.5, 0.0, 0.5, *ones, math.nextafter(1.0, 2)),
        (1.0, 0.5, 0.5, 0.0, 0.0, *ones, 3.0), (1.0, 1.0, 0.0, 1.0, 0.0, *ones, 1.0), (1.0, 1.0, 0.1, 1.0, 0.0, *ones, 9.0),
        (1.0, 0.9, 0.5, 0.0, 0.0, *ones, 9.0), (1.0, 0.0, 0.0, 0.9, -0.5, *ones, 9.0), (1.0, 0.0, 1.5, 0.0, 0.0, *ones, 9.0),
        (nan, 0.0, 0.0, 0.0, 0.0, *ones, 1.0), (0.0, 0.0, nan, 0.0, 0.0, *ones, 1.0), (0.0, 0.0, 0.0, 0.0, 0.0, *ones, nan),
        (0.0, 0.0, 0.0, 0.0, 0.0, *ones, -5e-324), (1.0, 0.0, 0.0, 0.0, 0.0, math.nextafter(L_LO, 0), 1.0, 1.0, 1.0),
        (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, L_HI, 1.0, 1.0), (1e300, 0.0, 0.0, 0.0, 0.0, *ones, 7000.0),
        (0.0, 0.0, 0.0, 0.0, 0.0, L_LO, L_LO, L_LO, 7000.0), (0.0, 0.0, 5e-324, 0.0, 0.0, *ones, 5e-324),
        (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 3.0, 1 / 3), (0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 3.0, math.nextafter(1 / 3, 1)),
        (1 / 54, 0.0, 0.0, 1 / 6, 1.0, 1.0, 1.0, 3.0, 1 / 3), (1 / 54, 0.0, 0.0, 1 / 6, 1.0, 1.0, 1.0, 3.0, math.nextafter(1 / 3, 1)),
        # The acceleration 1 is held until just after 2**-400, for which the motion goes 2**-801.
        (0.0, 0.0, 1.0, 2.0**-400, 1.0, 2.0, 2.0, 1.0, math.nextafter(2.0**-400, 1)),
        (2.0**-801, 0.0, 1.0, 2.0**-400, 1.0, 2.0, 2.0, 1.0, math.nextafter(2.0**-400, 1)),
        # A program that removes the start acceleration and stands still misses by the first number.
        (0.85, -16.0, 131072.0, 5e-5, 0.0, *(536870912.0,) * 3, 7000.0), (0.36, -1.0, 32768.0, 2.5e-5, 0.0, *(536870912.0,) * 3, 7000.0),
        (5e-8, -0.0625, 8192.0, 0.0, 0.0, *(536870912.0,) * 3, 10.0),
    ]
    big = 9e8, 9e8, 9e8
    out += [(d, v0, a0, vf, af, *big, t) for d, v0, a0, vf, af in (
        (1e-5, 0.0, 0.0, 0.0, 0.0), (-1e-5, 0.0, 0.0, 0.0, 0.0), (1e-12, 0.0, 0.0, 0.0, 0.0), (5e-6, 0.0, 0.0, 1e-5, 0.0),
        (1.0, 1.0, 0.0, 1.00001, 0.0), (1.00001, 1.0, 0.0, 1.0, 0.0), (0.0, 0.0, 0.0, 0.0, 0.0), (1e-300, 0.0, 0.0, 0.0, 0.0),
        (5e-324, 0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 1e-9, 0.0, 1e-9)) for t in (1.0, 1e-3, 7000.0)]
    while len(out) < n:
        if rng.random() < 0.3:
            out.append(small_case(rng))
            continue
        if rng.random() < 0.15:
            out.append(long_case(rng))
            continue
        if rng.random() < 0.2:
            out.append(ramp_case(rng))
            continue
        q = joint_case(rng, rng.choice(("ordinary",) * 6 + ("wide", "round", "round")))
        v0, a0, vf, af, v, a, j = q
        joint = (0.0, *q)
        sides = side(joint), side(joint, True)
        times = [number(edge, Q(j)) for s in sides for edge in edges(s)]
        whole = v / a + a / j
        t = rng.choice(times)
        t = rng.choice((t, math.nextafter(t, 0), math.nextafter(t, inf), t * (1 + 10.0 ** rng.uniform(-15, 0)),
                        t * (1 - 10.0 ** rng.uniform(-15, 0)), max(times) + whole * 10.0 ** rng.uniform(-3, 1),
                        max(times) + whole * 10.0 ** rng.uniform(-3, 1), max(times) + whole * 10.0 ** rng.uniform(-3, 1),
                        whole * 10.0 ** rng.uniform(-3, 1)))
        if not 0 <= t <= T_HI:
            continue
        d = v * t * rng.uniform(-1, 1)
        if all(possible(s, Q(t) * Q(j)) for s in sides) and rng.random() < 0.85:
            far = float(furthest(sides[0], Q(t) * Q(j), 300) / Q(j) ** 2)
            near = -float(furthest(sides[1], Q(t) * Q(j), 300) / Q(j) ** 2)
            d = rng.choice((near, far, near + (far - near) * rng.random(), near + (far - near) * rng.random()))
            size = float(min(Q(a), attained(joint, t))) * t * t + (abs(v0) + abs(vf)) * t
            d += rng.choice((0.0, 0.0, 1.0, -1.0)) * size * 10.0 ** rng.uniform(-17, -10)
        out.append((d, *q, t))
    return out


# --- files ----------------------------------------------------------------------------------------------

def read_cases(path):
    out = {}
    for _, (case_id, kind, *numbers) in rows(path, skip_input_comments=True):
        assert kind == "fixedgeneral" and case_id not in out and len(numbers) == 9, "bad case"
        out[case_id] = tuple(map(float, numbers))
    return out


def verdict(job):
    """(status, None) for a right answer, (None, why) for a wrong one."""
    case_id, case, tokens = job
    try:
        assert case is not None, "unknown or repeated case"
        return check_line(case, tokens), None
    except (AssertionError, ValueError) as error:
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
        print(f"{status:24} {count}")
    print(f"{len(expected)} cases, {len(failures)} failures")
    for failure in failures[:20]:
        print(failure)
    return bool(expected) and not failures


if __name__ == "__main__":
    if not __debug__:
        sys.exit("check_fixed_duration_general.py decides with assert: run it without -O")
    if sys.argv[1:2] == ["cases"]:
        for index, item in enumerate(fixed_cases(*map(int, sys.argv[2:4]))):
            print(f"g{index} fixedgeneral {' '.join(map(repr, item))}")
    elif len(sys.argv) == 4 and sys.argv[1] == "check":
        sys.exit(0 if check(*sys.argv[2:]) else 1)
    else:
        sys.exit(__doc__)
