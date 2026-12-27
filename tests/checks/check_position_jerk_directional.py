"""Cases and a checker for rattle/position_jerk_directional (docs/math.md, chapter 3).

    python tests/checks/check_position_jerk_directional.py cases [N [SEED]] > build/pjdirectional.txt
    python tests/checks/check_position_jerk_directional.py check CASES RESULTS
    python tests/checks/check_position_jerk_directional.py general CASES > build/pjdirectional_general.txt
                                    the cases with symmetric limits, as rows for position_jerk_general_cli
    python tests/checks/check_position_jerk_directional.py agree CASES RESULTS GENERAL_RESULTS
    python tests/checks/check_position_jerk_directional.py ruckig CASES > build/pjdirectional_moves.txt
                                    the moderate valid cases, for tests/ruckig
    python tests/checks/check_position_jerk_directional.py against CASES RESULTS RUCKIG
    python tests/checks/check_position_jerk_directional.py selftest
                                    wrong rows that `check` must refuse, and right ones that it must accept

Every number of an answer is read as the binary64 value it prints. A row is driven phase by phase in fractions, and
every clause on the motion is decided exactly, with no allowance but the ones of the spec: the proved ones are parts
of the row's pace (its two end speeds and its changes of speed), the tested ones smaller parts of its changes of speed
alone. The least time is not decided exactly: it is
compared with a reference of 100 digits that lists every profile of the closed form in both directions and takes the
shortest valid one (`least_time`). With symmetric limits the exact enclosure of the general solver's checker is used
as well (`agree`).

A row that takes less than the least time is the spec's answer next to a jump of the least time, or wrong
(`nearby`): the tests of the contract (specs/Jump.antt) are ported here term by term and decided in fractions.
"""
import math
import random
from decimal import Decimal, localcontext
from fractions import Fraction as Q

import parallel
import rowcheck
from common import INVALID, TOO_LONG, pjgeneral_bounds, pjgeneral_nearby, pjgeneral_replay
from phases import integrate

KIND = "pjdirectional"
ERRORS = (INVALID, TOO_LONG)
L_LO, L_HI = Q(1e-6), Q(10**9)
T_HI = Q(7000)
SLACK = Q(1, 2**41)                     # of the pace: speeds and the end (proved)
SHARE = Q(1, 2**46)                     # of the row's own changes of speed: the same (tested)
EPS, ETA = Q(1, 2**52), Q(1, 2**1074)   # of the duration: |T - T*| <= EPS T* + ETA / J
TINY = Q(1, 2**1022)
PRECISION = 100
NEARBY = []                             # the targets of the rows that `check_line` took as answers next to a jump
ROOT_EPS, VALID_TOL = Decimal("1e-60"), Decimal("1e-40")    # parts of the sizes of the terms compared
REFERENCE_ERROR = Decimal("1e-30")      # relative, what the reference of T* may be off by


def require(ok, message):
    if not ok:
        raise ValueError(message)


# --- the spec ------------------------------------------------------------------------------------------

def valid(case):
    """Finite words, limits in their ranges, both states within the limits, both directional conditions."""
    if len(case) != 10 or not all(math.isfinite(x) for x in case):
        return False
    _, u, b, w, f, lo, hi, n, p, j = map(Q, case)
    if not all(L_LO <= x < L_HI for x in (-lo, hi, -n, p, j)):
        return False
    if not (lo <= u <= hi and lo <= w <= hi and n <= b <= p and n <= f <= p):
        return False
    return all(2*j*lo <= 2*j*x + y*abs(y) <= 2*j*hi for x, y in ((u, b), (w, -f)))


def mirror(case):
    d, u, b, w, f, lo, hi, n, p, j = case
    return -d, -u, -b, -w, -f, -hi, -lo, -p, -n, j


def poly_roots(coeffs, lo, hi):
    """The real roots in [lo, hi], split at the roots of the derivative so that a touching root is found too.
    A value counts as zero when it is below ROOT_EPS of the sum of the sizes of its terms."""
    if len(coeffs) == 2:
        if coeffs[0]:
            x = -coeffs[1] / coeffs[0]
            if lo <= x <= hi:
                yield x
        return

    def value(x):
        y = size = coeffs[0]
        for c in coeffs[1:]:
            y, size = y * x + c, abs(size * x) + abs(c)
        return y, size

    def zero(pair):
        return abs(pair[0]) <= ROOT_EPS * pair[1]

    derivative = [c * (len(coeffs) - i - 1) for i, c in enumerate(coeffs[:-1])]
    left, f = lo, value(lo)
    if zero(f):
        yield lo
    for right in (*sorted(poly_roots(derivative, lo, hi)), hi):
        if right <= left:
            continue
        g = value(right)
        if zero(g):
            yield right
        elif not zero(f) and f[0] * g[0] < 0:
            lower, upper = left, right
            for _ in range(700):
                mid = (lower + upper) / 2
                if mid == lower or mid == upper:
                    break
                if value(mid)[0] * f[0] > 0:
                    lower = mid
                else:
                    upper = mid
            yield (lower + upper) / 2
        left, f = right, g


def upper_times(d, v0, a0, vf, af, v, a, a2):
    """The durations of all profiles for jerk 1 that go up first: the acceleration rises to a peak p <= a, may
    hold it for h, falls to a trough -z >= -a2, may hold it for k, and rises to af; or the same with a cruise
    at the speed v between the two halves of the fall. left and right are the speeds at acceleration zero when
    the ends are continued, and w the distance between those two points. The arguments are fractions, so the
    one-ramp case is decided exactly. Every other comparison allows VALID_TOL of the sizes of the terms
    compared, so a profile on the edge of its conditions is listed."""
    left, right = v0 - a0*a0/2, vf - af*af/2
    w = d + left*a0 - right*af + (a0**3 - af**3)/6
    c = right - left
    one_ramp = c == 0 and w == 0 and af >= a0

    def dec(x):
        return Decimal(x.numerator) / Decimal(x.denominator)

    a0, af, v, a, a2, left, right, w, c = map(dec, (a0, af, v, a, a2, left, right, w, c))
    found = []

    def least(*terms):
        """Whether the sum of the terms is at least zero, up to the tolerance."""
        return sum(terms) >= -VALID_TOL * sum(map(abs, terms))

    def offer(p, z, hold_p, hold_z):
        """hold_p and hold_z are the terms whose sums are a (or a2) times the holds."""
        if not (least(p, -a0) and least(z, af) and least(p, z) and least(a, -p) and least(a2, -z)
                and least(*hold_p) and least(*hold_z)):
            return
        h, k = sum(hold_p) / a, sum(hold_z) / a2
        if p >= 0 and z >= 0 and not least(v, -left, -p*p, -p*h):
            return
        found.append(2*(p + z) + h + k + af - a0)

    zero = Decimal(0)
    if one_ramp:
        found.append(af - a0)
    for x in poly_roots([1, 0, 4*(left + right), -4*w, -c*c], zero, a + a2):
        if x > 0:
            offer((x + c/x)/2, (x - c/x)/2, [zero], [zero])                         # no hold: x = p + z
    for z in poly_roots([1, 2*a, a*a + 2*right, 4*a*right, (left + right)*(a*a + c) - 2*a*w], -a, a2):
        offer(a, z, [right, z*z, -left, -a*a], [zero])                              # the peak held
    for p in poly_roots([1, 2*a2, a2*a2 + 2*left, 4*a2*left, (left + right)*(a2*a2 - c) - 2*a2*w], -a2, a):
        offer(p, a2, [zero], [left, p*p, -right, -a2*a2])                           # the trough held
    constant = a2*a*a*left - a2*left*left + a*a2*a2*right - a*right*right - 2*a*a2*w
    for m in poly_roots([a + a2, a*a2*(a + a2), constant], min(left, right), v):
        offer(a, a2, [m, -left, -a*a], [m, -right, -a2*a2])                         # both held: m is the top speed

    def ramp(gap, limit):
        return 2*gap.sqrt() if gap <= limit*limit else limit + gap/limit

    rise, fall = ramp(v - left, a), ramp(v - right, a2)
    if least(w, -(v + left)*rise/2, -(v + right)*fall/2):
        found.append(rise + fall + (w - ((v + left)*rise + (v + right)*fall)/2) / v + af - a0)
    return found


