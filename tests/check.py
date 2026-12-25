"""One shared checker for the built binaries and for the Ruckig oracle.

    python tests/check.py PROGRAM CASES RESULTS [--strict]             # exact binary checker
    python tests/check.py PROGRAM CASES RESULTS --oracle [--strict]    # Ruckig comparison
    python tests/check.py selftest PROGRAM                             # reference-math self-test

Strict checks parse binary64 tokens and use exact fractions for every real
quantity. Oracle comparisons use the 50- or 80-digit Decimal references and
list the known differences where Ruckig's API differs from a spec.
"""
import argparse
import math
import os
import random
import sys
import tempfile
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from decimal import Decimal, Underflow, localcontext
from fractions import Fraction as Q
from io import StringIO

from common import (
    A_TOL, DECIMAL, END_TOL, EPS, EPS_STATE, ERRORS, ETA, ETA_STATE, INVALID,
    KINDS, L_LO, LIMIT_TOL, OPT_ULPS, PJERK_PEAK,
    PJGENERAL_EXAMPLES, PJGENERAL_EPS, PJSTATE_EXAMPLES, PJSTATE_KNOWN,
    POSITION_MARGIN, POSITION_PEAK, POSITION_STILL, REL_TOL, RUCKIG_A_TOL, RUCKIG_RANGE,
    RUCKIG_V_TOL, SYNC_BLOCKED_AXIS, SYNC_KNOWN_AXIS, SYNC_REST_AXIS, T_HI,
    T_LO, TOO_LONG, U, ULP, WIDE_L_HI, WIDTHS, _compare_root_sum, _direct_side,
    _t_star_dec, axis_t_star, blocked_interval, brake_closed_form_dec,
    brake_construction, brake_error, brake_residual, brake_t_star, capacity,
    check_least, check_optimal, cmp, compare_brake_time, compare_position_jerk_state_time,
    compare_position_jerk_time, compare_position_state_time, compare_ramp_time,
    compare_velocity_state_time, contact_times, crossing, d_max, d_min, d_ramp,
    direct_branch, direct_side, dv_residual_q, integral_G_dec, integral_H_dec,
    is_feasible, jerk_t_r, jerk_t_star, numbers, position_error,
    position_jerk_error, position_jerk_state_displacement_bounds,
    position_jerk_state_error, position_jerk_state_may_round_over,
    position_jerk_state_t_star, position_jerk_state_t_star_dec,
    position_jerk_state_tolerances,
    position_state_error, position_state_t_star, position_state_t_star_with_shape,
    position_state_tolerances, profile_phases_dec, pjgeneral_bounds, pjgeneral_nearby, pjgeneral_pace,
    pjgeneral_replay, pjgeneral_within,
    pjgeneral_t_star, position_jerk_general_error, ramp_side, ramp_t_star, rounded_down_tolerances,
    require, roots, rows, scurve_error, scurve_t_star_dec, stop_optimum,
    stop_t_opt, sync_displacement_bounds, sync_feasible, t_sync, two_ramps,
    upper_envelope_area, upper_times, velocity_error, velocity_state_error,
    velocity_state_t_star, velocity_state_tolerances, velocity_t_star,
    velocity_tolerance,
)


# ---------------------------------------------------------------------------
# Strict binary checkers
# ---------------------------------------------------------------------------

def read_cases(path, program=None):
    if program is None:
        return read_velocity_cases(path)
    cases = {}
    for lineno, (case_id, *tokens) in rows(path, skip_input_comments=True):
        try:
            require(case_id not in cases, "duplicate case ID")
            width = {"velocity_state": 7, "position_jerk_state": 7, "position_jerk_general": 9}.get(program, 6)
            require(len(tokens) == width and tokens[0] == KINDS[program], "incorrect input format")
            if program == "brake":
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "scurve":
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program in ("velocity_state", "position_state", "position_jerk_state", "position_jerk_general"):
                # Any binary64 is a case: the program has to reject the bad ones.
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "position":
                d, v_max, a_max, j, requested = map(float, tokens[1:])
                require(j == 0, "expected zero position placeholder")
                cases[case_id] = (d, v_max, a_max, requested)
                continue
            if program == "position_jerk":
                d, v_max, a_max, j_max, last = map(float, tokens[1:])
                require(last == 0, "expected zero placeholder")
                cases[case_id] = (d, v_max, a_max, j_max, last)
                continue
            raise ValueError("unknown program")
        except ValueError as error:
            raise ValueError(f"{path}:{lineno} ({case_id}): {error}") from error
    require(bool(cases), f"{path}: no cases")
    return cases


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
    require(0 <= 2*r <= t <= T_HI, "invalid phase durations")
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
    if change and not requested:
        require(abs(k) == j_max, "not at the full jerk")
        require(abs(v0 + k*r*(t-r) - vf) <= 10*U * change, "end error above 10 roundings of the change")
    elif change:
        ramp = min(requested / 2, a_max / j_max)
        require(abs(r - ramp) <= U * ramp, "ramp is not the longest one")
        ideal = change / (r * (t-r))
        low, high = float(ideal * (1 - 4*U)), float(ideal * (1 + 4*U))
        require(low <= abs(k) <= high or (abs(k) == j_max and j_max <= high) or (k in (1e-300, -1e-300) and low == 0),
                "jerk is not the one that makes the change")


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
    require(0 <= 2*r <= t <= T_HI, "invalid phase durations")
    if requested:
        require(t == requested, "duration differs from request")
        # Item 5 allows a margin, but the spec's range status says the crate decides D ≤ C exactly.
        require(d <= room, "accepted a duration that the distance does not fit")
    if d == 0:
        require(r == k == 0 and (requested or t == 0), "invalid stationary profile")
    require(0 <= k <= a_max, "acceleration over limit")
    require(k*r <= POSITION_PEAK * v_max, "peak over limit")
    require(abs(k*r*(t-r) - d) < (12*U*d if d >= POSITION_STILL else POSITION_STILL), "profile misses its target")
    ft, fr, fk, _, _ = fields
    require(end == (fk * fr) * (ft - fr) and rest == 0, "incorrect reported endpoint")
    if not requested:
        check_optimal(t, lambda probe: compare_ramp_time(probe, d, v_max, a_max))


