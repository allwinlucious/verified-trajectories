"""Regression tests for the optimality proof in the velocity checks."""
import unittest

from check import check


class VelocityChecker(unittest.TestCase):
    def test_rejects_three_ulps_and_errors_rounded_to_two(self):
        for v0, t in [(0., 1 + 3 * 2**-52), (2**-106, 1 + 2**-51)]:
            with self.subTest(v0=v0):
                report, _ = check({"f": ("fastest", v0, 1., 1., -1., 0.)},
                                  {"f": (True, t, 1., 1., None)})
                self.assertEqual([item.split(":")[0] for item in report.failed], ["fastest 7"])

    def test_rejects_none_at_rounded_down_fastest_even_when_listed_first(self):
        inputs = (-2**-54, 1., 3., -1.)
        t = 1 / 3
        cases = {"w": ("with_duration", *inputs, t), "f": ("fastest", *inputs, 0.)}
        results = {"w": (False, 0., 0., 0., None), "f": (True, t, 3., 1., None)}
        report, _ = check(cases, results)
        self.assertEqual([item.split(":")[0] for item in report.failed], ["with_duration 6"])

    def test_holds_our_results_to_the_range_and_errors(self):
        cases = {"long": ("fastest", 0., 7001., 1., -1., 0.), "wide": ("fastest", 0., 1., 1e9, -1., 0.)}
        results = {"long": (True, 7000., 1., 7000., None, "ok"),
                   "wide": (False, 0., 0., 0., None, "ErrorTrajectoryDuration")}
        report, _ = check(cases, results)
        self.assertEqual(len(report.failed["errors: rejects exactly what the spec rejects"]), 2)


if __name__ == "__main__":
    unittest.main()
