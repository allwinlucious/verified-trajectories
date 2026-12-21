"""Regressions for the arbitrary-state velocity profile format and bounds."""
import math
import tempfile
import unittest
from pathlib import Path

from check_profiles import check, compare_velocity_state_time


class VelocityStateChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"# cases\n\nx vstate {case}\n")
            results.write_text(f"x ok {result}\n")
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
        for n in (4, 5):
            self.verify("0 1 0.5 0 1 1",
                        f"{1 + 8*math.ulp(1.)} {n*math.ulp(0.)} 0 -1 0.5 {-8*math.ulp(1.)}",
                        "optimality" if n > 4 else None)

    def test_irrational_triangle_boundary_cannot_round_to_one(self):
        for n in (7, 8):
            d = 1 + n*math.ulp(1.)
            self.verify("0 0 0.9999999999999999 0 2 1", f"{d} 0 {d} 1 {d*d} 0",
                        "optimality" if n == 8 else None)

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

    def test_large_reversal_allows_rounding_of_velocity_excursions(self):
        self.verify("2000 1e6 -2000 1e6 1e6 1e-6", "2e12 4e-3 2e12 -1e-6 -2000 1e6")
        self.verify("2000 1e6 -2000 1e6 1e6 1e-6", "2e12 9e-3 2e12 -1e-6 -7000 1e6", "target")

    def test_total_time_cap_includes_all_three_phases(self):
        self.verify("0 0 1 0 1 1", "1 1e13 1 0 0 0", "duration over limit")

    def test_negative_twice_peak_is_below_the_positive_root(self):
        self.assertEqual(compare_velocity_state_time(1, 0, -2, 1, -2, 10, 1), -1)

    def test_reject_out_of_range_input(self):
        for case in ("0 0 0 2 1 1", "0 -2 0 0 1 1", "2001 0 0 0 1 1",
                     "0 0 0 0 1 0", "0 0 0 0 1e7 1"):
            self.verify(case, "0 0 0 0 0 0", "range")
