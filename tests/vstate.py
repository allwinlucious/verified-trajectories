"""Velocity control from any state (v0, a0) to any (vf, af) under acceleration and jerk limits
(velocity from any state, spec/velocity-state-1dof.md).

    python tests/vstate.py                                   # self-test T* on edge cases + 20,000 random cases
    python tests/vstate.py cases > build/cases_vstate.txt    # emit cases for oracle/ruckig
    python tests/vstate.py check build/cases_vstate.txt build/ruckig_vstate.txt [--strict]

Closed-form T* is computed in 50-digit Decimal arithmetic and verified against the envelope
characterization (integrals of G_T and H_T), special cases (rest, braking, S-curve, mirror symmetry,
boundaries, reversals, saturation), and Ruckig's velocity interface.
"""
import math
import os
import random
import sys
import tempfile
from decimal import Decimal, getcontext
from fractions import Fraction as Q

getcontext().prec = 50
ULP = 2.0 ** -52
RUCKIG_RANGE = 7e3


def direct_branch(v0, a0, vf, af, j):
    """Exact rational sign of (vf - v0) - dv_direct(a0, af, j): -1, 0, or +1."""
    v0q, a0q, vfq, afq, jq = map(Q, (v0, a0, vf, af, j))
    lhs = 2 * jq * (vfq - v0q)
    rhs = (a0q + afq) * abs(afq - a0q)
    return 0 if lhs == rhs else (1 if lhs > rhs else -1)


def dv_residual_q(v0, a0, vf, af, j):
    """Exact rational (vf - v0) - dv_direct(a0, af, j)."""
    v0q, a0q, vfq, afq, jq = map(Q, (v0, a0, vf, af, j))
    return (vfq - v0q) - (a0q + afq) * abs(afq - a0q) / (2 * jq)


def dv_direct(a0, af, j):
    return (a0 + af) * abs(af - a0) / (2 * j)


def t_star_pos(dv, a0, af, a_max, j):
    q = j * dv + (a0 * a0 + af * af) / 2
    if q <= a_max * a_max:
        return (2 * q.sqrt() - a0 - af) / j
    return dv / a_max + ((a_max - a0) ** 2 + (a_max - af) ** 2) / (2 * j * a_max)


def t_star_dec(v0, a0, vf, af, a_max, j):
    branch = direct_branch(v0, a0, vf, af, j)
    v0, a0, vf, af, a_max, j = map(Decimal, (v0, a0, vf, af, a_max, j))
    dv = vf - v0
    if branch == 0:
        return abs(af - a0) / j
    if branch > 0:
        return t_star_pos(dv, a0, af, a_max, j)
    return t_star_pos(-dv, -a0, -af, a_max, j)


def integral_G_dec(a0, af, a_max, j, T):
    """Exact ∫_0^T min(a_max, a0 + j*s, af + j*(T - s)) ds for T >= |af - a0|/j."""
    ap = (a0 + af + j * T) / 2
    if ap <= a_max:
        return (2 * ap * ap - a0 * a0 - af * af) / (2 * j)
    return a_max * T - ((a_max - a0) ** 2 + (a_max - af) ** 2) / (2 * j)


def integral_H_dec(a0, af, a_max, j, T):
    """Exact ∫_0^T max(-a_max, a0 - j*s, af - j*(T - s)) ds for T >= |af - a0|/j."""
    return -integral_G_dec(-a0, -af, a_max, j, T)


def profile_phases_dec(v0, a0, vf, af, a_max, j):
    """Return list of (duration, jerk) phases achieving T* over 50-digit Decimals."""
    branch = direct_branch(v0, a0, vf, af, j)
    v0, a0, vf, af, a_max, j = map(Decimal, (v0, a0, vf, af, a_max, j))
    dv = vf - v0
    if branch == 0:
        if af == a0:
            return []
        sgn = Decimal(1) if af > a0 else Decimal(-1)
        return [(abs(af - a0) / j, sgn * j)]
    sigma = Decimal(1) if branch > 0 else Decimal(-1)
    b0, bf, sdv = sigma * a0, sigma * af, sigma * dv
    q = j * sdv + (b0 * b0 + bf * bf) / 2
    if q <= a_max * a_max:
        p = q.sqrt()
        return [((p - b0) / j, sigma * j), ((p - bf) / j, -sigma * j)]
    t1 = (a_max - b0) / j
    t2 = (q - a_max * a_max) / (j * a_max)
    t3 = (a_max - bf) / j
    return [(t1, sigma * j), (t2, Decimal(0)), (t3, -sigma * j)]


