"""Tests for the many-axis modes reference checker (tests/modes.py)."""

import math
import unittest
from fractions import Fraction

import modes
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


def sample_token_index(tokens, n, sample_k, axis_i, comp):
    pos = tokens.index("extra") + 2
    for _ in range(sample_k):
        pos += 1 + 3 * n
    return pos + 1 + 3 * axis_i + comp


def without_extras(line, n):
    toks = line.split()
    return " ".join(toks[:4 + 3 * n])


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
        line = modes.good_result_line(case, plan)
        case_line = modes.format_case_line(case.key, case)[0]
        self.assertEqual(modes.compare([case_line], [line], verbose=False), 0)
        tok = line.split()
        idx = sample_token_index(tok, 2, 1, 1, 0)
        tok[idx] = repr(float(Fraction(tok[idx]) + 0.25))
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
        # Current spec: disabled axes validate only finite p0, v0, a0.
        self.assertAlmostEqual(
            self.exp["disabled_velocity_large_p0"].T.as_float(), 2.0, places=12)
        self.assertEqual(self.exp["disabled_velocity_large_p0"].reported, "none")
        for key in ("disabled_v0_2e6_valid", "disabled_a0_2e6_valid",
                    "disabled_position_p0_2e9_valid"):
            self.assertFalse(isinstance(self.exp[key], modes.ExpectedError), key)
        # Velocity states and p0 have no caps; limits are [1e-6, 1e9).
        self.assertAlmostEqual(
            self.exp["velocity_large_state_accepted"].T.as_float(), 5000.0,
            places=9)
        self.assertAlmostEqual(
            self.exp["velocity_v0_2e6_valid"].T.as_float(), 200.0, places=9)
        self.assertFalse(isinstance(self.exp["limit_2e6_valid"],
                                    modes.ExpectedError))
        self.assertFalse(isinstance(self.exp["position_p0_2e9_valid"],
                                    modes.ExpectedError))
        self.assertAlmostEqual(
            self.exp["position_p0_2e9_valid"].T.as_float(), 2.0, places=12)
        self.assertAlmostEqual(
            self.exp["disp_2e4_valid"].T.as_float(), 3.0, places=12)
        self.assertEqual(self.exp["T_over_7e3_error"].code,
                         modes.ERROR_DURATION)
        self.assertEqual(self.exp["limit_upper_exclusive_invalid"].code,
                         modes.ERROR_INVALID)
        # Time-group arriving-at-limits case exists and ends at shared T_S.
        arriving = self.exp["time_group_arriving_at_limits"]
        self.assertAlmostEqual(arriving.T.as_float(), 100.01686886723927,
                               places=9)
        self.assertEqual(arriving.reported, "none")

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
        self.assertEqual(self.exp["limit_upper_exclusive_invalid"].code,
                         modes.ERROR_INVALID)
        self.assertEqual(self.exp["T_over_7e3_error"].code,
                         modes.ERROR_DURATION)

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
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        t = good.split()
        idx = sample_token_index(t, 2, 1, 0, 0)
        t[idx] = "1.25"  # rest axis 0 moved at the interior sample
        assert_compare_rejects(self, [line], [" ".join(t)])
        # The same detour at the final T: endpoint p of axis0 must stay 1.
        t = good.split()
        t[4] = "1.25"
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_rejects_bad_extra_sample(self):
        case = self.cases["phase_example_phase"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        t = good.split()
        idx = sample_token_index(t, 2, 1, 0, 0)
        t[idx] = repr(float(Fraction(t[idx]) + 0.3))  # axis0 p off line
        assert_compare_rejects(self, [line], [" ".join(t)])
        # acceleration limit violation at the interior sample
        case = self.cases["rest_to_rest_2"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        n = case.n
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        t = good.split()
        idx = sample_token_index(t, n, 1, 0, 2)
        t[idx] = "100"
        assert_compare_rejects(self, [line], [" ".join(t)])

    def test_identical_axes_contact_at_speed_cap(self):
        axis = dict(D=2, v0=1, a0=-1, vf=2, af=2, V=2, A=2, J=0.5)
        durations = []
        for n in (1, 2, 3):
            case = modes.make_case(f"ident_{n}", [axis] * n)
            e = modes.expected(case)
            self.assertFalse(isinstance(e, modes.ExpectedError), n)
            durations.append(e.T.as_float())
            line = modes.format_case_line(case.key, case)[0]
            good = modes.good_result_line(case, e)
            self.assertEqual(modes.compare([line], [good], verbose=False), 0)
            assert_compare_rejects(self, [line], [f"ident_{n} -100 0 -"])
        self.assertAlmostEqual(durations[0], 15.65685424949238, places=9)
        for d in durations[1:]:
            self.assertAlmostEqual(d, durations[0], places=12)

    def test_current_ranges_and_duration_cap(self):
        # Limits up to [1e-6, 1e9); no position, velocity or displacement caps.
        exp = {k: modes.expected(self.cases[k]) for k in (
            "limit_2e6_valid", "limit_upper_exclusive_invalid",
            "T_over_7e3_error", "position_p0_2e9_valid", "disp_2e4_valid",
            "velocity_large_state_accepted", "velocity_v0_2e6_valid",
            "disabled_v0_2e6_valid", "disabled_a0_2e6_valid",
            "disabled_position_p0_2e9_valid")}
        self.assertFalse(isinstance(exp["limit_2e6_valid"],
                                    modes.ExpectedError))
        self.assertEqual(exp["limit_upper_exclusive_invalid"].code,
                         modes.ERROR_INVALID)
        self.assertEqual(exp["T_over_7e3_error"].code,
                         modes.ERROR_DURATION)
        for key in ("position_p0_2e9_valid", "disp_2e4_valid",
                    "velocity_large_state_accepted", "velocity_v0_2e6_valid",
                    "disabled_v0_2e6_valid", "disabled_a0_2e6_valid",
                    "disabled_position_p0_2e9_valid"):
            self.assertFalse(isinstance(exp[key], modes.ExpectedError), key)
        # A real over-cap case (no monkeypatching of MAX_TIME).
        case = self.cases["T_over_7e3_error"]
        line = modes.format_case_line(case.key, case)[0]
        self.assertEqual(modes.compare(
            [line], ["T_over_7e3_error -101 0 -"], verbose=False), 0)
        assert_compare_rejects(self, [line], ["T_over_7e3_error 0 7001 none"])

    def test_position_tolerance_does_not_scale_with_absolute_position(self):
        case = modes.make_case("bigp", [dict(
            D=1, p0=999999999, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1)])
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        toks = good.split()
        # Axis never moved: p_end = p0 (1 m short).
        bad = list(toks)
        bad[4] = repr(999999999.0)
        assert_compare_rejects(self, [line], [" ".join(bad)])
        # 9.5 m short.
        bad = list(toks)
        bad[4] = repr(float(Fraction(toks[4]) - 9.5))
        assert_compare_rejects(self, [line], [" ".join(bad)])

    def test_reference_crash_is_unjudged_not_expected_error(self):
        case = modes.make_case("crash", [dict(
            D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1)])
        line = modes.format_case_line(case.key, case)[0]
        orig = modes.upper_times_exact

        def boom(*args, **kwargs):
            raise AssertionError("crash")

        modes.upper_times_exact = boom
        try:
            with self.assertRaises(AssertionError):
                modes.expected(case)
            fails = modes.compare([line], ["crash -100 0 axis=0"],
                                  verbose=False)
            self.assertGreater(fails, 0)
            self.assertEqual(modes.LAST_UNJUDGED, 1)
        finally:
            modes.upper_times_exact = orig
        # No within-limit motion (recovery required) is unjudged, not -100.
        rec = modes.make_case("recovery", [dict(
            D=1, v0=0.4, a0=1, vf=0, af=0, V=0.5, A=1, J=1)])
        e = modes.expected(rec)
        self.assertIsInstance(e, modes.ExpectedUnjudged)
        rline = modes.format_case_line(rec.key, rec)[0]
        fails = modes.compare([rline], ["recovery 0 4.6400533 none"],
                              verbose=False)
        self.assertGreater(fails, 0)
        self.assertEqual(modes.LAST_UNJUDGED, 1)

    def test_effective_limits(self):
        a_next = math.nextafter(1.0, math.inf)
        case_a = modes.make_case("effa", [dict(
            D=1, v0=0, a0=a_next, vf=0, af=0, V=10, A=1, J=1)])
        ea = modes.expected(case_a)
        self.assertFalse(isinstance(ea, modes.ExpectedError))
        line_a = modes.format_case_line(case_a.key, case_a)[0]
        self.assertEqual(modes.compare(
            [line_a], [modes.good_result_line(case_a, ea)], verbose=False), 0)
        assert_compare_rejects(self, [line_a], ["effa -100 0 -"])
        v_next = math.nextafter(1.0, math.inf)
        case_v = modes.make_case("effv", [dict(
            D=1, v0=v_next, a0=0, vf=0, af=0, V=1, A=10, J=1)])
        ev = modes.expected(case_v)
        self.assertFalse(isinstance(ev, modes.ExpectedError))
        line_v = modes.format_case_line(case_v.key, case_v)[0]
        self.assertEqual(modes.compare(
            [line_v], [modes.good_result_line(case_v, ev)], verbose=False), 0)
        # Velocity control acceleration tolerance too.
        case_va = modes.make_case("effva", [dict(
            D=0, v0=0, a0=a_next, vf=1, af=0, V=1, A=1, J=1,
            control="velocity")], "velocity", "Time")
        self.assertFalse(isinstance(modes.expected(case_va),
                                    modes.ExpectedError))
        # Beyond (1 + tau) is still an invalid state.
        too_far = modes.make_case("toofar", [dict(
            D=1, v0=0, a0=1.001, vf=0, af=0, V=10, A=1, J=1)])
        self.assertIsInstance(modes.expected(too_far), modes.ExpectedError)

    def test_velocity_position_checks(self):
        # One-axis velocity motion with T*=2 has unique p_end = 1.
        case = modes.make_case("v1", [dict(
            D=0, v0=0, a0=0, vf=1, af=0, V=1, A=1, J=1,
            control="velocity")], "velocity", "Time")
        line = modes.format_case_line(case.key, case)[0]
        e = modes.expected(case)
        good = modes.good_result_line(case, e)
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        bad = good.split()
        bad[4] = "12345"
        assert_compare_rejects(self, [line], [" ".join(bad)])
        # None velocity axis continuation from its unique p_end.
        case_n = modes.make_case("vn", [
            dict(D=0, v0=0, a0=0, vf=1, af=0, V=1, A=1, J=1,
                 control="velocity"),
            dict(D=0, v0=0, a0=0, vf=2, af=0, V=1, A=1, J=1,
                 control="velocity"),
        ], "velocity", "None")
        line_n = modes.format_case_line(case_n.key, case_n)[0]
        en = modes.expected(case_n)
        good_n = modes.good_result_line(case_n, en)
        self.assertEqual(modes.compare([line_n], [good_n], verbose=False), 0)
        bad = good_n.split()
        bad[4] = "12345"
        assert_compare_rejects(self, [line_n], [" ".join(bad)])
        # Non-unique Time group velocity axis: range check at T.
        case_t = modes.make_case("vt", [
            dict(D=0, v0=0, a0=0, vf=1, af=0, V=1, A=1, J=1,
                 control="velocity"),
            dict(D=0, v0=0, a0=0, vf=2, af=0, V=1, A=1, J=1,
                 control="velocity"),
        ], "velocity", "Time")
        line_t = modes.format_case_line(case_t.key, case_t)[0]
        et = modes.expected(case_t)
        good_t = modes.good_result_line(case_t, et)
        self.assertEqual(modes.compare([line_t], [good_t], verbose=False), 0)
        bad = good_t.split()
        bad[4] = "12345"
        assert_compare_rejects(self, [line_t], [" ".join(bad)])

    def test_samples_required_and_sample_zero_exact(self):
        case = self.cases["blocked_accel"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        n = case.n
        # No samples at all -> rejected.
        assert_compare_rejects(self, [line], [without_extras(good, n)])
        # Samples but no t=0 -> rejected.
        toks = good.split()
        idx = toks.index("extra")
        toks[idx + 1] = "1"
        # keep only the interior block: rebuild as extra 1 <interior t/states>
        pos = idx + 2 + 1 + 3 * n  # skip t=0 and its states
        fewer = toks[:idx] + ["extra", "1"] + toks[pos:]
        assert_compare_rejects(self, [line], [" ".join(fewer)])
        # t=0 with wrong p or wrong v/a -> rejected.
        bad = good.split()
        i0 = sample_token_index(bad, n, 0, 0, 0)
        bad[i0] = "999"
        assert_compare_rejects(self, [line], [" ".join(bad)])
        bad = good.split()
        i0 = sample_token_index(bad, n, 0, 0, 1)
        bad[i0] = "0"
        assert_compare_rejects(self, [line], [" ".join(bad)])
        # Interior sample required for T > 0: sample at 0 only -> rejected.
        tok = good.split()
        idx = tok.index("extra")
        pos0 = idx + 2
        block0 = tok[pos0:pos0 + 1 + 3 * n]
        only0 = tok[:idx] + ["extra", "1"] + block0
        assert_compare_rejects(self, [line], [" ".join(only0)])

    def test_truncated_extra_field_reports_failure(self):
        case = self.cases["blocked_accel"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        n = case.n
        truncated = without_extras(good, n) + " extra 1"
        fails = modes.compare([line], [truncated], verbose=False)
        self.assertEqual(fails, 1)

    def test_narrow_feasible_window_two_identical_axes(self):
        for D in (1e-8, 1e-10, 1e-30):
            axis = modes.sp(D=D, v0=1, vf=1, V=2, J=float("inf"))
            for n in (1, 2, 3):
                case = modes.make_case(f"narrow{n}", [axis] * n)
                e = modes.expected(case)
                self.assertIsInstance(e, modes.Plan, (D, n))
                self.assertAlmostEqual(e.T.as_float() / D, 1.0, places=6)
                line = modes.format_case_line(case.key, case)[0]
                good = modes.good_result_line(case, e)
                self.assertEqual(modes.compare([line], [good],
                                               verbose=False), 0)
            # Wrong 4 s answer for the 1e-8 pair must be rejected.
            if D == 1e-8:
                case = modes.make_case("narrow2", [axis, axis])
                line = modes.format_case_line(case.key, case)[0]
                e = modes.expected(case)
                bad = modes.good_result_line(case, e).split()
                bad[2] = "3.99999999"
                assert_compare_rejects(self, [line], [" ".join(bad)])
                # Both axes' expected T agrees between one and two copies.
                one = modes.expected(modes.make_case("narrow1", [axis]))
                self.assertAlmostEqual(one.T.as_float(), e.T.as_float(), places=20)

    def test_phase_scalar_velocity_range(self):
        specs = [
            modes.sp(D=0, vf=1, A=1, J=10, control="velocity", sync="Phase"),
            modes.sp(D=0, vf=1, A=10, J=1, control="velocity", sync="Phase"),
            modes.sp(D=0, vf=3, A=1, J=1, control="velocity", sync="Time"),
        ]
        case = modes.make_case("phase_scalar", specs, "velocity", "Time",
                               "overrides")
        e = modes.expected(case)
        self.assertEqual(e.reported, "scalar")
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case, e)
        self.assertEqual(modes.compare([line], [good], verbose=False), 0)
        # A scalar end position above the scalar range (but in each axis's
        # own wider range) must be rejected.
        axes = [case.resolved()[0], case.resolved()[1]]
        _, _, A, J = modes._phase_limits(axes, e.scalar["u"])
        s_iv = modes._velocity_bounds_at_duration(
            Fraction(0), Fraction(0), Fraction(1), Fraction(0),
            {"A": A, "jmax": J}, e.T)
        wrong = float(s_iv[1] + 0.036)
        toks = good.split()
        toks[4] = repr(wrong)
        toks[7] = repr(wrong)
        assert_compare_rejects(self, [line], [" ".join(toks)])

    def test_phase_line_order_independent_rounding(self):
        # Exactly rounded states at p0 = 1e12 must be accepted in either order.
        for order in ((1e12, 0.0), (0.0, 1e12)):
            case = modes.make_case("phase_order", [
                modes.sp(D=2, p0=order[0]), modes.sp(D=2, p0=order[1])],
                "position", "Phase")
            e = modes.expected(case)
            line = modes.format_case_line(case.key, case)[0]
            toks = modes.good_result_line(case, e).split()
            t = Fraction(1, 10)
            s, v, a = t ** 3 / 6, t * t / 2, t
            idx = toks.index("extra")
            j = idx + 2 + 1 + 6
            toks[j] = repr(float(t))
            vals = []
            for p0 in order:
                vals += [repr(float(Fraction(p0) + s)),
                         repr(float(v)), repr(float(a))]
            toks[j + 1:] = vals
            self.assertEqual(modes.compare([line], [" ".join(toks)],
                                           verbose=False), 0, order)

    def test_tolerance_scales_with_distance_and_speed_not_absolute_position(self):
        # p0 = -1e9, pf = 0: D = 1e9, P_TOL = 1.33e-6; a 5e-7 error is valid.
        case = modes.make_case("far", [modes.sp(
            D=1e9, p0=-1e9, v0=0, vf=0, V=1e6, A=1e6, J=float("inf"))])
        e = modes.expected(case)
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case, e)
        bad = good.split()
        bad[4] = repr(-5e-7)
        self.assertEqual(modes.compare([line], [" ".join(bad)],
                                       verbose=False), 0)
        bad2 = good.split()
        bad2[4] = repr(-1e-4)
        assert_compare_rejects(self, [line], [" ".join(bad2)])
        # Absolute position does not inflate the tolerance: one ulp off a
        # binary64 target at p0 = 1e9 is rejected.
        case2 = modes.make_case("abspos", [modes.sp(
            D=1, p0=1e9, v0=0, vf=0, V=1, A=1, J=float("inf"))])
        line2 = modes.format_case_line(case2.key, case2)[0]
        good2 = modes.good_result_line(case2)
        toks = good2.split()
        pf = float(Fraction(toks[4]))
        toks[4] = repr(math.nextafter(pf, math.inf))
        assert_compare_rejects(self, [line2], [" ".join(toks)])

    def test_tiny_duration_correctly_rounded(self):
        for D in (1e-30, 1e-40):
            case = modes.make_case("tiny", [modes.sp(
                D=D, v0=1, vf=1, V=2, J=float("inf"))])
            e = modes.expected(case)
            line = modes.format_case_line(case.key, case)[0]
            good = modes.good_result_line(case, e)
            self.assertEqual(modes.compare([line], [good], verbose=False), 0)
            bad = good.split()
            bad[2] = repr(float(e.T.as_float()) * 1.001)
            assert_compare_rejects(self, [line], [" ".join(bad)])

    def test_review_breakages_are_caught(self):
        # TimeIfNecessary must ignore af only when af is zero.
        c_af = modes.make_case("tifaf", [modes.sp(
            D=1, v0=0, a0=0, vf=0, af=1, V=1, A=1, J=1)],
            "position", "TimeIfNecessary")
        self.assertEqual(modes.expected(c_af).axes[0].effective_mode, "Time")
        c_rest = modes.make_case("tifrest", [modes.sp(
            D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1)],
            "position", "TimeIfNecessary")
        self.assertEqual(modes.expected(c_rest).axes[0].effective_mode, "None")
        # Interior velocity-limit check.
        case = self.cases["rest_to_rest_2"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        toks = good.split()
        idx = sample_token_index(toks, case.n, 1, 0, 1)
        toks[idx] = "100"
        assert_compare_rejects(self, [line], [" ".join(toks)])
        # Disabled-axis interior sample check.
        case = self.cases["disabled_nonsense"]
        line = modes.format_case_line(case.key, case)[0]
        good = modes.good_result_line(case)
        toks = good.split()
        idx = sample_token_index(toks, case.n, 1, 1, 0)
        toks[idx] = repr(float(Fraction(toks[idx]) + 1.0))
        assert_compare_rejects(self, [line], [" ".join(toks)])
        # Duration search must check every problem, not just the first two.
        blocked_case = modes.make_case("three_blocked", [
            modes.sp(D=0.25, V=1, A=1, J=float("inf")),
            modes.sp(D=0.5, V=1, A=1, J=float("inf")),
            modes.sp(D=0, v0=1, vf=1, V=1, A=1, J=float("inf")),
        ])
        self.assertAlmostEqual(
            modes.expected(blocked_case).T.as_float(), 4.0, places=12)
        # Permutation must permute the motions, not only preserve T.
        specs = [
            dict(D=1, v0=0, a0=0, vf=0, af=0, V=1, A=1, J=1),
            dict(D=0.4, v0=0.2, a0=0.1, vf=0, af=0, V=1, A=1, J=1),
            dict(D=-0.3, v0=0, a0=0, vf=0.1, af=0, V=1, A=1, J=1),
        ]
        orig = modes.make_case("perm_orig", specs)
        e = modes.expected(orig)
        n = 3
        good = modes.good_result_line(orig, e).split()
        perm = [2, 0, 1]
        def perm_states(st):
            out = []
            for j in perm:
                out += st[3 * j:3 * j + 3]
            return out
        new = good[:4]
        new[0] = "perm_new"
        new += perm_states(good[4:4 + 3 * n])
        rest = good[4 + 3 * n:]
        m = int(rest[1])
        tail = ["extra", str(m)]
        rpos = 2
        for _ in range(m):
            t = rest[rpos]; rpos += 1
            st = rest[rpos:rpos + 3 * n]; rpos += 3 * n
            tail += [t] + perm_states(st)
        permuted = modes.make_case("perm_new", [specs[j] for j in perm])
        self.assertEqual(modes.compare(
            [modes.format_case_line("perm_new", permuted)[0]],
            [" ".join(new + tail)], verbose=False), 0)
        # Applying the permuted states to the unpermuted axes must fail.
        wrong = good[:4] + good[4:4 + 3 * n]
        wrong_tail = []
        rpos = 2
        for _ in range(m):
            t = rest[rpos]; rpos += 1
            st = rest[rpos:rpos + 3 * n]; rpos += 3 * n
            wrong_tail += [t] + perm_states(st)
        # Good unpermuted line as is; now swap labels by feeding original case
        # the permuted motions.
        wrong_line = " ".join(["perm_orig"] + good[1:4] + perm_states(good[4:4 + 3 * n]) + rest[0:2] + wrong_tail)
        assert_compare_rejects(
            self, [modes.format_case_line("perm_orig", orig)[0]], [wrong_line])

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
