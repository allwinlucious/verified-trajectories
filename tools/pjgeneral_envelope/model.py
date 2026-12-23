"""The decisions of rattle/position_jerk_general/specs/Model.antt, transcribed one to one,
run against the exact enclosures of tests/pjgeneral_bounds.py.

    python3 tools/pjgeneral_envelope/model.py edge|adv|tick|pj COUNT [SEED] [JOBS]"""
import level
from level import Q, bracket, duration

def atleast(q, s, w):
    if 0 <= q: return True if 0 <= s else s*s*w <= q*q
    return q*q <= s*s*w if 0 <= s else False
def ramp_ge(w, l, r, y):
    m = r + y*y
    return atleast((m + r)*y - w, m + l, r - l + y*y)
def held_area(l, r, a, y): return (l + r + y*y)*(a*a + (r - l) + y*y) + 2*a*y*(r + r + y*y)
def flat_area(l, r, a, y):
    m = r + a*y
    return (m + l)*(a*a + (r - l) + a*y) + (m + r)*a*(a + y)
def area_ge(w, l, r, a, y):
    if y <= a:
        return ramp_ge(w, l, r, y) if r - l + y*y <= a*a else 2*a*w <= held_area(l, r, a, y)
    return 2*a*w <= flat_area(l, r, a, y)
def edge_ge(w, l, r, p, s, g):
    m = r + g
    return atleast((m + l)*p - w, s*(m + r), g)
def held_past(r, a, y): return y*y + a*y/2 + r <= 0 or 0 <= 4*y + a
def held_past_edge(r, a, g): return atleast(-(g + r), a/2, g) or atleast(a, Q(-4), g)
def ramp_past(l, r, y):
    g = r - l + y*y
    return atleast(-(r + y*y), -y/2, g) or atleast(g + y*y, 4*y, g)
def ramp_past_edge(r, p, g): return atleast(-(r + g), p/2, g) or atleast(p*p + g, -4*p, g)
def held_top(w, l, r, a):
    d = a*a/16 - r
    return 0 <= d and atleast((a**4 + 32*a*a*l + 8*a*a*r - 32*l*l)/32 - 2*a*w, 2*a*d, d)
def ramp_top(w, l, r):
    s = l + r; n = 4*s*s - 3*(r - l)**2
    return s <= 0 and 0 <= n and w <= 0 and atleast(27*w*w + 32*s**3 - 6*s*n, n, n)
def junction(l, r, a): return a*a - (r - l)
def hollow(l, r, b): return b*b - (r - l)
def hill(l, r, b): return not b <= 0 and not hollow(l, r, b) <= 0
def low_start(l, r, b, f): return hollow(l, r, b) <= f*f if hill(l, r, b) else True
def held_early(w, l, r, a, f):
    j = junction(l, r, a)
    return not held_past(r, a, -f) and (j <= 0 or held_past_edge(r, a, j)) and held_top(w, l, r, a)
def held_end(w, l, r, a):
    j = junction(l, r, a)
    return 2*a*w <= held_area(l, r, a, Q(0)) if j <= 0 else edge_ge(w, l, r, a, -1, j)
def starts_held(l, r, a, f): return not r - l + f*f <= a*a
def ramp_early(w, l, r, a, b, f):
    return (not r - l <= 0
        and not (ramp_past_edge(r, a, junction(l, r, a)) if starts_held(l, r, a, f) else ramp_past(l, r, -f))
        and (ramp_past_edge(r, b, hollow(l, r, b)) if hill(l, r, b) else True) and ramp_top(w, l, r))
def ramp_end(w, l, r, b): return edge_ge(w, l, r, b, -1, hollow(l, r, b)) if hill(l, r, b) else ramp_ge(w, l, r, Q(0))
def pick(w, l, r, a, b, f):
    if not low_start(l, r, b, f) or f <= 0: return 2
    held = starts_held(l, r, a, f)
    if held and held_early(w, l, r, a, f): return 4
    if held and held_end(w, l, r, a): return 3
    if junction(l, r, a) <= 0: return 2
    if ramp_early(w, l, r, a, b, f): return 6
    if ramp_end(w, l, r, b): return 5
    return 0 if hill(l, r, b) else 2