def edge_cases():
    out = []
    # 1. Zero-time rest and nonzero-velocity rest (catches nonzero T* at identical cruise states)
    for v in (0.0, 1.5, -3.2):
        out.append(("zero_rest", v, 0.0, v, 0.0, 2.0, 10.0))
    # 2. Braking (vf = af = 0) across signs, reversals, saturation, direct ramp
    for a_max, j in ((1.0, 1.0), (5.0, 20.0), (10.0, 100.0)):
        for v0 in (-10.0, -0.5, 0.0, 0.5, 10.0):
            for a0 in (-a_max, -0.5 * a_max, 0.0, 0.5 * a_max, a_max):
                out.append(("brake", v0, a0, 0.0, 0.0, a_max, j))
        for a0 in (-a_max, -0.4 * a_max, 0.4 * a_max, a_max):
            v0 = -(a0 * abs(a0)) / (2 * j)
            out.append(("brake_direct", v0, a0, 0.0, 0.0, a_max, j))
    # 3. S-curve (a0 = af = 0): triangle, boundary dv = a_max^2/j, trapezoid, both signs,
    #    plus a translated move whose float difference (0.1 - 1.0) differs from exact Decimal dv.
    out.append(("scurve", 1.0, 0.0, 0.1, 0.0, 2.0, 10.0))
    for a_max, j in ((1.0, 1.0), (2.0, 10.0), (10.0, 50.0)):
        thresh = a_max * a_max / j
        for dv in (0.0, 0.25 * thresh, thresh, 2.5 * thresh, -0.25 * thresh, -thresh, -2.5 * thresh):
            out.append(("scurve", 1.25, 0.0, 1.25 + dv, 0.0, a_max, j))
    # 4. Acceleration reversals: start a0 pointing away from target, af of either sign
    for a0 in (-2.0, 2.0):
        for af in (-2.0, -1.0, 0.0, 1.0, 2.0):
            for dv in (-5.0, -0.1, 0.0, 0.1, 5.0):
                out.append(("reversal", 0.0, a0, dv, af, 2.0, 4.0))
    # 5. Shape-case boundaries: exact direct ramp, adjacent to direct ramp (including
    #    discontinuity when max(a0, af) < 0 or min(a0, af) > 0, sub-50-digit perturbation),
    #    zero-duration collapse, and saturation boundary q = a_max^2
    out.append(("zero_collapse", 0.0, 1.0, 1e-16, 1.0, 2.0, 1.0))
    out.append(("direct_boundary", 2.0 ** -200, 2.0, 1.5, 1.0, 10.0, 1.0))
    for a0, af, a_max, j in (
        (-2.0, -2.0, 10.0, 1.0),
        (-2.0, -1.0, 10.0, 1.0),
        (2.0, 1.0, 10.0, 1.0),
        (1.0, -1.0, 2.0, 1.0),
        (0.5, 1.5, 2.0, 3.0),
        (-1.5, 0.5, 2.0, 3.0),
    ):
        dv0 = (a0 + af) * abs(af - a0) / (2 * j)
        for delta in (-1e-3, -1e-6, 0.0, 1e-6, 1e-3):
            out.append(("direct_boundary", 0.0, a0, dv0 + delta, af, a_max, j))
        dv_sat_pos = (a_max * a_max - (a0 * a0 + af * af) / 2) / j
        dv_sat_neg = -(a_max * a_max - (a0 * a0 + af * af) / 2) / j
        for dv_b in (dv_sat_pos, dv_sat_neg):
            for scale in (1.0 - 1e-6, 1.0, 1.0 + 1e-6):
                out.append(("sat_boundary", 0.0, a0, dv_b * scale, af, a_max, j))
    # 6. Exact endpoint acceleration limits |a0| = a_max or |af| = a_max
    for a0 in (-1.0, -0.3, 0.0, 0.3, 1.0):
        for af in (-1.0, -0.3, 0.0, 0.3, 1.0):
            if abs(a0) == 1.0 or abs(af) == 1.0:
                for dv in (-2.0, -0.01, 0.0, 0.01, 2.0):
                    out.append(("limit_accel", 0.0, a0, dv, af, 1.0, 1.0))
    return out