def position_jerk_result(case, status, fields):
    error = position_jerk_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return
    require(status == "ok", "invalid result status")
    distance, v_max, a_max, j_max = map(Q, case[:4])
    r, h, c, k, x_end, v_end, a_end = map(Q, fields)
    t = 4*r + 2*h + c
    require(min(r, h, c) >= 0 and t <= T_HI, "invalid phase durations")
    require(0 <= k <= j_max, "jerk over limit")
    peak_a = k*r
    peak_v = peak_a*(r+h)
    require(peak_a <= PJERK_PEAK*a_max, "peak acceleration over limit")
    require(peak_v <= PJERK_PEAK*v_max, "peak velocity over limit")
    require(distance != 0 or (r == h == c == k == 0), "invalid stationary profile")
    fr, fh, fc, fk, *_ = fields
    require(x_end == ((fk*fr)*(fr+fh))*((2*fr+fh)+fc) and v_end == a_end == 0,
            "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_position_jerk_time(probe, distance, v_max, a_max, j_max))
    require(abs(peak_v*(2*r+h+c) - distance) <= 8*U*distance, "profile misses its target")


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


def brake_motion(case, status, fields):
    """The limits, the end against the limits and the least time, for phases of any shape."""
    error = brake_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return None
    require(status == "ok", "invalid result status")
    v0, a0, limit, jerk, v_max = map(Q, case)
    t, v, a, reported = replay(v0, a0, limit, jerk, zip(fields[:8:2], fields[1:8:2]), v_max, slack=0)
    require(t <= v_max/limit + 2*limit/jerk, "stop exceeds the time bound")
    require(t <= T_HI, "duration over limit")
    require(v0 != 0 or a0 != 0 or t == 0, "invalid stationary profile")
    require(abs(v) <= brake_residual(75, v_max) and abs(a) <= brake_residual(22, limit),
            "profile misses rest")
    require(tuple(fields[8:]) == reported, "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_brake_time(probe, v0, a0, limit, jerk), 4*ETA)
    return t, v, a


def brake_result(case, status, fields):
    end = brake_motion(case, status, fields)
    if end is None:
        return
    t, v, a = end
    v0, a0, _, jerk, _ = map(Q, case)
    # The clause `stops`: at rest relative to this stop, not to the limits.
    d1, j1, _, j2, _, j3, d4, _ = map(Q, fields[:8])
    require(abs(v) <= 75*U*(abs(v0) + a0*a0/(2*jerk)) + 2*ETA
            and abs(a) <= 12*U*(abs(a0) + abs(a0 + j1*d1)) + 2*ETA*jerk, "profile misses rest for its size")
    # The clause `full_jerk`: a ramp at the whole jerk, a hold and a ramp back.
    require(t == 0 or abs(j1) == jerk and j2 == 0 and j3 == -j1 and d4 == 0, "not at full jerk")


def position_jerk_state_result(case, status, fields):
    """Returns "exact" or "nearby" (check_least), or None for a refused case."""
    error = position_jerk_state_error(case)
    if error == INVALID or error and status != "ok":
        require(status == error and not any(fields), f"expected {error}")
        return None
    if status == TOO_LONG:
        # T* is within the cap, so only rounding can have pushed the phases over it.
        require(not any(fields) and position_jerk_state_may_round_over(case), "duration wrongly refused")
        return None
    require(status == "ok", "invalid result status")
    d, v0, vf, v_max, a_max, j_max = map(Q, case)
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
        require(max(abs(a), abs(a + u * dd)) <= (1 + Q(1, 2**51)) * a_max,
                "acceleration over limit")
        require(max(abs(v), abs(v + a * dd + u * dd * dd / 2)) <= (1 + Q(1, 2**51)) * v_max,
                "velocity over limit")
        if u and 0 < -a / u < dd:
            s = -a / u
            require(abs(v + a * s + u * s * s / 2) <= (1 + Q(1, 2**51)) * v_max,
                    "velocity over limit inside phase")
        p, v, a = (p + v * dd + a * dd * dd / 2 + u * dd**3 / 6,
                   v + a * dd + u * dd * dd / 2, a + u * dd)
        next_a = float_a + fj * fd
        next_v = float_v + (float_a + next_a) * (fd * 0.5)
        float_p, float_v, float_a = float_p + (float_v + next_v) * (fd * 0.5), next_v, next_a
    require(a == 0, "final acceleration is not zero")
    v_tol, p_tol = position_jerk_state_tolerances(t, v_max)
    require(abs(v - vf) <= v_tol, "profile misses its target velocity")
    require(abs(p - d) <= p_tol, "profile misses its target position")
    # The clause `arrives`: the same against the speeds of the move, not the limit.
    speed = max(abs(v0), abs(vf), abs(v0 + k*r1*(r1 + h1)))
    require(abs(v - vf) <= 16*U*speed + Q(1, 2**1000), "profile misses its target for its size")
    miss = 16*U*speed*t + Q(1, 2**1000)
    require(fields[6:] == (float_p, float_v, float_a), "incorrect reported endpoint")
    lo, hi = sorted((v0, vf))
    # Next to a jump of the least time the clause holds for the displacement that was solved, not for d.
    return check_least(t, d, p_tol, abs(d), (v0, vf), (p - miss, p + miss),
                       lambda probe, e: compare_position_jerk_state_time(probe, e, v0, vf, v_max, a_max, j_max),
                       lambda e: direct_side(e, lo, hi, a_max, j_max),
                       ETA_STATE, EPS_STATE)


def velocity_state_result(case, status, fields):
    """Returns "exact" or "nearby" (check_least), or None for a refused case."""
    error = velocity_state_error(case)
    if error == INVALID or error and status != "ok":
        require(status == error and not any(fields), f"expected {error}")
        return None
    require(status == "ok", "invalid result status")
    v0, a0, vf, af, limit, jerk = map(Q, case)
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, v, a, reported = replay(v0, a0, limit, jerk, phases, slack=Q(1, 2**51))
    require(t <= T_HI, "duration over limit")
    require(v0 != vf or a0 != af or t == 0, "invalid stationary profile")
    a_tol, v_tol = velocity_state_tolerances(t, limit)
    require(abs(v-vf) <= v_tol and abs(a-af) <= a_tol, "profile misses its target")
    aside = v_tol  # how far another target may lie, next to a jump of T*
    a_tol, v_tol = rounded_down_tolerances(a0, Q(k), (d1, d2, d3))
    require(abs(a-af) <= a_tol, "profile misses its target for its size")
    require(fields[4:] == reported, "incorrect reported endpoint")
    return check_least(t, vf - v0, aside, abs(v0) + abs(vf), (a0, af), (v - v0 - v_tol, v - v0 + v_tol),
                       lambda probe, e: compare_velocity_state_time(probe, 0, a0, e, af, limit, jerk),
                       lambda e: ramp_side(e, a0, af, jerk),
                       3*ETA, Q(1, 2**52))


def position_state_result(case, status, fields):
    """Returns "exact" or "nearby" (check_least), or None for a refused case."""
    error = position_state_error(case)
    if error == INVALID or error and status != "ok":
        require(status == error and not any(fields), f"expected {error}")
        return None
    require(status == "ok", "invalid result status")
    disp, v0, vf, v_max, a_max = map(Q, case)
    d1, d2, d3, k, *_ = fields
    phases = ((d1, k), (d2, 0.), (d3, -k))
    t, pos, vel, reported = replay(0, v0, v_max, a_max, phases, slack=Q(1, 2**51))
    require(t <= T_HI, "duration over limit")
    require(disp != 0 or v0 != vf or t == 0, "invalid stationary profile")
    v_tol, p_tol = position_state_tolerances(t, v_max)
    require(abs(pos-disp) <= p_tol and abs(vel-vf) <= v_tol, "profile misses its target")
    aside = p_tol  # how far another target may lie, next to a jump of T*
    v_tol, p_tol = rounded_down_tolerances(v0, Q(k), (d1, d2, d3))
    require(abs(vel-vf) <= v_tol, "profile misses its target for its size")
    require(fields[4:] == reported, "incorrect reported endpoint")
    return check_least(t, disp, aside, abs(disp), (v0, vf), (pos - p_tol, pos + p_tol),
                       lambda probe, e: compare_position_state_time(probe, e, v0, vf, v_max, a_max),
                       lambda e: ramp_side(e, v0, vf, a_max),
                       3*ETA, Q(1, 2**52))


def position_jerk_general_result(case, status, fields):
    """Returns the exact duration and the enclosure of T*, or None for a refused case. For a nearby answer it is the
    enclosure of T*(e), see `pjgeneral_nearby`."""
    error = position_jerk_general_error(case)
    if error:
        require(status == error and not any(fields), f"expected {error}")
        return None
    exact = tuple(map(Q, case))
    lo, hi = pjgeneral_bounds(exact)
    if status == TOO_LONG:
        require(not any(fields) and hi > T_HI, "duration wrongly refused")
        return None
    require(status == "ok", "invalid result status")
    time, *_, miss = pjgeneral_replay(exact, fields)
    if lo <= T_HI and pjgeneral_within(exact, time, (lo, hi)):
        require(miss <= pjgeneral_pace(exact, fields, time)[1], "profile misses its target for its size")
        return time, lo, hi
    require(lo <= T_HI or time < lo, f"expected {TOO_LONG}")
    return time, *pjgeneral_nearby(exact, time, fields)


def check_profiles(program, cases_path, results_path):
    cases = read_cases(cases_path, program)
    seen = set()
    for lineno, (case_id, *tokens) in rows(results_path):
        try:
            require(case_id in cases, "unexpected result ID")
            require(case_id not in seen, "duplicate result ID")
            seen.add(case_id)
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
            elif program == "position_jerk_general":
                position_jerk_general_result(cases[case_id], status, fields)
            else:
                position_jerk_state_result(cases[case_id], status, fields)
        except (ValueError, OverflowError) as error:
            raise ValueError(f"{results_path}:{lineno} ({case_id}): {error}") from error
    missing = cases.keys() - seen
    require(not missing, f"{results_path}: missing {len(missing)} result(s), first ID {min(missing) if missing else ''}")
    return len(cases)


def check(*args):
    """Strict checker: profile files (program, cases, results) or velocity dicts (cases, results)."""
    if len(args) == 2:
        return check_velocity_results(*args)
    return check_profiles(*args)


# ---------------------------------------------------------------------------
# Velocity control strict and oracle checker (spec/velocity-1dof.md)
# ---------------------------------------------------------------------------

def read_velocity_cases(path):
    cases = {}
    for lineno, (i, kind, *xs) in rows(path, skip_input_comments=True):
        require(i not in cases, f"{path}:{lineno} ({i}): duplicate case ID")
        cases[i] = (kind, *map(float, xs))
    return cases


def read_velocity_results(path, cases, ruckig):
    if not ruckig:
        return read_velocity_output(path, cases)
    out = {}
    for line in open(path):
        if line.startswith("#") or not line.strip():
            continue
        i, status, t, a, v_end = line.split()
        t, a, v_end = float(t), float(a), float(v_end)
        ok = int(status) >= 0
        kind, *_, t_f = cases[i]
        if ok and kind == "with_duration" and abs(t - t_f) > 1e-12 * t_f:
            ok = False
        out[i] = (ok, t, a, v_end, int(status))
    return out


def read_velocity_output(path, cases):
    """The binary's rows: known IDs, one each, finite numbers, zeros in a refusal and the endpoint it computes."""
    out = {}
    for lineno, (i, *tokens) in rows(path):
        try:
            require(i in cases, "unexpected result ID")
            require(i not in out, "duplicate result ID")
            require(len(tokens) == 4, "incorrect output width")
            status = tokens[0]
            require(status in ("ok", "none", *ERRORS), f"unknown status {status!r}")
            t, a, v_end = numbers(tokens[1:])
            if status == "ok":
                # The same two binary64 operations as in rattle/velocity/src/main.rt.
                require(v_end == cases[i][1] + a * t, "incorrect reported endpoint")
            else:
                require(not any((t, a, v_end)), "nonzero number in a refusal")
        except ValueError as error:
            raise ValueError(f"{path}:{lineno} ({i}): {error}") from error
        out[i] = (status == "ok", t, a, v_end, None, status)
    return out


class Report:
    def __init__(self):
        self.checked = defaultdict(int)
        self.failed = defaultdict(list)
        self.notes = defaultdict(list)

    def check(self, item, ok, case_id, detail):
        self.checked[item] += 1
        if not ok:
            self.failed[item].append((case_id, detail))

    def note(self, item, case_id, detail):
        self.notes[item].append((case_id, detail))


def carries(v0, vf, a, t):
    """a·t is the change of velocity up to rounding, relative to the change and not to the velocities."""
    change = Q(vf) - Q(v0)
    return abs(Q(a)*Q(t) - change) <= 3*U*abs(change) + Q(1, 2**100)


def check_velocity_results(cases, results):
    r = Report()
    worst_opt = (0.0, None)
    fastest_t = {case[1:5]: results[i][1] for i, case in cases.items()
                 if case[0] == "fastest" and i in results and results[i][0]}
    for i, (kind, v0, vf, a_max, a_min, t_f) in cases.items():
        if i not in results:
            r.check("missing result", False, i, "")
            continue
        ok, t, a, v_end, code, *status = results[i]
        status = status[0] if status else None
        if status not in (None, "ok"):
            r.check("rows: a case without a profile reports three zeros", not any((t, a, v_end)), i, f"{t} {a} {v_end}")
        elif status == "ok":
            r.check("rows: v_end = v0 + a·t in f64", v_end == v0 + a * t, i, f"v_end={v_end!r}")
        if code is None:
            want = velocity_error(kind, v0, vf, a_max, a_min, t_f)
            if want is not None or status in ERRORS:
                got = status or ("ok" if ok else "none")
                r.check("errors: rejects exactly what the spec rejects", got == want, i,
                        f"expected {want or 'no error'}, got {got}")
                continue
            tol, a_tol = velocity_tolerance(v0, vf), A_TOL
        else:
            if max(float(velocity_t_star(v0, vf, a_max, a_min)), t_f) > RUCKIG_RANGE:
                r.note("Outside the accepted range (a duration above 7e3 s); not compared", i, "")
                continue
            tol, a_tol = RUCKIG_V_TOL, RUCKIG_A_TOL
        reach = abs(v0 + a * t - vf)
        if kind == "fastest":
            ts = velocity_t_star(v0, vf, a_max, a_min)
            r.check("fastest 1: returns a profile", ok, i, f"code={code} T*={float(ts):.6g}")
            if not ok:
                continue
            # Ruckig reports no acceleration for an empty profile; the spec asks for one within the limits.
            within = a_min <= a <= a_max or t == 0 and code is not None
            r.check("fastest 2: a_min ≤ a ≤ a_max", within, i, f"a={a!r}")
            r.check("fastest 3: 0 ≤ t ≤ T_HI", 0 <= t <= float(T_HI), i, f"t={t!r}")
            r.check("fastest 4: |v0 + a·t − vf| < V_TOL", reach < tol, i, f"error={reach:.3g}")
            if code is None:
                r.check("fastest 8: holds the whole limit, |a·t − (vf − v0)| ≤ 3·2⁻⁵³ |vf − v0| + 2⁻¹⁰⁰",
                        a == (a_min if vf < v0 else a_max) and carries(v0, vf, a, t), i, f"a={a!r} t={t!r}")
            right_way = (vf > v0 and a > 0) or (vf < v0 and a < 0) or (vf == v0 and t == 0)
            if code is not None and not right_way and t == 0 and abs(vf - v0) < tol:
                r.note("Ruckig returns an empty profile when |vf − v0| is below its precision", i,
                       f"vf − v0 = {vf - v0:.3g}")
                continue
            r.check("fastest 5: moves the right way", right_way, i, f"a={a!r} t={t!r}")
            if ts > 0:
                rel = max(abs(Q(t) - ts) - ETA, 0) / ts
                ulps = float(rel) / ULP
                if ulps > worst_opt[0]:
                    worst_opt = (ulps, i)
                r.check(f"fastest 7: |t − T*| ≤ {OPT_ULPS} ulp · T* + η", rel <= OPT_ULPS * ULP, i, f"{ulps:.2f} ulp")
            else:
                r.check(f"fastest 7: |t − T*| ≤ {OPT_ULPS} ulp · T* + η", t == 0, i, f"t={t!r} T*=0")
        else:
            need = (Q(vf) - Q(v0)) / Q(t_f)
            lo = Q(a_min) - Q(a_tol) * abs(Q(a_min))
            hi = Q(a_max) + Q(a_tol) * abs(Q(a_max))
            feasible = Q(a_min) <= need <= Q(a_max)
            infeasible = need < lo or need > hi
            if feasible:
                r.check("with_duration 5: succeeds when a profile exists", ok, i, f"code={code} need a={float(need):.6g}")
            elif infeasible:
                if ok:
                    r.check("with_duration 5: fails when no profile exists", False, i, f"a={a!r}")
                elif code is not None and code >= 0:
                    r.note("Ruckig returns a longer profile when t_f is too short (t_f is a minimum)", i,
                           f"t_f={t_f:.6g} returned t={t:.6g}")
                else:
                    r.check("with_duration 5: fails when no profile exists", True, i, "")
            if ok:
                r.check("with_duration 2: t = t_f", t == t_f or code is not None and abs(t - t_f) <= 1e-12 * t_f,
                        i, f"t={t!r} t_f={t_f!r}")
                r.check("with_duration 3: limits within A_TOL (relative)", lo <= Q(a) <= hi, i, f"a={a!r}")
                reach_f = abs(v0 + a * t_f - vf)
                r.check("with_duration 4: |v0 + a·t_f − vf| < V_TOL", reach_f < tol, i, f"error={reach_f:.3g}")
                if code is None:
                    r.check("with_duration 7: a is (vf − v0)/t_f rounded, and carries the change",
                            a == (vf - v0)/t_f and carries(v0, vf, a, t), i, f"a={a!r} t={t!r}")
            fastest = fastest_t.get((v0, vf, a_max, a_min))
            if fastest is None:
                fastest = float(velocity_t_star(v0, vf, a_max, a_min))
            if t_f >= fastest:
                r.check("with_duration 6: succeeds when t_f ≥ fastest", ok, i, f"code={code}")
    return r, worst_opt


def velocity_markdown(name, r, worst_opt, n_cases):
    lines = [f"# {name} against spec/velocity-1dof.md", "", f"{n_cases} cases.", "",
             "| Guarantee | Checked | Failed |", "|---|---:|---:|"]
    for item in sorted(r.checked):
        lines.append(f"| {item} | {r.checked[item]} | {len(r.failed[item])} |")
    lines += ["", f"Worst distance from the exact optimal time: {worst_opt[0]:.2f} ulp (case {worst_opt[1]}).", ""]
    for item, fails in sorted(r.failed.items()):
        if fails:
            lines.append(f"## Failed: {item} ({len(fails)})\n")
            lines += [f"- `{i}` {d}" for i, d in fails[:8]] + [""]
    for item, notes in sorted(r.notes.items()):
        lines.append(f"## Known difference: {item} ({len(notes)})\n")
        lines += [f"- `{i}` {d}" for i, d in notes[:5]] + [""]
    return "\n".join(lines)


def check_velocity_file(cases_path, results_path, ruckig, name="Implementation"):
    cases = read_velocity_cases(cases_path)
    require(bool(cases), f"{cases_path}: no cases")
    report, worst = check_velocity_results(cases, read_velocity_results(results_path, cases, ruckig))
    return report, worst, len(cases), velocity_markdown(name, report, worst, len(cases))


L_HI = WIDE_L_HI
t_star = velocity_t_star
expected_error = velocity_error
markdown = velocity_markdown
read_velocity_results = read_velocity_results
read_results = read_velocity_results


# Rest-to-rest position / jerk-limited velocity oracle (spec/position-1dof.md, spec/jerk-velocity-1dof.md).

def check_duration_oracle(problem, cases_path, results_path, name="Implementation"):
    cases = {}
    for line in open(cases_path):
        if line.startswith("#") or not line.strip():
            continue
        i, _, x1, x2, x3, x4, _ = line.split()
        if problem == "position":
            cases[i] = (float(x1), float(x2), float(x3), float(x1))
        else:
            cases[i] = (abs(float(x2) - float(x1)), float(x3), float(x4), float(x2))
    reach, peak = (("covers D within 1e-8", "peak velocity ≤ v_max") if problem == "position"
                   else ("reaches vf within 1e-8", "peak |acceleration| ≤ a_max"))
    checks = {k: [0, []] for k in ("returns a profile", reach, peak,
                                    f"|T − T*| ≤ {4} ulp · T*")}
    worst, skipped, notes = (0.0, None), 0, []

    def check_item(name_, ok, i, detail):
        checks[name_][0] += 1
        if not ok:
            checks[name_][1].append((i, detail))

    for line in open(results_path):
        i, result, t, v_peak, p_end = line.split()
        D, v_max, a_max, target = cases[i]
        ts = ramp_t_star(D, v_max, a_max)
        if ts > Decimal(RUCKIG_RANGE):
            skipped += 1
            continue
        t, v_peak, p_end = float(t), float(v_peak), float(p_end)
        check_item("returns a profile", int(result) >= 0, i, f"code={result}")
        if int(result) < 0:
            continue
        check_item(reach, abs(p_end - target) < 1e-8, i, f"error={abs(p_end - target):.3g}")
        over = abs(v_peak) - v_max
        if 4 * ULP * v_max < over <= 1e-12:
            notes.append((i, f"peak={v_peak!r}, over the limit by {over:.3g}"))
            over = 0.0
        check_item(peak, over <= 4 * ULP * v_max, i, f"peak={v_peak!r}")
        if ts > 0:
            ulps = float(abs(Decimal(t) - ts) / ts) / ULP
            worst = max(worst, (ulps, i), key=lambda pair: pair[0])
            check_item(f"|T − T*| ≤ {4} ulp · T*", ulps <= 4, i, f"{ulps:.2f} ulp")
    spec = "position-1dof.md" if problem == "position" else "jerk-velocity-1dof.md"
    lines = [f"# {name} against spec/{spec}", "", f"{len(cases)} cases, {skipped} outside "
             "the accepted range (a duration above 7e3 s), not compared.", "",
             "| Guarantee | Checked | Failed |", "|---|---:|---:|"]
    lines += [f"| {k} | {n} | {len(f)} |" for k, (n, f) in checks.items()]
    lines += ["", f"Worst distance from the exact optimal time: {worst[0]:.2f} ulp (case {worst[1]}).", ""]
    for k, (_, f) in checks.items():
        if f:
            lines += [f"## Failed: {k} ({len(f)})", ""] + [f"- `{i}` {d}" for i, d in f[:8]] + [""]
    if notes:
        lines += [f"## Known difference: over the limit, within the 1e-12 comparison tolerance ({len(notes)})", ""]
        lines += [f"- `{i}` {d}" for i, d in notes[:8]] + [""]
    failed = any(f for _, f in checks.values())
    return failed, "\n".join(lines)


# Rest-to-rest jerk-limited position oracle (spec/position-jerk-1dof.md).

def check_position_jerk_oracle(cases_path, results_path):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#"):
            i, _, D, v, a, j, _ = line.split()
            cs[i] = tuple(map(float, (D, v, a, j)))
    n = skipped = fails = 0
    worst = (0.0, None)
    for line in open(results_path):
        i, result, t, v_mid, p_end = line.split()
        D, v, a, j = cs[i]
        ts, vp = jerk_t_star(D, v, a, j)
        if float(ts) > RUCKIG_RANGE:
            skipped += 1
            continue
        n += 1
        ok = int(result) >= 0 and abs(float(p_end) - D) < 1e-8 and abs(float(v_mid)) <= v * (1 + 1e-12)
        ulps = float(abs(Decimal(t) - ts) / ts) / ULP if ts > 0 else 0.0
        if ulps > worst[0]:
            worst = (ulps, i)
        if not ok or ulps > 1e3:
            fails += 1
            if fails <= 10:
                print("differs:", i, result, t, float(ts), f"{ulps:.3g} ulp", "D v a j =", D, v, a, j)
    print(f"{n} rest-to-rest moves under jerk limits ({skipped} beyond the 7e3 s accepted cap), {fails} differ "
          f"from the spec's T* by more than 1e3 ulp or miss the target.")
    print(f"Worst distance from T*: {worst[0]:.3g} ulp (case {worst[1]}).")
    return fails


# Braking oracle (spec/brake-1dof.md), including the envelope optimum comparison.

def check_brake_oracle(cases_path, results_path):
    cs = {}
    for line in open(cases_path):
        if not line.startswith("#"):
            i, _, v0, a0, a_max, j, v_max = line.split()
            cs[i] = tuple(map(float, (v0, a0, a_max, j, v_max)))
            # Ruckig knows no speed limit here, and would stop from a state that has no stop within it.
            require(brake_error(cs[i]) is None, f"{i}: the spec has no stop from this state")
    n = fails = errors = 0
    worst_bound = worst_ours = 0.0
    for line in open(results_path):
        i, result, t, a_end, v_end = line.split()
        v0, a0, a_max, j, v_max = cs[i]
        if int(result) < 0:
            errors += 1
            continue
        t = float(t)
        bound = v_max / a_max + 2 * a_max / j
        ours = brake_construction(v0, a0, a_max, j)
        n += 1
        if t > bound * (1 + 1e-12) or ours > bound * (1 + 1e-12):
            fails += 1
            print("over the bound:", i, t, ours, bound)
        worst_bound = max(worst_bound, t / bound)
        worst_ours = max(worst_ours, ours / t if t > 0 else 1.0)
    print(f"{n} stops checked, {errors} Ruckig errors, {fails} over the proved bound.")
    print(f"Ruckig's optimal stop uses at most {100 * worst_bound:.4f}% of the bound.")
    print(f"The proof's two-phase stop is at most {worst_ours:.3f}x as long as Ruckig's optimal stop.")

    n = bad = 0
    worst = (0.0, None)
    for line in open(results_path):
        i, result, t, _, _ = line.split()
        v0, a0, A, j, v_max = cs[i]
        t = float(t)
        T = stop_t_opt(v0, a0, A, j, v_max / A + 2 * A / j)
        n += 1
        rel = abs(T - t) / max(t, 1e-300) if T is not None else float("inf")
        if rel > worst[0]:
            worst = (rel, i)
        if rel > 1e-8:
            bad += 1
            if bad <= 8:
                print("differs:", i, "ruckig", t, "envelope", T, "state", v0, a0, A, j)
    print(f"{n} stops: the envelope minimum matches Ruckig's optimal stop time in {n - bad}; "
          f"worst relative difference {worst[0]:.2e} ({worst[1]}).")
    return 1 if fails or errors or bad else 0


# Velocity from any state oracle (spec/velocity-state-1dof.md).

def evaluate_velocity_state_oracle(cases_path, results_path, verbose=True):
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
    known_discont, known_collapse, known_cancel = [], [], []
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
        ts = velocity_state_t_star(v0, a0, vf, af, a_max, j_max)
        if float(ts) > RUCKIG_RANGE:
            skipped += 1
            continue
        n += 1
        t_f, a_f, v_f = float(t), float(a_end), float(v_end)
        end_ok = int(result) >= 0 and abs(v_f - vf) < 1e-8 and abs(a_f - af) < 1e-8
        tmin = abs(daf_d - da0_d) / dj_d
        ddv_q = abs(dv_residual_q(v0, a0, vf, af, j_max))
        ddv_tol = Q(1, 10 ** 12) * (1 + abs(Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j_max)))
        near_direct_discont = (
            ddv_q <= ddv_tol and ts > tmin + Decimal("1e-6")
            and abs(Decimal(t) - tmin) <= Decimal("1e-12") * (Decimal(1) + tmin)
        )
        if end_ok and near_direct_discont:
            known_discont.append((i, float(ts), t_f, float(ddv_q)))
            continue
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
        if end_ok and raw_ulps > 10.0 and scaled_ulps <= 4.0:
            known_cancel.append((i, raw_ulps, scaled_ulps, float(ts), t_f))
            continue
        t_ok = (scaled_ulps <= 4.0) if ts > 0 else Decimal(t).is_zero()
        if not (end_ok and t_ok):
            fails += 1
            if verbose and fails <= 15:
                print(f"differs: {i} res={result} ruckig={t_f!r} T*={float(ts)!r} "
                      f"raw={raw_ulps:.3g} ulp scaled={scaled_ulps:.3g} ulp "
                      f"a_end={a_f!r} (af={af!r}) v_end={v_f!r} (vf={vf!r})")
    missing = [i for i in cs if i not in seen]
    for i in missing:
        fails += 1
        if verbose and fails <= 15:
            print(f"missing result: {i}")
    if verbose:
        print(f"{n} vstate cases checked against Ruckig ({skipped} beyond {RUCKIG_RANGE} s, "
              f"{len(missing)} missing), {fails} unexpected failures.")
        print(f"Worst scaled error |T - T*| / (T* + (|a0|+|af|)/j): "
              f"{worst_scaled[0]:.2f} ulp (case {worst_scaled[1]}).")
        print(f"Worst raw relative error on random cases: {worst_rand_raw[0]:.2f} ulp (case {worst_rand_raw[1]}); "
              f"overall (excl. discontinuity/collapse): {worst_raw[0]:.3g} ulp (case {worst_raw[1]}).")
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


# Position from any state oracle (spec/position-state-1dof.md).

def check_position_state_oracle(cases_path, results_path):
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
        ts, shape = position_state_t_star_with_shape(D, v0, vf, v_max, a_max)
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
        ok_end = (abs(float(p_end) - D) <= 1e-8 * max(1.0, abs(D))
                  and abs(float(v_end) - vf) <= 1e-8 * max(1.0, v_max))
        if not math.isfinite(t_f):
            ulps = float("nan")
        elif ts == 0:
            ulps = 0.0 if t_f == 0.0 else float("inf")
        else:
            ulps = float(abs(t_dec - ts) / ts) / ULP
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
                t_long = (abs(Decimal(v0) + Decimal(vf)) + 2 * min(abs(Decimal(v0)), abs(Decimal(vf)))) / Decimal(a_max)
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
                print(f"differs: {i} [{shape}] res={result} ruckig={t} spec={float(ts):.17g} "
                      f"({ulps:.3g} ulp) D={D} v0={v0} vf={vf} v_max={v_max} a_max={a_max} "
                      f"p_end={p_end} v_end={v_end}")
    print(f"{n} position-state cases checked ({outside_band} outside D ≈ D_ramp band, "
          f"{skipped} beyond the 7e3 s accepted cap), {fails} unexpected diffs.")
    print("Shapes:", dict(sorted(shapes.items())))
    if known:
        print("Known differences at D ≈ D_ramp:", dict(sorted(known.items())))
    print(f"Worst distance from T* (excluding known D ≈ D_ramp differences): {worst[0]:.3g} ulp (case {worst[1]}).")
    if n == 0:
        print("no cases checked.")
    if cs:
        print(f"{len(cs)} cases have no result.")
    return fails, len(cs), n


def check_position_state_feasible(cases_path, results_path):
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
        ts = position_state_t_star(D, v0, vf, v_max, a_max)
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        md_d = Decimal(md)
        expected = max(ts, md_d)
        if blk is not None and blk[0] < expected < blk[1]:
            expected = blk[1]
        n += 1
        t_dec = Decimal(t)
        rel = (float(abs(t_dec - expected) / max(expected, Decimal("1e-30")))
               if t_dec.is_finite() else float("nan"))
        if math.isfinite(rel):
            worst = max(worst, rel)
        ok_end = (abs(float(p_end) - D) <= 1e-8 * max(1.0, abs(D))
                  and abs(float(v_end) - vf) <= 1e-8 * max(1.0, v_max))
        if int(result) < 0 or not ok_end or not rel <= 1e-10:
            fails += 1
            if fails <= 10:
                print(f"feas differs: {i} res={result} ruckig={t} expected={float(expected):.17g} "
                      f"rel={rel:.2e} p_end={p_end} v_end={v_end}")
    print(f"{n} prescribed-duration cases checked against blocked-interval formula, {fails} differ (worst rel {worst:.2e}).")
    if n == 0:
        print("no cases checked.")
    if cs:
        print(f"{len(cs)} cases have no result.")
    return fails, len(cs), n


# ---------------------------------------------------------------------------
# Moving-state and general oracle comparisons (input iterables for tests)
# ---------------------------------------------------------------------------

def parse_rows(lines):
    out = {}
    for line in lines:
        if not line.strip() or line.startswith("#"):
            continue
        key, *fields = line.split()
        if key in out:
            raise ValueError(f"duplicate id: {key}")
        out[key] = fields
    return out


def verify_pjstate_reference(tag, args, check_bounds):
    d, v0, vf, v, a, j = args
    t = position_jerk_state_t_star(*args)
    assert t == position_jerk_state_t_star(-d, -v0, -vf, v, a, j), (tag, args, "mirror")
    assert t == position_jerk_state_t_star(d, vf, v0, v, a, j), (tag, args, "time reversal")
    if v0 == vf == 0:
        expected, _ = jerk_t_star(abs(d), v, a, j)
        assert abs(t - expected) < Decimal("1e-30"), (tag, args, t, expected)
    if check_bounds:
        lower, upper = position_jerk_state_displacement_bounds(t, v0, vf, v, a, j)
        assert min(abs(Decimal(d) - lower), abs(Decimal(d) - upper)) < Decimal("1e-30")
        for factor in (Decimal("0.5"), Decimal("0.999999")):
            shorter = position_jerk_state_displacement_bounds(t * factor, v0, vf, v, a, j)
            assert t == 0 or shorter is None or not shorter[0] <= Decimal(d) <= shorter[1], (tag, args)
    return t


def compare_position_jerk_state_ruckig(case_lines, result_lines, verbose=True):
    cases = parse_rows(case_lines)
    results = parse_rows(result_lines) if result_lines is not None else None
    if not cases:
        raise ValueError("empty case file")
    if results is not None and cases.keys() != results.keys():
        raise ValueError(f"missing or unknown result ids: {sorted(cases.keys() ^ results.keys())[:10]}")
    fails = known = 0
    worst = worst_other = (Decimal(0), "")
    for i, (key, (kind, *values)) in enumerate(cases.items()):
        args = tuple(map(float, values))
        d, v0, vf, v, a, j = args
        if (kind != "pjstate" or not all(map(math.isfinite, args)) or min(v, a, j) <= 0
                or max(abs(v0), abs(vf)) > v):
            raise ValueError(f"invalid pjstate case: {key}")
        t = verify_pjstate_reference(key, args, i < 160)
        if results is None:
            continue
        code, duration, v_mid, p_end = results[key]
        actual = Decimal(float(duration))
        ok = (int(code) in (0, 1) and actual.is_finite() and actual >= 0
              and abs(float(v_mid)) <= v * (1 + 1e-12) and abs(float(p_end) - d) < 1e-8)
        relative = abs(actual - t) / t if t and actual.is_finite() else Decimal("Infinity")
        if t:
            worst = max(worst, (relative, key))
        if ok and args in PJSTATE_KNOWN:
            time, mid = PJSTATE_KNOWN[args]
            if math.isclose(float(actual), time, rel_tol=1e-14) and math.isclose(float(v_mid), mid, rel_tol=1e-14):
                known += 1
                if verbose:
                    print(f"Known difference: {key} Ruckig={duration}, T*={t:.17g}.")
                continue
        if t:
            worst_other = max(worst_other, (relative, key))
        if ok and (relative <= REL_TOL if t else actual == 0):
            continue
        fails += 1
        if verbose and fails <= 15:
            print(f"differs: {key} {results[key]} T*={t:.17g} inputs={args}")
    if verbose:
        print(f"{len(cases)} pjstate cases passed the Decimal reference checks.")
        if results is not None:
            print(f"Ruckig: {known} known differences, {fails} unexpected failures.")
            if worst[1]:
                print(f"Worst relative error for T* > 0: {worst[0]:.6g} ({worst[1]}).")
            if worst_other[1] and worst_other != worst:
                print(f"Excluding known differences: {worst_other[0]:.6g} ({worst_other[1]}).")
    return fails


def compare_position_jerk_general_ruckig(case_lines, results, verbose=True):
    inputs, outputs = parse_rows(case_lines), parse_rows(results)
    if not inputs or inputs.keys() != outputs.keys():
        raise ValueError("empty cases or mismatched result ids")
    worst = (Decimal(0), "")
    known = failures = 0
    for i, (key, (kind, *fields)) in enumerate(inputs.items()):
        if kind != "pjgeneral":
            raise ValueError(f"wrong kind: {key}")
        args = tuple(map(float, fields))
        d, v0, a0, vf, af, v, a, j = args
        t = pjgeneral_t_star(*args)
        if i < 150:
            for other in (pjgeneral_t_star(-d, -v0, -a0, -vf, -af, v, a, j),
                          pjgeneral_t_star(d, vf, -af, v0, -a0, v, a, j)):
                assert abs(t - other) < Decimal("1e-27"), (key, t, other)
        code, duration, mid, end = outputs[key]
        actual = Decimal(float(duration))
        ok = (int(code) in (0, 1) and actual.is_finite() and actual >= 0
              and abs(float(mid)) <= v*(1+1e-12) and abs(float(end)-d) < 1e-8)
        if t < 0:
            raise ValueError(f"negative reference duration: {key}")
        error = abs(actual - t) / t if t and actual.is_finite() else Decimal("Infinity")
        if t:
            worst = max(worst, (error, key))
        if ok and (error <= REL_TOL if t else actual == 0):
            continue
        if (ok and args == (0, 0, 1, 0, 1, 1, 1, 1) and t == 0
                and actual == 4 and float(mid) == 0 and float(end) == 0):
            known += 1
            if verbose:
                print(f"Known difference: {key} Ruckig={duration}, T*=0.")
            continue
        failures += 1
        if verbose and failures <= 15:
            print(f"differs: {key} {outputs[key]} T*={t:.17g} inputs={args}")
    if verbose:
        print(f"{len(inputs)} cases, {known} known differences, {failures} unexpected differences.")
        print(f"Worst relative error for T* > 0: {worst[0]:.6g} ({worst[1]}).")
    return failures


def _parse_sync_cases(lines):
    cases = {}
    for key, fields in parse_rows(lines).items():
        if len(fields) < 2 or fields[0] != "sync":
            raise ValueError(f"wrong kind: {key}")
        n = int(fields[1])
        values = tuple(map(float, fields[2:]))
        if n < 1 or len(values) != 8 * n:
            raise ValueError(f"bad axis count: {key}")
        cases[key] = [values[i:i + 8] for i in range(0, len(values), 8)]
    return cases


def compare_sync_ruckig(case_lines, result_lines, verbose=True):
    inputs = _parse_sync_cases(case_lines)
    outputs = parse_rows(result_lines)
    if not inputs or inputs.keys() != outputs.keys():
        raise ValueError("empty cases or mismatched result ids")
    worst = (Decimal(0), "")
    known = failures = beyond = 0
    largest_excess = (0.0, "")
    for key, axes in inputs.items():
        t, t_max = t_sync(axes)
        if t > t_max + 1e-9:
            beyond += 1
            largest_excess = max(largest_excess, (t - t_max, key))
        fields = outputs[key]
        if len(fields) != 2 + 3 * len(axes):
            failures += 1
            if verbose and failures <= 15:
                print(f"differs: {key} malformed result {fields}")
            continue
        code, duration = fields[0], Decimal(float(fields[1]))
        ends = tuple(map(float, fields[2:]))
        ok = (int(code) in (0, 1) and duration.is_finite() and duration >= 0 and all(
            abs(p - axis[0]) < 1e-8 and abs(v - axis[3]) < 1e-8 and abs(a - axis[4]) < 1e-8
            for (p, v, a), axis in zip(zip(ends[::3], ends[1::3], ends[2::3]), axes)))
        error = (abs(duration - Decimal(str(t))) / Decimal(str(t))
                 if t and duration.is_finite() else Decimal("Infinity"))
        if t:
            worst = max(worst, (error, key))
        if ok and (error <= REL_TOL if t else duration == 0):
            continue
        if (ok and t == 0 and duration == 4
                and any(axis == SYNC_KNOWN_AXIS for axis in axes)
                and all(axis[0] == 0 and axis[1] == axis[3] and axis[2] == axis[4]
                        for axis in axes)):
            known += 1
            if verbose:
                print(f"Known difference: {key} Ruckig={fields[1]}, T_sync=0.")
            continue
        failures += 1
        if verbose and failures <= 15:
            print(f"differs: {key} {outputs[key]} T_sync={t:.17g} max T*={t_max:.17g} axes={axes}")
    if verbose:
        print(f"{len(inputs)} cases, {known} known differences, {failures} unexpected differences.")
        print(f"{beyond} cases with T_sync > max T* "
              f"(largest excess {largest_excess[0]:.6g} s, {largest_excess[1]}).")
        print(f"Worst relative error for T_sync > 0: {worst[0]:.6g} ({worst[1]}).")
    return failures


# ---------------------------------------------------------------------------
# Optimality ulp comparisons
# ---------------------------------------------------------------------------

def compare_velocity_state_optimality(source, profiles, oracle):
    cases = read_cases(source, "velocity_state")
    with localcontext() as ctx:
        ctx.prec = 100
        opt = {i: velocity_state_t_star(*map(float, case)) for i, case in cases.items()}
        for name, path in (("velocity_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                if i in errors or (status != "ok" if name == "velocity_state" else int(status) < 0):
                    raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                durations = fields[:3] if name == "velocity_state" else fields[:1]
                time = sum(Decimal(float(x)) for x in durations)
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i])))
            if errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")