def least_time(case):
    """T* of a valid case as a Decimal of PRECISION digits: the shortest profile of either direction."""
    d, u, b, w, f, lo, hi, n, p, j = map(Q, case)
    if d == 0 and u == w and b == f:
        return Decimal(0)
    with localcontext() as context:
        context.prec = PRECISION
        times = []
        for k in (case, mirror(case)):
            d, u, b, w, f, lo, hi, n, p, j = map(Q, k)
            times += upper_times(d*j*j, u*j, b, w*j, f, hi*j, p, -n)
        require(times, "the reference finds no profile")
        return max(min(times), Decimal(0)) / (Decimal(j.numerator) / Decimal(j.denominator))


def as_decimal(x):
    with localcontext() as context:
        context.prec = PRECISION
        return Decimal(x.numerator) / Decimal(x.denominator)


# --- a row ---------------------------------------------------------------------------------------------

def phases(case, fields):
    """The phases of a row, as (seconds, jerk)."""
    _, _, b, _, f, _, _, _, _, j = case
    sign, p, z, h, k, c = fields
    require(sign in (1, -1), "the sign is not +1 or -1")
    require(c >= 0, "negative cruise")
    middle = [(p, -1), (c, 0), (z, -1)] if c > 0 else [(p + z, -1)]
    return [(t / j, sign * j * s) for t, s in [(p - sign*b, 1), (h, 0), *middle, (k, 0), (z + sign*f, 1)]]


def pace(case, fields):
    """The pace of the contract: the speeds at the two ends of the row and every change of its speed, added up
    without sign, which is the integral of |a| for a row whose first acceleration `p` is not negative. The last part
    only matters for underflow. No limit enters it, and no acceleration that the row only starts or ends at."""
    _, u, b, w, f, _, _, _, _, j = case
    sign, p, z, h, k, c = fields
    b, f = sign * b, sign * f
    whole = (p - b) + h + (p + z) + c + k + (z + f)
    done = abs(p)*(p + h) + abs(z)*(z + k) + (f*abs(f) - b*abs(b)) / 2
    return abs(u) + abs(w) + (done + 2*TINY*(abs(p) + abs(z) + whole + TINY)) / j


def changes(case, fields):
    """Every change of speed along the row, added up without sign: the integral of |a|. No limit enters it, and no
    acceleration that the row only passes through."""
    _, _, acc, _, _, _, _, _, _, j = case
    total = 2 * TINY * TINY / j
    for t, slope in phases(case, fields):
        end = acc + slope * t
        if acc * end < 0:
            total += (acc*acc + end*end) / (2 * abs(slope))
        else:
            total += abs(acc + end) * t / 2
        acc = end
    return total


def replay(case, fields, tested=True):
    """Drives a row in fractions and checks the clause `Safe`, whose allowances are parts of the pace, and with
    `tested` also a second bound, which is a smaller part of the row's changes of speed alone.
    Returns the duration."""
    d, u, b, w, f, lo, hi, n, p, j = case
    proved = SLACK * pace(case, fields)
    real = changes(case, fields)
    allowed = min(proved, SHARE * real) if tested else proved
    x, vel, acc, time = Q(0), u, b, Q(0)
    for t, _, x, vel, acc, turn in integrate(phases(case, fields), x, vel, acc):
        require(t >= 0, "negative phase duration")
        require(turn is None or lo - allowed <= turn <= hi + allowed, "velocity outside its limits inside a phase")
        time += t
        require(n <= acc <= p, "acceleration outside its limits")
        require(lo - allowed <= vel <= hi + allowed, "velocity outside its limits")
    require(acc == f, "the final acceleration is not the target's")
    require(abs(vel - w) <= proved, "the final velocity is off by more than 2^-41 of the pace")
    span = time + TINY / j
    require(abs(x - d) <= proved * span, "the final position is off by more than 2^-41 of the pace")
    if tested:
        require(abs(vel - w) <= SHARE * real, "the final velocity is off by more than 2^-46 of the row's changes of speed")
        require(abs(x - d) <= SHARE * (abs(u) + real) * span,
                "the final position is off by more than 2^-46 of the row's own speeds")
    return time


# --- next to a jump of the least time (spec, "a target next to a jump") ---------------------------------
# The tests of rattle/position_jerk_directional/specs/Jump.antt and of the model, term by term. A side is
# (asked, l, r, b, f, a, a', v, v'), as `prepared` makes it.

def _atleast(q, s, w):
    """Whether q + s sqrt(w) >= 0, as the model decides it."""
    if 0 <= q:
        return True if 0 <= s else s*s*w <= q*q
    return q*q <= s*s*w if 0 <= s else False


def _hollow(l, r, b):
    return b*b - (r - l)


def _hill(l, r, b):
    return not b <= 0 and not _hollow(l, r, b) <= 0


def _low_start(l, r, b, f):
    return _hollow(l, r, b) <= f*f if _hill(l, r, b) else True


def _edge_ge(w, l, r, p, s, g):
    m = r + g
    return _atleast((m + l)*p - w, s*(m + r), g)


def _ramp_ge(w, l, r, y):
    m = r + y*y
    return _atleast((m + r)*y - w, m + l, r - l + y*y)


def _area_ge(w, l, r, a, a2, y):
    if y <= a2:
        if r - l + y*y <= a*a:
            return _ramp_ge(w, l, r, y)
        return 2*a*w <= (l + r + y*y)*(a*a + (r - l) + y*y) + 2*a*y*(r + r + y*y)
    m = r + a2*y
    if r - l + a2*y <= a*a:
        return _atleast(Q(1, 2)*(m + r)*(a2 + y) - w, m + l, r - l + a2*y)
    return 2*a*w <= (m + l)*(a*a + (r - l) + a2*y) + (m + r)*a*(a2 + y)


def _gap_ge(w, l, r, a2, b):
    g = _hollow(l, r, b)
    m = r + g
    if g <= a2*a2:
        return _edge_ge(w, l, r, b, Q(1), g)
    return 2*a2*w <= 2*a2*(m + l)*b + (m + r)*(a2*a2 + g)


def _start_ge(w, l, r, a, a2, b, f):
    return _area_ge(w, l, r, a, a2, -f) if _low_start(l, r, b, f) else _gap_ge(w, l, r, a2, b)


def _ramp_end(w, l, r, b):
    return _edge_ge(w, l, r, b, Q(-1), _hollow(l, r, b)) if _hill(l, r, b) else _ramp_ge(w, l, r, Q(0))


def _back(l, r, b):
    return not (l <= r and 0 <= b) if r <= l else False


def _prepared(d, u, b, w, f, lo, hi, n, p, j):
    l = 9*(j*u) - Q(9, 2)*(b*b)
    r = 9*(j*w) - Q(9, 2)*(f*f)
    return (27*(j*j*d) + 3*(l*b - r*f) + Q(9, 2)*(b*b*b - f*f*f), l, r, 3*b, 3*f, 3*p, -(3*n), 9*(j*hi), -(9*(j*lo)))


def _oriented(s):
    return (s[0], s[2], s[1], -s[4], -s[3], s[6], s[5], s[7], s[8]) if _back(s[1], s[2], s[3]) else s


