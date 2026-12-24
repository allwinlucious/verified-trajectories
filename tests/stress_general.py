"""Aimed stress of `position_jerk_general` (any state to any state) and of the checker that judges it.

    python tests/stress_general.py checker [--seconds 50] [--jobs 2] [--seed 300]
    python tests/stress_general.py switch  [--binary B] [--state-binary S] ...
    python tests/stress_general.py loop    [--binary B] [--ruckig HARNESS] ...
    python tests/stress_general.py ruckig  [--binary B] [--ruckig HARNESS] ...

checker  compares `pjgeneral_bounds` with a second method that shares no code or equation solving with it:
         `level_search` walks over all the profiles of the envelope with interval bounds, and `reach` finds the least
         and the greatest displacement of one duration from the pointwise bounds of the acceleration.
switch   exact switching cases (see `switching`), each row checked by tests/check.py, plus relations between the
         binary's own answers: mirror, time reversal, powers of two, `position_jerk_state` at zero acceleration. The
         times may differ only where one side is a nearby answer (the spec, "Near a jump of T*").
loop     a controller that replans at every tick from its own motion, rounded to binary64.
ruckig   classifies the differences with Ruckig by cause.
"""
import argparse
import json
import math
import random
import signal
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as Dec
from decimal import getcontext, localcontext
from fractions import Fraction as Q

import check
import range_test as rt
from common import (INVALID, L_LO, T_HI, WIDE_L_HI, down, nearby_room, numbers, pjgeneral_bounds, pjgeneral_jumps,
                    pjgeneral_phases, position_jerk_general_error, up)
from stress import answers, mutate

BINARY, STATE_BINARY = "build/bins/position_jerk_general", "build/bins/position_jerk_state"
RUCKIG = "build/stress/ruckig-harness"
LO, HI = 1e-6, down(1e9)
KEEP = 6


def dec(x):
    x = Q(x)
    return Dec(x.numerator) / x.denominator


def valid(case):
    return position_jerk_general_error(case) is None


def text(cases_list, kind="pjgeneral"):
    return [f"{i} {kind} {' '.join(map(repr, case))}" for i, case in enumerate(cases_list)]


# ---------------------------------------------------------------------------
# The second method, in Decimal at the caller's precision
# ---------------------------------------------------------------------------

def scaled(case):
    """D v0 a0 vf af V A for jerk 1."""
    d, u, b, w, f, v, a, j = map(dec, case)
    return d*j*j, u*j, b, w*j, f, v*j, a


def reach(case, t, slack=0):
    """(least, greatest) displacement of the motions that take t seconds, or None if there is none.

    slack: the part of the speed limit by which the speed change may miss, for a duration that is not exact."""
    with localcontext() as ctx:
        ctx.prec += 10
        _, u, b, w, f, v, a = scaled(case)
        t = dec(t) * dec(case[7])
        top = _greatest(t, u, b, w, f, v, a, slack)
        low = _greatest(t, -u, -b, -w, -f, v, a, slack)
        return None if top is None or low is None else (-low/dec(case[7])**2, top/dec(case[7])**2)


def _greatest(t, u, b, w, f, v, a, slack):
    """The acceleration is a falling line `s - time` cut by the least and the greatest one allowed at each time.
    s follows from the speed change; the displacement by driving the pieces."""
    if t < abs(f - b):
        return None

    def pieces(s):
        # Switches: the falling line meets the rising line from the start and the one to the end.
        p, z = min(a, (b + s)/2), min(a, (t - s - f)/2)
        return p, z, b + s - 2*p, t - s - f - 2*z

    def change(s):
        p, z, h, k = pieces(s)
        return (p*p - b*b)/2 + p*h + (p*p - z*z)/2 - z*k + (f*f - z*z)/2

    low, high = b, t + f  # p >= b and z >= -f
    if low > high or not change(low) - slack*v <= w - u <= change(high) + slack*v:
        return None
    for cut in (2*a - b, t - f - 2*a):  # where a hold starts; between those the change is quadratic in s
        if low < cut < high:
            low, high = (cut, high) if change(cut) < w - u else (low, cut)
    c0, c1, c2 = (change(x) - (w - u) for x in (low, (low + high)/2, high))
    square, line = 2*(c0 + c2 - 2*c1), 4*c1 - 3*c0 - c2
    under = line + max(line*line - 4*square*c0, Dec(0)).sqrt()
    part = min(max(-2*c0/under, Dec(0)), Dec(1)) if under > 0 else 0
    p, z, h, k = pieces(low + (high - low)*part)
    peak = u + (p*p - b*b)/2 + p*h + p*abs(p)/2
    phases = [(p - b, 1), (h, 0), (p + z, -1), (k, 0), (z + f, 1)]
    if p > 0 and z > 0 and peak > v:
        def ramp(gap, end):  # from acceleration `end` to 0 at the speed limit: switch and hold
            top = min(a, gap.sqrt())
            return top, (gap/a - a if gap > a*a else Dec(0))
        p, h = ramp(v - u + b*b/2, b)
        z, k = ramp(v - w + f*f/2, f)
        cruise = t - (2*p - b + h + 2*z + f + k)
        phases = [(p - b, 1), (h, 0), (p, -1), (cruise, 0), (z, -1), (k, 0), (z + f, 1)]
    x, speed, acc = Dec(0), u, b
    for length, slope in phases:
        x += length*(speed + length*(acc/2 + length*slope/6))
        speed += length*(acc + length*slope/2)
        acc += slope*length
    return x


def level_search(case):
    """The least time in seconds and what gives it: (direction, "no hold", "hold", "holds", "cruise" or "line").

    The profiles that go furthest are ordered by their level y = z + k. Going up, a stretch of levels is dropped only
    if interval bounds of the displacement and of its slope show that it does not reach the target."""
    d, u, b, w, f, v, a = scaled(case)
    if d == 0 and u == w and b == f:
        return Dec(0), (0, "line")
    found = [(t, (s, name)) for s in (1, -1)
             for t, name in [_first_level(s*d, s*u, s*b, s*w, s*f, v, a)] if t is not None]
    t, how = min(found)
    return t/dec(case[7]), how


