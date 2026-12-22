"""Reference checker for the online control loop of spec/library-and-online-loop.md.

Public Python API:
  StepOutput
  check_validation(inputs, switches, output)
  check_controller_step(controller, input_spec, output)
  check_controller_trace(delta, inputs, outputs)
  check_sample(trajectory, t, output)
  check_extrema(trajectory, output)
  check_first_time(trajectory, position, time_after, output)

Each function raises CheckError when an answer definitely breaks the spec,
Unjudged when the reference cannot decide or does not support the case, and
returns normally when the answer matches the checked reference.

JUDGED:
  * check_validation/sample/extrema/first_time: the same exact and relative
    rules as check_limits_and_durations.py.
  * check_controller_step: requires and replays the candidate's own returned
    StepOutput.trajectory and checks it with check_plan's rules; derives state,
    Working-Finished code, exact k*delta time, discrete cycle k and
    independent_min_durations from that candidate trajectory; verifies
    no-recalculation returns the same stored trajectory; verifies kept rest
    is exactly the stored remaining tail and its exact remaining T_r;
    verifies fresh plans with check_plan; checks unchanged controller state on
    error and overwrites state from the accepted candidate trajectory.
  * check_controller_trace: the same step rules across a delta trace.

NOT JUDGED (raises Unjudged, never accepts or expects an error):
  * general finite-jerk position recovery (no numeric optimiser; only exact
    closed-form recoveries are judged), undecided finite-jerk velocity
    blocked intervals, unresolved jerk-limited envelope contacts;
  * a reported T_r or recovery phase shape differing from the exact
    closed-form recovery (recovery epsilon_r/eta_r is an unfixed proof
    target);
  * limit excesses or endpoint misses inside the binary64 phase-quantization
    band beyond the numeric tight allowance target;
  * unfixed spec proof targets (sample beta, endpoint E, first-time
    epsilon/eta, general position-jerk duration constants, solver limit
    allowance) are checked only with explicitly stated relative stand-ins;
    the spec's phase representation/allowance for long cruises is an open
    spec problem.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from fractions import Fraction as Q
from typing import Optional

import check_limits_and_durations as cl
import library_reference as lib
import limits_reference as lr

CheckError = cl.CheckError
Unjudged = cl.Unjudged
require = cl.require


@dataclass
class StepOutput:
    code: int
    new_calculation: bool
    time: float
    state: Optional[tuple] = None
    finished: bool = False
    independent_min_durations: Optional[list] = None
    trajectory: Optional[lib.Trajectory] = None
    # optional extra report fields a CLI may include
    duration: Optional[float] = None
    k: Optional[int] = None
    t_r: Optional[float] = None
    kept_rest: Optional[bool] = None


def check_validation(inputs, check_current: bool, check_target: bool, output):
    cl.check_validation(inputs, check_current, check_target, output)


def check_sample(trajectory, t, output, overflow_expected=False):
    cl.check_sample(trajectory, t, output, overflow_expected)


def check_extrema(trajectory, output):
    cl.check_extrema(trajectory, output)


def check_first_time(trajectory, position, time_after, output, invalid_expected=False):
    cl.check_first_time(trajectory, position, time_after, output, invalid_expected)


def _output_field(output, name, default=None):
    if isinstance(output, dict):
        return output.get(name, default)
    return getattr(output, name, default)


def _canonical_phases(phases):
    out = []
    for d, u in phases:
        dq, uq = lr.q(d), lr.q(u)
        if dq == 0:
            continue
        if out and out[-1][1] == uq:
            out[-1] = (out[-1][0] + dq, uq)
        else:
            out.append((dq, uq))
    return out


def _check_rest_same(candidate: lib.Trajectory, expected_rest: lib.Trajectory):
    require(candidate.control == expected_rest.control, "rest control differs")
    require(candidate.j_max == expected_rest.j_max, "rest j_max differs")
    require(candidate.initial == expected_rest.initial, "rest initial state differs")
    require(_canonical_phases(candidate.phases) ==
            _canonical_phases(expected_rest.phases), "rest phases differ from stored tail")
    require(candidate.target_v == expected_rest.target_v and
            candidate.target_af == expected_rest.target_af and
            candidate.target_p == expected_rest.target_p,
            "rest target differs")
    require(candidate.discrete_k == expected_rest.discrete_k,
            "rest discrete count differs")
    require(candidate.recovery_time == expected_rest.recovery_time,
            "rest remaining recovery time differs")


def check_controller_step(controller: lib.Controller, input_spec: lib.InputSpec, output):
    """Advance the loop state machine and judge the candidate's own trajectory.

    The candidate trajectory is replayed and checked with check_plan's rules
    (for fresh plans) or verified as the exact tail of the stored trajectory
    (for a kept rest).  State, finished status, time and reports are then
    derived from the candidate's own trajectory, not from the reference's
    particular allowed motion shape.
    """
    before_traj = controller.trajectory
    before_cycle = controller.cycle
    before_input = controller.last_calculation_input
    before_state = controller.last_returned_state
    before_time = controller.last_sample_exact_time
    normalized = controller._normalize_input(input_spec)
    if before_input is not None and before_state is not None:
        expected_before = replace(before_input, p0=before_state[0],
                                  v0=before_state[1], a0=before_state[2])
    else:
        expected_before = None
    recalc = (before_traj is None or expected_before is None or
              not normalized.expected_matches(expected_before))
    stored = (before_traj is not None and before_state is not None and
              controller._same_state_as_last_sample(normalized))
    ignore_t_min = False
    if stored and before_input is not None:
        same_control = before_input.control == normalized.control
        same_target = (controller._active_target(before_input) ==
                       controller._active_target(normalized))
        tmin_not_raised = lr.q(normalized.t_min) <= lr.q(before_input.t_min)
        ignore_t_min = same_control and same_target and tmin_not_raised

    before_snapshot = (controller.trajectory, controller.cycle,
                       controller.last_calculation_input, controller.last_returned_state,
                       controller.last_sample_exact_time)
    ref = controller.update(input_spec)
    code = _output_field(output, "code")
    if ref.code < 0:
        require(code == ref.code,
                f"result code {code} differs from {ref.code} ({ref.status})")
        after_snapshot = (controller.trajectory, controller.cycle,
                          controller.last_calculation_input, controller.last_returned_state,
                          controller.last_sample_exact_time)
        if before_snapshot != after_snapshot:
            raise Unjudged("reference controller mutated on error (checker self-check failed)")
        new_calc = _output_field(output, "new_calculation")
        require(new_calc is False, "an error must report new_calculation = false")
        return

    require(code in (lr.CODE_WORKING, lr.CODE_FINISHED),
            f"expected Working/Finished success, got code {code}")
    new_calc = _output_field(output, "new_calculation")
    require(new_calc is recalc,
            f"new_calculation {new_calc} differs from {recalc}")
    new_cycle = 1 if recalc else before_cycle + 1
    exact_time = lr.q(new_cycle) * controller.delta
    time_val = _output_field(output, "time")
    require(isinstance(time_val, (int, float)) and math.isfinite(time_val),
            "nonfinite report time")
    expected_time = float(exact_time)
    require(lr.q(time_val) == lr.q(expected_time),
            f"time {time_val} differs from exact rounded k*delta {expected_time}")

    candidate = _output_field(output, "trajectory")
    if not isinstance(candidate, lib.Trajectory):
        raise CheckError("successful loop step must carry the returned trajectory")

    expected_rest = ref.trajectory is not None and ref.trajectory.kept_rest
    if bool(candidate.kept_rest) is not expected_rest:
        require(False, f"kept_rest choice {candidate.kept_rest} differs from "
                       f"expected {expected_rest}")
    if not recalc:
        # No new calculation: the candidate must return the same stored
        # trajectory (its own previous trajectory), not the reference's shape.
        _check_rest_same(candidate, before_traj)
    elif expected_rest:
        _check_rest_same(candidate, ref.trajectory)
    else:
        base_prob = normalized.to_problem()
        if stored:
            x = before_traj.exact_state_at(before_time, for_sampling=True)
        else:
            x = (base_prob.p0, base_prob.v0,
                 base_prob.a0 if base_prob.finite_jerk else Q(0))
        plan_problem = replace(
            base_prob,
            p0=x[0], v0=x[1],
            a0=(x[2] if base_prob.finite_jerk else None),
        )
        if ignore_t_min:
            plan_problem = replace(plan_problem, t_min=Q(0))
        # Candidate initial state/targets must be the calculation's planning
        # state and target.
        require(candidate.control == plan_problem.control and
                candidate.j_max == plan_problem.j_max,
                "candidate trajectory control/j_max differs from calculation")
        if plan_problem.finite_jerk:
            require(candidate.initial == (x[0], x[1], x[2]),
                    "candidate trajectory initial state differs from planning state")
        else:
            require(candidate.initial[0] == x[0] and candidate.initial[1] == x[1],
                    "candidate trajectory initial p/v differs from planning state")
        require(candidate.target_v == plan_problem.vf and
                candidate.target_af == (plan_problem.af if plan_problem.finite_jerk else Q(0)),
                "candidate trajectory target velocity/acceleration differs")
        if plan_problem.position:
            require(candidate.target_p == plan_problem.pf,
                    "candidate trajectory target position differs")
        plan_out = cl.PlanOutput(
            code=code,
            phases=list(candidate.phases),
            duration=None,
            k=candidate.discrete_k,
            t_r=(candidate.recovery_time if candidate.recovery_time != 0 else None),
            independent_min_duration=None,
        )
        cl.check_plan(plan_problem, plan_out)

    # Derive sample, finished and code from the candidate's own trajectory.
    try:
        p_exact, v_exact, a_exact = candidate.sample_exact(exact_time)
    except lib.SampleOverflow as exc:
        raise CheckError("successful loop step sample overflows") from exc
    state = _output_field(output, "state")
    require(isinstance(state, (tuple, list)) and len(state) == 3,
            "successful step must return a three-component state")
    cl.check_sample(candidate, exact_time, state)
    if candidate.discrete_k is not None:
        finished = new_cycle >= int(candidate.discrete_k)
    else:
        finished = exact_time >= candidate.duration
    derived_code = lr.CODE_FINISHED if finished else lr.CODE_WORKING
    require(code == derived_code,
            f"result code {code} differs from {derived_code} derived from the "
            "candidate's own trajectory/cycle count")
    out_finished = _output_field(output, "finished")
    require(out_finished is finished,
            f"finished {out_finished} differs from {finished}")

    ind = _output_field(output, "independent_min_durations")
    require(ind is not None and isinstance(ind, (list, tuple)) and len(ind) == 1,
            "successful step must report one independent_min_durations entry")
    val = ind[0]
    require(isinstance(val, (int, float)) and math.isfinite(val) and val >= 0,
            "invalid independent_min_durations entry")
    exp_list = ref.independent_min_durations
    if exp_list is not None:
        exp = lr.q(exp_list[0])
        constants = cl.row_duration_constants(normalized.to_problem())
        eps, eta = constants if constants is not None else (cl.GENERAL_DURATION_EPS, cl.DURATION_ETA)
        require(abs(lr.q(val) - exp) <= eps * abs(exp) + eta,
                f"independent_min_durations {val} differs from {float(exp)}")

    out_duration = _output_field(output, "duration")
    if out_duration is not None:
        require(isinstance(out_duration, (int, float)) and math.isfinite(out_duration),
                "nonfinite trajectory duration")
        T_eff = candidate.duration
        require(abs(lr.q(out_duration) - T_eff) <=
                cl.LIMIT_ALLOWANCE * max(abs(T_eff), Q(1, 10**300)) + cl.DURATION_ETA,
                f"trajectory duration {out_duration} differs from the exact phase sum {float(T_eff)}")
    out_k = _output_field(output, "k")
    if out_k is not None:
        require(candidate.discrete_k is not None and int(out_k) == int(candidate.discrete_k),
                f"discrete count {out_k} differs from {candidate.discrete_k}")
    out_t_r = _output_field(output, "t_r")
    if out_t_r is not None:
        if lr.q(out_t_r) != lr.q(candidate.recovery_time):
            raise Unjudged("reported T_r differs from the candidate trajectory's "
                           "exact recovery time; recovery tolerance is unfixed")
    kept = _output_field(output, "kept_rest")
    if kept is not None:
        require(bool(kept) is bool(candidate.kept_rest),
                f"kept_rest {kept} differs from {candidate.kept_rest}")

    # Make the reference state machine continue from the accepted candidate
    # trajectory and its returned sample (so the next step judges against the
    # candidate's own stored trajectory).
    controller.trajectory = candidate
    controller.cycle = new_cycle
    if recalc:
        controller.last_calculation_input = normalized
    controller.last_returned_state = tuple(state)
    controller.last_sample_exact_time = exact_time
    if candidate.independent_min_duration is None and ref.trajectory is not None:
        candidate.independent_min_duration = ref.trajectory.independent_min_duration
    if candidate.effective_bounds is None and ref.trajectory is not None:
        candidate.effective_bounds = ref.trajectory.effective_bounds
def check_controller_trace(delta: float, inputs, outputs):
    """Check a whole sequence of controller updates for one controller."""
    controller = lib.Controller(delta)
    require(len(inputs) == len(outputs), "input/output trace length mismatch")
    for step, (inp, out) in enumerate(zip(inputs, outputs)):
        try:
            check_controller_step(controller, inp, out)
        except CheckError as exc:
            raise CheckError(f"step {step}: {exc}") from exc
        except Unjudged as exc:
            raise Unjudged(f"step {step}: {exc}") from exc