def random_cases(n=20000, seed=1):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        a_max = math.exp(rng.uniform(math.log(0.1), math.log(100.0)))
        j_max = math.exp(rng.uniform(math.log(1.0), math.log(1e4)))
        v0 = rng.uniform(-50.0, 50.0)
        vf = rng.uniform(-50.0, 50.0)
        a0 = rng.uniform(-a_max, a_max)
        af = rng.uniform(-a_max, a_max)
        out.append(("rand", v0, a0, vf, af, a_max, j_max))
    return out


def all_cases(n=20000, seed=1):
    return edge_cases() + random_cases(n=n, seed=seed)


def emit_cases(n=20000, seed=1):
    print("# id vstate v0 a0 vf af a_max j_max")
    for k, (tag, v0, a0, vf, af, a_max, j_max) in enumerate(all_cases(n=n, seed=seed)):
        print(f"vs{k:05d}_{tag} vstate {v0!r} {a0!r} {vf!r} {af!r} {a_max!r} {j_max!r}")


def evaluate_ruckig(cases_path, results_path, verbose=True):
    """Compare Ruckig output against T*; returns the number of unexpected failures."""
    cs = {}
    fails = 0
    for line in open(cases_path):
        if line.startswith("#") or not line.strip():
            continue
        i, _, v0, a0, vf, af, a_max, j_max = line.split()
        if i in cs:
            fails += 1
            if verbose and fails <= 15:
                print(f"duplicate case id: {i}")
            continue
        cs[i] = tuple(map(float, (v0, a0, vf, af, a_max, j_max)))
    if not cs:
        fails += 1
        if verbose:
            print(f"no cases found in {cases_path}")

    seen = set()
    n = skipped = 0
    known_discont = []
    known_collapse = []
    known_cancel = []
    worst_raw = (0.0, None)
    worst_scaled = (0.0, None)
    worst_rand_raw = (0.0, None)
    for line in open(results_path):
        if line.startswith("#") or not line.strip():
            continue
        i, result, t, a_end, v_end = line.split()
        if i not in cs:
            fails += 1
            if verbose and fails <= 15:
                print(f"unknown result id: {i}")
            continue
        if i in seen:
            fails += 1
            if verbose and fails <= 15:
                print(f"duplicate result id: {i}")
            continue
        seen.add(i)

        v0, a0, vf, af, a_max, j_max = cs[i]
        dv0_d, da0_d, dvf_d, daf_d, da_d, dj_d = map(Decimal, (v0, a0, vf, af, a_max, j_max))
        ts = t_star_dec(v0, a0, vf, af, a_max, j_max)
        if float(ts) > RUCKIG_RANGE:
            skipped += 1
            continue
        n += 1
        t_f, a_f, v_f = float(t), float(a_end), float(v_end)
        end_ok = int(result) >= 0 and abs(v_f - vf) < 1e-8 and abs(a_f - af) < 1e-8
        tmin = abs(daf_d - da0_d) / dj_d
        ddv_q = abs(dv_residual_q(v0, a0, vf, af, j_max))
        ddv_tol = Q(1, 10 ** 12) * (1 + abs(Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j_max)))

        # Known difference 1: direct-ramp jump discontinuity when a0, af share strict sign
        # and |dv - dv_direct| is within floating-point rounding tolerance (Ruckig returns T_min).
        near_direct_discont = (
            ddv_q <= ddv_tol
            and ts > tmin + Decimal("1e-6")
            and abs(Decimal(t) - tmin) <= Decimal("1e-12") * (Decimal(1) + tmin)
        )
        if end_ok and near_direct_discont:
            known_discont.append((i, float(ts), t_f, float(ddv_q)))
            continue

        # Known difference 2: zero-duration collapse when |dv - dv_direct| is tiny and a0 = af != 0,
        # where Ruckig returns duration 0 instead of T* > 0.
        if end_ok and ts > 0 and Decimal(t).is_zero() and ddv_q <= ddv_tol:
            known_collapse.append((i, float(ts), float(ddv_q)))
            continue

        scale = ts + (abs(da0_d) + abs(daf_d)) / dj_d
        scaled_ulps = float(abs(Decimal(t) - ts) / scale) / ULP if scale > 0 else 0.0
        raw_ulps = float(abs(Decimal(t) - ts) / ts) / ULP if ts > 0 else 0.0
        if scaled_ulps > worst_scaled[0]:
            worst_scaled = (scaled_ulps, i)
        if raw_ulps > worst_raw[0]:
            worst_raw = (raw_ulps, i)
        if "_rand" in i and raw_ulps > worst_rand_raw[0]:
            worst_rand_raw = (raw_ulps, i)

        # Known difference 3: cancellation in 2*sqrt(q) - |a0 + af| when T* << (|a0| + |af|)/j_max.
        if end_ok and raw_ulps > 10.0 and scaled_ulps <= 4.0:
            known_cancel.append((i, raw_ulps, scaled_ulps, float(ts), t_f))
            continue

        t_ok = (scaled_ulps <= 4.0) if ts > 0 else Decimal(t).is_zero()
        if not (end_ok and t_ok):
            fails += 1
            if verbose and fails <= 15:
                print(
                    f"differs: {i} res={result} ruckig={t_f!r} T*={float(ts)!r} "
                    f"raw={raw_ulps:.3g} ulp scaled={scaled_ulps:.3g} ulp "
                    f"a_end={a_f!r} (af={af!r}) v_end={v_f!r} (vf={vf!r})"
                )

    missing = [i for i in cs if i not in seen]
    for i in missing:
        fails += 1
        if verbose and fails <= 15:
            print(f"missing result: {i}")

    if verbose:
        print(
            f"{n} vstate cases checked against Ruckig ({skipped} beyond {RUCKIG_RANGE} s, "
            f"{len(missing)} missing), {fails} unexpected failures."
        )
        print(
            f"Worst scaled error |T - T*| / (T* + (|a0|+|af|)/j): "
            f"{worst_scaled[0]:.2f} ulp (case {worst_scaled[1]})."
        )
        print(
            f"Worst raw relative error on random cases: {worst_rand_raw[0]:.2f} ulp (case {worst_rand_raw[1]}); "
            f"overall (excl. discontinuity/collapse): {worst_raw[0]:.3g} ulp (case {worst_raw[1]})."
        )
        print(f"Known difference (direct-ramp jump discontinuity): {len(known_discont)} case(s).")
        for i, ts_f, t_f, ddv in known_discont[:5]:
            print(f"  {i}: T*={ts_f:.6g}, ruckig={t_f:.6g}, |dv - dv_direct|={ddv:.3g}")
        print(f"Known difference (zero-duration collapse): {len(known_collapse)} case(s).")
        for i, ts_f, ddv in known_collapse[:5]:
            print(f"  {i}: T*={ts_f:.6g}, ruckig=0, |dv - dv_direct|={ddv:.3g}")
        print(f"Known difference (cancellation when T* << (|a0|+|af|)/j): {len(known_cancel)} case(s).")
        for i, ru, su, ts_f, t_f in sorted(known_cancel, key=lambda x: -x[1])[:5]:
            print(f"  {i}: raw={ru:.3g} ulp, scaled={su:.2f} ulp, T*={ts_f:.6g}, ruckig={t_f:.6g}")
    return fails


