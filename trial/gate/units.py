"""How far plain floats miss by themselves: the trial with an aim of almost 0, in units of 2^-53 of (a speed times the time). TRIAL is built with -DAIM=0.001: units.py TRIAL COUNT SEED KIND JOINTS"""
import sys, ctypes, random, math
sys.path.insert(0, "tests/checks"); sys.path.insert(0, "trial/judge")
args = sys.argv[1:]; sys.argv = sys.argv[:1]
import known as k, check_fast as c
from fractions import Fraction as F
lib = ctypes.CDLL(args[0]).trial_plan; lib.restype = ctypes.c_double
lib.argtypes = ctypes.c_void_p, ctypes.c_size_t, ctypes.c_double, ctypes.c_double, ctypes.c_void_p
kind, n = args[3], int(args[4]); rng = random.Random(f"{args[2]} {kind} {n}")
planner = c.Planner("build/t/f_u4.so")
own, limit, peak, speed, asked_n, none = [], [], [], [], 0, 0
for _ in range(int(args[1])):
    asked, _t = c.restarted(planner, rng, True, n, "far" in kind) if kind.startswith("restarted") else c.around(rng, kind, True, n)
    joints, out = (k.Given * n)(*[k.Given(*x, x[6], x[7]) for x in asked]), (k.Answer * n)()
    T = lib(joints, n, 0, 0, out)
    if not T > 0: none += 1; continue
    time = F(T)
    for x, m in zip(asked, out):
        if m.t1 or m.t2: continue
        ways = [k.ramps(x, m, s, time) for s in (0, 1)]; share = F(m.share)
        if share == 1: ways[1] = ways[0]
        if share == 0: ways[0] = ways[1]
        if None in ways: none += 1; continue
        steps = c.blend(ways[1], ways[0], share) if 0 < share < 1 else ways[0]
        (way, u, _), fastest, _, _ = c.follow(x, steps)
        g = list(map(F, x)); miss, off = abs(way - g[3] + g[0]), abs(u - g[4])
        s = abs(g[1]) + abs(g[4]) + (g[2]**2 + g[5]**2) / g[8]
        asked_n += 1; unit = time / 2**53
        fast = max(fastest, abs(g[1]), abs(g[4]))
        limit.append((float(miss / (g[6] * unit)), float(off * 2**53 / g[6])))
        if fast: peak.append((float(miss / (fast * unit)), float(off * 2**53 / fast)))
def top(a, i): 
    b = sorted(v[i] for v in a); return f"{b[-1]:9.3g} (999 of 1000: {b[int(len(b) * .999) - 1]:.3g})" if b else "-"
print(f"{kind:26} {n} joints {asked_n:6} | way, of V T {top(limit, 0)} | speed, of V {top(limit, 1)} | of the fastest {top(peak, 1)}", flush=True)
