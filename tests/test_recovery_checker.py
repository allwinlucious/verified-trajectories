"""The checker of rattle/recovery accepts right answers and refuses wrong ones."""
import contextlib
import io
import math
import tempfile
import unittest
from fractions import Fraction as Q
from pathlib import Path

from check_recovery import (INVALID, RANGE, TOO_LONG, cases, check, check_line, falling, mirror, moderate, reason,
                            reference, replay, sign, within)

ONES = (-1.0, 1.0, -1.0, 1.0, 1.0)
FAST = (2.0, 0.0, *ONES)                       # too fast: 1 s down to a_min, 0.5 s there
HARD = (0.0, 2.0, *ONES)                       # accelerating too hard: 3 s down to a_min, 0.5 s there
STEEP = (-3.0, 2.0, *ONES)                     # 1 s down to a_max, 0.5 s there until the velocity is v_min
ONLY = (-1.0, 2.0, *ONES)                      # 1 s down to a_max and it is inside
ROOT = (1.25, 0.5, *ONES)                      # w = 0.75: one ramp of 0.5 + sqrt(0.75) s


def row(case, d1, d2, k, status="ok"):
    return [status, *map(repr, (d1, d2, k, *replay(case, d1, d2, k)))]


def down(x):
    return math.nextafter(x, -math.inf)


class Reference(unittest.TestCase):
    def test_sign_of_a_root(self):
        self.assertEqual(sign(Q(1), -1, Q(2)), -1)
        self.assertEqual(sign(Q(3), -2, Q(2)), 1)
        self.assertEqual(sign(Q(-3), 2, Q(9, 4)), 0)
        self.assertEqual(sign(Q(0), 1, Q(0)), 0)
        self.assertEqual(sign(Q(-1), 5, Q(0)), -1)

    def test_the_cases_of_the_spec(self):
        self.assertEqual(reference(FAST), ("ok", False, (Q(1), Q(0), Q(1, 2))))
        self.assertEqual(reference(HARD), ("ok", False, (Q(3), Q(0), Q(1, 2))))
        self.assertEqual(reference(STEEP), ("ok", False, (Q(1), Q(0), Q(1, 2))))
        self.assertEqual(reference(ONLY), ("ok", False, (Q(1), Q(0), Q(0))))
        self.assertEqual(reference(ROOT), ("ok", False, (Q(1, 2), Q(3, 4), Q(0))))

    def test_the_mirror_image_takes_as_long(self):
        for case in (FAST, HARD, STEEP, ONLY, ROOT, (3.0, 0.5, -1.0, 2.0, -4.0, 0.5, 3.0)):
            status, rising, phases = reference(case)
            self.assertEqual(reference(mirror(*case)), (status, not rising, phases))

    def test_a_state_within_the_limits_stays(self):
        for state in ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0), (-0.5, -1.0), (1.0, -1.0), (-1.0, 1.0)):
            self.assertTrue(within(*map(Q, (*state, *ONES))))
            self.assertEqual(reference((*state, *ONES)), ("ok", False, (0, 0, 0)))
        for state in ((0.5, math.nextafter(1.0, 2.0)), (math.nextafter(0.5, 1.0), 1.0), (1.0, 5e-324)):
            self.assertFalse(within(*map(Q, (*state, *ONES))))
            self.assertIsNone(falling(*mirror(*map(Q, (*state, *ONES)))))

    def test_errors(self):
        self.assertEqual(reference((math.nan, 0.0, *ONES))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, 0.0, 1.0, -1.0, 1.0, 1.0))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, -1.0, 1e9, -1.0, 1.0, 1.0))[0], INVALID)
        self.assertEqual(reference((0.0, 0.0, -0.25, 0.25, -1.0, 1.0, 1.0))[0], "ok")       # 2j (hi - lo) = a²
        self.assertEqual(reference((0.0, 0.0, -0.25, down(0.25), -1.0, 1.0, 1.0))[0], RANGE)
        self.assertEqual(reference((7000.5, 0.0, *ONES))[0], "ok")                         # exactly 7000 s
        self.assertEqual(reference((math.nextafter(7000.5, 8e3), 0.0, *ONES))[0], TOO_LONG)

    def test_the_ideal_phases_end_within_the_limits(self):
        seen = set()
        for case in cases(3000):
            status, rising, phases = reference(case)
            if status != "ok" or phases[1]:
                continue
            v0, a0, lo, hi, n, p, j = mirror(*map(Q, case)) if rising else map(Q, case)
            r, _, h = phases
            a1 = a0 - j * r
            v2 = v0 + (a0 + a1) * r / 2 + a1 * h
            self.assertTrue(within(v2, a1, lo, hi, n, p, j), case)
            seen.add((rising, r > 0, h > 0))
        self.assertGreaterEqual(len(seen), 5)

    def test_cases_cover_every_answer(self):
        statuses = {reference(case)[0] for case in cases(2000)}
        self.assertEqual(statuses, {"ok", INVALID, RANGE, TOO_LONG})
        self.assertGreater(sum(moderate(case) for case in cases(2000)), 100)


