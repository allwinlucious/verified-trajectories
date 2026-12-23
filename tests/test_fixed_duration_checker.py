"""The checker of rattle/fixed_duration and rattle/moving_axes accepts right answers and refuses wrong ones."""
import math
import unittest
from decimal import Decimal, localcontext

from check_fixed_duration import (DIGITS, IMPOSSIBLE, INVALID, TOO_LONG, check_line, common_duration, fixed_cases,
                                  moving_cases, reason)

ONES = (1.0, 1.0, 1.0)
MOVE = (2.0, 0.0, 0.0, *ONES)                      # from rest to rest over 2: 4 s, at the speed limit
RAMPS = (0.0, 1.0, 0.0, 1.0, 0.0, 1.0)
PASS = (1.0, 1.0, 1.0, *ONES)                      # straight through at speed 1: 1 s, then not until much later
STILL = (0.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def words(status, *numbers):
    return [status, *map(repr, numbers)]


class Checker(unittest.TestCase):
    def setUp(self):
        context = localcontext()
        context.__enter__().prec = DIGITS
        self.addCleanup(context.__exit__, None, None, None)

    def fixed(self, joint, t, *row, status="ok"):
        return check_line("fixed", (*joint, t), words(status, *(row or (0,) * 6)))

    def moving(self, joints, t, *rows):
        return check_line("moving", joints, words("ok", len(rows), t, *(x for row in rows for x in row)))

    def test_accepts_right_answers(self):
        self.assertEqual(self.fixed(MOVE, 4.0, *RAMPS), "ok")
        self.assertEqual(self.fixed(PASS, 1.0, *STILL), "ok")
        self.assertEqual(self.fixed(MOVE, 3.9, status=IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(self.fixed(PASS, 3.0, status=IMPOSSIBLE), IMPOSSIBLE)
        self.assertEqual(self.fixed(MOVE, -1.0, status=INVALID), INVALID)
        self.assertEqual(self.moving([MOVE, MOVE], 4.0, RAMPS, RAMPS), "ok")
        self.assertEqual(self.moving([PASS], 1.0, STILL), "ok")

    def test_refuses_wrong_rows(self):
        wrong = {
            "jerk": (0.0, 1.0, 0.0, 1.0, 0.0, 0.999),
            "acceleration limit": (0.0, 1.0000001, 0.0, 0.9, 0.0, 1.0),
            "speed limit": (0.0, 0.9, 0.3, 0.9, 0.0, 1.0),
            "negative time": (-0.1, 1.0, 0.0, 1.0, 0.0, 1.0),
            "longer than the duration": (0.1, 1.0, 0.0, 1.0, 0.0, 1.0),
            "end speed": (0.0, 1.0, 0.0, 0.999, 0.0, 1.0),
            "misses the target": (0.0, 0.999, 0.0, 0.999, 0.0, 1.0),
            "nonfinite number": (math.nan, 1.0, 0.0, 1.0, 0.0, 1.0),
        }
        for why, row in wrong.items():
            with self.subTest(why), self.assertRaisesRegex(AssertionError, why):
                self.fixed(MOVE, 4.0, *row)

    def test_refuses_wrong_statuses(self):
        for joint, t in ((MOVE, 4.0), (MOVE, 5.0), (PASS, 1.0), (PASS, 9.0)):
            with self.subTest(joint=joint, t=t), self.assertRaisesRegex(AssertionError, "refused a duration"):
                self.fixed(joint, t, status=IMPOSSIBLE)
            with self.assertRaisesRegex(AssertionError, "the input is valid"):
                self.fixed(joint, t, status=INVALID)
        with self.assertRaisesRegex(AssertionError, "the input is invalid"):
            self.fixed(MOVE, 7001.0, *RAMPS)

    def test_refuses_wrong_common_durations(self):
        waits = (0.5, 1.0, 0.0, 1.0, 0.0, 1.0)
        with self.assertRaisesRegex(AssertionError, "a common duration is earlier"):
            self.moving([MOVE], 4.5, waits)
        with self.assertRaisesRegex(AssertionError, "joint 1: "):
            self.moving([MOVE, PASS], 4.0, RAMPS, STILL)
        with self.assertRaisesRegex(AssertionError, "incomplete answer"):
            self.moving([MOVE, MOVE], 4.0, RAMPS)
        with self.assertRaisesRegex(AssertionError, "there is a common duration"):
            check_line("moving", [MOVE], words(TOO_LONG, 0))
        with self.assertRaisesRegex(AssertionError, "the input is invalid"):
            self.moving([], 0.0)

    def test_blocked_durations(self):
        self.assertEqual([reason(PASS, Decimal(t)) for t in (0.5, 1, 3, 8)], ["far", None, "near", None])
        self.assertAlmostEqual(common_duration([PASS]), 1, places=40)
        both = common_duration([PASS, MOVE])
        self.assertTrue(both > 4 and reason(PASS, both) is None and reason(PASS, both * Decimal("0.999")) == "near")
        self.assertIsNone(common_duration([PASS, MOVE], Decimal(3)))

    def test_cases_are_deterministic(self):
        self.assertEqual(repr(fixed_cases(200)), repr(fixed_cases(200)))
        self.assertEqual(repr(moving_cases(50)), repr(moving_cases(50)))


if __name__ == "__main__":
    unittest.main()
