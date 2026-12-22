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

EXACT vs NUMERIC: the state machine (recalculation, exact k*delta time,
Finished count/exact time, unchanged controller on error, t_min/rest choice
branch conditions, validation reasons) is exact over Fractions.  Sampling
error bounds beta, endpoint E, first-time epsilon/eta, general position-jerk
duration constants, recovery durations and the solver limit allowance are
proof targets not fixed numerically by the specs; the checker's constants for
them are explicit numeric tolerances (see check_limits_and_durations.py).
Recovery remains a numerical optimum (CasADi + Decimal polish).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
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


def check_controller_step(controller: lib.Controller, input_spec: lib.InputSpec, output):
    """Advance the reference controller one step and check output strictly.

    The reference trajectory is the one the reference planner chooses.  The
    spec leaves the motion shape at a non-minimal duration free; tests that
    compare traces use the reference choice, and the state check allows the
    spec's sample error bounds around its exact state.
    """
    before = (controller.trajectory, controller.cycle,
              controller.last_calculation_input, controller.last_returned_state,
              controller.last_sample_exact_time)
    ref = controller.update(input_spec)
    code = _output_field(output, "code")
    require(code == ref.code,
            f"result code {code} differs from {ref.code} ({ref.status})")
    if ref.code < 0:
        after = (controller.trajectory, controller.cycle,
                 controller.last_calculation_input, controller.last_returned_state,
                 controller.last_sample_exact_time)
        if before != after:
            raise Unjudged("reference controller mutated on error (checker self-check failed)")
        # On error no state/trajectory output is meaningful; flags must not
        # claim a new successful calculation.
        new_calc = _output_field(output, "new_calculation")
        require(new_calc is False, "an error must report new_calculation = false")
        return
    new_calc = _output_field(output, "new_calculation")
    require(new_calc is ref.new_calculation,
            f"new_calculation {new_calc} differs from {ref.new_calculation}")
    time_val = _output_field(output, "time")
    require(isinstance(time_val, (int, float)) and math.isfinite(time_val),
            "nonfinite report time")
    expected_time = lr.q(ref.time)
    require(lr.q(time_val) == expected_time,
            f"time {time_val} differs from exact rounded k*delta {ref.time}")
    finished = _output_field(output, "finished")
    require(finished is ref.finished,
            f"finished {finished} differs from {ref.finished}")
    state = _output_field(output, "state")
    require(isinstance(state, (tuple, list)) and len(state) == 3,
            "successful step must return a three-component state")
    for value in state:
        require(isinstance(value, (int, float)) and math.isfinite(value),
                "nonfinite sampled state")
    # Compare against the exact state of the reference trajectory at k*delta.
    traj = ref.trajectory
    assert traj is not None
    exact_time = controller.last_sample_exact_time
    exact_state = traj.exact_state_at(exact_time, for_sampling=True)
    beta = traj.sample_error_bounds(exact_time)
    for got, ex, bound, name in zip(state, exact_state, beta, ("p", "v", "a")):
        require(abs(lr.q(got) - ex) <= bound,
                f"loop state {name}={got} misses exact {float(ex)} by more than {float(bound)} (numeric beta)")
    ind = _output_field(output, "independent_min_durations")
    if ind is not None:
        require(isinstance(ind, (list, tuple)) and len(ind) == 1,
                "one-axis independent_min_durations must have one entry")
        val = ind[0]
        require(isinstance(val, (int, float)) and math.isfinite(val) and val >= 0,
                "invalid independent_min_durations entry")
        exp_list = ref.independent_min_durations
        if exp_list is not None:
            exp = lr.q(exp_list[0])
            prob = input_spec.to_problem()
            constants = cl.row_duration_constants(prob)
            eps, eta = constants if constants is not None else (cl.DURATION_EPS, cl.DURATION_ETA)
            require(abs(lr.q(val) - exp) <= eps * exp + eta,
                    f"independent_min_durations {val} differs from {float(exp)}")
    # Optional trajectory-level reports.  The reported duration is the real
    # phase sum T = sum(d) per the trajectory definition.
    out_duration = _output_field(output, "duration")
    if out_duration is not None:
        require(isinstance(out_duration, (int, float)) and math.isfinite(out_duration),
                "nonfinite trajectory duration")
        T_eff = traj.duration
        require(abs(lr.q(out_duration) - T_eff) <=
                cl.LIMIT_ALLOWANCE * max(T_eff, Q(1, 10**300)) + cl.DURATION_ETA,
                f"trajectory duration {out_duration} differs from the exact phase sum {float(T_eff)}")
    out_k = _output_field(output, "k")
    if out_k is not None:
        require(traj.discrete_k is not None and int(out_k) == int(traj.discrete_k),
                f"discrete count {out_k} differs from exact {traj.discrete_k}")
    out_t_r = _output_field(output, "t_r")
    if out_t_r is not None:
        require(abs(lr.q(out_t_r) - traj.recovery_time) <=
                cl.RECOVERY_EPS * max(Q(1), abs(traj.recovery_time)) + cl.RECOVERY_ETA,
                f"reported T_r {out_t_r} differs from {float(traj.recovery_time)}")
    kept = _output_field(output, "kept_rest")
    if kept is not None:
        require(bool(kept) is traj.kept_rest,
                f"kept_rest {kept} differs from {traj.kept_rest}")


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