def check_ruckig(cases_path, results_path, strict):
    fails = evaluate_ruckig(cases_path, results_path, verbose=True)
    sys.exit(1 if strict and fails else 0)


def brake_closed_form_dec(v0, a0, a_max, j):
    """Exact optimal stop time from spec/brake-1dof.md, for cross-checking vf = af = 0."""
    v0, a0, a_max, j = map(Decimal, (v0, a0, a_max, j))
    w = v0 + a0 * abs(a0) / (2 * j)
    if w == 0:
        return abs(a0) / j
    sigma = Decimal(-1) if w > 0 else Decimal(1)
    b = sigma * a0
    q = -sigma * j * v0 + b * b / 2
    p = min(a_max, q.sqrt())
    hold = (q - a_max * a_max) / (j * a_max) if q > a_max * a_max else Decimal(0)
    return (p - b) / j + hold + p / j


def scurve_dec(dv, a_max, j):
    """Exact Jerk1D.tStar for |dv|."""
    dv, a_max, j = abs(Decimal(dv)), Decimal(a_max), Decimal(j)
    if dv <= a_max * a_max / j:
        return 2 * (dv / j).sqrt()
    return dv / a_max + a_max / j


def verify_case_math(tag, v0, a0, vf, af, a_max, j_max):
    """Verify T*, profile feasibility, envelope attainment, optimality, and symmetries."""
    dv0_d, da0_d, dvf_d, daf_d, da_d, dj_d = map(Decimal, (v0, a0, vf, af, a_max, j_max))
    dv = dvf_d - dv0_d
    ts = t_star_dec(v0, a0, vf, af, a_max, j_max)
    tmin = abs(daf_d - da0_d) / dj_d
    tol = Decimal("1e-35") * (Decimal(1) + abs(dv) + da_d * ts + ts)

    assert ts >= tmin - tol, f"{tag}: T*={ts} < T_min={tmin}"

    # Mirror symmetry: catches sign-branch asymmetry between upper and lower envelopes
    ts_mir = t_star_dec(-v0, -a0, -vf, -af, a_max, j_max)
    assert abs(ts - ts_mir) <= tol, f"{tag}: mirror mismatch {ts} vs {ts_mir}"

    # Time-reversal symmetry: (v0, a0, vf, af) -> (-vf, af, -v0, a0) keeps T* unchanged
    ts_rev = t_star_dec(-vf, af, -v0, a0, a_max, j_max)
    assert abs(ts - ts_rev) <= tol, f"{tag}: time-reversal mismatch {ts} vs {ts_rev}"

    # Specializations: catches mismatches with Brake.optimal_stop and Jerk1D.tStar
    if v0 == vf and a0 == 0.0 and af == 0.0:
        assert ts == 0, f"{tag}: expected T*=0, got {ts}"
    if vf == 0.0 and af == 0.0:
        tb = brake_closed_form_dec(v0, a0, a_max, j_max)
        assert abs(ts - tb) <= tol, f"{tag}: brake mismatch T*={ts} vs brake={tb}"
    if a0 == 0.0 and af == 0.0:
        tj = scurve_dec(dv, da_d, dj_d)
        assert abs(ts - tj) <= tol, f"{tag}: scurve mismatch T*={ts} vs Jerk1D={tj}"

    # Envelope attainment at T*: catches algebraic errors in unsaturated/saturated formulas
    ig = integral_G_dec(da0_d, daf_d, da_d, dj_d, ts)
    ih = integral_H_dec(da0_d, daf_d, da_d, dj_d, ts)
    assert ih - tol <= dv <= ig + tol, f"{tag}: dv={dv} not in [{ih}, {ig}] at T*={ts}"
    assert min(abs(dv - ig), abs(dv - ih)) <= tol, f"{tag}: neither envelope matches dv={dv} ({ih}, {ig})"

    # Envelope optimality: catches returning a non-minimal root (e.g., past a blocked interval)
    if ts > tmin + tol:
        assert direct_branch(v0, a0, vf, af, j_max) != 0, f"{tag}: T*={ts} > T_min={tmin} at direct ramp"
        for frac in (Decimal("0.25"), Decimal("0.5"), Decimal("0.999999")):
            t_short = tmin + frac * (ts - tmin)
            ig_s = integral_G_dec(da0_d, daf_d, da_d, dj_d, t_short)
            ih_s = integral_H_dec(da0_d, daf_d, da_d, dj_d, t_short)
            assert dv < ih_s or dv > ig_s, (
                f"{tag}: shorter T={t_short} < T*={ts} was feasible (dv={dv}, [{ih_s}, {ig_s}])"
            )

    # Explicit 3-phase reconstruction: catches negative phase durations or limit violations
    phases = profile_phases_dec(v0, a0, vf, af, a_max, j_max)
    v_cur, a_cur, t_tot = dv0_d, da0_d, Decimal(0)
    for d, jk in phases:
        assert d >= -tol, f"{tag}: negative phase duration {d}"
        assert abs(jk) <= dj_d + tol, f"{tag}: jerk {jk} exceeds {dj_d}"
        a_next = a_cur + jk * d
        assert abs(a_cur) <= da_d + tol and abs(a_next) <= da_d + tol, (
            f"{tag}: accel exceeds {da_d}: {a_cur} -> {a_next}"
        )
        v_cur = v_cur + (a_cur + a_next) * d / 2
        a_cur = a_next
        t_tot += d
    assert abs(t_tot - ts) <= tol, f"{tag}: phase sum {t_tot} != T*={ts}"
    assert abs(a_cur - daf_d) <= tol, f"{tag}: a_end {a_cur} != {daf_d}"
    assert abs(v_cur - dvf_d) <= tol, f"{tag}: v_end {v_cur} != {dvf_d}"


