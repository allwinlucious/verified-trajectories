"""The second method (tests/checks/second_method.py) on closed forms, then against the checker's enclosures of T*."""
import random
import sys
import unittest
from decimal import Decimal, localcontext
from fractions import Fraction as Q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import second_method as second  # noqa: E402
from common import pjgeneral_bounds  # noqa: E402
from switching_cases import at_cap, switching, valid  # noqa: E402


def words(text):
    return tuple(map(float, text.split()))


def least(case, digits=80):
    with localcontext() as ctx:
        ctx.prec = digits
        return +second.level_search(case)[0]


class SecondMethod(unittest.TestCase):
    def test_level_search_on_closed_forms(self):
        for case, time in (("2 0 0 0 0 2 1 1", 4), ("6 0 0 0 0 1 1 1", 8), ("0 0 1 0 1 1 1 1", 0),
                           ("5e-324 0 1 0 1 1 1 1", 4), ("-92.25 -10.75 1.5 -13 0 13 1.5 0.5", 9)):
            self.assertLess(abs(least(words(case), 700) - time), Decimal("1e-38"), case)
        with localcontext() as ctx:
            ctx.prec = 60
            for case, value in (("14.25 -1.75 3 1.25 0 3.75 4 1", 3*Decimal(10).sqrt() - 3),
                                ("-0.25 -0.625 0 -0.375 0 1 1 1", 2 + Decimal(3).sqrt())):
                self.assertLess(abs(least(words(case)) - value), Decimal("1e-38"), case)

    def test_reach(self):
        with localcontext() as ctx:
            ctx.prec = 60
            low, high = second.reach(words("0 0 0 0 0 2 1 1"), 4)
            self.assertTrue(abs(high - 2) < Decimal("1e-50") and abs(low + 2) < Decimal("1e-50"))
            low, high = second.reach(words("0 0 0 0 0 1 1 1"), 8)  # with a cruise
            self.assertTrue(abs(high - 6) < Decimal("1e-50") and abs(low + 6) < Decimal("1e-50"))
            self.assertIsNone(second.reach(words("0 0 1 0 1 1 1 1"), 3.9))  # a gap in the feasible times

    def test_agrees_with_the_enclosures(self):
        rng = random.Random(1)
        for name, case in switching(rng, 60) + at_cap(rng, 10):
            if valid(case) and second.digits_for(case) < 300 and not name.startswith("root"):
                bounds = pjgeneral_bounds(tuple(map(Q, case)))
                self.assertIsNone(second.second_opinion(case, bounds, rng, second.digits_for(case)), case)

    def test_notices_a_wrong_enclosure(self):
        case, rng = words("1 0 0 0.5 0 1 1 1"), random.Random(1)
        lo, hi = pjgeneral_bounds(tuple(map(Q, case)))
        for factor in (1 + Q(1, 2**40), 1 - Q(1, 2**40)):
            self.assertIsNotNone(second.second_opinion(case, (lo*factor, hi*factor), rng, 80))


if __name__ == "__main__":
    unittest.main()
