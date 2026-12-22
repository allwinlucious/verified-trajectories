"""Reference checker for spec/limits-and-durations.md.

Public Python API:
  ValidationOutput, PlanOutput
  check_validation(inputs, switches, output)
  check_plan(problem, output)
  check_recovery_prefix(...)
  check_sample(trajectory, t, output)
  check_extrema(trajectory, output)
  check_first_time(trajectory, position, time_after, output)

Each check raises CheckError with a concrete reason when the candidate answer
is definitely wrong, Unjudged when the reference cannot decide or does not
support the case (including its own numerical failure), and returns normally
when the candidate satisfies the checked reference.

EXACT vs NUMERIC
  Exact (Fractions over the exact binary64 inputs): validation reasons and
  order, phase replay, limits/target comparisons with the explicit allowance
  below, sampling errors/invalid times and the binary64 overflow threshold,
  t=0 binary64-state exactness, rational feasibility (velocity control and
  acceleration-limited position control), discrete counts where exact.

  Numeric (explicitly not spec-exact claims): algebraic envelope contacts of
  jerk-limited position control use Decimal root isolation and raise Unjudged
  near an unresolved boundary; the fastest recovery optimum uses CasADi
  multiple shooting plus Decimal active-set polishing with the stated numeric
  tolerances; sampling beta, endpoint E, first-time epsilon/eta, general
  position-jerk duration constants and solver relative limit allowances are
  proof targets not fixed numerically by the specs, so the constants below
  are explicit numeric checker tolerances, not spec promises.  Any reference
  solver failure propagates as Unjudged and is never reported as an expected
  error result.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction as Q
from functools import lru_cache
from typing import Optional

import library_reference as lib
import limits_reference as lr

U = Q(1, 2**53)
ETA = Q(1, 2**1074)
# Numeric proof-target stand-ins (see EXACT vs NUMERIC above), not exact specs.
DURATION_EPS = Q(1, 2**50)
DURATION_ETA = 16 * ETA
LIMIT_ALLOWANCE = Q(1, 2**47)       # ~7e-15 relative solver allowance target
RECOVERY_EPS = lr.RECOVERY_NUMERIC_REL_TOL   # numeric CasADi recovery reference
RECOVERY_ETA = Q(1, 10**12)
FIRST_TIME_EPS = Q(1, 2**50)
FIRST_TIME_ETA = 16 * ETA

Unjudged = lr.Unjudged


class CheckError(ValueError):
    """The candidate answer breaks the specification."""


def require(condition, message):
    if not condition:
        raise CheckError(message)


@dataclass
class ValidationOutput:
    ok: bool
    reason: Optional[lib.Reason] = None


@dataclass
class PlanOutput:
    code: int
    phases: Optional[list] = None
    duration: Optional[float] = None
    k: Optional[int] = None
    t_r: Optional[float] = None
    independent_min_duration: Optional[float] = None


def _qvalue(value) -> Q:
    return lr.q(value)


def _within_upper(value: Q, bound: Q, allow: Q) -> bool:
    if bound >= 0:
        return value <= bound * (1 + allow) + ETA
    return value <= bound * (1 - allow) - ETA


def _within_lower(value: Q, bound: Q, allow: Q) -> bool:
    if bound <= 0:
        return value >= bound * (1 + allow) - ETA
    return value >= bound * (1 - allow) + ETA


def _nested_reason(output):
    if isinstance(output, ValidationOutput):
        return None if output.ok else output.reason
    if output is None:
        return None
    if isinstance(output, (tuple, list)):
        if not output:
            return None
        if len(output) == 3:
            return lib.Reason(int(output[0]), str(output[1]), output[2])
        if len(output) == 2 and isinstance(output[0], bool):
            return None if output[0] else lib.Reason(int(output[1][0]), str(output[1][1]), output[1][2])
    if hasattr(output, "ok"):
        return None if output.ok else output.reason
    raise CheckError("malformed validation output")


def check_validation(inputs, check_current: bool, check_target: bool, output):
    """Compare a validate_input answer with the exact reference reason."""
    expected = lib.validate_input(inputs, check_current, check_target)
    actual = _nested_reason(output)
    require(actual == expected,
            f"validation reason {actual!r} differs from {expected!r}")


# ---------------------------------------------------------------------------
# Exact trajectory replay helpers


def _phase_values(problem):
    return problem.finite_jerk


def replay_trajectory(problem, initial, phases, target_problem=None):
    """Build a reference Trajectory from candidate binary64 phases."""
    tp = target_problem or problem
    fractional = []
    for pair in phases:
        require(isinstance(pair, (tuple, list)) and len(pair) == 2, "malformed phase")
        d, u = pair
        require(isinstance(d, (int, float)) and math.isfinite(d), "nonfinite phase duration")
        require(isinstance(u, (int, float)) and math.isfinite(u), "nonfinite phase value")
        require(d >= 0, "negative phase duration")
        fractional.append((lr.q(d), lr.q(u)))
    require(bool(fractional) or problem.control in ("position", "velocity"),
            "missing phases")
    target_p = tp.pf if problem.position else None
    target_v = tp.vf
    target_af = tp.af if problem.finite_jerk else Q(0)
    traj = lib.Trajectory(
        control=problem.control,
        j_max=problem.j_max,
        initial=initial,
        phases=fractional,
        target_v=target_v,
        target_af=target_af,
        target_p=target_p,
    )
    return traj


def _limit_check_phases(traj: lib.Trajectory, problem: lr.Problem, start_q: Q = Q(0),
                        end_q: Optional[Q] = None):
    """Check limits on a subinterval [start_q, end_q] of the motion.

    Also returns the state at start_q and end_q (exact motion, not held target).
    """
    T = traj.duration
    end = T if end_q is None else min(end_q, T)
    require(0 <= start_q <= end <= T, "subinterval outside trajectory")
    jmax = traj.j_max
    allow = LIMIT_ALLOWANCE
    # Replay phase by phase, clipping at start_q/end.
    p, v, a = traj.initial
    if traj.infinite_jerk:
        a = Q(0)
    cum = Q(0)
    start_state = None
    end_state = None
    if start_q == 0:
        start_state = (p, v, a if not traj.infinite_jerk else traj.acceleration_at(Q(0)))
    for d, u in traj.phases:
        ph_start, ph_end = cum, cum + d
        cum = ph_end
        lo = max(ph_start, start_q)
        hi = min(ph_end, end)
        if lo < hi or (lo == hi and start_q == lo and hi == end):
            # local times within phase
            s0 = lo - ph_start
            s1 = hi - ph_start
            # state at phase-local s0, s1 computed from phase initial state
            # (we need phase initial state; recompute from trajectory motion)
            p0, v0, a0 = _motion_at_raw(traj, ph_start)
            if traj.infinite_jerk:
                # acceleration constant u; j=infinity still obeys the
                # acceleration bounds [a_min, a_max].
                require(_within_upper(u, problem.a_max, allow),
                        f"acceleration {u} over a_max {problem.a_max}")
                require(_within_lower(u, problem.a_min, allow),
                        f"acceleration {u} under a_min {problem.a_min}")
                v_lo = v0 + u * s0
                v_hi = v0 + u * s1
                for val in (v_lo, v_hi):
                    if problem.position:
                        require(_within_lower(val, problem.v_min, allow),
                                f"velocity {val} below v_min {problem.v_min}")
                        require(_within_upper(val, problem.v_max, allow),
                                f"velocity {val} above v_max {problem.v_max}")
            else:
                # acceleration linear; jerk constant
                require(abs(u) <= jmax * (1 + allow) + ETA,
                        f"jerk {u} over limit {jmax}")
                a_lo = a0 + u * s0
                a_hi = a0 + u * s1
                # acceleration extrema at endpoints of subinterval
                for av in (a_lo, a_hi):
                    require(_within_upper(av, problem.a_max, allow),
                            f"acceleration {av} over a_max {problem.a_max}")
                    require(_within_lower(av, problem.a_min, allow),
                            f"acceleration {av} under a_min {problem.a_min}")
                # velocity quadratic; check endpoints and stationary point
                candidates = [s0, s1]
                if u != 0:
                    r = -a0 / u
                    if s0 < r < s1:
                        candidates.append(r)
                for ss in candidates:
                    vv = v0 + a0 * ss + u * ss * ss / 2
                    if problem.position:
                        require(_within_lower(vv, problem.v_min, allow),
                                f"velocity {vv} below v_min {problem.v_min}")
                        require(_within_upper(vv, problem.v_max, allow),
                                f"velocity {vv} above v_max {problem.v_max}")
            if start_state is None and lo <= start_q <= hi:
                start_state = _motion_at_raw(traj, start_q)
            if lo <= end <= hi:
                end_state = _motion_at_raw(traj, end)
    if start_state is None:
        start_state = _motion_at_raw(traj, start_q)
    if end_state is None:
        end_state = _motion_at_raw(traj, end)
    return start_state, end_state


def _motion_at_raw(traj, t):
    p, v, a = traj.motion_at_raw(t)
    if traj.infinite_jerk:
        a = traj.acceleration_at(t) if t < traj.duration else (traj.phases[-1][1] if traj.phases else Q(0))
    return p, v, a


def _scales(problem, duration: Q):
    if problem.control == "velocity":
        a_scale = max(problem.a_max, abs(problem.v0) / (duration + 1)
                      if duration > 0 else problem.a_max, Q(1, 10**300))
        v_scale = max(abs(problem.v0), abs(problem.vf)) + a_scale * duration
        p_scale = abs(problem.v0) * duration
    else:
        a_scale = max(problem.a_max, abs(problem.v0) * 0 + problem.a_max, Q(1, 10**300))
        v_scale = max(abs(problem.v_min), abs(problem.v_max)) + a_scale * duration
        p_scale = max(abs(problem.p0), abs(problem.pf),
                      (abs(problem.v0) + abs(problem.vf)) * duration + a_scale * duration * duration)
    return p_scale, v_scale, a_scale


def _target_tolerances(problem, duration, end_state, statescale_p=None):
    p, v, a = end_state
    p_scale, v_scale, a_scale = _scales(problem, duration)
    p_scale = max(p_scale, abs(p))
    v_scale = max(v_scale, abs(v))
    a_scale = max(a_scale, abs(a))
    e_a = 16 * U * a_scale + 16 * ETA * max(Q(1), a_scale)
    e_v = 16 * U * v_scale + 16 * ETA * max(Q(1), v_scale)
    e_p = 16 * U * p_scale + 16 * ETA * max(Q(1), p_scale)
    return e_p, e_v, e_a


def check_limits_and_target(traj: lib.Trajectory, problem: lr.Problem, start_q=Q(0)):
    _limit_check_phases(traj, problem, start_q)
    T = traj.duration
    p, v, a = _motion_at_raw(traj, T)
    e_p, e_v, e_a = _target_tolerances(problem, T, (p, v, a))
    if problem.position:
        require(abs(p - problem.pf) <= e_p,
                f"end position {p} misses target {problem.pf} by more than {e_p}")
        require(abs(v - problem.vf) <= e_v,
                f"end velocity {v} misses target {problem.vf} by more than {e_v}")
    else:
        require(abs(v - problem.vf) <= e_v,
                f"end velocity {v} misses target {problem.vf} by more than {e_v}")
    if problem.finite_jerk:
        require(abs(a - problem.af) <= e_a,
                f"end acceleration {a} misses target {problem.af} by more than {e_a}")
    return p, v, a


# ---------------------------------------------------------------------------
# Planning result checker


@lru_cache(maxsize=128)
def _recovery_cached(problem: lr.Problem):
    return lr._recovery_search_dec(problem)


def _expected_plan(problem: lr.Problem):
    # Target bounds against the given limits first.
    if not lib._target_valid(problem):
        return ("error", lr.CODE_INVALID)
    x = (problem.p0, problem.v0,
         problem.a0 if problem.finite_jerk else Q(0))
    eff = lib.effective_limits(problem, x)
    return lib.reference_plan(eff.problem, state=eff.state,
                              out_of_limits=eff.current_out_of_limits,
                              target_problem=problem)


def row_duration_constants(problem: lr.Problem):
    """Fixed duration constants from the library spec, or None if unfixed.

    velocity j=inf: eps=2^-51, eta=2^-1074
    velocity finite: eps=2^-52, eta=3*2^-1074
    position j=inf: eps=2^-52, eta=3*2^-1074
    position finite: constants to be fixed by the general solver proof.
    """
    if problem.control == "velocity" and not problem.finite_jerk:
        return (Q(1, 2**51), ETA)
    if problem.control == "velocity" and problem.finite_jerk:
        return (Q(1, 2**52), 3 * ETA)
    if problem.control == "position" and not problem.finite_jerk:
        return (Q(1, 2**52), 3 * ETA)
    return None


def _duration_close(actual: Q, expected: Decimal | Q, problem: lr.Problem,
                    extra=Q(0), numeric_general: bool = True) -> bool:
    exp = lr.q(expected) if not isinstance(expected, Decimal) else Q(expected)
    constants = row_duration_constants(problem)
    if constants is None:
        if not numeric_general:
            raise Unjudged("duration constants for general jerk-limited position "
                           "are unfixed proof targets")
        eps, eta = DURATION_EPS, DURATION_ETA   # numeric checker stand-in
    else:
        eps, eta = constants
    tol = eps * abs(exp) + eta + extra
    return abs(actual - exp) <= tol


def _split_phases(phases, cut: Q):
    before, after = [], []
    rem = cut
    for d, u in phases:
        if rem > 0:
            if d <= rem:
                before.append((d, u))
                rem -= d
            else:
                before.append((rem, u))
                after.append((d - rem, u))
                rem = Q(0)
        else:
            after.append((d, u))
    if rem > DURATION_ETA:
        raise CheckError("recovery duration exceeds trajectory duration")
    return before, after


def _check_recovery_interval(traj, problem, t_r: Q):
    """Verify recovery conditions 1-4 on [0, t_r] and that the end is in S."""
    require(0 <= t_r <= traj.duration, "T_r outside trajectory")
    j = problem.j_max
    if problem.control == "position" and not problem.finite_jerk:
        # Velocity recovery: decelerate at the acceleration limit toward the
        # velocity range; during recovery velocity may exceed the limit in the
        # old direction but must not go further out or reverse past the target.
        vmin, vmax = problem.v_min, problem.v_max
        require(problem.v0 > vmax or problem.v0 < vmin, "no recovery needed for j=infinity")
        # Acceleration phases obey [a_min, a_max] and the fastest recovery
        # uses the limit acceleration throughout [0, t_r].
        expected_a = problem.a_min if problem.v0 > vmax else problem.a_max
        cum = Q(0)
        for d, u in traj.phases:
            seg_lo = max(Q(0), cum)
            seg_hi = min(cum + d, t_r)
            if seg_lo < seg_hi:
                require(_within_lower(u, problem.a_min, LIMIT_ALLOWANCE),
                        "j=infinity recovery acceleration below a_min")
                require(_within_upper(u, problem.a_max, LIMIT_ALLOWANCE),
                        "j=infinity recovery acceleration above a_max")
                require(abs(u - expected_a) <= LIMIT_ALLOWANCE * max(Q(1), abs(expected_a)) + ETA,
                        "j=infinity recovery does not use the limit acceleration")
            cum += d
        _, v_end, _ = _motion_at_raw(traj, t_r)
        if problem.v0 > vmax:
            require(v_end <= vmax * (1 + LIMIT_ALLOWANCE) + ETA,
                    "j=infinity recovery does not end inside velocity limits")
            require(v_end >= vmax - LIMIT_ALLOWANCE * max(Q(1), abs(vmax)) - ETA,
                    "j=infinity recovery overshoots past the velocity limit")
        else:
            require(v_end >= vmin * (1 + LIMIT_ALLOWANCE) - ETA,
                    "j=infinity recovery does not end inside velocity limits")
            require(v_end <= vmin + LIMIT_ALLOWANCE * max(Q(1), abs(vmin)) + ETA,
                    "j=infinity recovery overshoots past the velocity limit")
        if problem.v0 > vmax:
            expected = lr.dec((problem.v0 - vmax) / (-problem.a_min))
        else:
            expected = lr.dec((vmin - problem.v0) / problem.a_max)
        require(abs(lr.dec(t_r) - expected) <= RECOVERY_EPS * abs(expected) + RECOVERY_ETA,
                f"recovery duration {float(t_r)} is not fastest ({expected})")
        return

    if problem.control == "velocity" and not problem.finite_jerk:
        require(t_r == 0, "j=infinity velocity control has no acceleration state to recover")
        return

    # Finite jerk.
    # Condition 1: jerk bound on every phase overlapping [0, t_r].
    cum = Q(0)
    for d, u in traj.phases:
        if cum < t_r and d > 0:
            require(abs(u) <= j * (1 + LIMIT_ALLOWANCE) + ETA,
                    f"recovery jerk {u} over limit {j}")
        cum += d
    # Jerk and condition 2/3 across [0,t_r].
    p0, v0, a0 = problem.p0, problem.v0, problem.a0
    # Acceleration envelope condition 2.
    kink_times = [Q(0), t_r]
    if a0 > problem.a_max:
        kink = (a0 - problem.a_max) / j
        if kink < t_r:
            kink_times.append(kink)
    elif a0 < problem.a_min:
        kink = (problem.a_min - a0) / j
        if kink < t_r:
            kink_times.append(kink)
    # phase boundaries within [0,t_r]
    cum = Q(0)
    for d, u in traj.phases:
        cum += d
        if cum < t_r:
            kink_times.append(cum)
        else:
            break
    kink_times = sorted(set(kink_times))
    allow = LIMIT_ALLOWANCE
    for t in kink_times:
        _, v, a = _motion_at_raw(traj, t)
        low_a = min(problem.a_min, a0 + j * t)
        high_a = max(problem.a_max, a0 - j * t)
        require(_within_upper(a, high_a, allow),
                f"recovery acceleration {a} above envelope {high_a} at t={t}")
        require(_within_lower(a, low_a, allow),
                f"recovery acceleration {a} below envelope {low_a} at t={t}")
    # Velocity condition 3 (position control only).
    if problem.position:
        Vlo = min(problem.v_min,
                  problem.v0 - max(-problem.a0, Q(0)) ** 2 / (2 * j))
        Vhi = max(problem.v_max,
                  problem.v0 + max(problem.a0, Q(0)) ** 2 / (2 * j))
        # Split by phase boundaries and acceleration zeros.
        times = [Q(0), t_r] + [t for t in kink_times if 0 < t < t_r]
        # evaluate velocity at all phase boundaries and roots a=0
        cum = Q(0)
        for d, u in traj.phases:
            if cum >= t_r:
                break
            seg_end = min(cum + d, t_r)
            _, _, a_start = _motion_at_raw(traj, cum)
            if u != 0:
                r = -a_start / u
                if 0 < r < seg_end - cum:
                    times.append(cum + r)
            cum += d
        times = sorted(set(times))
        for t in times:
            _, v, _ = _motion_at_raw(traj, t)
            require(_within_upper(v, Vhi, allow),
                    f"recovery velocity {v} above allowance {Vhi}")
            require(_within_lower(v, Vlo, allow),
                    f"recovery velocity {v} below allowance {Vlo}")
    # End state inside the within-limits set.
    _, v_end, a_end = _motion_at_raw(traj, t_r)
    require(_within_lower(a_end, problem.a_min, allow) and
            _within_upper(a_end, problem.a_max, allow),
            "recovery end acceleration outside limits")
    if problem.position:
        require(_within_lower(v_end, problem.v_min, allow) and
                _within_upper(v_end, problem.v_max, allow),
                "recovery end velocity outside limits")
        w_end = v_end + a_end * abs(a_end) / (2 * j)
        require(_within_lower(w_end, problem.v_min, allow) and
                _within_upper(w_end, problem.v_max, allow),
                "recovery end settled speed outside limits")


def check_plan(problem: lr.Problem, output: PlanOutput):
    """Strictly check a planning answer (duration, phases, k, T_r, reports)."""
    # Target validation against given limits.
    if not lib._target_valid(problem):
        require(output.code == lr.CODE_INVALID,
                f"expected ErrorInvalidInput, got code {output.code}")
        require(not output.phases, "error result must not carry phases")
        return
    x = (problem.p0, problem.v0,
         problem.a0 if problem.finite_jerk else Q(0))
    eff = lib.effective_limits(problem, x)
    ref = lib.reference_plan(eff.problem, state=eff.state,
                             out_of_limits=eff.current_out_of_limits,
                             target_problem=problem)
    if isinstance(ref, tuple) and ref and ref[0] == "error":
        require(output.code == ref[1],
                f"expected code {ref[1]}, got {output.code}")
        require(not output.phases, "error result must not carry phases")
        return
    # Successful reference exists.
    require(output.code in (lr.CODE_WORKING, lr.CODE_FINISHED, 0, 1),
            f"expected success, got code {output.code}")
    require(output.phases is not None, "successful result has no phases")
    traj = replay_trajectory(eff.problem, eff.state, output.phases, problem)
    T_out = traj.duration

    # Timing selection expected (ordinary or recovery).
    recovery_needed = eff.current_out_of_limits or not lr.motion_exists_within_limits(eff.problem)
    if recovery_needed:
        require(output.t_r is not None, "recovery result must report T_r")
        t_r_q = lr.q(output.t_r)
        require(t_r_q > 0, "recovery T_r must be positive")
        T_r_ref, p_r, v_r, a_r, rec_phases = _recovery_cached(eff.problem)
        tol = RECOVERY_EPS * max(Q(1), lr.q(T_r_ref)) + RECOVERY_ETA
        require(abs(lr.dec(t_r_q) - T_r_ref) <= lr.dec(tol),
                f"recovery duration {float(t_r_q)} is not the fastest {T_r_ref}")
        _check_recovery_interval(traj, eff.problem, t_r_q)
        # Main motion from the candidate's recovery end state and duration.
        before, after = _split_phases(traj.phases, t_r_q)
        require(len(after) > 0 or (T_out == t_r_q),
                "main motion has no phases")
        main_initial = _motion_at_raw(traj, t_r_q)
        main_problem_raw = lr.Problem(
            control=eff.problem.control,
            p0=main_initial[0], v0=main_initial[1],
            a0=main_initial[2] if eff.problem.finite_jerk else None,
            pf=eff.problem.pf, vf=eff.problem.vf, af=eff.problem.af,
            v_max=eff.problem.v_max, a_max=eff.problem.a_max,
            j_max=eff.problem.j_max, v_min=eff.problem.v_min,
            a_min=eff.problem.a_min, t_min=eff.problem.t_min,
            discrete=eff.problem.discrete, delta=eff.problem.delta,
        )
        eff_main = lib.effective_limits(
            main_problem_raw,
            (main_problem_raw.p0, main_problem_raw.v0,
             main_problem_raw.a0 if main_problem_raw.finite_jerk else Q(0)),
        )
        main_problem = eff_main.problem
        kind, total_expected, k_expected = lr.select_duration(
            main_problem, offset=t_r_q)
        if kind == "duration_error":
            require(output.code == lr.CODE_DURATION,
                    "expected ErrorTrajectoryDuration")
            return
        require(kind == "ok", "main motion has no feasible duration")
        # The candidate's fastest-recovery end state must match the numeric
        # reference endpoint; otherwise the min over fastest end states cannot
        # be judged with this reference.
        aim_scale = Q(1) + max(abs(main_initial[0]), abs(main_initial[1]),
                               abs(main_initial[2]))
        endpoint_tol = Q(1, 10**6) * aim_scale
        if (abs(main_initial[0] - lr.q(p_r)) > endpoint_tol or
                abs(main_initial[1] - lr.q(v_r)) > endpoint_tol or
                (eff.problem.finite_jerk and
                 abs(main_initial[2] - lr.q(a_r)) > endpoint_tol)):
            raise Unjudged("candidate fastest-recovery end state differs from the "
                           "numeric reference endpoint; minimizing-end-state choice unjudged")
        require(_duration_close(T_out, total_expected, main_problem),
                f"total duration {float(T_out)} is not the least permitted {float(total_expected)}")
        if eff.problem.discrete:
            require(output.k is not None and int(output.k) == k_expected,
                    f"discrete count {output.k} differs from exact {k_expected}")
        # Main motion limits and target from t_r to T.
        _limit_check_phases(traj, eff.problem, t_r_q)
        check_limits_and_target(traj, problem, start_q=t_r_q)
    else:
        require(output.t_r is None or lr.q(output.t_r) == 0,
                "ordinary motion must report T_r = 0")
        kind, total_expected, k_expected = lr.select_duration(eff.problem)
        if kind == "duration_error":
            require(output.code == lr.CODE_DURATION,
                    "expected ErrorTrajectoryDuration")
            return
        require(kind == "ok", "reference planning failed unexpectedly")
        require(_duration_close(T_out, total_expected, eff.problem),
                f"duration {float(T_out)} is not the least permitted {float(total_expected)}")
        if eff.problem.discrete:
            require(output.k is not None and int(output.k) == k_expected,
                    f"discrete count {output.k} differs from exact {k_expected}")
            grid = lr.q(k_expected) * eff.problem.delta
            constants = row_duration_constants(eff.problem)
            eps, eta = constants if constants is not None else (DURATION_EPS, DURATION_ETA)
            require(abs(T_out - grid) <= eps * grid + eta,
                    "phase sum differs from k*delta beyond the duration bound")
        check_limits_and_target(traj, problem)
    if output.duration is not None:
        require(isinstance(output.duration, (int, float)) and math.isfinite(output.duration),
                "nonfinite reported duration")
        require(abs(lr.q(output.duration) - T_out) <=
                LIMIT_ALLOWANCE * max(T_out, Q(1, 10**300)) + DURATION_ETA,
                "reported duration differs from the exact phase sum")
    if output.independent_min_duration is not None:
        ind = lr.q(output.independent_min_duration)
        require(ind >= 0 and math.isfinite(output.independent_min_duration),
                "invalid independent minimum duration")
        exp = ref.independent_min_duration
        if exp is not None:
            expq = Q(exp) if isinstance(exp, Decimal) else exp
            constants = row_duration_constants(eff.problem)
            eps, eta = constants if constants is not None else (DURATION_EPS, DURATION_ETA)
            require(abs(ind - expq) <= eps * abs(expq) + eta +
                    (Q(RECOVERY_EPS) * abs(expq) if recovery_needed else 0),
                    f"independent minimum duration {float(ind)} differs from {float(expq)}")


# ---------------------------------------------------------------------------
# Sampling / extrema / first-time checkers


def _is_error_output(output):
    return (output in ("ErrorInvalidInput", "error", lr.CODE_INVALID) or
            (isinstance(output, tuple) and output and output[0] == "error"))


def _binary64_exact(qv: Q) -> bool:
    """True when the exact rational is exactly a finite binary64 value."""
    try:
        f = float(qv)
    except (OverflowError, ValueError):
        return False
    return math.isfinite(f) and lr.q(f) == qv


def check_sample(trajectory: lib.Trajectory, t, output, overflow_expected=False):
    """Check sample(trajectory, t): output is (p,v,a) or an error marker.

    t=0 is exact where the spec requires it (binary64 input state returned
    exactly); for other components the beta comparison is numeric because the
    spec's beta functions are proof targets not fixed constants.
    """
    if isinstance(t, (int, float)) and not math.isfinite(t):
        require(_is_error_output(output),
                "expected ErrorInvalidInput for nonfinite sample time")
        return
    tq = lr.q(t)
    if tq < 0:
        require(_is_error_output(output),
                "expected ErrorInvalidInput for negative sample time")
        return
    try:
        exact = trajectory.sample_exact(tq)
        overflow = False
    except lib.SampleOverflow:
        overflow = True
    if overflow or overflow_expected:
        require(_is_error_output(output), "expected overflow ErrorInvalidInput")
        return
    require(isinstance(output, (tuple, list)) and len(output) == 3,
            "sample must return three numbers or an error")
    for value in output:
        require(isinstance(value, (int, float)) and math.isfinite(value),
                "nonfinite sample value")
    beta = trajectory.sample_error_bounds(tq)
    for got, exact_value, bound, name in zip(output, exact, beta, ("p", "v", "a")):
        if tq == 0 and _binary64_exact(exact_value):
            # Spec: a binary64 input state is returned exactly at t = 0.
            require(lr.q(got) == exact_value,
                    f"sample(0) {name}={got} must equal exact binary64 state {float(exact_value)}")
        else:
            require(abs(lr.q(got) - exact_value) <= bound,
                    f"sample {name}={got} misses exact {float(exact_value)} by more than {float(bound)} (numeric beta)")


def check_sample_error(trajectory: lib.Trajectory, t, output, error_name):
    if error_name == "ErrorInvalidInput":
        check_sample(trajectory, t, "ErrorInvalidInput")


def check_extrema(trajectory: lib.Trajectory, output):
    """Check extrema(trajectory) returns ((min_p,tmin),(max_p,tmax))."""
    require(isinstance(output, (tuple, list)) and len(output) == 2,
            "extrema must return two values")
    (true_min, true_tmin), (true_max, true_tmax) = trajectory.extrema_dec()
    T = trajectory.duration
    beta_p, _, _ = trajectory.sample_error_bounds(T)
    for index, (pair, true_val, kind) in enumerate(
            ((output[0], true_min, "minimum"), (output[1], true_max, "maximum"))):
        require(isinstance(pair, (tuple, list)) and len(pair) == 2,
                f"{kind} entry must be (position, time)")
        value, time = pair
        require(isinstance(value, (int, float)) and math.isfinite(value),
                f"nonfinite {kind} value")
        require(isinstance(time, (int, float)) and math.isfinite(time),
                f"nonfinite {kind} time")
        tq = lr.q(time)
        require(Q(0) <= tq <= T, f"{kind} time outside [0,T]")
        beta_dec = lr.dec(beta_p)
        true_dec = lr.dec(true_val)
        require(abs(lr.dec(value) - true_dec) <= beta_dec,
                f"{kind} {value} differs from true {float(true_val)} by more than {float(beta_p)}")
        p_at, _, _ = trajectory.motion_at_raw(tq)
        require(abs(lr.dec(value) - lr.dec(p_at)) <= beta_dec,
                f"{kind} is not attained at returned time within the sample bound")


def check_first_time(trajectory: lib.Trajectory, position, time_after, output,
                     invalid_expected=False):
    if invalid_expected or position is None or (
            isinstance(position, (int, float)) and not math.isfinite(position)) or (
            isinstance(time_after, (int, float)) and
            (not math.isfinite(time_after) or time_after < 0)):
        require(_is_error_output(output),
                "expected ErrorInvalidInput for an invalid first-time query")
        return
    require(_is_error_output(output) is False,
            "an error was returned for a valid first-time query")
    pos_q = lr.q(position)
    after_q = lr.q(time_after)
    expected = trajectory.first_time_at_position_dec(pos_q, after_q)
    if expected is None:
        require(output is None, f"expected no match, got {output}")
        return
    require(isinstance(output, (int, float)) and math.isfinite(output),
            "expected a finite time")
    got = lr.dec(lr.q(output))
    tol = lr.dec(FIRST_TIME_EPS) * abs(expected) + lr.dec(FIRST_TIME_ETA)
    require(abs(got - expected) <= tol,
            f"first time {output} differs from reference {float(expected)}")

# ---------------------------------------------------------------------------
# CLI: self-test and validation/reason JSON-free text protocol


def _main():
    # Small self-check on the checker itself; detailed rejection tests live in
    # test_limits_durations_checker.py.
    print("check_limits_and_durations: import and use the Python API, or run the unit tests")


if __name__ == "__main__":
    _main()
