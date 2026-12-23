"""Regressions for the moving-state jerk position profile format and bounds."""
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Underflow, localcontext
from fractions import Fraction
from io import StringIO
from pathlib import Path

from check_profiles import _t_star_dec, check, compare_position_jerk_state_time
from position_jerk_state_optimality import compare


class PositionJerkStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx pjstate {case}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_jerk_state", cases, results)
            else:
                self.assertEqual(check("position_jerk_state", cases, results), 1)

    def test_invalid_input_is_refused(self):
        zeros = "0 0 0 0 0 0 0 0 0"
        for case in ("nan 0 0 2 1 1", "inf 0 0 2 1 1", "1 0 0 1e9 1 1", "1 0 0 1 1e9 1", "1 0 0 1 1 1e9",
                     "1 0 0 9.99999999999999e-7 1 1", "1 0 0 1 1 0", "1 2.5 0 2 1 1", "1 0 -2.5 2 1 1"):
            with self.subTest(case=case):
                self.verify(case, zeros, status="ErrorInvalidInput")
                self.verify(case, zeros, "expected ErrorInvalidInput")

    def test_too_long_motion_is_refused(self):
        zeros = "0 0 0 0 0 0 0 0 0"
        # Rest to rest with unit limits takes D + 2 seconds: 6998 is the last D that fits.
        self.verify("6999 0 0 1 1 1", zeros, status="ErrorTrajectoryDuration")
        self.verify("6999 0 0 1 1 1", "1 0 6997 1 0 1 6999 0 0", "expected ErrorTrajectoryDuration")
        self.verify("6998 0 0 1 1 1", "1 0 6996 1 0 1 6998 0 0")
        self.verify("2 0 0 2 1 1", zeros, "duration wrongly refused", status="ErrorTrajectoryDuration")

    def test_rejects_errors_over_the_relative_bounds(self):
        # Both pass the fixed 2e-9 and 1e-9 allowances this range no longer has.
        self.verify("2 0 0 2 2 1", "1 0 0 1.000000000001 0 1 2 0 0", "target velocity")
        self.verify("2 0 0 2 2 1", "1 0 1e-12 1 0 1 2 0 0", "target position")

    def test_symmetric_no_cruise_profile(self):
        # Two triangular ramps through peak velocity 1 cover D=2 in T*=4.
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 1 2 0 0")

    def test_zero_time_for_identical_moving_states(self):
        self.verify("0 1 1 1 2 1", "0 0 0 0 0 0 0 1 0")

    def test_exact_time_allowance(self):
        # The rises exhaust the relative allowance. Only four tiny steps remain.
        for cruise, error in (("2e-323", None), ("2.5e-323", "optimality")):
            self.verify("2 0 0 2 1 1",
                        f"1.0000000000000002 0 {cruise} 1.0000000000000002 0 1 2.0000000000000013 0 0",
                        error)

    def test_rejects_reduced_jerk(self):
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 0.9999999999999999 1.9999999999999998 0 0", "jerk")

    def test_rejects_nonzero_jerk_at_zero_time(self):
        self.verify("0 1 1 1 2 1", "0 0 0 0 0 1 0 1 0", "jerk")

    def test_only_known_differences(self):
        with tempfile.TemporaryDirectory() as work:
            cases, profiles, oracle = (Path(work)/name for name in ("cases", "profiles", "oracle"))
            cases.write_text("x pjstate 0 0.5 0.5 1 2 1\n")
            profiles.write_text("x ok 0 0 0 0 0 0 0 0.5 0\n")
            oracle.write_text("x 0 4 -0.5 0\n")
            with redirect_stdout(StringIO()) as output:
                compare(cases, profiles, oracle)
            self.assertIn("Ruckig worst of 1", output.getvalue())
            self.assertNotIn("worst outside", output.getvalue())

    def test_rejects_wrong_velocity(self):
        self.verify("2 0 0 2 1 1", "1 0 0 0.5 0 1 1.875 0.75 0", "target velocity")

    def test_rejects_wrong_position(self):
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 -1 -2 0 0", "target position")

    def test_rejects_wrong_diagnostic(self):
        self.verify("2 0 0 2 1 1", "1 0 0 1 0 1 3 0 0", "incorrect reported endpoint")

    def test_rejects_stationary_direct_ramp(self):
        self.verify("0.5 0 0.015625 1 1e6 0.0000152587890625",
                    "0 0 64 0 0 0.0000152587890625 0 0 0", "target velocity")

    def test_large_acceleration_limit_does_not_hide_position_error(self):
        # Correct duration and final velocity, but the cruise leaves us short.
        self.verify("2 0 0 2 1e6 1", "0.75 0 1 0.75 0 1 1.40625 0 0", "target position")

    def test_rejects_nonoptimal_profile(self):
        # A lower peak with a cruise reaches the target but is not time-optimal.
        self.verify("2 0 0 2 1 1", "0.5 0.5 2.5 0.5 0.5 1 2 0 0", "optimality")

    def test_rejects_limit_violations(self):
        # Peak acceleration 1 exceeds a_max=0.5 on the first ramp.
        self.verify("2 0 0 2 0.5 1", "1 0 0 1 0 1 2 0 0", "acceleration over limit")
        # Peak velocity 1 exceeds v_max=0.5.
        self.verify("2 0 0 0.5 1 1", "1 0 0 1 0 1 2 0 0", "velocity over limit")

    def test_decimal_time_near_direct_ramp(self):
        # The rounded displacement at zero peak increment already exceeds D.
        with localcontext() as ctx:
            ctx.Emin = -1000
            ctx.traps[Underflow] = True
            t = _t_star_dec(2**-120, -5e-324, 2**-80, 1, 2, 1)
            self.assertEqual(float(t), 2**-39)

    def test_comparator_signs(self):
        args = (2, 0, 0, 2, 1, 1)  # D, v0, vf, v_max, a_max, j_max; T* = 4
        self.assertLess(compare_position_jerk_state_time(3.9, *args), 0)
        self.assertEqual(compare_position_jerk_state_time(4, *args), 0)
        self.assertGreater(compare_position_jerk_state_time(4.1, *args), 0)

    def test_moving_time_probes_one_step_apart(self):
        tiny = Fraction(1, 2**1074)
        for t, case in (
            (2, (3, 1, 2, 3, 1, 1)),                # direct
            (2.5, (2.578125, 1, .6875, 3, 1, 1)),  # triangular
            (4, (4.875, 0, 1.75, 3, 1, 1)),        # mixed
            (7, (12, 0, 1, 4, 1, 1)),              # saturated
            (4, (-6.875, -1.75, -1, 2, 2, 1)),     # reflected cruise
        ):
            for sign in (-1, 0, 1):
                with self.subTest(case=case, sign=sign):
                    probe = Fraction(t) + sign*tiny
                    self.assertEqual(compare_position_jerk_state_time(probe, *case), sign)


if __name__ == "__main__":
    unittest.main()
