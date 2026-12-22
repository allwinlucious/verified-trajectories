"""Regression tests for the optimality proof of jerk-limited velocity control."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import check_profiles


class ScurveChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"move jerk {case} 0\n")
            results.write_text(f"move ok {result} 0\n")
            run = subprocess.run([sys.executable, check_profiles.__file__, "scurve", cases, results,
                                  "--strict"], text=True, capture_output=True)
            self.assertEqual(run.returncode, int(error is not None), run.stderr)
            if error:
                self.assertIn(error, run.stderr)

    def test_rounding_the_change_hides_a_violation_on_either_side(self):
        for sign in (-1, 1):
            # For Δv = 1, T* = 2. Shift it away from t by less than one ulp of Δv.
            t = 2 + sign * 2**-48
            r = t / 2
            result = f"{t} {r} 1 {r*r}"
            self.verify("0 1 1 1", result)
            self.verify(f"{sign * 2**-100} 1 1 1", result, "float optimality bound")

    def test_zero_change_requires_exact_zero_even_with_underflow_allowance(self):
        case = "-2000 -2000 1e6 1e-6"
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
