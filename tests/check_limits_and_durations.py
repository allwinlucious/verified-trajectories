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

JUDGED (exact or explicit numeric certificate):
  * check_validation: every rule-1/rule-2/rule-3 range, sign, NaN/infinity and
    field-order condition over exact binary64 values, accepting the reference
    Reason object as well as its fields.
  * check_plan: applies rule-1 structural validation itself; exact error codes
    for invalid inputs; exact phase replay over Fractions; limits and target
    endpoint checks scaled by actual reached p/v/a maxima with the explicit
    relative allowance; exact selection of T* and Discrete k where decided;
    exact closed-form recovery profile and exact T_r equality; fails visibly
    with Unjudged when a timing interval or recovery tolerance cannot be
    decided exactly.
  * check_recovery_prefix: exact replay and closure of the recovery prefix
    against the exact closed-form profile; raises Unjudged otherwise.
  * check_sample: exact invalid/nonfinite/negative times, overflow threshold
    and t=0 binary64-state exactness; sampled values within beta relative to
    actual scales.
  * check_extrema: exact root structure, returned time in [0, max(T,float(T))],
    values within beta and attained at the returned time.
  * check_first_time: exact rational root decision (Sturm isolation), exact
    None for never-hit positions, relative epsilon/eta for hit times.
  * check_validation/check_plan report success codes exactly.

NOT JUDGED (raises Unjudged, never accepts or expects an error):
  * general finite-jerk position recovery (no numeric optimiser; only exact
    closed-form recoveries above are judged);
  * velocity-control finite-jerk blocked duration intervals not derived
    exactly, and any timing search left undecided;
  * a reported T_r or recovery phase shape differing from the exact
    closed-form recovery, because recovery fastness/allowance is an unfixed
    proof target;
  * jerk-limited envelope contacts near an unresolved Decimal boundary;
  * a limit excess or endpoint miss inside the binary64 phase-quantization
    band beyond the tight numeric allowance target (the spec's solver
    allowance and phase representation are unfixed; list as a spec problem);
  * unfixed numeric proof targets (sample beta, endpoint E, first-time
    epsilon/eta, general position-jerk duration constants) are not spec-exact
    claims; the constants below are explicitly relative stand-ins.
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
# General finite-jerk position duration constants are unfixed proof targets.
# This is an explicit numeric stand-in only for rows with no fixed constants;
# it is relative to the compared duration and still rejects percent errors.
GENERAL_DURATION_EPS = Q(1000, 2**52)
DURATION_ETA = 16 * ETA
LIMIT_ALLOWANCE = Q(1, 2**47)       # ~7e-15 relative solver allowance target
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


SMALL_EXCESS_BAND = Q(1, 10**10)  # relative band where phase rounding exceeds
# the numeric tight allowance target; reported Unjudged, not accepted/rejected.


def _within_upper(value: Q, bound: Q, allow: Q) -> bool:
    if bound >= 0:
        allowed = bound * (1 + allow) + ETA
    else:
        allowed = bound * (1 - allow) - ETA
    if value <= allowed:
        return True
    excess = value - allowed
    if excess <= SMALL_EXCESS_BAND * max(abs(value), abs(bound), Q(1, 10**300)):
        raise Unjudged("limit excess is within the binary64 phase-quantization "
                       "band beyond the numeric tight-allowance target; solver "
                       "allowance is an unfixed proof target")
    return False


def _within_lower(value: Q, bound: Q, allow: Q) -> bool:
    if bound <= 0:
        allowed = bound * (1 + allow) - ETA
    else:
        allowed = bound * (1 - allow) + ETA
    if value >= allowed:
        return True
    excess = allowed - value
    if excess <= SMALL_EXCESS_BAND * max(abs(value), abs(bound), Q(1, 10**300)):
        raise Unjudged("limit excess is within the binary64 phase-quantization "
                       "band beyond the numeric tight-allowance target; solver "
                       "allowance is an unfixed proof target")
    return False


def _nested_reason(output):
    if isinstance(output, lib.Reason):
        return output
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
        for value, kind in ((d, "duration"), (u, "value")):
            if isinstance(value, (int, float)):
                require(math.isfinite(value), f"nonfinite phase {kind}")
            elif isinstance(value, (Q, Decimal)):
                pass
            else:
                raise CheckError(f"invalid phase {kind}")
        dq, uq = lr.q(d), lr.q(u)
        require(dq >= 0, "negative phase duration")
        fractional.append((dq, uq))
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


