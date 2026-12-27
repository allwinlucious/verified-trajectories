"""Jerk-limited moves without an acceleration at either end: the checker's bounds, on rows of position_jerk_general, which
answers them, and the exact comparators of their least time."""
import sys
import tempfile
import unittest
from decimal import Underflow, localcontext
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check import check
from common import _t_star_dec, compare_position_jerk_state_time, general_case

ZEROS = "0 0 0 0 0 0"


class PositionJerkStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        """`case` is D v0 vf v_max a_max j_max, and `result` the row: sign p z h k c."""
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx pjgeneral {' '.join(map(str, general_case(case.split())))}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_jerk_general", cases, results)
            else:
                self.assertEqual(check("position_jerk_general", cases, results), 1)

    def test_invalid_input_is_refused(self):
        for case in ("nan 0 0 2 1 1", "inf 0 0 2 1 1", "1 0 0 1e9 1 1", "1 0 0 1 1e9 1", "1 0 0 1 1 1e9",
                     "1 0 0 9.99999999999999e-7 1 1", "1 0 0 1 1 0", "1 2.5 0 2 1 1", "1 0 -2.5 2 1 1"):
            with self.subTest(case=case):
                self.verify(case, ZEROS, status="ErrorInvalidInput")
                self.verify(case, ZEROS, "expected ErrorInvalidInput")

    def test_too_long_motion_is_refused(self):
        # Rest to rest with unit limits takes D + 2 seconds: 6998 is the last D that fits.
        self.verify("6999 0 0 1 1 1", ZEROS, status="ErrorTrajectoryDuration")
        self.verify("6999 0 0 1 1 1", "1 1 1 0 0 6997", "expected ErrorTrajectoryDuration")
        self.verify("6998 0 0 1 1 1", "1 1 1 0 0 6996")
        self.verify("2 0 0 2 1 1", ZEROS, "duration wrongly refused", status="ErrorTrajectoryDuration")

    def test_symmetric_no_cruise_profile(self):
        # Two triangular ramps through peak velocity 1 cover D=2 in T*=4.
        self.verify("2 0 0 2 1 1", "1 1 1 0 0 0")

    def test_zero_time_for_identical_moving_states(self):
        self.verify("0 1 1 1 2 1", "1 0 0 0 0 0")

    def test_rejects_wrong_ends(self):
        self.verify("2 0 0 2 1 1", "1 1 0.5 0 0 0", "target")
        self.verify("2 0 0 2 1 1", "-1 1 1 0 0 0", "target")
        # Correct duration and final velocity, but the cruise leaves the motion short.
        self.verify("2 0 0 2 1e6 1", "1 0.75 0.75 0 0 1", "target")

    def test_rejects_nonoptimal_profile(self):
        # A lower peak with a cruise reaches the target but is not time-optimal.
        self.verify("2 0 0 2 1 1", "1 0.5 0.5 0.5 0.5 2.5", "optimality")

    def test_rejects_limit_violations(self):
        # Peak acceleration 1 exceeds a_max=0.5, and peak velocity 1 exceeds v_max=0.5.
        self.verify("2 0 0 2 0.5 1", "1 1 1 0 0 0", "acceleration over limit")
        self.verify("2 0 0 0.5 1 1", "1 1 1 0 0 0", "speed over limit|velocity over limit")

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
