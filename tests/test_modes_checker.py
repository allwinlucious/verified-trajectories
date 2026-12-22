"""Tests for the many-axis modes reference checker (tests/modes.py)."""

import math
import unittest
from fractions import Fraction

import modes
import pjgeneral
import sync


REST = (1, 0, 0, 0, 0, 1, 1, 1)          # D v0 a0 vf af V A J
BLOCKED = (0, 0, 1, 0, 1, 1, 1, 1)


def case_map():
    return {c.key: c for c in modes.oracle_cases()}


def override_map():
    return {c.key: c for c in modes.override_cases()}


def assert_compare_rejects(test, case_lines, result_lines, **kwargs):
    test.assertGreater(
        modes.compare(case_lines, result_lines, verbose=False, **kwargs), 0)


class ReferenceDurations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = case_map()
        cls.overrides = override_map()
        cls.exp = {}
        for case in list(cls.cases.values()) + list(cls.overrides.values()):
            cls.exp[case.key] = modes.expected(case)

    def test_blocked_examples(self):
        # Jerk-limited blocked example T=4 > max T* ~ 3.17.
        e = self.exp["blocked_jerk"]
        self.assertAlmostEqual(e.T.as_float(), 4.0, places=12)
        # Acceleration-limited blocked example: axis 1 feasible {0} U [4, inf).
        e = self.exp["blocked_accel"]
        self.assertAlmostEqual(e.T.as_float(), 4.0, places=12)
        # Both axes end on target at T.
        for case_key in ("blocked_jerk", "blocked_accel"):
            plan = self.exp[case_key]
            self.assertTrue(all(ap.own_time is not None and
                                abs(ap.own_time.as_float() - 4.0) < 1e-12
                                for ap in plan.axes))

    def test_rest_to_rest_2_to_8_is_max_star(self):
        for n in range(2, 9):
            plan = self.exp[f"rest_to_rest_{n}"]
            stars = [ap.problem.t_star.as_float() for ap in plan.axes]
            self.assertAlmostEqual(plan.T.as_float(), max(stars), places=12)

    def test_agrees_with_sync_reference(self):
        # Reuse tests/sync.py's generated cases and compare common durations.
        count = 0
        for tag, axes in sync.all_cases():
            if count >= 15:
                break
            if tag.startswith("blocked"):
                continue
            specs = [modes.sp(D=a[0], v0=a[1], a0=a[2], vf=a[3], af=a[4],
                              V=a[5], A=a[6], J=a[7]) for a in axes]
            case = modes.make_case(f"sync_{tag}", specs)
            plan = modes.expected(case)
            t_sync, _ = sync.t_sync(axes)
            self.assertAlmostEqual(plan.T.as_float(), t_sync,
                                   delta=1e-12 * max(1.0, t_sync))
            count += 1

    def test_phase_example_and_line(self):
        self.assertAlmostEqual(self.exp["phase_example_time"].T.as_float(), 10.1,
                               places=12)
        plan = self.exp["phase_example_phase"]
        self.assertAlmostEqual(plan.T.as_float(), 12.0, places=12)
        self.assertEqual(plan.reported, "scalar")
        # A sample with p1 != p2 must be rejected as off the straight line.
        case = self.cases["phase_example_phase"]
        line = modes.good_result_line(case, plan) + " extra 1 6 5 1 0 5 1 0"
        case_line = modes.format_case_line(case.key, case)[0]
        self.assertEqual(modes.compare([case_line], [line], verbose=False), 0)
        tok = line.split()
        extra = tok.index("extra")
        # extra 1 t p0 v0 a0 p1 v1 a1
        tok[extra + 3] = repr(float(Fraction(tok[extra + 3]) + 0.25))
        assert_compare_rejects(self, [case_line], [" ".join(tok)])

    def test_collinear_negative_zero_and_ulp_fallback(self):
        plan = self.exp["collinear_negative_zero_phase"]
        self.assertEqual(plan.reported, "scalar")
        self.assertAlmostEqual(plan.T.as_float(), 4.0, places=12)
        self.assertIn(Fraction(0), plan.scalar["u"])
        self.assertIn(Fraction(-1), plan.scalar["u"])
        self.assertEqual(self.exp["collinear_rest_one_ulp"].reported, "scalar")
        self.assertEqual(self.exp["collinear_one_ulp_fallback"].reported,
                         "fallback")
        self.assertEqual(self.exp["scalar_no_motion_fallback"].reported,
                         "fallback")
        self.assertEqual(self.exp["mixed_controls_phase_fallback"].reported,
                         "fallback")

    def test_time_if_necessary_modes(self):
        plan = self.exp["time_if_necessary_mixed"]
        # Rest target runs as None (T* = 3.1748); moving target runs as Time
        # with its own synchronized duration (2.4618), then continues at vf.
        self.assertAlmostEqual(plan.axes[0].own_time.as_float(), 3.17480210394,
                               places=9)
        self.assertAlmostEqual(plan.axes[1].own_time.as_float(), 2.46176207082,
                               places=9)
        self.assertNotAlmostEqual(plan.axes[0].own_time.as_float(),
                                  plan.axes[1].own_time.as_float(), places=3)
        self.assertAlmostEqual(plan.T.as_float(), 3.17480210394, places=9)

    def test_mixed_time_group_and_overrides(self):
        plan = self.exp["mixed_controls_time"]
        self.assertEqual(plan.reported, "none")
        plan = self.exp["phase_with_time_slower_time"]
        self.assertEqual(plan.reported, "scalar")
        self.assertAlmostEqual(plan.T.as_float(), 7.0, places=9)

    def test_disabled_and_all_disabled(self):
        plan = self.exp["disabled_nonsense"]
        self.assertFalse(isinstance(plan, modes.ExpectedError))
        self.assertAlmostEqual(plan.T.as_float(), 3.17480210394, places=9)
        self.assertEqual(self.exp["all_disabled"].T.exact, 0)
        self.assertEqual(self.exp["all_disabled_valid"].T.exact, 0)
        self.assertEqual(self.exp["phase_zero_u"].T.exact, 0)
        self.assertEqual(self.exp["phase_zero_u"].reported, "scalar")
        # New disabled-axis ranges and unbounded finite p0 in velocity control.
        self.assertAlmostEqual(
            self.exp["disabled_velocity_large_p0"].T.as_float(), 2.0, places=12)
        self.assertEqual(self.exp["disabled_velocity_large_p0"].reported, "none")
        for key in ("disabled_v0_too_large", "disabled_a0_too_large",
                    "disabled_position_p0_too_large"):
            self.assertIsInstance(self.exp[key], modes.ExpectedError, key)
            self.assertEqual(self.exp[key].code, modes.ERROR_INVALID, key)
            self.assertEqual(self.exp[key].reported, "axis=1", key)
        # New supported velocity range and p0 bound; 5000 is accepted.
        self.assertAlmostEqual(
            self.exp["velocity_large_state_accepted"].T.as_float(), 5000.0,
            places=9)
        self.assertEqual(self.exp["invalid_velocity_range"].code,
                         modes.ERROR_INVALID)

    def test_updated_phase_rules(self):
        # a0 is ignored in Phase collinearity when j_max is infinite.
        plan = self.exp["phase_infinite_jerk_a0_ignored"]
        self.assertEqual(plan.reported, "scalar")
        self.assertAlmostEqual(plan.T.as_float(), 3.0, places=12)
        # Nonempty bounded scalar set: stays Phase without a Time axis, and
        # falls back to Time when it shares no duration with a Time axis.
        bounded = self.exp["phase_bounded_scalar_no_time"]
        self.assertEqual(bounded.reported, "scalar")
        self.assertAlmostEqual(bounded.T.as_float(), 0.25, places=12)
        fb = self.exp["phase_bounded_scalar_fallback"]
        self.assertEqual(fb.reported, "fallback")
        self.assertGreater(fb.T.as_float(), 3.0)

    def test_rest_at_target_stays(self):
        plan = self.exp["rest_at_target_in_time_group"]
        self.assertEqual(plan.reported, "none")
        self.assertAlmostEqual(plan.T.as_float(), 3.17480210394, places=9)

    def test_synchronization_errors(self):
        for key in ("none_sync_error", "time_and_none_sync_error"):
            e = self.exp[key]
            self.assertIsInstance(e, modes.ExpectedError)
            self.assertEqual(e.code, modes.ERROR_SYNC)

    def test_permutation_invariance(self):
        ts = {round(self.exp[k].T.as_float(), 12)
              for k in ("permuted_base", "permuted_reverse", "permuted_rotated")}
        self.assertEqual(len(ts), 1)

    def test_error_table_codes(self):
        self.assertEqual(self.exp["invalid_limit_lowest"].code,
                         modes.ERROR_INVALID)
        self.assertEqual(self.exp["invalid_limit_lowest"].reported, "axis=1")
        self.assertEqual(self.exp["invalid_target_af_inf_jerk"].code,
                         modes.ERROR_INVALID)
        self.assertEqual(self.exp["disabled_nonfinite_state"].code,
                         modes.ERROR_INVALID)
        self.assertEqual(self.exp["disabled_nonfinite_state"].reported,
                         "axis=0")
        self.assertEqual(self.exp["no_axes"].code, modes.ERROR_INVALID)
        self.assertEqual(self.exp["invalid_velocity_range"].code,
                         modes.ERROR_INVALID)

    def test_duration_limit_row_with_patched_limit(self):
        case = self.cases["rest_to_rest_2"]
        old = modes.MAX_TIME
        try:
            modes.MAX_TIME = Fraction(1, 1000)
            e = modes.expected(case)
            self.assertIsInstance(e, modes.ExpectedError)
            self.assertEqual(e.code, modes.ERROR_DURATION)
            line = modes.good_result_line(case, e)
            case_line = modes.format_case_line(case.key, case)[0]
            self.assertEqual(modes.compare([case_line], [line], verbose=False), 0)
            self.assertGreater(modes.compare(
                [case_line], ["rest_to_rest_2 0 1 none"], verbose=False), 0)
        finally:
            modes.MAX_TIME = old

    def test_ignored_fields_accepted(self):
        plan = self.exp["ignored_fields_accepted"]
        self.assertFalse(isinstance(plan, modes.ExpectedError))

    def test_shape_error_mismatched_arrays(self):
        line = "bad modes 2 position Time 11 " + " ".join(["0"] * 9)
        cases = modes.parse_case_lines([line])
        e = modes.expected(cases["bad"])
        self.assertEqual(e.code, modes.ERROR_INVALID)
        self.assertEqual(modes.compare([line], ["bad -100 0 -"], verbose=False), 0)


