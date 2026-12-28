"""The checker of groups in the fast planner follows a motion to its end, and reads the kept wrong answers."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_fast_group import CLAUSE, INF, Ramps, along, joint, most_refused, move, read_cases


class FastGroupChecker(unittest.TestCase):
    def test_follows_a_motion_with_a_jerk_limit(self):
        q = joint([0, 0, 0, 2, 0, 0, 9, 9, 1])
        for kinds, mix, end in ((2, 1, 2), (0, 1, 2), (0, 0, -2), (0, .5, 0)):
            r = move([4, 1, mix, 0, kinds, *[1, 1, 0, 0, 0] * 2])
            self.assertEqual(along(q, r, 4), [end, 0, 0])
        self.assertEqual(along(q, move([4, 1, 1, 0, 2, *[1, 1, 0, 0, 0] * 2]), 2), [1, 1, 0])
        apart = move([4.5, 1, 1, 1, 2, *[1, 1, 0, 0, 0] * 2])
        self.assertEqual(along(joint([0, 0, .5, 2, 0, 0, 9, 9, 1]), apart, .5)[1:], [.125, 0])

    def test_follows_a_motion_without_one(self):
        q = joint([0, 0, 0, 1, 0, 0, 2, 1, INF])
        self.assertEqual(along(q, Ramps(2, 1, 1, 0, 1), 1), [.5, 1, 0])
        self.assertEqual(along(q, Ramps(2, 1, 1, 0, 1), 2), [1, 0, 0])

    def test_a_planner_that_never_answers_is_refused(self):
        self.assertLess(most_refused(.0074, 20000), 200)
        self.assertGreater(20, most_refused(.0001, 20000))

    def test_kept_wrong_answers(self):
        cases = list(read_cases())
        self.assertGreaterEqual(len(cases), 161)
        for fault, _, joints, wrong, _ in cases:
            self.assertIn(fault, CLAUSE)
            self.assertEqual(len(joints), len(wrong))


if __name__ == "__main__":
    unittest.main()
