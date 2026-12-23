"""Regressions for the arbitrary-state velocity profile format and bounds."""
import math
import tempfile
import unittest
from pathlib import Path

from check_profiles import check, compare_velocity_state_time


class VelocityStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx vstate {case}\n")
            results.write_text(f"x {status} {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("velocity_state", cases, results)
            else:
                self.assertEqual(check("velocity_state", cases, results), 1)

    def test_nonzero_acceleration_stationary_must_take_zero_time(self):
        self.verify("2 -1 2 -1 1 1", "0 0 0 0 2 -1")
        self.verify("2 -1 2 -1 1 1", "0 5e-324 0 0 2 -1", "stationary")

    def test_direct_ramp_loses_to_reversal_after_subnormal_translation(self):
        self.verify("0 2 1.5 1 2 1", "1 0 0 -1 1.5 1")
        case = "5e-324 2 1.5 1 2 1"
        self.verify(case, "1 0 0 -1 1.5 1", "optimality")
        self.verify(case, "3 0 2 -1 1.5 1")
        self.verify("-5e-324 -2 -1.5 -1 2 1", "3 0 2 1 -1.5 -1")

    def test_exact_time_sum_preserves_underflow_allowance(self):
        for n in (3, 4):
            self.verify("0 1 0.5 0 1 1",
                        f"{1 + math.ulp(1.)} {n*math.ulp(0.)} 0 -1 0.5 {-math.ulp(1.)}",
                        "optimality" if n > 3 else None)

    def test_irrational_triangle_boundary_cannot_round_to_one(self):
        for n in (0, 1):
            d = 1 + n*math.ulp(1.)
            self.verify("0 0 0.9999999999999999 0 2 1", f"{d} 0 {d} 1 {d*d} 0",
                        "optimality" if n == 1 else None)

    def test_plateau_and_diagnostics(self):
        case = "0 0 2 0 1 1"
        self.verify(case, "1 1 1 1 2 0")
        for fields, reason in [
            ("1 1 1 1 2 1", "reported"), ("1 -1 1 1 0 0", "negative"),
            ("1 1 1 2 4 0", "jerk"), ("2 0 2 1 4 0", "acceleration"),
            ("1 0 1 1 1 0", "target"), ("1 1 0 1 1.5 1", "target"),
            ("nan 1 1 1 2 0", "nonfinite"), ("1 1 1 1 2", "width"),
            ("1 1 1 1 2 0\nx ok 1 1 1 1 2 0", "duplicate"),
        ]:
            with self.subTest(fields=fields):
                self.verify(case, fields, reason)

    def test_long_hold_velocity_error_grows_with_the_duration(self):
        case = "0 0 6999 0 1 1"
        # 4 * 2^-52 * a_max * T is about 7 ulps of 6999.
        self.verify(case, "1 6998 1 1 6999 0")
        short = 6998 - 16 * math.ulp(6998.)
        self.verify(case, f"1 {short!r} 1 1 {6999 - 16 * math.ulp(6999.)!r} 0", "target")

    def test_end_acceleration_may_pass_the_limit_by_a_rounding_only(self):
        # The direct ramp 0 -> a_max, its time rounded up: the excess may be 2^-51 a_max, not more.
        for ulps, error in ((1, None), (4, "acceleration")):
            r = 1 + ulps * math.ulp(1.)
            self.verify("0 0 0.5 1 1 1", f"{r!r} 0 0 1 {r * r / 2!r} {r!r}", error)

    def test_refuse_a_move_longer_than_7000_seconds(self):
        refusal = ("0 0 0 0 0 0", None, "ErrorTrajectoryDuration")
        # T* = 6999 + 1 = 7000 is accepted, one ulp more is not.
        self.verify("0 0 6999 0 1 1", "1 6998 1 1 6999 0")
        self.verify(f"0 0 {math.nextafter(6999., 1e9)!r} 0 1 1", *refusal)
        self.verify("-1e308 0 1e308 0 1 1", *refusal)
        self.verify("0 0 6999 0 1 1", refusal[0], "status", refusal[2])

    def test_total_time_cap_includes_all_three_phases(self):
        self.verify("0 0 1 0 1 1", "1 7000 1 0 0 0", "duration over limit")

    def test_negative_twice_peak_is_below_the_positive_root(self):
        self.assertEqual(compare_velocity_state_time(1, 0, -2, 1, -2, 10, 1), -1)

    def test_reject_out_of_range_input(self):
        for case in ("0 0 0 2 1 1", "0 -2 0 0 1 1", "0 0 0 0 1 0", "0 0 0 0 1e9 1",
                     "0 0 0 0 1 9e-7", "nan 0 0 0 1 1", "0 0 inf 0 1 1"):
            with self.subTest(case=case):
                self.verify(case, "0 0 0 0 0 0", status="ErrorInvalidInput")
                self.verify(case, "0 0 0 0 0 0", "Invalid|invalid|expected")
