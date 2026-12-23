"""The decisions of rattle/position_jerk_general/specs/Model.antt, transcribed one to one,
run against the exact enclosures of tests/pjgeneral_bounds.py.

    python3 tools/pjgeneral_envelope/model.py edge|adv|tick|pj COUNT [SEED] [JOBS]"""
import level
from level import Q, Side, bracket, duration, isq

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
def strict(s): return (s.W, s.l, s.r, s.V, s.A, s.b, s.f)

# The start: at -f, or at the upper edge of the excluded levels.
def start_ge(w, l, r, v, a, b, f, upper):
    return edge_ge(w, l, r, b, 1, hollow(l, r, b)) if upper else area_ge(w, l, r, a, -f)

def solve(case, info=None):
    D, u, b, w, f, V, A, J = map(Q, case); info = {} if info is None else info
    x = (D*J*J, u*J, b, w*J, f, V*J, A)
    sides = Side(*x), Side(-x[0], -x[1], -x[2], -x[3], -x[4], V*J, A)
    for n in (0, 1):
        # the side whose area at the start is at most what is wanted
        found = None
        for s in sides:
            upper = n == 1 or not low_start(s.l, s.r, s.b, s.f)
            if not start_ge(*strict(s), upper): found = found or s
        if not found:       # both reach it, so it is met exactly there
            s = sides[0]; upper = n == 1 or not low_start(s.l, s.r, s.b, s.f)
            y0 = isq(hollow(s.l, s.r, s.b)) if upper else -s.f
            y1 = y0 + Q(1, 2**1190) if upper else y0; break
        s = found; mode = 2 if n else pick(s.W, s.l, s.r, s.A, s.b, s.f)
        info.update(mode=mode, second=n)
        if mode == 0: continue
        reach = {2: lambda y: reach_high(s.W, s.l, s.r, s.V, s.A, s.b, s.f, y),
                 3: lambda y: reach_held(False, s.W, s.l, s.r, s.A, s.f, y),
                 4: lambda y: reach_held(True, s.W, s.l, s.r, s.A, s.f, y),
                 5: lambda y: reach_ramp(False, s.W, s.l, s.r, s.A, s.b, s.f, y),
                 6: lambda y: reach_ramp(True, s.W, s.l, s.r, s.A, s.b, s.f, y)}[mode]
        base = Q(0) if mode == 2 else -s.f
        if reach(base): y0 = y1 = base
        else: y0, y1 = bracket(reach, base)
        break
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
