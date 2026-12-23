"""Strictly check a profile binary: check_profiles.py PROGRAM CASES RESULTS [--strict].

Parse binary64 tokens first. Use exact fractions for the profile and for comparing
its time with the algebraic optimum. Recompute the CLI diagnostics in binary64.
"""

import argparse
import math
import re
import sys
from fractions import Fraction as Q

L_LO, L_HI = Q(1e-6), Q(1e6)
T_LO, T_HI = Q(1e-9), Q(1e13)
LIMIT_TOL = Q("1e-12")
END_TOL = Q("1e-8")
# The scurve crate's range and unit roundoff, spec/jerk-velocity-1dof.md.
SCURVE_L_LO, SCURVE_L_HI, SCURVE_T_LO, SCURVE_T_HI = Q(1e-6), Q(1e9), Q(1e-9), Q(7e3)
U = Q(1, 2**53)
EPS = Q(8, 2**52)
ETA = Q(1, 2**1074)
KINDS = {"position": "position", "scurve": "jerk",
         "position_jerk": "position", "brake": "brake", "velocity_state": "vstate",
         "position_jerk_state": "pjstate", "position_state": "pstate",
         "position_jerk_general": "pjgeneral"}
WIDTHS = {"position": 5, "scurve": 5, "position_jerk": 7, "brake": 10, "velocity_state": 6,
          "position_jerk_state": 9, "position_state": 6, "position_jerk_general": 6}
EPS_STATE = Q(1, 2**52)
ETA_STATE = Q(4, 2**1074)
# The one-axis position spec has the wider range and relative bounds (spec/position-1dof.md).
POSITION_L_HI, POSITION_T_HI = Q(1e9), Q(7000)
BRAKE_L_HI, BRAKE_T_HI = Q(1e9), Q(7000)
PSTATE_L_HI, PSTATE_T_HI = Q(1e9), Q(7000)
VSTATE_L_HI, VSTATE_T_HI = Q(1e9), Q(7000)
POSITION_PEAK = 1 + 10*U
POSITION_MARGIN = 1 + 8*U
# The jerk-limited position spec has the same range (spec/position-jerk-1dof.md).
PJERK_PEAK = 1 + 5*U
INVALID, TOO_LONG = "ErrorInvalidInput", "ErrorTrajectoryDuration"
DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def numbers(tokens):
    values = tuple(map(float, tokens))
    require(all(map(math.isfinite, values)), "nonfinite number")
    require(all(DECIMAL.fullmatch(token) for token in tokens), "expected decimal binary64 tokens")
    return values


def rows(path, skip_input_comments=False):
    with open(path) as stream:
        for lineno, line in enumerate(stream, 1):
            line = line.strip()
            if skip_input_comments and (not line or line.startswith("#")):
                continue
            require(bool(line), f"{path}:{lineno}: blank result row")
            yield lineno, line.split()


