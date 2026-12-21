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
EPS = Q(8, 2**52)
ETA = Q(1, 2**1074)
KINDS = {"position": "position", "scurve": "jerk",
         "position_jerk": "position", "brake": "brake", "velocity_state": "vstate",
         "position_state": "pstate", "position_jerk_general": "pjgeneral"}
WIDTHS = {"position": 5, "scurve": 5, "position_jerk": 7, "brake": 10, "velocity_state": 6,
          "position_state": 6, "position_jerk_general": 6}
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
            width = {"velocity_state": 7, "position_jerk_general": 9}.get(program, 6)
            require(len(tokens) == width and tokens[0] == KINDS[program], "incorrect input format")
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
            if program == "velocity_state":
                v0, a0, vf, af, limit, jerk = values
                require(max(abs(v0), abs(vf)) <= 2000, "input velocity out of range")
                require(max(abs(a0), abs(af)) <= limit, "input acceleration out of range")
                require(all(L_LO <= x <= L_HI for x in (limit, jerk)), "input limit out of range")
                cases[case_id] = values
                continue
            if program == "position_state":
                disp, v0, vf, v_max, a_max = values
                require(abs(disp) <= 10000, "input displacement out of range")
                require(max(abs(v0), abs(vf)) <= v_max, "input velocity out of range")
                require(all(L_LO <= x <= L_HI for x in (v_max, a_max)), "input limit out of range")
                cases[case_id] = values
                continue
            x, y, a, j, last = values
            if program == "brake":
                require(all(L_LO <= item <= L_HI for item in (a, j, last)), "input limit out of range")
                require(abs(x) <= last and abs(y) <= a and y*y <= 2*j*(last-abs(x)),
                        "inadmissible braking state")
            elif program == "scurve":
                require(abs(x) <= 2000 and abs(y) <= 2000, "input velocity out of range")
                require(L_LO <= a <= L_HI and L_LO <= j <= L_HI, "input limit out of range")
                require(last == 0 or T_LO <= last <= T_HI, "requested duration out of range")
            else:
                require(0 <= x <= 2000, "distance out of range")
                require(L_LO <= y <= L_HI and L_LO <= a <= L_HI, "input limit out of range")
                if program == "position":
                    require(j == 0, "expected zero position placeholder")
                    require(last == 0 or T_LO <= last <= T_HI, "requested duration out of range")
                else:
                    require(L_LO <= j <= L_HI and last == 0, "incorrect jerk limit or placeholder")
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


def ramp_result(program, case, status, fields):
    x, y, a, j, requested = case
    t, r, k, end, rest = map(Q, fields)
    is_position = program == "position"
    amount, limit, slope = (x, y, a) if is_position else (abs(y-x), a, j)
    if status == "none":
        require(requested > 0 and not any(fields), "invalid none row")
        require(amount > capacity(requested, limit, slope), "rejected a feasible duration")
        return
    require(0 <= 2*r <= t <= T_HI, "invalid phase durations")
    if requested:
        require(t == requested, "duration differs from request")
        require(amount <= (1 + LIMIT_TOL) * capacity(requested, limit, slope),
                "accepted a duration below the feasibility margin")
    if amount == 0:
        require(r == k == 0 and (requested or t == 0), "invalid stationary profile")
    if is_position:
        require(0 <= k <= slope, "acceleration over limit")
        start, target = 0, x
    else:
        require(abs(k) <= slope, "jerk over limit")
        require(amount == 0 or cmp(k, 0) == cmp(y, x), "jerk has the wrong direction")
        start, target = x, y
    require(abs(k)*r <= (1 + LIMIT_TOL)*limit, "peak over limit")
    require(abs(start + k*r*(t-r) - target) < END_TOL, "profile misses its target")
    ft, fr, fk, _, _ = fields
    change = (fk * fr) * (ft - fr)
    expected = change if is_position else float(start) + change
    require(end == expected and rest == 0, "incorrect reported endpoint")
    if not requested:
        check_optimal(t, lambda probe: compare_ramp_time(probe, amount, limit, slope))