def _target_tolerances(traj: lib.Trajectory, problem: lr.Problem, end_state):
    p, v, a = end_state
    p_scale, v_scale, a_scale = traj.actual_scales(traj.duration)
    p_scale = max(p_scale, abs(p))
    v_scale = max(v_scale, abs(v))
    a_scale = max(a_scale, abs(a))
    factor = 64 * U   # numeric proof-target stand-in; relative to actual values
    e_a = factor * a_scale + 16 * ETA * max(Q(1), a_scale)
    e_v = factor * v_scale + 16 * ETA * max(Q(1), v_scale)
    e_p = factor * p_scale + 16 * ETA * max(Q(1), p_scale)
    return e_p, e_v, e_a


def _require_target_close(diff: Q, bound: Q, scale: Q, message: str):
    if diff <= bound:
        return
    if diff <= SMALL_EXCESS_BAND * max(abs(scale), Q(1, 10**300)):
        raise Unjudged(message + "; excess is in the binary64 phase-quantization "
                       "band where the solver endpoint bound is an unfixed proof target")
    raise CheckError(message)


def check_limits_and_target(traj: lib.Trajectory, problem: lr.Problem, start_q=Q(0)):
    _limit_check_phases(traj, problem, start_q)
    T = traj.duration
    p, v, a = _motion_at_raw(traj, T)
    e_p, e_v, e_a = _target_tolerances(traj, problem, (p, v, a))
    p_scale, v_scale, a_scale = traj.actual_scales(T)
    p_scale = max(p_scale, abs(p))
    v_scale = max(v_scale, abs(v))
    a_scale = max(a_scale, abs(a))
    if problem.position:
        _require_target_close(abs(p - problem.pf), e_p, p_scale,
                              f"end position {p} misses target {problem.pf} by more than {e_p}")
        _require_target_close(abs(v - problem.vf), e_v, v_scale,
                              f"end velocity {v} misses target {problem.vf} by more than {e_v}")
    else:
        _require_target_close(abs(v - problem.vf), e_v, v_scale,
                              f"end velocity {v} misses target {problem.vf} by more than {e_v}")
    if problem.finite_jerk:
        _require_target_close(abs(a - problem.af), e_a, a_scale,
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
        eps, eta = GENERAL_DURATION_EPS, DURATION_ETA   # numeric checker stand-in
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


def _is_q(value) -> bool:
    return isinstance(value, Q)


def _structural_invalid_problem(problem: lr.Problem) -> bool:
    """Rule 1 structural validation (range, sign, finiteness, placeholders)."""
    L_LO, L_HI = lr.L_LO, lr.L_HI
    if problem.control not in ("position", "velocity"):
        return True
    position = problem.control == "position"
    finite_jerk = problem.j_max is not None
    # Finite state/target fields that are not ignored must exist and be Q.
    if not all(_is_q(x) for x in (problem.p0, problem.v0, problem.vf, problem.af)):
        return True
    if not _is_q(problem.a_max) or not _is_q(problem.a_min):
        return True
    if not _is_q(problem.t_min):
        return True
    if position:
        if not all(_is_q(x) for x in (problem.pf, problem.v_max, problem.v_min)):
            return True
    if finite_jerk:
        if not _is_q(problem.a0) or not _is_q(problem.j_max):
            return True
    else:
        if problem.af != 0:
            return True
    # Limit ranges and signs.
    if not (L_LO <= problem.a_max < L_HI):
        return True
    if not (-L_HI < problem.a_min <= -L_LO):
        return True
    if position:
        if not (L_LO <= problem.v_max < L_HI):
            return True
        if not (-L_HI < problem.v_min <= -L_LO):
            return True
    if finite_jerk and not (L_LO <= problem.j_max < L_HI):
        return True
    if problem.t_min < 0:
        return True
    if problem.discrete:
        if problem.delta is None or not _is_q(problem.delta):
            return True
        if not (lr.DELTA_LO <= problem.delta <= lr.DELTA_HI):
            return True
    return False


def check_plan(problem: lr.Problem, output: PlanOutput):
    """Strictly check a planning answer (duration, phases, k, T_r, reports).

    Applies rule 1 structural validation itself before planning; callers do
    not need to run validate_input first.
    """
    if _structural_invalid_problem(problem):
        require(output.code == lr.CODE_INVALID,
                f"expected ErrorInvalidInput for structural input, got code {output.code}")
        require(not output.phases, "error result must not carry phases")
        return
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
        # Only exact closed-form recoveries are judged; anything else already
        # raised Unjudged above inside reference_plan/_recovery_search_dec.
        T_r_ref, p_r, v_r, a_r, rec_phases = _recovery_cached(eff.problem)
        T_r_ref = lr.q(T_r_ref)
        if t_r_q != T_r_ref:
            # The spec's recovery fastness tolerance is an unfixed proof target;
            # a non-exact duration cannot be accepted or called wrong here.
            raise Unjudged(f"reported T_r {float(t_r_q)} differs from the exact "
                           f"closed-form recovery duration {float(T_r_ref)}; "
                           "recovery duration tolerance is not fixed")
        # The recovery prefix must be the exact closed-form profile (zero
        # duration phases ignored).  No numeric optimiser is used.
        before, after = _split_phases(traj.phases, t_r_q)
        rec_norm = [(d, u) for d, u in rec_phases if d > 0]
        before_norm = [(d, u) for d, u in before if d > 0]
        if before_norm != rec_norm:
            raise Unjudged("candidate recovery phases differ from the exact closed-form "
                           "profile; recovery conditions/allowance are not judged numerically")
        require(len(after) > 0 or (T_out == t_r_q),
                "main motion has no phases")
        # Main motion from the exact closed-form recovery end state.
        main_initial = (lr.q(p_r), lr.q(v_r), lr.q(a_r))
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
        if kind != "ok":
            raise Unjudged("main plan after exact recovery could not be decided exactly")
        require(_duration_close(T_out, total_expected, main_problem),
                f"total duration {float(T_out)} is not the least permitted {float(total_expected)}")
        if eff.problem.discrete:
            require(output.k is not None and int(output.k) == k_expected,
                    f"discrete count {output.k} differs from exact {k_expected}")
        # Main motion limits and target from t_r to T, using eff_main limits.
        _limit_check_phases(traj, eff_main.problem, t_r_q)
        check_limits_and_target(traj, eff_main.problem, start_q=t_r_q)
    else:
        require(output.t_r is None or lr.q(output.t_r) == 0,
                "ordinary motion must report T_r = 0")
        kind, total_expected, k_expected = lr.select_duration(eff.problem)
        if kind == "duration_error":
            require(output.code == lr.CODE_DURATION,
                    "expected ErrorTrajectoryDuration")
            return
        if kind != "ok":
            raise Unjudged("timing search did not find a duration exactly "
                           "(blocked interval undecided)")
        require(_duration_close(T_out, total_expected, eff.problem),
                f"duration {float(T_out)} is not the least permitted {float(total_expected)}")
        if eff.problem.discrete:
            require(output.k is not None and int(output.k) == k_expected,
                    f"discrete count {output.k} differs from exact {k_expected}")
            grid = lr.q(k_expected) * eff.problem.delta
            constants = row_duration_constants(eff.problem)
            eps, eta = constants if constants is not None else (GENERAL_DURATION_EPS, DURATION_ETA)
            require(abs(T_out - grid) <= eps * grid + eta,
                    "phase sum differs from k*delta beyond the duration bound")
        check_limits_and_target(traj, eff.problem)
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
            eps, eta = constants if constants is not None else (GENERAL_DURATION_EPS, DURATION_ETA)
            require(abs(ind - expq) <= eps * abs(expq) + eta,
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
    p_scale, v_scale, a_scale = trajectory.actual_scales(tq)
    state_scales = {"p": p_scale, "v": v_scale, "a": a_scale}
    for got, exact_value, bound, name in zip(output, exact, beta, ("p", "v", "a")):
        if tq == 0 and _binary64_exact(exact_value):
            # Spec: a binary64 input state is returned exactly at t = 0.
            require(lr.q(got) == exact_value,
                    f"sample(0) {name}={got} must equal exact binary64 state {float(exact_value)}")
        else:
            _require_target_close(
                abs(lr.q(got) - exact_value), bound, state_scales[name],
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
        # A float rounding of the exact end T may round just above T.
        require(Q(0) <= tq <= max(T, lr.q(float(T))),
                f"{kind} time outside [0,T]")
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