def read_cases(path, program):
    cases = {}
    for lineno, (case_id, *tokens) in rows(path, skip_input_comments=True):
        try:
            require(case_id not in cases, "duplicate case ID")
            width = {"velocity_state": 7, "position_jerk_state": 7, "position_jerk_general": 9}.get(program, 6)
            require(len(tokens) == width and tokens[0] == KINDS[program], "incorrect input format")
            if program == "brake":
                # Any binary64 is a case: the program has to reject the bad ones.
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "scurve":
                # Any binary64 input, also a non-finite one: scurve_result expects the spec's error.
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "velocity_state" or program == "position_state":
                # Any binary64 is a case: the program has to reject the bad ones.
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "position":
                # Any binary64 is a case: the program has to reject the bad ones.
                d, v_max, a_max, j, requested = map(float, tokens[1:])
                require(j == 0, "expected zero position placeholder")
                cases[case_id] = (d, v_max, a_max, requested)
                continue
            if program == "position_jerk":
                # Any binary64 is a case: the program has to reject the bad ones.
                d, v_max, a_max, j_max, last = map(float, tokens[1:])
                require(last == 0, "expected zero placeholder")
                cases[case_id] = (d, v_max, a_max, j_max, last)
                continue
            values = tuple(map(Q, numbers(tokens[1:])))
            if program == "position_jerk_general":
                d, u, b, w, f, v, a, j = values
                require(all(L_LO <= x <= L_HI for x in (v, a, j)), "input limit out of range")
                require(abs(d) <= 10000 and max(abs(u), abs(w)) <= v and max(abs(b), abs(f)) <= a,
                        "input state out of range")
                require(max(abs(u + b*abs(b)/(2*j)), abs(w - f*abs(f)/(2*j))) <= v,
                        "insufficient velocity headroom")
                cases[case_id] = values
                continue
            if program == "position_jerk_state":
                d, v0, vf, v_max, a_max, j_max = values
                require(abs(d) <= 2000, "input displacement out of range")
                require(all(L_LO <= x <= L_HI for x in (v_max, a_max, j_max)),
                        "input limit out of range")
                require(max(abs(v0), abs(vf)) <= v_max, "input velocity out of range")
                cases[case_id] = values
                continue
            x, y, a, j, last = values
            require(program == "brake", "unknown program")
            if program == "brake":
                require(all(L_LO <= item <= L_HI for item in (a, j, last)), "input limit out of range")
                require(abs(x) <= last and abs(y) <= a and y*y <= 2*j*(last-abs(x)),
                        "inadmissible braking state")
            cases[case_id] = values
        except ValueError as error:
            raise ValueError(f"{path}:{lineno} ({case_id}): {error}") from error
    require(bool(cases), f"{path}: no cases")
    return cases


def cmp(left, right):
    return int(left > right) - int(left < right)


def capacity(t, limit, slope):
    ramp = min(t / 2, limit / slope)
    return slope * ramp * (t - ramp)


def compare_ramp_time(t, amount, limit, slope):
    """Compare t with the optimum via the maximum area at t."""
    if t < 0 or amount == 0:
        return cmp(t, 0)  # Negative t is below any optimum.
    return cmp(capacity(t, limit, slope), amount)


def compare_position_jerk_time(t, distance, v_max, a_max, j_max):
    """Compare t with T* using the strictly increasing distance formula in each regime."""
    if t < 0 or distance == 0:
        return cmp(t, 0)
    cruise_time_and_rise = distance / v_max
    if compare_ramp_time(cruise_time_and_rise, v_max, a_max, j_max) >= 0:
        return compare_ramp_time(t - cruise_time_and_rise, v_max, a_max, j_max)
    if distance <= 2 * a_max**3 / j_max**2:
        return cmp(2 * j_max * (t / 4)**3, distance)
    rise = t / 2
    return cmp(a_max * (rise - a_max / j_max) * rise, distance) if rise >= 2*a_max/j_max else -1


def upper_envelope_area(t, a0, limit, jerk):
    """Integrate Brake.G exactly as three trapezoids with rational widths."""
    peak = min(limit, (a0 + jerk*t) / 2)
    up = (peak - a0) / jerk
    down = peak / jerk
    return up * (a0 + peak) / 2 + (t - up - down) * peak + down * peak / 2


def compare_brake_time(t, v0, a0, limit, jerk):
    minimum_ramp = abs(a0) / jerk
    if t < minimum_ramp:
        return -1
    # Above minimum_ramp each upper-envelope area increases strictly. The
    # reflected upper envelope is the negative of Brake.H.
    room = min(upper_envelope_area(t, a0, limit, jerk) + v0,
               upper_envelope_area(t, -a0, limit, jerk) - v0)
    return cmp(room, 0)


def check_optimal(t, compare_to_optimum, underflow=ETA, eps=EPS):
    # Rearrange |t - T*| <= eps*T* + underflow to bound T*. The
    # comparator decides both inequalities without rounding an irrational root.
    require(compare_to_optimum((t - underflow) / (1 + eps)) <= 0
            and compare_to_optimum((t + underflow) / (1 - eps)) >= 0,
            "duration outside the float optimality bound")


