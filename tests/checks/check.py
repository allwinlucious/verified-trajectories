"""One shared checker for the built binaries and for the Ruckig oracle.

    python tests/checks/check.py PROGRAM CASES RESULTS [--strict]             # exact binary checker
    python tests/checks/check.py PROGRAM CASES RESULTS --oracle [--strict]    # Ruckig comparison
    python tests/checks/check.py selftest PROGRAM                             # reference-math self-test

Strict checks parse binary64 tokens and use exact fractions for every real
quantity. Oracle comparisons use the 50- or 80-digit Decimal references and
list the known differences where Ruckig's API differs from a spec.

What each program answers to a line of tests/checks/cases.py, which begins with the id. Durations are d, t, r, h and c, the
jerk or acceleration of the first phase is k, and the last fields are the end as the program adds it up in binary64:

    velocity                id ok t a v_end
    position                id ok t r k x_end v_end             phases r, t - 2r, r with k, 0, -k
    position, a row `jerk`  id ok t r k v_end a_end             the same one derivative higher
    position_jerk           id ok r h c k x_end v_end a_end     phases r h r c r h r with k 0 -k 0 -k 0 k
    brake                   id ok d1 j1 d2 j2 d3 j3 d4 j4 v_end a_end
    velocity_state          id ok d1 d2 d3 k v_end a_end        phases with k, 0, -k; a row `pstate` ends p_end v_end
    position_jerk_general   id ok sign p z h k c                rattle/position_jerk_general/src/main.rt

Where there is no answer the id is followed by the name of the error, or by `none` for a duration that is too short,
and by zeros in place of the fields.
"""
import argparse
import itertools
import math
import sys
from collections import Counter, defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from common import (
    A_TOL, ERRORS, ETA, INVALID, KINDS, LIMIT_TOL, OPT_ULPS, PJERK_PEAK, PJGENERAL_EPS,
    PJGENERAL_EXAMPLES, PJSTATE_EXAMPLES, PJSTATE_KNOWN, POSITION_PEAK, POSITION_STILL, REL_TOL,
    RUCKIG_A_TOL, RUCKIG_RANGE, RUCKIG_V_TOL, SYNC_BLOCKED_AXIS, SYNC_KNOWN_AXIS, SYNC_REST_AXIS,
    TOO_LONG, T_HI, U, ULP, WIDTHS, axis_t_star, blocked_interval, brake_closed_form_dec, brake_construction, brake_error,
    brake_residual, capacity, check_least, check_optimal, cmp, compare_brake_time,
    compare_position_jerk_time, compare_position_state_time, compare_ramp_time,
    compare_velocity_state_time, d_max, d_min, d_ramp, direct_branch, dv_residual_q, integral_G_dec, integral_H_dec, is_feasible, jerk_t_star,
    numbers, pjgeneral_bounds, pjgeneral_nearby, pjgeneral_pace, pjgeneral_replay, pjgeneral_t_star,
    pjgeneral_within, position_error, position_jerk_error, position_jerk_general_error,
    position_jerk_state_displacement_bounds, position_jerk_state_t_star, position_state_error,
    position_state_t_star, position_state_t_star_with_shape, position_state_tolerances, profile_phases_dec, ramp_side,
    ramp_t_star, require, roots, rounded_down_tolerances, rows, scurve_error, scurve_t_star_dec, stop_t_opt,
    sync_feasible, t_sync, upper_times, velocity_error, velocity_state_error, velocity_state_t_star,
    velocity_state_tolerances, velocity_t_star, velocity_tolerance,
)
from phases import integrate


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
            width = {"velocity_state": 7, "position_jerk_general": 9}.get(program, 6)
            require(len(tokens) == width and tokens[0] == KINDS[program], "incorrect input format")
            if program == "brake":
                cases[case_id] = tuple(map(float, tokens[1:]))
                continue
            if program == "scurve":
                cases[case_id] = tuple(map(float, tokens[1:]))
                require(cases[case_id][4] == 0, "expected zero duration placeholder")
                continue
            if program in ("velocity_state", "position_state", "position_jerk_general"):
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
    require(status == "ok", "invalid result status for a valid request")
    v0, vf, a_max, j_max, _ = map(Q, case)
    t, r, k, end, rest = map(Q, fields)
    change = abs(vf - v0)
    require(0 <= 2*r <= t <= T_HI, "invalid phase durations")
    require(change != 0 or r == k == t == 0, "invalid stationary profile")
    require(abs(k) == j_max or change == 0, "not at the full jerk")
    require(cmp(k, 0) == cmp(vf, v0), "jerk has the wrong direction")
    require(abs(k)*r <= POSITION_PEAK * a_max, "peak over limit")
    require(abs(v0 + k*r*(t-r) - vf) <= 10*U * change, "profile misses its target")
    ft, fr, fk, _, _ = fields
    require(end == case[0] + (fk * fr) * (ft - fr) and rest == 0, "incorrect reported endpoint")
    check_optimal(t, lambda probe: compare_ramp_time(probe, change, a_max, j_max))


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
        # The contract of rattle/position decides D ≤ C exactly.
        require(d <= room, "accepted a duration that the distance does not fit")
    if d == 0:
        require(r == k == 0 and (requested or t == 0), "invalid stationary profile")
    require(0 <= k <= a_max, "acceleration over limit")
    require(k*r <= POSITION_PEAK * v_max, "peak over limit")
    miss = abs(k*r*(t-r) - d)
    if requested:
        require(miss < (12*U*d if d >= POSITION_STILL else POSITION_STILL), "profile misses its target")
    else:
        require(miss <= 10*U*d, "profile misses its target")
    ft, fr, fk, _, _ = fields
    require(end == (fk * fr) * (ft - fr) and rest == 0, "incorrect reported endpoint")
    if not requested:
        check_optimal(t, lambda probe: compare_ramp_time(probe, d, v_max, a_max))
        require(d == 0 or k == a_max, "not at the full acceleration")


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
    phases = list(phases)
    exact = integrate(((Q(fd), Q(fj)) for fd, fj in phases), 0, v0, a0)
    for (fd, fj), (d, j, _, next_v, next_a, turn) in zip(phases, exact):
        require(d >= 0, "negative phase duration")
        require(abs(j) <= jerk, "jerk over limit")
        require(max(abs(a), abs(next_a)) <= (1 + slack)*limit, "acceleration over limit")
        if v_max is not None:
            require(turn is None or abs(turn) <= (1 + slack)*v_max, "velocity over limit inside phase")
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


