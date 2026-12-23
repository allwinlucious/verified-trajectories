"""The whole solver with exact arithmetic: whether the least time is at most t, the least
such binary64 word, and the row read off at that time.

    python3 tools/pjgeneral_envelope/arrive.py edge|adv|tick|pj|wide COUNT [SEED] [JOBS]"""
import math, struct
from model import Q, above, ask, atleast, back as turned, decide, hill, hollow, other, side

def value(w): return Q(struct.unpack('<d', struct.pack('<Q', w))[0])
def number(w): return struct.unpack('<d', struct.pack('<Q', w))[0]
def least(test, lo, hi):
    """The least word in (lo, hi] that passes, when hi does."""
    while hi - lo > 1:
        mid = (lo + hi)//2
        if test(value(mid)): hi = mid
        else: lo = mid
    return hi
TOP = 0x7fe0000000000000
def floor(test):
    """The greatest word x with test(x), for a test that holds up to some number >= 0."""
    return least(lambda x: not test(x), 0, TOP) - 1

def sum2(q, s, g, t, h):
    """Whether 0 <= q + s sqrt(g) + t sqrt(h), for s, t <= 0."""
    if q < 0: return False
    rest = q*q - s*s*g - t*t*h      # (−s√g − t√h)² ≤ q²
    return atleast(rest, -2*s*t, g*h)

def half(g, a):
    """Twice g R(g)/2 as rational + coefficient · √g."""
    return (Q(0), 2*g) if g <= a*a else (g*a + g*g/a, Q(0))

def cruise(w, l, r, v, a, s):
    """w ≤ v s − ((v−l) R(v−l) + (v−r) R(v−r))/2: at the speed limit the time s covers w."""
    (q1, s1), (q2, s2) = half(v - l, a), half(v - r, a)
    return sum2(2*(v*s - w) - q1 - q2, -s1, v - l, -s2, v - r)

def answer(n, start, up, far, quick, hit, run, near, inner, past):
    if n == 1: return start
    if n == 7: return start and up and far
    if n == 2: return start and up and far and (run if quick else hit)
    if n < 5: return start and (up or inner or hit or n == 4 and past)
    return start and (up or inner and (near or hit or n == 6 and past))

def arrive(n, sd, v, a, t, info=None):
    """Whether the least time is at most t."""
    w, l, r, b, f = sd; c = r - l; s = t - f + b
    if s <= 0:
        if s < 0 or c > 0: return False
        h = hill(l, r, b)
        return answer(n, 0 <= f, True, not h, v <= r, w <= 0, cruise(w, l, r, v, a, s), h, True, False)
    x = s/2; q = a*s - c; run = cruise(w, l, r, v, a, s); h = hill(l, r, b)
    if x*x + c <= 2*a*x:                      # no holds: p = (x + c/x)/2, y = (x − c/x)/2
        e = x*x - c; k = c*c
        return answer(n, -2*f*x <= e, 0 <= e, not h or 2*b*x <= x*x + c, 0 <= e and 4*x*x*(v - r) <= e*e,
            4*w*x + k <= x**4 + 4*(l + r)*x*x, run, h and x*x + c <= 2*b*x, True,
            3*x**4 + 4*(l + r)*x*x + k <= 0 or k <= 3*x**4)
    if q < 0: return False
    if q <= 4*a*a:                            # the peak is held: y = √q − a
        return answer(n, (a - f)**2 <= q, a*a <= q, True, a*a <= q and atleast(q + a*a - (v - r), -2*a, q),
            atleast(q*q + (a*a + 2*r)*q - a*a*c + r*r - l*l - 2*a*w, -2*a*q, q), run, False, False,
            atleast(-(q + a*a/2 + r), 3*a/2, q) or 9*a*a <= 16*q)
    m = r + q/2 - a*a                         # both are held
    return answer(n, True, True, True, v <= m,
        2*a*w <= 2*m*m + 2*a*a*m + a*a*(l + r) - l*l - r*r, run, False, False, False)