def test_discontinuity_bug():
    """Catches treating dv == dv_direct with the wrong branch when max(a0, af) < 0 or min(a0, af) > 0."""
    # a0 = af = -2, j = 1: direct ramp gives dv = 0 in T* = 0; positive dv > 0 forces reversal past T = 8.
    assert t_star_dec(0.0, -2.0, 0.0, -2.0, 10.0, 1.0) == 0
    assert t_star_dec(0.0, -2.0, 1e-6, -2.0, 10.0, 1.0) > Decimal("8")
    assert t_star_dec(0.0, -2.0, -1e-6, -2.0, 10.0, 1.0) < Decimal("1e-5")
    # a0 = -2, af = -1, j = 1: direct ramp gives dv = -1.5 in T* = 1; dv > -1.5 jumps past T = 5.
    assert t_star_dec(0.0, -2.0, -1.5, -1.0, 10.0, 1.0) == 1
    assert t_star_dec(0.0, -2.0, -1.499999, -1.0, 10.0, 1.0) > Decimal("5")
    # Limit-corner reversal: a0 = af = a_max = 1, j = 1, dv = -0.01 must saturate at -a_max (T* = 4.01).
    assert t_star_dec(0, 1, Decimal("-0.01"), 1, 1, 1) == Decimal("4.01")
    # Sub-50-digit perturbation below direct ramp: exact branch is lower (T* > 5), not direct ramp (T = 1).
    assert t_star_dec(2.0 ** -200, 2.0, 1.5, 1.0, 10.0, 1.0) >= Decimal("5")


