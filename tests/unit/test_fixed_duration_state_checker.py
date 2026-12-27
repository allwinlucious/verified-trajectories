"""The exact checker of rattle/fixed_duration_state refuses wrong answers."""
import math
import sys
import unittest
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_fixed_duration_state import IMPOSSIBLE, cases, check_line, furthest, possible_in  # noqa: E402
from common import INVALID  # noqa: E402

REST = (0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 2.0)                 # up to 1 and back is the only motion
SLOW = (0.0, 1.0, 0.0, 0.0, 1.0, 1.0, 4.0)
BIG = (0.0, 1e-5, 0.0, 0.0, 9e8, 9e8, 7000.0)
RAMP = (0.0, 1.0, 1.0, 2.0)


class Checker(unittest.TestCase):
    def refused(self, kind, x, *tokens):
        with self.assertRaises(AssertionError):
            check_line(kind, x, list(tokens))

    def test_right_answers(self):
        self.assertEqual(check_line("level", REST, ["ok", "1", "1.0"]), "ok")
        self.assertEqual(check_line("ramp", RAMP, ["ok", "1", "0.5"]), "ok")
        self.assertEqual(check_line("ramp", (0.0, 1.0, 1.0, 0.5), [IMPOSSIBLE]), IMPOSSIBLE)
        self.assertEqual(check_line("level", (*REST[:6], 1.9), [IMPOSSIBLE]), IMPOSSIBLE)

    def test_never_moves(self):
        for kind, x in (("level", REST), ("level", SLOW), ("level", BIG), ("level", (0.0, 1e-300, *BIG[2:])), ("ramp", RAMP),
                        ("level", (0.0, 7000.0 + 1e-6, 1.0, 1.0, 9e8, 9e8, 7000.0)), ("ramp", (0.0, 1e-300, 9e8, 7000.0))):
            self.refused(kind, x, "ok", "1", "0.0")

    def test_wrong_way_and_wrong_level(self):
        good = 2 - math.sqrt(3)
        while Q(good) * 4 - Q(good) ** 2 > 1:              # the last number that does not go beyond the target
            good = math.nextafter(good, 0)
        self.assertEqual(check_line("level", SLOW, ["ok", "1", repr(good)]), "ok")
        self.refused("level", SLOW, "ok", "-1", repr(good))
        self.refused("level", SLOW, "ok", "1", repr(good * (1 + 1e-14)))
        self.refused("level", SLOW, "ok", "1", repr(good * (1 - 1e-14)))
        self.refused("ramp", RAMP, "ok", "-1", "0.5")

    def test_ignores_a_limit(self):
        self.refused("level", (0.0, 4.0, 0.0, 0.0, 1.0, 1.0, 4.0), "ok", "1", "2.0")      # above M
        self.refused("level", (0.0, 1.0, 0.0, 0.0, 9.0, 1.0, 1.0), "ok", "1", "1.0")      # the ramps take 2 s
        self.refused("ramp", (0.0, 4.0, 1.0, 2.0), "ok", "1", "2.0")
        self.refused("level", (0.0, 0.0, 0.0, 1e-9, 1.0, 1.0, 0.0), "ok", "1", "0.0")     # no time for the change

    def test_a_larger_number_fits(self):
        kept = (-1.0, 2.0 ** -53, 1.0, 1.0, 2.0, 1.0, 1.0)  # 1 + 2^-53 at the speed 1 in 1 s
        self.refused("level", kept, "ok", "1", "0.0")
        self.refused("ramp", (1.0, 1.0, 5.0, 0.0), "ok", "1", "5.0")
        self.assertEqual(check_line("ramp", (1.0, 1.0, 5.0, 0.0), ["ok", "1", "0.0"]), "ok")

    def test_wrong_refusals(self):
        self.refused("level", REST, IMPOSSIBLE)
        self.refused("level", REST, INVALID)
        self.refused("level", (*REST[:6], -1.0), IMPOSSIBLE)
        self.refused("ramp", RAMP, IMPOSSIBLE)
        # The least duration D / M lies strictly between two binary64 numbers: the one after it has to be answered.
        t = next(t for t in (0.1 / 0.3, math.nextafter(0.1 / 0.3, 1)) if Q(t) * Q(0.3) >= Q(0.1))
        self.refused("level", (0.0, 0.1, 0.3, 0.3, 0.3, 1.0, t), IMPOSSIBLE)
        check_line("level", (0.0, 0.1, 0.3, 0.3, 0.3, 1.0, math.nextafter(t, 0)), [IMPOSSIBLE])

    def test_malformed(self):
        for tokens in (["ok"], ["ok", "1"], ["ok", "0", "1.0"], ["ok", "1", "nan"], ["ok", "1", "-1.0"], [IMPOSSIBLE, "1"], ["maybe"]):
            self.refused("level", REST, *tokens)

    def test_no_level_goes_further(self):
        """The bound of the checker is that of the best of many motions with two different levels."""
        u, w, m, r, t = Q(1, 4), Q(-1, 3), Q(1), Q(1), Q(3)
        most = furthest(u, w, m, r, t)
        for i in range(-20, 21):
            level = Q(i, 20)
            rest = t - abs(level - u) - abs(level - w)
            if rest >= 0:
                way = (u + level) / 2 * abs(level - u) + level * rest + (level + w) / 2 * abs(level - w)
                self.assertLessEqual(way, most)
        self.assertTrue(possible_in("level", (0, most, u, w, m, r, t), t, t))
        self.assertFalse(possible_in("level", (0, most + Q(1, 10 ** 30), u, w, m, r, t), t, t))

    def test_the_cases_are_reproducible(self):
        self.assertEqual(repr(cases(200)), repr(cases(200)))


if __name__ == "__main__":
    unittest.main()
