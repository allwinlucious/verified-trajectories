"""The checker of rattle/multi_axis accepts a correct answer and refuses a wrong one."""
import unittest

from check_multi_axis import INVALID, TOO_LONG, cases, check_line

UNIT = (1.0, 1.0, 1.0, 1.0)


def answer(*profiles):
    return ["ok", str(len(profiles))] + [repr(x) for profile in profiles for x in profile]


class Checker(unittest.TestCase):
    # The fastest move over 2 with all limits 1 has r = 1, h = 0, c = 0, k = 1.
    two = (2.0, 1.0, 1.0, 1.0)
    fastest = (1.0, 0.0, 0.0, 1.0)

    def test_accepts_the_fastest_move(self):
        for mode in ("together", "straight"):
            self.assertEqual(check_line(mode, [self.two, self.two], answer(self.fastest, self.fastest)), "ok")

    def test_refuses(self):
        r, h, c, k = self.fastest
        wrong = {
            "jerk limit": (r, h, c, 1.0000001),
            "against the distance": (r, h, c, -1.0),
            "misses the target": (r, h, c, 0.999999),
            "passes the target": (r, h, 0.000001, k),
            "not time-optimal": (1.0, 0.0, 1.0, 2.0 / 3.0),
        }
        for reason, profile in wrong.items():
            with self.subTest(reason), self.assertRaisesRegex(AssertionError, reason):
                check_line("straight", [self.two], answer(profile))

    def test_refuses_an_axis_that_stands_still(self):
        short = (1e-8, 1.0, 1.0, 1.0)
        for mode in ("together", "straight"):
            with self.assertRaisesRegex(AssertionError, "misses the target"):
                check_line(mode, [self.two, short], answer(self.fastest, (1.0, 0.0, 0.0, 0.0)))
            with self.assertRaisesRegex(AssertionError, "misses the target"):
                check_line(mode, [short], answer((0.0, 0.0, 0.0, 0.0)))

    def test_refuses_different_times_and_durations(self):
        slower = (1.0, 0.0, 1.0, 2.0 / 3.0)
        with self.assertRaisesRegex(AssertionError, "the times differ"):
            check_line("straight", [self.two, self.two], answer(self.fastest, slower))
        with self.assertRaisesRegex(AssertionError, "no common duration"):
            check_line("together", [self.two, self.two], answer(self.fastest, slower))
        with self.assertRaisesRegex(AssertionError, "incomplete answer"):
            check_line("together", [self.two, self.two], ["ok", "2"] + answer(self.fastest)[2:])

    def test_refuses_wrong_errors(self):
        for status in (INVALID, TOO_LONG):
            with self.assertRaises(AssertionError):
                check_line("together", [UNIT], [status, "0"])
        with self.assertRaises(AssertionError):
            check_line("together", [], ["ok", "0"])
        with self.assertRaises(AssertionError):
            check_line("together", [(1.0, 0.0, 1.0, 1.0)], answer((0.0, 0.0, 0.0, 0.0)))

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(cases(50)), repr(cases(50)))


if __name__ == "__main__":
    unittest.main()