def _first_level(d, u, b, w, f, v, a):
    l, r = u - b*b/2, w - f*f/2
    if l > r:  # read it backwards
        u, b, w, f = w, -f, u, -b
        l, r = r, l
    target, gap = d + l*b - r*f + (b**3 - f**3)/6, r - l
    zero, tiny, close = Dec(0), Dec(10)**(-getcontext().prec // 2), Dec("1e-40")
    if gap == 0 and target == 0 and f >= b:
        return f - b, "line"

    def at(y):
        """(m, z, rise, fall, displacement) at a level."""
        z = min(y, a)
        m = r + (y*y if y <= a else a*y)
        g = max(m - l, zero)
        rise = 2*g.sqrt() if g <= a*a else a + g/a
        return m, z, rise, z + y, ((m + l)*rise + (m + r)*(z + y))/2

    def slope(y, m, rise, fall, held, long):
        """Displacement against level: (m's slope, rise's slope) are monotone on a stretch."""
        dm = a if held else 2*y
        root = rise/2
        dr = dm/a if long else (dm/root if root else 2*Dec(1).copy_sign(y) if y else zero)
        return dm, dr

    space = v - r
    last = space.sqrt() if space <= a*a else space/a
    cuts = {zero, a, -f, last}
    for square in (b*b - gap, a*a - gap):
        if square >= 0:
            cuts |= {square.sqrt(), -square.sqrt()}
            if square > a*a:
                cuts.add(square/a)
    first = max(-f, zero) if gap == 0 else -f
    cuts = sorted(y for y in cuts if first <= y <= last)
    size = max(abs(target), a**3, v*a) * tiny

    def per_length(y):
        """Without holds the displacement is x (l + r + p y), with p = sqrt(y^2 + gap) and x = p + y, which is nearly
        flat where x is. (p, 1/x, what it is over the target in units of x, the size of the terms.)"""
        p = (y*y + gap).sqrt()
        inverse = 1/(p + y) if y > 0 else (p - y)/gap
        return p, inverse, l + r + p*y - target*inverse, abs(l + r) + p*p + abs(target)*inverse

    def free(y, s):
        return y <= a and s[2] <= 2*a and (gap > 0 or y > 0)

    def hit(y, s):
        """Whether a level reaches the target to within half the digits."""
        if free(y, s):
            _, _, over, terms = per_length(y)
            return abs(over) <= terms*tiny
        return abs(s[4] - target) <= size

    def walk_free(y0, y1, depth):
        """As `walk`, for a stretch without holds."""
        (p0, i0, x0, n0), (p1, i1, x1, n1) = per_length(y0), per_length(y1)
        ps, turns, back = sorted((p0, p1)), sorted((y0*y0/p0, y1*y1/p1)), sorted((i0, i1))
        pull = sorted((target*back[0]/ps[1], target*back[1]/ps[0]))
        low, high, wide = ps[0] + turns[0] + pull[0], ps[1] + turns[1] + pull[1], y1 - y0
        if low >= 0 or high <= 0:
            if x0*x1 > 0:
                return None
            for _ in range(int(getcontext().prec * 3.4)):
                mid = (y0 + y1)/2
                y0, y1 = (mid, y1) if per_length(mid)[2]*x0 > 0 else (y0, mid)
                if y1 - y0 <= close*abs(y1):
                    break
            return y1
        if min(x0 + low*wide, x1 - high*wide) > 0 or max(x0 + high*wide, x1 - low*wide) < 0:
            return None
        if depth == 0 or abs(x0) <= n0*tiny and abs(x1) <= n1*tiny and wide <= tiny*(abs(y0) + abs(y1)):
            return y0 if abs(x0) <= n0*tiny else None
        mid = (y0 + y1)/2
        left = walk_free(y0, mid, depth - 1)
        return left if left is not None else walk_free(mid, y1, depth - 1)

    def walk(y0, s0, y1, s1, depth):
        mid = (y0 + y1)/2
        held, long = mid >= a, at(mid)[2] > 2*a
        (dm0, dr0), (dm1, dr1) = (slope(y, *s[:1], *s[2:4], held, long) for y, s in ((y0, s0), (y1, s1)))
        df = 1 if held else 2

        def times(p, q):
            all_four = [x*y for x in p for y in q]
            return min(all_four), max(all_four)

        def span(x, y):
            return (x, y) if x <= y else (y, x)

        lengths = (s0[2] + s0[3], s1[2] + s1[3])
        ms = span(s0[0], s1[0])
        parts = (times(span(dm0, dm1), span(*lengths)), times((ms[0] + l, ms[1] + l), span(dr0, dr1)),
                 ((ms[0] + r)*df, (ms[1] + r)*df))
        low, high = (sum(x)/2 for x in zip(*parts))
        x0, x1, wide = s0[4] - target, s1[4] - target, y1 - y0
        if low >= 0 or high <= 0:  # monotone
            if x0*x1 > 0:
                return None
            for _ in range(int(getcontext().prec * 3.4)):
                mid = (y0 + y1)/2
                if (at(mid)[4] - target)*x0 > 0:
                    y0 = mid
                else:
                    y1 = mid
                if y1 - y0 <= close*abs(y1):
                    break
            return y1
        if min(x0 + low*wide, x1 - high*wide) > 0 or max(x0 + high*wide, x1 - low*wide) < 0:
            return None
        if depth == 0 or abs(x0) <= size and abs(x1) <= size and wide <= tiny*(abs(y0) + abs(y1)):
            return y0 if abs(x0) <= size else None  # a tangent target, to within half the digits
        s = at(mid)
        left = walk(y0, s0, mid, s, depth - 1)
        return left if left is not None else walk(mid, s, y1, s1, depth - 1)

    def name(y):
        holds = (y > a) + (at(y)[2] > 2*a)
        return ("no hold", "hold", "holds")[holds]

    def arrive(y):
        s = at(y)
        return s[2] + s[3] + f - b, name(y)

    for i, y in enumerate(cuts):
        s = at(y)
        if hit(y, s) and min(a, s[2]/2) >= b - tiny*a:
            return arrive(y)
        if i + 1 < len(cuts) and min(a, at((y + cuts[i+1])/2)[2]/2) >= b:  # else it would start above its switch
            end = cuts[i+1]
            if free(y, s) and free((y + end)/2, at((y + end)/2)):
                found = walk_free(y, end, 600)
            else:
                found = walk(y, s, end, at(end), 600)
            if found is not None:
                return arrive(found)
    s = at(last)
    cruise = (target - s[4])/v
    if target >= s[4] - size:
        return s[2] + s[3] + max(cruise, zero) + f - b, "cruise"
    return None, None


def digits_for(case):
    """Digits that resolve the smallest distance in the problem against the largest one."""
    d, u, b, w, f, v, a = (x.adjusted() if x else None for x in scaled(case))
    small = min((x*n for x, n in ((d, 1), (u, 1.5), (w, 1.5), (b, 3), (f, 3)) if x is not None), default=0)
    large = max(3*a, v + a, d or 0)
    return int(120 + 2*max(0, large - min(small, 0) - 5))


def second_opinion(case, bounds, rng, digits, levels=True):
    """None, or what is wrong with an enclosure of T*."""
    with localcontext() as ctx:
        ctx.prec = digits
        lo, hi = map(dec, bounds)
        if levels:
            best, how = level_search(case)
            close = best*Dec("1e-20") + Dec("1e-320")
            if not lo - close <= best <= hi + close:
                return f"level search gives {best:.20} {how}, enclosure [{lo:.20}, {hi:.20}]"
        if hi == 0:
            return None
        d, room = dec(case[0]), dec(case[5])*(hi + dec(case[6])/dec(case[7]))*Dec("1e-18")
        found = reach(case, hi*(1 + Dec("1e-60")), Dec("1e-18"))  # one single motion may take that long
        if found is None or not found[0] - room <= d <= found[1] + room:
            return f"not feasible at the enclosure's end: {found}"
        for t in [lo*(1 - Dec(10)**-k) for k in (1, 4, 12)] + [lo*dec(rng.random()) for _ in range(3)]:
            found = reach(case, t)
            if found and found[0] + room < d < found[1] - room:
                return f"already feasible at {t:.20}, before {lo:.20}"
    return None


# ---------------------------------------------------------------------------
# Switching cases, built in exact arithmetic
# ---------------------------------------------------------------------------

def short(rng, top, bits=3, multiple=1):
    """A random multiple of `multiple`/2^bits in [0, top]."""
    unit = Q(multiple, 2**bits)
    return unit * rng.randint(0, max(0, math.floor(Q(top)/unit)))


def square_free(rng):
    return Q(rng.choice((2, 3, 5, 6, 7, 10)), rng.choice((1, 4, 16)))


def from_levels(rng):
    """Problems for jerk 1 whose target lies exactly on a profile of the envelope: (name, D v0 a0 vf af V A, T).

    T is the time of that profile. An earlier one may exist. The end accelerations are multiples of 3/2^k, which
    makes the displacement a dyadic number."""
    a = short(rng, 6, 2) + Q(1, 4)
    kind = rng.choice(("peak", "corner", "both corners", "holds", "zero last", "zero first", "tangent", "tangent hold",
                       "root peak", "root corner", "cruise", "settled", "short cruise"))
    p, z, h, k, c = short(rng, a), short(rng, a), Q(0), Q(0), Q(0)
    f, b = (rng.choice((1, -1, 0)) * short(rng, a, 3, 3) for _ in range(2))
    l = -short(rng, 8) + short(rng, 4)
    v = None
    if kind == "corner":
        p = a
    elif kind == "both corners":
        p = z = a
    elif kind == "holds":
        p = z = a
        h, k = short(rng, 3), short(rng, 3)
    elif kind == "zero last":
        z = -f
        if rng.random() < .3:
            p, h = a, short(rng, 3)
    elif kind == "zero first":
        p = b
        if rng.random() < .3:
            z, k = a, short(rng, 3)
    elif kind == "tangent":  # x^4 + 4(l+r)x^2 - 4Wx - (r-l)^2 has a double root at p+z
        # r-l = (p+z)(p-z), l+r = -(3(p+z)^2 + (p-z)^2)/4
        x, q = p + z, p - z
        l = (-(3*x*x + q*q)/4 - x*q)/2
    elif kind == "tangent hold":
        p = a
        z = -short(rng, a) if rng.random() < .7 else z
        r = -z*(a + 2*z)/2
        l = r + z*z - a*a - (h := short(rng, 2))*a
    elif kind == "settled":  # taking the start or end acceleration away just reaches the speed limit
        b = abs(b) or Q(3, 8)
        p, l = b, None
        v = short(rng, 6) + b*b + Q(1, 8)
        l = v - b*b
        z = short(rng, b)
        if rng.random() < .5:
            p = max(p, short(rng, a))
    elif kind in ("root peak", "root corner"):
        return irrational(rng, kind, a, b, f)
    if p + z < 0 or p < b or z < -f:
        return None
    m = l + p*p + p*h
    r = m - z*z - z*k
    if kind in ("peak", "short cruise", "cruise") or (v is None and rng.random() < .3 and m > 0):
        v = m
        if kind != "peak" and p >= 0 and z >= 0:
            c = short(rng, 9) if kind == "cruise" else Q(1, 2**rng.randint(20, 60))
    area = ((m + l)*(2*p + h) + (m + r)*(2*z + k))/2 + m*c
    return finish(rng, kind, area, l, r, b, f, v, a, 2*(p + z) + h + k + c + f - b)


def irrational(rng, kind, a, b, f):
    """Ties at switches that are square roots, where no box of a root search can show the sign."""
    s = square_free(rng)
    if kind == "root corner":  # p = a, h = 0, z = sqrt(s) and m = -r, so that the root drops out
        z, m = float(s)**.5, s/2
        l, r = m - a*a, -m
        if z > a:
            return None
        return finish(rng, kind, (m + l)*a, l, r, b, f, None, a, None)
    x, y = Q(rng.randint(1, 4)), Q(rng.randint(0, 4))  # p = x sqrt(s), z = y sqrt(s), W = 0
    if x == y:
        return None
    v = s*(x*x - x*y + y*y)/2
    a = max(x, y)*Q(math.ceil(float(s)**.5 * 8), 8) + rng.choice((0, 1))
    return finish(rng, kind, Q(0), v - x*x*s, v - y*y*s, b, f, v, a, None)


def finish(rng, kind, area, l, r, b, f, v, a, t):
    u, w = l + b*b/2, r + f*f/2
    need = max(abs(x) for x in (u, w, u + b*abs(b)/2, w - f*abs(f)/2, l if b <= 0 else u, r if f >= 0 else w))
    if v is None:
        v = need if rng.random() < .4 else need + short(rng, 4)
    d = area - l*b + r*f - (b**3 - f**3)/6
    if v <= 0 or need > v or a <= 0:
        return None
    return kind, (d, u, b, w, f, v, a), t


def to_floats(rng, x, wide):
    """Units (length 2^i, time 2^k) for a problem with jerk 1; None where a word would round."""
    d, u, b, w, f, v, a = x
    span = 14 if wide else 3
    i, k = rng.randint(-span, span), rng.randint(-span//2, span//2)
    unit, tick = Q(2)**i, Q(2)**k
    exact = (d*unit, u*unit/tick, b*unit/tick**2, w*unit/tick, f*unit/tick**2, v*unit/tick, a*unit/tick**2,
             unit/tick**3)
    case = tuple(map(float, exact))
    return case, all(Q(y) == z for y, z in zip(case, exact))


def nudge(x, n):
    for _ in range(abs(n)):
        x = (up if n > 0 else down)(x)
    return x


def mirror(case):
    return (*(-x for x in case[:5]), *case[5:])


def reverse(case):
    d, u, b, w, f, v, a, j = case
    return d, w, -f, u, -b, v, a, j


def switching(rng, n):
    """(name, case) of `from_levels`, each exact, then with steps of up to 5 units in the last place."""
    out = []
    while len(out) < n:
        made = from_levels(rng)
        if made is None:
            continue
        kind, x, _ = made
        case, exact = to_floats(rng, x, rng.random() < .3)
        for turn in (mirror, reverse):
            if rng.random() < .5:
                case = turn(case)
        if exact and valid(case):
            out.append((kind, case))
        steps = [rng.randint(-5, 5) for _ in range(2)]
        for step in steps:
            out.append((kind + " +-ulps", (nudge(case[0], step), *case[1:])))
        i = rng.randrange(1, 8)
        out.append((kind + " +-ulps", (*case[:i], nudge(case[i], rng.choice((-2, -1, 1, 2))), *case[i+1:])))
    return out


def at_cap(rng, n):
    """Least times of exactly 7000 s, then steps."""
    out = []
    while len(out) < n:
        made = from_levels(rng)
        if made is None or made[2] is None:
            continue
        _, (d, u, b, w, f, v, a), t = made
        l, r = u - b*b/2, w - f*f/2
        tick = Q(2)**rng.randint(-6, 6)
        space = [v - l, v - r]
        ramps = []
        for g in space:
            if g > a*a:
                ramps.append(a + g/a)
            elif (root := Q(math.isqrt(g.numerator), math.isqrt(g.denominator)))**2 == g:
                ramps.append(2*root)
        if len(ramps) < 2:
            continue
        cruise = 7000/tick - sum(ramps) - f + b
        d = ((v + l)*ramps[0] + (v + r)*ramps[1])/2 + v*cruise - l*b + r*f - (b**3 - f**3)/6
        unit = Q(2)**rng.randint(-6, 6)
        exact = (d*unit, u*unit/tick, b*unit/tick**2, w*unit/tick, f*unit/tick**2, v*unit/tick, a*unit/tick**2,
                 unit/tick**3)
        case = tuple(map(float, exact))
        if cruise < 0 or not valid(case):
            continue
        case = rng.choice((lambda x: x, mirror, reverse))(case)
        same = all(Q(x) == abs(y) or Q(x) == y for x, y in zip(sorted(map(abs, case)), sorted(map(abs, exact))))
        out.append(("7000 s" if same else "7000 s rounded", case))
        for _ in range(3):
            out.append(("7000 s +-ulps", (nudge(case[0], rng.randint(-5, 5)), *case[1:])))
    return out


def corners(rng, n):
    """Limits at both ends of the range in every combination, states at 0, at the limits and at the headroom."""
    out, ends = [], (LO, up(LO), HI, down(HI))
    while len(out) < n:
        v, a, j = (rng.choice(ends) for _ in range(3))

        def state():
            b = rng.choice((0., a, -a, rng.uniform(-a, a), 5e-324, -5e-324, 1e-300))
            head = b*abs(b)/(2*j)
            u = rng.choice((0., v, -v, v - head, -v - head, rng.uniform(-v, v), 5e-324))
            return u, b
        (u, b), (w, g) = state(), state()
        t = 10**rng.uniform(-12, 4)
        d = rng.choice((0., 5e-324, v*t, -v*t, u*t, 1e300, -1e300, 1.7976931348623157e308, 7000*v, rng.gauss(0, 1)))
        case = (d, u, b, w, -g, v, a, j)
        if valid(case) or rng.random() < .05:
            out.append(("corners", case))
    return out


def subnormal(rng, n):
    out = []
    while len(out) < n:
        v, a, j = (rng.choice((LO, 1., HI, 10**rng.uniform(-6, 9))) for _ in range(3))
        d, u, b, w, f = (rng.choice((0., 1, -1)) * 10**rng.uniform(-323.3, rng.choice((-300, -150, -20, 0)))
                         for _ in range(5))
        case = (d, min(u, v), max(-a, min(b, a)), max(-v, w), max(-a, min(f, a)), v, a, j)
        if valid(case):
            out.append(("subnormal", case))
    return out


def past_direct(rng, n):
    """Targets around the edge of the tolerance next to the direct motion, where T* jumps there: up to 4 times the
    rounding error of the move past it, and as far before it."""
    out = []
    while len(out) < n:
        case = tuple(mutate(rng, rng.choice(rt.pjgeneral_random_cases(rng, 8))))
        if not valid(case):
            continue
        _, u, b, w, f, _, a, j = exact = tuple(map(Q, case))
        for way, e in pjgeneral_jumps(exact):
            room = nearby_room((2*a + abs(f - b))/j, (u, w), abs(e))  # about the duration: near enough to aim with
            try:
                d = float(e + way*room*Q(rng.choice((-1, 1, 1, 1, 1))*4**rng.uniform(-3, 1)))
            except OverflowError:
                continue
            if valid(x := (d, *case[1:])):
                out.append(("past the direct motion", x))
    return out[:n]


def every_switch(rng, n):
    out = switching(rng, n//2) + past_direct(rng, n//10) + at_cap(rng, n//10) + corners(rng, n//20) + subnormal(rng, n//100)
    levels = rt.pjgeneral_level_cases(rng, n//10, wide=rng.random() < .5)
    out += [("float levels", (nudge(x[0], rng.randint(-5, 5)), *x[1:])) for x in levels]
    while len(out) < n:
        case = tuple(mutate(rng, rng.choice(out)[1]))
        if valid(case):
            out.append(("mutated", case))
    return out


# ---------------------------------------------------------------------------
# Modes. A worker returns (tally, {name: [examples]}).
# ---------------------------------------------------------------------------

class Notes:
    def __init__(self):
        self.tally, self.found = Counter(), {}

    def add(self, name, case=None, detail=""):
        self.tally[name] += 1
        if case is not None and len(self.found.setdefault(name, [])) < KEEP:
            self.found[name].append((" ".join(map(repr, case)), str(detail)))

    def result(self):
        return self.tally, self.found


def hard_cases(rng, n):
    out = every_switch(rng, n)
    out += [("random", x) for x in rt.pjgeneral_random_cases(rng, n//10) + rt.pjgeneral_wide_cases(rng, n//10)]
    return out


class Slow(Exception):
    pass


def give_up(*_):
    raise Slow("no answer in time")


def checker_work(job):
    args, seed, until = job
    rng, notes = random.Random(seed), Notes()
    signal.signal(signal.SIGALRM, give_up)
    while time.time() < until:
        for name, case in hard_cases(rng, 200):
            if not valid(case) or time.time() > until:
                continue
            digits = digits_for(case)
            if digits > 300 and rng.random() < .95:
                continue
            notes.add("cases")
            start = time.perf_counter()
            signal.alarm(20)
            try:
                bounds = pjgeneral_bounds(tuple(map(Q, case)))
            except (ValueError, Slow) as error:
                notes.add(f"FAIL {error}: {name}", case)
                continue
            finally:
                signal.alarm(0)
            spent = time.perf_counter() - start
            if spent > .1:
                notes.add("enclosure slower than 0.1 s", case, f"{spent:.3f} s")
            signal.alarm(5)
            try:
                try:
                    wrong = second_opinion(case, bounds, rng, digits)
                except Slow:  # p + z and p - z nearly 0: the displacement is flat over a whole stretch of levels
                    notes.add("too flat for the level search, only single durations compared", case)
                    signal.alarm(20)
                    wrong = second_opinion(case, bounds, rng, digits, levels=False)
            except (ArithmeticError, RecursionError, ValueError, Slow) as error:
                notes.add(f"second method failed: {type(error).__name__}", case, error)
                continue
            finally:
                signal.alarm(0)
            if wrong:
                notes.add(f"FAIL second method differs: {name}", case, wrong)
            else:
                notes.add(f"agrees: {name}")
    return notes.result()


def exact_time(case, tokens):
    """Of the binary64 words that the row stands for, not of its 17 digits."""
    return sum(t for t, _ in pjgeneral_phases(case, map(float, tokens[1:])))


def judge(notes, case, tokens):
    """Checks a row, and counts the nearby answers."""
    try:
        found = check.position_jerk_general_result(case, tokens[0], numbers(tokens[1:]))
    except (ValueError, ArithmeticError) as error:
        notes.add(f"FAIL {error}", case, " ".join(tokens))
        return
    notes.tally["rows checked"] += 1
    if found and is_nearby(case, found[0]):
        notes.add("nearby answer", case, f"{float(found[0])!r} s")


def missing(notes, i, case, lost, program=""):
    """A case without a row is a failure too, unless its crash or hang is already noted."""
    if str(i) not in lost:
        notes.add(f"FAIL{program} no row", case)


def is_nearby(case, time):
    """Whether a time that the checker accepts is the spec's nearby answer."""
    return time < pjgeneral_bounds(tuple(map(Q, case)))[0]*(1 - Q(1, 2**11))


def rescale(case, i, k):
    """Lengths times 2^i and times 2^k, or None where a word rounds."""
    powers = (i, i-k, i-2*k, i-k, i-2*k, i-k, i-2*k, i-3*k)
    out = tuple(x * 2.0**n for x, n in zip(case, powers))
    exact = all(math.isfinite(y) and Q(y) == Q(x)*Q(2)**n for x, y, n in zip(case, out, powers))
    return out if exact else None


def relatives(rng, case):
    yield "mirror", mirror(case), Q(1)
    yield "reversal", reverse(case), Q(1)
    k = rng.randint(-4, 4)
    other = rescale(case, rng.randint(-8, 8), k)
    if other and all(L_LO <= Q(x) < WIDE_L_HI for x in (*case[5:], *other[5:])):
        yield "powers of two", other, Q(2)**k


def switch_work(job):
    args, seed, until = job
    rng, notes = random.Random(seed), Notes()
    while time.time() < until:
        batch = every_switch(rng, 400)
        rows, gone, spent = answers(args.binary, text([x for _, x in batch]), 60)
        notes.tally["binary microseconds"] += int(1e6*spent)
        for i, why in gone.items():
            notes.add(f"FAIL {why}", batch[int(i)][1])
        others = [(i, name, x, scale) for i, (_, case) in enumerate(batch)
                  if i % 4 == 0 and all(map(math.isfinite, case)) for name, x, scale in relatives(rng, case)]
        related, lost, _ = answers(args.binary, text([x for _, _, x, _ in others]), 60)
        for i, why in lost.items():
            notes.add(f"FAIL {why}", others[int(i)][2])
        for i, (_, _, x, _) in enumerate(others):
            if str(i) not in related:
                missing(notes, i, x, lost)
        still = [i for i, (_, x) in enumerate(batch) if x[2] == x[4] == 0]
        state, lost, _ = answers(args.state_binary, text([(x[0], x[1], x[3], *x[5:]) for i in still
                                                          for x in [batch[i][1]]], "pjstate"), 60)
        for i, why in lost.items():
            notes.add(f"FAIL position_jerk_state {why}", batch[still[int(i)]][1])
        for m, i in enumerate(still):
            if str(m) not in state:
                missing(notes, m, batch[i][1], lost, " position_jerk_state")
        for i, (name, case) in enumerate(batch):
            tokens = rows.get(str(i))
            notes.add("cases")
            notes.add(f"kind {name}")
            if tokens is None:
                missing(notes, i, case, gone)
                continue
            notes.add(tokens[0])
            judge(notes, case, tokens)

        def compare(name, i, mine, other, time_of, scale, jerk, verify):
            """verify checks the other row; the loop above has checked mine."""
            case = batch[i][1]
            notes.add(f"relation {name}")
            if mine is None or other is None:
                return
            if mine[0] != other[0]:
                if INVALID in (mine[0], other[0]):
                    notes.add(f"FAIL {name}: status", case, f"{mine[0]} and {other[0]}")
                elif scale == 1:  # one side is a nearby answer, or wrong
                    notes.add(f"relation {name}: only one side has an answer", case)
                    verify(other)
                return
            if mine[0] == "ok":
                one, two = exact_time(case, mine)*scale, time_of(other)
                tiny = [scale*Q(1, 2**1074)/Q(case[7]), Q(1, 2**1074)/jerk if jerk else 4*Q(1, 2**1074)]
                if abs(one - two) > (one + two + sum(tiny))*Q(1, 2**52)*Q(1001, 1000) + sum(tiny):  # both bounds
                    if is_nearby(case, min(one, two)/scale):  # each side may take another e
                        notes.add(f"relation {name}: other times for nearby answers", case)
                        verify(other)
                    else:
                        notes.add(f"FAIL {name}: time", case, f"{float(one)!r} and {float(two)!r}")

        for m, (i, name, x, scale) in enumerate(others):
            compare(name, i, rows.get(str(i)), related.get(str(m)), lambda o, x=x: exact_time(x, o), scale,
                    Q(x[7]), lambda o, x=x: judge(notes, x, o))
        for m, i in enumerate(still):
            def state_time(o):
                g = list(map(Q, map(float, o[1:])))
                return 2*g[0] + g[1] + g[2] + 2*g[3] + g[4]

            def state_check(o, i=i):
                x = batch[i][1]
                try:
                    check.position_jerk_state_result((x[0], x[1], x[3], *x[5:]), o[0], numbers(o[1:]))
                except (ValueError, ArithmeticError) as error:
                    notes.add(f"FAIL position_jerk_state {error}", x, " ".join(o))
            compare("position_jerk_state", i, rows.get(str(i)), state.get(str(m)), state_time, Q(1), None, state_check)
    return notes.result()


# ---------------------------------------------------------------------------
# A control loop
# ---------------------------------------------------------------------------

def state_at(case, tokens, t):
    """Exact (displacement, speed, acceleration) of an answer after t seconds."""
    _, vel, acc, *_ = map(Q, case)
    x = Q(0)
    for length, slope in pjgeneral_phases(case, map(float, tokens[1:])):
        s = min(t, length)
        x += s*(vel + s*(acc/2 + s*slope/6))
        vel += s*(acc + s*slope/2)
        acc += s*slope
        t -= s
        if not t:
            break
    return x, vel, acc


class Move:
    """One move under way: the last plan, its age, and where it started."""

    def __init__(self, rng):
        self.kind = rng.choice(("rest to rest", "moving start", "moving target", "target at the speed limit",
                                "accelerating target"))
        digits = rng.choice((2, 3, 17))
        while True:
            pick = lambda lo, hi: float(f"{rng.uniform(lo, hi):.{digits}g}")  # noqa: E731
            v, a, j = pick(.1, 3), pick(.5, 15), pick(2, 200)
            u, b, w, f = 0., 0., 0., 0.
            if self.kind != "rest to rest":
                u, b = pick(-v, v), pick(-a, a)
            if self.kind == "target at the speed limit":
                w = rng.choice((v, -v))
            elif self.kind in ("moving target", "accelerating target"):
                w = pick(-.95*v, .95*v)
            if self.kind == "accelerating target":
                f = pick(-a, a)
            self.p, self.goal = pick(-2, 2), pick(-2, 2)
            self.u, self.b, self.rest = u, b, (w, f, v, a, j)
            if valid(self.case()):
                break
        self.plan, self.left, self.steps, self.first = None, None, 0, None

    def case(self):
        return (self.goal - self.p, self.u, self.b, *self.rest)

    def follow(self, case, tokens, total):
        self.plan, self.age, self.total = (self.p, case, tokens), Q(0), total
        self.first = self.first or total

    def step(self, dt):
        """Whether the move goes on."""
        self.age += dt
        self.steps += 1
        self.left = self.total - self.age
        if self.left <= 0:
            return False
        start, case, tokens = self.plan
        x, vel, acc = state_at(case, tokens, self.age)
        self.p, self.u, self.b = float(Q(start) + x), float(vel), float(acc)
        return True


def refusal(case):
    """(cause, how far past the limit in units of 2^-52 of it) of ErrorInvalidInput."""
    if not all(map(math.isfinite, case)):
        return "not finite", 0
    _, u, b, w, f, v, a, j = map(Q, case)
    if not all(L_LO <= x < WIDE_L_HI for x in (v, a, j)):
        return "limit outside the accepted range", 0
    past = {"start speed over the limit": abs(u)/v, "target speed over the limit": abs(w)/v,
            "start acceleration over the limit": abs(b)/a, "target acceleration over the limit": abs(f)/a,
            "settled start speed over the limit": abs(u + b*abs(b)/(2*j))/v,
            "settled target speed over the limit": abs(w - f*abs(f)/(2*j))/v}
    for name, x in past.items():
        if x > 1:
            return name, float((x - 1)*2**52)
    return None, 0


GROWTH = (1e-9, 1e-6, 1e-3, 1e-1)


def growth(extra):
    names = ["up to 1e-9 s", "1e-9 to 1e-6 s", "1e-6 to 1e-3 s", "1e-3 to 0.1 s", "over 0.1 s"]
    return names[sum(extra > x for x in GROWTH)]


def loop_work(job):
    """Counts steps, and with "moves" the moves that have such a step at all."""
    args, seed, until = job
    rng, notes = random.Random(seed), Notes()
    largest = Counter()
    while time.time() < until:
        dt = Q(rng.choice((1/1000, 1/3000)))
        name = "1 ms" if dt > Q(1, 2000) else "1/3 ms"
        moves = [Move(rng) for _ in range(40)]
        for move in moves:
            move.seen = {f"{name}, {move.kind}: all"}
        done = []
        while moves:  # to the end of every move, also past the time
            asked = [m.case() for m in moves]
            rows, lost, _ = answers(args.binary, text(asked), 60)
            theirs, gone, _ = answers(args.ruckig, text(asked), 5) if args.ruckig else ({}, {}, 0)
            for i in lost:
                notes.add("FAIL crash or hang", asked[int(i)])
            for i in gone:
                notes.add(f"{name}: Ruckig crashes", asked[int(i)])
            going = []
            for i, (move, case) in enumerate(zip(moves, asked)):
                tokens, other = rows.get(str(i)), theirs.get(str(i))
                if tokens is None:  # not an answer, so the move is given up and not followed as after a refusal
                    missing(notes, i, case, lost)
                    move.seen.add(f"{name}, {move.kind}: no row")
                    done.append(move)
                    continue
                fresh = move.plan is None
                where = f"{name}, {move.kind}"

                def note(what, detail="", seen=True):
                    notes.add(f"{where}: {what}", case if seen else None, detail)
                    if seen:
                        move.seen.add(f"{where}: {what}")

                notes.tally[f"{name}: steps"] += 1
                notes.tally[f"{where}: steps"] += 1
                ok = tokens is not None and tokens[0] == "ok"
                if other and int(other[0]) < 0:
                    note(f"Ruckig refuses ({other[0]}), the binary {'answers' if ok else 'refuses'}")
                elif other and not fresh:
                    extra = float(Q(float(other[1])) - move.left)
                    note(f"Ruckig{'' if ok else ' where the binary refuses'} grows {growth(extra)}",
                         f"{float(move.left)!r} left, then {other[1]}", extra > 1e-9)
                if ok:
                    total = exact_time(case, tokens)
                    extra = 0 if fresh else float(total - move.left)
                    if extra > 1e-6 or rng.random() < .01:
                        judge(notes, case, tokens)
                    if not fresh:
                        note(f"grows {growth(extra)}", f"{float(move.left)!r} left, then {float(total)!r}",
                             extra > 1e-9)
                    move.follow(case, tokens, total)
                else:  # go on with the last plan
                    cause, past = refusal(case)
                    if past < 4504:  # 1e-12 of the limit
                        key = f"{name}: most units of 2^-52 past the limit by rounding"
                        largest[key] = max(largest[key], math.ceil(past))
                    note(f"refused, {cause}{' by rounding' if past < 4504 else ''}", f"{past:.3g} units of 2^-52")
                    if fresh:
                        done.append(move)
                        continue
                if not move.step(dt):
                    move.seen.add(f"{where}: arrives")
                elif move.steps*dt > 3*move.first + 1:
                    note("does not arrive in 3 times the first plan")
                else:
                    going.append(move)
                    continue
                done.append(move)
            moves = going
        for move in done:
            for what in move.seen:
                notes.tally[f"moves, {what}"] += 1
    tally, found = notes.result()
    for name, n in largest.items():
        tally[name] = n
    return tally, found


# ---------------------------------------------------------------------------
# Ruckig
# ---------------------------------------------------------------------------

def ask_ruckig(harness, cases_list, limit=5):
    """{index: (result, duration, (p, v, a) at the end, v and a at the middle)}, and the crashes."""
    lines = [f"{i} modes 1 position Time 1 0 {u!r} {b!r} {d!r} {w!r} {f!r} {v!r} {a!r} {j!r}"
             for i, (d, u, b, w, f, v, a, j) in enumerate(cases_list)]
    rows, gone, _ = answers(harness, lines, limit)
    out = {}
    for i, row in rows.items():
        row += ["nan"]*(6 - len(row)) if len(row) < 6 else []  # no motion, no states
        out[int(i)] = (int(row[0]), float(row[1]), tuple(map(float, row[3:6])), tuple(map(float, row[-2:])))
    return out, {int(i): why for i, why in gone.items()}


def misses(case, answer):
    """Where Ruckig's end state is off by more than the binary's proved bounds, with the absolute errors."""
    d, _, _, w, f, v, a, _ = case
    _, t, (x, speed, acc), (mid_v, mid_a) = answer
    out = []
    if not all(map(math.isfinite, (*case, t, x, speed, acc))):
        return [("a number that is not finite", math.inf)]
    for name, error, allowed in (("position", abs(Q(x) - Q(d)), Q(v)*max(Q(t), 0)/2**43),
                                 ("speed", abs(Q(speed) - Q(w)), Q(v)/2**43),
                                 ("acceleration", abs(Q(acc) - Q(f)), Q(a)/2**43)):
        if error > allowed:
            out.append((name, float(error)))
    if abs(mid_v) > v*(1 + 2**-43) or abs(mid_a) > a*(1 + 2**-43):
        out.append(("limit at the middle", max(abs(mid_v) - v, abs(mid_a) - a)))
    return out


def neighbours(case, n=4):
    """The case with one kinematic word moved by up to n units in the last place."""
    return [(*case[:i], nudge(case[i], k), *case[i+1:]) for i in range(5) for k in (-n, -1, 1, n)]


def differs(best, t):
    """Whether Ruckig's t is quicker (-1), slower (1) or the same (0)."""
    low, high = best*(1 - Q(1, 10**9)) - Q(1, 10**12), best*(1 + Q(1, 10**9)) + Q(1, 10**12)
    return -1 if t < low else int(t > high)


def causes(args, batch, notes, group):
    rows, lost, _ = answers(args.binary, text(batch), 60)
    for i, why in lost.items():
        notes.add(f"FAIL {why}", batch[int(i)])
    for i, case in enumerate(batch):
        if str(i) not in rows:
            missing(notes, i, case, lost)
    theirs, gone = ask_ruckig(args.ruckig, batch)
    notes.tally[f"{group}: cases"] += len(batch)
    for i, why in gone.items():
        notes.add(f"{group}: Ruckig {why}", batch[i], rows.get(str(i), ["?"])[0])
    unlike = []
    for i, answer in theirs.items():
        case, mine = batch[i], rows.get(str(i))
        solved = answer[0] >= 0 and math.isfinite(answer[1])
        if mine is None:
            continue
        if not solved:
            if mine[0] == "ok":
                notes.add(f"{group}: only the binary answers, Ruckig's result {answer[0]}", case)
            continue
        off = misses(case, answer)
        end = [f"{abs(x - y):.3g}" for x, y in zip(answer[2], (case[0], *case[3:5]))]
        where = "off the target" if off else "on the target"
        if mine[0] != "ok":
            if answer[1] <= T_HI:
                cause, past = refusal(case)
                size = "" if not past else " by rounding" if past < 4504 else " by more than 1e-12"
                why = f"{mine[0]}: {cause or 'least time over 7000 s'}{size}"
                notes.add(f"{group}: only Ruckig answers, {why}, {where}", case, f"{answer} {off}")
            continue
        best = exact_time(case, mine)
        side = differs(best, Q(answer[1]))
        if side:
            unlike.append((case, best, answer, side, off, end))
        else:
            notes.tally[f"{group}: same time, {where}"] += 1
    near = [x for case, *_ in unlike for x in neighbours(case)]
    times, lost, _ = answers(args.binary, text(near), 60) if near else ({}, {}, 0)
    for i, why in lost.items():
        notes.add(f"FAIL {why}", near[int(i)])
    for i, case in enumerate(near):
        if str(i) not in times:
            missing(notes, i, case, lost)
    for k, (case, best, answer, side, off, end) in enumerate(unlike):
        around = [exact_time(near[i], row) for i in range(20*k, 20*k + 20)
                  if (row := times.get(str(i))) and row[0] == "ok"]
        t = Q(answer[1])
        jump = any(side*(x - best) > 0 and differs(x, t)*side <= 0 for x in around)
        if case[0] == 0 and case[1] == case[3] and case[2] == case[4]:
            cause = "start is the target"
        elif jump:
            cause = "a word of the input 4 units off has that least time"
        elif side < 0:
            cause = "misses the target in " + ", ".join(x for x, _ in off) if off else (
                "ends within the binary's own bounds of the target")
        else:
            cause = f"longer by {'less' if t < best*Q(101, 100) else 'more'} than 1%"
        if side < 0 and jump:
            cause += ", off the target" if off else ", on the target"
        notes.add(f"{group}: Ruckig is {'quicker' if side < 0 else 'slower'}, {cause}", case,
                  f"{float(best)!r} against {answer[1]!r}, end off by {' '.join(end)}")


def ruckig_work(job):
    args, seed, until = job
    rng, notes = random.Random(seed), Notes()
    while time.time() < until:
        ordinary = rt.pjgeneral_random_cases(rng, 400)
        causes(args, ordinary, notes, "ordinary")
        causes(args, [x for _, x in every_switch(rng, 200)], notes, "switching")
        wide = rt.pjgeneral_wide_cases(rng, 200)
        causes(args, wide + [tuple(mutate(rng, rng.choice(wide + ordinary))) for _ in range(200)], notes, "whole range")
    return notes.result()


def shrink(case, bad):
    """Shorter decimals with the same trouble. bad(cases) tells for each whether it has it."""
    case, again = tuple(case), True
    while again:
        again = False
        for i in range(8):
            size = len(repr(case[i]))
            options = [0., 1., -1.] + [float(f"{case[i]:.{n}g}") for n in range(1, 15)]
            others = [(*case[:i], x, *case[i+1:]) for x in options if x != case[i] and len(repr(x)) < size]
            for other, still in zip(others, bad(others) if others else []):
                if still:
                    case, again = other, True
                    break
    return case


def shortest(args, name, case):
    """The first example of a class of `causes`, shrunk, with its detail."""
    group = name.split(":")[0]

    def look(cases_list):
        out = []
        for x in cases_list:
            notes = Notes()
            causes(args, [x], notes, group)
            out.append(notes.found.get(name))
        return out
    small = shrink(case, look)
    return (look([small])[0] or [(" ".join(map(repr, small)), "")])[0]


WORK = {"checker": checker_work, "switch": switch_work, "loop": loop_work, "ruckig": ruckig_work}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=WORK)
    parser.add_argument("--binary", default=BINARY)
    parser.add_argument("--state-binary", default=STATE_BINARY)
    parser.add_argument("--ruckig", default=RUCKIG)
    parser.add_argument("--seconds", type=float, default=50)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--seed", type=int, default=300)
    parser.add_argument("--shrink", action="store_true", help="ruckig: shorten the first example of every class")
    parser.add_argument("--out")
    args = parser.parse_args()
    until = time.time() + args.seconds
    tally, found = Counter(), {}
    with ProcessPoolExecutor(args.jobs) as pool:
        for t, f in pool.map(WORK[args.mode], [(args, f"{args.mode}/{args.seed}/{k}", until)
                                               for k in range(args.jobs)]):
            for name, n in t.items():
                tally[name] = max(tally[name], n) if "most units" in name else tally[name] + n
            for name, rows in f.items():
                found[name] = (found.get(name, []) + rows)[:KEEP]
    if args.shrink and args.mode == "ruckig":
        for name, rows in found.items():
            rows.insert(0, shortest(args, name, map(float, rows[0][0].split())))
    failed = sum(n for name, n in tally.items() if name.startswith("FAIL"))
    print(f"{args.mode} seed {args.seed}: {failed} failures")
    for name, n in sorted(tally.items()):
        print(f"  {n:9d}  {name}")
        for case, detail in found.get(name, [])[:2]:
            print(f"             {case} -> {detail}"[:330])
    if args.out:
        with open(args.out, "w") as stream:
            json.dump({"mode": args.mode, "seed": args.seed, "tally": tally, "found": found}, stream, indent=1)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
