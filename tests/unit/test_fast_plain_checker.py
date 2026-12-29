"""The checker of the fast planner without a jerk limit refuses the wrong programs of tests/attacks/fast and the kept wrong answers."""
import sys
import unittest
from fractions import Fraction as F
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
import check_fast_plain
from check_fast_plain import Ramps, clauses, kept, read_cases, request, soonest


class FastPlainChecker(unittest.TestCase):
    rest = request(0.0, 0.0, 1.0, 0.0, 2.0, 1.0)

    def test_right_answers(self):
        self.assertEqual(clauses(self.rest, Ramps(2.0, 1.0, 1.0, 0.0, 1.0)), set())
        self.assertEqual(clauses(request(0.0, 0.0, 8.0, 0.0, 2.0, 1.0), Ramps(6.0, 2.0, 2.0, 2.0, 2.0)), set())
        self.assertEqual(clauses(request(1.0, 0.0, 0.0, 0.0, 2.0, 1.0), Ramps(2.0, -1.0, 1.0, 0.0, 1.0)), set())

    def test_no_requests_is_no_pass(self):
        for count in ("0", "-1"):
            with patch.object(sys, "argv", ["", "no library", count]), patch("ctypes.CDLL"), self.assertRaisesRegex(SystemExit, "REQUESTS"):
                check_fast_plain.main()

    def test_silly_answers(self):
        self.assertEqual(clauses(self.rest, Ramps(0.0, 0.0, 0.0, 0.0, 0.0)), {"lands"})
        self.assertEqual(clauses(request(0.0, 0.0, 2.0, 0.0, 2.0, 1.0), Ramps(2.0, 1.0, 1.0, 0.0, 1.0)), {"lands"})
        self.assertEqual(clauses(request(0.0, 0.0, 1.0, 1.0, 2.0, 1.0), Ramps(1.0, 1.0, 1.0, 0.0, 0.0)), {"lands"})
        self.assertEqual(clauses(self.rest, Ramps(2.5, 0.5, 0.5, 1.5, 0.5)), {"lasts"})
        self.assertEqual(clauses(self.rest, Ramps(2 - 2**-52, 1.0, 1.0, 2**-51, 1.0)), {"lasts"})
        self.assertEqual(clauses(self.rest, Ramps(float("nan"), 1.0, 1.0, 0.0, 1.0)), {"keeps"})
        self.assertIn("keeps", clauses(self.rest, Ramps(2.0, 1.0, 1.5, -1.0, 1.5)))

    def test_soonest(self):
        exact, most = F(0), F(3, 4)
        self.assertEqual(soonest(F(1), F(0), F(0), (F(2), F(2)), (F(1), F(1)), exact), 2)
        self.assertEqual(soonest(F(1), F(0), F(0), (F(2), F(2)), (F(1), F(1)), most), 2)
        self.assertEqual(soonest(F(8), F(0), F(0), (F(2), F(2)), (F(1), F(1)), exact), 6)
        self.assertEqual(soonest(F(-1), F(0), F(0), (F(2), F(2)), (F(1), F(1)), exact), 2)
        self.assertEqual(soonest(F(3, 2), F(1), F(2), (F(3), F(3)), (F(1), F(1)), exact), 1)
        # 24 units of 2^-53 short of the ramp from 1 to 2: exactly there takes a dip below 0, beside it less than the ramp.
        self.assertAlmostEqual(float(soonest(F(3, 2) - F(24, 2**53), F(1), F(2), (F(3), F(3)), (F(1), F(1)), exact)), 5)
        self.assertAlmostEqual(float(soonest(F(3, 2) - F(24, 2**53), F(1), F(2), (F(3), F(3)), (F(1), F(1)), most)), 1)
        # Where the least time is steep, a motion beside the target is 2^-32 s shorter and more.
        steep = [soonest(F(1, 2**40) - F(1, 2), F(0), F(-1), (F(2), F(2)), (F(1), F(1)), share) for share in (exact, most)]
        self.assertEqual(steep[0], 1 + F(1, 2**19))
        self.assertGreater(steep[0] - steep[1], 2**-32)
        # Up to a speed of 2 and by 1 a second, down by a half: a third of the time goes up.
        self.assertAlmostEqual(float(soonest(F(3, 2), F(0), F(0), (F(2), F(1)), (F(1), F(1, 2)), exact)), 3)
        self.assertAlmostEqual(float(soonest(F(-3, 2), F(0), F(0), (F(1), F(2)), (F(1, 2), F(1)), exact)), 3)
        self.assertAlmostEqual(float(soonest(F(-3, 2), F(0), F(0), (F(2), F(1, 2)), (F(1, 2), F(1)), exact)), 3.75)

    def test_kept_wrong_answers(self):
        cases = kept()
        self.assertEqual(len(cases), len(list(read_cases())))
        for clause, given, answer in cases:
            self.assertIn(clause, clauses(request(*given), Ramps(*answer)))

    def test_lost_wrong_answers_are_no_pass(self):
        lines = check_fast_plain.CASES.read_text().splitlines()
        for left in (["# none"], [x for x in lines if not x.startswith("joins")] + ["lands" + " 0" * 11] * 16, lines[:-1]):
            with patch.object(check_fast_plain, "CASES", SimpleNamespace(read_text=lambda: "\n".join(left), name="cases")), self.assertRaisesRegex(SystemExit, "belong there"):
                kept()


if __name__ == "__main__":
    unittest.main()
