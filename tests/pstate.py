"""Position control from any state, acceleration-limited, 1 DoF (position from any state, spec/position-state-1dof.md).

    python tests/pstate.py                                            # self-checks (no Ruckig needed)
    python tests/pstate.py cases > .workflow/cases_pstate.txt         # generate cases for Ruckig
    python tests/pstate.py check CASES RESULTS [--strict]             # compare Ruckig with spec T*
    python tests/pstate.py feasible_cases > .workflow/cases_feas.txt  # prescribed-duration cases
    python tests/pstate.py feasible_check CASES RESULTS [--strict]    # verify blocked intervals vs Ruckig

Computes the spec's closed-form T* and feasible-duration set in 80-digit Decimal arithmetic and checks
all shape regimes, edge cases, symmetries, optimality via exact envelope integrals, and Ruckig's oracle.
"""
import math
import random
import sys
from collections import Counter
from decimal import Decimal, getcontext

getcontext().prec = 80
ULP = 2.0 ** -52
RUCKIG_RANGE = 7e3


def _D(x):
    return x if isinstance(x, Decimal) else Decimal(x)


def d_ramp(v0, vf, a_max):
    v0, vf, a_max = map(_D, (v0, vf, a_max))
    return (v0 + vf) * abs(vf - v0) / (2 * a_max)


def d_max(v0, vf, v_max, a_max, T):
    """Exact integral of the upper velocity envelope G_T over [0, T] (valid for T >= |vf - v0| / a_max)."""
    v0, vf, v_max, a_max, T = map(_D, (v0, vf, v_max, a_max, T))
    t_sat = (2 * v_max - v0 - vf) / a_max
    if T <= t_sat:
        return a_max * T * T / 4 + (v0 + vf) * T / 2 - (vf - v0) ** 2 / (4 * a_max)
    return v_max * T - ((v_max - v0) ** 2 + (v_max - vf) ** 2) / (2 * a_max)


def d_min(v0, vf, v_max, a_max, T):
    """Exact integral of the lower velocity envelope H_T over [0, T] (valid for T >= |vf - v0| / a_max)."""
    return -d_max(-_D(v0), -_D(vf), _D(v_max), _D(a_max), _D(T))


def t_star_with_shape(D, v0, vf, v_max, a_max):
    """Spec closed-form optimal duration T* and shape tag."""
    D, v0, vf, v_max, a_max = map(_D, (D, v0, vf, v_max, a_max))
    dr = d_ramp(v0, vf, a_max)
    if D == dr:
        return abs(vf - v0) / a_max, "ramp"
    if D > dr:
        d_sat_pos = (2 * v_max * v_max - v0 * v0 - vf * vf) / (2 * a_max)
        if D <= d_sat_pos:
            v_peak = (a_max * D + (v0 * v0 + vf * vf) / 2).sqrt()
            if v0 + vf > 0:
                return (4 * a_max * D + (vf - v0) ** 2) / (a_max * (2 * v_peak + v0 + vf)), "up_down"
            return (2 * v_peak - v0 - vf) / a_max, "up_down"
        return D / v_max + ((v_max - v0) ** 2 + (v_max - vf) ** 2) / (2 * a_max * v_max), "up_hold_down"
    d_sat_neg = (v0 * v0 + vf * vf - 2 * v_max * v_max) / (2 * a_max)
    if D >= d_sat_neg:
        v_trough_abs = ((v0 * v0 + vf * vf) / 2 - a_max * D).sqrt()
        if v0 + vf < 0:
            return ((vf - v0) ** 2 - 4 * a_max * D) / (a_max * (2 * v_trough_abs - v0 - vf)), "down_up"
        return (2 * v_trough_abs + v0 + vf) / a_max, "down_up"
    return -D / v_max + ((v_max + v0) ** 2 + (v_max + vf) ** 2) / (2 * a_max * v_max), "down_hold_up"


def t_star(D, v0, vf, v_max, a_max):
    return t_star_with_shape(D, v0, vf, v_max, a_max)[0]


