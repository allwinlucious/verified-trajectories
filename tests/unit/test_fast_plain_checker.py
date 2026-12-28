"""The checker of the fast planner without a jerk limit refuses the wrong programs of tests/attacks/fast and the kept wrong answers."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_fast_plain import Ramps, clauses, read_cases, request


class FastPlainChecker(unittest.TestCase):
    rest = request(0.0, 0.0, 1.0, 0.0, 2.0, 1.0)

    def test_right_answers(self):
        self.assertEqual(clauses(self.rest, Ramps(2.0, 1.0, 1.0, 0.0, 1.0)), set())
        self.assertEqual(clauses(request(0.0, 0.0, 8.0, 0.0, 2.0, 1.0), Ramps(6.0, 2.0, 2.0, 2.0, 2.0)), set())
        self.assertEqual(clauses(request(1.0, 0.0, 0.0, 0.0, 2.0, 1.0), Ramps(2.0, -1.0, 1.0, 0.0, 1.0)), set())

    def test_silly_answers(self):
        self.assertEqual(clauses(self.rest, Ramps(0.0, 0.0, 0.0, 0.0, 0.0)), {"lands"})
        self.assertEqual(clauses(request(0.0, 0.0, 2.0, 0.0, 2.0, 1.0), Ramps(2.0, 1.0, 1.0, 0.0, 1.0)), {"lands", "lasts"})
        self.assertEqual(clauses(request(0.0, 0.0, 1.0, 1.0, 2.0, 1.0), Ramps(1.0, 1.0, 1.0, 0.0, 0.0)), {"lands"})
        self.assertEqual(clauses(self.rest, Ramps(2.5, 0.5, 0.5, 1.5, 0.5)), {"lasts"})
        self.assertEqual(clauses(self.rest, Ramps(2 - 2**-52, 1.0, 1.0, 2**-51, 1.0)), {"lasts"})
        self.assertEqual(clauses(self.rest, Ramps(float("nan"), 1.0, 1.0, 0.0, 1.0)), {"keeps"})
        self.assertIn("keeps", clauses(self.rest, Ramps(2.0, 1.0, 1.5, -1.0, 1.5)))

    def test_kept_wrong_answers(self):
        cases = list(read_cases())
        self.assertGreaterEqual(len(cases), 50)
        for clause, given, answer in cases:
            self.assertIn(clause, clauses(request(*given), Ramps(*answer)))


if __name__ == "__main__":
    unittest.main()
