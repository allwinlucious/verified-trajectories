"""Exact model of the search on the switch level y = z + k of the upper envelope.

Every test is the sign of q + c sqrt(w) for rationals, so nothing here is tolerant. The least
time is an explicit function of the first level that reaches the target or the speed limit.

    python3 tools/pjgeneral_envelope/level.py edge|adv|tick|pj COUNT [SEED] [JOBS]

compares its bracket with the exact enclosures of tests/pjgeneral_bounds.py."""
from fractions import Fraction as Q
def sgn(x): return (x > 0) - (x < 0)
def sg1(q, c, w):
    "sign of q + c sqrt(w), w>=0"
    a, b = sgn(q), sgn(c) * sgn(w)
    if a * b >= 0: return a or b
    return a * sgn(q*q - c*c*w)

class Side:
    def __init__(s, D, u, b, w, f, V, A):
        l, r = u - b*b/2, w - f*f/2
        s.rev = r < l or r == l and b < 0
        if s.rev: u, b, w, f, l, r = w, -f, u, -b, r, l
        s.u,s.b,s.w,s.f,s.V,s.A,s.l,s.r = u,b,w,f,V,A,l,r
        s.D, s.c = D, r-l
        s.W = D + l*b - r*f + (b**3 - f**3)/6
        s.g2 = b*b - s.c
        s.hill = b > 0 and s.g2 > 0
        s.low = not s.hill or f*f >= s.g2     # window starting at y=-f
        s.gap = s.hill and f > 0 and f*f >= s.g2
        # y = q + e*sqrt(w): special points as (q, e, w)
        s.start = (-f, 0, Q(0)) if s.low else (Q(0), 1, s.g2)
        s.second = (Q(0), 1, s.g2)
    # field: numbers x0 + x1*sqrt(w)
    def val(s, pt, pb=None):
        """At y=pt return (p, y, w) as pairs in one radical, or None if p is a hold (p=A)"""
        A, c = s.A, s.c; q, e, w = pt
        if e == 0:
            g = c + q*q
            if g <= A*A: return ((Q(0), Q(1)), (q, Q(0)), g, False)
            return ((A, Q(0)), (q, Q(0)), Q(0), True)
        # y = e sqrt w, p rational: p = b at +-g, p = A at the junction
        g = c + w
        return ((pb, Q(0)), (Q(0), Q(e)), w, False)
    def phi_ge(s, v, W=None):
        "sign of W_U(y) - W"
        p, y, w, hold = v; A, l, r, c = s.A, s.l, s.r, s.c
        mul = lambda a, b: (a[0]*b[0] + a[1]*b[1]*w, a[0]*b[1] + a[1]*b[0])
        add = lambda a, b: (a[0]+b[0], a[1]+b[1])
        k = (Q(0), Q(0))
        if y[1] == 0 and y[0] > A: k = (y[0]-A, Q(0)); y = (A, Q(0))
        m = add((r, Q(0)), add(mul(y, y), mul(y, k)))
        h = (Q(0), Q(0))
        if hold: h = ((m[0]-l-A*A)/A, m[1]/A)
        t = add(mul(add(m, (l, 0)), add(add(p, p), h)), mul(add(m, (r, 0)), add(add(y, y), k)))
        return sg1(t[0] - 2*s.W, t[1], w)
    def slope(s, v):
        "sign of phi = dU/dT for y<=0"
        p, y, w, hold = v
        mul = lambda a, b: (a[0]*b[0] + a[1]*b[1]*w, a[0]*b[1] + a[1]*b[0])
        a, b = mul(y, y), mul(y, p)
        return sg1(s.r + a[0] + b[0]/2, a[1] + b[1]/2, w)
    def right(s, v, hold):
        "right of the vertex of phi: hold 4y+A>=0; ramp x^4*3>=c^2 with x=p+y  <=>  p^2+4py+y^2>=0"
        p, y, w, _ = v
        if hold: return sg1(4*y[0] + s.A, 4*y[1], w) >= 0
        mul = lambda a, b: (a[0]*b[0] + a[1]*b[1]*w, a[0]*b[1] + a[1]*b[0])
        a, b, d = mul(p, p), mul(p, y), mul(y, y)
        return sg1(a[0]+4*b[0]+d[0], a[1]+4*b[1]+d[1], w) >= 0
    def inner(s, a, b, hold):
        "an interior maximum on the segment (a,b)?"
        if s.right(a, hold) or s.slope(a) <= 0: return False
        return s.slope(b) < 0 or s.right(b, hold)
    def top_hold(s):
        A, r, W = s.A, s.r, s.W; d = A*A/16 - r
        if d < 0: return False
        y = (-A/4, Q(-1)); mul = lambda a, b: (a[0]*b[0] + a[1]*b[1]*d, a[0]*b[1] + a[1]*b[0])
        y2 = mul(y, y)
        t1 = mul((s.l+s.r+y2[0], y2[1]), (A*A+s.c+y2[0], y2[1])); t2 = mul((2*A*y[0], 2*A*y[1]), (2*r+y2[0], y2[1]))
        return sg1(t1[0]+t2[0]-2*A*W, t1[1]+t2[1], d) >= 0
    def top_ramp(s):
        S, c, W = s.l+s.r, s.c, s.W; e = 4*S*S - 3*c*c
        if S >= 0 or e < 0 or W >= 0: return False
        X = (-2*S/3, Q(-1, 3)); mul = lambda a, b: (a[0]*b[0] + a[1]*b[1]*e, a[0]*b[1] + a[1]*b[0])
        z = (X[0] + 2*S, X[1]); t = mul(X, mul(z, z))
        return sg1(t[0] - W*W, t[1], e) <= 0