def _other(s):
    q = s[3]*(s[1] + s[1] + s[3]*s[3]) - s[4]*(s[2] + s[2] + s[4]*s[4]) - s[0]
    m, n = -(s[1] + s[3]*s[3]), -(s[2] + s[4]*s[4])
    if _back(m, n, -s[3]):
        return (q, n, m, s[4], s[3], s[5], s[6], s[8], s[7])
    return (q, m, n, -s[3], -s[4], s[6], s[5], s[8], s[7])


def _falls(l, r, a, f):
    m = r + f*f
    if not r - l + f*f <= a*a:
        return not f*a <= 2*m
    return not _atleast(2*m, -f, r - l + f*f)


def _ebbs(l, r, a2, b):
    h = _hollow(l, r, b)
    m = 2*(r + h)
    return not _atleast(m, b, h) if h <= a2*a2 else not 0 <= m + b*a2


def _starts_held(l, r, a, f):
    return not r - l + f*f <= a*a


def _held_top(w, l, r, a):
    d = Q(1, 16)*a*a - r
    return 0 <= d and _atleast(Q(1, 32)*(a*a*a*a + 32*a*a*l + 8*a*a*r - 32*l*l) - 2*a*w, 2*a*d, d)


def _ramp_top(w, l, r):
    s = l + r
    n = 4*s*s - 3*(r - l)*(r - l)
    return s <= 0 and 0 <= n and w <= 0 and _atleast(27*w*w + 32*s*s*s - 6*s*n, n, n)


def _sharp_held(l, r, a, f):
    j = a*a - (r - l)
    return (not Q(1, 16)*a*a - r <= 0 and 0 <= f*f - Q(1, 2)*a*f + r and not 4*f <= a
            and (j <= 0 or not _atleast(j + r, -(Q(1, 2)*a), j) or not _atleast(-a, Q(4), j)))


def _unturned(l, r, g, x, q):
    return _atleast(2*(r + g), -x, q) and not _atleast(r - l + 2*g, -(4*x), q)


def _sharp_ramp(l, r, a, b, f):
    h, j = _hollow(l, r, b), a*a - (r - l)
    return (not r - l <= 0 and not 4*(l + r)*(l + r) - 3*(r - l)*(r - l) <= 0
            and (_unturned(l, r, j, a, j) if _starts_held(l, r, a, f) else _unturned(l, r, f*f, f, r - l + f*f))
            and (not _hill(l, r, b) or not _atleast(r + h, -(Q(1, 2)*b), h) or not _atleast(-(b*b + h), 4*b, h)))


def _beyond(s, t):
    """The kind of motion of one direction that ends between the displacement of t and that of s, with that of s strictly
    beyond it, or None."""
    w, l, r, b, f, a, a2 = s[:7]
    if (_low_start(l, r, b, f) and _falls(l, r, a, f) and not _start_ge(w, l, r, a, a2, b, f)
            and _start_ge(t[0], t[1], t[2], t[5], t[6], t[3], t[4])):
        return "the direct motion"
    if (_hill(l, r, b) and (0 <= f or f*f <= _hollow(l, r, b)) and _ebbs(l, r, a2, b) and not _gap_ge(w, l, r, a2, b)
            and _gap_ge(t[0], t[1], t[2], t[6], t[3])):
        return "the first motion after the gap"
    if (_hill(l, r, b) and 0 <= f and _hollow(l, r, b) <= f*f and not _ramp_end(w, l, r, b)
            and _ramp_end(t[0], t[1], t[2], t[3])):
        return "the last motion before the gap"
    if (not f <= 0 and _low_start(l, r, b, f) and _starts_held(l, r, a, f) and _sharp_held(l, r, a, f)
            and not _held_top(w, l, r, a) and _held_top(t[0], t[1], t[2], t[5])):
        return "a crest with the peak held"
    if (not f <= 0 and _low_start(l, r, b, f) and not a*a - (r - l) <= 0 and _sharp_ramp(l, r, a, b, f)
            and not _ramp_top(w, l, r) and _ramp_top(t[0], t[1], t[2])):
        return "a crest"
    if 0 <= f and r <= l and not _hill(l, r, b) and not 0 <= r and not w <= 0 and t[0] <= 0:
        return "a single ramp through zero"
    return None


def spec_jumps(d, e, state):
    """`jumps d e` of the contract, for fractions: the kind of the listed motion that ends between e and d, with d strictly
    beyond it, or None."""
    s, t = _oriented(_prepared(d, *state)), _oriented(_prepared(e, *state))
    return _beyond(s, t) or _beyond(_other(s), _other(t))


def neighbours(x, room):
    """The binary64 numbers other than x within `room` of it, nearest first. More than 4096 a side are not looked at."""
    for way in (math.inf, -math.inf):
        e = x
        for _ in range(4096):
            e = math.nextafter(e, way)
            if not math.isfinite(e) or abs(Q(e) - Q(x)) > room:
                break
            yield e


def nearby(case, fields, time, best, size=None):
    """Raises ValueError unless the row, which `Safe` admits for the case and which takes `time`, is the spec's answer
    next to a jump of the least time: the least time `best` of the case is longer by 2^-10 of the row's time, and there
    is a number e for which all of this holds. `jumps d e`; e is a rounding error of the positions away (2^-49 of their
    sizes, which add up to `size`, and 2^-10 of |d|) and within the end tolerance of the row; a number x next to e has
    `jumps x e` and a least time longer by 2^-10 too; the row is the exact answer for e."""
    d, *state = case
    j = state[-1]
    with localcontext() as context:
        context.prec = PRECISION
        probe = as_decimal((1 + Q(1, 2**10)) * time) * (1 + REFERENCE_ERROR)
        require(best >= probe, f"the duration {float(time)!r} is not the least one {float(best)!r} up to rounding, "
                               "and the least time is not longer by 2^-10 of it")
        size = abs(d) if size is None else size
        room = min(Q(1, 2**49) * size, Q(1, 2**10) * abs(d), SLACK * pace(case, fields) * (time + TINY / j))
        problems = []
        for e in neighbours(float(d), room):
            other = (Q(e), *state)
            try:
                stage = 0
                require(spec_jumps(d, Q(e), state), "no listed motion ends between the target and a number within a "
                                                    "rounding error of it, with the target strictly beyond")
                stage = 1
                sides = [x for x in (math.nextafter(e, math.inf), math.nextafter(e, -math.inf))
                         if spec_jumps(Q(x), Q(e), state)]
                require(sides, "the listed motion ends on no side of the number that the row could stand for")
                stage = 2
                require(replay(other, fields) == time, "the row has another duration for the nearby number")
                least = least_time(other)
                stage = 3
                require(any(least_time((Q(x), *state)) >= probe for x in sides),
                        "the least time hardly jumps at the number that the row stands for")
                stage = 4
                require(least <= Decimal(7000) * (1 + REFERENCE_ERROR), "the nearby number takes more than 7000 s")
                require(abs(as_decimal(time) - least) <= least * (as_decimal(EPS) + REFERENCE_ERROR) + as_decimal(ETA) / as_decimal(j),
                        "the duration is not the least one of the nearby number")
                require(least > 0 or time == 0, "the nearby number is the start, and the row takes time")
                return Q(e)
            except ValueError as problem:
                problems.append((stage, -len(problems), problem))
        require(problems, "the row takes less than the least time, and no number within a rounding error of the target "
                          "and the end tolerance of the row could stand for it")
        raise max(problems)[2]      # of the number that got furthest, and of these the nearest