def compare_position_state_optimality(source, profiles, oracle):
    cases = read_cases(source, "position_state")
    with localcontext() as ctx:
        ctx.prec = 100
        opt = {i: position_state_t_star(*map(float, case)) for i, case in cases.items()}
        for name, path in (("position_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                if i in errors or (status != "ok" if name == "position_state" else int(status) < 0):
                    if name == "position_state":
                        raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                    continue
                durations = fields[:3] if name == "position_state" else fields[:1]
                time = sum(Decimal(float(x)) for x in durations)
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i]))) if opt[i] else abs(time - opt[i])
            if name == "position_state" and errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")


def compare_position_jerk_state_optimality(source, profiles, oracle):
    cases = read_cases(source, "position_jerk_state")
    with localcontext() as ctx:
        ctx.prec = 80
        opt = {i: position_jerk_state_t_star_dec(*map(float, case)) for i, case in cases.items()}
        for name, path in (("position_jerk_state", profiles), ("Ruckig", oracle)):
            errors = {}
            for _, (i, status, *fields) in rows(path):
                ours = name == "position_jerk_state"
                if i in errors or (status != "ok" if ours else int(status) < 0):
                    raise ValueError(f"{name} duplicate or unsuccessful result {i}")
                if ours:
                    r1, h1, c, r2, h2 = (Decimal(float(x)) for x in fields[:5])
                    time = 2*r1 + h1 + c + 2*r2 + h2
                else:
                    time = Decimal(float(fields[0]))
                errors[i] = abs(time - opt[i]) / Decimal(math.ulp(float(opt[i])))
            if errors.keys() != opt.keys():
                raise ValueError(f"{name} incomplete results")
            worst = max(errors, key=errors.get)
            print(f"{name} worst of {len(errors)}: {errors[worst]:.8g} ulp at {worst}")
            rest = [i for i, case in cases.items() if tuple(map(float, case)) not in PJSTATE_KNOWN]
            if not rest:
                continue
            worst = max(rest, key=errors.get)
            print(f"{name} worst outside the {len(errors) - len(rest)} known differences:"
                  f" {errors[worst]:.8g} ulp at {worst}")


