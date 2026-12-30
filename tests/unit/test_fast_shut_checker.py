"""The checker of the gaps knows the furthest motion, and finds a planner that calls an open step shut or a shut one open."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "checks"))
from check_fast_shut import check, check_brief, furthest


class FastShutChecker(unittest.TestCase):
    def test_the_furthest_motion(self):
        self.assertAlmostEqual(furthest(4, 0, 0, 0, 9), 2)
        self.assertAlmostEqual(furthest(6, 0, 0, 0, 1), 6)
        # From one acceleration to the same: up by 1, and back.
        self.assertAlmostEqual(furthest(2, 3, 1, 1, 9), 3)
        self.assertIsNone(furthest(1, 1, 0, 0, 9))

    def test_finds_wrong_answers(self):
        closed, missed, wrong = check(lambda q, start, stop: True, 300, 1)
        self.assertTrue(closed and wrong)
        self.assertEqual(missed, 0)
        closed, missed, wrong = check(lambda q, start, stop: False, 300, 1)
        self.assertEqual((missed, wrong), (closed, []))

    def test_finds_a_motion_that_is_called_shut(self):
        self.assertEqual(check_brief(lambda *_: False, 50, 1), [])
        self.assertTrue(check_brief(lambda *_: True, 50, 1))


if __name__ == "__main__":
    unittest.main()
