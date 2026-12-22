"""Enclose P6's least real contact using integer polynomial signs and rational intervals."""

from fractions import Fraction as Q
from math import isqrt, lcm


def isolate(poly, low, high):
    """Cover the roots by integer points and adjacent pairs, flagging proven existence."""
    degree = len(poly) - 1
    if degree == 1:
        x, r = divmod(-poly[1], poly[0])
        if low <= x and x + bool(r) <= high:
            yield x, x + bool(r), True
        return

    def value(x):
        y = poly[0]
        for c in poly[1:]:
            y = y*x + c
        return y

    derivative = [x*(degree-i) for i, x in enumerate(poly[:-1])]
    left = low
    f = value(left)
    if not f:
        yield left, left, True
    cuts = sorted({(x, y) for x, y, _ in isolate(derivative, low, high)})
    for right, end in (*cuts, (high, high)):
        if right < left:
            continue
        g = value(right)
        if not g:
            yield right, right, True
        if f*g < 0:
            a, b = left, right
            while b-a > 1:
                m = (a+b)//2
                y = value(m)
                if not y:
                    a = b = m
                elif y*f > 0:
                    a = m
                else:
                    b = m
            yield a, b, True
        left, f = end, value(end)
        if right < end:
            # Even roots may hide inside a derivative box. Bound the total
            # variation across its unit width by a bound on |P'|.
            slope = 0
            for c in derivative:
                slope = slope*max(abs(right), abs(end)) + abs(c)
            if not f:
                yield end, end, True
            if abs(g) <= slope:
                yield right, end, f*g < 0


def boxes(coeffs, low, high, scale):
    den = lcm(*(x.denominator for x in coeffs))
    poly = [int(x*den)*scale**i for i, x in enumerate(coeffs)]
    for x, y, sure in isolate(poly, int(low*scale), int(high*scale)):
        yield Q(x, scale), Q(y, scale), sure


def contacts(d, u, b, w, f, v, a, scale):
    l, r = u-b*b/2, w-f*f/2
    target = d + l*b - r*f + (b**3-f**3)/6
    delta, aa = r-l, a*a

    def ramps():
        if delta == target == 0 and f >= b:
            yield f-b, f-b, True
        poly = [1, 0, 4*(l+r), -4*target, -delta**2]
        for x, y, sure in boxes(poly, 0, 2*a, scale):
            # Even a box containing zero must allow |delta| = |p-z| (p+z).
            if not y or abs(delta) > 2*a*y:
                continue
            if not x and delta:
                yield max(Q(0), f-b), 2*y+f-b, False
                continue
            dl, dh = sorted((delta/x, delta/y)) if delta else (0, 0)
            p, P = (x+dl)/2, (y+dh)/2
            z, Z = (x-dh)/2, (y-dl)/2
            if P < b or Z < -f or p > a or z > a or (min(p, z) > 0 and l+p*p > v):
                continue
            feasible = p >= b and z >= -f and max(P, Z) <= a and (min(P, Z) <= 0 or l+P*P <= v)
            yield 2*x+f-b, 2*y+f-b, sure and feasible
        for start, stop, lower in ((l, r, -f), (r, l, b)):
            k = aa+stop-start
            poly = [1, 2*a, k+l+r, 4*a*stop, (l+r)*k-2*a*target]
            for x, y, sure in boxes(poly, -a, a, scale):
                # The grid contains zero so the square is monotone in this box.
                m, M = sorted((stop+x*x, stop+y*y))
                h, H = (m-start-aa)/a, (M-start-aa)/a
                if H < 0 or y < lower or (x > 0 and m > v):
                    continue
                feasible = h >= 0 and x >= lower and (y <= 0 or M <= v)
                yield 2*(a+x)+h+f-b, 2*(a+y)+H+f-b, sure and feasible
        poly = [2, 2*aa, aa*(l+r)-l*l-r*r-2*a*target]
        for x, y, sure in boxes(poly, -v, v, scale):
            if y >= max(l, r)+aa:
                t = 2*a+f-b
                yield t+(2*x-l-r)/a, t+(2*y-l-r)/a, sure and x >= max(l, r)+aa

    yield from ramps()

    def ramp(g):
        if g > aa:
            return a+g/a, a+g/a
        n = isqrt(g*scale*scale // 1)
        return Q(2*n, scale), Q(2*(n + (n*n != g*scale*scale)), scale)

    x, X = ramp(v-l)
    y, Y = ramp(v-r)
    m, M = sorted(((v+l)*x, (v+l)*X))
    n, N = sorted(((v+r)*y, (v+r)*Y))
    c, C = (2*target-M-N)/(2*v), (2*target-m-n)/(2*v)
    if C >= 0:
        yield x+y+c+f-b, X+Y+C+f-b, c >= 0


def bounds(case):
    d, u, b, w, f, v, a, j = case
    if d == 0 and u == w and b == f:
        return Q(0), Q(0)
    # Make the polynomial search endpoints exact grid points.
    for bits in (100, 240, 1200, 2400):
        scale = max(1 << bits, (v*j).denominator, a.denominator)
        candidates = [row for s in (1, -1) for row in contacts(
            s*d*j*j, s*u*j, s*b, s*w*j, s*f, v*j, a, scale)]
        lo = max(Q(0), min(x for x, _, _ in candidates))
        hi = min((y for _, y, sure in candidates if sure), default=None)
        if hi is not None and 0 <= hi-lo <= hi / 2**80 + Q(1, 2**1100):
            return lo/j, hi/j
    raise ValueError("unresolved contact at the root isolation precision limit")