def compare_position_jerk_general_optimality(source, profiles, oracle):
    """Worst duration errors against the enclosures, as upper bounds in ulps of T*."""
    cases = read_cases(source, "position_jerk_general")
    opt = {i: pjgeneral_bounds(tuple(map(Q, case))) for i, case in cases.items()}
    for name, path in (("position_jerk_general", profiles), ("Ruckig", oracle)):
        errors = {}
        for _, (i, status, *fields) in rows(path):
            if i in errors or (status != "ok" if name != "Ruckig" else int(status) < 0):
                raise ValueError(f"{name} duplicate or unsuccessful result {i}")
            if name == "Ruckig":
                time = Q(float(fields[0]))
            else:
                time = pjgeneral_replay(cases[i], tuple(map(float, fields)))[0]
            lo, hi = opt[i]
            spacing = math.ulp(float(lo))
            if spacing != math.ulp(float(hi)):
                raise ValueError(f"{i} unresolved binade")
            error = max(abs(time-lo), abs(time-hi))/Q(spacing)
            errors[i] = Decimal(error.numerator)/error.denominator
            if not hi:
                print(f"{name} {i} T* = 0, T = {time}, {errors[i]:.9g} ulp")
        if errors.keys() != opt.keys():
            raise ValueError(f"{name} incomplete results")
        worst = max((i for i in opt if opt[i][1]), key=errors.get)
        print(f"{name} worst upper bound for T* > 0: {errors[worst]:.9g} ulp at {worst}")


