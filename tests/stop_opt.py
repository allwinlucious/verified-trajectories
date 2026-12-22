"""The time-optimal stop (ROADMAP: braking, spec/brake-1dof.md): the envelope characterization against Ruckig.

    python tests/stop_opt.py build/cases_brake.txt build/ruckig_brake.txt

From (v0, a0), any stop of duration T has acceleration between the envelopes
    G_T(s) = min(a_max, a0 + j s, j (T - s))    and    H_T(s) = max(-a_max, a0 - j s, -j (T - s)),
so it needs T >= |a0| / j and  ∫ H_T <= -v0 <= ∫ G_T. The claim: the least such T is the optimal stop time, attained
by an envelope. This finds that T numerically (exact integrals of piecewise-linear functions, then bisection) and
compares it with Ruckig's time-optimal stop.
"""
import sys


def integral_pl(lines, T, op):
    """Exact ∫_0^T op(l_i(s)) for lines l_i(s) = p + q s, op = min or max: trapezoid between breakpoints."""
    pts = {0.0, T}
    for i in range(len(lines)):
        for k in range(i + 1, len(lines)):
            (p1, q1), (p2, q2) = lines[i], lines[k]
            if q1 != q2:
                s = (p2 - p1) / (q1 - q2)
                if 0 < s < T:
                    pts.add(s)
    pts = sorted(pts)
    f = lambda s: op(p + q * s for p, q in lines)  # noqa: E731
    return sum((b - a) * (f(a) + f(b)) / 2 for a, b in zip(pts, pts[1:]))


def feasible(T, v0, a0, A, j):
    if T < abs(a0) / j:
        return False
    G = integral_pl([(A, 0.0), (a0, j), (j * T, -j)], T, min)
    H = integral_pl([(-A, 0.0), (a0, -j), (-j * T, j)], T, max)
    tol = 1e-12 * (abs(v0) + abs(a0) * T + A * T)
    return H - tol <= -v0 <= G + tol


def t_opt(v0, a0, A, j, T_hi):
    lo = abs(a0) / j
    if feasible(lo, v0, a0, A, j):
        return lo
    grid = [lo + (T_hi * 1.000001 - lo) * k / 4000 for k in range(4001)]
    prev = lo
    for T in grid[1:]:
        if feasible(T, v0, a0, A, j):
            hi = T
            break
        prev = T
    else:
        return None
    lo = prev
    for _ in range(200):
        mid = (lo + hi) / 2
        if mid in (lo, hi):
            break
        lo, hi = (lo, mid) if feasible(mid, v0, a0, A, j) else (mid, hi)
    return hi


def main(cases_path, results_path):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#"):
            i, _, v0, a0, A, j, v_max = line.split()
            cs[i] = tuple(map(float, (v0, a0, A, j, v_max)))
    n = bad = 0
    worst = (0.0, None)
    for line in open(results_path):
        i, result, t, _, _ = line.split()
        v0, a0, A, j, v_max = cs[i]
        t = float(t)
        T = t_opt(v0, a0, A, j, v_max / A + 2 * A / j)
        n += 1
        rel = abs(T - t) / max(t, 1e-300) if T is not None else float("inf")
        if rel > worst[0]:
            worst = (rel, i)
        if rel > 1e-8:  # the bisection uses a 1e-12 feasibility tolerance
            bad += 1
            if bad <= 8:
                print("differs:", i, "ruckig", t, "envelope", T, "state", v0, a0, A, j)
    print(f"{n} stops: the envelope minimum matches Ruckig's optimal stop time in {n - bad}; "
          f"worst relative difference {worst[0]:.2e} ({worst[1]}).")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