def position_jerk_result(case, fields):
    distance, v_max, a_max, j_max, _ = case
    r, h, c, k, x_end, v_end, a_end = map(Q, fields)
    t = 4*r + 2*h + c
    require(min(r, h, c) >= 0 and t <= T_HI, "invalid phase durations")
    require(0 <= k <= j_max, "jerk over limit")
    peak_a = k*r
    peak_v = peak_a*(r+h)
    require(peak_a <= (1 + LIMIT_TOL)*a_max, "peak acceleration over limit")
    require(peak_v <= (1 + LIMIT_TOL)*v_max, "peak velocity over limit")
    require(distance != 0 or (r == h == c == k == 0), "invalid stationary profile")
    require(abs(peak_v*(2*r+h+c) - distance) < END_TOL, "profile misses its target")
    fr, fh, fc, fk, *_ = fields
    require(x_end == ((fk*fr)*(fr+fh))*((2*fr+fh)+fc) and v_end == a_end == 0,
            "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_position_jerk_time(probe, distance, v_max, a_max, j_max))


def replay(v0, a0, limit, jerk, phases, v_max=None):
    a, v = a0, v0
    float_a, float_v = float(a0), float(v0)
    t = 0
    for fd, fj in phases:
        d, j = Q(fd), Q(fj)
        require(d >= 0, "negative phase duration")
        require(abs(j) <= jerk, "jerk over limit")
        next_a = a + j*d
        require(max(abs(a), abs(next_a)) <= (1 + LIMIT_TOL)*limit, "acceleration over limit")
        next_v = v + (a + next_a)*d/2
        if v_max is not None and j and 0 < -a/j < d:
            require(abs(v - a*a/(2*j)) <= (1 + LIMIT_TOL)*v_max,
                    "velocity over limit inside phase")
        if v_max is not None:
            require(max(abs(v), abs(next_v)) <= (1 + LIMIT_TOL)*v_max, "velocity over limit")
        a, v = next_a, next_v
        t += d
        next_float_a = float_a + fj*fd
        float_v = float_v + (float_a + next_float_a)*(fd*0.5)
        float_a = next_float_a
    return t, v, a, (float_v, float_a)


def brake_result(case, fields):
    v0, a0, limit, jerk, v_max = case
    t, v, a, reported = replay(v0, a0, limit, jerk, zip(fields[:8:2], fields[1:8:2]), v_max)
    require(t <= v_max/limit + 2*limit/jerk < T_HI, "stop exceeds the time bound")
    require(v0 != 0 or a0 != 0 or t == 0, "invalid stationary profile")
    require(abs(v) < END_TOL and abs(a) < END_TOL, "profile misses rest")
    require(fields[8:] == reported, "incorrect reported endpoint")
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


def velocity_state_result(case, fields):
    v0, a0, vf, af, limit, jerk = case
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, v, a, reported = replay(v0, a0, limit, jerk, phases)
    require(t <= T_HI, "duration over limit")
    require(v0 != vf or a0 != af or t == 0, "invalid stationary profile")
    v_tol = max(END_TOL, Q("3e-15")*limit**2/jerk)
    require(abs(v-vf) < v_tol and abs(a-af) < END_TOL, "profile misses its target")
    require(fields[4:] == reported, "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_velocity_state_time(probe, *case), 3*ETA, Q(1, 2**52))


def compare_position_state_time(t, disp, v0, vf, v_max, a_max):
    side = cmp(2*a_max*disp, (v0 + vf)*abs(vf - v0))
    if not side:
        return cmp(a_max*t, abs(vf - v0))
    q = side*a_max*disp + (v0*v0 + vf*vf)/2
    twice_peak = a_max*t + side*(v0 + vf)
    if q > v_max*v_max:
        return cmp(v_max*twice_peak, q + v_max*v_max)
    return cmp(twice_peak**2, 4*q) if twice_peak >= 0 else -1


def position_state_result(case, fields):
    disp, v0, vf, v_max, a_max = case
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, pos, vel, reported = replay(0, v0, v_max, a_max, phases)
    require(t <= T_HI, "duration over limit")
    require(disp != 0 or v0 != vf or t == 0, "invalid stationary profile")
    disp_tol = max(END_TOL, Q("3e-15")*v_max**2/a_max)
    require(abs(pos-disp) < disp_tol and abs(vel-vf) < END_TOL, "profile misses its target")
    require(fields[4:] == reported, "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_position_state_time(probe, *case), 3*ETA, Q(1, 2**52))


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
    require(time-lo <= lo/2**50 + 7*ETA/j and hi-time <= hi/2**50 + 7*ETA/j,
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
            if program in ("position", "scurve"):
                require(status in ("ok", "none"), "invalid result status")
                ramp_result(program, cases[case_id], status, fields)
            else:
                require(status == "ok", "invalid result status")
                if program == "position_jerk":
                    position_jerk_result(cases[case_id], fields)
                elif program == "velocity_state":
                    velocity_state_result(cases[case_id], fields)
                elif program == "position_state":
                    position_state_result(cases[case_id], fields)
                else:
                    brake_result(cases[case_id], fields)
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