# ---------------------------------------------------------------------------
# Reference-math self-tests (lazy import of cases to avoid an import cycle)
# ---------------------------------------------------------------------------

def verify_velocity_state_case(tag, v0, a0, vf, af, a_max, j_max):
    dv0_d, da0_d, dvf_d, daf_d, da_d, dj_d = map(Decimal, (v0, a0, vf, af, a_max, j_max))
    dv = dvf_d - dv0_d
    ts = velocity_state_t_star(v0, a0, vf, af, a_max, j_max)
    tmin = abs(daf_d - da0_d) / dj_d
    tol = Decimal("1e-35") * (Decimal(1) + abs(dv) + da_d * ts + ts)
    assert ts >= tmin - tol, f"{tag}: T*={ts} < T_min={tmin}"
    ts_mir = velocity_state_t_star(-v0, -a0, -vf, -af, a_max, j_max)
    assert abs(ts - ts_mir) <= tol, f"{tag}: mirror mismatch {ts} vs {ts_mir}"
    ts_rev = velocity_state_t_star(-vf, af, -v0, a0, a_max, j_max)
    assert abs(ts - ts_rev) <= tol, f"{tag}: time-reversal mismatch {ts} vs {ts_rev}"
    if v0 == vf and a0 == 0.0 and af == 0.0:
        assert ts == 0, f"{tag}: expected T*=0, got {ts}"
    if vf == 0.0 and af == 0.0:
        tb = brake_closed_form_dec(v0, a0, a_max, j_max)
        assert abs(ts - tb) <= tol, f"{tag}: brake mismatch T*={ts} vs brake={tb}"
    if a0 == 0.0 and af == 0.0:
        tj = scurve_t_star_dec(dv, da_d, dj_d)
        assert abs(ts - tj) <= tol, f"{tag}: scurve mismatch T*={ts} vs Jerk1D={tj}"
    ig = integral_G_dec(da0_d, daf_d, da_d, dj_d, ts)
    ih = integral_H_dec(da0_d, daf_d, da_d, dj_d, ts)
    assert ih - tol <= dv <= ig + tol, f"{tag}: dv={dv} not in [{ih}, {ig}] at T*={ts}"
    assert min(abs(dv - ig), abs(dv - ih)) <= tol, f"{tag}: neither envelope matches dv={dv} ({ih}, {ig})"
    if ts > tmin + tol:
        assert direct_branch(v0, a0, vf, af, j_max) != 0, f"{tag}: T*={ts} > T_min={tmin} at direct ramp"
        for frac in (Decimal("0.25"), Decimal("0.5"), Decimal("0.999999")):
            t_short = tmin + frac * (ts - tmin)
            ig_s = integral_G_dec(da0_d, daf_d, da_d, dj_d, t_short)
            ih_s = integral_H_dec(da0_d, daf_d, da_d, dj_d, t_short)
            assert dv < ih_s or dv > ig_s, (
                f"{tag}: shorter T={t_short} < T*={ts} was feasible (dv={dv}, [{ih_s}, {ig_s}])"
            )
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