def ramp(g, a):
    """The switch and the hold of the ramp that gains g, rounded down."""
    if g <= a*a: return floor(lambda x: x*x <= g), 0
    return floor(lambda x: x <= a), floor(lambda x: a*x <= g - a*a)

def negative(w): return w | 1 << 63 if w else 0

def up(test):
    """The least word >= some number, given the test of being below it."""
    return floor(test) + 1

def lowered(z, p):
    """-z for the magnitude z rounded up, but not below -p."""
    return negative(min(z, p))

def row(n, sd, v, a, t):
    """The words p, z, h, k, c whose durations add up to t, the last one rounded down."""
    w, l, r, b, f = sd; c = r - l; s = t - f + b; g = hollow(l, r, b)
    x = s/2; q = a*s - c; A = floor(lambda y: y <= a)
    rest = lambda *known: floor(lambda y: sum(known) + y <= s)
    at = lambda p, z: (p, z, rest(2*value(p), 2*value(z)), 0, 0)
    if n == 2 and arrive_fast(sd, v, a, s):
        p, h = ramp(v - l, a); z, k = ramp(v - r, a)
        return p, z, h, k, rest(2*value(p), value(h), 2*value(z), value(k))
    if n == 1:
        z = floor(lambda y: y <= abs(f))
        return at(ramp(c + f*f, a)[0], negative(z) if f > 0 else z)
    if n == 7: return at(floor(lambda y: y <= b), floor(lambda y: y*y <= g))
    ramps = x*x + c <= 2*a*x
    if n > 2 and hill(l, r, b) and ramps and (c <= x*x or x*x + c <= 2*b*x):
        p = floor(lambda y: y <= b)
        return at(p, lowered(up(lambda y: y*y < g), p))
    if ramps:
        p = floor(lambda y: 2*x*y <= x*x + c)
        if c <= x*x: return at(p, floor(lambda y: 2*x*y <= x*x - c))
        return at(p, lowered(up(lambda y: 2*x*y < c - x*x), p))
    if q <= 4*a*a:
        if a*a <= q: return at(A, floor(lambda y: (y + a)**2 <= q))
        return at(A, lowered(up(lambda y: y < a and q < (a - y)**2), A))
    k = floor(lambda y: 2*a*y <= q - 4*a*a)
    return A, A, rest(4*a, value(k)), k, 0

def arrive_fast(sd, v, a, s):
    w, l, r, b, f = sd; c = r - l; x = s/2; q = a*s - c
    if s <= 0: return v <= r
    if x*x + c <= 2*a*x: return 0 <= x*x - c and 4*x*x*(v - r) <= (x*x - c)**2
    if q <= 4*a*a: return a*a <= q and atleast(q + a*a - (v - r), -2*a, q)
    return v <= r + q/2 - a*a

LIMIT = Q(7000)
def prepare(case):
    D, u, b, w, f, V, A, J = map(Q, case)
    s = side(D*J*J, u*J, b, w*J, f); t = other(s)
    down, n = decide(A, s, t)
    return down, n, s, t, V*J, A, J, turned(u*J - b*b/2, w*J - f*f/2, b)

def solve(case, limit=LIMIT):
    """The status and the row (sign, p, z, h, k, c), and the word of the time."""
    down, n, s, t, v, A, J, back = prepare(case)
    o = t if down else s
    if limit is not None and not arrive(n, o, v, A, limit*J): return 'ErrorTrajectoryDuration', None, None
    word = 0 if arrive(n, o, v, A, Q(0)) else least(lambda q: arrive(n, o, v, A, q), 0, TOP)
    p, z, h, k, c = row(n, o, v, A, value(word))
    # Undo the reading backwards and the change of signs.
    if down: back ^= turned(-(s[1] + s[3]*s[3]), -(s[2] + s[4]*s[4]), -s[3])
    if back: p, z, h, k = z, p, k, h
    return 'ok', (-1. if down else 1., *map(number, (p, z, h, k, c))), word


