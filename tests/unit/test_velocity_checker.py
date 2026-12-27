"""The checker of `velocity` refuses the wrong programs of tests/attacks/velocity."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check import check_velocity_results


class VelocityChecker(unittest.TestCase):
    def failed(self, case, a, t):
        kind, v0, vf, *_ = case
        report, _ = check_velocity_results({"x": case}, {"x": (True, t, a, v0 + a*t, None, "ok")})
        return sorted(name for name, fails in report.failed.items() if fails)

    def test_fastest_holds_the_whole_limit(self):
        case = ("fastest", 0.0, 1e-9, 1.0, -1.0, 0.0)
        self.assertEqual(self.failed(case, 1.0, 1e-9), [])
        self.assertEqual([name[:9] for name in self.failed(case, 0.5, 1e-9)], ["fastest 8"])

    def test_no_change_takes_the_upper_limit(self):
        case = ("fastest", 1.0, 1.0, 2.0, -1.0, 0.0)
        self.assertEqual(self.failed(case, 2.0, 0.0), [])
        self.assertEqual([name[:9] for name in self.failed(case, -1.0, 0.0)], ["fastest 8"])

    def test_with_duration_does_not_stand_still(self):
        case = ("with_duration", 0.0, 1e-9, 1.0, -1.0, 1.0)
        self.assertEqual(self.failed(case, 1e-9, 1.0), [])
        self.assertEqual([name[:15] for name in self.failed(case, 0.0, 1.0)], ["with_duration 7"])


if __name__ == "__main__":
    unittest.main()
