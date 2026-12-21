"""Regressions for signed switch times, extrema and general-state inputs."""
import tempfile
import unittest
from pathlib import Path

from check_profiles import check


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

    def test_subnormal_displacement_cannot_cross_the_four_second_gap(self):
        case = "5e-324 0 1 0 1 1 1 1"
        self.verify(case, "ok 1 1 -1 0 0 0", "optimality")
        self.verify(case, "ok -1 1 1 0 0 0")

    def test_nonminimum_and_nonstationary_loops(self):
        self.verify("0 0 1 0 1 1 1 1", "ok -1 1 1 0 0 0", "stationary")
        self.verify("2 0 0 0 0 2 1 1", "ok 1 0.5 0.5 0 0 7", "optimality")
        self.verify("2 0 0 0 0 2 1 1", "fallback 4398046511104", "optimality")
        self.verify("2 0 0 0 0 2 1 1", "bridge 4398046511104", "invalid result status")

    def test_short_cruise_can_pass_position_but_miss_time_bound(self):
        self.verify("2 0 0 0 0 2 1 1", "ok 1 1 1 0 0 4e-15", "optimality")

    def test_bad_contact_and_malformed_rows(self):
        case = "2 0 0 0 0 2 1 1"
        self.verify(case, "ok 1 1 1 0 0 0")
        for row, error in (("ok 1 1 1 -1 0 0", "negative"), ("ok 0 1 1 0 0 0", "sign"),
                           ("ok 1 1 0 0 0 0", "target"), ("ok 1 1 1 0 0 1", "target"),
                           ("ok 1 2 2 0 0 0", "acceleration"), ("ok 1 nan 1 0 0 0", "nonfinite"),
                           ("ok 1 1 1 0 0", "width"), ("ok 1 1 1 0 0 0\nx ok 1 1 1 0 0 0", "duplicate")):
            with self.subTest(row=row):
                self.verify(case, row, error)

    def test_directional_headroom_in_both_time_directions(self):
        for case in ("0 1 1 0 0 1 1 1", "0 0 0 1 -1 1 1 1", "10001 0 0 0 0 1 1 1",
                     "0 0 0 0 0 1 1 0", "0 0 0 0 2 1 1 1"):
            self.verify(case, "ok 1 0 0 0 0 0", "range|headroom")
        self.verify("0 -1 1 1 1 1 1 1", "ok 1 1 -1 2 0 0")
