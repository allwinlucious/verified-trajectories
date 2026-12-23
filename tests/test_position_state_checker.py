"""Regressions for the arbitrary-state position profile format and bounds."""
import math
import tempfile
import unittest
from pathlib import Path

from check_profiles import check, compare_position_state_time


class PositionStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx pstate {case}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_state", cases, results)
            else:
                self.assertEqual(check("position_state", cases, results), 1)

    def test_nonzero_velocity_stationary_must_take_zero_time(self):
        # Bug caught: returning a return loop when already at (pf, vf).
        self.verify("0 1 1 1 1", "0 0 0 0 0 1")
        self.verify("0 1 1 1 1", "5e-324 0 0 0 0 1", "stationary")

    def test_subnormal_below_ramp_jumps_to_return_loop(self):
        # Bug caught: treating a subnormal displacement below D_ramp as a
        # direct ramp, although same-sign velocities force a return loop.
        self.verify("-5e-324 3 3 3 2", "3 0 3 -2 0 3")
        self.verify("-5e-324 3 3 3 2", "0 0 0 0 0 3", "optimality")
        self.verify("5e-324 -3 -3 3 2", "3 0 3 2 0 -3")

    def test_plateau_and_diagnostics(self):
        case = "2 0 0 1 1"
        self.verify(case, "1 1 1 1 2 0")
        for fields, reason in [
            ("1 1 1 1 2 1", "reported"), ("1 -1 1 1 0 0", "negative"),
            ("1 1 1 2 4 0", "jerk"), ("2 0 2 1 4 0", "over limit"),
            ("1 0 1 1 1 0", "target"), ("1 1 0 1 1.5 1", "target"),
            ("nan 1 1 1 2 0", "nonfinite"), ("1 1 1 1 2", "width"),
            ("1 1 1 1 2 0\nx ok 1 1 1 1 2 0", "duplicate"),
        ]:
            with self.subTest(fields=fields):
                self.verify(case, fields, reason)

    def test_branch_boundaries(self):
        self.verify("0.5 0 1 1 1", "1 0 0 1 0.5 1")
        self.verify("1.5 0 0 1 1", "1 0.5 1 1 1.5 0")

    def test_reversal_reaches_target_behind(self):
        # Bug caught: refusing or mis-signing a move whose target velocity
        # and displacement require braking through zero velocity.
        self.verify("1 2 0 5 1", "3 0 1 -1 1 0")

    def test_position_error_allowance_grows_with_the_duration(self):
        case = "6998 0 0 1 1"
        self.verify(case, "1 6997 1 1 6998 0")
        # 4 * 2^-52 * v_max * T is about 7 ulps of 6998.
        short = 6997 - 16 * math.ulp(6997.)
        self.verify(case, f"1 {short!r} 1 1 {6998 - 16 * math.ulp(6998.)!r} 0", "target")

    def test_end_velocity_may_pass_the_limit_by_a_rounding_only(self):
        # The direct ramp 0 -> v_max, its time rounded up: the excess may be 2^-51 v_max, not more.
        for ulps, error in ((1, None), (4, "over limit")):
            r = 1 + ulps * math.ulp(1.)
            self.verify("0.5 0 1 1 1", f"{r!r} 0 0 1 {r * r / 2!r} {r!r}", error)

    def test_refuse_a_move_longer_than_7000_seconds(self):
        refusal = ("0 0 0 0 0 0", None, "ErrorTrajectoryDuration")
        # T* = 6999 + 1 = 7000 is accepted, one ulp more is not.
        self.verify("6999 0 0 1 1", "1 6998 1 1 6999 0")
        self.verify(f"{math.nextafter(6999., 1e9)!r} 0 0 1 1", *refusal)
        self.verify("-1e308 0 0 1 1", *refusal)
        self.verify("6999 0 0 1 1", refusal[0], "status", refusal[2])

    def test_total_time_cap_includes_all_three_phases(self):
        self.verify("1 0 0 1 1", "1 7000 1 0 0 0", "duration over limit")

    def test_negative_twice_peak_is_below_the_positive_root(self):
        self.assertEqual(compare_position_state_time(1, 0, -2, -1, 10, 1), -1)

    def test_reject_out_of_range_input(self):
        for case in ("0 2 0 1 1", "0 0 -2 1 1", "0 0 0 0 1", "0 0 0 1 0", "0 0 0 1e9 1",
                     "0 0 0 1 9e-7", "nan 0 0 1 1", "0 0 inf 1 1", "inf 0 0 1 1"):
            with self.subTest(case=case):
                self.verify(case, "0 0 0 0 0 0", status="ErrorInvalidInput")
                self.verify(case, "0 0 0 0 0 0", "Invalid|invalid|expected")


if __name__ == "__main__":
    unittest.main()