def fast(v, r, a, y): return v <= (r + y*y if y <= a else r + a*y)
def above(l, r, b, f, y): return 0 <= y and -f <= y and (not hill(l, r, b) or hollow(l, r, b) <= y*y)
def reach_high(w, l, r, v, a, b, f, y): return above(l, r, b, f, y) and (fast(v, r, a, y) or area_ge(w, l, r, a, y))
def within(t, inside, after, hit, past): return inside and (after or hit or t and past)
def ramp_inside(l, r, a, f, y): return -f <= y and (0 <= y or y*y <= junction(l, r, a))
def held_after(l, r, a, y): return 0 <= y or y*y <= junction(l, r, a)
def ramp_after(l, r, b, y): return 0 <= y or hill(l, r, b) and y*y <= hollow(l, r, b)
def reach_held(t, w, l, r, a, f, y):
    return within(t, -f <= y, held_after(l, r, a, y), 2*a*w <= held_area(l, r, a, y), held_past(r, a, y))
def reach_ramp(t, w, l, r, a, b, f, y):
    return ramp_inside(l, r, a, f, y) and within(
        t, True, ramp_after(l, r, b, y), ramp_ge(w, l, r, y), ramp_past(l, r, y))
def back(l, r, b): return not (l <= r and 0 <= b) if r <= l else False
def oriented(s):
    w, l, r, b, f = s
    return (w, r, l, -f, -b) if back(l, r, b) else s
def asked_other(w, l, r, b, f): return b*(2*l + b*b) - f*(2*r + f*f) - w
def other(s):
    w, l, r, b, f = s
    q, m, n = asked_other(*s), -(l + b*b), -(r + f*f)
    return (q, n, m, f, b) if back(m, n, -b) else (q, m, n, -b, -f)
def gap_ge(w, l, r, b): return edge_ge(w, l, r, b, 1, hollow(l, r, b))
def start_ge(w, l, r, a, b, f): return area_ge(w, l, r, a, -f) if low_start(l, r, b, f) else gap_ge(w, l, r, b)
def follow(a, s, t):
    w, l, r, b, f = s; n = pick(w, l, r, a, b, f)
    if n: return False, n
    if not gap_ge(w, l, r, b): return False, 2
    return (False, 7) if gap_ge(*t[:4]) else (True, 2)
def decide(a, s, t):
    (w, l, r, b, f), (q, m, n, x, y) = s, t
    if not start_ge(w, l, r, a, b, f): return follow(a, s, t)
    if start_ge(q, m, n, a, x, y): return False, 1 if low_start(l, r, b, f) else 7
    k = follow(a, t, s); return not k[0], k[1]
def ask(n, s, v, a, y):
    w, l, r, b, f = s
    if n == 1: return -f <= y
    if n == 2: return reach_high(w, l, r, v, a, b, f, y)
    if n == 7: return above(l, r, b, f, y)
    if n < 5: return reach_held(n == 4, w, l, r, a, f, y)
    return reach_ramp(n == 6, w, l, r, a, b, f, y)
def base(n, s): return Q(0) if n in (2, 7) else -s[4]
def side(D, u, b, w, f):
    l, r = u - b*b/2, w - f*f/2
    return oriented((D + l*b - r*f + (b**3 - f**3)/6, l, r, b, f))

class Level:
    """What level.duration needs."""
    def __init__(s, side, V, A): (s.W, s.l, s.r, s.b, s.f), s.V, s.A = side, V, A

def solve(case, info=None):
    D, u, b, w, f, V, A, J = map(Q, case); info = {} if info is None else info
    s = side(D*J*J, u*J, b, w*J, f); t = other(s); v = V*J
    down, n = decide(A, s, t); info.update(mode=n, second=down)
    if down: s = t
    y = base(n, s)
    y0, y1 = (y, y) if ask(n, s, v, A, y) else bracket(lambda y: ask(n, s, v, A, y), y)
    s = Level(s, v, A)
    lo, U0, m0 = duration(s, y0, 0); hi, U1, m1 = duration(s, y1, 1)
    if m1 >= s.V: hi += max(0, s.W - U0)/s.V; lo += max(0, s.W - U1)/s.V
    return lo, hi

if __name__ == '__main__':
    import collections, pathlib, sys
    from multiprocessing import Pool
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]/'tests'))
    import compare
    level.solve = solve
    kind, n = sys.argv[1], int(sys.argv[2])
    seed, jobs = (list(map(int, sys.argv[3:])) + [1, 4][len(sys.argv)-3:])[:2]
    items = {'pj': lambda: compare.pj_cases(n), 'edge': compare.edge_cases,
             'tick': lambda: compare.tick_cases(n), 'adv': lambda: compare.adversarial(n, seed)}[kind]()
    with Pool(jobs) as pool: rows = pool.map(level.one, list(items), chunksize=8)
    bad = [r for r in rows if not r[2]]
    print(kind, len(rows), 'bad', len(bad), collections.Counter((r[3].get('mode'), r[3].get('second')) for r in rows))
    for r in bad[:4]: print(r)
    sys.exit(bool(bad))