def search(s, second):
    """Return (lo, hi) dyadic bracket of y offset, base, or None if the window does not reach the target"""
    A, c, f = s.A, s.c, s.f
    J2 = A*A - c
    if second or not s.low: st = s.second; pos0 = Q(0); domain = lambda y: y >= 0 and y*y >= s.g2
    else: st = s.start; pos0 = -f; domain = None
    if not second and s.low and f > 0:
        end = (Q(0), -1, s.g2) if s.gap else (Q(0), 0, Q(0))
        vend = s.val(end, s.b) if s.gap else s.val(end)
        a = s.val(st)
        if s.phi_ge(a) == 0: return 'at', -f
        segs = []
        if a[3]:   # starts in hold
            if J2 <= 0 or (s.gap and s.g2 > J2): segs = [(a, vend, True)]      # -g left of the junction
            else:
                j = s.val((Q(0), -1, J2), A); segs = [(a, j, True), (j, vend, False)]
        else: segs = [(a, vend, False)]
        for (p, q, hold) in segs:
            early = s.inner(p, q, hold) and (s.top_hold() if hold else s.top_ramp())
            if early or s.phi_ge(q) >= 0:
                def reached(y, hold=hold, early=early):
                    if y >= 0 : return True
                    if s.gap and y*y <= s.g2: return True
                    if hold and J2 >= 0 and y*y <= J2: return True
                    if not hold and y*y > J2: return False
                    v = s.val((y, 0, Q(0)))
                    return s.phi_ge(v) >= 0 or early and (s.slope(v) <= 0 or s.right(v, hold))
                return 'root', -f, reached
        if s.gap: return None
        pos0 = Q(0)
    else:
        v = s.val(st, s.b) if st is s.second else s.val(st)
        if s.phi_ge(v) == 0: return ('at', -f) if st is s.start else ('atg', s.g2)
    def reached(y):
        if domain and not domain(y): return False
        k = max(y - A, 0); z = min(y, A)
        return s.r + z*z + z*k >= s.V or s.phi_ge(s.val((y, 0, Q(0)))) >= 0
    return 'cap', pos0, reached

def bracket(reached, base, bits=1100, rel=110):
    # least k>0 with reached(base + k/2^bits), adaptively
    one = Q(1, 2**bits); hi = 1
    while not reached(base + hi*one): hi *= 2
    lo = hi//2 if hi > 1 else 0
    while hi - lo > max(1, hi >> rel):
        m = (lo+hi)//2
        if reached(base + m*one): hi = m
        else: lo = m
    return base + lo*one, base + hi*one

def isq(x, bits=1200):
    from math import isqrt
    n = (x.numerator << (2*bits)) // x.denominator
    return Q(isqrt(n), 1 << bits)
def duration(s, y, up):
    e = Q(up, 2**1190)
    z = min(y, s.A); k = max(y - s.A, 0); m = s.r + z*z + z*k; g = m - s.l
    if g <= s.A**2: p = isq(g) + e; h = Q(0)
    else: p = s.A; h = (g - p*p)/p
    U = ((m+s.l)*(2*p+h) + (m+s.r)*(2*z+k))/2
    return 2*p + h + 2*z + k + s.f - s.b, U, m
def solve(case, info=None):
    D, u, b, w, f, V, A, J = map(Q, case); info = {} if info is None else info
    a = (D*J*J, u*J, b, w*J, f, V*J, A)
    up = Side(*a); dn = Side(-a[0], -a[1], -a[2], -a[3], -a[4], V*J, A)
    v = lambda s, n: s.val(s.second if n or not s.low else s.start, s.b)
    for n in (0, 1):
        x, y = up.phi_ge(v(up, n)) <= 0, dn.phi_ge(v(dn, n)) <= 0
        assert x or y, "start"
        s = up if x else dn
        got = search(s, n)
        info.update(second=n, early=False, gap=s.gap, kind=got and got[0], down=not x, rev=s.rev)
        if got: break
        assert s.gap
        assert up.gap and dn.gap, "gaps"
    if got[0] == 'at': y0 = y1 = got[1]
    elif got[0] == 'atg': y0 = isq(got[1]); y1 = y0 + Q(1, 2**1190)
    else: y0, y1 = bracket(got[2], got[1])
    lo, U0, m0 = duration(s, y0, 0); hi, U1, m1 = duration(s, y1, 1)
    if m1 >= s.V: hi += max(0, s.W - U0)/s.V; lo += max(0, s.W - U1)/s.V
    return lo, hi

def one(item):
    from pjgeneral_bounds import bounds
    name, args = item[0], item[1]
    try:
        info = {}; lo, hi = solve(args, info)
        a, b = bounds(tuple(map(Q, args))); j = Q(args[-1])
        return name, args, lo <= b*j and a*j <= hi, info, None
    except Exception as e:
        return name, args, False, {}, repr(e)

if __name__ == '__main__':
    import collections, pathlib, sys
    from multiprocessing import Pool
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
    import compare
    kind, n = sys.argv[1], int(sys.argv[2])
    seed, jobs = (list(map(int, sys.argv[3:])) + [1, 4][len(sys.argv)-3:])[:2]
    items = {'pj': lambda: compare.pj_cases(n), 'edge': compare.edge_cases,
             'tick': lambda: compare.tick_cases(n), 'adv': lambda: compare.adversarial(n, seed)}[kind]()
    with Pool(jobs) as pool:
        rows = pool.map(one, list(items), chunksize=8)
    bad = [r for r in rows if not r[2]]
    print(kind, len(rows), 'bad', len(bad), collections.Counter((r[3].get('kind'), r[3].get('second'), r[3].get('gap')) for r in rows))
    for r in bad[:6]:
        print(r)
    sys.exit(bool(bad))