def selftest_velocity_state():
    assert velocity_state_t_star(0.0, -2.0, 0.0, -2.0, 10.0, 1.0) == 0
    assert velocity_state_t_star(0.0, -2.0, 1e-6, -2.0, 10.0, 1.0) > Decimal("8")
    assert velocity_state_t_star(0.0, -2.0, -1e-6, -2.0, 10.0, 1.0) < Decimal("1e-5")
    assert velocity_state_t_star(0.0, -2.0, -1.5, -1.0, 10.0, 1.0) == 1
    assert velocity_state_t_star(0.0, -2.0, -1.499999, -1.0, 10.0, 1.0) > Decimal("5")
    assert velocity_state_t_star(0, 1, Decimal("-0.01"), 1, 1, 1) == Decimal("4.01")
    assert velocity_state_t_star(2.0 ** -200, 2.0, 1.5, 1.0, 10.0, 1.0) >= Decimal("5")
    with tempfile.TemporaryDirectory() as tmp:
        c_empty, c_two = os.path.join(tmp, "empty_cases.txt"), os.path.join(tmp, "two_cases.txt")
        r_empty, r_ok = os.path.join(tmp, "empty_res.txt"), os.path.join(tmp, "ok_res.txt")
        r_trunc, r_dup = os.path.join(tmp, "trunc_res.txt"), os.path.join(tmp, "dup_res.txt")
        r_unk, r_nonzero = os.path.join(tmp, "unk_res.txt"), os.path.join(tmp, "nonzero_res.txt")
        open(c_empty, "w").write("# empty\n")
        open(c_two, "w").write("c1 vstate 0.0 0.0 0.0 0.0 1.0 1.0\n"
                               "c2 vstate 0.0 0.0 10000.0 0.0 1.0 1.0\n")
        open(r_empty, "w").write("")
        open(r_ok, "w").write("c1 0 0 0 0\nc2 0 10001 0 10000\n")
        open(r_trunc, "w").write("c1 0 0 0 0\n")
        open(r_dup, "w").write("c1 0 0 0 0\nc1 0 0 0 0\nc2 0 10001 0 10000\n")
        open(r_unk, "w").write("c1 0 0 0 0\nc2 0 10001 0 10000\nc9 0 0 0 0\n")
        open(r_nonzero, "w").write("c1 0 5e-13 0 0\nc2 0 10001 0 10000\n")
        assert evaluate_velocity_state_oracle(c_empty, r_empty, verbose=False) > 0
        assert evaluate_velocity_state_oracle(c_two, r_empty, verbose=False) == 2
        assert evaluate_velocity_state_oracle(c_two, r_trunc, verbose=False) == 1
        assert evaluate_velocity_state_oracle(c_two, r_dup, verbose=False) == 1
        assert evaluate_velocity_state_oracle(c_two, r_unk, verbose=False) == 1
        assert evaluate_velocity_state_oracle(c_two, r_nonzero, verbose=False) == 1
        assert evaluate_velocity_state_oracle(c_two, r_ok, verbose=False) == 0
    import cases
    cs = cases.velocity_state_cases()
    for tag, v0, a0, vf, af, a_max, j_max in cs:
        verify_velocity_state_case(tag, v0, a0, vf, af, a_max, j_max)
    print(f"All {len(cs)} vstate cases passed exact Decimal envelope, profile, optimality, and symmetry checks.")