class CheckerRejectsWrongAnswers(unittest.TestCase):
    def setUp(self):
        self.cases = case_map()
        self.case = self.cases["blocked_accel"]
        self.case_line = modes.format_case_line(self.case.key, self.case)[0]
        self.good = modes.good_result_line(self.case)

    def test_accepts_good_result(self):
        self.assertEqual(modes.compare([self.case_line], [self.good],
                                       verbose=False), 0)

    def test_rejects_wrong_code_duration_and_endpoints(self):
        toks = self.good.split()
        # wrong code negative
        bad = list(toks)
        bad[1] = "-100"
        assert_compare_rejects(self, [self.case_line], [" ".join(bad)])
        # wrong duration
        bad = list(toks)
        bad[2] = repr(float(Fraction(toks[2]) * (1 + 1e-9)))
        assert_compare_rejects(self, [self.case_line], [" ".join(bad)])
        # nonzero duration when T = 0
        zero_case = self.cases["all_disabled_valid"]
        zero_line = modes.format_case_line(zero_case.key, zero_case)[0]
        zero_good = modes.good_result_line(zero_case)
        zt = zero_good.split()
        zt[2] = "1e-300"
        assert_compare_rejects(self, [zero_line], [" ".join(zt)])
        # wrong endpoint p, v, a on axis 0
        for pos in (4, 5, 6):
            bad = list(toks)
            bad[pos] = repr(float(Fraction(toks[pos]) + 0.5))
            assert_compare_rejects(self, [self.case_line], [" ".join(bad)])
        # nan endpoint
        bad = list(toks)
        bad[4] = "nan"
        assert_compare_rejects(self, [self.case_line], [" ".join(bad)])

    def test_rejects_wrong_reported_mode(self):
        phase = self.cases["phase_example_phase"]
        phase_line = modes.format_case_line(phase.key, phase)[0]
        good = modes.good_result_line(phase)
        for wrong in ("none", "fallback"):
            t = good.split()
            t[3] = wrong
            assert_compare_rejects(self, [phase_line], [" ".join(t)])
        fallback = self.cases["collinear_one_ulp_fallback"]
        fb_line = modes.format_case_line(fallback.key, fallback)[0]
        fb_good = modes.good_result_line(fallback)
        t = fb_good.split()
        t[3] = "scalar"
        assert_compare_rejects(self, [fb_line], [" ".join(t)])
        # Ruckig-like unreported is rejected unless explicitly allowed.
        t = good.split()
        t[3] = "unreported"
        assert_compare_rejects(self, [phase_line], [" ".join(t)])
        self.assertEqual(modes.compare([phase_line], [" ".join(t)], verbose=False,
                                       allow_unreported=True), 0)

    def test_rejects_wrong_continuation(self):
        # None moving target: replacing the continuation state by the target
        # (what a solver that clamps at its own end would return) must fail.
        case = self.cases["none_moving_target"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        t = good.split()
        # axis 0 ends at final time -> final p is continuation; set to target 1.
        t[4] = "1"
        assert_compare_rejects(self, [line], [" ".join(t)])
        # TimeIfNecessary mixed: moving axis ends before T and continues.
        case = self.cases["time_if_necessary_mixed"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        t = good.split()
        # axis1 final p at token 4 + 3 = 7; replace by target 0.2.
        t[7] = "0.2"
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_rejects_disabled_wrong_formula_and_zero_state(self):
        case = self.cases["disabled_nonsense"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        t = good.split()
        # disabled axis 1 final p is token 4 + 3 = 7
        t[7] = repr(float(Fraction(t[7]) + 0.5))
        assert_compare_rejects(self, [line], [" ".join(t)])
        # all-disabled T=0 must return the current state, not zeros.
        case = self.cases["all_disabled_valid"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        t = good.split()
        for idx in range(4, 10):
            t[idx] = "0"
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_rejects_moving_rest_at_target(self):
        case = self.cases["rest_at_target_in_time_group"]
        line = modes.format_case_line(case.key, case)[0]
        plan = modes.expected(case)
        good = modes.good_result_line(case, plan)
        n = case.n
        # extra sample at T/2: rest axis 0 must stay at p0=1, v=0, a=0.
        extra = " extra 1 1.5 1 0 0 0.5 0 0"
        full = good + extra
        self.assertEqual(modes.compare([line], [full], verbose=False), 0)
        t = full.split()
        pos = t.index("extra")
        t[pos + 3] = "1.25"  # rest axis 0 moved
        assert_compare_rejects(self, [line], [" ".join(t)])
        # The same detour at the final T: endpoint p of axis0 must stay 1.
        t = good.split()
        t[4] = "1.25"
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_rejects_bad_extra_sample(self):
        case = self.cases["phase_example_phase"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case) + " extra 1 6 5 1 0 5 1 0"
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        t = good.split()
        extra = t.index("extra")
        # extra 1 t p0 v0 a0 p1 v1 a1
        t[extra + 3] = repr(float(Fraction(t[extra + 3]) + 0.3))  # axis0 p
        assert_compare_rejects(self, [line], [" ".join(t)])
        # acceleration limit violation at the extra sample
        case = self.cases["rest_to_rest_2"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        n = case.n
        extra = " extra 1 0.5 " + " ".join(["0"] * (3 * n))
        good_extra = good + extra
        self.assertEqual(modes.compare([line], [good_extra], verbose=False), 0)
        t = good_extra.split()
        pos = t.index("extra")
        t[pos + 3] = "100"  # p0 = 100 is fine as a sample p; set a0 instead
        t[pos + 5] = "100"  # a0 exceeds max acceleration
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_rejects_error_rows_and_partial_trajectory(self):
        # Expected error but success code given.
        case = self.cases["none_sync_error"]
        line = modes.format_case_line(case.key, case)[0]
        assert_compare_rejects(self, [line], ["none_sync_error 0 12 -"])
        # Wrong error code.
        assert_compare_rejects(self, [line], ["none_sync_error -100 0 -"])
        # Error result carrying state fields.
        assert_compare_rejects(self, [line],
                               ["none_sync_error -111 0 - 0 0 0"])
        # Invalid-input axis name must match the lowest invalid axis.
        case = self.cases["invalid_limit_lowest"]
        line = modes.format_case_line(case.key, case)[0]
        self.assertEqual(modes.compare(
            [line], ["invalid_limit_lowest -100 0 axis=1"], verbose=False), 0)
        assert_compare_rejects(self, [line],
                               ["invalid_limit_lowest -100 0 axis=2"])
        assert_compare_rejects(self, [line],
                               ["invalid_limit_lowest -100 0 -"])

    def test_rejects_malformed_truncated_duplicate_unknown(self):
        with self.assertRaises(ValueError):
            modes.compare([], [], verbose=False)
        with self.assertRaises(ValueError):
            modes.compare([self.case_line], [], verbose=False)
        with self.assertRaises(ValueError):
            modes.compare([self.case_line],
                          ["other 0 4 none 0 0 1 1 0 0"], verbose=False)
        with self.assertRaises(ValueError):
            modes.compare([self.case_line],
                          [self.good, self.good], verbose=False)
        assert_compare_rejects(self, [self.case_line],
                               ["blocked_accel 0 4 none"])
        assert_compare_rejects(self, [self.case_line],
                               [self.good + " trailing"])

    def test_all_generated_good_lines_pass(self):
        lines = []
        results = []
        for case in modes.all_cases():
            lines.extend(modes.format_case_line(case.key, case))
            results.append(modes.good_result_line(case))
        self.assertEqual(modes.compare(lines, results, verbose=False), 0)


if __name__ == "__main__":
    unittest.main()
