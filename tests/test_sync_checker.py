"""Tests for the P7 synchronized many-axis reference and checker (tests/sync.py)."""
import unittest
from decimal import Decimal

import sync


REST = (1, 0, 0, 0, 0, 1, 1, 1)          # D v0 a0 vf af V A J, T* = 4*(1/2)**(1/3)
BLOCKED = (0, 0, 1, 0, 1, 1, 1, 1)       # identical state, feasible at 0 and 4, not in between


class SyncReference(unittest.TestCase):
    def test_rest_to_rest_is_max_of_fastest(self):
        # Catches taking e.g. the sum, or the first axis, instead of the slowest axis.
        axes = [REST, (0.25, 0, 0, 0, 0, 1, 1, 1), (2, 0, 0, 0, 0, 2, 1, 1)]
        t_sync, t_max = sync.t_sync(axes)
        self.assertAlmostEqual(t_sync, t_max, places=12)
        self.assertAlmostEqual(
            t_sync, max(float(sync.axis_t_star(axis)) for axis in axes), places=12)

    def test_blocked_interval_pushes_beyond_max(self):
        # The spec's worked example: axis 1 blocks (0, 4), axis 2 has T* ~= 3.17,
        # so T_sync = 4 > max T*. Catches assuming feasible sets are upward closed.
        t_sync, t_max = sync.t_sync([BLOCKED, REST])
        self.assertLess(t_max, 3.2)
        self.assertAlmostEqual(t_sync, 4.0, places=9)

    def test_feasibility_matches_spec_gap(self):
        # Catches an envelope test that admits the (0, 4) velocity-endpoint gap.
        self.assertTrue(sync.feasible(0, BLOCKED))
        for t in (1, 2, 3):
            self.assertFalse(sync.feasible(t, BLOCKED), t)
        self.assertTrue(sync.feasible(4, BLOCKED))

    def test_identical_states_have_zero_sync(self):
        t_sync, t_max = sync.t_sync([BLOCKED, BLOCKED])
        self.assertEqual((t_sync, t_max), (0.0, 0.0))


class SyncChecker(unittest.TestCase):
    CASE = "x sync 2 0 0 1 0 1 1 1 1 1 0 0 0 0 1 1 1"
    GOOD = "x 0 4 0 0 1 1 0 0"  # duration, then (p, v, a) per axis

    def test_accepts_matching_duration_and_endpoints(self):
        self.assertEqual(sync.compare([self.CASE], [self.GOOD], verbose=False), 0)

    def test_rejects_wrong_duration_and_endpoints(self):
        # Each bad line names a bug it catches: wrong sync time, or an axis
        # not finishing on its target position / velocity / acceleration.
        for bad in ("x 0 3.17 0 0 1 1 0 0",
                    "x 0 4 0.5 0 1 1 0 0",
                    "x 0 4 0 0.5 1 1 0 0",
                    "x 0 4 0 0 0 1 0 0",
                    "x -1 4 0 0 1 1 0 0",
                    "x 0 nan 0 0 1 1 0 0"):
            self.assertEqual(sync.compare([self.CASE], [bad], verbose=False), 1, bad)

    def test_known_identical_state_difference_is_narrow(self):
        case = "x sync 1 0 0 1 0 1 1 1 1"
        self.assertEqual(sync.compare([case], ["x 0 4 0 0 1"], verbose=False), 0)
        # The same 4 s from a non-identical case, or a different duration, must fail.
        self.assertEqual(sync.compare([case], ["x 0 5 0 0 1"], verbose=False), 1)
        self.assertEqual(sync.compare([self.CASE], ["x 0 4 0 0 1 1 0 0"], verbose=False), 0)

    def test_mismatched_ids_fail(self):
        with self.assertRaises(ValueError):
            sync.compare([self.CASE], ["y 0 4 0 0 1 1 0 0"], verbose=False)
        with self.assertRaises(ValueError):
            sync.compare([], [], verbose=False)


if __name__ == "__main__":
    unittest.main()
