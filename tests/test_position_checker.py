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
    def verify(self, distance, limit, slope, t, r, k, error=None, requested=0, status="ok"):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work) / "cases", Path(work) / "results"
            cases.write_text(f"p position {distance} {limit} {slope} 0 {requested}\n")
            fields = f"{t} {r} {k} {(k*r)*(t-r)} 0" if status == "ok" else "0 0 0 0 0"
            results.write_text(f"p {status} {fields}\n")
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
        self.verify(0.006, 1e-6, 1e6, 6000 + 1e-12, 1e-12, 1e6)
        self.verify(0.006, 1e-6, 1e6, 7001.0, 1e-12, 1e6, "invalid phase durations")

    def rejected(self, distance, limit, slope, status, requested=0, error=None):
        self.verify(distance, limit, slope, 0, 0, 0, error, requested, status)

    def test_inputs_outside_the_range_must_be_rejected_with_the_stated_error(self):
        invalid, too_long = "ErrorInvalidInput", "ErrorTrajectoryDuration"
        for d, v, a in [(-1, 1, 1), ("inf", 1, 1), ("nan", 1, 1), (1, 1e9, 1), (1, 1, 9.99e-7), (1, "nan", 1)]:
            with self.subTest(d=d, v=v, a=a):
                self.rejected(d, v, a, invalid)
                self.rejected(d, v, a, too_long, error="expected ErrorInvalidInput")
        for requested in (-1, 9.99e-10, "inf", "nan"):
            self.rejected(1, 1, 1, invalid, requested)
        self.rejected(1, 1, 1, too_long, 7000.000000001)
        self.rejected(6999.000000000001, 1, 1, too_long)
        self.rejected(6999.000000000001, 1, 1, too_long, 100)
        self.rejected(6999.000000000001, 1, 1, "none", 100, "expected ErrorTrajectoryDuration")
        self.rejected(1, 1, 1, "none", 1)
        self.rejected(1, 1, 1, "none", 2, "rejected a feasible duration")

    def test_distance_and_peak_tolerances_are_relative(self):
        v = 999999999.0
        d = v * 6000
        t = d/v + 1
        self.verify(d, v, v, t, 1, v)
        self.verify(d, v, v, t, 1, math.nextafter(v, 0))
        self.verify(d, v, v, t, 1, v * (1 - 2**-48), "profile misses its target")
        self.verify(d, v, 999999999.5, t, 1, v * (1 + 2**-49), "peak over limit")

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