def scurve_error(case):
    """The error the spec requires for these binary64 inputs, or None."""
    v0, vf, a_max, j_max, t_f = case
    if not (all(map(math.isfinite, (v0, vf, a_max, j_max)))
            and all(SCURVE_L_LO <= x < SCURVE_L_HI for x in (a_max, j_max))):
        return "ErrorInvalidInput"
    if t_f != 0 and not (math.isfinite(t_f) and t_f >= SCURVE_T_LO):
        return "ErrorInvalidInput"
    change = abs(Q(vf) - Q(v0))
    if t_f > SCURVE_T_HI or change > capacity(SCURVE_T_HI, Q(a_max), Q(j_max)):
        return "ErrorTrajectoryDuration"
    return None


def scurve_result(case, status, fields):
    error = scurve_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status in ("ok", "none"), "invalid result status for a valid request")
    v0, vf, a_max, j_max, requested = map(Q, case)
    t, r, k, end, rest = map(Q, fields)
    change = abs(vf - v0)
    if status == "none":
        require(requested > 0 and not any(fields), "invalid none row")
        require(change > capacity(requested, a_max, j_max), "rejected a feasible duration")
        return
    require(0 <= 2*r <= t <= SCURVE_T_HI, "invalid phase durations")
    if requested:
        require(t == requested, "duration differs from request")
        require(change <= (1 + 8*U) * capacity(requested, a_max, j_max),
                "accepted a duration below the feasibility margin")
    if change == 0:
        require(r == k == 0 and (requested or t == 0), "invalid stationary profile")
    require(abs(k) <= j_max, "jerk over limit")
    require(change == 0 or cmp(k, 0) == cmp(vf, v0), "jerk has the wrong direction")
    require(abs(k)*r <= (1 + 8*U) * a_max, "peak over limit")
    require(abs(v0 + k*r*(t-r) - vf) < change / 2**49 + Q(1, 2**900), "profile misses its target")
    ft, fr, fk, _, _ = fields
    require(end == case[0] + (fk * fr) * (ft - fr) and rest == 0, "incorrect reported endpoint")
    if not requested:
        check_optimal(t, lambda probe: compare_ramp_time(probe, change, a_max, j_max))


def position_error(case):
    """The error the position spec asks for, or None."""
    d, v_max, a_max, requested = case
    if not (math.isfinite(d) and d >= 0 and all(L_LO <= x < POSITION_L_HI for x in (v_max, a_max))):
        return INVALID
    if requested != 0 and not (math.isfinite(requested) and requested >= T_LO):
        return INVALID
    if requested > POSITION_T_HI or Q(d) > capacity(POSITION_T_HI, Q(v_max), Q(a_max)):
        return TOO_LONG
    return None


def position_result(case, status, fields):
    error = position_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    d, v_max, a_max, requested = map(Q, case)
    t, r, k, end, rest = map(Q, fields)
    room = capacity(requested, v_max, a_max) if requested else None
    if status == "none":
        require(requested > 0 and not any(fields), "invalid none row")
        require(d > room, "rejected a feasible duration")
        return
    require(status == "ok", "invalid result status")
    require(0 <= 2*r <= t <= POSITION_T_HI, "invalid phase durations")
    if requested:
        require(t == requested, "duration differs from request")
        require(d <= POSITION_MARGIN * room, "accepted a duration below the feasibility margin")
    if d == 0:
        require(r == k == 0 and (requested or t == 0), "invalid stationary profile")
    require(0 <= k <= a_max, "acceleration over limit")
    require(k*r <= POSITION_PEAK * v_max, "peak over limit")
    require(abs(k*r*(t-r) - d) < max(END_TOL, 12*U*d), "profile misses its target")
    ft, fr, fk, _, _ = fields
    require(end == (fk * fr) * (ft - fr) and rest == 0, "incorrect reported endpoint")
    if not requested:
        check_optimal(t, lambda probe: compare_ramp_time(probe, d, v_max, a_max))


