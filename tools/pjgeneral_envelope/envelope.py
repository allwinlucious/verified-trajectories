"""A prototype, not the solver: the least duration without polynomial roots of the contacts.

Split the velocity-feasible durations into windows and each window where the slope of the
displacement envelope may vanish, then bisect on the first piece that reaches the target.
Decimal arithmetic with a tolerance, so it decides nothing exactly. See
rattle/position_jerk_general/NOTES.md. Scaled units: jerk 1.
"""
from decimal import Decimal as D, getcontext

ZERO, ONE, TWO = D(0), D(1), D(2)


def cfg(prec):
    getcontext().prec = prec
    getcontext().Emin = -999999
    getcontext().Emax = 999999


def tol(*xs):
    return (ONE + max(abs(x) for x in xs)) * D(10) ** (-(getcontext().prec * 3 // 4))


class P:
    def __init__(s, d, u, b, w, f, v, a):
        s.D, s.u, s.b, s.w, s.f, s.V, s.A = d, u, b, w, f, v, a
        s.l, s.r = u - b * b / 2, w - f * f / 2
        s.Dl = s.r - s.l
        s.corr = s.l * b - s.r * f + (b ** 3 - f ** 3) / 6

    def mirror(s):
        return P(-s.D, -s.u, -s.b, -s.w, -s.f, s.V, s.A)

    # switches for duration T, ignoring the speed cap
    def switches(s, T):
        A, Dl = s.A, s.Dl
        S = T - s.f + s.b
        x = S / 2
        if x <= 0:
            return s.b, -s.b, ZERO, ZERO
        p, z = (x + Dl / x) / 2, (x - Dl / x) / 2
        if p <= A and z <= A:
            return p, z, ZERO, ZERO
        if Dl >= 0:
            z = -A + max(ZERO, A * S - Dl).sqrt()
            if z <= A:
                return A, z, (Dl + z * z - A * A) / A, ZERO
        else:
            p = -A + max(ZERO, A * S + Dl).sqrt()
            if p <= A:
                return p, A, ZERO, (p * p - Dl - A * A) / A
        h = (S - 4 * A + Dl / A) / 2
        return A, A, h, S - 4 * A - h

    def U(s, T):
        """Largest displacement in duration T (T velocity-feasible), and its slope."""
        p, z, h, k = s.switches(T)
        l, r, V, A = s.l, s.r, s.V, s.A
        m = l + p * p + p * h
        if p >= 0 and z >= 0 and m > V:
            def ramp(g):
                return (g.sqrt(), ZERO) if g <= A * A else (A, (g - A * A) / A)
            p, h = ramp(V - l)
            z, k = ramp(V - r)
            c = T - s.f + s.b - (2 * p + h + 2 * z + k)
            W = ((V + l) * (2 * p + h) + (V + r) * (2 * z + k)) / 2 + V * c
            return W - s.corr, V
        W = ((m + l) * (2 * p + h) + (m + r) * (2 * z + k)) / 2
        return W - s.corr, m + p * z / 2

    def critical(s):
        """Durations where the slope of U may vanish: square radicals only."""
        l, r, A, Dl = s.l, s.r, s.A, s.Dl
        shift = s.f - s.b
        out = []
        # no holds: 3x^4 + 4(l+r)x^2 + Dl^2 = 0
        disc = 16 * (l + r) ** 2 - 12 * Dl * Dl
        if disc >= 0:
            for sg in (1, -1):
                q = (-4 * (l + r) + sg * disc.sqrt()) / 6
                if q > 0:
                    out.append(2 * q.sqrt() + shift)
        # one hold: y^2 + A y/2 + end = 0
        for end, other, sign in ((r, l, 1), (l, r, -1)):
            disc = A * A / 4 - 4 * end
            if disc >= 0:
                for sg in (1, -1):
                    y = (-A / 2 + sg * disc.sqrt()) / 2
                    if -A <= y <= A:
                        S = 2 * A + 2 * y + (end - other + y * y - A * A) / A
                        out.append(S + shift)
        # two holds: m = -A^2/2
        m = -A * A / 2
        h, k = (m - l - A * A) / A, (m - r - A * A) / A
        out.append(4 * A + h + k + shift)
        return out

    def windows(s):
        """Closed windows [start, end] of velocity-feasible durations; end None = infinite."""
        A, b, f = s.A, s.b, s.f
        dv = s.w - s.u
        sm = b + f
        holes = []
        for sign in (1, -1):
            K = sign * dv + (b * b + f * f) / 2
            if K > 0:
                q = sign * sm
                if K <= A * A:
                    hi = 2 * K.sqrt() - q
                else:
                    hi = (sign * dv - (2 * A * A - b * b - f * f) / 2) / A + 2 * A - q
                holes.append((-2 * K.sqrt() - q, hi))
        t = abs(f - b)
        out = []
        start = t
        for lo, hi in sorted(holes):
            if hi <= start:
                continue
            if lo < start:
                start = hi
            else:
                out.append((start, lo))
                start = hi
        out.append((start, None))
        return out


def bisect(pred, lo, hi, digits=45):
    eps = D(10) ** (-digits)
    floor = D(10) ** (-(getcontext().prec * 3 // 5))
    while hi - lo > hi * eps + floor:
        mid = (lo + hi) / 2
        if mid == lo or mid == hi:
            break
        if pred(mid):
            hi = mid
        else:
            lo = mid
    return hi


def least(p, split=True, stats=None, digits=45):
    """Least duration (scaled). split=False is the naive one-bisection-per-window hypothesis."""
    q = p.mirror()
    for start, end in p.windows():
        X = p.U(start)[0]
        near = tol(p.D, X, p.corr)
        if abs(p.D - X) <= near:
            return start
        side = p if p.D > X else q

        def reached(T):
            return side.U(T)[0] >= side.D

        def touches(T):
            return side.U(T)[0] >= side.D - tol(side.D, side.corr)

        cuts = sorted(t for t in side.critical() if t > start and (end is None or t < end)) if split else []
        prev = start
        for t in cuts:
            if touches(t):
                if stats is not None and not reached(t):
                    stats["tangent"] = stats.get("tangent", 0) + 1
                return bisect(touches, prev, t, digits)
            prev = t
        if end is not None:
            if touches(end):
                return bisect(touches, prev, end, digits)
            continue
        hi = max(prev, ONE) * 2
        while not reached(hi):
            hi *= 2
        return bisect(reached, prev, hi, digits)
    raise ValueError("no time")


def t_star(d, u, b, w, f, v, a, j, **kw):
    d, u, b, w, f, v, a, j = (D(x) for x in (d, u, b, w, f, v, a, j))
    if d == 0 and u == w and b == f:
        return ZERO
    return least(P(d * j * j, u * j, b, w * j, f, v * j, a), **kw) / j