def check_line(case, words, reference=None, size=None):
    """Raises ValueError unless the result row is what the spec allows for the case. Returns the duration. `size` is
    |p0| + |pf| of the positions that the displacement was taken from, |D| without it."""
    require(len(words) == 7, "a result has a status and six fields")
    status, fields = words[0], words[1:]
    if not valid(case):
        require(status == INVALID and fields == ["0"] * 6, f"expected {INVALID}")
        return None
    require(status in ("ok", TOO_LONG), "unknown status or a refusal of a valid input")
    exact = tuple(map(Q, case))
    best = least_time(exact) if reference is None else reference
    j = as_decimal(exact[-1])
    limit = Decimal(7000)
    if status == TOO_LONG:
        require(fields == ["0"] * 6, "a refusal has no fields")
        require(best > limit * (1 - REFERENCE_ERROR), "refused, but the least time is at most 7000 s")
        return None
    values = [float(x) for x in fields]
    require(all(math.isfinite(x) for x in values), "a field is not finite")
    row = tuple(map(Q, values))
    time = replay(exact, row, tested=False)
    with localcontext() as context:
        context.prec = PRECISION
        allowed = best * (as_decimal(EPS) + REFERENCE_ERROR) + as_decimal(ETA) / j
        if as_decimal(time) < best - allowed:
            # Also where the target itself takes more than 7000 s: the number that the row stands for must not.
            nearby(exact, row, time, best, size)
            NEARBY.append(float(case[0]))
            return time
        require(best <= limit * (1 + REFERENCE_ERROR), f"expected {TOO_LONG}")
        require(as_decimal(time) - best <= allowed, f"the duration {float(time)!r} is not the least one {float(best)!r} up to rounding")
        require(best > 0 or time == 0, "a state that is already the target must take no time")
    replay(exact, row)
    return time


# --- cases ---------------------------------------------------------------------------------------------

def state(rng, lo, hi, n, p, j, rest=0.0):
    """A state within the limits whose acceleration can be removed in time (up to rounding of the square root)."""
    if rng.random() < rest:
        return 0.0, 0.0
    u = rng.uniform(lo, hi)
    return u, rng.uniform(-min(-n, math.sqrt(2*j*(u - lo))), min(p, math.sqrt(2*j*(hi - u))))


def move(rng, d, lo, hi, n, p, j, rest=0.0):
    u, b = state(rng, lo, hi, n, p, j, rest)
    w, back = state(rng, lo, hi, -p, -n, j, rest)      # the target read backwards: its acceleration is -af
    return d, u, b, w, -back, lo, hi, n, p, j


def log_uniform(rng, lo, hi):
    return math.exp(rng.uniform(math.log(lo), math.log(hi)))


