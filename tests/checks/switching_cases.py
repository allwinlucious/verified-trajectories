"""Inputs of `position_jerk_general` on the switches of its profiles, built in exact arithmetic.

tests/unit/test_second_method_checker.py draws them with a fixed seed, to compare the checker's enclosures of T* with the second
method.
"""
import math
from fractions import Fraction as Q

from common import position_jerk_general_error, up, down


def valid(case):
    return position_jerk_general_error(case) is None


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