def blocked_interval(D, v0, vf, v_max, a_max):
    """Returns (T1, T2) if the open interval (T1, T2) of durations > T* is infeasible, else None."""
    D, v0, vf, v_max, a_max = map(_D, (D, v0, vf, v_max, a_max))
    dr = d_ramp(v0, vf, a_max)
    half_sq = (v0 * v0 + vf * vf) / 2
    if v0 > 0 and vf > 0 and dr <= D < half_sq / a_max:
        rad = (half_sq - a_max * D).sqrt()
        denom = v0 + vf + 2 * rad
        t1 = (4 * a_max * D - (vf - v0) ** 2) / (a_max * denom)
        t2 = denom / a_max
        return (t1, t2)
    if v0 < 0 and vf < 0 and -half_sq / a_max < D <= dr:
        rad = (half_sq + a_max * D).sqrt()
        denom = -(v0 + vf) + 2 * rad
        t1 = (-4 * a_max * D - (vf - v0) ** 2) / (a_max * denom)
        t2 = denom / a_max
        return (t1, t2)
    return None


def is_feasible(D, v0, vf, v_max, a_max, T):
    D, v0, vf, v_max, a_max, T = map(_D, (D, v0, vf, v_max, a_max, T))
    if T < abs(vf - v0) / a_max:
        return False
    return d_min(v0, vf, v_max, a_max, T) <= D <= d_max(v0, vf, v_max, a_max, T)


def edge_cases():
    out = []
    # 1. Rest to rest (v0 = vf = 0): triangle, boundary, trapezoid, zero, both signs.
    for v_max in (0.5, 1.0, 5.0):
        for a_max in (0.5, 1.0, 4.0):
            d_b = v_max * v_max / a_max
            for D in (0.0, 1e-6, 0.5 * d_b, d_b, 2.0 * d_b, -0.5 * d_b, -d_b, -2.0 * d_b):
                out.append((D, 0.0, 0.0, v_max, a_max))
    # 2. D = 0 with v0 = vf (zero and nonzero) and v0 != vf.
    for v_max, a_max in ((1.0, 1.0), (2.0, 1.0), (5.0, 3.0)):
        for v0 in (-v_max, -0.5 * v_max, 0.0, 0.5 * v_max, v_max):
            for vf in (-v_max, -0.5 * v_max, 0.0, 0.5 * v_max, v_max):
                out.append((0.0, v0, vf, v_max, a_max))
    # 3. Moving away from target, arriving with vf of either sign.
    for D in (1.0, 10.0, -1.0, -10.0):
        for v0 in (-2.0, -0.5, 0.5, 2.0):
            for vf in (-2.0, -0.5, 0.0, 0.5, 2.0):
                out.append((D, v0, vf, 2.0, 1.5))
    # 4. Overshoot needed (too fast to stop in D) and discontinuity at D_ramp for same-sign velocities.
    for v0, vf, v_max, a_max in (
        (2.0, 0.0, 5.0, 1.0),
        (2.0, 0.0, 2.0, 1.0),
        (2.0, 1.0, 5.0, 1.0),
        (-2.0, -1.0, 5.0, 1.0),
        (-2.0, 0.0, 2.0, 1.0),
        (3.0, 3.0, 3.0, 2.0),
        (-3.0, -3.0, 3.0, 2.0),
    ):
        dr = float(d_ramp(v0, vf, a_max))
        d_sp = float((2 * Decimal(v_max) ** 2 - Decimal(v0) ** 2 - Decimal(vf) ** 2) / (2 * Decimal(a_max)))
        d_sn = float((Decimal(v0) ** 2 + Decimal(vf) ** 2 - 2 * Decimal(v_max) ** 2) / (2 * Decimal(a_max)))
        for base in (dr, d_sp, d_sn):
            for D in (math.nextafter(base, -math.inf), base, math.nextafter(base, math.inf)):
                out.append((D, v0, vf, v_max, a_max))
        for D in (0.1, -0.1, 0.5, -0.5, dr - 0.1, dr + 0.1):
            out.append((D, v0, vf, v_max, a_max))
    # 5. Exact velocity limits |v0| = v_max, |vf| = v_max.
    for s0 in (-1.0, 1.0):
        for sf in (-1.0, 1.0):
            for D in (-5.0, -0.5, 0.0, 0.5, 5.0):
                out.append((D, s0 * 2.0, sf * 2.0, 2.0, 1.0))
    return out