def edge_cases():
    yield "rest", (1, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    yield "rest_wide_back", (1, 0, 0, 0, 0, -2, 1, -3, 1, 1)
    yield "rest_behind", (-1, 0, 0, 0, 0, -2, 1, -3, 1, 1)
    yield "cruise_slow_brake", (10, 0, 0, 0, 0, -1, 1, -0.5, 2, 1)
    yield "cruise_slow_brake_behind", (-10, 0, 0, 0, 0, -1, 1, -0.5, 2, 1)
    yield "over_speed_distance", (9, 0, 0, 0, 0, -1, 1, -0.5, 2, 1)
    yield "there", (0, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    yield "there_moving", (0, 0.5, 0.25, 0.5, 0.25, -1, 1, -1, 1, 1)
    yield "moving", (1, 0.5, 0.2, -0.3, -0.1, -1, 1, -1, 1, 1)
    yield "long", (1e12, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    yield "just_7000", (7000 - 2, 0, 0, 0, 0, -1, 1, -1, 1, 1)           # T* = 7000 exactly
    yield "above_7000", (math.nextafter(7000 - 2, 1e9), 0, 0, 0, 0, -1, 1, -1, 1, 1)
    yield "below_7000", (math.nextafter(7000 - 2, 0), 0, 0, 0, 0, -1, 1, -1, 1, 1)
    # The trough is held and the peak is not: the case that symmetric limits do not have.
    yield "held_trough", (3, 0, 0, 0, 0, -50, 50, -0.125, 8, 1)
    yield "held_trough_behind", (-3, 0, 0, 0, 0, -50, 50, -8, 0.125, 1)
    yield "held_peak", (3, 0, 0, 0, 0, -50, 50, -8, 0.125, 1)
    yield "both_held", (40, 0, 0, 0, 0, -50, 50, -0.25, 0.5, 4)
    yield "both_held_cruise", (400, 0, 0, 0, 0, -2, 3, -0.25, 0.5, 4)
    # Small moves under limits near 1e9: an allowance relative to a limit would let a row stand still.
    huge = 999999999.9999999
    for k in (10, 20, 40, 60, 200, 900):
        yield f"small_2^-{k}", (2.0**-k, 0, 0, 0, 0, -huge, huge, -huge, huge, huge)
        yield f"small_behind_2^-{k}", (-(2.0**-k), 0, 0, 0, 0, -huge, 9e8, -8e8, huge, 7e8)
        yield f"small_slow_jerk_2^-{k}", (2.0**-k, 0, 0, 0, 0, -huge, huge, -huge, huge, 1e-6)
    yield "small_speed_change", (0, 0, 0, 1e-14, 0, -5e8, 5e8, -5e8, 5e8, 5e8)
    yield "small_acceleration_change", (0, 0, 0, 0, 1e-14, -5e8, 5e8, -5e8, 5e8, 5e8)
    yield "small_from_speed", (1e-9, 1e-7, 0, 1e-7, 0, -huge, huge, -huge, huge, 1.0)
    yield "least_limits", (1e-6, 0, 0, 0, 0, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6)
    yield "on_limits", (1, 1, 0, 1, 0, -1, 1, -1, 1, 1)
    yield "on_limits_back", (-1, -2, 0, -2, 0, -2, 1, -1, 1, 1)
    yield "from_limit_to_limit", (0.5, -2, 0, 1, 0, -2, 1, -3, 1, 2)
    yield "accelerations_on_limits", (2, 0, 1, 0.5, -3, -2, 1.5, -3, 1, 4)
    # Invalid inputs, each by one rule.
    good = (1, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    for name, at, value in (
            ("v_min_positive", 5, 1), ("v_min_zero", 5, 0), ("a_min_positive", 7, 1), ("a_min_zero", 7, 0),
            ("v_max_1e9", 6, 1e9), ("v_min_1e9", 5, -1e9), ("a_max_1e9", 8, 1e9), ("a_min_1e9", 7, -1e9),
            ("jerk_1e9", 9, 1e9), ("jerk_zero", 9, 0), ("jerk_negative", 9, -1), ("jerk_small", 9, 9e-7),
            ("v_max_small", 6, 9.99e-7), ("a_min_small", 7, -9.99e-7), ("v0_above", 1, math.nextafter(1, 2)),
            ("v0_below", 1, math.nextafter(-1, -2)), ("vf_above", 3, math.nextafter(1, 2)),
            ("a0_above", 2, math.nextafter(1, 2)), ("a0_below", 2, math.nextafter(-1, -2)),
            ("af_below", 4, math.nextafter(-1, -2)), ("af_above", 4, math.nextafter(1, 2))):
        yield "invalid_" + name, good[:at] + (value,) + good[at + 1:]
    yield "invalid_start_turns_over", (1, 0.75, 1, 0, 0, -1, 1, -1, 1, 1)        # 0.75 + 1/2 > 1
    yield "start_turns_on_limit", (1, 0.5, 1, 0, 0, -1, 1, -1, 1, 1)             # 0.5 + 1/2 = 1
    yield "invalid_start_turns_under", (1, -0.75, -1, 0, 0, -1, 1, -1, 1, 1)
    yield "invalid_end_turns_over", (1, 0, 0, 0.75, -1, -1, 1, -1, 1, 1)         # came down from above 1
    yield "end_turns_on_limit", (1, 0, 0, 0.5, -1, -1, 1, -1, 1, 1)
    yield "invalid_end_turns_under", (1, 0, 0, -0.75, 1, -1, 1, -1, 1, 1)
    yield "largest_limits", (1, 0, 0, 0, 0, -huge, huge, -huge, huge, huge)
    yield "least_limit_edge", (1e-9, 0, 0, 0, 0, -1e-6, 1e-6, -1e-6, 1e-6, 1e-6)
    # Next to a jump of the least time (the spec, "a target next to a jump"). A single ramp from zero ends at 7/6
    # after 1 s, and the target is the number below: with symmetric limits, where `agree` reads the answer too, and with
    # a lower acceleration limit so small that the exact target takes more than 7000 s. Then a crest at -29/6 after
    # 3 s, where the target is the number at it, which takes 5.32 s exactly: both solvers list crests.
    below = math.nextafter(7 / 6, 0)
    yield "near_single_ramp", (below, 1, 0, 1.5, 1, -10, 10, -3, 3, 1)
    yield "near_exact_too_long", (below, 1, 0, 1.5, 1, -10, 10, -0.0002, 3, 1)
    yield "near_crest", (-29 / 6, -3, 0, 0.5, 1, -10, 10, -3, 3, 1)


def random_case(rng):
    kind = rng.choice(("moderate",) * 6 + ("symmetric",) * 3 + ("lopsided",) * 4 + ("rest",) * 2 + ("standing",) * 3
                      + ("wide",) * 3 + ("small",) * 2 + ("slow",) + ("near",) + ("broken",))
    if kind in ("moderate", "symmetric", "rest", "near", "broken"):
        hi, p, j = rng.uniform(0.5, 5), rng.uniform(0.3, 5), rng.uniform(0.5, 20)
        lo, n = (-hi, -p) if kind == "symmetric" else (-rng.uniform(0.5, 5), -rng.uniform(0.3, 5))
        d = rng.uniform(-12, 12) if kind != "near" else rng.uniform(-0.05, 0.05)
        case = move(rng, d, lo, hi, n, p, j, rest=1.0 if kind == "rest" else 0.1)
        if kind == "broken":        # one word moved; most of these are invalid
            at = rng.randrange(1, 10)
            case = case[:at] + (case[at] * rng.choice((-1, 1.5, 3, 0)),) + case[at + 1:]
        return kind, case
    if kind == "lopsided":          # one acceleration limit far below the other, so the trough or the peak is held
        big, low = rng.uniform(1, 50), log_uniform(rng, 1e-3, 0.5)
        p, n = (big, -low) if rng.random() < 0.5 else (low, -big)
        hi, lo, j = log_uniform(rng, 0.1, 100), -log_uniform(rng, 0.1, 100), rng.uniform(0.5, 20)
        return kind, move(rng, rng.uniform(-12, 12) * rng.choice((0.01, 1, 30)), lo, hi, n, p, j, rest=0.4)
    if kind == "wide":
        lo, hi, n, p, j = (s * log_uniform(rng, 1e-6, 9.9e8) for s in (-1, 1, -1, 1, 1))
        d = rng.choice((-1, 1)) * log_uniform(rng, 1e-12, 1e6)
        return kind, move(rng, d, lo, hi, n, p, j, rest=0.5)
    if kind == "standing":          # a short move between two standing accelerations: little speed, much acceleration
        while True:
            lo, hi, n, p, j = (s * log_uniform(rng, 1e-3, 9e8) for s in (-1, 1, -1, 1, 1))
            b = rng.uniform(n, p) * rng.choice((1, 1, 1e-3, 1e-6))
            f = b * (1 + rng.choice((0, 0, 1e-3, 1e-7, -1e-7, 1e-12, -1e-3)))
            t = log_uniform(rng, 1e-12, 1e-2) * max(abs(b), 1e-9) / j
            u = rng.uniform(lo, hi) * rng.choice((0, 1e-9, 1e-3, 0.5))
            w = u + b * t * rng.uniform(0.2, 3)
            case = ((u + w) / 2 * t * rng.uniform(0.2, 3) * rng.choice((1, 1, 1, -1)), u, b, w, f, lo, hi, n, p, j)
            if valid(case) or rng.random() < 0.05:
                return kind, case
    if kind == "small":             # a small move under limits near 1e9
        lo, hi, n, p = (s * rng.uniform(1e8, 9.99e8) for s in (-1, 1, -1, 1))
        j = rng.choice((rng.uniform(1e8, 9.99e8), log_uniform(rng, 1e-6, 1e9)))
        d = rng.choice((-1, 1)) * 2.0 ** -rng.randint(10, 70)
        u, w = (rng.choice((0.0, 0.0, 1e-9, -1e-9, 1e-12)) for _ in range(2))
        return kind, (d, u, 0.0, w, 0.0, lo, hi, n, p, j)
    hi, lo = log_uniform(rng, 1e-6, 1e-2), -log_uniform(rng, 1e-6, 1e-2)    # slow: near and above 7000 s
    reach = (hi if rng.random() < 0.5 else lo) * 7000
    return kind, (reach * rng.uniform(0.9, 1.1), 0.0, 0.0, 0.0, 0.0, lo, hi, -1.0, 2.0, 5.0)


def cases(count=4000, seed=20261225):
    rng = random.Random(seed)
    for name, case in edge_cases():
        yield name, tuple(float(x) for x in case)
    for i in range(count):
        kind, case = random_case(rng)
        yield f"{kind}_{i:05d}", tuple(float(x) for x in case)


def to_text(case):
    return " ".join(repr(x) for x in case)


def read_case(words):
    require(len(words) == 11 and words[0] == KIND, f"not a {KIND} case: {' '.join(words)}")
    return tuple(map(float, words[1:]))


def read_cases(path):
    found = rowcheck.read_cases(path, read_case)
    require(found, "no cases")
    return found


def judged(name, case, words):
    """One row: what is wrong with it or None, its status, its duration error beside the least time if it has one,
    and what `check_line` added to NEARBY."""
    before, status, off = len(NEARBY), None, None
    try:
        reference = least_time(tuple(map(Q, case))) if valid(case) else None
        time = check_line(case, words, reference)
        status = words[0]
        if time and reference and as_decimal(time) >= reference * (1 - as_decimal(EPS) * 2):
            off = abs(as_decimal(time) - reference) / reference, name
        wrong = None
    except (ValueError, ArithmeticError) as error:
        wrong = str(error)
    return wrong, status, off, NEARBY[before:]


def check(case_path, result_path):
    inputs = read_cases(case_path)
    results = rowcheck.read_answers(result_path, inputs, 8)
    failures, counts, worst = 0, {"ok": 0, INVALID: 0, TOO_LONG: 0}, (Decimal(0), "")
    nearby_targets = []
    requests = [(name, case, results[name]) for name, case in inputs.items()]
    for (name, case, words), (wrong, status, off, added) in zip(requests, parallel.each(judged, requests)):
        nearby_targets += added
        if wrong is None:
            counts[status] += 1
            worst = max(worst, off) if off else worst
        else:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name}: {wrong}\n     {to_text(case)}\n     {' '.join(words)}")
    NEARBY[:] = nearby_targets
    print(f"{len(inputs)} cases: {counts['ok']} rows, {len(NEARBY)} of them next to a jump of the least time, "
          f"{counts[INVALID]} {INVALID}, {counts[TOO_LONG]} {TOO_LONG}; "
          f"largest duration error {float(worst[0]) * 2**52:.3f} of 2^-52 ({worst[1]}); {failures} failures")
    return failures


# --- against position_jerk_general, with symmetric limits ------------------------------------------------

def symmetric(case):
    _, _, _, _, _, lo, hi, n, p, _ = case
    return lo == -hi and n == -p


def general_rows(case_path):
    for name, case in read_cases(case_path).items():
        if symmetric(case):
            d, u, b, w, f, _, hi, _, p, j = case
            yield f"{name} pjgeneral {to_text((d, u, b, w, f, hi, p, j))}"


def agree(case_path, result_path, general_path):
    """With symmetric limits: each of the two answers is one that its spec allows, judged by the exact enclosure of T*
    that tests/checks/common.py computes for the general solver. Away from a jump of the least time that is the same refusal,
    or two durations within the float bound of the enclosure. Next to a jump either solver may answer for a number a
    rounding error away, by its own rule (`nearby` here, `pjgeneral_nearby` there), or exactly, also with a refusal
    where the target itself takes more than 7000 s. The two solvers list the same five kinds of motion. Their end
    tolerances and their guesses of where to look differ, so one can answer exactly where the other answers for the
    number next to the target: that is counted and is no failure."""
    inputs = {name: case for name, case in read_cases(case_path).items() if symmetric(case)}
    require(inputs, "no case has symmetric limits")
    mine = rowcheck.read_answers(result_path, read_cases(case_path), 8)
    theirs = rowcheck.read_answers(general_path, inputs, 8)
    failures = same = rows_compared = near = split = 0
    for name, case in inputs.items():
        try:
            a, b = mine[name], theirs[name]
            for status in (a[0], b[0]):
                require(status in ("ok", TOO_LONG, INVALID), f"unknown status {status}")
            if INVALID in (a[0], b[0]):
                require(a[0] == b[0], f"the statuses differ: {a[0]} and {b[0]}")
                continue
            if a[0] == b[0] == TOO_LONG:
                continue
            d, u, bb, w, f, lo, hi, n, p, j = map(Q, case)
            exact = tuple(map(Q, case))
            general = (d, u, bb, w, f, hi, p, j)
            low, high = pjgeneral_bounds(general)
            eta = ETA / j
            if TOO_LONG in (a[0], b[0]):
                require(high >= 7000, f"one refusal, but the least time is at most {float(high)!r} s")
            kinds = []
            if a[0] == "ok":
                row = tuple(Q(float(x)) for x in a[1:])
                time = replay(exact, row, tested=False)
                if time - low <= low * EPS + eta and high - time <= high * EPS + eta and low <= 7000 * (1 + EPS):
                    replay(exact, row)
                    kinds.append("exact")
                else:
                    require(time < low, f"the directional duration {float(time)!r} is above the bound around "
                                        f"[{float(low)!r}, {float(high)!r}]")
                    nearby(exact, row, time, as_decimal(low))
                    kinds.append("nearby")
            if b[0] == "ok":
                row = tuple(Q(float(x)) for x in b[1:])
                other = pjgeneral_replay(general, row)[0]
                if other - low <= low * EPS + eta and high - other <= high * EPS + eta and low <= 7000 * (1 + EPS):
                    kinds.append("exact")
                else:
                    require(other < low, f"the general duration {float(other)!r} is above the bound around "
                                         f"[{float(low)!r}, {float(high)!r}]")
                    pjgeneral_nearby(general, other, row)
                    kinds.append("nearby")
            near += "nearby" in kinds
            split += "nearby" in kinds and "exact" in kinds
            if a[0] == b[0]:
                rows_compared += 1
                same += [float(x) for x in a[1:]] == [float(x) for x in b[1:]]
        except (ValueError, ArithmeticError) as error:
            failures += 1
            if failures <= 20:
                print(f"FAIL {name}: {error}\n     {to_text(case)}")
    print(f"{len(inputs)} cases with symmetric limits: {rows_compared} rows compared with position_jerk_general, "
          f"{same} of them word for word the same, {near} cases with an answer next to a jump of the least time, "
          f"{split} of them with the other answer exact; {failures} failures")
    return failures


# --- against Ruckig -----------------------------------------------------------------------------------

def moderate(case):
    """Valid, and of a size where a comparison at 1e-9 says something about a library working in binary64."""
    _, u, b, w, f, lo, hi, n, p, j = case
    return (valid(case) and all(1e-2 <= x <= 1e3 for x in (-lo, hi, -n, p, j)) and 1e-3 <= abs(case[0]) <= 1e3)


def oracle_rows(case_path):
    for name, case in read_cases(case_path).items():
        if moderate(case):
            yield f"{name} {KIND} {to_text(case)}"


AGREEING = 0.95     # the least share of the compared durations that must be within the tolerance of Ruckig's


def against(case_path, result_path, ruckig_path, tolerance=1e-9):
    """The durations beside Ruckig's, for the moderate cases. Ruckig's row is: result duration p_end v_end a_end
    and the least and greatest velocity and acceleration of 2000 samples. Failures are:

    * a row of Ruckig's that is missing, twice, for no case, not nine finite numbers, or a duration below 0;
    * a row of the solver that is neither `ok` nor a refusal as too long: every moderate case is valid;
    * a refusal as too long where Ruckig's trajectory keeps the limits, reaches the target and takes clearly less
      than 7000 s. A refusal counts as not compared only where Ruckig gives an error or 7000 s and more;
    * a Ruckig trajectory that keeps the limits, reaches the target and takes less time than the row, by more than
      the tolerance: that would contradict the least time. One case is no failure and is counted by itself: the row
      takes the least time of the exact target, and Ruckig's duration is the least time of a binary64 number within
      2^-49 of the target, across a jump of the least time. The spec ("a target next to a jump") allows the
      short motion there under its clauses and does not ask for it: the exact answer is always right;
    * fewer than 95 % of the rows of the solver with a duration of Ruckig's within the tolerance. An error from
      Ruckig, a longer duration and a shorter one outside the limits or off the target all count as disagreeing: a
      single one is reported and is no failure of either by itself, but a comparison in which most rows disagree
      has compared nothing."""
    inputs = {name: case for name, case in read_cases(case_path).items() if moderate(case)}
    require(inputs, "no moderate case")
    mine = rowcheck.read_answers(result_path, read_cases(case_path), 8)
    theirs = rowcheck.read_answers(ruckig_path, inputs)
    failures = close = refused = slower = outside = too_long = beside = 0
    largest = (0.0, "")

    def other_number(case, time, duration):
        """A binary64 number within 2^-49 of the target whose least time is Ruckig's duration, if the row takes the
        least time of the target itself; else None."""
        exact = tuple(map(Q, case))
        with localcontext() as context:
            context.prec = PRECISION
            if abs(as_decimal(Q(time)) - least_time(exact)) > as_decimal(Q(tolerance)) * as_decimal(Q(max(time, 1e-3))):
                return None
            for e in neighbours(case[0], Q(1, 2**49) * abs(exact[0])):
                if abs(least_time((Q(e), *exact[1:])) - as_decimal(Q(duration))) <= as_decimal(Q(tolerance)) * as_decimal(Q(max(duration, 1e-3))):
                    return e
        return None

    def fail(name, text):
        nonlocal failures
        failures += 1
        if failures <= 20:
            print(f"FAIL {name}: {text}\n     {to_text(inputs[name])}")

    for name, case in inputs.items():
        d, u, b, w, f, lo, hi, n, p, j = case
        try:
            row = [float(x) for x in theirs[name]]
        except ValueError:
            row = []
        if len(row) != 9 or not all(math.isfinite(x) for x in row):
            fail(name, f"Ruckig's row is not nine finite numbers: {' '.join(theirs[name])}")
            continue
        status = mine[name][0]
        if status not in ("ok", TOO_LONG):
            fail(name, f"the solver answers {status} for a valid input")
            continue
        if row[0] < 0:
            if status == "ok":
                refused += 1
            else:
                too_long += 1
            continue
        duration, p_end, v_end, a_end, v_lo, v_hi, a_lo, a_hi = row[1:]
        if duration < 0:
            fail(name, f"Ruckig's duration is negative: {duration!r}")
            continue
        keeps = (v_lo >= lo - 1e-9 * (hi - lo) and v_hi <= hi + 1e-9 * (hi - lo) and a_lo >= n - 1e-9 * (p - n)
                 and a_hi <= p + 1e-9 * (p - n))
        arrives = (abs(p_end - d) <= 1e-8 * max(1, abs(d)) and abs(v_end - w) <= 1e-8 * max(1, abs(w))
                   and abs(a_end - f) <= 1e-8 * max(1, abs(f)))
        if status == TOO_LONG:
            if duration >= float(T_HI) * (1 - 1e-6):
                too_long += 1
            elif keeps and arrives:
                fail(name, f"refused as too long, but Ruckig takes {duration!r} s within the limits")
            else:
                outside += 1
            continue
        time = float(replay(tuple(map(Q, case)), tuple(Q(float(x)) for x in mine[name][1:])))
        scale = max(time, 1e-3)
        relative = (duration - time) / scale
        if abs(relative) <= tolerance:
            close += 1
        elif relative > 0:
            slower += 1
            largest = max(largest, (relative, name))
        elif keeps and arrives:
            e = other_number(case, time, duration)
            if e is None:
                fail(name, f"Ruckig takes {duration!r} s within the limits, the row {time!r} s")
            else:
                beside += 1
                print(f"EXACT BESIDE A JUMP {name}: Ruckig's {duration!r} s is the least time for {e!r}, a rounding error from "
                      f"the target; the row takes the least time for the target itself, {time!r} s")
        else:
            outside += 1
    compared = len(inputs) - too_long
    print(f"{len(inputs)} moderate cases: {close} durations within {tolerance:g} of Ruckig's, Ruckig longer in {slower} "
          f"(at most {largest[0]:.3g} of the duration, {largest[1]}), Ruckig shorter with a trajectory outside the "
          f"limits or off the target in {outside}, Ruckig shorter for a number a rounding error from the target, "
          f"across a jump where the row is the exact answer, in {beside}, Ruckig gave an error in {refused}, {too_long} refused as too "
          f"long where Ruckig gives an error or 7000 s and more; {failures} failures")
    if close < AGREEING * compared or compared == 0:
        print(f"FAIL: {close} of {compared} compared durations agree, fewer than {AGREEING:.0%}: nothing was compared")
        failures += 1
    return failures


# --- wrong rows that the checker must refuse -----------------------------------------------------------

def selftest():
    """Right rows are accepted. Wrong ones are refused: each is a program that a tolerance relative to the
    limits has let pass before (standing still, the wrong direction, stopping early) or breaks one clause."""
    rest = (1.0, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    slow_brake = (10.0, 0, 0, 0, 0, -1, 1, -0.5, 2, 1)
    nine = (9.0, 0, 0, 0, 0, -1, 1, -0.5, 2, 1)
    huge = 999999999.9999999
    small = (2.0**-20, 0, 0, 0, 0, -huge, huge, -huge, huge, huge)
    there = (0.0, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    long = (1e12, 0, 0, 0, 0, -1, 1, -1, 1, 1)
    # A short move between two standing accelerations: the accelerations are 1 and the changes of speed 1.4e-6.
    standing = (9.800002080483096e-13, 0, 1, 1.4000002000345069e-06, 1, -9e8, 9e8, -9e8, 9e8, 1)
    standing_near = standing[:5] + (-2, 2, -2, 2, 1)
    holds = "ok 1 1 -1 1.3999999959314722e-06 0 0"
    # Next to a jump of the least time. The direct motion between these states takes 0.92 s and ends at
    # 2.0514865643574542; a target below it takes 3.3 s. `near` is the next number below, `far` the twelfth: 2^-49
    # of the target is 8 of these steps.
    states = (0.6335971808359617, -0.2600896669038415, 1.4512339812066113, 0.0, -60, 60, -1, 1, 1)
    near, far = (2.051486564357454,) + states, (2.051486564357449,) + states
    short = "ok 1 9.2274596600891468e-1 1.9060145579726853e-16 6.2886298255525565e-17 0 0"
    detour = "ok -1 8.7532497128859910e-1 1 0 5.5000728831696111e-1 0"
    # The same for a move of 1e-5 in 0.026 s under limits of 999999999.
    states = (0.0001237494493820237, 0.023369826099779473, 0.0005229861683130049, 0.0, -huge, huge, -huge, huge, 1)
    near_small, far_small = (1.1051112289842822e-05,) + states, (1.1051112289842804e-05,) + states
    short_small = "ok 1 2.5928962665288945e-2 2.3963778848681234e-18 5.6155850861245958e-18 0 0"
    detour_small = "ok -1 2.8147076173720153e-2 3.0305448851538547e-2 0 6.9388939039072284e-18 0"
    # A crest: the motion of 0.74 s ends at -0.0010056359072526297, and the next number above takes 1.2 s. `crest` is
    # that number and `far_crest` the twelfth above the end, where 2^-49 of the target is 8 of these steps.
    states = (0.001476287841796875, -0.16796875, 0.04928779602050781, 0.369140625, -huge, huge, -huge, huge, 1)
    crest, far_crest = (-0.0010056359072526295,) + states, (-0.0010056359072526271,) + states
    at_crest = "ok -1 1.8554687500000003e-1 3.69140625e-1 0 5.5511151231257827e-17 0"
    # A crest with the peak held, under unequal limits: a_max = 1.5 is below the peak of 2 that the crest of these
    # states would have. It ends at -3823/768 after 3.375 s; `held` is the next number above, `far_held` the twelfth.
    states = (-3, 0, 0.5, 1, -10, 10, -3, 1.5, 1)
    held, far_held = (-4.977864583333332,) + states, (-4.977864583333322,) + states
    at_held = "ok 1 1.5 -7.5000003973642948e-1 8.7500003973643059e-1 0 0"
    # A single ramp from zero ends at 7/6 after 1 s. Below it the acceleration has to go under zero, and with a lower
    # limit of -0.0002 that takes more than 7000 s: for the next number below, the short motion and the refusal are
    # both right. For a number further below than a rounding error only the refusal is.
    ramp_limits = (1, 0, 1.5, 1, -10, 10, -0.0002, 3, 1)
    slow_below, slow_far = (math.nextafter(7 / 6, 0),) + ramp_limits, (7 / 6 * (1 - 2.0**-40),) + ramp_limits
    ramp_alone = "ok 1 5.5511151231257827e-17 5.5511151231257827e-17 0 0 0"
    right = [
        (slow_below, ramp_alone),
        (slow_below, f"{TOO_LONG} 0 0 0 0 0 0"),
        (slow_far, f"{TOO_LONG} 0 0 0 0 0 0"),
        (near, short),
        (far, detour),
        (near_small, short_small),
        (far_small, detour_small),
        (crest, at_crest),
        (crest, "ok 1 1.5895018143773337e-1 1.7742407397191476e-1 0 5.5511151231257827e-17 0"),
        (rest, "ok 1 7.9370052598409979e-1 7.9370052598409979e-1 0 0 0"),
        (held, at_held),
        (slow_brake, "ok 1 1 0.5 0 1.5 7.75"),
        (small, "ok 1 7.8125e3 7.8125e3 0 0 0"),
        (there, "ok 1 0 0 0 0 0"),
        (there, "ok -1 0 0 0 0 0"),
        (standing, "ok 1 1.0000004957878810e0 -9.9999979578788323e-1 4.4312888624611305e-16 0 0"),
        (standing_near, "ok 1 1.0000004957878810e0 -9.9999979578788323e-1 4.4312888624611305e-16 0 0"),
        (long, f"{TOO_LONG} 0 0 0 0 0 0"),
        ((1.0, 0, 0, 0, 0, 1, 1, -1, 1, 1), f"{INVALID} 0 0 0 0 0 0"),
    ]
    wrong = [
        ("the short motion far beyond its end, where the target itself takes more than 7000 s", slow_far, ramp_alone),
        ("the short motion for a target 12 numbers beyond its end, more than a rounding error", far, short),
        ("the same on a small move under limits near 1e9", far_small, short_small),
        ("the short motion for a target 12 numbers beyond a crest", far_crest, at_crest),
        ("the short motion for a target 12 numbers beyond a held crest", far_held, at_held),
        ("the short motion where the positions are no larger than the move, told to be", near, short + " tiny"),
        ("stands still", rest, "ok 1 0 0 0 0 0"),
        ("stands still on a small move under limits near 1e9", small, "ok 1 0 0 0 0 0"),
        ("stands still for a while on a small move", small, "ok 1 0 0 0 0 9.5367431640625e-7"),
        ("wrong direction", rest, "ok -1 7.9370052598409979e-1 7.9370052598409979e-1 0 0 0"),
        ("wrong direction on a small move under limits near 1e9", small, "ok -1 7.8125e3 7.8125e3 0 0 0"),
        ("stops a millionth short on a small move under limits near 1e9", small, "ok 1 7.8124921875e3 7.8124921875e3 0 0 0"),
        ("goes a millionth too far on a small move under limits near 1e9", small, "ok 1 7.8125078125e3 7.8125078125e3 0 0 0"),
        ("half the move on a small move under limits near 1e9", small, "ok 1 6.2e3 6.2e3 0 0 0"),
        ("stops 1 % short in acceleration", rest, "ok 1 7.8576352072425879e-1 7.8576352072425879e-1 0 0 0"),
        ("stops early: no cruise", slow_brake, "ok 1 1 0.5 0 1.5 0"),
        ("cruise one step short", slow_brake, "ok 1 1 0.5 0 1.5 7.749999999"),
        ("an exact motion that is slower than the least time", slow_brake, "ok 1 0.5 0.5 0 0 39"),
        ("brakes harder than a_min", slow_brake, "ok 1 1 1 0 0 8"),
        ("faster than v_max", nine, "ok 1 1.5 0.5 0 4 0"),
        ("negative cruise", slow_brake, "ok 1 1 0.5 0 1.5 -7.75"),
        ("negative hold", slow_brake, "ok 1 1 0.5 -1 1.5 7.75"),
        ("sign 0", there, "ok 0 0 0 0 0 0"),
        ("moves when it is there", there, "ok 1 0.5 0.5 0 0 0"),
        ("refuses a short move as too long", rest, f"{TOO_LONG} 0 0 0 0 0 0"),
        ("refuses a valid input", rest, f"{INVALID} 0 0 0 0 0 0"),
        ("answers an invalid input", (1.0, 0, 0, 0, 0, 1, 1, -1, 1, 1), "ok 1 0 0 0 0 0"),
        ("answers a move of more than 7000 s", long, "ok 1 1 1 0 0 999999999998"),
        ("not a number", rest, "ok 1 nan 7.9370052598409979e-1 0 0 0"),
        ("a column short", rest, "ok 1 7.9370052598409979e-1 7.9370052598409979e-1 0 0"),
        ("an error with fields", long, f"{TOO_LONG} 1 0 0 0 0 0"),
        ("holds the start acceleration and never uses the jerk, on a short move under limits near 1e9", standing, holds),
        ("the same under limits of 2", standing_near, holds),
    ]
    del NEARBY[:]
    for case, row in right:
        check_line(case, row.split())
    assert NEARBY == [slow_below[0], near[0], near_small[0], crest[0], held[0]], NEARBY
    for name, case, row in wrong:
        try:
            if row.endswith(" tiny"):   # |p0| + |pf| a thousandth of the move: no position is that small
                check_line(case, row.split()[:-1], size=abs(Q(case[0])) / 1000)
            else:
                check_line(case, row.split())
        except ValueError:
            continue
        raise AssertionError(f"the checker accepts a wrong row: {name}")
    # With positions 64 times the move, a rounding error of the two is 64 times as large: the twelfth number is within it.
    check_line(far, short.split(), size=64 * abs(Q(far[0])))
    # The proved clause alone refuses that row, under either limits: its pace is 2.8e-6, not the 4 of a0^2 + af^2.
    for case in (standing, standing_near):
        exact, fields = tuple(map(Q, case)), tuple(map(Q, map(float, holds.split()[1:])))
        assert pace(exact, fields) < Q(3, 10**6), case
        try:
            replay(exact, fields, tested=False)
        except ValueError as error:
            assert "2^-41 of the pace" in str(error), error
        else:
            raise AssertionError("the proved clause admits the row that never uses the jerk")
    # What the proved clause still admits, and only the tested bound and the search refuse: a row that keeps its
    # speed where the change is below 2^-41 of the end speeds. Here from 2^29 to 2^29 + 2^-20, 8 steps of binary64.
    drift = (2.0**20 + 2.0**-30, 2.0**29, 0, 2.0**29 + 2.0**-20, 0, -9e8, 9e8, -9e8, 9e8, 1)
    exact = tuple(map(Q, drift))
    assert float(least_time(exact)) == 2.0**-9
    check_line(drift, "ok 1 9.765625e-4 0 0 0 0".split())
    keeps = tuple(map(Q, (1, 0, 0, 0, 0, 2.0**-9)))
    assert replay(exact, keeps, tested=False) == Q(1, 2**9)
    try:
        replay(exact, keeps)
    except ValueError as error:
        assert "changes of speed" in str(error), error
    else:
        raise AssertionError("the checker accepts a row that keeps its speed")
    # The reference of the least time against values worked out by hand.
    for case, expected in ((rest, 4 * 0.5 ** (1 / 3)), (slow_brake, 12.25), (there, 0.0),
                           ((-10.0, 0, 0, 0, 0, -1, 1, -0.5, 2, 1), 12.25)):
        assert abs(float(least_time(tuple(map(Q, case)))) - expected) <= 1e-12 * max(1, expected), case
    # Files: empty, a missing row, a duplicate and an extra one are refused.
    names = {"a": rest, "b": rest}
    import os
    import tempfile
    for name, text in (("empty", ""), ("missing", "a ok 1 0 0 0 0 0\n"), ("duplicate", "a ok 1 0 0 0 0 0\n" * 2),
                       ("extra", "a ok 1 0 0 0 0 0\nb ok 1 0 0 0 0 0\nc ok 1 0 0 0 0 0\n"),
                       ("blank", "a ok 1 0 0 0 0 0\n\nb ok 1 0 0 0 0 0\n")):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as stream:
            stream.write(text)
        try:
            rowcheck.read_answers(stream.name, names, 8)
        except ValueError:
            continue
        finally:
            os.unlink(stream.name)
        raise AssertionError(f"the checker accepts a result file that is {name}")
    print(f"selftest: {len(right)} right rows accepted, {len(wrong)} wrong rows and 5 broken files refused")
    return 0


def write_cases(*args):
    print(f"# id {KIND} D v0 a0 vf af v_min v_max a_min a_max J")
    for name, case in cases(*map(int, args)):
        print(f"{name} {KIND} {to_text(case)}")


def write_general(path):
    print("# id pjgeneral D v0 a0 vf af V A J")
    print("\n".join(general_rows(path)))


if __name__ == "__main__":
    # check, agree and against return the number of failures; selftest returns 0 or raises.
    rowcheck.command(__doc__, {"cases": (write_cases, 0, 2), "check": (lambda *paths: not check(*paths), 2, 2),
                               "general": (write_general, 1, 1), "agree": (lambda *paths: not agree(*paths), 3, 3),
                               "ruckig": (lambda path: print("\n".join(oracle_rows(path))), 1, 1),
                               "against": (lambda *paths: not against(*paths), 3, 3),
                               "selftest": (lambda: selftest() == 0, 0, 0)})