def position_jerk_error(case):
    """The error the jerk-limited position spec asks for, or None."""
    d, v_max, a_max, j_max, _ = case
    if not (math.isfinite(d) and d >= 0 and all(L_LO <= x < POSITION_L_HI for x in (v_max, a_max, j_max))):
        return INVALID
    # T* > 7000 s: the move is not complete at 7000 s.
    if compare_position_jerk_time(POSITION_T_HI, Q(d), Q(v_max), Q(a_max), Q(j_max)) < 0:
        return TOO_LONG
    return None


def position_jerk_result(case, status, fields):
    error = position_jerk_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status == "ok", "invalid result status")
    distance, v_max, a_max, j_max = map(Q, case[:4])
    r, h, c, k, x_end, v_end, a_end = map(Q, fields)
    t = 4*r + 2*h + c
    require(min(r, h, c) >= 0 and t <= POSITION_T_HI, "invalid phase durations")
    require(0 <= k <= j_max, "jerk over limit")
    peak_a = k*r
    peak_v = peak_a*(r+h)
    require(peak_a <= PJERK_PEAK*a_max, "peak acceleration over limit")
    require(peak_v <= PJERK_PEAK*v_max, "peak velocity over limit")
    require(distance != 0 or (r == h == c == k == 0), "invalid stationary profile")
    require(abs(peak_v*(2*r+h+c) - distance) < max(END_TOL, 8*U*distance), "profile misses its target")
    fr, fh, fc, fk, *_ = fields
    require(x_end == ((fk*fr)*(fr+fh))*((2*fr+fh)+fc) and v_end == a_end == 0,
            "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_position_jerk_time(probe, distance, v_max, a_max, j_max))


def replay(v0, a0, limit, jerk, phases, v_max=None, slack=LIMIT_TOL):
    a, v = a0, v0
    float_a, float_v = float(a0), float(v0)
    t = 0
    for fd, fj in phases:
        d, j = Q(fd), Q(fj)
        require(d >= 0, "negative phase duration")
        require(abs(j) <= jerk, "jerk over limit")
        next_a = a + j*d
        require(max(abs(a), abs(next_a)) <= (1 + slack)*limit, "acceleration over limit")
        next_v = v + (a + next_a)*d/2
        if v_max is not None and j and 0 < -a/j < d:
            require(abs(v - a*a/(2*j)) <= (1 + slack)*v_max,
                    "velocity over limit inside phase")
        if v_max is not None:
            require(max(abs(v), abs(next_v)) <= (1 + slack)*v_max, "velocity over limit")
        a, v = next_a, next_v
        t += d
        next_float_a = float_a + fj*fd
        float_v = float_v + (float_a + next_float_a)*(fd*0.5)
        float_a = next_float_a
    return t, v, a, (float_v, float_a)


def brake_error(case):
    """The error the brake spec asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    v0, a0, limit, jerk, v_max = map(Q, case)
    if not (all(L_LO <= x < BRAKE_L_HI for x in (limit, jerk, v_max))
            and abs(v0) <= v_max and abs(a0) <= limit and a0*a0 <= 2*jerk*(v_max - abs(v0))):
        return INVALID
    if compare_brake_time(BRAKE_T_HI, v0, a0, limit, jerk) < 0:
        return TOO_LONG
    return None


def brake_residual(k, limit):
    return k*U*limit + 4*ETA*max(1, limit)


def brake_result(case, status, fields):
    error = brake_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status == "ok", "invalid result status")
    v0, a0, limit, jerk, v_max = map(Q, case)
    t, v, a, reported = replay(v0, a0, limit, jerk, zip(fields[:8:2], fields[1:8:2]), v_max, slack=0)
    require(t <= v_max/limit + 2*limit/jerk, "stop exceeds the time bound")
    require(t <= BRAKE_T_HI, "duration over limit")
    require(v0 != 0 or a0 != 0 or t == 0, "invalid stationary profile")
    require(abs(v) <= brake_residual(75, v_max) and abs(a) <= brake_residual(22, limit),
            "profile misses rest")
    require(tuple(fields[8:]) == reported, "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_brake_time(probe, v0, a0, limit, jerk), 4*ETA)


def compare_velocity_state_time(t, v0, a0, vf, af, limit, jerk):
    dv = vf - v0
    side = cmp(2*jerk*dv, (a0 + af)*abs(af - a0))
    if not side:
        return cmp(jerk*t, abs(af - a0))
    q = side*jerk*dv + (a0*a0 + af*af)/2
    twice_peak = jerk*t + side*(a0 + af)
    if q > limit*limit:
        return cmp(limit*twice_peak, q + limit*limit)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def _direct_side(d, lo, hi, a, j):
    """Compare D and D0 exactly (see tests/pjstate.py)."""
    d, lo, hi, a, j = map(Q, (d, lo, hi, a, j))
    mean, gap = (lo + hi) / 2, hi - lo
    if gap > a * a / j:
        diff = d - mean * (gap / a + a / j)
    elif gap == 0 or mean == 0:
        diff = d
    elif d * mean <= 0:
        diff = d - mean
    else:
        diff = (d * d - 4 * mean * mean * gap / j) * (1 if mean > 0 else -1)
    return (diff > 0) - (diff < 0)


def _t_star_dec(d, v0, vf, v, a, j):
    """The spec optimum in 80-digit Decimal arithmetic (see tests/pjstate.py)."""
    from decimal import Decimal, localcontext
    with localcontext() as ctx:
        ctx.prec = 80

        def t_r(w):
            return 2 * (w / j).sqrt() if w <= a * a / j else w / a + a / j

        def two_ramps(x, lo, hi):
            rise, fall = t_r((hi - lo) + x), t_r(x)
            return rise + fall, ((lo + hi + x) * rise + (2 * hi + x) * fall) / 2

        lo_f, hi_f = sorted((float(v0), float(vf)))
        side = _direct_side(float(d), lo_f, hi_f, float(a), float(j))
        d, lo, hi, v, a, j = (Decimal(float(x)) for x in (d, lo_f, hi_f, v, a, j))
        if side == 0:
            return +t_r(hi - lo)
        if side < 0:
            d, lo, hi = -d, -hi, -lo
        cap = v - hi
        t_cap, d_cap = two_ramps(cap, lo, hi)
        if d >= d_cap:
            return +(t_cap + (d - d_cap) / v)
        lower, upper = Decimal(0), cap
        direct, tol = t_r(hi - lo), Decimal("1e-70")
        while upper - lower > upper * tol:
            mid = (lower + upper) / 2
            time, disp = two_ramps(mid, lo, hi)
            if disp == d:
                return time
            if disp < d:
                lower = mid
            else:
                # Rounding can keep lower at zero even after the times agree.
                if lower == 0 and time - direct <= time * tol:
                    return time
                upper = mid
        return two_ramps(upper, lo, hi)[0]


def _compare_root_sum(x, y, z):
    """Compare x with sqrt(y) + sqrt(z), checking signs before each squaring."""
    if x < 0:
        return -1
    rest = x*x - y - z
    return cmp(rest*rest, 4*y*z) if rest >= 0 else -1


def compare_position_jerk_state_time(t, d, v0, vf, v_max, a_max, j_max):
    """Compare a rational probe with T* via the spec's upper envelope U(t)."""
    t, d, v0, vf, v, a, j = map(Q, (t, d, v0, vf, v_max, a_max, j_max))
    if v0 == vf == 0:
        return compare_position_jerk_time(t, abs(d), v, a, j)
    lo, hi = sorted((v0, vf))
    gap = hi - lo
    side = _direct_side(d, lo, hi, a, j)
    direct = compare_ramp_time(t, gap, a, j)
    if not side:
        return direct
    if direct <= 0:
        return -1
    if side < 0:
        d, lo, hi = -d, -hi, -lo

    # D > D0, so U(t) crosses D exactly once, even if it falls initially.
    def ramp_squared(w):
        return 4*w/j if w*j <= a*a else (w/a + a/j)**2

    x, y = v - lo, v - hi
    rx, ry = ramp_squared(x), ramp_squared(y)
    if _compare_root_sum(t, rx, ry) >= 0:
        # At the cap, 2U = 2Vt - x r(x) - y r(y).
        return _compare_root_sum(2*(v*t - d), x*x*rx, y*y*ry)

    # Invert R(m) = t. With s = r(m - hi), 2U = (m + lo)t + gap s.
    s = t/2 - 2*gap/(j*t)
    if t - s <= 2*a/j:  # Both ramps triangular.
        m = hi + j*s*s/4
    elif (t - gap/a)/2 >= 2*a/j:  # Both saturated.
        s = (t - gap/a)/2
        m = hi + a*(s - a/j)
    else:
        # Only the longer ramp saturates. Substitute m = lo + a(t - s - a/j)
        # and s = 2(sqrt(q/j) - a/j) to eliminate the single radical.
        q = a*t - gap
        left = (2*lo + a*(t - a/j))*t - 2*d + 2*q*a/j
        return cmp(left*left, 4*q**3/j) if left >= 0 else -1
    return cmp((m + lo)*t + gap*s, 2*d)


def position_jerk_state_result(case, fields):
    d, v0, vf, v_max, a_max, j_max = case
    r1, h1, c, r2, h2, k = map(Q, fields[:6])
    durations = (r1, h1, r1, c, r2, h2, r2)
    jerks = (k, Q(0), -k, Q(0), -k, Q(0), k)
    require(min(durations) >= 0, "negative phase duration")
    t = sum(durations, Q(0))
    require(t <= T_HI, "duration over limit")
    require(abs(k) == (j_max if t else 0), "invalid jerk for profile duration")
    require(d != 0 or v0 != vf or t == 0, "invalid stationary profile")
    # Exact rational replay, with position integrated per phase.
    p, v, a = Q(0), v0, Q(0)
    float_p, float_v, float_a = 0.0, float(v0), 0.0
    for dd, u in zip(durations, jerks):
        fd, fj = float(dd), float(u)
        require(max(abs(a), abs(a + u * dd)) <= (1 + LIMIT_TOL) * a_max,
                "acceleration over limit")
        require(max(abs(v), abs(v + a * dd + u * dd * dd / 2)) <= (1 + LIMIT_TOL) * v_max,
                "velocity over limit")
        if u and 0 < -a / u < dd:
            s = -a / u
            require(abs(v + a * s + u * s * s / 2) <= (1 + LIMIT_TOL) * v_max,
                    "velocity over limit inside phase")
        p, v, a = (p + v * dd + a * dd * dd / 2 + u * dd**3 / 6,
                   v + a * dd + u * dd * dd / 2, a + u * dd)
        next_a = float_a + fj * fd
        next_v = float_v + (float_a + next_a) * (fd * 0.5)
        float_p, float_v, float_a = float_p + (float_v + next_v) * (fd * 0.5), next_v, next_a
    require(a == 0, "final acceleration is not zero")
    require(abs(v - vf) <= Q("2e-9"), "profile misses its target velocity")
    require(abs(p - d) <= Q("1e-9") + Q("1e-14") * v_max * t, "profile misses its target position")
    require(fields[6:] == (float_p, float_v, float_a), "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_position_jerk_state_time(probe, *case),
                  ETA_STATE, EPS_STATE)


def velocity_state_error(case):
    """The error spec/velocity-state-1dof.md asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    v0, a0, vf, af, limit, jerk = map(Q, case)
    if not (all(L_LO <= x < VSTATE_L_HI for x in (limit, jerk)) and max(abs(a0), abs(af)) <= limit):
        return INVALID
    if compare_velocity_state_time(VSTATE_T_HI, v0, a0, vf, af, limit, jerk) < 0:
        return TOO_LONG
    return None


def velocity_state_tolerances(t, limit):
    """The allowed final acceleration and velocity errors of a profile of exact duration t."""
    return limit / 2**51, 4 * limit * t / 2**52 + 8 * ETA * max(1, limit)


def velocity_state_result(case, status, fields):
    error = velocity_state_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status == "ok", "invalid result status")
    v0, a0, vf, af, limit, jerk = map(Q, case)
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, v, a, reported = replay(v0, a0, limit, jerk, phases, slack=Q(1, 2**51))
    require(t <= VSTATE_T_HI, "duration over limit")
    require(v0 != vf or a0 != af or t == 0, "invalid stationary profile")
    a_tol, v_tol = velocity_state_tolerances(t, limit)
    require(abs(v-vf) <= v_tol and abs(a-af) <= a_tol, "profile misses its target")
    require(fields[4:] == reported, "incorrect reported endpoint")
    exact = (v0, a0, vf, af, limit, jerk)
    check_optimal(t, lambda probe: compare_velocity_state_time(probe, *exact), 3*ETA, Q(1, 2**52))


def compare_position_state_time(t, disp, v0, vf, v_max, a_max):
    side = cmp(2*a_max*disp, (v0 + vf)*abs(vf - v0))
    if not side:
        return cmp(a_max*t, abs(vf - v0))
    q = side*a_max*disp + (v0*v0 + vf*vf)/2
    twice_peak = a_max*t + side*(v0 + vf)
    if q > v_max*v_max:
        return cmp(v_max*twice_peak, q + v_max*v_max)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def position_state_error(case):
    """The error spec/position-state-1dof.md asks for, or None."""
    if not all(map(math.isfinite, case)):
        return INVALID
    disp, v0, vf, v_max, a_max = map(Q, case)
    if not (all(L_LO <= x < PSTATE_L_HI for x in (v_max, a_max)) and max(abs(v0), abs(vf)) <= v_max):
        return INVALID
    if compare_position_state_time(PSTATE_T_HI, disp, v0, vf, v_max, a_max) < 0:
        return TOO_LONG
    return None


def position_state_tolerances(t, v_max):
    """The allowed final velocity and position errors of a profile of exact duration t."""
    underflow = 8 * ETA * max(1, v_max)
    return v_max / 2**51 + underflow, 4 * v_max * t / 2**52 + underflow


def position_state_result(case, status, fields):
    error = position_state_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status == "ok", "invalid result status")
    disp, v0, vf, v_max, a_max = map(Q, case)
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, pos, vel, reported = replay(0, v0, v_max, a_max, phases, slack=Q(1, 2**51))
    require(t <= PSTATE_T_HI, "duration over limit")
    require(disp != 0 or v0 != vf or t == 0, "invalid stationary profile")
    v_tol, p_tol = position_state_tolerances(t, v_max)
    require(abs(pos-disp) <= p_tol and abs(vel-vf) <= v_tol, "profile misses its target")
    require(fields[4:] == reported, "incorrect reported endpoint")
    exact = (disp, v0, vf, v_max, a_max)
    check_optimal(t, lambda probe: compare_position_state_time(probe, *exact), 3*ETA, Q(1, 2**52))


def general_phases(case, status, fields):
    d, u, b, w, f, v, a, j = case
    if status == "fallback":
        require(fields == (2**42,), "incorrect spline width")
        half = Q(fields[0])
        left, right = abs(b)/j, abs(f)/j
        x, y = u + b*left/2, w - f*right/2
        rest = d - (u + b*left/3)*left - (w - f*right/3)*right
        mid = (rest/half - x - y)/8
        up, down = (mid-x)/half**2, (y-mid)/half**2
        return [(left, -cmp(b, 0)*j), (half, up), (half, -up), (6*half, 0),
                (half, down), (half, -down), (right, cmp(f, 0)*j)]
    require(status == "ok", "invalid result status")
    require(len(fields) == WIDTHS["position_jerk_general"], "incorrect output width")
    sign, p, z, h, k, c = map(Q, fields)
    require(abs(sign) == 1, "invalid jerk sign")
    middle = [(p, -1), (c, 0), (z, -1)] if c else [(p+z, -1)]
    return [(t/j, sign*j*s) for t, s in
            [(p-sign*b, 1), (h, 0), *middle, (k, 0), (z+sign*f, 1)]]


def general_replay(case, status, fields):
    d, u, b, w, f, v, a, j = case
    speed = v * (1 + Q(1, 2**40))
    x, vel, acc, time = Q(0), u, b, Q(0)
    for t, slope in general_phases(case, status, fields):
        require(t >= 0, "negative phase duration")
        require(abs(slope) <= j, "jerk over limit")
        if slope and 0 < -acc/slope < t:
            require(abs(vel - acc**2/(2*slope)) <= speed, "velocity over limit inside phase")
        x += t*(vel + t*(acc/2 + t*slope/6))
        vel += t*(acc + t*slope/2)
        acc += slope*t
        time += t
        require(abs(acc) <= a, "acceleration over limit")
        require(abs(vel) <= speed, "velocity over limit")
    require(d or u != w or b != f or time == 0, "invalid stationary profile")
    require(acc == f and abs(vel-w)*2**40 <= v and abs(x-d)*2**40 <= 1 + v*time,
            "profile misses its target")
    return time


def position_jerk_general_result(case, status, fields):
    from pjgeneral_bounds import bounds

    time = general_replay(case, status, fields)
    j = case[-1]
    lo, hi = bounds(case)
    require(time-lo <= lo/2**52 + ETA/j and hi-time <= hi/2**52 + ETA/j,
            "duration outside the float optimality bound")


def check(program, cases_path, results_path):
    cases = read_cases(cases_path, program)
    seen = set()
    for lineno, (case_id, *tokens) in rows(results_path):
        try:
            require(case_id in cases, "unexpected result ID")
            require(case_id not in seen, "duplicate result ID")
            seen.add(case_id)
            if program == "position_jerk_general":
                require(tokens, "missing status")
                position_jerk_general_result(cases[case_id], tokens[0], numbers(tokens[1:]))
                continue
            require(len(tokens) == 1 + WIDTHS[program], "incorrect output width")
            status = tokens[0]
            fields = numbers(tokens[1:])
            if program == "scurve":
                scurve_result(cases[case_id], status, fields)
            elif program == "position":
                position_result(cases[case_id], status, fields)
            elif program == "position_jerk":
                position_jerk_result(cases[case_id], status, fields)
            elif program == "brake":
                brake_result(cases[case_id], status, fields)
            elif program == "velocity_state":
                velocity_state_result(cases[case_id], status, fields)
            elif program == "position_state":
                position_state_result(cases[case_id], status, fields)
            else:
                require(status == "ok", "invalid result status")
                position_jerk_state_result(cases[case_id], fields)
        except (ValueError, OverflowError) as error:
            raise ValueError(f"{results_path}:{lineno} ({case_id}): {error}") from error
    missing = cases.keys() - seen
    require(not missing, f"{results_path}: missing {len(missing)} result(s), first ID {min(missing) if missing else ''}")
    return len(cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("program", choices=KINDS)
    parser.add_argument("cases")
    parser.add_argument("results")
    parser.add_argument("--strict", action="store_true",
                        help="Accepted for consistency with other checkers. Profile checks are always strict.")
    args = parser.parse_args()
    try:
        count = check(args.program, args.cases, args.results)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{args.program}: {count} cases passed all profile checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