def test_checker_integrity():
    """Catches silent passes on empty, truncated, duplicated, unknown, or nonzero-on-zero results."""
    with tempfile.TemporaryDirectory() as tmp:
        c_empty = os.path.join(tmp, "empty_cases.txt")
        c_two = os.path.join(tmp, "two_cases.txt")
        r_empty = os.path.join(tmp, "empty_res.txt")
        r_ok = os.path.join(tmp, "ok_res.txt")
        r_trunc = os.path.join(tmp, "trunc_res.txt")
        r_dup = os.path.join(tmp, "dup_res.txt")
        r_unk = os.path.join(tmp, "unk_res.txt")
        r_nonzero = os.path.join(tmp, "nonzero_res.txt")

        open(c_empty, "w").write("# empty\n")
        # c1 is in range (T*=0); c2 exceeds RUCKIG_RANGE (T*=10001) and must still fail if missing.
        open(c_two, "w").write(
            "c1 vstate 0.0 0.0 0.0 0.0 1.0 1.0\n"
            "c2 vstate 0.0 0.0 10000.0 0.0 1.0 1.0\n"
        )
        open(r_empty, "w").write("")
        open(r_ok, "w").write("c1 0 0 0 0\nc2 0 10001 0 10000\n")
        open(r_trunc, "w").write("c1 0 0 0 0\n")
        open(r_dup, "w").write("c1 0 0 0 0\nc1 0 0 0 0\nc2 0 10001 0 10000\n")
        open(r_unk, "w").write("c1 0 0 0 0\nc2 0 10001 0 10000\nc9 0 0 0 0\n")
        open(r_nonzero, "w").write("c1 0 5e-13 0 0\nc2 0 10001 0 10000\n")

        assert evaluate_ruckig(c_empty, r_empty, verbose=False) > 0, "empty cases file must fail"
        assert evaluate_ruckig(c_two, r_empty, verbose=False) == 2, "empty results must fail every missing case"
        assert evaluate_ruckig(c_two, r_trunc, verbose=False) == 1, "missing out-of-range case must fail"
        assert evaluate_ruckig(c_two, r_dup, verbose=False) == 1, "duplicate result id must fail"
        assert evaluate_ruckig(c_two, r_unk, verbose=False) == 1, "unknown result id must fail"
        assert evaluate_ruckig(c_two, r_nonzero, verbose=False) == 1, "nonzero duration when T*=0 must fail"
        assert evaluate_ruckig(c_two, r_ok, verbose=False) == 0, "complete matching results must pass"


def self_test():
    test_discontinuity_bug()
    test_checker_integrity()
    cs = all_cases()
    for tag, v0, a0, vf, af, a_max, j_max in cs:
        verify_case_math(tag, v0, a0, vf, af, a_max, j_max)
    print(f"All {len(cs)} vstate cases passed exact Decimal envelope, profile, optimality, and symmetry checks.")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        self_test()
    elif sys.argv[1] == "cases":
        emit_cases()
    elif sys.argv[1] == "check":
        check_ruckig(sys.argv[2], sys.argv[3], "--strict" in sys.argv)
    else:
        print("Usage: python tests/vstate.py [cases | check CASES RESULTS [--strict]]", file=sys.stderr)
        sys.exit(2)