def random_cases(n=20000, seed=1):
    rng = random.Random(seed)
    exp = lambda lo, hi: math.exp(rng.uniform(math.log(lo), math.log(hi)))  # noqa: E731
    out = []
    for k in range(n):
        v_max = exp(0.1, 10.0)
        a_max = exp(0.1, 100.0)
        mode = k % 5
        if mode == 0:
            # General wide range
            v0 = rng.uniform(-v_max, v_max)
            vf = rng.uniform(-v_max, v_max)
            D = rng.choice((-1.0, 1.0)) * exp(1e-4, 1e3)
        elif mode == 1:
            # Near D_ramp (overshoot / discontinuity / short triangles)
            v0 = rng.uniform(-v_max, v_max)
            vf = rng.uniform(-v_max, v_max)
            dr = float(d_ramp(v0, vf, a_max))
            span = max(v_max * v_max / a_max, 1e-3)
            D = dr + rng.uniform(-0.5 * span, 0.5 * span)
        elif mode == 2:
            # Same-sign velocities (exercises blocked-interval and overshoot-return)
            s = rng.choice((-1.0, 1.0))
            v0 = s * rng.uniform(0.05 * v_max, v_max)
            vf = s * rng.uniform(0.05 * v_max, v_max)
            D = rng.uniform(-2.0, 2.0) * (v_max * v_max / a_max)
        elif mode == 3:
            # At velocity limits
            v0 = rng.choice((-v_max, v_max, rng.uniform(-v_max, v_max)))
            vf = rng.choice((-v_max, v_max, rng.uniform(-v_max, v_max)))
            D = rng.uniform(-10.0, 10.0) * (v_max * v_max / a_max)
        else:
            # Exact ramp or small D
            v0 = rng.uniform(-v_max, v_max)
            vf = rng.uniform(-v_max, v_max)
            D = float(d_ramp(v0, vf, a_max)) if k % 10 == 4 else rng.uniform(-1.0, 1.0)
        out.append((D, v0, vf, v_max, a_max))
    return out


def all_cases(n=20000, seed=1):
    return edge_cases() + random_cases(n=n, seed=seed)


def emit_cases(n=20000, seed=1):
    print("# id pstate D v0 vf v_max a_max")
    for k, (D, v0, vf, v_max, a_max) in enumerate(all_cases(n=n, seed=seed)):
        print(f"p{k:05d} pstate {D!r} {v0!r} {vf!r} {v_max!r} {a_max!r}")


