"""The checker check_moving_axes_general.py accepts right answers and refuses wrong ones."""
import math
import random
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fixed_duration_general as one  # noqa: E402
from check_moving_axes_general import INVALID, TOO_LONG, Direction, check_line, free  # noqa: E402

ONES = (1.0, 1.0, 1.0)
REST = (2.0, 0.0, 0.0, 0.0, 0.0, *ONES)                    # 4 s: up to the speed limit and down again
PASS = (1.0, 1.0, 0.0, 1.0, 0.0, *ONES)                    # possible at 1 s only, for a while
UP = [1, 4, 1.0, 1.0, 0.0, 0.0]
DOWN = [-1, 4, 1.0, 1.0, 0.0, 0.0]
STILL = [1, 4, 0.0, 0.0, 0.0, 0.0]
BACK = [-1, 4, 0.0, 0.0, 0.0, 0.0]


def words(*items):
    return [str(item) if isinstance(item, (str, int)) else repr(item) for item in items]


def rows_of(low, high, m, p=1.0):
    return [p, m, *low, *high]


class Checker(unittest.TestCase):
    def answer(self, joints, t, *rows):
        return check_line(joints, words("ok", len(rows), t, *(x for row in rows for x in row)))

    def test_right_answers(self):
        fast = rows_of(DOWN, UP, 1.0)
        self.assertEqual(self.answer([REST], 4.0, fast), "ok")
        self.assertEqual(self.answer([REST, REST], 4.0, fast, fast), "ok")
        self.assertEqual(check_line([], words(INVALID, 0)), INVALID)
        self.assertEqual(check_line([(1e300, *REST[1:])], words(TOO_LONG, 0)), TOO_LONG)

    def test_wrong_answers(self):
        fast = rows_of(DOWN, UP, 1.0)
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            self.answer([REST], 4.0, rows_of(DOWN, UP, 0.5))
        with self.assertRaisesRegex(AssertionError, "incomplete"):
            self.answer([REST, REST], 4.0, fast)
        with self.assertRaisesRegex(AssertionError, "a common duration is earlier"):
            self.answer([REST], 4.5, rows_of(DOWN, UP, 0.9))        # both ends are 2.5 m from the start
        with self.assertRaisesRegex(AssertionError, "there is a common duration"):
            check_line([REST], words(TOO_LONG, 0))
        with self.assertRaisesRegex(AssertionError, "the input is valid"):
            check_line([REST], words(INVALID, 0))
        with self.assertRaisesRegex(AssertionError, "the input is invalid"):
            check_line([(math.nan, *REST[1:])], words(TOO_LONG, 0))


    def test_wrong_programs_on_small_moves_under_large_limits(self):
        big = (9e8, 9e8, 9e8)
        small = (1e-5, 0.0, 0.0, 0.0, 0.0, *big)
        # One that never moves: at once, at a duration where the limits would hide the distance, or with a small limit.
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            self.answer([small], 0.0, rows_of(BACK, STILL, 0.0, 1e-130))
        with self.assertRaisesRegex(AssertionError, "half the limit would do"):
            self.answer([small], 1.0, rows_of(BACK, STILL, 0.0, 9e8))
        with self.assertRaisesRegex(AssertionError, "misses the target"):
            self.answer([small], 1.0, rows_of(BACK, STILL, 0.0, 1e-3))
        # One that claims a limit it can't need, one that refuses, and one that takes any motion for the earliest.
        with self.assertRaisesRegex(AssertionError, "more than the jerk limit"):
            self.answer([small], 1e-4, rows_of(BACK, STILL, 0.0, 9e8))
        with self.assertRaisesRegex(AssertionError, "there is a common duration"):
            check_line([small], words(TOO_LONG, 0))
        with self.assertRaisesRegex(AssertionError, "a common duration is earlier"):
            self.answer([(0.0, *small[1:])], 1.0, rows_of(BACK, STILL, 0.0, 1e-130))

    def test_a_program_that_only_removes_the_end_accelerations(self):
        huge = 536870912.0
        joint, slow = (0.36, -1.0, 32768.0, 2.5e-5, 0.0, huge, huge, huge), (6998.0, 0.0, 0.0, 0.0, 0.0, *ONES)
        cruise = rows_of(DOWN, UP, 1.0)
        for p in (huge, 65536.0, 1.0, 1e-6, 1e-12):
            with self.subTest(p=p), self.assertRaisesRegex(AssertionError, "misses the target|end speed|half the limit would do|no middle takes this long"):
                self.answer([joint, slow], 7000.0, rows_of(BACK, STILL, 0.0, p), cruise)
        with self.assertRaisesRegex(AssertionError, "there is a middle|half the limit would do"):
            self.answer([joint, slow], 7000.0, rows_of([-1, 1, 0.0, 0.0, 0.0, 0.0], [1, 1, 32768.0, 0.0, 0.0, 0.0], 0.0, 32768.0), cruise)

    def test_programs_that_ignore_a_change_of_speed_just_beyond_reach(self):
        past = 2.0**-44
        with self.assertRaisesRegex(AssertionError, "half the limit would do"):
            self.answer([(1 + past, 1.0, 0.0, 1 - past, 0.0, *ONES)], 1.0, rows_of(BACK, STILL, 0.0))
        drift = rows_of([-1, 1, 0.0, 0.0, 0.0, 0.0], [1, 1, 0.5, 0.0, 0.0, 0.0], 0.0, 0.5)
        with self.assertRaisesRegex(AssertionError, "there is a middle"):
            self.answer([(8.47916666666715, 0.875, 0.5, 1 - 2.0**-43, 0.0, *ONES)], 8.5, drift)

    def test_the_earliest_duration_for_a_tiny_speed(self):
        joint, t = (0.0, 0.0, 0.0, 2.0**-850, 0.0, 1.0, 1.0, 1e-6), 4.750762271635949e-125
        self.assertIsNone(free([joint], math.nextafter(t, 0)))
        self.assertIsNotNone(free([joint], t))

    def test_the_earliest_common_duration(self):
        self.assertIsNone(free([REST], math.nextafter(4.0, 0)))
        self.assertIsNotNone(free([REST], 4.0))
        self.assertIsNone(free([PASS], math.nextafter(1.0, 0)))
        self.assertIsNotNone(free([PASS], 1.0))
        # Together they have to wait until the first can reach its target again.
        self.assertIsNone(free([PASS, REST], 5.0))
        self.assertIsNotNone(free([PASS, REST], 5.3))

    def test_the_bound_is_above_the_reach_and_close_on_short_intervals(self):
        rng, tried = random.Random(5), 0
        while tried < 300:
            joint = (0.0, *one.joint_case(rng, "ordinary"))
            down, j = rng.random() < 0.5, Q(joint[7])
            way, side = Direction(joint, down), one.side(joint, down)
            low = Q(rng.uniform(0, 6) * (joint[5] / joint[6] + joint[6] / joint[7])) * j
            width = low * Q(10.0 ** rng.uniform(-9, 0))
            at = low + width * Q(rng.random())
            if not one.possible(side, at):
                continue
            tried += 1
            self.assertFalse(way.impossible(low, low + width))
            reach, bound = one.furthest(side, at, 300), way.bound(low, low + width)
            self.assertGreaterEqual(bound, reach - Q(1, 2**250))
            self.assertLessEqual(way.bound(at, at), reach + Q(1, 2**250))
            speed = 4 * way.v + 4 * way.a ** 2
            self.assertLessEqual(bound, reach + 2 * width * speed)


if __name__ == "__main__":
    unittest.main()