def replay(case, fields):
    """Check a row phase by phase. The errors of speed, final speed and position, and the time."""
    D, u, b, w, f, V, A, J = map(Q, case); sign, p, z, h, k, c = map(Q, fields)
    x, vel, acc, time = Q(0), u, b, Q(0); over = Q(0)
    middle = [(p, -1), (c, 0), (z, -1)] if c else [(p + z, -1)]
    for t, e in [(p - sign*b, 1), (h, 0), *middle, (k, 0), (z + sign*f, 1)]:
        t /= J; slope = sign*J*e
        assert t >= 0, 'negative duration'
        if slope and 0 < -acc/slope < t: over = max(over, abs(vel - acc**2/(2*slope)) - V)
        x += t*(vel + t*(acc/2 + t*slope/6)); vel += t*(acc + t*slope/2); acc += slope*t; time += t
        assert abs(acc) <= A, 'acceleration'
        over = max(over, abs(vel) - V)
    assert acc == f, 'final acceleration'
    u53 = Q(1, 2**53); far = max(0, abs(x - D) - V*Q(1, 2**1072)/J)
    return over/V/u53, abs(vel - w)/V/u53, far/(V*time)/u53 if far else Q(0), time

def one(item):
    from pjgeneral_bounds import bounds
    name, case, *_ = item
    try:
        status, fields, word = solve(case); lo, hi = bounds(tuple(map(Q, case)))
        if status != 'ok': return name, case, lo > 7000, (0, 0, 0), status
        over, end, far, time = replay(case, fields); J = Q(case[-1])
        eps, eta = Q(1, 2**52), Q(1, 2**1074)
        good = hi <= 7000 and lo - eps*lo - eta/J <= time <= hi + eps*hi + eta/J
        return name, case, good, (float(over), float(end), float(far)), status
    except Exception as error: return name, case, False, (0, 0, 0), repr(error)

def wide(count, seed):
    """Limits over the whole accepted range, with end states inside them."""
    import random
    rng = random.Random(seed); made = 0
    while made < count:
        V, A, J = (10**rng.uniform(-6, 9) for _ in range(3))
        if rng.random() < .3: A = math.sqrt(V*J)*10**rng.uniform(-1, 1)
        if not 1e-6 <= A < 1e9: continue
        top = min(A, 2*math.sqrt(V*J))
        pick = lambda m: rng.choice((0., m, -m, rng.uniform(-m, m), rng.uniform(-m, m), rng.uniform(-m, m)*10**rng.uniform(-9, 0)))
        u, w, b, f = pick(V), pick(V), pick(top), pick(top)
        T = 10**rng.uniform(-6, 4.2); D = rng.choice((0., rng.uniform(-1, 1)*V*T, u*T, rng.uniform(-1, 1)*V*(A/J + V/A)))
        q = tuple(map(Q, (D, u, b, w, f, V, A, J)))
        if abs(q[1] + q[2]*abs(q[2])/(2*q[7])) > q[5] or abs(q[3] - q[4]*abs(q[4])/(2*q[7])) > q[5]: continue
        made += 1; yield f'wide{made}', (D, u, b, w, f, V, A, J)

if __name__ == '__main__':
    import collections, pathlib, sys, time
    from multiprocessing import Pool
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
    import compare
    kind, n = sys.argv[1], int(sys.argv[2])
    seed, jobs = (list(map(int, sys.argv[3:])) + [1, 4][len(sys.argv)-3:])[:2]
    items = {'pj': lambda: compare.pj_cases(n), 'edge': compare.edge_cases, 'wide': lambda: wide(n, seed),
             'tick': lambda: compare.tick_cases(n), 'adv': lambda: compare.adversarial(n, seed)}[kind]()
    with Pool(jobs) as pool: rows = pool.map(one, list(items), chunksize=4)
    bad = [r for r in rows if not r[2]]
    print(kind, len(rows), 'bad', len(bad), collections.Counter(r[4] for r in rows),
          'speed %.1f end %.1f position %.1f (units of 2^-53)' % tuple(max(r[3][i] for r in rows) for i in range(3)))
    for r in bad[:4]: print(r)
    sys.exit(bool(bad))
