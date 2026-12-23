"""Regression tests for the optimality proof of jerk-limited velocity control."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import check as check_profiles


class ScurveChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        self.verify_row(f"{case} 0", f"ok {result} 0", error)

    def verify_row(self, case, row, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"move jerk {case}\n")
            results.write_text(f"move {row}\n")
            run = subprocess.run([sys.executable, check_profiles.__file__, "scurve", cases, results,
                                  "--strict"], text=True, capture_output=True)
            self.assertEqual(run.returncode, int(error is not None), run.stderr)
            if error:
                self.assertIn(error, run.stderr)

    def test_rounding_the_change_hides_a_violation_on_either_side(self):
        for sign in (-1, 1):
            # For Δv = 1, T* = 2, and t is at the edge of the bound. Shift T* away by less than an ulp of Δv.
            t = 2 + sign * Fraction(1, 2**48)

            def compare(change):
                return lambda probe: check_profiles.compare_ramp_time(probe, change, 1, 1)

            check_profiles.check_optimal(t, compare(Fraction(1)))
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_profiles.check_optimal(t, compare(1 - sign * Fraction(1, 2**100)))

    def test_errors_the_range_requires(self):
        zeros = "0 0 0 0 0"
        for case, error in (("0 1 1e9 1 0", "ErrorInvalidInput"), ("nan 1 1 1 0", "ErrorInvalidInput"),
                            ("0 1 1 1 -1", "ErrorInvalidInput"), ("0 1 1 1 7001", "ErrorTrajectoryDuration"),
                            ("0 1e9 1 1 0", "ErrorTrajectoryDuration")):
            self.verify_row(case, f"{error} {zeros}")
            self.verify_row(case, f"none {zeros}", f"expected {error}")
        self.verify_row("0 1 1 1 3", f"ErrorInvalidInput {zeros}", "invalid result status")

    def test_bounds_are_relative(self):
        # Δv = 2⁻⁴⁰ needs r = 2⁻²⁰: missing it by one part in 2⁴⁰ is far below any fixed tolerance.
        change, r = 2.0**-40, 2.0**-20
        self.verify(f"0 {change} 1 1", f"{2*r} {r} 1 {change}")
        missed = change * (1 + 2.0**-40)
        self.verify(f"0 {missed} 1 1", f"{2*r} {r} 1 {change}", "profile misses")
        self.verify("0 1 1 1", f"{2 + 2.0**-47} {1 + 2.0**-48} 1 {(1 + 2.0**-48)**2}", "peak over limit")

    def test_zero_change_requires_exact_zero_even_with_underflow_allowance(self):
        case = "-2000 -2000 1e6 1e-6"
        self.verify("1e300 1e300 1 1", "0 0 0 1e300")
        self.verify(case, "0 0 0 -2000")
        self.verify(case, "5e-324 0 0 -2000", "stationary profile")

    def test_subnormal_change_cannot_be_dropped_before_taking_the_root(self):
        case = "0 -5e-324 1e-6 1e6"
        r = math.sqrt(math.ulp(0.0)) / 1000
        self.verify(case, f"{2*r} {r} -1e6 -5e-324")
        self.verify(case, "0 0 -1e6 0", "float optimality bound")

    def test_underflow_allows_one_subnormal_step_but_not_two(self):
        # A nonzero binary64 Δv gives a normal T*. Use rational Δv for T* = 2η.
        eta = Fraction(math.ulp(0.0))

        def compare(t):
            return check_profiles.compare_ramp_time(t, eta**2, 1, 1)

        for sign in (-1, 1):
            check_profiles.check_optimal((2 + sign) * eta, compare)
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_profiles.check_optimal((2 + 2*sign) * eta, compare)


if __name__ == "__main__":
    unittest.main()
