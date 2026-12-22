"""Regression tests for the optimality proof of the position time bound."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from check_profiles import check_optimal, compare_ramp_time


class PositionChecker(unittest.TestCase):
    def verify(self, distance, limit, slope, t, r, k, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"p position {distance} {limit} {slope} 0 0\n")
            results.write_text(f"p ok {t} {r} {k} {(k*r)*(t-r)} 0\n")
            checked = subprocess.run([sys.executable, "tests/check_profiles.py", "position",
                                      cases, results, "--strict"], text=True, capture_output=True)
            self.assertEqual(checked.returncode, int(error is not None), checked.stderr)
            if error:
                self.assertIn(error, checked.stderr)

    def test_both_regimes_accept_the_relative_limit_and_reject_one_more_unit(self):
        for d, v, optimum in [(0.25, 1, 1), (0.75, 0.5, 2)]:
            for n in (-9, -8, 8, 9):
                with self.subTest(d=d, n=n):
                    t = optimum * (1 + n * 2**-52)
                    self.verify(d, v, 1, t, min(t/2, 0.5), 1,
                                "float optimality bound" if abs(n) > 8 else None)

    def test_rejects_short_time_hidden_by_rounding_the_square_root(self):
        # T* is just above 1 but rounds to 1.
        t = 1 - 8 * 2**-52
        self.verify(math.nextafter(0.25, 1), 1, 1, t, t/2, 1, "float optimality bound")

    def test_zero_distance_requires_zero_time_even_with_eta(self):
        self.verify(0, 1, 1, 0, 0, 0)
        self.verify(0, 1, 1, math.ulp(0.), 0, 0, "stationary profile")

    def test_subnormal_distance_and_slow_cruise_at_range_limits(self):
        self.verify(math.ulp(0.), 1e6, 2**18, 2**-545, 0, 0)
        self.verify(2000, 1e-6, 1e6, 2e9, 1e-12, 1e6)

    def test_underflow_allowance_is_one_smallest_float(self):
        # A nonzero binary64 distance cannot give subnormal T*, so use a rational distance.
        eta = Q(1, 2**1074)

        def compare(t):
            return compare_ramp_time(t, eta**2, Q(1), Q(1))  # T* = 2η

        for n in (1, 3):
            check_optimal(n * eta, compare)
        for n in (0, 4):
            with self.assertRaisesRegex(ValueError, "float optimality bound"):
                check_optimal(n * eta, compare)


if __name__ == "__main__":
    unittest.main()
