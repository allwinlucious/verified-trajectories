"""Regression tests for the optimality proof in the brake checks."""
import math
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from check_profiles import brake_result


def make_fields(v, a, phases):
    """Replay the CLI's unfused endpoint calculation for a candidate profile."""
    fields = []
    for d, j in phases + [(0.0, 0.0)] * (4 - len(phases)):
        fields.extend((d, j))
        next_a = a + j * d
        v = v + (a + next_a) * (d * 0.5)
        a = next_a
    return (*fields, v, a)


class BrakeChecker(unittest.TestCase):
    def verify(self, case, phases, error=None):
        fields = make_fields(*case[:2], phases)
        inputs = tuple(map(Q, case))
        if error:
            with self.assertRaisesRegex(ValueError, error):
                brake_result(inputs, "ok", fields)
        else:
            brake_result(inputs, "ok", fields)

    def test_all_regimes_accept_the_relative_limit_and_reject_one_more_unit(self):
        for sign in (-1.0, 1.0):
            for case, phases, optimum in [
                ((-0.5*sign, sign, 1, 1, 1), [(1.0, -sign)], 1.0),
                ((-sign, 0, 2, 1, 2), [(1.0, sign), (1.0, -sign)], 2.0),
                ((-1.5*sign, 0, 1, 1, 2), [(1.0, sign), (0.5, 0.0), (1.0, -sign)], 2.5),
            ]:
                for n in (-9, -8, 0, 8, 9):
                    with self.subTest(case=case, n=n):
                        delta = n * 2**-52 * optimum
                        if delta < 0 and len(phases) == 3:
                            # Shorten the hold: the acceleration still ends at zero.
                            candidate = [phases[0], (phases[1][0] + delta, 0.0), phases[2]]
                        elif delta < 0:
                            candidate = [(1.0 + delta, phases[0][1])] + phases[1:]
                        else:
                            candidate = phases + [(delta, 0.0)]
                        self.verify(case, candidate, "float optimality bound" if abs(n) > 8 else None)

    def test_strict_cli_accepts_exact_four_eta_boundary_and_rejects_five(self):
        # T* = 1. A separate phase preserves the additive term in the real sum.
        d1 = 1.0 + 8 * 2**-52
        script = Path(__file__).with_name("check_profiles.py")
        with tempfile.TemporaryDirectory() as work:
            cases = Path(work) / "bound.case"
            results = Path(work) / "bound.out"
            cases.write_text("0 brake -0.5 1.0 1.0 1.0 1.0\n")
            for n in (4, 5):
                fields = make_fields(-0.5, 1.0, [(d1, -1.0), (n * math.ulp(0.0), 0.0)])
                results.write_text("0 ok " + " ".join(map(repr, fields)) + "\n")
                checked = subprocess.run(
                    [sys.executable, script, "brake", cases, results, "--strict"],
                    capture_output=True, text=True)
                self.assertEqual(checked.returncode, int(n > 4), checked.stderr)
                if n > 4:
                    self.assertIn("float optimality bound", checked.stderr)

    def test_rejects_short_and_long_times_hidden_by_rounding_the_square_root(self):
        # T* = 2 sqrt(|v0|). Rounding sqrt first can move the acceptance boundary.
        for sign in (-1, 1):
            v0 = math.nextafter(1.0, 1.0 - sign)
            ramp = 1.0 + sign * 8 * 2**-52
            self.verify((-v0, 0, 2, 1, 2), [(ramp, 1.0), (ramp, -1.0)], "float optimality bound")
            ramp = 1.0 + sign * 7 * 2**-52
            self.verify((-v0, 0, 2, 1, 2), [(ramp, 1.0), (ramp, -1.0)])

    def test_stationary_profile_requires_zero_time_even_with_underflow_allowance(self):
        self.verify((0, 0, 1, 1, 1), [])
        self.verify((0, 0, 1, 1, 1), [(math.ulp(0.0), 0.0)], "invalid stationary profile")

    def test_rounded_root_at_cap_must_not_hide_a_one_ulp_hold(self):
        # sqrt(1 + e) rounds to 1, but the exact plateau gives T* = 2 + e.
        e = math.ulp(1.0)
        case = (-(1 + e), 0, 1, 1, 2)
        ramps = [(1.0, 1.0), (1.0, -1.0)]
        # (1 + 8e) T* = 2 + 17e + 8e². Keep the low terms in separate phases.
        for n in (8, 9):
            self.verify(case, ramps + [(17*e, 0.0), (n*e*e, 0.0)],
                        "float optimality bound" if n > 8 else None)

    def test_subnormal_optimum_allows_four_eta_on_both_sides(self):
        # At v0 = 0 and j = 1, T* = (1 + sqrt(2)) |a0|.
        eta = math.ulp(0.0)
        self.verify((0, eta, 1, 1, 1), [])
        for n in (5, 6, 13, 14):
            with self.subTest(n=n):
                # T* ≈ 9.657 eta, so integer multiples 6 through 13 are allowed.
                self.verify((0, 4*eta, 1, 1, 1), [(n*eta, 0.0)],
                            "float optimality bound" if n in (5, 14) else None)

    def test_range_corners_and_tight_headroom(self):
        v_max, a_max, j = 2**28, 2**16, 2**26  # exact ramp: the limit allows no rounding
        ramp = a_max / j
        hold = v_max / a_max - ramp
        self.verify((-v_max, 0, a_max, j, v_max), [(ramp, j), (hold, 0.0), (ramp, -j)])
        self.verify((0.5, 1.0, 2, 1, 1), [(2.0, -1.0), (1.0, 1.0)])

    def test_rejections_name_the_error(self):
        empty = (0.0,) * 10
        for case, error in [
            ((-1e6, 0.0, 1e-6, 1e6, 1e6), "ErrorTrajectoryDuration"),
            ((-7000.0, 0.0, 1.0, 1e8, 1e4), "ErrorTrajectoryDuration"),
            ((0.0, 0.0, 1e9, 1.0, 1.0), "ErrorInvalidInput"),
            ((0.0, 0.0, 1.0, 1.0, 5e-7), "ErrorInvalidInput"),
            ((2.0, 0.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((1.0, 1.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
            ((math.inf, 0.0, 1.0, 1.0, 1.0), "ErrorInvalidInput"),
        ]:
            with self.subTest(case=case):
                brake_result(case, error, empty)
                with self.assertRaisesRegex(ValueError, "expected " + error):
                    brake_result(case, "ok", empty)


if __name__ == "__main__":
    unittest.main()
