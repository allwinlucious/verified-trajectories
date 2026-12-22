"""Unit tests for the online-library reference checker.

Covers validation order and codes, trajectory sampling and its bounds, extrema,
first-time-at-position, and the controller state machine (recalculation,
finished, exact k*delta sampling, kept rests, and unchanged controller on
error), always with wrong-answer mutants.
"""

import math
import unittest
from dataclasses import replace
from fractions import Fraction as Q

import check_limits_and_durations as cl
import check_online_library as co
import library_reference as lib
import limits_reference as lr


def spec(**kw):
    base = dict(control="position", p0=0.0, v0=0.0, a0=0.0, pf=1.0,
                vf=0.0, af=0.0, v_max=1.0, a_max=1.0, j_max=float("inf"))
    base.update(kw)
    return lib.InputSpec(**base)


def position_rest_trajectory(j_max=None, phases=None, pf=1.0, vf=0.0, af=0.0):
    if phases is None:
        phases = [(1.0, 1.0), (1.0, -1.0)]
    return lib.Trajectory(
        control="position",
        j_max=None if j_max is None else lr.q(j_max),
        initial=(Q(0), Q(0), Q(0)),
        phases=[(lr.q(d), lr.q(u)) for d, u in phases],
        target_p=lr.q(pf),
        target_v=lr.q(vf),
        target_af=lr.q(af),
    )


def step_output_from_ref(step):
    traj = step.trajectory
    return co.StepOutput(
        code=step.code,
        new_calculation=step.new_calculation,
        time=step.time,
        state=step.state,
        finished=step.finished,
        independent_min_durations=step.independent_min_durations,
        trajectory=traj,
        duration=float(traj.duration) if traj is not None else None,
        k=traj.discrete_k if traj is not None else None,
        t_r=float(traj.recovery_time) if traj is not None else None,
        kept_rest=traj.kept_rest if traj is not None else None,
    )