def check_ruckig(cases_path, results_path, strict):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#") and line.strip():
            i, _, D, v0, vf, v_max, a_max = line.split()[:7]
            cs[i] = tuple(map(float, (D, v0, vf, v_max, a_max)))
    n = skipped = fails = outside_band = 0
    shapes = Counter()
    known = Counter()
    worst = (0.0, None)
    for line in open(results_path):
        if not line.strip():
            continue
        i, result, t, v_end, p_end = line.split()
        D, v0, vf, v_max, a_max = cs.pop(i)
        ts, shape = t_star_with_shape(D, v0, vf, v_max, a_max)
        if float(ts) > RUCKIG_RANGE:
            skipped += 1
            continue
        n += 1
        shapes[shape] += 1
        t_dec = Decimal(t)
        t_f = float(t)
        dr = d_ramp(v0, vf, a_max)
        delta = Decimal(D) - dr
        near_ramp = abs(delta) <= Decimal("1e-12") * max(Decimal(1), abs(dr))
        if not near_ramp:
            outside_band += 1
        ok_res = int(result) >= 0
        ok_end = (
            abs(float(p_end) - D) <= 1e-8 * max(1.0, abs(D))
            and abs(float(v_end) - vf) <= 1e-8 * max(1.0, v_max)
        )
        if not math.isfinite(t_f):
            ulps = float("nan")
        elif ts == 0:
            ulps = 0.0 if t_f == 0.0 else float("inf")
        else:
            ulps = float(abs(t_dec - ts) / ts) / ULP

        # Known Ruckig differences at the single-ramp boundary D ≈ D_ramp (documented in spec):
        if int(result) == -110 and near_ramp and v0 * vf < 0:
            known["ruckig_-110_at_d_ramp"] += 1
            continue
        if ok_res and ok_end and near_ramp and t_dec.is_finite() and not ulps <= 1e3:
            t_min = abs(Decimal(vf) - Decimal(v0)) / Decimal(a_max)
            t_min_tol = Decimal("1e-12") * max(Decimal(1), t_min)
            if v0 * vf > 0 and delta * Decimal(v0) >= 0:
                if float(ts) == 0.0 and t_f == 0.0:
                    known["continuous_subnormal_at_d_ramp"] += 1
                    continue
                t_long = (
                    abs(Decimal(v0) + Decimal(vf)) + 2 * min(abs(Decimal(v0)), abs(Decimal(vf)))
                ) / Decimal(a_max)
                if abs(t_dec - t_long) <= Decimal("1e-6") * t_long:
                    known["long_way_at_d_ramp"] += 1
                    continue
            if abs(t_dec - t_min) <= t_min_tol:
                if v0 * vf > 0 and delta * Decimal(v0) < 0:
                    known["discontinuity_tol_at_d_ramp"] += 1
                    continue
                if v0 * vf == 0:
                    known["sqrt_singularity_tol_at_d_ramp"] += 1
                    continue

        if math.isfinite(ulps) and ulps > worst[0]:
            worst = (ulps, i)
        if not ok_res or not ok_end or not ulps <= 1e3:
            fails += 1
            if fails <= 15:
                print(
                    f"differs: {i} [{shape}] res={result} ruckig={t} spec={float(ts):.17g} "
                    f"({ulps:.3g} ulp) D={D} v0={v0} vf={vf} v_max={v_max} a_max={a_max} "
                    f"p_end={p_end} v_end={v_end}"
                )
    print(
        f"{n} position-state cases checked ({outside_band} outside D ≈ D_ramp band, "
        f"{skipped} beyond the 7e3 s accepted cap), {fails} unexpected diffs."
    )
    print("Shapes:", dict(sorted(shapes.items())))
    if known:
        print("Known differences at D ≈ D_ramp:", dict(sorted(known.items())))
    print(f"Worst distance from T* (excluding known D ≈ D_ramp differences): {worst[0]:.3g} ulp (case {worst[1]}).")
    if n == 0:
        print("no cases checked.")
    if cs:
        print(f"{len(cs)} cases have no result.")
    sys.exit(1 if strict and (fails or cs or n == 0) else 0)


def feasible_cases(n=500, seed=2):
    """Cases with a prescribed minimum_duration (6th column) to check the blocked-interval formula."""
    rng = random.Random(seed)
    print("# id pstate D v0 vf v_max a_max min_dur")
    k = 0
    for D, v0, vf, v_max, a_max in (
        (0.5, 1.0, 1.0, 1.0, 1.0),
        (0.5, 1.0, 1.0, 2.0, 1.0),
        (0.0, 1.0, 1.0, 1.0, 1.0),
        (-0.5, -1.0, -1.0, 1.0, 1.0),
        (-1.5, -2.0, -1.0, 5.0, 1.0),
    ):
        ts = float(t_star(D, v0, vf, v_max, a_max))
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        assert blk is not None
        t1, t2 = float(blk[0]), float(blk[1])
        probes = [0.5 * (ts + t1), 0.5 * (t1 + t2), t2 + 0.25] if t1 > ts else [0.5 * (t1 + t2), t2 + 0.25]
        for md in probes:
            if md > 0:
                print(f"f{k:05d} pstate {D!r} {v0!r} {vf!r} {v_max!r} {a_max!r} {md!r}")
                k += 1
    for _ in range(n):
        v_max = math.exp(rng.uniform(math.log(0.5), math.log(5.0)))
        a_max = math.exp(rng.uniform(math.log(0.5), math.log(10.0)))
        s = rng.choice((-1.0, 1.0))
        v0 = s * rng.uniform(0.1 * v_max, v_max)
        vf = s * rng.uniform(0.1 * v_max, v_max)
        dr = float(d_ramp(v0, vf, a_max))
        lim = s * (v0 * v0 + vf * vf) / (2 * a_max)
        lo, hi = min(dr, lim), max(dr, lim)
        D = rng.uniform(lo + 0.05 * (hi - lo), hi - 0.05 * (hi - lo))
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        if blk is None:
            continue
        ts = float(t_star(D, v0, vf, v_max, a_max))
        t1, t2 = float(blk[0]), float(blk[1])
        for md in (0.5 * (ts + t1), 0.5 * (t1 + t2), t2 + 0.2 * (t2 - t1)):
            if md > 0 and t2 < RUCKIG_RANGE:
                print(f"f{k:05d} pstate {D!r} {v0!r} {vf!r} {v_max!r} {a_max!r} {md!r}")
                k += 1


