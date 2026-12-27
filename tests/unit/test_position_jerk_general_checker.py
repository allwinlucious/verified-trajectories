"""Regressions for signed switch times, extrema, errors and general-state inputs."""
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check import check
from common import isolate_roots, pjgeneral_bounds

ZEROS = "0 0 0 0 0 0"


class GeneralChecker(unittest.TestCase):
    def verify(self, case, result, error=None):
        with tempfile.TemporaryDirectory() as work:
            cases, results = Path(work)/"cases", Path(work)/"results"
            cases.write_text(f"x pjgeneral {case}\n")
            results.write_text(f"x {result}\n")
            if error:
                with self.assertRaisesRegex(ValueError, error):
                    check("position_jerk_general", cases, results)
            else:
                self.assertEqual(check("position_jerk_general", cases, results), 1)

    def test_reflection_and_nonzero_target_acceleration(self):
        self.verify("-1 0 -1 0 1 0.5 1 1", "ok -1 1 1 0 0 0.6666666666666666")
        self.verify("0 0 -1 0.5 2 1 2 3", "ok 1 -1 1 0 0 0")

    def test_speed_peak_hidden_between_switches(self):
        self.verify("0 0 0 0 0 0.75 1 1", "ok 1 1 1 0 0 0", "inside phase")

    def test_no_motion_is_no_answer_for_another_place(self):
        """No motion at all ends within 2^-43 V (0 + 2^-1022/J), 2.8e-321, of the target. That is no rounding error of a
        move that takes no time, so the detour of 4 s is the only answer."""
        for d in ("5e-324", "1e-320"):
            self.verify(f"{d} 0 1 0 1 1 1 1", "ok -1 1 1 0 0 0")
        # Standing still is the last motion before a pause here, but 5e-324 is no rounding error of itself.
        self.verify("5e-324 0 1 0 1 1 1 1", "ok 1 1 -1 0 0 0", "than a rounding error")
        self.verify("1e-320 0 1 0 1 1 1 1", "ok 1 1 -1 0 0 0", "misses its target")

    def test_nonminimum_and_nonstationary_loops(self):
        self.verify("0 0 1 0 1 1 1 1", "ok -1 1 1 0 0 0", "stationary")
        self.verify("2 0 0 0 0 2 1 1", "ok 1 0.5 0.5 0 0 7", "optimality")
        self.verify("2 0 0 0 0 2 1 1", "fallback 4398046511104", "output width")
        self.verify("2 0 0 0 0 2 1 1", f"fallback {ZEROS}", "invalid result status")

    def test_short_cruise_can_pass_position_but_miss_time_bound(self):
        self.verify("2 0 0 0 0 2 1 1", "ok 1 1 1 0 0 4e-15", "optimality")

    def test_bad_contact_and_malformed_rows(self):
        case = "2 0 0 0 0 2 1 1"
        self.verify(case, "ok 1 1 1 0 0 0")
        for row, error in (("ok 1 1 1 -1 0 0", "negative"), ("ok 1 1 1 0 0 -1", "negative"),
                           ("ok 0 1 1 0 0 0", "sign"), ("ok 1 1 0 0 0 0", "target"), ("ok 1 1 1 0 0 1", "target"),
                           ("ok 1 2 2 0 0 0", "acceleration"), ("ok 1 nan 1 0 0 0", "nonfinite"),
                           ("ok 1 1 1 0 0", "width"), ("ok 1 1 1 0 0 0\nx ok 1 1 1 0 0 0", "duplicate")):
            with self.subTest(row=row):
                self.verify(case, row, error)

    def test_a_row_that_stands_still_misses_the_target_for_its_size(self):
        # tests/attacks/position_jerk_general: 2^-20 at V = A = 2^29 is within the bounds relative to V.
        case = "9.5367431640625e-07 0 0 0 0 536870912 536870912 1"
        self.verify(case, "ok 1 0.0078125 0.0078125 0 0 0")
        self.verify(case, "ok 1 0 0 0 0 0.03125", "for its size")

    def test_final_state_within_the_proved_bounds(self):
        # 2^-42 passes; an allowance of 2^-40 would be too narrow.
        self.verify("0 0 0 0 0 1 1 1", "ok 1 0 0 0 0 2e-13", "stationary")
        self.verify("2 0 0 2.2737367544323206e-13 0 1 1 1", "ok 1 1 1 0 0 0", "target")

    def test_invalid_input_is_refused(self):
        for case in ("0 1 1 0 0 1 1 1", "0 0 0 1 -1 1 1 1", "0 0 0 0 0 1 1 0", "0 0 0 0 2 1 1 1",
                     "nan 0 0 0 0 1 1 1", "0 inf 0 0 0 1 1 1", "0 0 0 0 0 1e9 1 1", "0 0 0 0 0 1 9.99999999999999e-7 1",
                     "0 -1 -5e-324 0 0 1 1 1", "0 1.0000000000000002 0 0 0 1 1 1"):
            with self.subTest(case=case):
                self.verify(case, f"ErrorInvalidInput {ZEROS}")
                self.verify(case, "ok 1 0 0 0 0 0", "expected ErrorInvalidInput")
                self.verify(case, "ErrorInvalidInput 1 0 0 0 0 0", "expected ErrorInvalidInput")
        self.verify("0 -1 1 1 1 1 1 1", "ok 1 1 -1 2 0 0")
        self.verify("0 -1 1 1 1 1 1 1", f"ErrorInvalidInput {ZEROS}", "invalid result status")

    def test_too_long_motion_is_refused(self):
        # Rest to rest with unit limits takes D + 2 seconds.
        self.verify("6998 0 0 0 0 1 1 1", "ok 1 1 1 0 0 6996")
        self.verify("6998 0 0 0 0 1 1 1", f"ErrorTrajectoryDuration {ZEROS}", "wrongly refused")
        self.verify("6998.000000000001 0 0 0 0 1 1 1", f"ErrorTrajectoryDuration {ZEROS}")
        self.verify("10001 0 0 0 0 1 1 1", f"ErrorTrajectoryDuration {ZEROS}")
        self.verify("10001 0 0 0 0 1 1 1", "ok 1 1 1 0 0 9999", "expected ErrorTrajectoryDuration")

    def test_enclosures(self):
        # A double root next to the grid may exist or not, a simple one does.
        self.assertIn((1, 1, True), list(isolate_roots([1, -2, 1], 0, 2)))
        lo, hi = pjgeneral_bounds(tuple(map(Q, (2, 0, 0, 0, 0, 2, 1, 1))))
        self.assertTrue(lo <= 4 <= hi and hi - lo < Q(1, 2**70))
        self.assertEqual(pjgeneral_bounds(tuple(map(Q, (0, 0, 1, 0, 1, 1, 1, 1)))), (0, 0))
        # The last ramp has length 0 and the switch is a square root, forwards and backwards.
        for case in ((0.0, -0.29963320675926286, 25287.2886404759, 0.29963320675926286, 25287.2886404759,
                      0.29963320675926286, 188746439.27719417, 533524783.26984847),
                     (0.0, 0.29963320675926286, -25287.2886404759, -0.29963320675926286, -25287.2886404759,
                      0.29963320675926286, 188746439.27719417, 533524783.26984847)):
            lo, hi = pjgeneral_bounds(tuple(map(Q, case)))
            self.assertTrue(0 < lo <= hi <= lo*(1 + Q(1, 2**70)))

    def test_duration_on_the_edge_of_the_bound(self):
        # 1 - 4e-300 units of 2^-52 T* from T*, closer than the first enclosure of T* can tell, then just past it.
        case = "0 1e-300 1 0 1 1 1 999999999.9999999"
        self.verify(case, "ok -1 1 1 4.4408920985006262e-16 4.4408920985006257e-16 0")
        self.verify(case, "ok -1 1 1 4.4408920985006270e-16 4.4408920985006270e-16 0", "optimality")


if __name__ == "__main__":
    unittest.main()
