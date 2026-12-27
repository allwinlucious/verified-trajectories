"""A second method for the least time of `position_jerk_general`, to judge the checker's enclosures with.

It shares no code or equation solving with `pjgeneral_bounds`: `level_search` walks over all the profiles of the envelope
with interval bounds, and `reach` finds the least and the greatest displacement of one duration from the pointwise bounds
of the acceleration. tests/unit/test_second_method_checker.py compares the two. No program is involved.
"""
from decimal import Decimal as Dec
from decimal import getcontext, localcontext
from fractions import Fraction as Q


def dec(x):
    x = Q(x)
    return Dec(x.numerator) / x.denominator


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
