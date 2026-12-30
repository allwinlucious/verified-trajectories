"""The checker of velocity control with limits per direction accepts right rows and refuses wrong ones and broken
result files."""
import math
import contextlib
import io
import os
import sys
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))

import check_velocity_directional as checker  # noqa: E402
from common import velocity_state_t_star  # noqa: E402

UP = "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000000e0 0.0000000000000000e0"
DOWN = "ok 2.5000000000000000e-1 4.7500000000000000e0 2.5000000000000000e-1 -4.0000000000000000e0 -5.0000000000000000e0 0.0000000000000000e0"


def quiet(function, *arguments):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        return function(*arguments), out.getvalue()


class VelocityDirectionalChecker(unittest.TestCase):
    def files(self, cases, results):
        folder = tempfile.mkdtemp()
        paths = []
        for name, lines in (("cases", cases), ("results", results)):
            paths.append(os.path.join(folder, name))
            with open(paths[-1], "w") as stream:
                stream.write("".join(line + "\n" for line in lines))
        return paths

    def test_wrong_rows_are_refused(self):
        code, text = quiet(checker.selftest)
        self.assertEqual(code, 0, text)

    def test_the_search_agrees_with_the_closed_form(self):
        """Whether a motion of a duration exists, from the two areas alone, is the sign that the closed form gives, at
        durations around the least one and far from it. Next to a jump the possible durations have a gap, which the
        sign of t - T* does not see, so there only the durations below the least one are compared."""
        asked = 0
        for name, case in checker.cases(300, 7):
            if not checker.valid(case):
                continue
            v0, a0, vf, af, lo, hi, j = map(Q, case)
            dv = vf - v0
            for t in (Q(1, 1000), Q(1, 7), Q(1), Q(5, 2), Q(40), Q(6999)):
                sign = checker.compare_time(t, dv, a0, af, lo, hi, j)
                there = checker.possible(t, dv, a0, af, lo, hi, j)
                asked += 1
                if sign < 0:
                    self.assertFalse(there, (name, t))
                if a0 * af <= 0 and sign >= 0:
                    self.assertTrue(there, (name, t))
        self.assertGreater(asked, 1000)

    def test_one_limit_is_the_least_time_of_the_solver_for_one_limit(self):
        """With a_min = -a_max the closed form here is that of common.py for one limit."""
        seen = 0
        for name, case in checker.cases(400, 11):
            if not (checker.valid(case) and checker.one_limit(case)):
                continue
            v0, a0, vf, af, lo, hi, j = case
            star = velocity_state_t_star(v0, a0, vf, af, hi, j)
            exact = tuple(map(Q, (a0, af, lo, hi, j)))
            dv = Q(vf) - Q(v0)
            t = Q(str(star))
            self.assertLessEqual(checker.compare_time(t * (1 - Q(1, 10**20)) - Q(1, 10**40), dv, *exact), 0, name)
            self.assertGreaterEqual(checker.compare_time(t * (1 + Q(1, 10**20)) + Q(1, 10**40), dv, *exact), 0, name)
            seen += 1
        self.assertGreater(seen, 100)

    def test_the_mirror_image_takes_the_same_time(self):
        for name, case in checker.cases(200, 3):
            if not checker.valid(case):
                continue
            v0, a0, vf, af, lo, hi, j = map(Q, case)
            for t in (Q(1, 9), Q(2), Q(300)):
                self.assertEqual(checker.compare_time(t, vf - v0, a0, af, lo, hi, j),
                                 checker.compare_time(t, v0 - vf, -a0, -af, -hi, -lo, j), name)
                self.assertEqual(checker.possible(t, vf - v0, a0, af, lo, hi, j),
                                 checker.possible(t, v0 - vf, -a0, -af, -hi, -lo, j), name)

    def test_the_limit_of_each_direction_decides(self):
        """Up to 5 the upper limit 2 gives 3 s and down to -5 the lower limit -1 gives 5.25 s."""
        up = tuple(map(Q, (0, 0, -1, 2, 4)))
        self.assertEqual(checker.compare_time(Q(3), Q(5), *up), 0)
        self.assertEqual(checker.compare_time(Q(21, 4), Q(-5), *up), 0)
        self.assertIsNotNone(checker.check_line("up", (0.0, 0.0, 5.0, 0.0, -1.0, 2.0, 4.0), UP.split()))
        self.assertIsNotNone(checker.check_line("down", (0.0, 0.0, -5.0, 0.0, -1.0, 2.0, 4.0), DOWN.split()))
        steep = "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 -4.0000000000000000e0 -5.0000000000000000e0 0.0000000000000000e0"
        with self.assertRaisesRegex(ValueError, "acceleration over limit"):
            checker.check_line("down", (0.0, 0.0, -5.0, 0.0, -1.0, 2.0, 4.0), steep.split())
        # One binary64 step past the limit is inside the allowance for rounding, and still refused: the first ramp
        # is rounded down.
        past = "ok 5.0000000000000011e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 5.0000000000000009e0 4.4408920985006262e-16"
        with self.assertRaisesRegex(ValueError, "past the limit of its direction"):
            checker.check_line("up", (0.0, 0.0, 5.0, 0.0, -1.0, 2.0, 4.0), past.split())

    def test_a_hold_of_minus_zero_is_refused(self):
        """The contract has the word 0 where there is no hold, and -0.0 is another word that compares equal to 0."""
        for case, row, why in (
            # A ramp up and back down, below the limit.
            ((0.0, 0.0, 1.0, 0.0, -1.0, 2.0, 4.0),
             "ok 5.0000000000000000e-1 {} 5.0000000000000000e-1 4.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0",
             "a hold below the limit"),
            # The single ramp from a0 to af: no first ramp either.
            ((0.0, 1.0, 0.125, 0.0, -1.0, 2.0, 4.0),
             "ok 0.0000000000000000e0 {} 2.5000000000000000e-1 4.0000000000000000e0 1.2500000000000000e-1 0.0000000000000000e0",
             "a hold on a direct ramp"),
        ):
            self.assertEqual(checker.check_line("still", case, row.format("0.0000000000000000e0").split()), "exact")
            with self.assertRaisesRegex(ValueError, why):
                checker.check_line("still", case, row.format("-0.0000000000000000e0").split())

    def test_the_last_ramp_at_the_smaller_of_two_limits_far_apart(self):
        """a_min = -1e-6 and a_max near 1e9, to a target at a_min. The answer has the last ramp one word shorter than the
        exact time rounded down, which ends 11 % past a_min; each other row is refused, and for its own reason."""
        case = (0.0, 1e-10, 2e9, -1e-6, -1e-6, 999999999.0, 999999998.0)
        row = "ok 1.0000000009999999e0 1.0000000009999999e0 {} 9.9999999800000000e8 1.9999999999999995e9 {}"
        self.assertEqual(checker.check_line("far", case, row.format("1.0000000010000007e0", "-8.3446502685546875e-7").split()), "shortened")
        with self.assertRaisesRegex(ValueError, "acceleration over limit"):
            checker.check_line("far", case, row.format("1.0000000010000010e0", "-1.0728836059570312e-6").split())
        with self.assertRaisesRegex(ValueError, "shortened by more than its limit asks"):
            checker.check_line("far", case, row.format("1.0000000010000005e0", "-5.9604644775390625e-7").split())
        # The limit itself, without the check of the profile before it: `last` refuses the unshortened word.
        j, b, floor = Q(999999998.0), Q(1e-10), Q(1e-6)
        room = b + j * Q(1.0000000009999999) + floor + floor / 2**51
        with self.assertRaisesRegex(ValueError, "past the limit of its side"):
            checker.last(Q(-1e-6), j, Q(999999999.0), False, 1.000000001000001, room, True)
        self.assertTrue(checker.last(Q(-1e-6), j, Q(999999999.0), False, 1.0000000010000007, room, True))
        # With no first ramp nothing is lost before the last one: a shortened one is refused there.
        whole = (0.0, 999999999.0, 1.1e9, -1e-6, -1e-6, 999999999.0, 999999998.0)
        kept = "ok 0.0000000000000000e0 6.0000000059999992e-1 1.0000000010000010e0 9.9999999800000000e8 1.1000000000000000e9 -9.5367431640625000e-7"
        self.assertEqual(checker.check_line("far_whole", whole, kept.split()), "exact")
        cut = kept.replace("1.0000000010000010e0", "1.0000000010000007e0").replace("-9.5367431640625000e-7", "-7.1525573730468750e-7")
        with self.assertRaises(ValueError):
            checker.check_line("far_whole", whole, cut.split())

    def test_the_exact_time_rounded_down_is_found_by_halving(self):
        """`rounded_down` against times that are known: 4 t = 2 at 0.5, and (4 t)^2 = 2 at the root of 2 over 4."""
        self.assertEqual(checker.number(checker.rounded_down(Q(0), Q(4), Q(2), False)), 0.5)
        root = checker.number(checker.rounded_down(Q(0), Q(4), Q(2), True))
        self.assertLessEqual((4 * Q(root)) ** 2, 2)
        self.assertGreater((4 * Q(math.nextafter(root, 1.0))) ** 2, 2)
        self.assertEqual(checker.rounded_down(Q(3), Q(4), Q(2), False), 0)

    def test_small_moves_under_huge_limits(self):
        """A change of 1e-14 under limits near 1e9: standing still and the wrong way are refused, whatever the other
        limit is. The allowances of the checker that are relative to a limit are far larger than the move."""
        for lo in (-5e8, -1e-6, -9.99e8):
            case = (0.0, 0.0, 1e-14, 0.0, lo, 5e8, 1.0)
            right = "ok 9.9999999999999995e-8 0.0000000000000000e0 9.9999999999999995e-8 1.0000000000000000e0 9.9999999999999984e-15 0.0000000000000000e0"
            self.assertEqual(checker.check_line("small", case, right.split()), "exact")
            still = "ok 0.0000000000000000e0 1.9999999999999999e-7 0.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0"
            back = right.replace(" 1.0000000000000000e0 9.9", " -1.0000000000000000e0 -9.9")
            nothing = "ok 0.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0 1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0"
            for wrong in (still, back, nothing):
                with self.assertRaises(ValueError):
                    checker.check_line("small", case, wrong.split())

    def test_a_stop_keeps_its_velocity_limits(self):
        """The stop is the change of velocity to rest, and its velocity stays within the limits, exactly."""
        case = (-5.0, 0.0, -5.0, 1.0, -1.0, 2.0, 4.0)
        row = "ok 5.0000000000000000e-1 2.0000000000000000e0 5.0000000000000000e-1 4.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0"
        self.assertEqual(checker.check_stop("stop", case, row.split()), "exact")
        gentle = row.replace("ok 5.0000000000000000e-1 2.0", "ok 2.5000000000000000e-1 4.75").replace("00e0 5.0000000000000000e-1", "00e0 2.5000000000000000e-1")
        for wrong in (gentle, "ErrorInvalidInput 0 0 0 0 0 0", "ErrorTrajectoryDuration 0 0 0 0 0 0"):
            with self.assertRaises(ValueError):
                checker.check_stop("stop", case, wrong.split())
        # 2 s, 0 s, 1 s is the fastest change to rest from (0.5, 1), and goes up to 1.
        turn = "ok 2.0000000000000000e0 0.0000000000000000e0 1.0000000000000000e0 -1.0000000000000000e0 0.0000000000000000e0 0.0000000000000000e0"
        free, tight = (0.5, 1.0, -1.0, 1.0, -1.0, 2.0, 1.0), (0.5, 1.0, -1.0, math.nextafter(1.0, 0), -1.0, 2.0, 1.0)
        self.assertEqual(checker.velocity_range(free, tuple(map(float, turn.split()[1:]))), (0, 1))
        self.assertEqual(checker.check_stop("turn", free, turn.split()), "exact")
        self.assertIsNone(checker.check_stop("turn", tight, "ErrorInvalidInput 0 0 0 0 0 0".split()))
        with self.assertRaises(ValueError):
            checker.check_stop("turn", tight, turn.split())
        # The range test by itself, for a row that the test of the start does not catch.
        real = checker.valid_stop
        checker.valid_stop = lambda _: True
        try:
            with self.assertRaisesRegex(ValueError, "velocity leaves its limits"):
                checker.check_stop("turn", tight, turn.split())
        finally:
            checker.valid_stop = real

    def test_only_starts_with_a_rounding_error_left_are_named_nearly_there(self):
        self.assertTrue(checker.nearly_there((-0.125, 1.0, -1.0, 1.0, -1.0, 2.0, 4.0)))
        self.assertFalse(checker.nearly_there((-0.125 + 1e-9, 1.0, -1.0, 1.0, -1.0, 2.0, 4.0)))
        self.assertFalse(checker.nearly_there((0.125, 1.0, -1.0, 1.0, -1.0, 2.0, 4.0)))
        self.assertFalse(checker.nearly_there((0.0, 0.0, -1.0, 1.0, -1.0, 2.0, 4.0)))
        names = [name for name, _ in checker.stop_cases(500)]
        self.assertLess(sum(name.startswith("nearly_there") for name in names), len(names)/3)


if __name__ == "__main__":
    unittest.main()