def selftest_position_state():
    with localcontext() as ctx:
        ctx.prec = 80
        _selftest_position_state()


def _selftest_position_state():
    for v_max in (0.5, 1.0, 5.0):
        for a_max in (0.5, 1.0, 4.0):
            dv, da = Decimal(v_max), Decimal(a_max)
            for D in (0.0, 1e-6, 0.5 * v_max**2 / a_max, v_max**2 / a_max, 3.0 * v_max**2 / a_max):
                dD = Decimal(D)
                p1d = 2 * (dD / da).sqrt() if dD <= dv * dv / da else dD / dv + dv / da
                assert abs(position_state_t_star(D, 0, 0, v_max, a_max) - p1d) < Decimal("1e-60"), (D, v_max, a_max)
                assert abs(position_state_t_star(-D, 0, 0, v_max, a_max) - p1d) < Decimal("1e-60"), (-D, v_max, a_max)
    for v0 in (-2.0, -0.5, 0.0, 0.5, 2.0):
        ts = position_state_t_star(0.0, v0, v0, 2.0, 1.0)
        assert ts == 0, (v0, ts)
        blk = blocked_interval(0.0, v0, v0, 2.0, 1.0)
        if v0 == 0.0:
            assert blk is None
        else:
            assert blk == (Decimal(0), Decimal(4) * abs(Decimal(v0)))
            assert not is_feasible(0.0, v0, v0, 2.0, 1.0, blk[1] / 2)
            assert is_feasible(0.0, v0, v0, 2.0, 1.0, blk[1])
    assert abs(position_state_t_star(0.0, 1.0, 0.0, 2.0, 1.0) - (1 + Decimal(2).sqrt())) < Decimal("1e-60")
    d_tiny = Decimal("1e-100")
    ts_pos = position_state_t_star(d_tiny, 0.5, 0.5, 1.0, 1.0)
    ts_neg = position_state_t_star(-d_tiny, -0.5, -0.5, 1.0, 1.0)
    assert abs(ts_pos / (2 * d_tiny) - 1) < Decimal("1e-60"), ts_pos
    assert abs(ts_neg / (2 * d_tiny) - 1) < Decimal("1e-60"), ts_neg
    import cases
    cases_list = cases.position_state_cases()
    shapes = Counter()
    blk_count = 0
    for D, v0, vf, v_max, a_max in cases_list:
        ts, shape = position_state_t_star_with_shape(D, v0, vf, v_max, a_max)
        shapes[shape] += 1
        t_min = abs(Decimal(vf) - Decimal(v0)) / Decimal(a_max)
        assert ts >= t_min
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
        if ts > t_min:
            assert not is_feasible(D, v0, vf, v_max, a_max, (t_min + ts) / 2)
            assert not is_feasible(D, v0, vf, v_max, a_max, ts - (ts - t_min) * Decimal("1e-12"))
        ts_neg = position_state_t_star(-D, -v0, -vf, v_max, a_max)
        assert abs(ts_neg - ts) <= Decimal("1e-55") * (Decimal(1) + ts)
        ts_rev = position_state_t_star(D, vf, v0, v_max, a_max)
        assert abs(ts_rev - ts) <= Decimal("1e-55") * (Decimal(1) + ts)
        blk = blocked_interval(D, v0, vf, v_max, a_max)
        if blk is None:
            for mult in (Decimal("1.01"), Decimal("1.5"), Decimal("3.0")):
                assert is_feasible(D, v0, vf, v_max, a_max, ts + mult * (Decimal(1) + ts))
        else:
            blk_count += 1
            t1, t2 = blk
            assert ts <= t1 < t2
            if t1 > ts:
                assert is_feasible(D, v0, vf, v_max, a_max, (ts + t1) / 2)
            assert not is_feasible(D, v0, vf, v_max, a_max, (t1 + t2) / 2)
            assert is_feasible(D, v0, vf, v_max, a_max, t2 + Decimal("1e-40") * (Decimal(1) + t2))
            assert is_feasible(D, v0, vf, v_max, a_max, t2 + Decimal(1))
    print(f"Self-test passed on {len(cases_list)} cases "
          f"({blk_count} with a blocked duration interval); shapes: {dict(sorted(shapes.items()))}.")


def test_pjstate_checker():
    case = "x pjstate 0 1 1 1 2 1"
    good = "x 0 0 1 0"
    assert compare_position_jerk_state_ruckig([case], [good], verbose=False) == 0
    for bad in ("x 0 1e-13 1 0", "x -1 0 1 0", "x 0 nan 1 0", "x 0 0 2 0", "x 0 0 1 1",
                "x 0 5.65685424949238 1 0", "x -1 5.65685424949238 -1 0"):
        assert compare_position_jerk_state_ruckig([case], [bad], verbose=False) == 1, bad
    assert compare_position_jerk_state_ruckig(["x pjstate 0.5 1 1 1 2 1"], ["x 0 0.500000000001 1 0.5"], verbose=False) == 1
    for cases_, results_ in (([], []), ([case], []), ([case, case], [good]),
                             ([case], [good, good]), ([case], [good, "y 0 0 0 0"])):
        try:
            compare_position_jerk_state_ruckig(cases_, results_, verbose=False)
        except ValueError:
            continue
        raise AssertionError((cases_, results_))


def selftest_position_jerk_state():
    test_pjstate_checker()
    for tag, args, expected in PJSTATE_EXAMPLES:
        if expected is not None:
            actual = position_jerk_state_t_star(*args)
            assert abs(actual - expected) < Decimal("1e-30"), (tag, actual, expected)
    args = (1, 1, 2, 2, 1)
    d = Decimal("1.75")
    assert position_jerk_state_t_star(d, *args) < 2
    for duration, feasible in ((1, False), (2, True), (4, False), (6, True)):
        lower, upper = position_jerk_state_displacement_bounds(duration, *args)
        tol = Decimal("1e-30")
        assert (lower - tol <= d <= upper + tol) == feasible, (duration, lower, upper)
    assert position_jerk_state_t_star(math.nextafter(3.0, 0), 1, 2, 3, 1, 1) > 5
    assert Decimal(2) <= position_jerk_state_t_star(math.nextafter(3.0, math.inf), 1, 2, 3, 1, 1) < Decimal("2.001")
    assert position_jerk_state_t_star(2 / 3, 0.5, 1.5, 3, 3, 9) > Decimal("0.8")
    assert position_jerk_state_t_star(Decimal("0.66666666666666666666666666666666666666666666666666666666"),
                                      0.5, 1.5, 3, 3, 9) > Decimal("0.8")
    limit = Decimal(5).sqrt()
    durations = [position_jerk_state_t_star(1, 0.5, -0.5, 4, 1, j) for j in (10, 100, 1000, 10000)]
    assert all(x > y for x, y in zip(durations, durations[1:] + [limit]))
    assert durations[-1] - limit < Decimal("0.001")
    durations = [position_jerk_state_t_star(1.5, 1, 2, 3, 1, j) for j in (10, 100, 1000, 10000)]
    assert all(x > y for x, y in zip(durations, durations[1:] + [Decimal(5)]))
    assert durations[-1] - 5 < Decimal("0.001")