def check_feasible(cases_path, results_path, strict):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#") and line.strip():
            i, _, D, v0, vf, v_max, a_max, md = line.split()
            cs[i] = tuple(map(float, (D, v0, vf, v_max, a_max, md)))
    n = fails = 0
    worst = 0.0
    for line in open(results_path):
        if not line.strip():
            continue
        i, result, t, v_end, p_end = line.split()
        D, v0, vf, v_max, a_max, md = cs.pop(i)
        ts = t_star(D, v0, vf, v_max, a_max)
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        md_d = Decimal(md)
        expected = max(ts, md_d)
        if blk is not None and blk[0] < expected < blk[1]:
            expected = blk[1]
        n += 1
        t_dec = Decimal(t)
        rel = (
            float(abs(t_dec - expected) / max(expected, Decimal("1e-30")))
            if t_dec.is_finite()
            else float("nan")
        )
        if math.isfinite(rel):
            worst = max(worst, rel)
        ok_end = (
            abs(float(p_end) - D) <= 1e-8 * max(1.0, abs(D))
            and abs(float(v_end) - vf) <= 1e-8 * max(1.0, v_max)
        )
        if int(result) < 0 or not ok_end or not rel <= 1e-10:
            fails += 1
            if fails <= 10:
                print(
                    f"feas differs: {i} res={result} ruckig={t} expected={float(expected):.17g} "
                    f"rel={rel:.2e} p_end={p_end} v_end={v_end}"
                )
    print(f"{n} prescribed-duration cases checked against blocked-interval formula, {fails} differ (worst rel {worst:.2e}).")
    if n == 0:
        print("no cases checked.")
    if cs:
        print(f"{len(cs)} cases have no result.")
    sys.exit(1 if strict and (fails or cs or n == 0) else 0)