PROFILES = {
    "position": position_result,
    "scurve": scurve_result,
    "position_jerk": position_jerk_result,
    "brake": brake_result,
    "velocity_state": velocity_state_result,
    "position_state": position_state_result,
    "position_jerk_general": position_jerk_general_result,
}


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
            PROFILES[program](cases[case_id], status, fields)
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
# Velocity control strict and oracle checker (docs/math.md, chapter 2)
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
    lines = [f"# {name} against the contract of rattle/velocity", "", f"{n_cases} cases.", "",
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


# ---------------------------------------------------------------------------
# Ruckig's answers against the least durations of the specs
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


def matched(case_lines, result_lines):
    """Requires cases, exactly one result for each, and finite numbers in every motion that Ruckig returned."""
    cases, results = parse_rows(case_lines), parse_rows(result_lines)
    require(bool(cases), "no cases")
    odd = sorted(cases.keys() ^ results.keys())
    require(not odd, f"{len(odd)} missing or unknown result(s), first ID {odd[0] if odd else ''}")
    for key, (code, *fields) in results.items():
        require(int(code) < 0 or all(math.isfinite(float(x)) for x in fields), f"{key}: nonfinite number")
    return cases, results


BEYOND = "beyond the accepted 7000 s, not compared"
UNSOLVED = "next to D_ramp: error -110"


def close(pairs, tolerance=1e-8):
    return all(abs(x - y) < tolerance for x, y in pairs)


# Each judge gets the case, Ruckig's code, its duration and the rest of its row. It returns the least duration, whether
# everything but the duration is right, how far the duration may be off (as a share of the least one), and the name of a
# difference that docs/performance.md lists.

def judge_ramp(case, code, t, ends, travel, speed, limit, target):
    peak, end = ends
    over = max(4 * ULP * limit, 1e-12)   # Ruckig compares with 1e-12
    return ramp_t_star(travel, limit, speed), close([(end, target)]) and abs(peak) - limit <= over, 4 * ULP, None


def judge_position(case, code, t, ends):
    distance, v_max, a_max, *_ = case
    return judge_ramp(case, code, t, ends, distance, a_max, v_max, distance)


def judge_scurve(case, code, t, ends):
    v0, vf, a_max, j_max, _ = case
    return judge_ramp(case, code, t, ends, abs(vf - v0), j_max, a_max, vf)


def judge_position_jerk(case, code, t, ends):
    distance, v_max, a_max, j_max, _ = case
    middle, end = ends
    right = close([(end, distance)]) and abs(middle) <= v_max * (1 + 1e-12)
    return jerk_t_star(distance, v_max, a_max, j_max)[0], right, 1e3 * ULP, None


def judge_brake(case, code, t, ends):
    v0, a0, a_max, j, v_max = case
    # Ruckig knows no speed limit here, and would stop from a state that has no stop within it.
    require(brake_error(case) is None, "the spec has no stop from this state")
    bound = v_max / a_max + 2 * a_max / j
    proved = max(float(t), brake_construction(v0, a0, a_max, j)) <= bound * (1 + 1e-12)
    least = stop_t_opt(v0, a0, a_max, j, bound)
    return Decimal(least or 0), proved and least is not None, 1e-8, None


def judge_velocity_state(case, code, t, ends):
    v0, a0, vf, af, _, j = case
    a_end, v_end = ends
    best, known = velocity_state_t_star(*case), None
    right = close([(v_end, vf), (a_end, af)])
    direct = abs(Decimal(af) - Decimal(a0)) / Decimal(j)
    scale = best + (abs(Decimal(a0)) + abs(Decimal(af))) / Decimal(j)
    if right and best > 0 and abs(dv_residual_q(v0, a0, vf, af, j)) <= Q(1, 10**12) * (
            1 + abs(Q(a0) + Q(af)) * abs(Q(af) - Q(a0)) / (2 * Q(j))):
        if best > direct + Decimal("1e-6") and abs(t - direct) <= Decimal("1e-12") * (1 + direct):
            known = "at the jump of the least time: the direct ramp"
        elif t == 0:
            known = "at the jump of the least time: no motion"
    if right and best > 0 and not known and abs(t - best) > 10 * Decimal(ULP) * best and abs(t - best) <= 4 * Decimal(ULP) * scale:
        known = "cancellation: within 4 ulp of T* + (|a0| + |af|)/j"
    return best, right, float(4 * Decimal(ULP) * scale / best) if best else 0, known


def judge_position_state(case, code, t, ends):
    distance, v0, vf, v_max, a_max = case
    v_end, p_end = ends
    best, ramp = position_state_t_star(*case), d_ramp(v0, vf, a_max)
    right = abs(p_end - distance) <= 1e-8 * max(1, abs(distance)) and abs(v_end - vf) <= 1e-8 * max(1, v_max)
    past, known = Decimal(distance) - ramp, None
    if abs(past) <= Decimal("1e-12") * max(1, abs(ramp)):
        if code == -110 and v0 * vf < 0:
            known = UNSOLVED
        elif code >= 0 and right and abs(t - best) > 1000 * Decimal(ULP) * best:
            direct = abs(Decimal(vf) - Decimal(v0)) / Decimal(a_max)
            ahead = past * Decimal(v0) >= 0
            least = min(abs(Decimal(v0)), abs(Decimal(vf)))
            around = (abs(Decimal(v0) + Decimal(vf)) + 2 * least) / Decimal(a_max)
            straight = abs(t - direct) <= Decimal("1e-12") * max(1, direct)
            if v0 * vf > 0 and ahead and float(best) == 0 == t:
                known = "next to D_ramp: T* below the numbers of binary64"
            elif v0 * vf > 0 and ahead and abs(t - around) <= Decimal("1e-6") * around:
                known = "next to D_ramp: the long way"
            elif v0 * vf > 0 and not ahead and straight:
                known = "next to D_ramp: the direct ramp across the jump"
            elif v0 * vf == 0 and straight:
                known = "next to D_ramp: the direct ramp instead of a root"
    return best, right, 1e3 * ULP, known


def judge_position_state_feasible(case, code, t, ends):
    *case, asked = case
    best, right, _, _ = judge_position_state(case, code, t, ends)
    least, gap = max(best, Decimal(asked)), blocked_interval(*case)
    return gap[1] if gap is not None and gap[0] < least < gap[1] else least, right, 1e-10, None


def judge_position_jerk_state(case, code, t, ends):
    d, v0, vf, v, a, j = case
    middle, end = ends
    require(all(map(math.isfinite, case)) and min(v, a, j) > 0 and max(abs(v0), abs(vf)) <= v, "invalid case")
    best, known = position_jerk_state_t_star(*case), None
    require(best == position_jerk_state_t_star(-d, -v0, -vf, v, a, j) == position_jerk_state_t_star(d, vf, v0, v, a, j),
            "the reference has another duration for the mirrored or the reversed case")
    require(v0 or vf or abs(best - jerk_t_star(abs(d), v, a, j)[0]) < Decimal("1e-30"), "not the duration from rest to rest")
    if case in PJSTATE_KNOWN and all(math.isclose(x, y, rel_tol=1e-14) for x, y in zip((float(t), middle), PJSTATE_KNOWN[case])):
        known = "listed with its answer"
    return best, close([(end, d)]) and abs(middle) <= v * (1 + 1e-12), REL_TOL, known


def judge_position_jerk_general(case, code, t, ends):
    d, *_, v, _, _ = case
    middle, end = ends
    still = case == (0, 0, 1, 0, 1, 1, 1, 1) and t == 4 and middle == end == 0
    return (pjgeneral_t_star(*case), close([(end, d)]) and abs(middle) <= v * (1 + 1e-12), REL_TOL,
            "T* = 0 between equal states" if still else None)


def judge_sync(case, code, t, ends):
    count, *numbers_ = case
    axes = [tuple(numbers_[i:i + 8]) for i in range(0, len(numbers_), 8)]
    require(count == len(axes) > 0 and len(numbers_) == 8 * count and len(ends) == 3 * count, "bad number of axes")
    right = close(zip(ends, (x for axis in axes for x in (axis[0], axis[3], axis[4]))))
    best = Decimal(str(t_sync(axes)[0]))
    still = (best == 0 and t == 4 and SYNC_KNOWN_AXIS in axes
             and all(axis[0] == 0 and axis[1] == axis[3] and axis[2] == axis[4] for axis in axes))
    return best, right, REL_TOL, "T* = 0 between equal states" if still else None


# The judge, the kind of its cases, and whether Ruckig was asked beyond 7000 s.
JUDGES = {
    "position": (judge_position, "position", True),
    "scurve": (judge_scurve, "jerk", True),
    "position_jerk": (judge_position_jerk, "position", True),
    "brake": (judge_brake, "brake", False),
    "velocity_state": (judge_velocity_state, "vstate", True),
    "position_state": (judge_position_state, "pstate", True),
    "position_state_feasible": (judge_position_state_feasible, "pstate", False),
    "position_jerk_state": (judge_position_jerk_state, "pjstate", False),
    "position_jerk_general": (judge_position_jerk_general, "pjgeneral", False),
    "sync": (judge_sync, "sync", False),
}


def against_ruckig(program, case_lines, result_lines, show=10, strict=False):
    """The number of Ruckig's answers that differ from the spec and are not among its known differences. A strict run has to
    compare at least one."""
    judge, kind, bounded = JUDGES[program]
    cases, results = matched(case_lines, result_lines)
    known, worst, failures = Counter(), (0.0, ""), 0
    for key, (named, *fields) in cases.items():
        require(named == kind, f"{key}: wrong kind")
        case = tuple(map(float, fields))
        code, t, *ends = results[key]
        t = Decimal(float(t))
        best, right, limit, note = judge(case, int(code), t, [*map(float, ends)])
        require(best >= 0, f"{key}: negative reference duration")
        if bounded and best > Decimal(RUCKIG_RANGE):
            note = BEYOND
        right = right and int(code) in (0, 1)
        if note in (BEYOND, UNSOLVED) or note and right:
            known[note] += 1
            if show and known[note] <= 3 and note != BEYOND:
                print(f"Known difference, {note}: {key} Ruckig={t:.17g} T*={best:.17g}")
            continue
        error = float(abs(t - best) / best) if best else 0.0 if t == 0 else math.inf
        worst = max(worst, (error, key))
        if not right or not error <= limit:
            failures += 1
            if failures <= show:
                print(f"differs: {key} {results[key]} T*={best:.17g} inputs={case}")
    if show:
        print(f"{program}: {len(cases)} answers of Ruckig, {failures} differ from the spec, known: {dict(known)}")
        print(f"Largest error of the other durations: {worst[0]:.3g} of T* ({worst[1]})")
    require(not strict or known.total() < len(cases), f"{program}: no duration was compared")
    return failures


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


def selftest_position_jerk_state():
    import cases
    for tag, args in itertools.islice(cases.position_jerk_state_cases(160), 160):
        d, *rest = args
        t = position_jerk_state_t_star(*args)
        least = position_jerk_state_displacement_bounds(t, *rest)
        assert min(abs(Decimal(d) - x) for x in least) < Decimal("1e-30"), (tag, args)
        for factor in (Decimal("0.5"), Decimal("0.999999")):
            shorter = position_jerk_state_displacement_bounds(t * factor, *rest)
            assert t == 0 or shorter is None or not shorter[0] <= Decimal(d) <= shorter[1], (tag, args)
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
    for _, args in itertools.islice(cases.position_jerk_general_cases(150), 150):
        d, v0, a0, vf, af, v, a, j = args
        t = pjgeneral_t_star(*args)
        for other in ((-d, -v0, -a0, -vf, -af, v, a, j), (d, vf, -af, v0, -a0, v, a, j)):
            assert abs(t - pjgeneral_t_star(*other)) < Decimal("1e-27"), (args, other)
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
STRICT_PROGRAMS = ("velocity", *PROFILES)
ORACLE_PROGRAMS = ("velocity", *JUDGES)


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
    p.add_argument("--oracle", action="store_true",
                   help="RESULTS is tests/ruckig output; otherwise strict exact binary checking")
    p.add_argument("--strict", action="store_true", help="exit 1 if any check fails")
    args = p.parse_args(argv)
    program = ALIASES.get(args.program, args.program)
    try:
        if args.oracle:
            with open(args.cases) as case_file, open(args.results) as result_file:
                lines = [*case_file], [*result_file]
        if program == "velocity":
            if args.oracle:
                matched(*lines)
            report, _, _, text = check_velocity_file(args.cases, args.results, args.oracle)
            print(text)
            require(not args.strict or report.checked, "velocity: no answer was compared")
            failures = sum(len(f) for f in report.failed.values())
        elif args.oracle:
            if program in SELFTESTS:
                SELFTESTS[program]()
            failures = against_ruckig(program, *lines, strict=args.strict)
        elif program in STRICT_PROGRAMS:
            print(f"{program}: {check(program, args.cases, args.results)} cases passed all profile checks")
            failures = 0
        else:
            print(f"{args.program}: has no built binary to check; use --oracle", file=sys.stderr)
            return 2
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 1 if args.strict and failures else 0


if __name__ == "__main__":
    sys.exit(main())