class Checker(unittest.TestCase):
    def test_accepts_right_answers(self):
        self.assertEqual(check_line(FAST, row(FAST, 1.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(HARD, row(HARD, 3.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(STEEP, row(STEEP, 1.0, 0.5, -1.0)), "ok")
        self.assertEqual(check_line(ONLY, row(ONLY, 1.0, 0.0, -1.0)), "ok")
        self.assertEqual(check_line(ROOT, row(ROOT, down(0.5 + math.sqrt(0.75)), 0.0, -1.0)), "ok")
        self.assertEqual(check_line(mirror(*FAST), row(mirror(*FAST), 1.0, 0.5, 1.0)), "ok")
        self.assertEqual(check_line((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 0.0, 0.0, -1.0)), "ok")
        self.assertEqual(check_line((math.nan, 0.0, *ONES), [INVALID, *"00000"]), INVALID)
        self.assertEqual(check_line((0.0, 0.0, -0.1, 0.1, -1.0, 1.0, 1.0), [RANGE, *"00000"]), RANGE)
        self.assertEqual(check_line((1e300, 0.0, *ONES), [TOO_LONG, *"00000"]), TOO_LONG)

    def test_refuses_wrong_programs(self):
        wrong = {
            "never moves": row(FAST, 0.0, 0.0, -1.0),
            "stops the ramp early": row(FAST, 0.5, 0.5, -1.0),
            "no hold": row(FAST, 1.0, 0.0, -1.0),
            "holds too long": row(FAST, 1.0, 0.75, -1.0),
            "a slower recovery": row(FAST, 2.0, 0.0, -1.0),
            "the wrong sign": row(FAST, 1.0, 0.5, 1.0),
            "half the jerk": row(FAST, 2.0, 0.0, -0.5),
            "negative time": row(FAST, 2.0, -0.5, -1.0),
            "refuses": [INVALID, *"00000"],
            "says too long": [TOO_LONG, *"00000"],
            "another end state": ["ok", "1.0", "0.5", "-1.0", "1.0", "-0.5"],
            "nan": ["ok", "nan", "0.5", "-1.0", "1.0", "-1.0"],
            "too few fields": ["ok", "1.0", "0.5", "-1.0"],
        }
        for name, words in wrong.items():
            self.assertIsNotNone(reason(FAST, words), name)
        self.assertIsNotNone(reason((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 1.0, 0.0, -1.0)), "moves a state inside")
        self.assertIsNotNone(reason((0.5, 1.0, *ONES), row((0.5, 1.0, *ONES), 0.0, 0.0, 1.0)), "rising flag inside")
        self.assertIsNotNone(reason((1e300, 0.0, *ONES), row(FAST, 1.0, 0.5, -1.0)), "accepts a recovery of 1e300 s")
        self.assertIsNotNone(reason((0.0, 0.0, -0.1, 0.1, -1.0, 1.0, 1.0), [INVALID, *"00000"]), "the wrong error")
        self.assertIsNotNone(reason(HARD, row(HARD, 1.0, 0.0, -1.0)), "stops at a_max with the speed still settling past v_max")
        self.assertIsNotNone(reason(STEEP, row(STEEP, 1.0, 0.0, -1.0)), "leaves the velocity below v_min")

    def test_the_allowances_are_as_small_as_stated(self):
        # A ramp one or two steps short is within the bound on the duration, three steps are not.
        short = down(1.0)
        self.assertIsNone(reason(ONLY, row(ONLY, short, 0.0, -1.0)))
        self.assertIsNotNone(reason(ONLY, row(ONLY, down(down(short)), 0.0, -1.0)))

    def test_check_reads_files(self):
        with tempfile.TemporaryDirectory() as folder:
            given, answers = Path(folder, "cases"), Path(folder, "answers")
            given.write_text("# two cases\na recovery 2.0 0.0 -1.0 1.0 -1.0 1.0 1.0\nb recovery nan 0 -1 1 -1 1 1\n")
            answers.write_text(f"a {' '.join(row(FAST, 1.0, 0.5, -1.0))}\nb {INVALID} 0 0 0 0 0\n")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertTrue(check(given, answers))
            self.assertIn("2 cases, 0 wrong", out.getvalue())
            answers.write_text(f"a {' '.join(row(FAST, 0.0, 0.0, -1.0))}\nb {INVALID} 0 0 0 0 0\n")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertFalse(check(given, answers))
            self.assertIn("WRONG a", out.getvalue())
            answers.write_text(f"a {' '.join(row(FAST, 1.0, 0.5, -1.0))}\n")
            with self.assertRaises(ValueError):
                check(given, answers)


if __name__ == "__main__":
    unittest.main()
