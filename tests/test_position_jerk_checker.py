"""Regression tests for the optimality proof in the position_jerk checks."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from check_profiles import EPS, ETA, check_optimal, compare_position_jerk_time, position_jerk_result


def make_fields(r, h, c, k):
    x_end = ((k * r) * (r + h)) * ((2.0 * r + h) + c)
    return (r, h, c, k, x_end, 0.0, 0.0)


def floats(case):
    """A case as the checker reads it: binary64 inputs."""
    return tuple(map(float, case))


class PositionJerkChecker(unittest.TestCase):
    def test_enforces_exact_eight_ulp_bound_in_all_four_regimes(self):
        # Each case has exact dyadic T* = 4*r + 2*h + c in one of the four regimes:
        # 1. Triangular, no cruise: D = 2, v = 2, a = 2, j = 1 -> r=1, h=0, c=0, T*=4
        # 2. Triangular, cruise:    D = 4, v = 1, a = 2, j = 1 -> r=1, h=0, c=2, T*=6
        # 3. Trapezoidal, no cruise: D = 6, v = 4, a = 1, j = 1 -> r=1, h=1, c=0, T*=6
        # 4. Trapezoidal, cruise:   D = 8, v = 2, a = 1, j = 1 -> r=1, h=1, c=1, T*=7
        regimes = [
            ("triangular_no_cruise", (Q(2), Q(2), Q(2), Q(1), Q(0)), 1.0, 0.0, 0.0, 1.0, 4),
            ("triangular_cruise", (Q(4), Q(1), Q(2), Q(1), Q(0)), 1.0, 0.0, 2.0, 1.0, 6),
            ("trapezoidal_no_cruise", (Q(6), Q(4), Q(1), Q(1), Q(0)), 1.0, 1.0, 0.0, 1.0, 6),
            ("trapezoidal_cruise", (Q(8), Q(2), Q(1), Q(1), Q(0)), 1.0, 1.0, 1.0, 1.0, 7),
        ]
        for name, case, r, h, c, k, t_star in regimes:
            with self.subTest(regime=name):
                # Exact optimum passes.
                position_jerk_result(floats(case), "ok", make_fields(r, h, c, k))
                # +8 * 2^-52 * T* (via c, adjusting k to hit D) passes:
                # For triangular_no_cruise, bump r by +2 * 2^-52 * (T*/4) so T = T* * (1 + 8*2^-52).
                delta_ok = t_star * 8 * 2**-52
                delta_bad = t_star * 9 * 2**-52
                if name == "triangular_no_cruise":
                    # T = 4*r: +8 ulp on T is +2 ulp on r; scale k = 2/(2*r^3) stays <= 1.
                    r_ok = r + delta_ok / 4
                    k_ok = 2.0 / (2.0 * r_ok**3)
                    position_jerk_result(floats(case), "ok", make_fields(r_ok, 0.0, 0.0, k_ok))
                    r_bad = r + delta_bad / 4
                    k_bad = 2.0 / (2.0 * r_bad**3)
                    with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
                        position_jerk_result(floats(case), "ok", make_fields(r_bad, 0.0, 0.0, k_bad))
                else:
                    # T = 4*r + 2*h + c: adjust c (keeping k <= j) to test +8 vs +9 ulp directly.
                    c_ok = c + delta_ok
                    # Exact k to cover D with the slightly longer duration stays <= j = 1.
                    k_ok = float(case[0]) / (r * (r + h) * (2.0 * r + h + c_ok))
                    position_jerk_result(floats(case), "ok", make_fields(r, h, c_ok, k_ok))
                    c_bad = c + delta_bad
                    k_bad = float(case[0]) / (r * (r + h) * (2.0 * r + h + c_bad))
                    with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
                        position_jerk_result(floats(case), "ok", make_fields(r, h, c_bad, k_bad))

    def test_cli_enforces_eta_boundary_at_exact_optimum(self):
        # Exact T* = 4 for D=2, v=2, a=2, j=1 (r=1, h=c=0, k=1).
        # r = 1 + 8*2^-52 puts 4*r at T* + EPS*T*, so c adds exactly the eta term:
        # c = eta is on the bound, c = 2*eta is outside it.
        r = 1.0 + 8 * 2**-52
        k = 1.0 / r**3
        script = Path(__file__).with_name("check_profiles.py")
        with tempfile.TemporaryDirectory() as work:
            cases = Path(work) / "bound.case"
            results = Path(work) / "bound.out"
            cases.write_text("0 position 2.0 2.0 2.0 1.0 0.0\n")
            for multiple, accepted in ((1, True), (2, False)):
                fields = make_fields(r, 0.0, math.ulp(0.0) * multiple, k)
                results.write_text("0 ok " + " ".join(map(repr, fields)) + "\n")
                checked = subprocess.run(
                    [sys.executable, str(script), "position_jerk", str(cases), str(results)],
                    capture_output=True, text=True)
                if accepted:
                    self.assertEqual(checked.returncode, 0, checked.stderr)
                else:
                    self.assertEqual(checked.returncode, 1, checked.stdout)
                    self.assertIn("duration outside the float optimality bound", checked.stderr)

    def test_rejects_just_beyond_eight_ulp_both_sides_on_irrational_optimum(self):
        # D = 1, v = 10, a = 10, j = 1 -> T* = 4 * (1/2)^(1/3) (irrational).
        case = (Q(1), Q(10), Q(10), Q(1), Q(0))
        probe = lambda t: compare_position_jerk_time(t, *case[:4])
        t_approx = Q(4 * (0.5 ** (1 / 3)))
        # Strictly above (1 + 8*2^-52)*T* + eta fails.
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(t_approx * (1 + EPS + Q(1, 2**52)), probe)
        # Strictly below (1 - 8*2^-52)*T* - eta fails.
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(t_approx * (1 - EPS - Q(1, 2**52)), probe)
        # Within 7*2^-52 passes.
        check_optimal(t_approx * (1 + Q(7, 2**52)), probe)
        check_optimal(t_approx * (1 - Q(7, 2**52)), probe)

    def test_zero_distance_and_underflow_eta_term(self):
        # D = 0 accepts all zeros and rejects any nonzero duration (even <= eta).
        zero_case = (Q(0), Q(1), Q(1), Q(1), Q(0))
        position_jerk_result(floats(zero_case), "ok", make_fields(0.0, 0.0, 0.0, 0.0))
        with self.assertRaisesRegex(ValueError, "invalid stationary profile"):
            position_jerk_result(floats(zero_case), "ok", make_fields(0.0, 0.0, float(ETA), 0.0))

        # Subnormal T* = eta/2: check_optimal accepts 0 and eta, rejects 2*eta.
        tiny_opt = ETA / 2
        cmp_tiny = lambda t: int(t > tiny_opt) - int(t < tiny_opt)
        check_optimal(Q(0), cmp_tiny)
        check_optimal(ETA, cmp_tiny)
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            check_optimal(2 * ETA, cmp_tiny)

    def test_subnormal_distance_and_range_corners(self):
        # Smallest positive subnormal D = 2^-1074 with j = 1e6 (triangular no-cruise).
        d_sub = math.ulp(0.0)
        j = 1e6
        r = math.cbrt(d_sub * 2.0**600 / (2.0 * j)) * 2.0**-200
        position_jerk_result((d_sub, 1e-6, 1e-6, j, 0.0), "ok", make_fields(r, 0.0, 0.0, j))
        # Naive pow(x, 1/3) loses accuracy on scaled subnormals and is rejected.
        r_pow = (d_sub * 2.0**600 / (2.0 * j)) ** (1.0 / 3.0) * 2.0**-200
        with self.assertRaisesRegex(ValueError, "duration outside the float optimality bound"):
            position_jerk_result((d_sub, 1e-6, 1e-6, j, 0.0), "ok", make_fields(r_pow, 0.0, 0.0, j))
        # Just under the 7000 s cap: D = 6999, v = 1, a = 1e6, j = 1e6.
        r_c = math.sqrt(1.0 / j)
        c_c = 6999.0 - 2.0 * r_c
        position_jerk_result((6999.0, 1.0, 1e6, j, 0.0), "ok", make_fields(r_c, 0.0, c_c, j))

    def test_requires_the_stated_error_outside_the_range(self):
        zeros = (0.0,) * 7
        inputs = [
            ((-1.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((math.inf, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1e9, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, math.nextafter(1e-6, 0.0), 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, 1.0, math.nan), "ErrorInvalidInput"),
            # T* = D/v + 2 for a = j = v = 1: just above 7000 s, and far above.
            ((math.nextafter(6998.0, math.inf), 1.0, 1.0, 1.0), "ErrorTrajectoryDuration"),
            ((1e300, 1e8, 1e8, 1e8), "ErrorTrajectoryDuration"),
        ]
        for values, error in inputs:
            with self.subTest(inputs=values):
                case = (*values, 0.0)
                position_jerk_result(case, error, zeros)
                with self.assertRaisesRegex(ValueError, "expected " + error):
                    position_jerk_result(case, "ok", zeros)
        # T* = 7000 s exactly is still accepted.
        position_jerk_result((6998.0, 1.0, 1.0, 1.0, 0.0), "ok", make_fields(1.0, 0.0, 6996.0, 1.0))


if __name__ == "__main__":
    unittest.main()