def selftest_position_jerk_general():
    scale = Decimal("1e16")
    large, = roots([1, 0, -2*scale**2], scale, 2*scale)
    assert abs(large / scale - Decimal(2).sqrt()) < PJGENERAL_EPS
    assert list(roots([1, -2, 1], Decimal(0), Decimal(2))) == [1]
    case = ["x pjgeneral 0 0 1 0 1 1 1 1"]
    assert compare_position_jerk_general_ruckig(case, ["x 0 4 0 0"], verbose=False) == 0
    for bad in ("x 0 3 0 0", "x 0 4 1 0", "x -1 4 0 0", "x 0 4 0 1", "x 0 nan 0 0"):
        assert compare_position_jerk_general_ruckig(case, [bad], verbose=False) == 1, bad
    for tag, args, expected in PJGENERAL_EXAMPLES:
        actual = pjgeneral_t_star(*args)
        assert abs(actual - expected) < Decimal("1e-28"), (tag, actual, expected)
    for tag, args, expected in (
        ("no_hold", (0.25, 0.03125, 0.25, 0.03125, 0.25), 2),
        ("negative_z", (0.875, 0.5, 1, 1.25, 1), 1),
        ("left_hold", (6.625, 0.5, 1, 2.25, 1), 4),
        ("right_hold", (6.625, 2.25, -1, 0.5, -1), 4),
        ("two_holds", (6, 0.5, 1, 0.5, 1), 6),
    ):
        times = upper_times(*map(Decimal, (*args, 4, 1)))
        assert any(abs(t - expected) < Decimal("1e-28") for t in times), tag
        assert abs(pjgeneral_t_star(*args, 4, 1, 1) - expected) < Decimal("1e-28"), tag
    assert pjgeneral_t_star(0.001, 0, 1, 0, 1, 1, 1, 1) >= 4
    import cases
    for tag, args in cases.position_jerk_state_cases(0):
        d, v0, vf, v, a, j = args
        assert pjgeneral_t_star(d, v0, 0, vf, 0, v, a, j) == position_jerk_state_t_star(*args), tag
    for tag, args, _ in PJSTATE_EXAMPLES:
        d, v0, vf, v, a, j = map(Decimal, args)
        t = min(t for s in (j, -j) for t in upper_times(
            s*d*j, s*v0, Decimal(0), s*vf, Decimal(0), v*j, a)) / j
        assert abs(t - position_jerk_state_t_star(*args)) < Decimal("1e-28"), (tag, t)
    for args in ((1, 1, 1, 0, 0, 1, 1, 1), (1, 0, 0, 1, -1, 1, 1, 1)):
        try:
            pjgeneral_t_star(*args)
        except ValueError:
            continue
        raise AssertionError(args)


def selftest_sync():
    assert sync_feasible(0, SYNC_BLOCKED_AXIS) and sync_feasible(4, SYNC_BLOCKED_AXIS)
    assert not any(sync_feasible(t, SYNC_BLOCKED_AXIS) for t in (1, 2, 3))
    t, t_max = t_sync([SYNC_REST_AXIS, (0.25, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0)])
    assert t == t_max == float(axis_t_star(SYNC_REST_AXIS)), (t, t_max)
    t, t_max = t_sync([SYNC_BLOCKED_AXIS, SYNC_REST_AXIS])
    assert t_max < 3.2 and abs(t - 4) < 1e-12, (t, t_max)
    axes = [SYNC_REST_AXIS, (1, 0.5, 0.5, -0.5, 0.25, 3, 2, 4)]
    assert t_sync(axes) == t_sync(axes[::-1])
    case = ["x sync 1 0 0 1 0 1 1 1 1"]
    assert compare_sync_ruckig(case, ["x 0 4 0 0 1"], verbose=False) == 0
    for bad in ("x 0 3 0 0 1", "x 0 4 1 0 1", "x -1 4 0 0 1", "x 0 nan 0 0 1"):
        assert compare_sync_ruckig(case, [bad], verbose=False) == 1, bad


SELFTESTS = {
    "velocity_state": selftest_velocity_state,
    "position_state": selftest_position_state,
    "position_jerk_state": selftest_position_jerk_state,
    "position_jerk_general": selftest_position_jerk_general,
    "sync": selftest_sync,
}


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

ALIASES = {"jerk": "scurve", "vstate": "velocity_state", "pstate": "position_state",
           "pjstate": "position_jerk_state", "pjgeneral": "position_jerk_general"}
STRICT_PROGRAMS = ("velocity", "position", "scurve", "position_jerk", "brake",
                   "velocity_state", "position_state", "position_jerk_state", "position_jerk_general")
ORACLE_PROGRAMS = STRICT_PROGRAMS + ("sync", "position_state_feasible")


def matched(cases_path, results_path):
    """Requires cases, exactly one result for each, and finite numbers in every motion that Ruckig returned."""
    with open(cases_path) as case_file, open(results_path) as result_file:
        cases, results = parse_rows(case_file), parse_rows(result_file)
    require(bool(cases), f"{cases_path}: no cases")
    odd = sorted(cases.keys() ^ results.keys())
    require(not odd, f"{results_path}: {len(odd)} missing or unknown result(s), first ID {odd[0] if odd else ''}")
    for key, (code, *fields) in results.items():
        require(int(code) < 0 or all(math.isfinite(float(x)) for x in fields), f"{results_path}: {key}: nonfinite number")


def main(argv=None):
    if not __debug__:
        print("check.py uses assert in its self-tests: run it without -O", file=sys.stderr)
        return 2
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "selftest":
        if len(argv) != 2 or argv[1] not in SELFTESTS:
            print("Usage: check.py selftest {" + ",".join(SELFTESTS) + "}", file=sys.stderr)
            return 2
        SELFTESTS[argv[1]]()
        return 0
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("program", choices=sorted(set(ORACLE_PROGRAMS) | set(ALIASES)))
    p.add_argument("cases")
    p.add_argument("results")
    p.add_argument("--oracle", "--ruckig", dest="oracle", action="store_true",
                   help="RESULTS is oracle/ruckig output; otherwise strict exact binary checking")
    p.add_argument("--name", default="Implementation")
    p.add_argument("--report")
    p.add_argument("--strict", action="store_true", help="exit 1 if any check fails")
    args = p.parse_args(argv)
    program = ALIASES.get(args.program, args.program)
    try:
        if not args.oracle:
            if program not in STRICT_PROGRAMS:
                print(f"{args.program}: has no built binary to check; use --oracle", file=sys.stderr)
                return 2
            if program == "velocity":
                report, worst, count, text = check_velocity_file(args.cases, args.results, False, args.name)
                if args.report:
                    open(args.report, "w").write(text + "\n")
                print(text)
                failed = sum(len(f) for f in report.failed.values())
                return 1 if args.strict and failed else 0
            count = check(program, args.cases, args.results)
            print(f"{program}: {count} cases passed all profile checks")
            return 0
        if program not in ORACLE_PROGRAMS:
            print(f"{args.program}: no Ruckig comparison", file=sys.stderr)
            return 2
        matched(args.cases, args.results)
        if program == "velocity":
            report, worst, count, text = check_velocity_file(args.cases, args.results, True, args.name)
            if args.report:
                open(args.report, "w").write(text + "\n")
            print(text)
            failed = sum(len(f) for f in report.failed.values())
            return 1 if args.strict and failed else 0
        if program in ("position", "scurve"):
            problem = "position" if program == "position" else "jerk"
            failed, text = check_duration_oracle(problem, args.cases, args.results, args.name)
            if args.report:
                open(args.report, "w").write(text + "\n")
            print(text)
            return 1 if args.strict and failed else 0
        if program == "position_jerk":
            fails = check_position_jerk_oracle(args.cases, args.results)
            return 1 if args.strict and fails else 0
        if program == "brake":
            return check_brake_oracle(args.cases, args.results)
        if program == "velocity_state":
            fails = evaluate_velocity_state_oracle(args.cases, args.results)
            return 1 if args.strict and fails else 0
        if program == "position_state":
            fails, missing, n = check_position_state_oracle(args.cases, args.results)
            return 1 if args.strict and (fails or missing or n == 0) else 0
        if program == "position_state_feasible":
            fails, missing, n = check_position_state_feasible(args.cases, args.results)
            return 1 if args.strict and (fails or missing or n == 0) else 0
        if program == "position_jerk_state":
            selftest_position_jerk_state()
            with open(args.cases) as case_file, open(args.results) as result_file:
                fails = compare_position_jerk_state_ruckig(case_file, result_file)
            return 1 if args.strict and fails > 0 else 0
        if program == "position_jerk_general":
            selftest_position_jerk_general()
            with open(args.cases) as case_file, open(args.results) as result_file:
                fails = compare_position_jerk_general_ruckig(case_file, result_file)
            return 1 if args.strict and fails > 0 else 0
        if program == "sync":
            selftest_sync()
            with open(args.cases) as case_file, open(args.results) as result_file:
                fails = compare_sync_ruckig(case_file, result_file)
            return 1 if args.strict and fails > 0 else 0
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