def self_test():
    """Verifies closed-form T*, symmetries, Position1D agreement, envelope optimality, and blocked intervals."""
    # 1. Rest-to-rest matches Position1D.tStar(|D|, v_max, a_max)
    for v_max in (0.5, 1.0, 5.0):
        for a_max in (0.5, 1.0, 4.0):
            dv, da = Decimal(v_max), Decimal(a_max)
            for D in (0.0, 1e-6, 0.5 * v_max**2 / a_max, v_max**2 / a_max, 3.0 * v_max**2 / a_max):
                dD = Decimal(D)
                p1d = 2 * (dD / da).sqrt() if dD <= dv * dv / da else dD / dv + dv / da
                assert abs(t_star(D, 0, 0, v_max, a_max) - p1d) < Decimal("1e-60"), (D, v_max, a_max)
                assert abs(t_star(-D, 0, 0, v_max, a_max) - p1d) < Decimal("1e-60"), (-D, v_max, a_max)

    # 2. D = 0 with v0 = vf: T* = 0; for v0 != 0 positive durations in (0, 4|v0|/a_max) are blocked
    for v0 in (-2.0, -0.5, 0.0, 0.5, 2.0):
        ts = t_star(0.0, v0, v0, 2.0, 1.0)
        assert ts == 0, (v0, ts)
        blk = blocked_interval(0.0, v0, v0, 2.0, 1.0)
        if v0 == 0.0:
            assert blk is None
        else:
            assert blk == (Decimal(0), Decimal(4) * abs(Decimal(v0)))
            assert not is_feasible(0.0, v0, v0, 2.0, 1.0, blk[1] / 2)
            assert is_feasible(0.0, v0, v0, 2.0, 1.0, blk[1])

    # 3. D = 0 with v0 != 0, vf = 0: must overshoot and return
    assert abs(t_star(0.0, 1.0, 0.0, 2.0, 1.0) - (1 + Decimal(2).sqrt())) < Decimal("1e-60")

    # 3b. Short unsaturated triangle durations (no Decimal cancellation in either direction)
    d_tiny = Decimal("1e-100")
    ts_pos = t_star(d_tiny, 0.5, 0.5, 1.0, 1.0)
    ts_neg = t_star(-d_tiny, -0.5, -0.5, 1.0, 1.0)
    assert abs(ts_pos / (2 * d_tiny) - 1) < Decimal("1e-60"), ts_pos
    assert abs(ts_neg / (2 * d_tiny) - 1) < Decimal("1e-60"), ts_neg

    # 4. Envelope attainment, optimality, symmetries, and blocked intervals on all edge + 20,000 random cases
    cases = all_cases(n=20000, seed=1)
    shapes = Counter()
    blk_count = 0
    for D, v0, vf, v_max, a_max in cases:
        ts, shape = t_star_with_shape(D, v0, vf, v_max, a_max)
        shapes[shape] += 1
        t_min = abs(Decimal(vf) - Decimal(v0)) / Decimal(a_max)
        assert ts >= t_min

        # Attainment: D is inside [d_min(ts), d_max(ts)] and hits an envelope endpoint
        dlo = d_min(v0, vf, v_max, a_max, ts)
        dhi = d_max(v0, vf, v_max, a_max, ts)
        dD = Decimal(D)
        tol = Decimal("1e-50") * (Decimal(1) + abs(dD) + Decimal(v_max) * ts)
        assert dlo - tol <= dD <= dhi + tol
        if shape in ("up_down", "up_hold_down"):
            assert abs(dhi - dD) <= tol
        elif shape in ("down_up", "down_hold_up"):
            assert abs(dlo - dD) <= tol
        else:
            assert abs(dhi - dD) <= tol and abs(dlo - dD) <= tol

        # Strict optimality: slightly below ts is infeasible (when ts > t_min)
        if ts > t_min:
            t_below = (t_min + ts) / 2
            assert not is_feasible(D, v0, vf, v_max, a_max, t_below)
            t_near = ts - (ts - t_min) * Decimal("1e-12")
            assert not is_feasible(D, v0, vf, v_max, a_max, t_near)

        # Mirror symmetry: negating (D, v0, vf) preserves T*
        ts_neg = t_star(-D, -v0, -vf, v_max, a_max)
        assert abs(ts_neg - ts) <= Decimal("1e-55") * (Decimal(1) + ts)

        # Time reversal: swapping (v0, vf) preserves T*
        ts_rev = t_star(D, vf, v0, v_max, a_max)
        assert abs(ts_rev - ts) <= Decimal("1e-55") * (Decimal(1) + ts)

        # Blocked interval check
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        if blk is None:
            for mult in (Decimal("1.01"), Decimal("1.5"), Decimal("3.0")):
                T = ts + mult * (Decimal(1) + ts)
                assert is_feasible(D, v0, vf, v_max, a_max, T)
        else:
            blk_count += 1
            t1, t2 = blk
            assert ts <= t1 < t2
            if t1 > ts:
                assert is_feasible(D, v0, vf, v_max, a_max, (ts + t1) / 2)
            assert not is_feasible(D, v0, vf, v_max, a_max, (t1 + t2) / 2)
            assert is_feasible(D, v0, vf, v_max, a_max, t2 + Decimal("1e-40") * (Decimal(1) + t2))
            assert is_feasible(D, v0, vf, v_max, a_max, t2 + Decimal(1))

    print(
        f"Self-test passed on {len(cases)} cases "
        f"({blk_count} with a blocked duration interval); shapes: {dict(sorted(shapes.items()))}."
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        self_test()
    elif sys.argv[1] == "cases":
        emit_cases()
    elif sys.argv[1] == "check":
        check_ruckig(sys.argv[2], sys.argv[3], "--strict" in sys.argv)
    elif sys.argv[1] == "feasible_cases":
        feasible_cases()
    elif sys.argv[1] == "feasible_check":
        check_feasible(sys.argv[2], sys.argv[3], "--strict" in sys.argv)
    else:
        raise SystemExit(f"unknown subcommand: {sys.argv[1]}")