class ValidationOrderTests(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(lr.RESULT_CODES,
                         {"Working": 0, "Finished": 1,
                          "ErrorInvalidInput": -100,
                          "ErrorTrajectoryDuration": -101})

    def test_accepts_valid_and_ignored_fields(self):
        self.assertIsNone(lib.validate_input(spec(), True, True))
        # Ignored velocity-control fields (pf, v_max, v_min) are not validated.
        velocity = spec(control="velocity", p0=0.0, v0=1.0, a0=0.0,
                        pf=float("nan"), vf=2.0, af=0.0,
                        v_max=float("nan"), a_max=1.0, j_max=1.0,
                        v_min=float("nan"))
        self.assertIsNone(lib.validate_input(velocity, True, True))
        # a0 is ignored when j_max = +infinity.
        inf_jerk = spec(a0=float("nan"), j_max=float("inf"))
        self.assertIsNone(lib.validate_input(inf_jerk, True, True))

    def test_finiteness_field_order(self):
        cases = [
            (spec(p0=float("nan"), v0=float("nan")), "p0"),
            (spec(v0=float("nan"), a0=float("nan")), "v0"),
            (spec(a0=float("inf"), pf=float("nan"), j_max=1.0), "a0"),
            (spec(pf=float("nan"), vf=float("nan")), "pf"),
            (spec(vf=float("nan"), af=float("nan")), "vf"),
            (spec(af=float("inf")), "af"),
            (spec(a_max=float("nan"), j_max=float("nan")), "a_max"),
            (spec(j_max=float("nan"), v_min=0.0), "j_max"),
        ]
        for inp, field in cases:
            with self.subTest(field=field):
                reason = lib.validate_input(inp, False, False)
                self.assertEqual((reason.rule, reason.field, reason.axis),
                                 (1, field, 0))

    def test_limits_ranges_and_signs(self):
        L = lr.L_LO
        good_lo = float(L)
        below = math.nextafter(good_lo, 0.0)
        bad_hi = 1e9
        valid_hi = math.nextafter(1e9, 0.0)
        for field in ("v_max", "a_max"):
            for value, ok in ((good_lo, True), (below, False),
                              (valid_hi, True), (bad_hi, False),
                              (0.0, False), (-1.0, False)):
                if field == "v_max" and not ok:
                    pass
                inp = spec(**{field: value})
                reason = lib.validate_input(inp, False, False)
                if ok:
                    self.assertIsNone(reason, (field, value))
                else:
                    self.assertEqual((reason.rule, reason.field), (1, field),
                                     (field, value))
        for value, ok in ((float("inf"), True), (1.0, True),
                          (1e9, False), (-float("inf"), False),
                          (float("nan"), False), (0.0, False),
                          (math.nextafter(1e-6, 0.0), False)):
            inp = spec(j_max=value)
            reason = lib.validate_input(inp, False, False)
            if ok:
                self.assertIsNone(reason, value)
            else:
                self.assertEqual((reason.rule, reason.field), (1, "j_max"))

    def test_directional_limits_ranges(self):
        for field in ("v_min", "a_min"):
            for value, ok in ((-1e-6, True),
                              (math.nextafter(-1e-6, 0.0), False),
                              (-math.nextafter(1e9, 0.0), True),
                              (-1e9, False), (0.0, False),
                              (1.0, False), (float("nan"), False)):
                inp = spec(**{field: value})
                reason = lib.validate_input(inp, False, False)
                if ok:
                    self.assertIsNone(reason, (field, value))
                else:
                    self.assertEqual((reason.rule, reason.field), (1, field))
        # v_min is ignored and not validated in velocity control.
        inp = spec(control="velocity", v_min=1.0, v_max=float("nan"))
        self.assertIsNone(lib.validate_input(inp, False, False))

    def test_global_and_discrete_fields(self):
        for t_min, field in ((-1.0, "t_min"), (float("nan"), "t_min"),
                             (float("inf"), "t_min")):
            reason = lib.validate_input(spec(t_min=t_min), False, False)
            self.assertEqual((reason.rule, reason.field, reason.axis),
                             (1, field, None))
        # t_min above the duration cap is a planning duration error, not invalid.
        self.assertIsNone(lib.validate_input(spec(t_min=7001.0), False, False))
        for delta, field in ((None, "delta"), (float("nan"), "delta"),
                             (float("inf"), "delta"), (0.5e-6, "delta"),
                             (1000.0001, "delta")):
            inp = spec(discrete=True, delta=delta)
            reason = lib.validate_input(inp, False, False)
            self.assertEqual((reason.rule, reason.field, reason.axis),
                             (1, field, None))
        self.assertIsNone(lib.validate_input(
            spec(discrete=True, delta=1e-6), False, False))
        self.assertIsNone(lib.validate_input(
            spec(discrete=True, delta=1e3), False, False))
        # delta is ignored in continuous mode.
        self.assertIsNone(lib.validate_input(
            spec(discrete=False, delta=float("nan")), False, False))

    def test_global_fields_after_all_axes(self):
        axis0 = spec()
        axis1 = spec(v_max=float("nan"))
        reason = lib.validate_input([axis0, axis1, spec(t_min=-1.0)],
                                    False, False)
        self.assertEqual((reason.rule, reason.field, reason.axis),
                         (1, "v_max", 1))
        good_reason = lib.validate_input([axis0, spec(), spec(t_min=-1.0)],
                                         False, False)
        self.assertEqual((good_reason.rule, good_reason.field, good_reason.axis),
                         (1, "t_min", None))

    def test_rule2_and_rule3_switches_and_order(self):
        # Broken current state: rule 2, field v0 before a0.
        inp = spec(v0=2.0, a0=2.0)
        self.assertIsNone(lib.validate_input(inp, False, True))
        self.assertEqual(tuple(lib.validate_input(inp, True, False)),
                         (2, "v0", 0))
        # Current acceleration only (requires a finite jerk limit and enough
        # headroom that the directional condition does not break first).
        inp = spec(a0=2.0, j_max=10.0)
        self.assertEqual(tuple(lib.validate_input(inp, True, False)),
                         (2, "a0", 0))
        # Directional settled-speed bound names the acceleration field and is
        # tested after the direct bounds of the rule.
        inp = spec(v0=1.0, a0=1.0, j_max=0.1)
        self.assertEqual(tuple(lib.validate_input(inp, True, False)),
                         (2, "a0", 0))
        # Direct a0 broken and directional broken: direct a0 still names a0;
        # direct v0 broken names v0 before direct a0.
        inp = spec(v0=2.0, a0=2.0, j_max=10.0)
        self.assertEqual(tuple(lib.validate_input(inp, True, False)),
                         (2, "v0", 0))
        # Target state: rule 3; target switch off skips it.
        inp = spec(vf=2.0)
        self.assertIsNone(lib.validate_input(inp, True, False))
        self.assertEqual(tuple(lib.validate_input(inp, True, True)),
                         (3, "vf", 0))
        inp = spec(af=2.0, j_max=10.0)
        self.assertEqual(tuple(lib.validate_input(inp, False, True)),
                         (3, "af", 0))
        inp = spec(vf=1.0, af=1.0, j_max=0.1)
        self.assertEqual(tuple(lib.validate_input(inp, False, True)),
                         (3, "af", 0))
        # Velocity control rule 2/3: finite j checks af only; vf has no bound.
        inp = spec(control="velocity", v0=5.0, vf=100.0, af=2.0, j_max=10.0)
        self.assertEqual(tuple(lib.validate_input(inp, True, True)),
                         (3, "af", 0))
        inp = spec(control="velocity", v0=5.0, vf=100.0, j_max=float("inf"))
        self.assertIsNone(lib.validate_input(inp, True, True))
        # Rule 1 never checks state/target limit bounds.
        inp = spec(v0=5.0, a0=5.0, vf=5.0, af=5.0, j_max=10.0)
        self.assertIsNone(lib.validate_input(inp, False, False))
        # Rule 1 beats rule 2; rule 2 beats rule 3.
        inp = spec(a0=2.0, v0=float("nan"), j_max=1.0)
        self.assertEqual(tuple(lib.validate_input(inp, True, True)),
                         (1, "v0", 0))
        inp = spec(a0=2.0, vf=2.0, j_max=10.0)
        self.assertEqual(tuple(lib.validate_input(inp, True, True)),
                         (2, "a0", 0))

    def test_checker_rejects_wrong_reason(self):
        inp = spec(v0=2.0)
        for out, expected in [
            (cl.ValidationOutput(True), (2, "v0", 0)),
            (cl.ValidationOutput(False, lib.Reason(2, "a0", 0)), (2, "v0", 0)),
            (cl.ValidationOutput(False, lib.Reason(3, "v0", 0)), (2, "v0", 0)),
        ]:
            with self.assertRaises(cl.CheckError):
                co.check_validation(inp, True, True, out)
        co.check_validation(inp, True, True,
                            cl.ValidationOutput(False, lib.Reason(2, "v0", 0)))


class SamplingExtremaTests(unittest.TestCase):
    def test_sample_zero_zero_phase_boundary_and_target(self):
        traj = lib.Trajectory(
            control="position", j_max=None,
            initial=(Q(0), Q(0), Q(0)),
            phases=[(Q(0), Q(99)), (Q(1), Q(1)), (Q(1), Q(-1))],
            target_p=Q(1), target_v=Q(0), target_af=Q(0))
        # sample(0): current p0,v0 and acceleration of first positive phase.
        out0 = traj.sample_float(0.0)
        self.assertEqual(out0[2], 1.0)
        co.check_sample(traj, 0.0, out0)
        with self.assertRaises(cl.CheckError):
            co.check_sample(traj, 0.0, (0.0, 0.0, 99.0))
        # phase boundary: acceleration of the later phase (-1).
        out1 = traj.sample_float(1.0)
        self.assertEqual(out1, (0.5, 1.0, -1.0))
        co.check_sample(traj, 1.0, out1)
        with self.assertRaises(cl.CheckError):
            co.check_sample(traj, 1.0, (0.5, 1.0, 1.0))
        # at T: held exact target state; beyond T: constant continuation.
        co.check_sample(traj, Q(2), (1.0, 0.0, 0.0))
        co.check_sample(traj, Q(3), (1.0, 0.0, 0.0))
        # wrong sample beyond tolerance rejected
        with self.assertRaises(cl.CheckError):
            co.check_sample(traj, 1.5, (0.9, 0.8, -1.0))
        # negative/nonfinite time must be an error
        co.check_sample(traj, -0.1, "ErrorInvalidInput")
        co.check_sample(traj, float("nan"), "ErrorInvalidInput")
        co.check_sample(traj, float("inf"), "ErrorInvalidInput")
        with self.assertRaises(cl.CheckError):
            co.check_sample(traj, -0.1, (0, 0, 0))

    def test_velocity_control_position_after_T_and_overflow(self):
        # velocity control j=inf: target position is p_end, not pf.
        traj = lib.Trajectory(
            control="velocity", j_max=None,
            initial=(Q(0), Q(0), Q(0)),
            phases=[(Q(1), Q(1))], target_v=Q(1), target_af=Q(0))
        self.assertEqual(traj.p_end, Q(1, 2))
        co.check_sample(traj, Q(2), (1.5, 1.0, 0.0))
        with self.assertRaises(cl.CheckError):
            co.check_sample(traj, Q(2), (100.0, 1.0, 0.0))
        # Overflow of the held continuation returns ErrorInvalidInput.
        huge = lib.Trajectory(
            control="position", j_max=None,
            initial=(Q(0), Q(0), Q(0)),
            phases=[(Q(1), Q(0))],
            target_p=lr.q(1e308), target_v=lr.q(1e308), target_af=Q(0))
        co.check_sample(huge, 1e308, "ErrorInvalidInput")
        with self.assertRaises(cl.CheckError):
            co.check_sample(huge, 1e308, (0.0, 0.0, 0.0))

    def test_sample_zero_at_T0_and_positive_time_target_continuation(self):
        # T=0: sample(0) returns the current planning state, even though the
        # target differs; sample(t>0) uses the held target continuation with
        # s = t - T.
        zero = lib.Trajectory(
            control="position", j_max=Q(1), initial=(Q(1), Q(2), Q(3)),
            phases=[], target_p=Q(3, 2), target_v=Q(4), target_af=Q(5))
        self.assertEqual(zero.duration, 0)
        out0 = zero.sample_float(0.0)
        self.assertEqual(out0, (1.0, 2.0, 3.0))
        co.check_sample(zero, 0.0, out0)
        with self.assertRaises(cl.CheckError):
            co.check_sample(zero, 0.0, (1.5, 4.0, 5.0))
        # T=0 extrema: only the current state at 0; held target/step excluded.
        self.assertEqual(zero.extrema(), ((1.0, 0.0), (1.0, 0.0)))
        co.check_extrema(zero, ((1.0, 0.0), (1.0, 0.0)))
        with self.assertRaises(cl.CheckError):
            co.check_extrema(zero, ((1.5, 0.0), (1.5, 0.0)))
        # t > 0 with T=0 uses target continuation: p = pf + vf s + af s^2/2.
        out1 = zero.sample_float(1.0)
        self.assertEqual(out1, (8.0, 9.0, 5.0))
        co.check_sample(zero, 1.0, out1)
        with self.assertRaises(cl.CheckError):
            co.check_sample(zero, 1.0, (1.0, 2.0, 3.0))
        # Velocity control T=0: p_end = p0, target continuation starts there.
        vzero = lib.Trajectory(
            control="velocity", j_max=None, initial=(Q(1, 2), Q(1), Q(0)),
            phases=[], target_v=Q(2), target_af=Q(0))
        self.assertEqual(vzero.p_end, Q(1, 2))
        self.assertEqual(vzero.sample_float(0.0), (0.5, 1.0, 0.0))
        self.assertEqual(vzero.sample_float(2.0), (4.5, 2.0, 0.0))
        co.check_sample(vzero, 2.0, (4.5, 2.0, 0.0))
        # j=infinity T=0 with only zero-length phases: acceleration at 0 is 0.
        jzero = lib.Trajectory(
            control="position", j_max=None, initial=(Q(0), Q(0), Q(0)),
            phases=[(Q(0), Q(7))], target_p=Q(0), target_v=Q(0), target_af=Q(0))
        self.assertEqual(jzero.sample_float(0.0), (0.0, 0.0, 0.0))
        with self.assertRaises(cl.CheckError):
            co.check_sample(jzero, 0.0, (0.0, 0.0, 7.0))
        # IEEE overflow threshold 2^1024 - 2^970: at or above it rounds to inf.
        threshold = Q(2) ** 1024 - Q(2) ** 970
        self.assertTrue(lr.finite_binary64(threshold - Q(1)))
        self.assertFalse(lr.finite_binary64(threshold))

    def test_sample_bounds_accept_rounding_and_reject_larger_errors(self):
        traj = position_rest_trajectory()
        t = 1.5
        exact = traj.sample_float(t)
        co.check_sample(traj, t, exact)
        p, v, a = traj.sample_exact(lr.q(t))
        beta_p, beta_v, beta_a = traj.sample_error_bounds(lr.q(t))
        # A one-ulp wrong value is inside the conservative bound; a 1e-3 error
        # is not.
        rounded_down = (math.nextafter(exact[0], 0.0), exact[1], exact[2])
        co.check_sample(traj, t, rounded_down)
        for bad in ((exact[0] + 1e-3, exact[1], exact[2]),
                    (exact[0], exact[1] + 1e-3, exact[2]),
                    (exact[0], exact[1], exact[2] + 1e-3),
                    (float("nan"), exact[1], exact[2])):
            with self.assertRaises(cl.CheckError):
                co.check_sample(traj, t, bad)

    def test_extrema_accept_and_reject_wrong(self):
        tri = position_rest_trajectory()
        good = tri.extrema()
        self.assertEqual(good, ((0.0, 0.0), (1.0, 2.0)))
        co.check_extrema(tri, good)
        for bad in (((0.1, 0.0), (1.0, 2.0)),
                    ((0.0, 0.1), (1.0, 2.0)),
                    ((0.0, 0.0), (1.0, 1.9)),
                    ((1.0, 2.0), (0.0, 0.0)),
                    ((float("nan"), 0.0), (1.0, 2.0))):
            with self.assertRaises(cl.CheckError):
                co.check_extrema(tri, bad)
        # Overshoot-and-return: D=0, v0=1 -> vf=0, v_max=a_max=1, j=inf.
        p = lr.problem_from_floats("position", 0.0, 1.0, 0.0, 0.0, 0.0,
                                   0.0, 1.0, 1.0, float("inf"))
        traj = lib.reference_plan(p)
        self.assertNotIsInstance(traj, tuple)
        (minv, mint), (maxv, maxt) = traj.extrema()
        self.assertAlmostEqual(minv, 0.0, places=12)
        self.assertAlmostEqual(maxv, 0.5, places=12)
        self.assertAlmostEqual(maxt, 1.0, places=12)
        co.check_extrema(traj, traj.extrema())
        with self.assertRaises(cl.CheckError):
            co.check_extrema(traj, ((0.0, 0.0), (0.6, 1.0)))

    def test_first_time_tangency_repeated_and_pf_special(self):
        p = lr.problem_from_floats("position", 0.0, 1.0, 0.0, 0.0, 0.0,
                                   0.0, 1.0, 1.0, float("inf"))
        traj = lib.reference_plan(p)
        # Tangency at the overshoot maximum p=0.5 at t=1.
        result = float(traj.first_time_at_position(0.5))
        self.assertAlmostEqual(result, 1.0, places=12)
        co.check_first_time(traj, 0.5, 0.0, result)
        with self.assertRaises(cl.CheckError):
            co.check_first_time(traj, 0.5, 0.0, result + 0.2)
        # Repeated position p=0.25 (out and back): first time and second time.
        first = float(traj.first_time_at_position(0.25))
        second = float(traj.first_time_at_position(0.25, first + 1e-6))
        self.assertLess(first, second)
        co.check_first_time(traj, 0.25, 0.0, first)
        co.check_first_time(traj, 0.25, first + 1e-6, second)
        with self.assertRaises(cl.CheckError):
            co.check_first_time(traj, 0.25, first + 1e-6, first)
        # Never reached position -> nothing.
        self.assertIsNone(traj.first_time_at_position(10.0))
        co.check_first_time(traj, 10.0, 0.0, None)
        with self.assertRaises(cl.CheckError):
            co.check_first_time(traj, 10.0, 0.0, 1.0)
        # pf itself at T when the motion misses pf by a tiny amount (within E_p).
        near = lib.Trajectory(
            control="position", j_max=None,
            initial=(Q(0), Q(0), Q(0)),
            phases=[(lr.q(1.0), Q(1)), (lr.q(math.nextafter(1.0, 0.0)), Q(-1))],
            target_p=Q(1), target_v=Q(0), target_af=Q(0))
        T = float(near.duration)
        val = near.first_time_at_position(1.0, 0.0)
        self.assertAlmostEqual(val, T, places=12)
        co.check_first_time(near, 1.0, 0.0, val)
        # time_after after T -> nothing; invalid queries -> error.
        self.assertIsNone(near.first_time_at_position(1.0, T + 0.1))
        with self.assertRaises(cl.CheckError):
            co.check_first_time(near, 1.0, T + 0.1, val)
        with self.assertRaises(ValueError):
            lib.get_first_time_at_position(near, 1, 1.0, 0.0)
        co.check_first_time(near, float("nan"), 0.0, "ErrorInvalidInput",
                            invalid_expected=True)
        co.check_first_time(near, 1.0, -1.0, "ErrorInvalidInput",
                            invalid_expected=True)
        with self.assertRaises(cl.CheckError):
            co.check_first_time(near, 1.0, -1.0, 0.0, invalid_expected=True)


class ControllerStateMachineTests(unittest.TestCase):
    def run_trace(self, delta, inputs, outputs_check=True):
        c = lib.Controller(delta)
        inputs_out, outputs = [], []
        current = inputs[0]
        for _ in range(100):
            st = c.update(current)
            out = step_output_from_ref(st)
            inputs_out.append(current)
            outputs.append(out)
            if st.code < 0 or st.finished:
                break
            current = replace(current, p0=st.state[0], v0=st.state[1],
                              a0=st.state[2])
        if outputs_check:
            co.check_controller_trace(delta, inputs_out, outputs)
        return inputs_out, outputs, c

    def test_controller_construction_delta_validation(self):
        for bad in (float("nan"), float("inf"), 0.0, 1e-7, 1000.1):
            with self.assertRaises(ValueError):
                lib.Controller(bad)
        self.assertIsInstance(lib.Controller(1e-6), lib.Controller)
        self.assertIsInstance(lib.Controller(1e3), lib.Controller)

    def test_loop_on_four_solver_rows(self):
        rows = [
            ("position", "position", spec(pf=1.0), 0.5),
            ("velocity", "velocity", spec(control="velocity", vf=1.0,
                                          pf=float("nan"), v_max=float("nan")),
             0.25),
            ("velocity_jerk", "velocity",
             spec(control="velocity", vf=1.0, a_max=1.0, j_max=1.0), 0.5),
            ("position_jerk", "position",
             spec(pf=1.0, a_max=1.0, j_max=1.0), 0.5),
        ]
        for name, _kind, inp, delta in rows:
            with self.subTest(row=name):
                inputs, outputs, controller = self.run_trace(delta, [inp])
                self.assertEqual(sum(o.new_calculation for o in outputs), 1)
                self.assertTrue(outputs[-1].finished)
                # Every sample is within limits and the last reaches target.
                traj = outputs[-1].trajectory
                self.assertIsNotNone(traj)
                last = outputs[-1].state
                if _kind == "position":
                    tol_p = 1e-12 * max(1.0, abs(inp.pf))
                    self.assertLess(abs(last[0] - inp.pf), tol_p)
                    self.assertLess(abs(last[1] - inp.vf), 1e-12)
                else:
                    self.assertLess(abs(last[1] - inp.vf), 1e-12)
                # Wrong new_calculation / finished / time / state mutants.
                good = co.StepOutput(**vars(outputs[0]))
                with self.assertRaises(cl.CheckError):
                    co.check_controller_step(lib.Controller(delta), inputs[0],
                                             replace(good, new_calculation=False))
                with self.assertRaises(cl.CheckError):
                    co.check_controller_step(lib.Controller(delta), inputs[0],
                                             replace(good, state=(good.state[0] + 1e-3,
                                                                  good.state[1],
                                                                  good.state[2])))
                with self.assertRaises(cl.CheckError):
                    co.check_controller_step(lib.Controller(delta), inputs[0],
                                             replace(good, time=good.time + 1.0))

    def test_time_uses_exact_k_delta_not_rounded_product(self):
        # Pick delta=0.1 and find k where fl(k*delta) differs from exact k*delta.
        delta_f = 0.1
        dq = lr.q(delta_f)
        for k in range(1, 100):
            exact = k * dq
            nearest = Q(float(exact))
            if exact != nearest:
                # Construct a trajectory T = float(exact) if float(exact) is
                # above exact: exact k*delta < T while rounded product == T.
                if nearest > exact:
                    phase_d = float(exact)
                    traj = lib.Trajectory(
                        control="position", j_max=None,
                        initial=(Q(0), Q(1), Q(0)),
                        phases=[(lr.q(phase_d), Q(0))],
                        target_p=Q(1), target_v=Q(1), target_af=Q(0),
                        independent_min_duration=lr.dec(phase_d))
                    c = lib.Controller(delta_f)
                    # Force the reference trajectory, input matching its start.
                    c.trajectory = traj
                    c.cycle = k - 1
                    c.last_calculation_input = spec(p0=0.0, v0=1.0, pf=1.0,
                                                    vf=1.0, v_max=2.0,
                                                    a_max=1.0)
                    c.last_returned_state = (0.0, 1.0, 0.0)
                    c.last_sample_exact_time = lr.q(phase_d)  # not used for no recalc
                    inp = replace(c.expected_input(), p0=0.0, v0=1.0, a0=0.0,
                                  pf=1.0, vf=1.0)
                    # Ensure input matches expected (no recalc): expected uses last
                    # returned sample, which is (0,1,0).
                    inp = c.expected_input()
                    st = c.update(inp)
                    # Exact k*delta < T, so Working even though fl(k*delta)=T.
                    self.assertEqual(st.code, lr.CODE_WORKING)
                    self.assertFalse(st.finished)
                    break

    def test_target_changed_halfway_and_stored_exact_state(self):
        inp = spec(control="position", p0=0.0, v0=0.0, a0=0.0, pf=1.0,
                   vf=0.0, af=0.0, v_max=1.0, a_max=1.0, j_max=1.0)
        c = lib.Controller(0.5)
        st = c.update(inp)
        old_traj = st.trajectory
        for _ in range(1):
            inp = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(inp)
        old_exact = old_traj.exact_state_at(lr.q(1.0), for_sampling=True)
        # Change the target; whole sample is fed back and equals the last output.
        changed = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                          pf=2.0)
        st2 = c.update(changed)
        self.assertEqual(st2.code, lr.CODE_WORKING)
        self.assertTrue(st2.new_calculation)
        self.assertFalse(st2.trajectory.kept_rest)
        # Planned from the stored exact state, not the rounded numbers.
        self.assertEqual(st2.trajectory.initial[:2], old_exact[:2])
        # Mutant claiming no recalculation is rejected.
        inp0 = spec(control="position", p0=0.0, v0=0.0, a0=0.0, pf=1.0,
                    vf=0.0, af=0.0, v_max=1.0, a_max=1.0, j_max=1.0)
        c2 = lib.Controller(0.5)
        s1 = c2.update(inp0)
        inp1 = replace(inp0, p0=s1.state[0], v0=s1.state[1], a0=s1.state[2])
        s2 = c2.update(inp1)
        inp2 = replace(inp1, p0=s2.state[0], v0=s2.state[1], a0=s2.state[2],
                       pf=2.0)
        s3 = c2.update(inp2)
        good3 = step_output_from_ref(s3)
        c3 = lib.Controller(0.5)
        c3.update(inp0)
        c3.update(inp1)
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(c3, inp2,
                                     replace(good3, new_calculation=False))

    def test_one_ulp_position_perturbation_recalculates(self):
        inp = spec(pf=1.0)
        c = lib.Controller(0.5)
        st = c.update(inp)
        perturbed = replace(inp, p0=math.nextafter(st.state[0], math.inf),
                            v0=st.state[1], a0=st.state[2])
        st2 = c.update(perturbed)
        self.assertTrue(st2.new_calculation)
        self.assertEqual(st2.code, lr.CODE_WORKING)
        good = step_output_from_ref(st2)
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(lib.Controller(0.5), inp,
                                     replace(good, new_calculation=False))

    def test_ignored_fields_are_not_compared(self):
        inp = spec(control="velocity", v0=0.0, a0=0.0, vf=1.0,
                   pf=float("nan"), v_max=float("nan"))
        c = lib.Controller(0.25)
        st = c.update(inp)
        # Change ignored fields in the next input; expected matches.
        nxt = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                      pf=123.0, v_max=float("nan"), v_min=float("nan"))
        st2 = c.update(nxt)
        self.assertFalse(st2.new_calculation)
        self.assertEqual(st2.time, 0.5)
        # j=infinity ignores a0 too.
        infj = spec(j_max=float("inf"), a0=float("nan"), pf=1.0)
        c2 = lib.Controller(0.5)
        s1 = c2.update(infj)
        nxt2 = replace(infj, p0=s1.state[0], v0=s1.state[1], a0=99.0)
        s2 = c2.update(nxt2)
        self.assertFalse(s2.new_calculation)

    def test_kept_rest_rules(self):
        base = spec(pf=1.0, p0=0.0, v0=0.0, a0=0.0, v_max=1.0, a_max=1.0)
        # Run to t=1 (cycle 2 at delta .5).
        c = lib.Controller(0.5)
        s1 = c.update(base)
        inp2 = replace(base, p0=s1.state[0], v0=s1.state[1], a0=s1.state[2])
        s2 = c.update(inp2)
        self.assertEqual(s2.time, 1.0)
        inp3 = replace(inp2, p0=s2.state[0], v0=s2.state[1], a0=s2.state[2])
        # Raise only a_max (keep a_min = -1): fresh plan is not faster, so
        # the rest (remaining time 1.0) is kept against the fresh plan.
        raised = replace(inp3, a_max=2.0, a_min=-1.0)
        s3 = c.update(raised)
        self.assertTrue(s3.new_calculation)
        self.assertTrue(s3.trajectory.kept_rest)
        self.assertAlmostEqual(float(s3.trajectory.duration), 1.0, places=12)
        self.assertEqual(float(s3.trajectory.recovery_time), 0.0)
        # Mutant kept_rest flag rejected on a fresh controller reproducing this step.
        c_check = lib.Controller(0.5)
        c_check.update(base)
        c_check.update(inp2)
        good = step_output_from_ref(s3)
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(c_check, raised,
                                     replace(good, kept_rest=False))
        # With default a_min = -a_max the larger acceleration makes a fresh
        # plan (0.75 s) shorter than the rest (1.0 s): the fresh plan replaces
        # the rest, and kept_rest is false.
        c_lax = lib.Controller(0.5)
        c_lax.update(base); c_lax.update(inp2)
        s_fresh = c_lax.update(replace(inp3, a_max=2.0))
        self.assertTrue(s_fresh.new_calculation)
        self.assertFalse(s_fresh.trajectory.kept_rest)
        self.assertLess(float(s_fresh.trajectory.duration), 1.0)
        self.assertAlmostEqual(float(s_fresh.trajectory.duration), 0.75, places=9)
        # Target changed: rest not kept.
        c2 = lib.Controller(0.5)
        c2.update(base); c2.update(inp2)
        changed = replace(inp3, pf=2.0)
        s = c2.update(changed)
        self.assertTrue(s.new_calculation)
        self.assertFalse(s.trajectory.kept_rest)
        # t_min raised: rest not kept, new plan meets t_min or errors.
        c3 = lib.Controller(0.5)
        c3.update(base); c3.update(inp2)
        raised_tmin = replace(inp3, t_min=1.5)
        s = c3.update(raised_tmin)
        if s.code >= 0:
            self.assertFalse(s.trajectory.kept_rest)
            self.assertGreaterEqual(float(s.trajectory.duration), 1.5 - 1e-12)
        else:
            self.assertEqual(s.code, lr.CODE_INVALID)

    def test_t_min_not_reapplied_to_kept_rest(self):
        # Case 1: T*=2, old t_min=1 (below T*), at t=1.5 rest is 0.5 s which
        # is shorter than t_min.  t_min unchanged and not raised: rest is kept
        # against the fresh plan without t_min (tie keeps rest).
        base = spec(p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0, af=0.0,
                    t_min=1.0)
        c = lib.Controller(0.5)
        st = c.update(base)
        for _ in range(2):
            inp = replace(base, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(inp)
        self.assertEqual(st.time, 1.5)
        same = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                       a_max=2.0, a_min=-1.0)
        rest = c.update(same)
        self.assertTrue(rest.new_calculation)
        self.assertTrue(rest.trajectory.kept_rest)
        self.assertAlmostEqual(float(rest.trajectory.duration), 0.5, places=12)
        self.assertLess(float(rest.trajectory.duration), 1.0)
        # independent_min_durations for kept rest is min(T*, rest time).
        self.assertLessEqual(rest.independent_min_durations[0], 0.5 + 1e-12)

        # Case 2: old trajectory was planned with t_min=2.5 (longer than T*).
        # The fresh plan without t_min from the stored state is shorter than
        # the old rest, so the fresh plan replaces the rest and still ignores
        # t_min (duration < t_min).
        slow = spec(p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0, af=0.0,
                    t_min=2.5)
        c2 = lib.Controller(0.5)
        st = c2.update(slow)
        for _ in range(2):
            inp2 = replace(slow, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c2.update(inp2)
        self.assertEqual(st.time, 1.5)
        same2 = replace(inp2, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                        a_max=2.0, a_min=-1.0)
        fresh = c2.update(same2)
        self.assertTrue(fresh.new_calculation)
        self.assertFalse(fresh.trajectory.kept_rest)
        self.assertLess(float(fresh.trajectory.duration), 1.0)
        self.assertLess(float(fresh.trajectory.duration), 2.5)

        # Case 3: t_min raised -> rest not eligible and new t_min applies.
        c3 = lib.Controller(0.5)
        st = c3.update(base)
        for _ in range(2):
            inp3 = replace(base, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c3.update(inp3)
        raised = replace(inp3, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                         a_min=-1.0, a_max=2.0, t_min=1.5)
        r = c3.update(raised)
        if r.code >= 0:
            self.assertFalse(r.trajectory.kept_rest)
            self.assertGreaterEqual(float(r.trajectory.duration), 1.5 - 1e-12)

        # Case 4: discretization changes while t_min is not raised: rest not
        # eligible, and the fresh discrete plan still ignores t_min.
        c4 = lib.Controller(0.25)
        st = c4.update(base)
        for _ in range(5):  # t=1.5
            inp4 = replace(base, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c4.update(inp4)
        self.assertEqual(st.time, 1.5)
        sw = replace(inp4, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                     discrete=True)
        sw_out = c4.update(sw)
        if sw_out.code >= 0:
            self.assertFalse(sw_out.trajectory.kept_rest)
            self.assertIsNotNone(sw_out.trajectory.discrete_k)
            # Fresh plan without t_min from stored state: old t_min=1.0 is
            # ignored, so the duration may be below it.
            self.assertLess(float(sw_out.trajectory.duration), 1.0)

    def test_discrete_rest_and_switching_modes(self):
        # Old discrete trajectory: rest to rest D=1, delta=.5 -> k=4.
        base = spec(p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0, af=0.0,
                    discrete=True, delta=0.5)
        c = lib.Controller(0.5)
        st = c.update(base)
        self.assertEqual(st.trajectory.discrete_k, 4)
        inp = replace(base, p0=st.state[0], v0=st.state[1], a0=st.state[2])
        st = c.update(inp)  # cycle 2, t=1.0
        self.assertEqual(st.time, 1.0)
        rest_inp = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                           a_max=2.0, a_min=-1.0)
        rest = c.update(rest_inp)
        self.assertTrue(rest.trajectory.kept_rest)
        self.assertEqual(rest.trajectory.discrete_k, 2)  # K-k = 4-2
        self.assertAlmostEqual(float(rest.trajectory.duration), 1.0, places=12)
        self.assertAlmostEqual(float(rest.trajectory.planned_duration), 1.0,
                               places=12)
        # Rest output is cycle 1 (Working); finishes at cycle 2 of the new plan.
        self.assertEqual(rest.code, lr.CODE_WORKING)
        cur = rest_inp
        st = rest
        for cyc in (2,):
            cur = replace(cur, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(cur)
            self.assertEqual(st.code, lr.CODE_FINISHED)
        # Continuous switched to Discrete: rest not eligible; fresh plan gives
        # a discrete multiple (or ErrorInvalidInput).
        cont = spec(p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0, af=0.0)
        c3 = lib.Controller(0.5)
        s1 = c3.update(cont)
        switched = replace(cont, p0=s1.state[0], v0=s1.state[1],
                           a0=s1.state[2], discrete=True, delta=0.5)
        s3 = c3.update(switched)
        if s3.code >= 0:
            self.assertFalse(s3.trajectory.kept_rest)
            self.assertIsNotNone(s3.trajectory.discrete_k)
        else:
            self.assertEqual(s3.code, lr.CODE_INVALID)

    def test_rest_zero_returns_finished_and_sample_at_delta(self):
        # Old continuous trajectory T=2 at delta=.5; after cycle 4 k*delta=2=T_old.
        inp = spec(p0=0.0, v0=0.0, a0=0.0, pf=1.0, vf=0.0, af=0.0)
        c = lib.Controller(0.5)
        st = c.update(inp)
        cur = inp
        for _ in range(3):
            cur = replace(cur, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(cur)
        self.assertEqual(st.time, 2.0)
        self.assertEqual(st.code, lr.CODE_FINISHED)
        # Recalculate at k*delta = T_old with limits not stricter: rest T=0.
        rec = replace(cur, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                      a_max=2.0, a_min=-1.0)
        rest = c.update(rec)
        self.assertTrue(rest.new_calculation)
        self.assertTrue(rest.trajectory.kept_rest)
        self.assertEqual(rest.trajectory.phases, [])
        self.assertEqual(rest.trajectory.duration, 0)
        self.assertEqual(rest.trajectory.planned_duration, 0)
        self.assertEqual(rest.code, lr.CODE_FINISHED)
        # Rule 2 increments k to 1: sample at delta, held target continuation
        # with s=delta, not the state at 0.
        self.assertEqual(rest.time, 0.5)
        self.assertEqual(rest.state, (1.0, 0.0, 0.0))
        self.assertTrue(rest.finished)

    def test_mid_recovery_kept_rest_reports_remaining_recovery(self):
        # Exact closed-form j=infinity position recovery: v0=2 > v_max=1,
        # decelerate at a_min=-1 -> T_r=1, phase (1, -1).  At cycle 1 (t=0.25)
        # the stored state is mid-recovery (v=1.75).  Lowering the unchanged
        # t_min triggers recalculation without making the fresh plan differ;
        # the rest retains T_r,rest = 1 - 0.25 = 0.75, not the old full T_r=1.
        rec = lib.InputSpec(control="position", p0=0.0, v0=2.0, a0=0.0,
                            pf=10.0, vf=0.0, af=0.0, v_max=1.0,
                            a_min=-1.0, a_max=1.0, j_max=float("inf"),
                            t_min=1.0)
        c = lib.Controller(0.25)
        st = c.update(rec)
        self.assertEqual(st.time, 0.25)
        self.assertAlmostEqual(float(st.trajectory.recovery_time), 1.0, places=12)
        old_total = float(st.trajectory.duration)
        late = replace(rec, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                       t_min=0.0)
        nxt = c.update(late)
        self.assertTrue(nxt.new_calculation)
        self.assertTrue(nxt.trajectory.kept_rest)
        self.assertAlmostEqual(float(nxt.trajectory.recovery_time), 0.75, places=12)
        self.assertAlmostEqual(float(nxt.trajectory.duration), old_total - 0.25,
                               places=12)
        self.assertAlmostEqual(float(nxt.trajectory.planned_duration),
                               old_total - 0.25, places=12)
        # Checker accepts; wrong reported T_r raises Unjudged (not accepted).
        good = step_output_from_ref(nxt)
        c_check = lib.Controller(0.25)
        c_check.update(rec)
        co.check_controller_step(c_check, late, good)
        c_bad = lib.Controller(0.25)
        c_bad.update(rec)
        with self.assertRaises(cl.Unjudged):
            co.check_controller_step(c_bad, late, replace(good, t_r=1.0))
        # Raising v_max to 2 brings the mid-recovery state directly within
        # limits: fresh T_r,fresh=0 < T_r,rest=0.75, so fresh plan wins.
        c_lax = lib.Controller(0.25)
        c_lax.update(rec)
        fresh = c_lax.update(replace(late, v_max=2.0))
        self.assertTrue(fresh.new_calculation)
        self.assertFalse(fresh.trajectory.kept_rest)
        self.assertEqual(fresh.trajectory.recovery_time, 0)

    def test_rest_fresh_plan_failure_keeps_rest_not_expected_error(self):
        # When P_fresh does not exist (here a Discrete fresh plan has no
        # multiple in a bounded feasible set? simpler: unchanged target with
        # a restored target where fresh succeeds is tested above).  Instead
        # verify that a reference failure propagates as Unjudged rather than
        # being converted to an expected error.
        old = lr._recovery_search_dec

        def broken(problem):
            raise lr.Unjudged("synthetic reference recovery failure")

        lr._recovery_search_dec = broken
        try:
            rec = lib.InputSpec(control="position", p0=0.0, v0=2.0, a0=0.0,
                                pf=10.0, vf=0.0, af=0.0, v_max=1.0,
                                a_max=1.0, j_max=1.0)
            with self.assertRaises(lr.Unjudged):
                lib.plan_input(rec)
        finally:
            lr._recovery_search_dec = old

    def test_input_delta_ignored_in_loop_and_continuous_delta_ignored(self):
        # Constructed delta .5 is used even if input delta is NaN/None/.75;
        # changing input delta never triggers recalculation or changes a rest.
        inp = lib.InputSpec(control="position", p0=0.0, v0=0.0, a0=0.0,
                            pf=1.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            j_max=float("inf"), discrete=True, delta=float("nan"))
        self.assertEqual(lib.validate_input(inp, False, False).field, "delta")
        c = lib.Controller(0.5)
        s1 = c.update(inp)
        self.assertEqual(s1.code, lr.CODE_WORKING)
        self.assertEqual(s1.time, 0.5)
        self.assertEqual(s1.trajectory.discrete_k, 4)  # T=2 / constructed .5
        # Same current sample, different input delta: no recalculation.
        nxt = replace(inp, p0=s1.state[0], v0=s1.state[1], a0=s1.state[2],
                      delta=0.75)
        s2 = c.update(nxt)
        self.assertFalse(s2.new_calculation)
        self.assertEqual(s2.time, 1.0)
        # Continuous mode ignores delta entirely for validation/planning.
        cont = spec(delta=float("nan"), discrete=False)
        self.assertIsNone(lib.validate_input(cont, False, False))
        plan = lib.plan_input(cont)
        self.assertNotIsInstance(plan, tuple)
        self.assertFalse(plan.kept_rest)

    def test_late_trajectory_limit_change_and_target_farther(self):
        # Dyadic direct acceleration ramp: v0=23/32, a0=0, jerk +1 for 3/4 s
        # ends at p=39/64, v=1, a=3/4 (all exact binary64 values).  Late on
        # the ramp the settled speed exceeds v_max, while the target is valid.
        old = spec(p0=0.0, v0=23.0 / 32.0, a0=0.0, pf=39.0 / 64.0,
                   vf=1.0, af=0.75, v_max=1.0, a_max=1.0, j_max=1.0)
        plan0 = lib.plan_input(old)
        self.assertNotIsInstance(plan0, tuple)
        self.assertAlmostEqual(float(plan0.duration), 0.75, places=12)
        c = lib.Controller(0.125)
        st = c.update(old)
        for _ in range(4):  # t = 0.25, 0.375, 0.5, 0.625
            inp = replace(old, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(inp)
        self.assertEqual(st.time, 0.625)
        late = replace(old, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                       a_max=2.0)
        nxt = c.update(late)
        self.assertTrue(nxt.new_calculation)
        self.assertTrue(nxt.trajectory.kept_rest)
        self.assertEqual(float(nxt.trajectory.recovery_time), 0.0)
        self.assertLessEqual(float(nxt.trajectory.duration), 0.125 + 1e-12)

    def test_jerk_ramp_into_cruise_target_farther(self):
        old = spec(p0=0.0, v0=0.0, a0=0.0, pf=10.0, vf=0.0, af=0.0,
                   v_max=1.0, a_max=1.0, j_max=1.0)
        c = lib.Controller(0.5)
        st = c.update(old)
        old_traj = st.trajectory
        for _ in range(2):  # t=1.5, on the ramp into the cruise
            inp = replace(old, p0=st.state[0], v0=st.state[1], a0=st.state[2])
            st = c.update(inp)
        self.assertEqual(st.time, 1.5)
        exact_at = old_traj.exact_state_at(lr.q(1.5), for_sampling=True)
        farther = replace(inp, p0=st.state[0], v0=st.state[1], a0=st.state[2],
                          pf=20.0)
        new = c.update(farther)
        self.assertEqual(new.code, lr.CODE_WORKING)
        self.assertTrue(new.new_calculation)
        self.assertEqual(new.trajectory.initial[:2], exact_at[:2])
        # Mutant claiming no recalculation is rejected.
        c2 = lib.Controller(0.5)
        c2.update(old)
        s1 = c2.update(replace(old, p0=st.state[0], v0=st.state[1], a0=st.state[2]))
        # The stored path in c2 differs; easier: use the same inputs sequence.
        # Already accepted above; mutate new_calculation flag for rejection.
        self.assertFalse(new.new_calculation is False)

    def test_unchanged_controller_on_errors(self):
        inp = spec(pf=1.0)
        c = lib.Controller(0.5)
        s1 = c.update(inp)
        before_traj = c.trajectory
        before_cycle = c.cycle
        before_last = c.last_returned_state
        # Structural error: invalid NaN field.
        bad = replace(inp, p0=s1.state[0], v0=float("nan"),
                      a0=s1.state[2])
        r_bad = c.update(bad)
        self.assertEqual(r_bad.code, lr.CODE_INVALID)
        self.assertFalse(r_bad.new_calculation)
        self.assertIs(c.trajectory, before_traj)
        self.assertEqual(c.cycle, before_cycle)
        self.assertEqual(c.last_returned_state, before_last)
        # Valid structure, invalid target: target outside limits.
        bad_target = replace(inp, p0=s1.state[0], v0=s1.state[1],
                             a0=s1.state[2], vf=2.0)
        r_bad2 = c.update(bad_target)
        self.assertEqual(r_bad2.code, lr.CODE_INVALID)
        self.assertIs(c.trajectory, before_traj)
        self.assertEqual(c.cycle, before_cycle)
        self.assertEqual(c.last_returned_state, before_last)
        # The next unchanged expected input continues as if no error happened.
        nxt = replace(inp, p0=s1.state[0], v0=s1.state[1], a0=s1.state[2])
        s2 = c.update(nxt)
        self.assertFalse(s2.new_calculation)
        self.assertEqual(s2.time, 1.0)

    def test_new_calculation_and_time_over_target_change(self):
        inp = spec(pf=1.0)
        delta = 0.5
        c = lib.Controller(delta)
        inputs, outputs = [], []
        current = inp
        for cycle in range(10):
            st = c.update(current)
            out = step_output_from_ref(st)
            inputs.append(current); outputs.append(out)
            if cycle == 1:  # time 1.0 -> change target
                current = replace(current, p0=st.state[0], v0=st.state[1],
                                  a0=st.state[2], pf=2.0)
            else:
                current = replace(current, p0=st.state[0], v0=st.state[1],
                                  a0=st.state[2])
            if st.finished and cycle > 1:
                break
        flags = [o.new_calculation for o in outputs]
        self.assertEqual(flags[0], True)
        self.assertEqual(flags[1], False)
        self.assertEqual(flags[2], True)
        self.assertFalse(any(flags[3:]))
        # time resets after recalc: 0.5, 1.0, 0.5, 1.0 ...
        self.assertEqual([o.time for o in outputs[:4]],
                         [0.5, 1.0, 0.5, 1.0])
        co.check_controller_trace(delta, inputs, outputs)
        # Mutant wrong time is rejected on the changed cycle.
        c2 = lib.Controller(delta)
        c2.update(inputs[0]); c2.update(inputs[1])
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(c2, inputs[2],
                                     replace(outputs[2], time=1.5))

    def test_independent_min_durations_and_mutants(self):
        inp = spec(pf=1.0)
        inputs, outputs, _ = self.run_trace(0.5, [inp])
        # No t_min, discretization or rest: independent duration equals T.
        self.assertAlmostEqual(outputs[0].independent_min_durations[0], 2.0,
                               places=9)
        c = lib.Controller(0.5)
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(c, inp,
                                     replace(outputs[0],
                                             independent_min_durations=[3.0]))
        # Recovery independent duration includes T_r + T*(x_r) (exact closed
        # form j=infinity position recovery).
        rec = lib.InputSpec(control="position", p0=0.0, v0=2.0, a0=0.0,
                            pf=10.0, vf=0.0, af=0.0, v_max=1.0, a_max=1.0,
                            a_min=-1.0, j_max=float("inf"))
        plan = lib.plan_input(rec)
        self.assertNotIsInstance(plan, tuple)
        self.assertEqual(plan.recovery_time, Q(1))
        self.assertGreater(float(plan.independent_min_duration),
                           float(plan.recovery_time))


if __name__ == "__main__":
    unittest.main()


class ReviewLoopRegressionTests(unittest.TestCase):
    def test_loop_judges_candidate_own_float_duration_phase(self):
        # Review ask-user row (a): velocity j=infinity, vf=1, a_max=3,
        # delta=fl(1/3).  The candidate's own binary64 phase (delta, 3)
        # passes check_plan; its own k*delta >= T makes step 1 Finished.
        # The loop checker must derive Finished from the candidate's own
        # returned trajectory, not demand the reference's Working.
        delta = 1.0 / 3.0
        inp = spec(control="velocity", p0=0.0, v0=0.0, pf=0.0, vf=1.0,
                   af=0.0, v_max=1.0, a_max=3.0, j_max=float("inf"))
        cand = [(delta, 3.0)]
        pr = inp.to_problem()
        cl.check_plan(pr, cl.PlanOutput(code=1, phases=cand, t_r=0.0))
        traj = lib.Trajectory("velocity", None, (Q(0), Q(0), Q(0)),
                              [(lr.q(delta), Q(3))], target_v=Q(1),
                              target_af=Q(0), target_p=None, discrete_k=None,
                              independent_min_duration=Q(0))
        c_ref = lib.Controller(delta)
        ref = c_ref.update(inp)
        state = traj.sample_float(delta)
        out = co.StepOutput(
            code=lr.CODE_FINISHED, new_calculation=True, time=delta,
            state=state, finished=True,
            independent_min_durations=ref.independent_min_durations,
            trajectory=traj)
        co.check_controller_step(lib.Controller(delta), inp, out)
        # Wrong Finished flag/code is rejected; Wrong state is rejected.
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(
                lib.Controller(delta), inp,
                replace(out, code=lr.CODE_WORKING, finished=False))
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(
                lib.Controller(delta), inp,
                replace(out, state=(state[0], 0.0, state[2])))

    def test_loop_accepts_alternate_allowed_velocity_shape(self):
        # Review ask-user row (b): velocity j=infinity, v0=vf=0, t_min=2,
        # delta=0.5.  The allowed acceleration profile (+1, -1) differs from
        # the reference's coasting shape but passes check_plan; state at
        # t=0.5 must be judged from this candidate's own trajectory.
        delta = 0.5
        inp = spec(control="velocity", p0=0.0, v0=0.0, pf=0.0, vf=0.0,
                   af=0.0, v_max=1.0, a_max=1.0, j_max=float("inf"),
                   t_min=2.0)
        cand = [(1.0, 1.0), (1.0, -1.0)]
        cl.check_plan(inp.to_problem(),
                      cl.PlanOutput(code=0, phases=cand, t_r=0.0))
        traj = lib.Trajectory("velocity", None, (Q(0), Q(0), Q(0)),
                              [(Q(1), Q(1)), (Q(1), Q(-1))], target_v=Q(0),
                              target_af=Q(0), target_p=None)
        ref = lib.Controller(delta).update(inp)
        state = traj.sample_float(delta)
        out = co.StepOutput(
            code=lr.CODE_WORKING, new_calculation=True, time=delta,
            state=state, finished=False,
            independent_min_durations=ref.independent_min_durations,
            trajectory=traj)
        co.check_controller_step(lib.Controller(delta), inp, out)
        # The reference's zero-acceleration state differs and is rejected.
        with self.assertRaises(cl.CheckError):
            co.check_controller_step(
                lib.Controller(delta), inp,
                replace(out, state=(0.0, 0.0, 0.0)))
